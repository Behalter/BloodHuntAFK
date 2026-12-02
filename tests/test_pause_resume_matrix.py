"""BUG-003 synthetic pause/resume reconciliation matrix (characterization only).

These tests pin down what the runtime does TODAY when the operator pauses and
resumes, across the distinctions that matter: a pre-pause action that was
acknowledged, one still awaiting acknowledgement, whether the phase changed
during the pause, and whether the observations after resume are reliable.

They change no behavior. Where today's behavior is the subject of BUG-003
(an unresolved pre-pause tap ends the session even when the phase has moved
on), the test asserts the current protective stop and says so; if a behavior
change is later approved, these are the tests to update deliberately.

Evidence label: mocked integration testing on the development machine. Not
Windows acceptance. Frames are scripted detections; time is a fake clock.
"""
import itertools
import unittest

try:
    from tests.test_stun_runtime_integration import (
        ARM, ACTIVE, READY, COOLDOWN, UNK, RuntimeFixture, combat, prep)
except ImportError:  # running with -s tests
    from test_stun_runtime_integration import (
        ARM, ACTIVE, READY, COOLDOWN, UNK, RuntimeFixture, combat, prep)

from bloodhunt.wave_state import Rune
from scripts.pause_recovery import ResumeGate, pending_reconciled

UNRESOLVED = "STOPPED: pre-pause Rune tap unresolved; no automatic retry."
NOT_VERIFIED = "STOPPED: resume state not verified within 30 seconds."

# With ARM = 4 frames, the activation tap is sent at frame index 4 and the
# cancel tap (after three ACTIVE frames, then prep/active) at frame index 9.
ACTIVATE_TAP_AT = 4
CANCEL_TAP_AT = 9
PREP_ACTIVE = prep(Rune.ACTIVE)
PREP_COOLDOWN = prep(Rune.COOLDOWN)
PREP_READY = prep(Rune.READY)


def run(frames, **kw):
    return RuntimeFixture(frames, trace=False, **kw).run()


def legacy(text):
    """The stop phrase without the bracketed diagnostic fields added after it (scripts/stop_diagnostics.py)."""
    return text.split(" [")[0]


class AcknowledgedBeforePauseTests(unittest.TestCase):
    """Nothing is pending, so resume only needs a fresh, stable HUD."""

    def test_same_state_resumes(self):
        f = run(ARM + [ACTIVE] * 13, pause_after=8)
        self.assertEqual(f.count("acknowledged", "activate"), 1)
        self.assertEqual((f.count("paused"), f.count("resume"), f.count("recovered")), (1, 1, 1))
        self.assertIn("operator stop", f.termination())
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f")])      # no repeat tap

    def test_phase_changed_during_pause_resumes_on_fresh_stable_state(self):
        f = run(ARM + [ACTIVE] * 3 + [PREP_COOLDOWN] * 10, pause_after=8)
        self.assertEqual(f.count("recovered"), 1)
        self.assertIn("operator stop", f.termination())
        self.assertEqual(f.count("interrupted"), 0)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f")])


class PendingActivationTests(unittest.TestCase):
    """Tap sent, acknowledgement still outstanding when the pause begins."""

    def test_expected_state_after_resume_reconciles_without_retry(self):
        f = run(ARM + [ACTIVE] * 10, pause_after=5)
        self.assertEqual(f.count("reconciled", "activate"), 1)
        self.assertEqual(f.count("interrupted"), 0)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f")])
        self.assertIn("operator stop", f.termination())

    def test_unchanged_state_is_protective_stop_without_retry(self):
        f = run(ARM + [READY] * 10, pause_after=5)
        self.assertEqual(legacy(f.termination()), UNRESOLVED)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f")])      # never re-sent
        self.assertEqual((f.count("acknowledged"), f.count("interrupted")), (0, 0))
        self.assertEqual(f.count("unacknowledged", "activate"), 1)

    def test_phase_changed_during_pause_is_protective_stop_today(self):
        """BUG-003 current behavior: a moved-on phase cannot reconcile the old tap."""
        f = run(ARM + [READY] + [PREP_READY] * 10, pause_after=5)
        self.assertEqual(legacy(f.termination()), UNRESOLVED)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f")])
        self.assertEqual((f.count("acknowledged"), f.count("interrupted")), (0, 0))


