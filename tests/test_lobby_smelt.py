"""BUG-008: lobby-origin storage handling after a verified Chrono claim (WAVE_CHRONO_LOBBY_SMELT, default OFF).

Offline only: synthetic frames, fake devices, no capture and no input. The real gate crops are exercised on frames
built from the shipped bundle itself (a frame is noise with the crops pasted at their regions), so these tests prove the
decision logic, not the game's pixels; the pixels were checked on the owner's screenshots outside the test suite.
"""
import importlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

import cv2
import numpy as np

from bloodhunt import profiles, routines, settings
from bloodhunt.wave_state import Phase
from scripts import lobby_smelt as ls
from scripts.chrono_flow import ChronoFlow

try:
    from tests import chrono_scenarios as cs
    from tests.test_stun_runtime_integration import RuntimeFixture, frame
except ImportError:
    import chrono_scenarios as cs
    from test_stun_runtime_integration import RuntimeFixture, frame

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "profiles" / "16x9" / "lobby_smelt_templates.npz"


def noise(seed=1):
    return np.random.RandomState(seed).randint(0, 255, (1080, 1920, 3), dtype=np.uint8)


def paste(img, gates, name):
    x, y, w, h = ls.GATES[name][0]
    t = gates.templates[name]
    img[y:y + t.shape[0], x:x + t.shape[1]] = t
    return img


def box_frame(gates, text, cursor=False, seed=2):
    """A frame whose rating box shows `text` (the stored glyphs pasted where the game draws the digits)."""
    img = noise(seed)
    x, y, w, h = ls.BOX_ROI
    img[y:y + h, x:x + w] = 20
    for i, ch in enumerate(text):
        g = cv2.resize(gates.glyphs[ch].astype(np.uint8), (9, 15), interpolation=cv2.INTER_AREA)
        img[y + 8:y + 23, x + 8 + 11 * i:x + 17 + 11 * i] = g[:, :, None]
    if cursor:
        img[y + 8:y + 23, x + 8 + 11 * len(text):x + 10 + 11 * len(text)] = 255
    return img


