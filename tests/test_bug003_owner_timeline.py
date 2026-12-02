"""BUG-003 (issue 3): the owner's RC2 stage-4B pause/resume log, reproduced in the mocked runtime, and what the unwired
obsolete-pending proposal (docs/proposals/bug003/) would do with it. Development-machine evidence only; no input, no
capture, no game. Nothing here wires the proposal into the runtime.

The owner's log (docs/RC2_ACCEPTANCE.md, stage 4B): activation attempted 76.83 s and acknowledged 77.65 s; cancellation
attempted 87.83 s; operator pause 88.88 s; resume 107.38 s; the pre-pause cancellation was unresolved and the run stopped
at 108.45 s with no retry; two attempts, one acknowledged, zero interrupted. The pause lasted 18.50 s.

What this proves: today's runtime stops in exactly that way whenever the resumed screen is a different phase or the Rune
is not in the expected state, and every such stop would be a retirement under the proposal. What it does NOT prove: which
of those two it was in the owner's session. The resumed screen was not recorded (docs/RC2_ACCEPTANCE.md, BUG-003 entry).
"""
import unittest

try:
    from tests.ack_scenarios import CANCEL_BASE, PA, PC, PR, RuntimeFixture
    from tests.test_stun_runtime_integration import combat
except ImportError:
    from ack_scenarios import CANCEL_BASE, PA, PC, PR, RuntimeFixture
    from test_stun_runtime_integration import combat

from bloodhunt.wave_state import Rune
from scripts import pending_reconciliation as pr
from scripts.pause_recovery import pending_reconciled

PAUSE_SECONDS = round(107.38 - 88.88, 2)                      # the owner's pause, from the log
CANCEL_EXPECTED = ("cooldown", "ready")                       # Rune states that confirm a cancel in preparation
STOP = "STOPPED: pre-pause Rune tap unresolved; no automatic retry."
PAUSE_AFTER_TAP = 10                                          # the fixture pauses right after the cancel tap (frame 9)


def run(tail, seconds=PAUSE_SECONDS):
    return RuntimeFixture(CANCEL_BASE + tail, trace=False, pause_after=PAUSE_AFTER_TAP, pause_seconds=seconds).run()


def statuses(f):
    return [r["status"] for r in f.events]


def legacy(text):
    """The stop phrase without the bracketed diagnostic fields added after it (scripts/stop_diagnostics.py)."""
    return text.split(" [")[0]


class OwnerLogArithmetic(unittest.TestCase):
    def test_the_pause_in_the_log_is_18_5_seconds(self):
        self.assertEqual(PAUSE_SECONDS, 18.5)

    def test_it_is_longer_than_every_preparation_phase_observed_and_than_the_proposal_threshold(self):
        self.assertGreater(PAUSE_SECONDS, 15.0)              # preparation lasted 14.5 to 15.0 s in all 10 phases seen
        self.assertGreaterEqual(PAUSE_SECONDS, pr.PHASE_MIN_SECONDS)

    def test_a_pause_that_long_cannot_have_been_inside_one_preparation_phase(self):
        """So the resumed screen was either the next phase or another wave's preparation: the pending cancel's own
        phase instance was over either way."""
        self.assertGreater(PAUSE_SECONDS, 15.0)


class TodaysRuntimeReproducesTheLog(unittest.TestCase):
    def assertOwnerCounts(self, f):
        self.assertEqual(f.count("attempt"), 2)
        self.assertEqual(f.count("acknowledged"), 1)
        self.assertEqual(f.count("interrupted"), 0)
        self.assertEqual(f.count("unacknowledged"), 1)
        self.assertEqual(f.presses, [(4, "f"), (9, "f")])    # nothing is sent after the pause: no retry

    def test_resumed_in_the_next_phase_the_pending_cancel_stops_the_run(self):
        f = run([combat(Rune.READY)] * 8)
        self.assertEqual(legacy(f.termination()), STOP)
        self.assertOwnerCounts(f)
        self.assertEqual([s for s in statuses(f) if s in ("paused", "resume", "unacknowledged", "terminated")],
                         ["paused", "resume", "unacknowledged", "terminated"])

    def test_resumed_in_the_same_phase_with_the_rune_still_active_also_stops_the_run(self):
        f = run([PA] * 8)
        self.assertEqual(legacy(f.termination()), STOP)
        self.assertOwnerCounts(f)

    def test_resumed_in_the_same_phase_in_the_expected_state_reconciles_whatever_the_pause_length(self):
        for seconds in (1.0, 5.0, PAUSE_SECONDS, 40.0):
            with self.subTest(seconds=seconds):
                f = run([PC] * 8, seconds)
                self.assertEqual(f.count("reconciled"), 1)
                self.assertEqual(f.count("unacknowledged"), 0)
                self.assertNotEqual(legacy(f.termination()), STOP)

    def test_the_stop_is_not_caused_by_the_pause_length_alone(self):
        for seconds in (1.0, PAUSE_SECONDS):
            with self.subTest(seconds=seconds):
                self.assertEqual(legacy(run([combat(Rune.READY)] * 8, seconds).termination()), STOP)


