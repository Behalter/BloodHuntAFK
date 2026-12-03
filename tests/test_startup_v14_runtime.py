"""Feature #7 v1.4 through the real wave runtime loop: defeat handling, startup SPACE advance, hero hand-over.

Synthetic frames and fake devices only (tests/test_stun_runtime_integration.RuntimeFixture). With the new settings
off the runtime is byte-for-byte the S1c behavior: the golden files in tests/ pin that. Here every option is ON in
turn and the screen, the input and the counters are checked.
"""
import unittest
from unittest.mock import patch

from scripts import chrono_detector as cd
from bloodhunt.wave_state import Phase

from tests.chrono_scenarios import MATCH_FOUND, PROG, RES, SUMM, obs, post
from tests.test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame, prep, combat


def defeat(markers, skip=False, button=False):
    """What the raw classifier sees on a defeat screen: `unknown` plus markers. The runtime's `adjust` labels it."""
    f = post("unknown", markers=markers, phase=Phase.UNKNOWN, skip=skip)
    f.defeat, f.button = True, button
    return f


DEF_PROG = defeat(("acquired",), skip=True)
DEF_RES = defeat((), skip=True)
DEF_SUMM = defeat(("summary",), button=True)


def run(flow, **kw):
    kw.setdefault("chrono", False)
    kw.setdefault("replay", True)
    class StandIn:
        classify = staticmethod(lambda image: getattr(image, "chrono", obs()))
    with patch.object(cd.ChronoDetector, "load", classmethod(lambda cls, path: StandIn())):
        return RuntimeFixture(flow, trace=False, **kw).run()


def rows(f, intent, status=None):
    return [r for r in f.events if r["intent"] == intent and (status is None or r["status"] == status)]


def stats(f):
    return dict(f.status.stats)


DEFEAT_START = [DEF_PROG] * 6 + [DEF_RES] * 4 + [DEF_SUMM] * 5 + [MATCH_FOUND] * 3
VICTORY_START = [PROG()] * 6 + [RES()] * 4 + [SUMM] * 5 + [MATCH_FOUND] * 3


