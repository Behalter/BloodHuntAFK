"""Feature #7: guarded startup adoption, the first input-capable transition (default OFF).

tests/golden_adopt_equivalence.json was taken from the runtime BEFORE the adoption wiring. With WAVE_STARTUP_ADOPT
off or unset every scenario must match it exactly. With it on, only a final summary with a verified victory, an
active One More Round button and no Chrono reward that could be bypassed may lead to ONE click, handed to the
runtime's existing next-match wait; every other scenario must still match the golden.
"""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from tests import startup_scenarios as ss
except ImportError:
    import startup_scenarios as ss

from scripts import startup_adopter as sa
from scripts import startup_classifier as sc
from scripts.lifecycle_timeline import combine

GOLDEN = Path(__file__).with_name("golden_adopt_equivalence.json")
ROOT = Path(__file__).resolve().parent.parent
CLICKING = ("adopt_summary_chrono_off", "adopt_results_then_summary_chrono_off", "adopt_pause_on_the_summary",
            "adopt_summary_then_second_summary_storage_free", "adopt_focus_loss_after_the_first_stable_sample",
            "adopt_stop_after_the_first_stable_sample", "adopt_progression_results_summary",
            "adopt_summary_alternating_with_results", "adopt_summary_with_an_unknown_gap",
            "adopt_pause_inside_the_summary_run", "adopt_a_long_summary", "adopt_summary_chrono_on")
NO_CLICK = [n for n in ss.ADOPT_SCENARIOS if n not in CLICKING]


def golden(name):
    g = json.loads(GOLDEN.read_text(encoding="utf-8"))[name]
    g.pop("classify_calls", None)
    return g


def norm(snapshot):
    snap = json.loads(json.dumps(snapshot))
    snap.pop("classify_calls", None)
    return snap


def rows(f, intent="startup", status=None):
    return [r for r in f.events if r["intent"] == intent and (status is None or r["status"] == status)]


def summary_decision(f):
    """The last adoption decision taken while the game showed the final summary."""
    return [r for r in rows(f, status="adopt_decision") if "state=final_summary" in r["details"]][-1]["details"]


class OffEquivalenceTests(unittest.TestCase):
    def test_setting_off_or_unset_matches_the_pre_change_runtime_in_every_scenario(self):
        for name in ss.ADOPT_SCENARIOS:
            for setting in (None, False):
                with self.subTest((name, setting)):
                    self.assertEqual(norm(ss.snapshot_pause(name, None) if setting is None else norm_with(name, setting)),
                                     golden(name))
                    self.assertEqual(rows(ss.run(name, None, setting)), [])

    def test_the_setting_is_off_by_default(self):
        import bloodhunt.settings as settings
        self.assertIs(settings.WAVE_STARTUP_ADOPT, False)


def norm_with(name, adopt):
    snap = ss.snapshot(name, None, adopt)
    f = ss.run(name, None, adopt)
    snap["pause_log"] = [list(p) for p in f.pause_log]
    return snap


class NoClickTests(unittest.TestCase):
    def test_every_scenario_that_must_not_click_matches_the_golden_with_the_setting_on(self):
        for name in NO_CLICK:
            with self.subTest(name):
                self.assertEqual(norm(norm_with(name, True)), golden(name))

    def test_none_of_them_clicks_presses_or_counts_an_adopted_replay(self):
        for name in NO_CLICK:
            f = ss.run(name, None, True)
            with self.subTest(name):
                self.assertEqual((f.clicks, f.presses[:0]), ([], []))
                self.assertEqual(f.status.stats.get("adopted replays", 0), 0)

    def test_chrono_on_with_an_unknown_event_replays_once_and_says_the_window_was_unobserved(self):
        f = ss.run("adopt_summary_chrono_on", None, True)          # S1c: was a hold in S1 and S1b
        self.assertEqual(len(f.clicks), 1)
        last = summary_decision(f)
        self.assertIn("chrono_window_unobserved", last)
        self.assertIn("collecting=yes", last)
        self.assertIn("chrono_window=unobserved", last)

    def test_a_card_on_the_results_screens_is_never_skipped_because_nothing_latched_it_while_unarmed(self):
        f = ss.run("adopt_results_with_card_then_summary_chrono_on", None, True)
        self.assertEqual(f.clicks, [])
        self.assertIn("mode=hold_for_operator", summary_decision(f))

    def test_no_victory_header_means_no_adoption_even_with_an_active_button(self):
        f = ss.run("adopt_summary_without_victory_header", None, True)
        self.assertEqual(f.clicks, [])
        self.assertTrue(all("victory_frames=0" in r["details"] for r in rows(f, status="adopt_decision")))

    def test_an_inactive_button_waits_and_never_clicks(self):
        f = ss.run("adopt_summary_without_active_button", None, True)
        self.assertEqual(f.clicks, [])
        self.assertIn("waiting for an active One More Round", summary_decision(f))

    def test_a_flickering_summary_never_settles(self):
        self.assertEqual(ss.run("adopt_summary_flicker", None, True).clicks, [])

    def test_focus_loss_and_stop_end_the_session_as_before_without_a_click(self):
        for name in ("adopt_focus_loss_on_the_summary", "adopt_stop_on_the_summary"):
            f = ss.run(name, None, True)
            with self.subTest(name):
                self.assertEqual(f.clicks, [])
                self.assertEqual(f.termination(), golden(name)["termination"])


