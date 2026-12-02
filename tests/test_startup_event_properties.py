"""Feature #7 general software properties of the startup adopter that no earlier test pins: duplicate events and a pause
that follows the one bounded click. Offline, synthetic, input-free: the adopter only DECIDES, nothing here clicks.

These tests use no repository path and no file, so they run unchanged against the frozen S1b source (b6f5954) and the
development branch. One of them documents a defect that exists in both (a repeated timestamp counts as a new sample);
it is marked as an expected failure so the suite stays green and flips loudly when the defect is corrected."""
import unittest

from scripts.lifecycle_timeline import combine
from scripts.startup_adopter import StartupAdopter


def summary(t):
    return combine(t, "unknown", "unknown", "final_summary", ("summary", "victory_header"))


def button():
    return ("one_more_round", 1.0, (0, 0))


def decisions(times, adopter=None):
    adopter = adopter or StartupAdopter(False)
    return adopter, [adopter.step(t, summary(t), button).action for t in times]


class DuplicateEvents(unittest.TestCase):
    def test_distinct_samples_half_a_second_apart_decide_on_the_third(self):
        _, acts = decisions([10.0, 10.5, 11.0])
        self.assertEqual(acts, ["", "", "guarded_replay"])

    @unittest.expectedFailure
    def test_a_repeated_timestamp_must_not_count_as_a_new_sample(self):
        # DEFECT (provisionally low severity; the runtime loop as written takes one time per tick, but uniqueness of monotonic
        # timestamps is not guaranteed and is not claimed): the sample at
        # 10.0 is delivered twice, so two DISTINCT samples (10.0 and 11.0) are enough for "three consecutive samples".
        # The guards compare `t < last` for a clock reset but treat `t == last` as a fresh sample.
        _, acts = decisions([10.0, 10.0, 11.0])
        self.assertNotIn("guarded_replay", acts)

    def test_samples_that_all_carry_one_timestamp_never_decide(self):
        _, acts = decisions([10.0] * 6)
        self.assertEqual(acts, [""] * 6)               # no elapsed time, so the one-second span is never reached


class OneBoundedClick(unittest.TestCase):
    def test_a_pause_right_after_the_click_never_leads_to_a_second_click(self):
        adopter, acts = StartupAdopter(False), []
        for i in range(16):
            t = 10.0 + i * 0.5
            step = adopter.step(t, summary(t), button)
            acts.append(step.action)
            if step.action == "guarded_replay":
                adopter.note_click(t)
                adopter.note_pause(t + 0.1)            # the operator pauses and resumes at once
        self.assertEqual(acts.count("guarded_replay"), 1)

    def test_a_second_run_of_summary_samples_after_the_click_does_not_click_again(self):
        adopter, acts = decisions([10.0, 10.5, 11.0])
        adopter.note_click(11.0)
        _, later = decisions([20.0 + i * 0.5 for i in range(8)], adopter)
        self.assertEqual(later, [""] * 8)


if __name__ == "__main__":
    unittest.main()