class StartupDefeatTests(unittest.TestCase):
    def test_a_defeat_start_advances_replays_once_and_counts_a_defeat_adoption_only(self):
        f = run(DEFEAT_START, defeat=True, startup_adopt=True, startup_advance=True)
        self.assertGreaterEqual(len(f.presses), 1)
        self.assertTrue(all(key == "space" for _, key in f.presses))
        self.assertEqual(len(f.clicks), 1)
        s = stats(f)
        self.assertEqual(s.get("adopted defeat replays"), 1)
        self.assertEqual(s.get("adopted replays", 0), 0)
        self.assertEqual(s.get("victories", 0), 0)
        self.assertEqual(s.get("matches", 0), 0)
        replay = rows(f, "replay", "attempt")[0]["details"]
        self.assertIn("outcome=defeat", replay)

    def test_the_click_comes_after_the_one_second_summary_rule(self):
        f = run(DEFEAT_START, defeat=True, startup_adopt=True, startup_advance=True)
        first_summary = next(float(r["seconds"]) for r in f.samples if r["screen"] == "final_summary")
        click = float(rows(f, "replay", "attempt")[0]["seconds"])
        self.assertGreaterEqual(click - first_summary, 1.0)

    def test_a_victory_start_is_counted_as_before_with_every_option_on(self):
        f = run(VICTORY_START, defeat=True, startup_adopt=True, startup_advance=True)
        self.assertGreaterEqual(len(f.presses), 1)
        self.assertEqual(len(f.clicks), 1)
        s = stats(f)
        self.assertEqual((s.get("adopted replays"), s.get("adopted defeat replays", 0), s.get("victories", 0)), (1, 0, 0))
        self.assertNotIn("outcome=", rows(f, "replay", "attempt")[0]["details"])

    def test_defeat_handling_off_never_acts_on_a_defeat(self):
        for defeat_setting in (None, False):
            f = run(DEFEAT_START, defeat=defeat_setting, startup_adopt=True, startup_advance=True)
            with self.subTest(defeat_setting):
                self.assertEqual((f.presses, f.clicks), ([], []))

    def test_advance_off_never_presses_a_key(self):
        """The script moves on by itself (as if the owner pressed SPACE); the bot still presses nothing."""
        f = run(DEFEAT_START, defeat=True, startup_adopt=True, startup_advance=False)
        self.assertEqual(f.presses, [])
        self.assertEqual(len(f.clicks), 1)                      # only the summary click, after the one-second rule

    def test_a_defeat_summary_alone_replays_with_the_defeat_option_and_not_without_it(self):
        flow = [DEF_SUMM] * 6 + [MATCH_FOUND] * 3
        on = run(flow, defeat=True, startup_adopt=True)
        off = run(flow, startup_adopt=True)
        self.assertEqual(len(on.clicks), 1)
        self.assertEqual(off.clicks, [])
        self.assertEqual(on.presses, [])

    def test_with_the_chrono_setting_on_progression_is_not_advanced(self):
        f = run([DEF_PROG] * 12, defeat=True, startup_adopt=True, startup_advance=True, chrono=True)
        self.assertEqual((f.presses, f.clicks), ([], []))

    def test_space_presses_are_bounded_at_five(self):
        f = run([DEF_PROG] * 90, defeat=True, startup_adopt=True, startup_advance=True)
        self.assertEqual(len(f.presses), 5)
        self.assertEqual(f.clicks, [])
        times = [float(r["seconds"]) for r in rows(f, "space", "attempt")]
        self.assertTrue(all(b - a >= 3. for a, b in zip(times, times[1:])))

    def test_a_held_space_key_aborts_instead_of_pressing(self):
        f = run(DEFEAT_START, defeat=True, startup_adopt=True, startup_advance=True, space_held=True)
        self.assertEqual(f.presses, [])
        self.assertEqual(f.termination(), "ABORTED: startup SPACE preflight failed.")

    def test_a_pause_on_the_progression_screen_delays_the_advance_and_presses_nothing_meanwhile(self):
        f = run(DEFEAT_START, defeat=True, startup_adopt=True, startup_advance=True, pause_after=2, pause_seconds=3.)
        (paused, resumed), = f.pause_log
        self.assertTrue(all(not (paused < float(r["seconds"]) < resumed) for r in rows(f, "space")))

    def test_focus_loss_stops_without_input(self):
        f = run(DEFEAT_START, defeat=True, startup_adopt=True, startup_advance=True, focus_after=1)
        self.assertEqual((f.presses, f.clicks), ([], []))

    def test_a_mouse_button_held_aborts_the_replay_click(self):
        f = run([DEF_SUMM] * 8, defeat=True, startup_adopt=True, mouse_down=True)
        self.assertEqual(f.clicks, [])
        self.assertEqual(f.termination(), "ABORTED: startup replay preflight failed.")


def hero(**scores):
    f = frame(Phase.UNKNOWN, screen="hero_selection", markers=("hero_mode",))
    f.hero = scores
    return f


H_CONFIRM = hero(thor=.95, confirm=.95)
H_CANCEL = hero(thor=.95, cancel=.95)
PREP = [prep(), prep(), combat(), combat()]


class StartupHeroTests(unittest.TestCase):
    FLOW = [H_CONFIRM] * 6 + [H_CANCEL] * 3 + PREP + [ACTIVE] * 3

    def test_thor_and_confirm_at_startup_confirm_once_acknowledge_and_arm(self):
        f = run(self.FLOW, startup_adopt=True, startup_hero=True)
        self.assertEqual(len(rows(f, "startup", "hero_handoff")), 1)
        self.assertEqual(len(rows(f, "confirm_thor", "attempt")), 1)
        self.assertEqual(len(rows(f, "confirm_thor", "acknowledged")), 1)
        self.assertEqual(len(f.clicks), 1)
        self.assertEqual(len(rows(f, "", "armed")), 1)
        s = stats(f)
        self.assertEqual((s.get("adopted hero hand-overs"), s.get("matches")), (1, 1))

    def test_the_hand_over_itself_clicks_nothing_before_the_runtime_confirm(self):
        f = run(self.FLOW, startup_adopt=True, startup_hero=True)
        handoff = float(rows(f, "startup", "hero_handoff")[0]["seconds"])
        confirm = float(rows(f, "confirm_thor", "attempt")[0]["seconds"])
        self.assertLessEqual(handoff, confirm)
        self.assertEqual(f.presses, [(i, k) for i, k in f.presses if k == "f"])     # only the match's own Rune presses

    def test_off_it_holds_and_never_clicks(self):
        f = run(self.FLOW[:9], startup_adopt=True, startup_hero=False)
        self.assertEqual(f.clicks, [])
        self.assertEqual(rows(f, "startup", "hero_handoff"), [])

    def test_missing_thor_or_confirm_or_with_a_cancel_button_it_never_clicks(self):
        for scores in (dict(confirm=.95), dict(thor=.95), dict(thor=.95, confirm=.95, cancel=.95), dict(thor=.5, confirm=.5)):
            f = run([hero(**scores)] * 8, startup_adopt=True, startup_hero=True)
            with self.subTest(scores):
                self.assertEqual(f.clicks, [])
                self.assertEqual(rows(f, "startup", "hero_handoff"), [])

    def test_a_confirm_that_is_never_acknowledged_stops_after_the_existing_limit(self):
        f = run([H_CONFIRM] * 300, startup_adopt=True, startup_hero=True)
        self.assertEqual(len(f.clicks), 1)                                           # one click, never repeated
        self.assertIn("120 seconds", f.termination())


