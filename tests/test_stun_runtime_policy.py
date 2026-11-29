"""Offline decision tests; no game capture, input, or Windows dependency."""
import unittest
from scripts.pause_recovery import ResumeGate
from scripts.stun_recovery import (RecoveryRetryBudget, classify_scores, observe_recovery)
from scripts.stun_runtime_policy import accounted, deferred_matches, resolve_pending

CLEAR = classify_scores(.2, .2, .99)
BLOCKED = classify_scores(.2, .95, .2)
UNKNOWN = classify_scores(.2, .2, .2)


def activation(intent="activate"):
    return (intent, "combat", "ready", {"active"}, 3., 0)


def cancellation():
    return ("cancel", "preparation", "active", {"cooldown", "ready"}, 3., 0)


class StunPolicyTests(unittest.TestCase):
    def setUp(self):
        self.budget = RecoveryRetryBudget()
        self.budget.observe_phase("combat")

    def resolve(self, rune, *, phase="combat", pending=None, confirmed="combat", paused=False):
        return resolve_pending(phase, rune, pending or activation(), self.budget,
                               confirmed, paused=paused)

    def test_expected_state_reconciles_without_retry(self):
        x = self.resolve("active")
        self.assertEqual((x.status, x.retry_intent), ("reconciled", None))

    def test_same_before_state_after_block_is_separate_interruption(self):
        x = self.resolve("ready")
        self.assertEqual((x.status, x.retry_intent), ("interrupted", "activate"))
        y = self.resolve("ready")
        self.assertEqual((y.status, y.retry_intent), ("interrupted", None))

    def test_cooldown_does_not_rearm_activation(self):
        x = self.resolve("cooldown")
        self.assertEqual((x.status, x.retry_intent), ("interrupted", None))

    def test_phase_change_does_not_rearm_previous_intent(self):
        x = self.resolve("ready", phase="preparation")
        self.assertEqual((x.status, x.retry_intent), ("interrupted", None))

    def test_unconfirmed_phase_does_not_rearm(self):
        self.assertIsNone(self.resolve("ready", confirmed="preparation").retry_intent)

    def test_pause_does_not_grant_retry_or_interruption_credit(self):
        self.assertEqual(self.resolve("ready", paused=True).status, "unresolved")
        self.assertEqual(self.resolve("active", paused=True).status, "reconciled")

    def test_cancel_recovery(self):
        self.budget.observe_phase("preparation")
        for rune in ("ready", "cooldown"):
            self.assertEqual(self.resolve(rune, phase="preparation", confirmed="preparation",
                                          pending=cancellation()).status, "reconciled")
        x = self.resolve("active", phase="preparation", confirmed="preparation", pending=cancellation())
        self.assertEqual((x.status, x.retry_intent), ("interrupted", "cancel"))

    def test_new_phase_resets_budget_but_unknown_does_not(self):
        self.assertEqual(self.resolve("ready").retry_intent, "activate")
        self.budget.observe_phase("unknown")
        self.budget.observe_phase("combat")
        self.assertIsNone(self.resolve("ready").retry_intent)
        self.budget.observe_phase("preparation")
        self.budget.observe_phase("combat")
        self.assertEqual(self.resolve("ready").retry_intent, "activate")

    def test_recovery_requires_three_fresh_consistent_observations(self):
        gate = ResumeGate()
        sequence = [BLOCKED, CLEAR, CLEAR, UNKNOWN, CLEAR, BLOCKED, CLEAR, CLEAR, CLEAR]
        self.assertEqual([observe_recovery(gate, x, "combat", "ready", True) for x in sequence],
                         [False]*8 + [True])

    def test_match_end_cannot_be_a_recovery_observation(self):
        gate = ResumeGate()
        for _ in range(3):
            self.assertFalse(observe_recovery(gate, CLEAR, "final_summary", "ready", True))

    def test_accounting_requires_all_outcomes_or_specific_final_exception(self):
        self.assertTrue(accounted(8, 8, 0, require_attempt=True))
        self.assertTrue(accounted(10, 8, 2, require_attempt=True))
        self.assertFalse(accounted(10, 8, 1))
        self.assertTrue(accounted(10, 8, 1, terminal=True))
        self.assertFalse(accounted(10, 7, 1, terminal=True))
        self.assertFalse(accounted(1, 1, 1, terminal=True))
        self.assertFalse(accounted(0, 0, 0, require_attempt=True))
        self.assertFalse(accounted(1, -1, 2))

    def test_deferred_proposal_needs_same_phase_and_state(self):
        self.assertTrue(deferred_matches("activate", "combat", "ready", "combat"))
        self.assertTrue(deferred_matches("cancel", "preparation", "active", "preparation"))
        for phase, rune, confirmed in [("combat", "cooldown", "combat"),
                                       ("combat", "ready", "preparation"),
                                       ("unknown", "ready", "combat"),
                                       ("preparation", "ready", "preparation")]:
            self.assertFalse(deferred_matches("activate", phase, rune, confirmed))


if __name__ == "__main__":
    unittest.main()