def heading_frame(gates, text, seed=3):
    """A frame whose filter heading shows `text` in red (the stored heading glyphs drawn where the game draws them)."""
    img = noise(seed)
    x, y, w, h = ls.HEAD_ROI
    img[y:y + h, x:x + w] = (40, 40, 40)
    for i, ch in enumerate(text):
        g = cv2.resize(gates.heading_glyphs[ch].astype(np.uint8), (9, 19), interpolation=cv2.INTER_LINEAR)
        region = img[y + 12:y + 31, x + 14 + 14 * i:x + 23 + 14 * i]
        region[g > 127] = (30, 30, 230)
    return img


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gates = ls.LobbyGates.load(BUNDLE)

    def test_bundle_is_present_and_complete(self):
        self.assertIsNotNone(self.gates)
        self.assertEqual(set(self.gates.templates), set(ls.GATES))
        self.assertEqual(set(self.gates.glyphs), set(ls.DIGITS))

    def test_missing_or_broken_bundle_is_none(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(ls.LobbyGates.load(Path(d) / "absent.npz"))
            bad = Path(d) / "bad.npz"
            np.savez(bad, g_hero_nav=np.zeros((4, 4, 3), np.uint8))
            self.assertIsNone(ls.LobbyGates.load(bad))
            bad.write_bytes(b"not a bundle")
            self.assertIsNone(ls.LobbyGates.load(bad))

    def test_each_screen_is_recognised_only_when_all_its_parts_are_present(self):
        parts = {"hero_page": ["hero_nav"], "forge_page": ["forge_nav", "scrap_tab"],
                 "gear_filter": ["filter_title"], "overview_page": ["overview_nav", "play_now"]}
        for screen, names in parts.items():
            img = noise()
            self.assertFalse(self.gates.screen(screen, img), screen)
            for n in names:
                paste(img, self.gates, n)
            self.assertTrue(self.gates.screen(screen, img), screen)
            img = noise()
            for n in names[:-1]:
                paste(img, self.gates, n)
            if len(names) > 1:
                self.assertFalse(self.gates.screen(screen, img), screen + " with a part missing")

    def test_select_all_and_deselect_all_are_told_apart(self):
        img = paste(paste(noise(), self.gates, "forge_nav"), self.gates, "scrap_tab")
        self.assertFalse(self.gates.screen("select_all", img))
        self.assertFalse(self.gates.screen("deselect_all", img))
        a = paste(img.copy(), self.gates, "select_label")
        self.assertTrue(self.gates.screen("select_all", a))
        self.assertFalse(self.gates.screen("deselect_all", a))
        b = paste(img.copy(), self.gates, "deselect_label")
        self.assertTrue(self.gates.screen("deselect_all", b))
        self.assertFalse(self.gates.screen("select_all", b))

    def test_smelt_enabled_needs_the_dark_label_not_just_the_shape(self):
        img = paste(noise(), self.gates, "smelt_label")
        self.assertTrue(self.gates.screen("smelt_enabled", img))
        x, y, w, h = ls.SMELT_LABEL_ROI
        dim = img.copy()
        region = dim[y:y + h, x:x + w]
        dim[y:y + h, x:x + w] = np.clip(region.astype(int) * 0.4 + 150, 0, 255).astype(np.uint8)   # no dark pixels left
        self.assertFalse(self.gates.screen("smelt_enabled", dim))

    def test_rating_read_back_reads_four_digit_values(self):
        for text in ("6500", "3478", "4787", "4789", "1125", "9000", "0123"):
            with self.subTest(text):
                self.assertEqual(self.gates.read_rating(box_frame(self.gates, text)), text)

    def test_text_cursor_is_ignored(self):
        self.assertEqual(self.gates.read_rating(box_frame(self.gates, "4789", cursor=True)), "4789")

    def test_unreadable_or_absent_text_is_never_a_number(self):
        self.assertIsNone(self.gates.read_rating(noise()))
        empty = noise()
        x, y, w, h = ls.BOX_ROI
        empty[y:y + h, x:x + w] = 20
        self.assertIsNone(self.gates.read_rating(empty))

    def test_five_digits_are_refused(self):
        self.assertIsNone(self.gates.read_rating(box_frame(self.gates, "11250")))

    def test_heading_read_back_reads_the_applied_rating(self):
        for text in ("6500", "3478", "4787", "11250", "0128"):
            with self.subTest(text):
                self.assertEqual(self.gates.read_heading(heading_frame(self.gates, text)), text)

    def test_heading_is_never_a_number_without_red_digits(self):
        self.assertIsNone(self.gates.read_heading(noise()))
        self.assertIsNone(self.gates.read_heading(box_frame(self.gates, "6500")))    # white box text is not the heading
        x, y, w, h = ls.HEAD_ROI
        empty = noise()
        empty[y:y + h, x:x + w] = 40
        self.assertIsNone(self.gates.read_heading(empty))

    def test_heading_has_no_nine_and_so_never_reads_one(self):
        self.assertNotIn("9", self.gates.heading_digits())
        self.assertEqual(self.gates.heading_digits(), set("012345678"))

    def test_verifier_requires_the_heading_to_match_the_expected_rating(self):
        stale = heading_frame(self.gates, "11250")          # the heading lags the box until the value is applied
        applied = heading_frame(self.gates, "6500")
        v = ls.GateVerifier(self.gates, NS(grab=lambda: stale), "6500")
        self.assertFalse(v.check(("applied_rating",)))
        self.assertIn("applied rating", v.reason)
        v = ls.GateVerifier(self.gates, NS(grab=lambda: applied), "6500")
        self.assertTrue(v.check(("applied_rating",)))
        v = ls.GateVerifier(self.gates, NS(grab=lambda: applied), "6501")
        self.assertFalse(v.check(("applied_rating",)))

    def test_verifier_requires_the_exact_rating(self):
        good = box_frame(self.gates, "6500")
        for rating, expected in (("6500", True), ("6501", False), ("650", False)):
            v = ls.GateVerifier(self.gates, NS(grab=lambda: good), rating)
            self.assertEqual(v.check(("rating_box",)), expected, rating)
            if not expected:
                self.assertIn("rating box reads", v.reason)

    def test_verifier_fails_closed_when_capture_fails(self):
        def boom():
            raise OSError("no capture")
        v = ls.GateVerifier(self.gates, NS(grab=boom), "6500")
        self.assertFalse(v.check(("hero_page",)))
        self.assertIn("capture failed", v.reason)
        v = ls.GateVerifier(self.gates, NS(grab=lambda: None), "6500")
        self.assertFalse(v.check(("hero_page",)))

    def test_other_screen_sizes_are_resized_not_trusted(self):
        img = paste(noise(), self.gates, "hero_nav")
        small = cv2.resize(img, (1280, 720), interpolation=cv2.INTER_AREA)
        # whatever the score, the canonical frame is what is matched and nothing raises
        self.assertEqual(ls.canonical(small).shape[:2], (1080, 1920))
        self.assertIsInstance(self.gates.screen("hero_page", ls.canonical(small)), bool)


class PlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = profiles.Profile("16x9")
        cls.shared = cls.profile.routines["storage_full"]

    def plan(self, entry=None, shared=None, rating="6500", **kw):
        return ls.compose(self.profile.lobby_entry if entry is None else entry,
                          self.shared if shared is None else shared, rating, **kw)

    def test_plan_is_the_lobby_entry_then_the_shared_steps_without_the_blind_confirm(self):
        plan = self.plan()
        names = [s["name"] for s in plan]
        self.assertEqual(names[0], "Lobby PREPARE")
        expected = [n for n in ls.SHARED_ORDER if n != "Confirm smelt"]
        self.assertEqual(names[1:], expected)         # no extra navigation: the heading check is off by default
        self.assertNotIn("Confirm smelt", names)
        self.assertNotIn("Prepare", names)
        self.assertNotIn("Reopen filter", names)
        self.assertNotIn("Confirm applied", names)
        self.assertFalse(ls.APPLIED_RATING_CHECK)

    def test_default_plan_has_no_heading_gate_and_ignores_the_heading_digits(self):
        plan = self.plan()
        for s in plan:
            self.assertNotIn("applied_rating", tuple(s.get("after", ())) + tuple(s.get("before", ())), s["name"])
        for rating in ("4999", "9", "9876", "4500"):          # a 9 is fine: the box digits cover 0 to 9
            self.assertIsNotNone(self.plan(rating=rating, heading_digits=set("012345678")), rating)
        self.assertIsNone(self.plan(rating="45000"))           # the box read-back still limits the length
        self.assertIsNone(self.plan(rating="45a0"))
        self.assertIsNone(self.plan(rating=""))

    def test_shared_steps_are_not_modified_or_copied_into_the_profile(self):
        before = [dict(s) for s in self.shared]
        self.plan()
        self.assertEqual(self.shared, before)
        self.assertEqual(list(self.profile.routines), ["storage_full"])

    def test_clicks_and_text_of_shared_steps_are_the_same_as_the_results_routine(self):
        plan = {s["name"]: s for s in self.plan()}
        for s in self.shared[1:]:
            if s["name"] == "Confirm smelt":
                continue
            for key in ("click", "type", "key"):
                self.assertEqual(plan[s["name"]].get(key), s.get(key), s["name"])

    def test_smelt_keeps_the_waits_of_both_steps_and_requires_three_screens(self):
        plan = {s["name"]: s for s in self.plan()}
        by = {s["name"]: s for s in self.shared}
        self.assertEqual(plan["Smelt"]["wait"], by["Smelt"]["wait"] + by["Confirm smelt"]["wait"])
        self.assertEqual(set(plan["Smelt"]["before"]), {"forge_page", "deselect_all", "smelt_enabled"})

    def test_every_step_before_the_destructive_click_is_verified(self):
        plan = self.plan()
        smelt = [s["name"] for s in plan].index("Smelt")
        for s in plan[:smelt]:
            if s["name"] in ("Rating box",):
                continue                       # a click into the box; the next step's gate reads it back
            self.assertTrue(s.get("after") or s.get("before"), s["name"])
        typed = next(s for s in plan if s["name"] == "Type rating")
        self.assertEqual(typed["after"], ("rating_box",))

    def test_the_applied_rating_is_read_back_before_select_all(self):
        plan = self.plan(applied_check=True)
        names = [s["name"] for s in plan]
        reopen, confirm2, select = (names.index(n) for n in ("Reopen filter", "Confirm applied", "Select all"))
        self.assertLess(reopen, confirm2)
        self.assertLess(confirm2, select)
        self.assertEqual(names.index("Confirm") + 1, reopen)
        by = {s["name"]: s for s in self.shared}
        self.assertEqual(plan[reopen]["click"], by["Filter"]["click"])
        self.assertEqual(plan[confirm2]["click"], by["Confirm"]["click"])
        self.assertEqual(set(plan[reopen]["after"]), {"gear_filter", "applied_rating"})
        self.assertEqual(plan[confirm2]["after"], ("forge_page",))

    def test_a_rating_the_heading_reader_cannot_read_makes_the_plan_unavailable(self):
        digits = set("012345678")
        self.assertIsNone(ls.compose(self.profile.lobby_entry, self.shared, "4789", heading_digits=digits,
                                     applied_check=True))
        self.assertIsNotNone(ls.compose(self.profile.lobby_entry, self.shared, "4788", heading_digits=digits,
                                        applied_check=True))
        # the optional check leaves the other steps as they are
        on = [s["name"] for s in self.plan(applied_check=True)]
        off = [s["name"] for s in self.plan()]
        self.assertEqual([n for n in on if n not in ("Reopen filter", "Confirm applied")], off)

    def test_overview_is_verified_before_play_now(self):
        plan = {s["name"]: s for s in self.plan()}
        self.assertEqual(plan["Overview tab"]["after"], ("overview_page",))
        self.assertEqual(plan["Play now"]["before"], ("overview_page",))

    def test_plan_refuses_anything_it_does_not_recognise(self):
        renamed = [dict(s, name="Smelt it" if s["name"] == "Smelt" else s["name"]) for s in self.shared]
        extra = list(self.shared) + [dict(self.shared[-1], name="Extra")]
        missing = [s for s in self.shared if s["name"] != "Filter"]
        for label, shared in (("renamed", renamed), ("extra step", extra), ("missing step", missing), ("empty", [])):
            with self.subTest(label):
                self.assertIsNone(self.plan(shared=shared))
        self.assertIsNone(self.plan(entry=[]))
        self.assertIsNone(self.plan(entry=self.profile.lobby_entry * 2))
        self.assertIsNone(self.plan(entry=[{"name": "x", "key": "esc", "wait": 0}]))

    def test_plan_refuses_ratings_that_cannot_be_read_back(self):
        for bad in ("", "abc", "65 00", "-1", "11250", "65.0"):
            with self.subTest(bad):
                self.assertIsNone(self.plan(rating=bad))
        self.assertIsNotNone(self.plan(rating="0"))
        self.assertIsNotNone(self.plan(rating="9999"))


class ProfileTests(unittest.TestCase):
    def test_entry_loads_and_is_not_a_routine(self):
        p = profiles.Profile("16x9")
        self.assertEqual(len(p.lobby_entry), 1)
        self.assertEqual(p.lobby_entry[0]["click"], (1600, 641))
        self.assertNotIn("lobby_smelt_entry", p.routines)

    def test_entry_scales_with_the_screen(self):
        q = profiles.Profile("16x9").fit((1280, 720))
        self.assertEqual(q.lobby_entry[0]["click"], (1067, 427))

    def test_entry_survives_a_save(self):
        p = profiles.Profile("16x9")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "t").mkdir()
            with patch.object(profiles, "PROFILES", root):
                src = ROOT / "profiles" / "16x9" / "profile.json"
                (root / "t" / "profile.json").write_bytes(src.read_bytes())
                a = profiles.Profile("t")
                a.save()
                b = profiles.Profile("t")
        self.assertEqual(b.lobby_entry, p.lobby_entry)
        self.assertEqual(b.routines, p.routines)

    def test_profile_without_the_entry_still_loads(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "t").mkdir()
            (root / "t" / "profile.json").write_text('{"screen": [1920, 1080], "click_at": {}, "routines": {}}',
                                                     encoding="utf-8")
            with patch.object(profiles, "PROFILES", root):
                self.assertEqual(profiles.Profile("t").lobby_entry, [])