class MidRunDefeatTests(unittest.TestCase):
    LEAD = ARM + [ACTIVE] * 3 + [END]

    def test_a_death_in_a_managed_run_advances_replays_and_counts_a_defeat_not_a_victory(self):
        flow = self.LEAD + [DEF_PROG] * 4 + [DEF_RES] * 4 + [DEF_SUMM] * 5 + [MATCH_FOUND] * 3
        f = run(flow, defeat=True)
        self.assertEqual(len([r for r in f.events if r["status"] == "defeat_seen"]), 1)
        self.assertEqual(len(rows(f, "space", "attempt")), 1)
        self.assertEqual(len(rows(f, "replay", "attempt")), 1)
        s = stats(f)
        self.assertEqual((s.get("defeats"), s.get("victories", 0)), (1, 0))
        self.assertIn("defeat and final summary confirmed", [r for r in f.events if r["status"] == "match_complete"][0]["details"])

    def test_the_same_death_without_the_option_neither_presses_nor_clicks(self):
        flow = self.LEAD + [DEF_PROG] * 4 + [DEF_RES] * 4 + [DEF_SUMM] * 5
        f = run(flow)
        self.assertEqual([k for _, k in f.presses if k == "space"], [])
        self.assertEqual(f.clicks, [])
        self.assertEqual(stats(f).get("defeats", 0), 0)

    def test_a_victory_is_unchanged_with_the_option_on(self):
        flow = self.LEAD + [post("victory_banner", ("victory_banner",), phase=Phase.UNKNOWN)] * 2 + [PROG()] * 3 + [RES()] * 3 + [SUMM] * 4 + [MATCH_FOUND] * 3
        on = run(flow, defeat=True)
        off = run(flow)
        s_on, s_off = stats(on), stats(off)
        self.assertEqual((s_on.get("victories"), s_on.get("defeats", 0)), (1, 0))
        self.assertEqual(s_on.get("victories"), s_off.get("victories"))
        self.assertEqual(len(on.clicks), len(off.clicks))

    def test_a_defeat_replay_does_not_need_the_rune_accounting_a_victory_needs(self):
        """A death can land on an unacknowledged Rune press; the defeat replay is not gated by it (and says so)."""
        flow = ARM + [combat()] * 3 + [END] + [DEF_PROG] * 3 + [DEF_RES] * 3 + [DEF_SUMM] * 5 + [MATCH_FOUND] * 3
        f = run(flow, defeat=True)
        self.assertEqual(len(rows(f, "replay", "attempt")), 1)
        self.assertEqual(stats(f).get("victories", 0), 0)

    def test_a_storage_warning_after_a_defeat_runs_the_routine_and_counts_the_defeat(self):
        summary = defeat(("summary", "storage"), button=True)
        flow = self.LEAD + [DEF_PROG] * 3 + [DEF_RES] * 3 + [DEF_SUMM] + [summary] * 4 + [MATCH_FOUND] * 3   # a plain summary first, as for a victory
        f = run(flow, defeat=True, storage=True)
        self.assertEqual(len(f.routine_calls), 1)
        done = [r for r in f.events if r["status"] == "match_complete"]
        self.assertEqual(len(done), 1)
        self.assertIn("defeat and final summary confirmed before storage routine", done[0]["details"])
        self.assertEqual((stats(f).get("defeats"), stats(f).get("victories", 0)), (1, 0))

    def test_both_headers_at_once_are_not_a_defeat(self):
        both = defeat(("summary", "victory_header"), button=True)
        f = run(self.LEAD + [both] * 6 + [MATCH_FOUND] * 2, defeat=True)
        self.assertEqual([r for r in f.events if r["status"] == "defeat_seen"], [])


if __name__ == "__main__":
    unittest.main()
