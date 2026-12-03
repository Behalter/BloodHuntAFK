"""Feature #7 v1.4: defeat adoption, SPACE advance and hero hand-over in the startup adopter (pure, synthetic rows).

Every option is OFF by default and then behaves exactly as S1b/S1c (tests/test_startup_adopt.py and the golden files
pin that). With an option on, only the stated screen leads to the stated action, and a defeat is never a victory.
"""
import unittest

from scripts import startup_adopter as sa
from scripts.lifecycle_timeline import combine

BUTTON = ("t", .99, (1, 1))
SKIP = ("skip", .95, (2, 2))
DEFEAT_SUMMARY = ("defeat_header", "summary")
VICTORY_SUMMARY = ("summary", "victory_header")


def row(t, screen, markers):
    return combine(t, "unknown", "unknown", screen, markers)


def feed(a, screen, markers, times, replay=lambda: BUTTON, skip=lambda: SKIP, hero=None, chrono=None, focus_ok=True):
    return [a.step(t, row(t, screen, markers), replay, focus_ok=focus_ok, chrono_obs=chrono,
                   skip_provider=skip, hero_provider=hero) for t in times]


def acts(steps):
    return [s.action for s in steps]


class DefeatAdoptionTests(unittest.TestCase):
    def test_off_a_defeat_summary_never_acts(self):
        a = sa.StartupAdopter(False)
        self.assertFalse(any(acts(feed(a, "final_summary", DEFEAT_SUMMARY, [i * .5 for i in range(8)]))))

    def test_on_a_stable_defeat_summary_replays_once_with_the_same_one_second_rule(self):
        a = sa.StartupAdopter(False, defeat=True)
        steps = feed(a, "final_summary", DEFEAT_SUMMARY, (0., .5, 1.0))
        self.assertEqual(acts(steps), ["", "", "guarded_replay"])
        self.assertIn("verified defeat", steps[-1].decision.reason)
        self.assertEqual(steps[-1].replay_hit, BUTTON)

    def test_three_samples_in_under_a_second_do_not_qualify_for_a_defeat_either(self):
        a = sa.StartupAdopter(False, defeat=True)
        self.assertFalse(any(acts(feed(a, "final_summary", DEFEAT_SUMMARY, (0., .49, .98)))))

    def test_a_defeat_is_never_counted_as_a_victory(self):
        a = sa.StartupAdopter(False, defeat=True)
        feed(a, "final_summary", DEFEAT_SUMMARY, (0., .5, 1.0))
        self.assertEqual(a.victory_streak, 0)
        self.assertGreaterEqual(a.defeat_streak, 2)
        step = a.step(1.5, row(1.5, "final_summary", DEFEAT_SUMMARY), lambda: BUTTON)
        self.assertEqual(step.decision.counters["verified_victories"], 0)
        self.assertEqual(step.decision.report, "adopted_partial")

    def test_the_replay_row_names_the_outcome_only_for_a_defeat(self):
        d = sa.StartupAdopter(False, defeat=True)
        feed(d, "final_summary", DEFEAT_SUMMARY, (0., .5, 1.0))
        self.assertIn("outcome=defeat", d.replay_text())
        v = sa.StartupAdopter(False, defeat=True)
        feed(v, "final_summary", VICTORY_SUMMARY, (0., .5, 1.0))
        self.assertNotIn("outcome=", v.replay_text())

    def test_a_victory_still_replays_with_the_option_on(self):
        a = sa.StartupAdopter(False, defeat=True)
        self.assertEqual(acts(feed(a, "final_summary", VICTORY_SUMMARY, (0., .5, 1.0))), ["", "", "guarded_replay"])

    def test_both_banners_at_once_is_not_a_defeat(self):
        both = ("defeat_header", "summary", "victory_header")
        self.assertFalse(sa.StartupAdopter.defeat_frame(row(0., "final_summary", both)))
        a = sa.StartupAdopter(False, defeat=True)
        self.assertEqual(a.step(0., row(0., "final_summary", both), lambda: BUTTON).decision.reason[:8], "settling")

    def test_a_defeat_marker_on_a_non_post_match_screen_is_not_a_defeat_frame(self):
        self.assertFalse(sa.StartupAdopter.defeat_frame(row(0., "unknown", ("defeat_header", "summary"))))
        self.assertFalse(sa.StartupAdopter.defeat_frame(row(0., "match_found", ("match_found", "defeat_header"))))

    def test_the_outcome_streaks_do_not_mix(self):
        a = sa.StartupAdopter(False, defeat=True)
        feed(a, "results", ("defeat_header",), (0., .5))
        feed(a, "results", ("victory_header",), (1.,))
        self.assertEqual((a.victory_streak, a.defeat_streak), (1, 0))

    def test_a_defeat_with_the_chrono_setting_on_follows_the_same_s1c_rule(self):
        a = sa.StartupAdopter(True, defeat=True)
        self.assertEqual(acts(feed(a, "final_summary", DEFEAT_SUMMARY, (0., .5, 1.0))), ["", "", "guarded_replay"])

    def test_the_provider_runs_only_for_a_verified_exact_summary(self):
        calls = []
        a = sa.StartupAdopter(False, defeat=True)
        feed(a, "final_summary", ("summary",), (0., .5, 1.0, 1.5), replay=lambda: calls.append(1) or BUTTON)
        self.assertEqual(calls, [])                                       # no outcome header at all: never asked

    def test_defeat_rows_report_the_defeat_frame_count_only_with_the_option_on(self):
        on = sa.StartupAdopter(False, defeat=True)
        off = sa.StartupAdopter(False)
        a = feed(on, "final_summary", DEFEAT_SUMMARY, (0.,))[0].rows
        b = feed(off, "final_summary", DEFEAT_SUMMARY, (0.,))[0].rows
        self.assertIn("defeat_frames=", a[0][1])
        self.assertNotIn("defeat_frames", b[0][1])