class PendingCancelTests(unittest.TestCase):
    # Ten frames (indices 0-9): the cancel tap is sent while frame 9 is processed
    # and the pause begins after frame 10, so frames after `base` are post-resume.
    base = ARM + [ACTIVE] * 3 + [PREP_ACTIVE] * 3

    def test_expected_state_after_resume_reconciles_without_retry(self):
        for expected in (PREP_COOLDOWN, PREP_READY):
            with self.subTest(expected=expected.d.rune.value):
                f = run(self.base + [expected] * 8, pause_after=CANCEL_TAP_AT + 1)
                self.assertEqual(f.count("reconciled", "cancel"), 1)
                self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f"), (CANCEL_TAP_AT, "f")])
                self.assertIn("operator stop", f.termination())

    def test_cancel_not_effective_is_protective_stop_without_retry(self):
        f = run(self.base + [PREP_ACTIVE] * 8, pause_after=CANCEL_TAP_AT + 1)
        self.assertEqual(legacy(f.termination()), UNRESOLVED)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f"), (CANCEL_TAP_AT, "f")])
        self.assertEqual(f.count("unacknowledged", "cancel"), 1)

    def test_phase_changed_during_pause_is_protective_stop_today(self):
        """The reported RC2 BUG-003 shape: cancel tap, pause, resume into a later phase."""
        f = run(self.base + [READY] * 8, pause_after=CANCEL_TAP_AT + 1)
        self.assertEqual(legacy(f.termination()), UNRESOLVED)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f"), (CANCEL_TAP_AT, "f")])
        self.assertEqual(f.count("reconciled"), 0)
        self.assertEqual(f.count("interrupted"), 0)    # an unknown outcome is not relabelled


class UnreliableResumeObservationTests(unittest.TestCase):
    """Without fresh reliable observations the run must stop, never guess."""
    LONG = 80   # frames: more than the 30 s resume verification window

    def test_unknown_hud_after_resume_times_out_without_input(self):
        f = run(ARM + [ACTIVE] * 3 + [UNK] * self.LONG, pause_after=8)
        self.assertEqual(legacy(f.termination()), NOT_VERIFIED)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f")])

    def test_unknown_hud_with_pending_tap_times_out_without_input(self):
        f = run(ARM + [UNK] * self.LONG, pause_after=5)
        self.assertEqual(legacy(f.termination()), NOT_VERIFIED)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f")])
        self.assertEqual((f.count("reconciled"), f.count("acknowledged")), (0, 0))

    def test_flickering_observations_never_satisfy_the_gate(self):
        flicker = list(itertools.islice(itertools.cycle([ACTIVE, COOLDOWN, READY]), self.LONG))
        f = run(ARM + [ACTIVE] * 3 + flicker, pause_after=8)
        self.assertEqual(legacy(f.termination()), NOT_VERIFIED)
        self.assertEqual(f.presses, [(ACTIVATE_TAP_AT, "f")])

    def test_two_good_observations_are_not_enough(self):
        f = run(ARM + [READY] + [ACTIVE] * 2 + [UNK] * self.LONG, pause_after=5)
        self.assertEqual(legacy(f.termination()), NOT_VERIFIED)
        self.assertEqual(f.count("reconciled"), 0)


class PureReconciliationTableTests(unittest.TestCase):
    """The reconciliation predicate: observed state only, never causation."""
    SPECS = {"activate": ("combat", {"active"}),
             "cancel": ("preparation", {"cooldown", "ready"})}

    def test_truth_table(self):
        for intent, (pending_phase, expected) in self.SPECS.items():
            for phase, rune in itertools.product(("preparation", "combat", "unknown", "final_summary"),
                                                 ("ready", "active", "cooldown", "unknown")):
                with self.subTest(intent=intent, phase=phase, rune=rune):
                    self.assertEqual(
                        pending_reconciled(phase, rune, pending_phase, expected),
                        phase == pending_phase and rune in expected)

    def test_gate_needs_three_identical_reliable_observations(self):
        for phase, rune in itertools.product(("preparation", "combat"), ("ready", "active", "cooldown")):
            gate = ResumeGate()
            self.assertEqual([gate.observe(phase, rune) for _ in range(3)], [False, False, True])
        for phase, rune in (("unknown", "unknown"), ("combat", "unknown"), ("final_summary", "ready"),
                            ("victory_banner", "active"), ("blessing_shop", "ready")):
            gate = ResumeGate()
            self.assertFalse(any(gate.observe(phase, rune) for _ in range(10)))


if __name__ == "__main__":
    unittest.main()