class SettingTests(unittest.TestCase):
    def test_setting_is_off_by_default(self):
        self.assertIs(settings.WAVE_CHRONO_LOBBY_SMELT, False)

    def test_settings_file_reads_it_as_a_plain_bool(self):
        from bloodhunt import settings_file as sf
        text = (ROOT / "bloodhunt" / "settings.py").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        _, parsed = sf.parse(text)
        sf.check_kinds(parsed)
        self.assertIs(parsed["WAVE_CHRONO_LOBBY_SMELT"].value, False)


def obs(stage_screen="unknown"):
    return NS(event="absent", lobby=True, reward_popup=False)


class FlowHandoffTests(unittest.TestCase):
    def verified_flow(self, handoff=True):
        f = ChronoFlow(0, storage_handoff=handoff)
        f.claim_verified = True
        f.stage = "await_match"
        f.since = 0
        f.last = 0
        return f

    def feed(self, f, t, warning):
        return f.observe(t, obs(), storage_warning=warning)

    def test_two_samples_after_a_verified_claim_hand_off_without_error(self):
        f = self.verified_flow()
        self.assertIsNone(self.feed(f, .5, True))
        self.assertEqual(f.stage, "await_match")
        self.assertIsNone(self.feed(f, 1., True))
        self.assertEqual((f.stage, f.error), ("storage_handoff", None))
        self.assertIsNone(self.feed(f, 1.5, True))                      # finished: no further observation acts
        self.assertEqual(f.stage, "storage_handoff")

    def test_one_sample_is_not_enough_and_the_streak_resets(self):
        f = self.verified_flow()
        self.feed(f, .5, True)
        self.feed(f, 1., False)
        self.feed(f, 1.5, True)
        self.assertEqual(f.stage, "await_match")
        self.assertIsNone(f.error)

    def test_without_the_flag_one_sample_aborts_as_before(self):
        f = self.verified_flow(handoff=False)
        self.feed(f, .5, True)
        self.assertEqual((f.stage, f.error), ("stopped", "storage warning; lobby smelting path not verified"))

    def test_before_a_verified_claim_the_flag_changes_nothing(self):
        for stage in ("summary", "open_event", "claim", "verify", "leave_event", "start", "await_match"):
            with self.subTest(stage):
                f = ChronoFlow(0, storage_handoff=True)
                f.stage, f.since, f.last = stage, 0, 0
                self.feed(f, .5, True)
                self.assertEqual(f.stage, "stopped")

    def test_after_a_claim_only_the_start_stages_hand_off(self):
        for stage, handed in (("leave_event", False), ("start", True), ("await_match", True)):
            with self.subTest(stage):
                f = ChronoFlow(0, storage_handoff=True)
                f.claim_verified = True
                f.stage, f.since, f.last = stage, 0, 0
                self.feed(f, .5, True)
                self.feed(f, 1., True)
                self.assertEqual(f.stage == "storage_handoff", handed)
                self.assertEqual(f.stage == "stopped", not handed)

    def test_the_warning_must_be_seen_in_the_lobby(self):
        f = self.verified_flow()
        f.observe(.5, NS(event="absent", lobby=False, reward_popup=False), storage_warning=True)
        self.assertEqual((f.stage, f.error), ("stopped", "storage warning; lobby smelting path not verified"))

    def test_timeouts_and_gaps_still_apply_while_the_warning_is_seen(self):
        f = self.verified_flow()
        self.feed(f, .5, True)
        self.feed(f, 5., True)                                          # a 4.5 s gap
        self.assertEqual((f.stage, f.error), ("stopped", "observation gap"))


