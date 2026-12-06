"""BUG-004 (issue 4): what the CURRENT runtime records about the storage-full (smelting) routine, in the mocked runtime.
Development-machine evidence only; no real input, no capture, no game.

The point is the difference between three things the project record has sometimes run together:
  ATTEMPTED  the routine's inputs were dispatched (`routines.run_guarded` returned True, `sequence_done` is logged);
  OBSERVED   the screen afterwards showed the storage-full warning again, or did not;
  CONFIRMED  a smelt actually executed (a rewards screen was seen). NOTHING in the runtime observes this today.

These tests describe today's behavior and do not endorse it. They send no input and add no verification: the unwired
model in scripts/storage_postcondition.py stays unwired. If one starts failing, the storage handling changed: update
docs/research/bug004_postcondition_design.md in the same change.
"""
import unittest

try:
    from tests.test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame
    from tests.ack_scenarios import SUMMARY
except ImportError:
    from test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame
    from ack_scenarios import SUMMARY

from bloodhunt.wave_state import Phase

WARNING = frame(Phase.POST_MATCH, screen="final_summary", markers=("victory_header", "summary", "storage"))
VICTORY = frame(Phase.POST_MATCH, screen="victory_banner", markers=("victory_header",))
NEXT_MATCH = frame(Phase.UNKNOWN, screen="match_found")
# a match, the ending, a verified victory and a verified summary: the state in which a warning may start the routine
VERIFIED = ARM + [ACTIVE] * 3 + [END, END, VICTORY, VICTORY, SUMMARY, SUMMARY]


def run(frames):
    return RuntimeFixture(frames, trace=False, storage=True).run()


def statuses(f):
    return [r["status"] for r in f.events]


def detail(f, status):
    return next(r["details"] for r in f.events if r["status"] == status)


class AttemptedVersusObserved(unittest.TestCase):
    def test_a_completed_routine_with_no_warning_afterwards_continues_without_any_outcome_record(self):
        f = run(VERIFIED + [WARNING] * 2 + [NEXT_MATCH] * 3)
        self.assertEqual(f.routine_calls, [("storage_full", False)])         # attempted once
        self.assertEqual(f.termination(), "ABORTED: operator stop.")          # the fixture's end of frames; no stop
        self.assertEqual(detail(f, "sequence_done"), "waiting for next-match recognition")
        # nothing was logged about whether a smelt happened: no verified, confirmed or failed row of any kind
        known = {"armed", "attempt", "acknowledged", "input_disabled", "closeout", "victory_seen", "sequence_done",
                 "match_complete", "terminated", "nav_evidence"}
        self.assertLessEqual(set(statuses(f)), known)

    def test_the_match_is_counted_complete_when_the_routine_starts_not_when_a_smelt_is_observed(self):
        f = run(VERIFIED + [WARNING] * 3)                    # the warning is back, so the smelt did not free space
        self.assertEqual(detail(f, "match_complete"), "victory and final summary confirmed before storage routine")
        self.assertEqual(f.status.stats["victories"], 1)      # counted at launch, whatever happens afterwards

    def test_the_warning_reappearing_after_the_routine_is_the_only_outcome_check_and_it_stops(self):
        f = run(VERIFIED + [WARNING] * 3)
        self.assertEqual(f.termination(), "STOPPED: storage warning after launch, repeat routine, or smelting disabled.")
        self.assertEqual(len(f.routine_calls), 1)                              # never repeated
        self.assertEqual(f.clicks, [])                                         # and nothing further is sent

    def test_a_persistent_warning_never_repeats_the_routine(self):
        f = run(VERIFIED + [WARNING] * 12)
        self.assertEqual(len(f.routine_calls), 1)
        self.assertTrue(f.termination().startswith("STOPPED: storage warning"))

    def test_the_stop_text_does_not_say_whether_a_smelt_executed(self):
        f = run(VERIFIED + [WARNING] * 3)
        text = f.termination().lower()
        for word in ("smelted", "rewards", "acquired", "verified smelt", "not smelted"):
            self.assertNotIn(word, text)

    def test_a_summary_without_the_warning_after_the_routine_is_read_as_no_problem(self):
        f = run(VERIFIED + [WARNING] * 2 + [SUMMARY] * 3)
        self.assertEqual(f.termination(), "ABORTED: operator stop.")
        self.assertEqual(len(f.routine_calls), 1)


class ObservationClockAroundTheRoutine(unittest.TestCase):
    """The observation-gap watchdog (a loop that goes more than 2.5 s without an observation aborts) and a routine that takes
    about 20 s: the routine must not trip it, a genuine stall must."""
    def test_a_long_results_routine_does_not_trip_the_gap_check(self):
        f = RuntimeFixture(VERIFIED + [WARNING] * 2 + [NEXT_MATCH] * 3, trace=False, storage=True, routine_seconds=20.).run()
        self.assertEqual(len(f.routine_calls), 1)
        self.assertEqual(f.termination(), "ABORTED: operator stop.")          # the fixture's end of frames

    def test_a_genuine_stall_during_a_plain_match_still_aborts(self):
        f = RuntimeFixture(ARM + [ACTIVE] * 6, trace=False, stall={1: 3.}).run()
        self.assertEqual(f.termination(), "ABORTED: observation gap.")

    def test_a_stall_after_a_results_routine_still_aborts(self):
        stall_at = len(VERIFIED) + 2                                            # the first next-match frame after the routine
        f = RuntimeFixture(VERIFIED + [WARNING] * 2 + [NEXT_MATCH] * 3, trace=False, storage=True,
                           routine_seconds=20., stall={stall_at: 3.}).run()
        self.assertEqual(f.termination(), "ABORTED: observation gap.")


class RoutineStartConditions(unittest.TestCase):
    def test_a_warning_before_the_summary_is_verified_does_not_start_the_routine(self):
        f = run(ARM + [ACTIVE] * 3 + [END, END, VICTORY, VICTORY, WARNING, WARNING, WARNING])
        self.assertEqual(f.termination(), "STOPPED: storage warning without verified match closeout.")
        self.assertEqual(f.routine_calls, [])

    def test_no_warning_means_the_routine_is_never_called(self):
        f = run(VERIFIED + [SUMMARY] * 3)
        self.assertEqual(f.routine_calls, [])

    def test_a_single_warning_frame_does_not_start_the_routine(self):
        f = run(VERIFIED + [WARNING] + [SUMMARY] * 3)
        self.assertEqual(f.routine_calls, [])


if __name__ == "__main__":
    unittest.main()