class ExactSummaryGuardTests(unittest.TestCase):
    """S1b: the click needs three fresh, CONSECUTIVE final-summary samples spanning at least 1.0 s. The classifier's
    own stability is shared by the whole post-match family, so progression and results could satisfy it and let the
    first summary sample click (S1 session 20261201_085519_078: first summary sample 3.532 s, click 3.990 s)."""
    HEADER = ("summary", "victory_header")

    @staticmethod
    def row(t, screen, markers):
        return combine(t, "unknown", "unknown", screen, markers)

    def adopter(self):
        return sa.StartupAdopter(False)

    def feed(self, adopter, screen, markers, times, focus_ok=True, provider=None):
        out = []
        for t in times:
            out.append(adopter.step(t, self.row(t, screen, markers), provider or (lambda: ("t", .99, (1, 1))), focus_ok=focus_ok))
        return out

    # -- the S1 session ----------------------------------------------------------------------------------------------
    def test_the_s1_session_timestamps_no_longer_click_on_the_first_summary_sample(self):
        """progression, results, then the first summary sample at 3.532 s (the click was at 3.990 s). The samples before
        the summary are reconstructed at the runtime's roughly half-second cadence; the two summary times are reported."""
        a = self.adopter()
        steps = []
        for t, screen, markers in ((1.510, "progression", ("acquired", "victory_header")),
                                   (2.012, "progression", ("acquired", "victory_header")),
                                   (2.521, "results", ("victory_header",)), (3.030, "results", ("victory_header",)),
                                   (3.532, "final_summary", self.HEADER), (3.990, "final_summary", self.HEADER),
                                   (4.520, "final_summary", self.HEADER), (5.020, "final_summary", self.HEADER)):
            steps.append((t, a.step(t, self.row(t, screen, markers), lambda: ("t", .99, (1, 1)))))
        actions = {t: s.action for t, s in steps}
        self.assertEqual(actions[3.532], "")
        self.assertEqual(actions[3.990], "")                       # where S1 clicked
        self.assertEqual(actions[4.520], "")                       # three samples but only 0.988 s
        self.assertEqual(actions[5.020], "guarded_replay")         # four samples over 1.488 s

    def test_the_family_wide_stability_was_already_satisfied_while_the_exact_guard_was_not(self):
        """The mechanism of the defect: the classifier called the state stable at the first summary samples."""
        a = self.adopter()
        for t, screen, markers in ((1.510, "progression", ("acquired", "victory_header")), (2.012, "progression", ("acquired", "victory_header")),
                                   (2.521, "results", ("victory_header",)), (3.030, "results", ("victory_header",))):
            a.step(t, self.row(t, screen, markers), lambda: None)
        step = a.step(3.532, self.row(3.532, "final_summary", self.HEADER), lambda: ("t", .99, (1, 1)))
        self.assertTrue(a.observer.assess().stable)                # the post-match family had been stable for seconds
        self.assertEqual(len(a.summary_run), 1)                    # but only one exact summary sample existed
        self.assertEqual(step.action, "")

    # -- the exact-state rule --------------------------------------------------------------------------------------------
    def test_three_samples_over_less_than_a_second_do_not_qualify_and_exactly_a_second_does(self):
        a = self.adopter()
        self.assertFalse(any(s.action for s in self.feed(a, "final_summary", self.HEADER, (0., .49, .98))))
        b = self.adopter()
        steps = self.feed(b, "final_summary", self.HEADER, (0., .5, 1.0))
        self.assertEqual([s.action for s in steps], ["", "", "guarded_replay"])

    def test_two_samples_never_qualify_however_long_they_last(self):
        a = self.adopter()
        self.assertFalse(any(s.action for s in self.feed(a, "final_summary", self.HEADER, (0., 2.4))))

    def test_two_exact_samples_a_second_apart_do_not_qualify_even_when_the_post_match_family_is_stable(self):
        """The family-wide stability is already satisfied by the results frames; only the exact count is short."""
        a = self.adopter()
        self.feed(a, "results", ("victory_header",), (0., .5))
        steps = self.feed(a, "final_summary", self.HEADER, (1.0, 2.2))
        self.assertTrue(a.observer.assess().stable)
        self.assertEqual((len(a.summary_run), a.victory_streak), (2, 4))
        self.assertFalse(any(s.action for s in steps))

    def test_every_other_state_restarts_the_count(self):
        others = (("results", ("victory_header",)), ("progression", ("acquired", "victory_header")),
                  ("mvp", ("mvp",)), ("victory_banner", ("victory_banner",)), ("unknown", ()),
                  ("match_found", ("match_found",)), ("hero_selection", ("hero_mode",)))
        for screen, markers in others:
            a = self.adopter()
            self.feed(a, "final_summary", self.HEADER, (0., .5))
            self.feed(a, screen, markers, (1.,))
            steps = self.feed(a, "final_summary", self.HEADER, (1.5, 2.0))
            with self.subTest(screen):
                self.assertEqual(len(a.summary_run), 2)
                self.assertFalse(any(s.action for s in steps))

    def test_conflicting_evidence_restarts_the_count(self):
        a = self.adopter()
        self.feed(a, "final_summary", self.HEADER, (0., .5))
        a.step(1., combine(1., "combat", "ready", "mvp", ("mvp",)), lambda: None)         # screen and phase disagree
        self.assertEqual(a.summary_run, [])

    def test_a_sampling_gap_or_a_clock_reset_restarts_the_count(self):
        a = self.adopter()
        self.feed(a, "final_summary", self.HEADER, (0., .5))
        steps = self.feed(a, "final_summary", self.HEADER, (.5 + sc.MAX_SAMPLE_GAP + .1,))
        self.assertEqual((len(a.summary_run), steps[0].action), (1, ""))
        b = self.adopter()
        self.feed(b, "final_summary", self.HEADER, (5., 5.5))
        self.feed(b, "final_summary", self.HEADER, (1.,))
        self.assertEqual(b.summary_run, [1.])

    def test_a_pause_restarts_the_count(self):
        a = self.adopter()
        self.feed(a, "final_summary", self.HEADER, (0., .5))
        a.note_pause(.8)
        self.assertEqual(a.summary_run, [])
        steps = self.feed(a, "final_summary", self.HEADER, (1., 1.5))
        self.assertFalse(any(s.action for s in steps))
        self.assertEqual(self.feed(a, "final_summary", self.HEADER, (2.,))[0].action, "guarded_replay")

    def test_a_focus_loss_restarts_the_count(self):
        a = self.adopter()
        self.feed(a, "final_summary", self.HEADER, (0., .5))
        self.feed(a, "final_summary", self.HEADER, (1.,), focus_ok=False)
        self.assertEqual(a.summary_run, [])
        self.assertFalse(any(s.action for s in self.feed(a, "final_summary", self.HEADER, (1.5, 2.0))))

    def test_a_flickering_summary_never_qualifies_and_the_third_consecutive_sample_does(self):
        a = self.adopter()
        flicker = []
        for i in range(12):
            t = i * .5
            screen, markers = ("final_summary", self.HEADER) if i % 2 == 0 else ("results", ("victory_header",))
            flicker.append(a.step(t, self.row(t, screen, markers), lambda: ("t", .99, (1, 1))).action)
        self.assertEqual(set(flicker), {""})
        steps = self.feed(a, "final_summary", self.HEADER, (6., 6.5, 7.))
        self.assertEqual([s.action for s in steps], ["", "", "guarded_replay"])

    # -- the other guards are kept, and kept separate ---------------------------------------------------------------------
    def test_three_exact_summary_samples_are_not_enough_without_the_victory_header(self):
        a = self.adopter()
        steps = self.feed(a, "final_summary", ("summary",), (0., .5, 1., 1.5, 2.))
        self.assertFalse(any(s.action for s in steps))
        self.assertGreaterEqual(len(a.summary_run), 3)
        self.assertEqual(a.victory_streak, 0)

    def test_the_button_check_waits_for_the_exact_guard_and_a_late_button_clicks_without_a_fresh_count(self):
        calls = []
        state = {"active": False}

        def provider():
            calls.append(1)
            return ("t", .99, (1, 1)) if state["active"] else None
        a = self.adopter()
        self.feed(a, "final_summary", self.HEADER, (0., .5), provider=provider)
        self.assertEqual(calls, [])                                    # not asked before the guard holds
        self.assertEqual(self.feed(a, "final_summary", self.HEADER, (1.,), provider=provider)[0].action, "")
        self.assertEqual(len(calls), 1)                                # guard holds, the button is not active yet
        state["active"] = True
        self.assertEqual(self.feed(a, "final_summary", self.HEADER, (1.5,), provider=provider)[0].action, "guarded_replay")

    def test_the_click_is_still_bounded_to_one(self):
        a = self.adopter()
        steps = self.feed(a, "final_summary", self.HEADER, [i * .5 for i in range(12)])
        first = next(i for i, s in enumerate(steps) if s.action)
        self.assertEqual(first, 2)
        a.note_click(1.)
        self.assertFalse(any(s.action for s in self.feed(a, "final_summary", self.HEADER, [6. + i * .5 for i in range(6)])))

    def test_the_decision_rows_report_the_exact_summary_count(self):
        a = self.adopter()
        rows_ = [r for s in self.feed(a, "final_summary", self.HEADER, (0., .5, 1.)) for r in s.rows]
        self.assertTrue(rows_)
        self.assertTrue(all("summary_samples=" in d for _, d in rows_))
        self.assertIn("summary_samples=3", rows_[-1][1])

    # -- mocked runtime --------------------------------------------------------------------------------------------------
    def attempt_seconds(self, f):
        return float(next(r["seconds"] for r in f.events if r["intent"] == "replay" and r["status"] == "attempt"))

    def first_summary_seconds(self, f):
        return float(next(s["seconds"] for s in f.samples if s["screen"] == "final_summary"))

    def test_runtime_progression_results_summary_clicks_on_the_third_summary_frame_not_the_first(self):
        f = ss.run("adopt_progression_results_summary", None, True)
        self.assertEqual([c[0] for c in f.clicks], [7])                         # frames 5, 6, 7 are the summary
        self.assertGreaterEqual(self.attempt_seconds(f) - self.first_summary_seconds(f), 1.0)
        self.assertEqual(f.status.stats.get("adopted replays"), 1)

    def test_runtime_alternating_summary_and_results_clicks_only_after_three_in_a_row(self):
        f = ss.run("adopt_summary_alternating_with_results", None, True)
        self.assertEqual([c[0] for c in f.clicks], [9])                         # frames 7, 8, 9 are consecutive summaries
        self.assertEqual(len(f.clicks), 1)

    def test_runtime_an_unknown_frame_restarts_the_count(self):
        f = ss.run("adopt_summary_with_an_unknown_gap", None, True)
        self.assertEqual([c[0] for c in f.clicks], [6])                         # frames 4, 5, 6 after the gap at frame 3

    def test_runtime_two_summary_samples_between_results_never_click(self):
        f = ss.run("adopt_two_summary_samples_between_results", None, True)
        self.assertEqual((f.clicks, f.status.stats.get("adopted replays", 0)), ([], 0))
        self.assertEqual(f.termination(), golden("adopt_two_summary_samples_between_results")["termination"])

    def test_runtime_a_pause_inside_the_run_restarts_it(self):
        f = ss.run("adopt_pause_inside_the_summary_run", None, True)
        self.assertEqual([c[0] for c in f.clicks], [7])                         # pause after frame 4, then frames 5, 6, 7
        self.assertEqual([list(p) for p in f.pause_log], golden("adopt_pause_inside_the_summary_run")["pause_log"])
        resumed = float(next(r["seconds"] for r in f.events if r["status"] == "resume"))
        self.assertGreaterEqual(self.attempt_seconds(f) - resumed, 1.0)

    def test_runtime_a_long_summary_clicks_exactly_once(self):
        f = ss.run("adopt_a_long_summary", None, True)
        self.assertEqual(([c[0] for c in f.clicks], f.status.stats.get("adopted replays")), ([3], 1))

    def test_runtime_a_focus_loss_or_stop_before_the_third_sample_never_clicks(self):
        for name in ("adopt_focus_loss_on_the_summary", "adopt_stop_on_the_summary"):
            self.assertEqual(ss.run(name, None, True).clicks, [], name)

    def test_the_new_scenarios_match_the_pre_correction_golden_with_adoption_off(self):
        for name in ("adopt_progression_results_summary", "adopt_summary_alternating_with_results",
                     "adopt_summary_with_an_unknown_gap", "adopt_two_summary_samples_between_results",
                     "adopt_pause_inside_the_summary_run", "adopt_a_long_summary"):
            for setting in (None, False):
                with self.subTest((name, setting)):
                    self.assertEqual(norm(norm_with(name, setting)), golden(name))