class WhatTheProposalWouldDoWithTheSameResumedScreens(unittest.TestCase):
    PHASES = ("preparation", "combat")
    RUNES = ("ready", "active", "cooldown")

    def today(self, phase, rune):
        return pending_reconciled(phase, rune, "preparation", CANCEL_EXPECTED)

    def proposed(self, phase, rune, **kw):
        args = dict(origin="pause", pending_phase="preparation", expected=CANCEL_EXPECTED, phase=phase, rune=rune,
                    ability_state="clear", retired_this_match=0, pause_seconds=PAUSE_SECONDS)
        args.update(kw)
        return pr.classify_pending_after_pause(**args)

    def test_every_resumed_screen_that_stops_today_is_retired_under_the_proposal(self):
        stops_today = [(p, r) for p in self.PHASES for r in self.RUNES if not self.today(p, r)]
        self.assertEqual(len(stops_today), 4)                 # six screens; two reconcile today (see the next test)
        for phase, rune in stops_today:
            with self.subTest(phase=phase, rune=rune):
                d = self.proposed(phase, rune)
                self.assertEqual(d.status, "obsolete")
                self.assertIn(d.reason, ("phase_ended_during_pause", "wave_unidentifiable_after_long_pause"))

    def test_the_screens_that_reconcile_today_would_also_be_retired_after_an_18_5_second_pause(self):
        """The cost of the proposal, stated plainly: an acknowledgement today becomes an indeterminate retirement."""
        reconciles_today = [(p, r) for p in self.PHASES for r in self.RUNES if self.today(p, r)]
        self.assertEqual(sorted(reconciles_today), [("preparation", "cooldown"), ("preparation", "ready")])
        for phase, rune in reconciles_today:
            d = self.proposed(phase, rune)
            self.assertEqual((d.status, d.reason), ("obsolete", "wave_unidentifiable_after_long_pause"))
            self.assertEqual(self.proposed(phase, rune, pause_seconds=5.0).status, "reconciled")   # short pause: unchanged

    def test_the_proposal_never_stops_this_log_unless_a_guard_condition_holds(self):
        retire_guards = (dict(ability_state="blocked"), dict(ability_state="unknown"), dict(retired_this_match=1))
        origin_guards = (dict(origin="stun"), dict(origin="hud"))      # these recoveries keep today's rule unchanged
        for phase in self.PHASES:
            for rune in self.RUNES:
                self.assertNotEqual(self.proposed(phase, rune).status, "unresolved")
                for g in retire_guards:
                    with self.subTest(phase=phase, rune=rune, guard=g):
                        self.assertEqual(self.proposed(phase, rune, **g).status, "unresolved")
                for g in origin_guards:
                    with self.subTest(phase=phase, rune=rune, guard=g):
                        expected = "reconciled" if self.today(phase, rune) else "unresolved"
                        self.assertEqual(self.proposed(phase, rune, **g).status, expected)

    def test_the_proposal_never_labels_a_retired_tap_acknowledged_or_interrupted(self):
        for phase in self.PHASES:
            for rune in self.RUNES:
                self.assertNotIn(self.proposed(phase, rune).status, ("acknowledged", "interrupted"))


class CurrentBranchApplicability(unittest.TestCase):
    """The proposal's six-file runtime patch (docs/proposals/bug003/obsolete-pending.patch) predates later runtime changes.
    This guard records that the pure decision function it relies on is still present and unwired, so the question 'does
    the proposal still apply' reduces to the patch text, which is checked outside the test suite."""

    def test_the_decision_function_exists_and_the_runtime_does_not_import_it(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parent.parent / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")
        self.assertNotIn("pending_reconciliation", source)
        self.assertTrue(callable(pr.classify_pending_after_pause))


if __name__ == "__main__":
    unittest.main()