class RunnerGateTests(unittest.TestCase):
    """routines._run_guarded with verified steps: nothing is clicked on an unconfirmed screen, nothing after a refusal."""
    def run_steps(self, steps, verdicts, verifier=True, guard_ok=True):
        clock = NS(now=0., monotonic=lambda: clock.now, sleep=lambda s: setattr(clock, "now", clock.now + s))
        events = []
        asked = []

        class V:
            reason = "stub"

            def check(self, names):
                asked.append(tuple(names))
                return verdicts.get(tuple(names), True) if not callable(verdicts) else verdicts(names)

        inputs = NS(click=lambda x, y: events.append(("click", x, y)), press=lambda k: events.append(("press", k)),
                    key_for=lambda ch: ch)
        screen = NS(size=(1920, 1080), to_screen=lambda p: tuple(p), grab=lambda: None)
        with patch.object(routines, "time", clock), patch.object(routines, "inputs", inputs),                 patch.object(routines, "winapi", NS(mouse_down=lambda: False)),                 patch.object(routines, "log", lambda *_: None),                 patch.object(routines, "check_typing", lambda *_: None):
            result = routines.run_guarded("storage_full", steps, screen, lambda: guard_ok,
                                          verifier=V() if verifier else None)
        return result, events, asked

    STEPS = [
        {"name": "A", "click": (1, 1), "wait": 0.1, "after": ("hero_page",), "within": 2.0},
        {"name": "B", "click": (2, 2), "wait": 0.1, "before": ("deselect_all",)},
        {"name": "C", "click": (3, 3), "wait": 0.1},
    ]

    def test_all_screens_confirmed_runs_every_step(self):
        result, events, asked = self.run_steps(self.STEPS, {})
        self.assertTrue(result)
        self.assertEqual([e[1] for e in events], [1, 2, 3])
        self.assertEqual(asked, [("hero_page",), ("deselect_all",)])

    def test_an_unconfirmed_after_screen_stops_before_the_next_click(self):
        result, events, _ = self.run_steps(self.STEPS, {("hero_page",): False})
        self.assertFalse(result)
        self.assertEqual([e[1] for e in events], [1])              # A was clicked; nothing after the refusal

    def test_an_unconfirmed_before_screen_means_the_step_is_never_clicked(self):
        result, events, _ = self.run_steps(self.STEPS, {("deselect_all",): False})
        self.assertFalse(result)
        self.assertEqual([e[1] for e in events], [1])

    def test_the_after_screen_gets_its_ceiling_and_no_more(self):
        asked_at = []
        clock_probe = {}

        def verdicts(names):
            return False
        result, events, asked = self.run_steps(self.STEPS, verdicts)
        self.assertFalse(result)
        self.assertEqual(len(asked), 9)                            # 2 s at a 0.25 s poll, then it gives up
        self.assertEqual(len(events), 1)

    def test_a_late_screen_is_accepted_within_its_ceiling(self):
        seen = {"n": 0}

        def verdicts(names):
            if names == ("hero_page",):
                seen["n"] += 1
                return seen["n"] >= 4
            return True
        result, events, _ = self.run_steps(self.STEPS, verdicts)
        self.assertTrue(result)
        self.assertEqual(len(events), 3)

    def test_steps_that_need_verification_fail_closed_without_a_verifier(self):
        result, events, _ = self.run_steps(self.STEPS, {}, verifier=False)
        self.assertFalse(result)
        self.assertEqual([e[1] for e in events], [1])

    def test_the_guard_failing_while_waiting_for_a_screen_stops_the_routine(self):
        result, events, _ = self.run_steps([dict(self.STEPS[0], before=("hero_page",))], {}, guard_ok=False)
        self.assertFalse(result)
        self.assertEqual(events, [])

    def test_steps_without_gate_keys_run_exactly_as_before_even_with_a_verifier(self):
        plain = [{"name": "A", "click": (1, 1), "wait": 0.1}, {"name": "B", "key": "space", "wait": 0.1}]
        result, events, asked = self.run_steps(plain, {})
        self.assertTrue(result)
        self.assertEqual((events, asked), ([("click", 1, 1), ("press", "space")], []))
        result, events, asked = self.run_steps(plain, {}, verifier=False)
        self.assertTrue(result)