class GuardedReplayTests(unittest.TestCase):
    def test_a_stable_verified_summary_with_chrono_off_clicks_exactly_once(self):
        f = ss.run("adopt_summary_chrono_off", None, True)
        self.assertEqual(len(f.clicks), 1)
        self.assertEqual(f.presses, [])                                    # no key press: the click is the only input
        self.assertGreaterEqual(f.clicks[0][0], 3)                         # not before three settled samples

    def test_it_is_counted_as_an_adopted_replay_and_never_as_a_match_or_a_victory(self):
        f = ss.run("adopt_summary_chrono_off", None, True)
        stats = dict(f.status.stats)
        self.assertEqual(stats.get("adopted replays"), 1)
        self.assertEqual(stats.get("click_one_more_round"), 1)
        for key in ("victories", "matches", "chrono claims"):
            self.assertNotIn(key, stats)
        self.assertEqual(f.count("match_complete"), 0)

    def test_the_replay_row_keeps_its_legacy_phrase_and_says_adopted_partial(self):
        f = ss.run("adopt_summary_chrono_off", None, True)
        [r] = rows(f, "replay", "attempt")
        self.assertTrue(r["details"].startswith("original template score="))
        for part in ("adopted_partial", "startup adoption", "victory_frames=", "chrono=off", "chrono_event=unknown"):
            self.assertIn(part, r["details"])
        self.assertNotIn(",", r["details"])

    def test_the_hand_off_is_the_runtimes_existing_next_match_wait(self):
        f = ss.run("adopt_summary_chrono_off", None, True)
        self.assertEqual(f.count("acknowledged", "replay"), 1)             # match_found after the click, the normal path
        self.assertEqual(f.termination(), golden("adopt_summary_chrono_off")["termination"])

    def test_it_also_clicks_after_a_watched_results_flow_when_chrono_is_off(self):
        f = ss.run("adopt_results_then_summary_chrono_off", None, True)
        self.assertEqual((len(f.clicks), f.status.stats.get("adopted replays")), (1, 1))

    def test_a_pause_on_the_summary_restarts_settling_and_the_click_comes_after_the_resume(self):
        f = ss.run("adopt_pause_on_the_summary", None, True)
        self.assertEqual(len(f.clicks), 1)
        self.assertGreater(f.clicks[0][0], 3)
        self.assertEqual([list(p) for p in f.pause_log], golden("adopt_pause_on_the_summary")["pause_log"])
        resumed = float(next(r["seconds"] for r in f.events if r["status"] == "resume"))
        clicked = float(rows(f, "replay", "attempt")[0]["seconds"])
        self.assertGreaterEqual(clicked - resumed, 1.0)                    # a fresh three-sample, one-second settle

    def test_there_is_only_one_adoption_click_per_session(self):
        f = ss.run("adopt_summary_then_second_summary_storage_free", None, True)
        self.assertEqual((len(f.clicks), f.status.stats.get("adopted replays")), (1, 1))

    def test_the_observed_screens_and_the_key_presses_are_unchanged_and_exactly_one_click_is_added(self):
        """Timing after the click shifts by a tick (the runtime's own `continue`), so compare content, not seconds."""
        def content(snap):
            return [[m, screen, rune, reason] for m, _, screen, rune, reason in snap["samples"]]
        for name in CLICKING[:2]:
            snap, want = norm(norm_with(name, True)), golden(name)
            with self.subTest(name):
                self.assertEqual(content(snap), content(want))
                self.assertEqual(snap["presses"], want["presses"])
                self.assertEqual(len(snap["clicks"]), len(want["clicks"]) + 1)
                extra = [e for e in snap["events"] if e[2] == "replay"]
                self.assertEqual([e[3] for e in extra], ["attempt", "acknowledged"])

    def test_a_focus_loss_or_stop_right_after_the_first_stable_sample_still_ends_the_session_as_before(self):
        for name in ("adopt_focus_loss_after_the_first_stable_sample", "adopt_stop_after_the_first_stable_sample"):
            f = ss.run(name, None, True)
            with self.subTest(name):
                self.assertEqual(len(f.clicks), 1)                        # every guard held on that tick
                self.assertEqual(f.clicks[0][0], 3)                       # the first tick the summary is stable
                self.assertEqual(f.termination(), golden(name)["termination"])

    def test_the_shadow_and_the_adopter_can_run_together(self):
        f = ss.run("adopt_summary_chrono_off", True, True)
        self.assertEqual(len(f.clicks), 1)
        summary = [r for r in rows(f, status="summary")]
        self.assertEqual(len(summary), 1)
        self.assertIn("ended_by=adopted_replay", summary[0]["details"])