class AdvanceTests(unittest.TestCase):
    TIMES = [i * .5 for i in range(14)]

    def go(self, screen=None, markers=None, **kw):
        screen = screen or "progression"
        markers = ("acquired", "victory_header") if markers is None else markers
        a = sa.StartupAdopter(kw.pop("chrono", False), advance=kw.pop("advance", True), defeat=kw.pop("defeat", False))
        return a, feed(a, screen, markers, kw.pop("times", self.TIMES), **kw)

    def test_off_never_advances(self):
        _, steps = self.go(advance=False)
        self.assertNotIn("advance_space", acts(steps))

    def test_progression_with_a_verified_victory_asks_for_space_once_it_is_stable(self):
        _, steps = self.go()
        first = acts(steps).index("advance_space")
        self.assertGreaterEqual(first, 2)                                  # settled first, never on the first samples
        self.assertEqual(steps[first].skip_hit, SKIP)

    def test_results_advance_too(self):
        _, steps = self.go("results", ("victory_header",))
        self.assertIn("advance_space", acts(steps))

    def test_a_defeat_advances_only_when_defeat_handling_is_on(self):
        _, off = self.go(markers=("acquired", "defeat_header"))
        self.assertNotIn("advance_space", acts(off))
        _, on = self.go(markers=("acquired", "defeat_header"), defeat=True)
        self.assertIn("advance_space", acts(on))

    def test_no_outcome_header_no_advance(self):
        for screen, markers in (("progression", ("acquired",)), ("results", ())):
            _, steps = self.go(screen, markers)
            with self.subTest(screen):
                self.assertNotIn("advance_space", acts(steps))

    def test_other_screens_never_advance(self):
        for screen, markers in (("mvp", ("mvp",)), ("victory_banner", ("victory_banner",)),
                                ("final_summary", VICTORY_SUMMARY), ("unknown", ()),
                                ("hero_selection", ("hero_mode",)), ("match_found", ("match_found",))):
            _, steps = self.go(screen, markers)
            with self.subTest(screen):
                self.assertNotIn("advance_space", acts(steps))

    def test_the_space_template_must_be_seen_on_two_consecutive_samples(self):
        seq = iter([None, SKIP] * 20)
        _, steps = self.go(skip=lambda: next(seq))
        self.assertNotIn("advance_space", acts(steps))                     # alternating hits never make two in a row
        _, none = self.go(skip=lambda: None)
        self.assertNotIn("advance_space", acts(none))

    def test_presses_are_spaced_and_bounded(self):
        a = sa.StartupAdopter(False, advance=True)
        pressed = []
        t = 0.
        while t < 60:
            s = a.step(t, row(t, "progression", ("acquired", "victory_header")), lambda: BUTTON, skip_provider=lambda: SKIP)
            if s.action == "advance_space":
                a.note_space(t)
                pressed.append(t)
            t += .5
        self.assertEqual(len(pressed), sa.MAX_SPACE)
        self.assertTrue(all(b - a_ >= sa.SPACE_GAP for a_, b in zip(pressed, pressed[1:])))

    def test_a_pause_clears_the_streaks(self):
        a, _ = self.go(times=[0., .5, 1.0])
        a.note_pause(1.5)
        self.assertEqual((a.space_streak, a.victory_streak, a.defeat_streak), (0, 0, 0))

    def test_focus_loss_never_advances(self):
        _, steps = self.go(focus_ok=False)
        self.assertNotIn("advance_space", acts(steps))

    def test_with_the_chrono_setting_on_a_reward_could_be_at_risk_so_it_never_advances(self):
        _, steps = self.go(chrono=True, times=[i * .5 for i in range(30)])
        self.assertNotIn("advance_space", acts(steps))                     # held for the operator, not pressed

    def test_after_the_advance_the_summary_replays_as_before(self):
        a = sa.StartupAdopter(False, advance=True)
        feed(a, "progression", ("acquired", "victory_header"), [i * .5 for i in range(6)])
        steps = feed(a, "final_summary", VICTORY_SUMMARY, (3.0, 3.5, 4.0))
        self.assertEqual(acts(steps)[-1], "guarded_replay")