BANNER = frame(Phase.UNKNOWN, screen="unknown", markers=("storage",))
BANNER.chrono = cs.obs(lobby=True, solo=True)
CLAIM_TO_START = cs.FULL_CLAIM[:-3]                                     # ends with the START observations
WITH_BANNER = CLAIM_TO_START + [BANNER] * 2 + [cs.MATCH_FOUND] * 3        # the flow consumes the two samples


def run(frames, **kw):
    with patch.object(__import__("scripts.chrono_detector", fromlist=["x"]).ChronoDetector, "load",
                      classmethod(lambda cls, path: NS(classify=lambda image: getattr(image, "chrono", cs.obs())))):
        return RuntimeFixture(cs.LEAD + frames, chrono=True, replay=True, trace=False, storage=True, **kw).run()


class RuntimeHandoffTests(unittest.TestCase):
    def test_setting_off_keeps_the_protective_stop_and_runs_nothing(self):
        f = run(WITH_BANNER)
        self.assertIn("storage warning; lobby smelting path not verified", f.termination())
        self.assertEqual(f.routine_calls, [])

    def test_setting_on_runs_one_verified_lobby_routine_and_waits_for_the_match(self):
        f = run(WITH_BANNER, lobby={})
        self.assertEqual(len(f.routine_calls), 1)
        steps, verifier = f.routine_steps[0], f.verifiers[0]
        self.assertIsNotNone(verifier)
        self.assertEqual(steps[0]["name"], "Lobby PREPARE")
        self.assertNotIn("Confirm smelt", [s["name"] for s in steps])
        self.assertNotIn("Reopen filter", [s["name"] for s in steps])     # no extra navigation (BUG-009 owns the heading check)
        self.assertEqual(f.count("storage_handoff", "chrono"), 1)
        self.assertEqual(f.count("attempt", "storage_full"), 1)
        self.assertEqual(f.count("sequence_done", "storage_full"), 1)
        self.assertEqual(f.count("acknowledged", "storage_full"), 1)      # the next match was recognised
        self.assertNotIn("storage warning", f.termination())
        self.assertEqual(f.status.stats["storage_full routines"], 1)

    def test_a_long_lobby_routine_does_not_trip_the_observation_gap(self):
        # The real routine takes about 20 s (A10 overnight session: it ran to its last step, then aborted on the gap check).
        f = run(WITH_BANNER, lobby={}, routine_seconds=20.)
        self.assertEqual(f.count("sequence_done", "storage_full"), 1)
        self.assertEqual(f.count("acknowledged", "storage_full"), 1)      # the next match was recognised afterwards
        self.assertNotIn("observation gap", f.termination())
        self.assertEqual(f.termination(), "ABORTED: operator stop.")      # the fixture's end of frames, nothing else

    def test_a_genuine_stall_after_the_lobby_routine_still_aborts(self):
        # The watchdog stays: after the routine, a stall of more than 2.5 s between observations is still aborted.
        first_after = len(cs.LEAD) + len(CLAIM_TO_START) + 2             # the first next-match frame after the routine
        f = run(WITH_BANNER, lobby={}, routine_seconds=20., stall={first_after: 3.})
        self.assertEqual(f.count("sequence_done", "storage_full"), 1)
        self.assertEqual(f.termination(), "ABORTED: observation gap.")

    def test_one_banner_sample_does_not_start_anything(self):
        frames = CLAIM_TO_START + [BANNER] + [cs.lobby(lobby=True, solo=True)] + [cs.MATCH_FOUND] * 3
        f = run(frames, lobby={})
        self.assertEqual(f.routine_calls, [])
        self.assertNotIn("storage warning", f.termination())

    def test_a_failed_safety_check_stops_the_run_and_saves_the_frame(self):
        f = run(WITH_BANNER, lobby={"routine_ok": False})
        self.assertEqual(len(f.routine_calls), 1)
        self.assertIn("lobby smelting stopped at a safety check", f.termination())
        self.assertEqual(f.count("sequence_done", "storage_full"), 0)

    def test_missing_screen_images_leave_the_protective_stop_in_place(self):
        f = run(WITH_BANNER, lobby={"gates": False})
        self.assertEqual(f.routine_calls, [])
        self.assertIn("storage warning; lobby smelting path not verified", f.termination())
        self.assertTrue(any("unavailable" in line for line in f.app_logs))

    def test_a_second_warning_after_the_routine_stops_the_run(self):
        frames = CLAIM_TO_START + [BANNER] * 2 + [BANNER] * 3          # the banner is still there after the routine
        f = run(frames, lobby={})
        self.assertEqual(len(f.routine_calls), 1)
        self.assertIn("storage warning after launch, repeat routine, or smelting disabled", f.termination())

    def test_the_session_cap_is_one(self):
        from bloodhunt import wave_runtime
        self.assertEqual(wave_runtime.LOBBY_SMELT_SESSION_CAP, 1)

    def test_with_the_cap_reached_the_run_stops_and_runs_no_routine(self):
        from bloodhunt import wave_runtime
        with patch.object(wave_runtime, "LOBBY_SMELT_SESSION_CAP", 0):
            f = run(WITH_BANNER, lobby={})
        self.assertEqual(f.routine_calls, [])
        self.assertIn("lobby smelting was already used this session", f.termination())


if __name__ == "__main__":
    unittest.main()