class ChronoSettingTests(unittest.TestCase):
    """The core bot must not be blocked by an event that is not running; a possible reward must not be skipped."""

    def test_chrono_setting_off_is_the_declaration_that_nothing_is_collected(self):
        self.assertEqual(len(ss.run("adopt_summary_chrono_off", None, True).clicks), 1)

    def test_chrono_setting_on_no_longer_holds_an_unobserved_summary(self):          # S1c
        self.assertEqual(len(ss.run("adopt_summary_chrono_on", None, True).clicks), 1)


class ContainmentTests(unittest.TestCase):
    def test_a_failing_adopter_never_changes_the_run(self):
        for name in ("adopt_summary_chrono_off", "adopt_summary_chrono_on", "adopt_start_in_preparation"):
            with self.subTest(name), patch.object(sa.StartupAdopter, "step", side_effect=RuntimeError("injected")):
                f = ss.run(name, None, True)
                snap = norm(norm_with(name, True))
                self.assertEqual(snap, golden(name))
                self.assertEqual(f.clicks, [])
                self.assertEqual([m for m in f.app_logs if m.startswith("startup adoption disabled")],
                                 ["startup adoption disabled: RuntimeError"])

    def test_a_failing_pause_hook_is_contained_and_adoption_is_switched_off(self):
        with patch.object(sa.StartupAdopter, "note_pause", side_effect=ValueError("injected")):
            f = ss.run("adopt_pause_on_the_summary", None, True)
        self.assertEqual(f.clicks, [])                                     # disabled by the failure: no later click
        self.assertEqual([list(p) for p in f.pause_log], golden("adopt_pause_on_the_summary")["pause_log"])
        self.assertEqual(f.termination(), golden("adopt_pause_on_the_summary")["termination"])
        self.assertEqual([m for m in f.app_logs if m.startswith("startup adoption disabled")],
                         ["startup adoption disabled: ValueError"])
        self.assertGreaterEqual(sum(1 for r in f.events if r["status"] == "resume"), 1)

    def test_a_failed_click_preflight_aborts_like_the_runtimes_own_replay_preflight(self):
        """A held mouse button makes `click_local` refuse: no click, no counters, the session aborts."""
        f = ss.run("adopt_summary_chrono_off", None, True, mouse_down=True)
        self.assertEqual(f.clicks, [])
        self.assertEqual(f.termination(), "ABORTED: startup replay preflight failed.")
        self.assertEqual(f.status.stats.get("adopted replays", 0), 0)
        self.assertEqual(f.count("attempt", "replay"), 0)

    def test_the_same_held_mouse_button_changes_nothing_when_the_setting_is_off(self):
        f = ss.run("adopt_summary_chrono_off", None, None, mouse_down=True)
        self.assertEqual((f.clicks, f.termination()), ([], "ABORTED: operator stop."))


