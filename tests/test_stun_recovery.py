"""Synthetic offline checks. No game, Windows, keyboard or mouse access."""
import unittest
import numpy as np
from scripts.pause_recovery import ResumeGate
from scripts.stun_recovery import (AbilityDetector, classify_scores, observe_recovery,
                                   pending_disposition, RecoveryRetryBudget)


CLEAR = classify_scores(.2, .2, .95)
BLOCKED = classify_scores(.2, .96, 0.)
UNKNOWN = classify_scores(.2, .2, .2)


class AbilityDetectorTests(unittest.TestCase):
    def setUp(self):
        self.detector = AbilityDetector()
        self.frame = np.zeros((720, 1280, 3), dtype=np.uint8)

    def place(self, name, x, y, color):
        a = self.detector.templates[name] != 0
        h, w = a.shape
        self.frame[y:y+h, x:x+w][a] = color

    def test_reference_shapes(self):
        self.assertEqual({n: a.shape for n, a in self.detector.templates.items()},
                         {'label': (32, 105), 'slash': (31, 31), 'key': (15, 14)})

    def test_blank_is_unknown_not_recovered(self):
        self.assertEqual(self.detector.classify(self.frame).state, 'unknown')

    def test_blocked_q_even_without_text(self):
        self.place('slash', 1183, 643, (40, 40, 220))
        o = self.detector.classify(self.frame)
        self.assertEqual(o.state, 'blocked')
        self.assertGreaterEqual(o.disabled, .99)

    def test_text_can_move(self):
        for x, y in [(334, 529), (520, 290), (720, 200)]:
            self.frame[:] = 0
            self.place('label', x, y, (255, 255, 255))
            self.assertEqual(self.detector.classify(self.frame).state, 'blocked')

    def test_positive_normal_keycap(self):
        self.place('key', 1190, 687, (255, 255, 255))
        o = self.detector.classify(self.frame)
        self.assertEqual(o.state, 'clear')
        self.assertGreaterEqual(o.normal, .99)

    def test_block_wins_over_normal_keycap(self):
        self.place('key', 1190, 687, (255, 255, 255))
        self.place('label', 500, 300, (255, 255, 255))
        self.assertEqual(self.detector.classify(self.frame).state, 'blocked')

    def test_nonfinite_is_unknown(self):
        self.assertEqual(classify_scores(float('nan'), .1, .99).state, 'unknown')

    def test_fading_text_alone_is_not_clear(self):
        self.assertEqual(classify_scores(.51, .2, .2).state, 'unknown')

    def test_wrong_aspect_or_dtype(self):
        with self.assertRaises(ValueError):
            self.detector.classify(np.zeros((100, 100, 3), dtype=np.uint8))
        with self.assertRaises(ValueError):
            self.detector.classify(self.frame.astype(np.float32))


class RecoveryGateTests(unittest.TestCase):
    def setUp(self):
        self.gate = ResumeGate()

    def observe(self, ability, phase='combat', rune='ready'):
        return observe_recovery(self.gate, ability, phase, rune, True)

    def test_stun_before_activation(self):
        self.assertFalse(self.observe(BLOCKED))
        self.assertEqual([self.observe(CLEAR) for _ in range(3)], [False, False, True])

    def test_repeated_stun_restarts_stability(self):
        self.assertFalse(self.observe(BLOCKED))
        self.assertFalse(self.observe(CLEAR))
        self.assertFalse(self.observe(CLEAR))
        self.assertFalse(self.observe(BLOCKED))
        self.assertEqual([self.observe(CLEAR) for _ in range(3)], [False, False, True])

    def test_missing_label_is_not_recovery(self):
        self.assertFalse(self.observe(BLOCKED))
        for _ in range(5):
            self.assertFalse(self.observe(UNKNOWN))
        self.assertEqual([self.observe(CLEAR) for _ in range(3)], [False, False, True])

    def test_active_and_cooldown_recovery(self):
        for rune in ('ready', 'active', 'cooldown'):
            self.gate = ResumeGate()
            self.assertFalse(self.observe(BLOCKED, rune=rune))
            self.assertEqual([self.observe(CLEAR, rune=rune) for _ in range(3)], [False, False, True])

    def test_rune_change_breaks_streak(self):
        self.assertFalse(self.observe(CLEAR, rune='active'))
        self.assertFalse(self.observe(CLEAR, rune='active'))
        self.assertEqual([self.observe(CLEAR, rune='cooldown') for _ in range(3)], [False, False, True])

    def test_unknown_breaks_streak(self):
        self.assertFalse(self.observe(CLEAR))
        self.assertFalse(self.observe(CLEAR))
        self.assertFalse(self.observe(CLEAR, rune='unknown'))
        self.assertEqual([self.observe(CLEAR) for _ in range(3)], [False, False, True])

    def test_phase_change_breaks_streak(self):
        self.assertFalse(self.observe(CLEAR))
        self.assertFalse(self.observe(CLEAR))
        self.assertEqual([self.observe(CLEAR, phase='preparation') for _ in range(3)], [False, False, True])

    def test_results_do_not_confirm_recovery(self):
        for phase in ('match_ending', 'final_summary', 'results', 'unknown', 'blessing_shop'):
            for _ in range(3):
                self.assertFalse(self.observe(CLEAR, phase=phase))

    def test_normal_resume_gate_unchanged(self):
        self.assertEqual([observe_recovery(self.gate, None, 'combat', 'ready', False) for _ in range(3)],
                         [False, False, True])


class PendingDispositionTests(unittest.TestCase):
    def test_pending_activation_recovered_active(self):
        self.assertEqual(pending_disposition('combat', 'active', 'combat', 'ready', {'active'}), 'reconciled')

    def test_pending_activation_recovered_ready(self):
        self.assertEqual(pending_disposition('combat', 'ready', 'combat', 'ready', {'active'}), 'retry_candidate')

    def test_pending_activation_recovered_cooldown(self):
        self.assertEqual(pending_disposition('combat', 'cooldown', 'combat', 'ready', {'active'}), 'interrupted')

    def test_phase_change_does_not_retry(self):
        self.assertEqual(pending_disposition('preparation', 'ready', 'combat', 'ready', {'active'}), 'interrupted')

    def test_pending_cancel(self):
        for rune in ('ready', 'cooldown'):
            self.assertEqual(pending_disposition('preparation', rune, 'preparation', 'active', {'ready','cooldown'}), 'reconciled')
        self.assertEqual(pending_disposition('preparation', 'active', 'preparation', 'active', {'ready','cooldown'}), 'retry_candidate')

    def test_recovery_budget_per_intent_and_phase(self):
        b = RecoveryRetryBudget()
        self.assertFalse(b.claim('activate', 'combat'))
        b.observe_phase('combat')
        self.assertTrue(b.claim('activate', 'combat'))
        self.assertFalse(b.claim('activate', 'combat'))
        b.observe_phase('unknown')
        b.observe_phase('combat')
        self.assertFalse(b.claim('activate', 'combat'))
        self.assertTrue(b.claim('long_wave_activate', 'combat'))
        self.assertFalse(b.claim('cancel', 'combat'))
        b.observe_phase('preparation')
        self.assertTrue(b.claim('cancel', 'preparation'))
        b.observe_phase('combat')
        self.assertTrue(b.claim('activate', 'combat'))


if __name__ == '__main__':
    unittest.main()