class HeroHandOverTests(unittest.TestCase):
    GOOD = lambda self: (True, True, False)

    def go(self, hero=True, evidence=None, times=(0., .5, 1.0, 1.5)):
        a = sa.StartupAdopter(False, hero=hero)
        calls = []

        def provider():
            calls.append(1)
            return evidence if evidence is not None else self.GOOD()
        steps = feed(a, "hero_selection", ("hero_mode",), times, hero=provider)
        return a, steps, calls

    def test_off_it_holds_for_the_operator(self):
        _, steps, calls = self.go(hero=False)
        self.assertNotIn("hero_handoff", acts(steps))
        self.assertEqual(calls, [])
        self.assertEqual(steps[-1].decision.mode, "hold_for_operator")

    def test_thor_and_an_active_confirm_hand_over_once_it_is_stable(self):
        a, steps, _ = self.go()
        self.assertIn("hero_handoff", acts(steps))
        self.assertEqual(steps[acts(steps).index("hero_handoff")].decision.future, ("hero_confirm",))

    def test_missing_evidence_never_hands_over(self):
        for evidence in ((False, True, False), (True, False, False), (True, True, True), (False, False, False)):
            _, steps, _ = self.go(evidence=evidence)
            with self.subTest(evidence):
                self.assertNotIn("hero_handoff", acts(steps))

    def test_one_hand_over_per_session(self):
        a, steps, _ = self.go()
        a.note_handoff()
        again = feed(a, "hero_selection", ("hero_mode",), (2.0, 2.5), hero=self.GOOD)
        self.assertNotIn("hero_handoff", acts(again))

    def test_the_provider_runs_only_on_the_hero_screen(self):
        calls = []
        a = sa.StartupAdopter(False, hero=True)
        feed(a, "progression", ("acquired", "victory_header"), (0., .5, 1.0), hero=lambda: calls.append(1) or (True, True, False))
        self.assertEqual(calls, [])

    def test_other_next_match_screens_never_hand_over_even_with_the_option_on(self):
        for screen, markers in (("match_found", ("match_found",)), ("map_loading", ("map_title",))):
            a = sa.StartupAdopter(False, hero=True)
            steps = feed(a, screen, markers, (0., .5, 1.0, 1.5), hero=self.GOOD)
            with self.subTest(screen):
                self.assertNotIn("hero_handoff", acts(steps))
                self.assertEqual(steps[-1].decision.future, ("existing_next_match_wait",))

    def test_after_the_hand_over_the_hero_evidence_is_not_read_again(self):
        a, _, _ = self.go()
        a.note_handoff()
        calls = []
        feed(a, "hero_selection", ("hero_mode",), (2.0, 2.5), hero=lambda: calls.append(1) or (True, True, False))
        self.assertEqual(calls, [])

    def test_the_adopter_never_claims_a_click_itself(self):
        a, steps, _ = self.go()
        self.assertIsNone(steps[-1].replay_hit)
        self.assertIsNone(a.clicked_at)


if __name__ == "__main__":
    unittest.main()