class AdopterUnitTests(unittest.TestCase):
    @staticmethod
    def feed(adopter, screen, markers, n=1, start=0., provider=None, calls=None):
        steps = []
        for i in range(n):
            if calls is not None:
                calls.append(1)
            row = combine(start + i * .5, "unknown", "unknown", screen, markers)
            steps.append(adopter.step(start + i * .5, row, provider or (lambda: ("t", .99, (1, 1)))))
        return steps

    SUMMARY = ("summary", "victory_header")

    def test_the_victory_rule_is_the_runtimes_own(self):
        f = sa.StartupAdopter.victory_frame
        self.assertTrue(f(combine(0., "unknown", "unknown", "final_summary", self.SUMMARY)))
        self.assertTrue(f(combine(0., "unknown", "unknown", "results", ("victory_header",))))
        self.assertTrue(f(combine(0., "unknown", "unknown", "victory_banner", ("victory_banner",))))
        self.assertFalse(f(combine(0., "unknown", "unknown", "final_summary", ("summary",))))
        self.assertFalse(f(combine(0., "unknown", "unknown", "mvp", ("mvp",))))
        self.assertFalse(f(combine(0., "unknown", "unknown", "unknown", ())))

    def test_the_button_check_runs_only_on_a_stable_verified_summary(self):
        calls = []
        provider = lambda: calls.append(1) or ("t", .99, (1, 1))
        a = sa.StartupAdopter(False)
        self.feed(a, "mvp", ("mvp",), 6, provider=provider)
        self.feed(a, "results", ("victory_header",), 6, start=3., provider=provider)
        self.assertEqual(calls, [])                                        # not a summary
        a = sa.StartupAdopter(False)
        self.feed(a, "final_summary", ("summary",), 8, provider=provider)  # no victory header
        self.assertEqual(calls, [])
        a = sa.StartupAdopter(False)
        self.feed(a, "final_summary", self.SUMMARY, 2, provider=provider)  # not stable yet
        self.assertEqual(calls, [])
        self.feed(a, "final_summary", self.SUMMARY, 3, start=1., provider=provider)
        self.assertTrue(calls)

    def test_two_victory_frames_are_required_even_on_a_settled_summary(self):
        """The summary can be stable (three samples) while the victory header has been seen only once."""
        a = sa.StartupAdopter(False)
        first = self.feed(a, "final_summary", ("summary",), 3)
        self.assertFalse(any(s.action for s in first))
        one = self.feed(a, "final_summary", self.SUMMARY, 1, start=1.5)
        self.assertEqual((one[0].action, a.victory_streak), ("", 1))
        two = self.feed(a, "final_summary", self.SUMMARY, 1, start=2.)
        self.assertEqual((two[0].action, a.victory_streak), ("guarded_replay", 2))

    def test_one_bounded_click_per_session(self):
        a = sa.StartupAdopter(False)
        steps = self.feed(a, "final_summary", self.SUMMARY, 6)
        first = next(s for s in steps if s.action)
        self.assertEqual(first.action, "guarded_replay")
        a.note_click(3.)
        for s in self.feed(a, "final_summary", self.SUMMARY, 6, start=4.):
            self.assertEqual(s.action, "")

    def test_the_chrono_matrix(self):
        for enabled, event, expect in ((False, "unknown", True), (False, "active", True), (True, "inactive", True),
                                       (True, "unknown", True), (True, "active", True)):
            a = sa.StartupAdopter(enabled, event)
            steps = self.feed(a, "final_summary", self.SUMMARY, 8)
            with self.subTest((enabled, event)):
                self.assertEqual(any(s.action for s in steps), expect)

    def test_no_latch_feed_means_no_screen_coverage_ever_counts_while_unarmed(self):
        a = sa.StartupAdopter(True, "active")
        self.feed(a, "mvp", ("mvp",), 3)
        self.feed(a, "results", ("victory_header",), 6, start=1.5)
        steps = self.feed(a, "final_summary", self.SUMMARY, 8, start=5.)
        self.assertTrue(any(s.action for s in steps))              # S1c: an unobserved window is logged, not a hold
        self.assertEqual(steps[-1].decision.coverage, "unobserved")

    def test_a_pause_clears_the_victory_streak_and_the_settling_window(self):
        a = sa.StartupAdopter(False)
        self.feed(a, "final_summary", self.SUMMARY, 2)
        a.note_pause(1.5)
        self.assertEqual(a.victory_streak, 0)
        steps = self.feed(a, "final_summary", self.SUMMARY, 2, start=2.)
        self.assertFalse(any(s.action for s in steps))

    def test_rows_are_deduplicated_capped_and_comma_free(self):
        a = sa.StartupAdopter(True)
        rows_ = []
        for i in range(300):
            row = combine(i * .5, "unknown", "unknown", "final_summary" if i % 2 else "mvp",
                          self.SUMMARY if i % 2 else ("mvp",))
            rows_ += a.step(i * .5, row, lambda: None).rows
        self.assertLessEqual(len(rows_), sa.MAX_ROWS)
        for status, details in rows_:
            self.assertNotIn(",", details)
            self.assertIn("decision_only=yes", details)

    def test_the_module_sends_no_input_and_imports_only_the_machine_and_the_classifier(self):
        import re
        src = (ROOT / "scripts" / "startup_adopter.py").read_text(encoding="utf-8")
        imports = sorted(set(re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M)))
        self.assertEqual(imports, ["dataclasses", "scripts"])
        code = src.split('"""', 2)[2]
        self.assertIsNone(re.search(r"winapi|\binputs\.|\.click\(|\.press\(|ctypes|subprocess", code))

    def test_the_runtime_imports_it_lazily_only_when_the_setting_is_on(self):
        src = (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")
        self.assertEqual(src.count("from scripts.startup_adopter import StartupAdopter"), 1)
        block = src[src.index("from scripts.startup_adopter import StartupAdopter") - 200:
                    src.index("from scripts.startup_adopter import StartupAdopter")]
        self.assertIn("WAVE_STARTUP_ADOPT", block)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------------------------------------------
# S1c: the guarded replay with the Chrono setting ON. Offline, mocked, non-actuating.
# ---------------------------------------------------------------------------------------------------------------
try:
    from tests.chrono_scenarios import CARD as CARD_OBS
except ImportError:                                            # pragma: no cover
    from chrono_scenarios import CARD as CARD_OBS
from scripts import startup_adoption as sad

SUMM_MARKS = ("summary", "victory_header")
HIT = lambda: ("t", .99, (1, 1))


def drive(adopter, seq, provider=HIT, focus_ok=True):
    """seq = [(t, screen, markers, chrono_obs)]; returns the steps."""
    out = []
    for t, screen, markers, o in seq:
        row = combine(t, "unknown", "unknown", screen, markers)
        out.append(adopter.step(t, row, provider, focus_ok=focus_ok, chrono_obs=o))
    return out


def summary_seq(start, n, step=.5, marks=SUMM_MARKS):
    return [(start + i * step, "final_summary", marks, None) for i in range(n)]


class ChronoCompatibleReplayTests(unittest.TestCase):
    EVENTS = ("unknown", "active", "inactive")

    def test_chrono_on_and_off_replay_once_for_every_event_state(self):
        for chrono in (False, True):
            for event in self.EVENTS:
                a = sa.StartupAdopter(chrono, event)
                steps = drive(a, summary_seq(0., 8))
                with self.subTest((chrono, event)):
                    self.assertEqual([i for i, s in enumerate(steps) if s.action][0], 2)   # 3rd sample, 1.0 s span; none before
                    a.note_click(1.5)
                    self.assertFalse(any(s.action for s in drive(a, summary_seq(2., 8))))  # one bounded click

    def test_the_unobserved_window_is_distinguishable_from_a_verified_one_in_diagnostics(self):
        a = sa.StartupAdopter(True, "active")
        steps = drive(a, summary_seq(0., 5))
        click = [s for s in steps if s.action][0]
        self.assertEqual(click.decision.coverage, "unobserved")
        self.assertIn("chrono_window_unobserved", click.decision.reason)
        self.assertIn("reward state is unknown", click.decision.reason)
        for implied in ("forfeit", "lost", "accepted", "missed"):          # no claim that a reward existed or was lost
            self.assertNotIn(implied, click.decision.reason)
            self.assertNotIn(implied, a.replay_text())
        self.assertIn("chrono_window=unobserved", a.replay_text())
        rows_ = [r for s in steps for r in s.rows]
        self.assertTrue(any("chrono_window=unobserved" in d for _, d in rows_))
        off = sa.StartupAdopter(False)
        o = [s for s in drive(off, summary_seq(0., 5)) if s.action][0]
        self.assertNotIn("unknown", o.decision.reason)

    def test_a_seen_claimable_card_blocks_for_every_event_state(self):
        for event in self.EVENTS:
            a = sa.StartupAdopter(True, event)
            seq = [(0., "results", ("victory_header",), CARD_OBS), (.5, "results", ("victory_header",), CARD_OBS),
                   (1., "results", ("victory_header",), CARD_OBS)] + summary_seq(1.5, 8)
            steps = drive(a, seq)
            with self.subTest(event):
                self.assertFalse(any(s.action for s in steps))
                self.assertIn("chrono_card_seen", steps[-1].decision.reason)
                self.assertEqual(steps[-1].decision.mode, sad.HOLD_OPERATOR)

    def test_evaluated_card_frames_are_counted_and_do_not_change_the_unobserved_coverage(self):
        """Absence of a latch feed is not a verified absence of a reward: the coverage stays 'unobserved' even when the
        detector ran on card screens and saw no card; the count is what lets a reader tell the two cases apart."""
        from tests.chrono_scenarios import obs as _obs
        a = sa.StartupAdopter(True, "active")
        seq = [(i * .5, "results", ("victory_header",), _obs("absent")) for i in range(4)] + summary_seq(2., 5)
        steps = drive(a, seq)
        click = [s for s in steps if s.action][0]
        self.assertEqual(click.decision.coverage, "unobserved")
        self.assertIn("card_frames_evaluated=4", a.replay_text())
        b = sa.StartupAdopter(True, "active")
        click_b = [s for s in drive(b, summary_seq(0., 5)) if s.action]
        self.assertTrue(click_b)
        self.assertIn("card_frames_evaluated=0", b.replay_text())

    def test_a_card_seen_with_the_chrono_setting_off_does_not_block(self):
        a = sa.StartupAdopter(False)
        seq = [(0., "results", ("victory_header",), CARD_OBS)] + summary_seq(.5, 6)
        self.assertTrue(any(s.action for s in drive(a, seq)))

    def test_a_card_on_a_non_card_screen_is_ignored(self):
        a = sa.StartupAdopter(True, "active")
        seq = [(0., "mvp", ("mvp",), CARD_OBS)] + summary_seq(.5, 6)
        self.assertTrue(any(s.action for s in drive(a, seq)))

    def test_the_machine_default_still_holds_an_unobserved_window(self):
        o = sc.StartupObserver()
        a = None
        for i in range(6):
            a = o.feed(i * .5, combine(i * .5, "unknown", "unknown", "final_summary", SUMM_MARKS))
        for flag, expect in ((False, sad.HOLD_OPERATOR), (True, sad.ADOPT_CLOSEOUT)):
            m = sad.AdoptionMachine()
            d = m.step(2.5, sad.Inputs(a, chrono_enabled=True, chrono_event="active", latch_feed_active=False,
                                       victory_verified=True, replay_button_active=True, defeat_handling_available=True,
                                       proceed_if_unobserved=flag))
            with self.subTest(flag):
                self.assertEqual(d.mode, expect)

    def test_only_an_unobserved_window_proceeds_a_partial_or_full_one_follows_the_old_rules(self):
        import dataclasses
        o = sc.StartupObserver()
        a = None
        for i in range(6):
            a = o.feed(i * .5, combine(i * .5, "unknown", "unknown", "final_summary", SUMM_MARKS))
        base = dict(chrono_enabled=True, chrono_event="active", latch_feed_active=True, victory_verified=True,
                    replay_button_active=True, defeat_handling_available=True, proceed_if_unobserved=True)
        for cov, expect in (("partial", sad.HOLD_OPERATOR), ("full", sad.ADOPT_CLOSEOUT), ("unobserved", sad.ADOPT_CLOSEOUT)):
            d = sad.AdoptionMachine().step(2.5, sad.Inputs(dataclasses.replace(a, window_coverage=cov), **base))
            with self.subTest(cov):
                self.assertEqual(d.mode, expect)
    def test_a_latched_reward_and_an_active_flow_still_block(self):
        o = sc.StartupObserver()
        a = None
        for i in range(6):
            a = o.feed(i * .5, combine(i * .5, "unknown", "unknown", "final_summary", SUMM_MARKS))
        base = dict(chrono_enabled=True, chrono_event="active", latch_feed_active=False, victory_verified=True,
                    replay_button_active=True, defeat_handling_available=True, proceed_if_unobserved=True)
        d = sad.AdoptionMachine().step(2.5, sad.Inputs(a, latch_available=True, **base))
        self.assertNotEqual(d.future, ("guarded_replay",))
        self.assertIn("replay", d.blocked)
        d = sad.AdoptionMachine().step(2.5, sad.Inputs(a, chrono_flow_active=True, **base))
        self.assertEqual(d.mode, sad.CHRONO_FLOW)
        self.assertNotEqual(d.future, ("guarded_replay",))

    # stability invariants hold with Chrono ON
    def test_chrono_on_keeps_the_exact_summary_guard(self):
        a = sa.StartupAdopter(True, "active")                     # the historical S1 shape (reconstructed cadence)
        seq = [(1.510, "progression", ("victory_header",), None), (2.012, "progression", ("victory_header",), None),
               (2.521, "results", ("victory_header",), None), (3.030, "results", ("victory_header",), None),
               (3.532, "final_summary", SUMM_MARKS, None), (3.990, "final_summary", SUMM_MARKS, None),
               (4.520, "final_summary", SUMM_MARKS, None), (5.020, "final_summary", SUMM_MARKS, None)]
        steps = drive(a, seq)
        self.assertEqual([bool(s.action) for s in steps], [False] * 7 + [True])

    def test_chrono_on_two_samples_or_a_short_span_never_click(self):
        for seq in (summary_seq(0., 2), summary_seq(0., 3, step=.4), summary_seq(0., 4, step=.3)):
            self.assertFalse(any(s.action for s in drive(sa.StartupAdopter(True, "active"), seq)))

    def test_chrono_on_interruptions_restart_the_count(self):
        for inter in ("results", "progression", "mvp", "unknown"):
            a = sa.StartupAdopter(True, "active")
            marks = ("mvp",) if inter == "mvp" else (() if inter == "unknown" else ("victory_header",))
            seq = summary_seq(0., 2) + [(1., inter, marks, None)] + summary_seq(1.5, 2)
            with self.subTest(inter):
                self.assertFalse(any(s.action for s in drive(a, seq)))

    def test_chrono_on_a_sampling_gap_a_pause_and_a_focus_loss_restart_the_count(self):
        a = sa.StartupAdopter(True, "active")
        self.assertFalse(any(s.action for s in drive(a, summary_seq(0., 2) + summary_seq(4., 2))))   # gap > 2.5 s
        a = sa.StartupAdopter(True, "active")
        drive(a, summary_seq(0., 2))
        a.note_pause(1.)
        self.assertFalse(any(s.action for s in drive(a, summary_seq(1.5, 2))))
        a = sa.StartupAdopter(True, "active")
        steps = drive(a, summary_seq(0., 2)) + drive(a, summary_seq(1., 1), focus_ok=False) + drive(a, summary_seq(1.5, 2))
        self.assertFalse(any(s.action for s in steps))

    def test_chrono_on_unverified_victory_or_an_inactive_button_never_click(self):
        a = sa.StartupAdopter(True, "active")
        steps = drive(a, summary_seq(0., 8, marks=("summary",)))
        self.assertFalse(any(s.action for s in steps))
        self.assertEqual(steps[-1].decision.mode, sad.PROTECTIVE_HOLD)
        a = sa.StartupAdopter(True, "active")
        self.assertFalse(any(s.action for s in drive(a, summary_seq(0., 8), provider=lambda: None)))

    # mocked runtime
    def test_runtime_chrono_on_unknown_event_clicks_once_and_hands_off(self):
        f = ss.run("adopt_summary_chrono_on", None, True)
        self.assertEqual(len(f.clicks), 1)
        self.assertEqual(f.presses[:0], [])
        self.assertEqual(f.status.stats.get("adopted replays", 0), 1)
        self.assertTrue(summary_decision(f))

    def test_runtime_card_on_the_results_screens_holds_with_chrono_on(self):
        f = ss.run("adopt_results_with_card_then_summary_chrono_on", None, True)
        self.assertEqual(f.clicks, [])
        self.assertIn("chrono_card_seen", summary_decision(f))

    def test_runtime_chrono_off_runs_no_extra_detector_call_for_the_adopter(self):
        on = ss.snapshot("adopt_summary_chrono_off", None, True)["classify_calls"]
        off = ss.snapshot("adopt_summary_chrono_off", None, False)["classify_calls"]
        self.assertEqual(on, off)

    def test_runtime_adoption_off_is_still_byte_identical_for_the_chrono_scenarios(self):
        for name in ("adopt_summary_chrono_on", "adopt_results_with_card_then_summary_chrono_on"):
            with self.subTest(name):
                self.assertEqual(norm(norm_with(name, False)), golden(name))
