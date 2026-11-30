"""Pending Rune acknowledgement versus the blessing-shop overlay (RC3 finding A): characterization only.

These pin down what the runtime does TODAY and change no behavior. Source rule (bloodhunt/wave_runtime.py,
the `if pending is not None:` block): a pending tap is acknowledged after TWO CONSECUTIVE observations of an
expected Rune state. The same condition that aborts on a 3 s timeout or a phase change also aborts on any
blessing_shop frame, and it is checked BEFORE the observation is counted, so an overlay frame can arrive
after one expected observation and abort the run with the acknowledgement one step short.

Evidence label: mocked integration testing on the development machine; not Windows acceptance. The scripted
timeline mirrors the RC3 finding (cancel, Rune still active, one cooldown observation, overlay) and is NOT
a reproduction from the private session CSVs, which were not available here.
"""
import unittest

try:
    from tests.test_stun_runtime_integration import ARM, ACTIVE, READY, RuntimeFixture, frame, prep
except ImportError:
    from test_stun_runtime_integration import ARM, ACTIVE, READY, RuntimeFixture, frame, prep

from bloodhunt.wave_state import Phase, Rune

PA, PC, PR = prep(Rune.ACTIVE), prep(Rune.COOLDOWN), prep(Rune.READY)
SHOP = frame(Phase.UNKNOWN, screen="blessing_shop")
CANCEL_BASE = ARM + [ACTIVE] * 3 + [PA] * 3          # activation acknowledged; cancel tap sent at frame 9
ABORT = "ABORTED: acknowledgement timeout or phase/overlay change."


def run(frames, **kw):
    return RuntimeFixture(frames, trace=False, **kw).run()


def cancel_events(f):
    return [r["status"] for r in f.events if r["intent"] == "cancel"]


class OverlayAfterOneObservationTests(unittest.TestCase):
    def test_the_reported_timeline_aborts_one_observation_short(self):
        """Tap, Rune still active, ONE cooldown observation, then the shop overlay."""
        f = run(CANCEL_BASE + [PA] * 2 + [PC] + [SHOP] * 3)
        self.assertTrue(f.termination().startswith(ABORT), f.termination())
        self.assertEqual(cancel_events(f), ["attempt", "unacknowledged"])
        self.assertEqual(f.count("acknowledged", "cancel"), 0)
        self.assertEqual(f.presses, [(4, "f"), (9, "f")])           # the tap is never repeated

    def test_ready_counts_like_cooldown_for_a_cancel(self):
        f = run(CANCEL_BASE + [PA] * 2 + [PR] + [SHOP] * 3)
        self.assertTrue(f.termination().startswith(ABORT), f.termination())

    def test_overlay_before_any_expected_observation_aborts(self):
        f = run(CANCEL_BASE + [PA] + [SHOP] * 3)
        self.assertTrue(f.termination().startswith(ABORT), f.termination())
        self.assertEqual(f.count("acknowledged", "cancel"), 0)

    def test_an_overlay_cannot_be_waited_out_even_if_expected_states_follow(self):
        """The abort happens at the overlay frame; later cooldown frames never get counted."""
        f = run(CANCEL_BASE + [PC] + [SHOP] + [PC] * 6)
        self.assertTrue(f.termination().startswith(ABORT), f.termination())
        self.assertEqual(f.count("acknowledged", "cancel"), 0)


class AcknowledgementCompletedBeforeOverlayTests(unittest.TestCase):
    def test_two_consecutive_expected_observations_then_overlay_is_not_an_abort(self):
        f = run(CANCEL_BASE + [PC] * 2 + [SHOP] * 3)
        self.assertEqual(f.count("acknowledged", "cancel"), 1)
        self.assertNotEqual(f.termination(), ABORT)

    def test_an_overlay_with_nothing_pending_does_not_stop_the_run(self):
        f = run(ARM + [ACTIVE] * 4 + [SHOP] * 3 + [ACTIVE] * 3)
        self.assertEqual(f.count("acknowledged", "activate"), 1)
        self.assertNotEqual(f.termination(), ABORT)


class RuleSemanticsTests(unittest.TestCase):
    def test_a_cooldown_pair_is_an_acknowledgement_whatever_caused_the_cooldown(self):
        """The rule reads observed state only: it cannot tell a landed cancel from a Rune that simply ran out."""
        f = run(CANCEL_BASE + [PC] * 4)
        self.assertEqual(f.count("acknowledged", "cancel"), 1)
        self.assertIn("two subsequent expected HUD observations",
                      next(r["details"] for r in f.events if r["status"] == "acknowledged" and r["intent"] == "cancel"))

    def test_streak_is_reset_by_a_non_expected_observation(self):
        f = run(CANCEL_BASE + [PC, PA, PC] + [PC] * 2)
        self.assertEqual(f.count("acknowledged", "cancel"), 1)

    def test_the_three_causes_share_the_legacy_phrase_but_are_now_told_apart(self):
        """P0 closed the diagnostic gap: same legacy prefix, distinct cause field (was identical text before)."""
        overlay = run(CANCEL_BASE + [PC] + [SHOP] * 2)
        timeout = run(CANCEL_BASE + [PA] * 12)
        phase = run(CANCEL_BASE + [READY] * 4)
        for f_ in (overlay, timeout, phase):
            self.assertTrue(f_.termination().startswith(ABORT))
        causes = [f_.termination().split("cause=")[1].split(";")[0] for f_ in (overlay, timeout, phase)]
        self.assertEqual(causes, ["overlay", "deadline", "phase_change"])

    def test_contradictory_state_is_a_distinct_abort(self):
        """An activation whose Rune goes to cooldown (never active) is a different, named abort."""
        f = run(ARM + [READY] + [frame(Phase.COMBAT, Rune.COOLDOWN)] * 4)
        self.assertTrue(f.termination().startswith("ABORTED: contradictory Rune acknowledgement."), f.termination())


if __name__ == "__main__":
    unittest.main()
