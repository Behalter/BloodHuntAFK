"""Boss-phase "Phase" cue prototype: mechanics and safety properties on synthetic frames.

Offline; no recordings and no game. These tests cannot show real-world accuracy (that needs the
private recordings, see docs/research/boss_phase_experiment.py); they pin down the behavior that
must never regress: the cue reads the word, tolerates colourful clutter, ignores other text, and the
combination rule can only upgrade an unknown phase.
"""
import itertools
import unittest

import cv2
import numpy as np

from scripts import boss_phase_candidate as bp

X0, Y0, X1, Y1 = bp.BOX


def frame(background="dark", text=True, text_xy=None, word="Phase", seed=0):
    f = np.zeros((1080, 1920, 3), dtype=np.uint8)
    rng = np.random.default_rng(seed)
    if background == "stripes":      # saturated multicolour bands like an animated billboard
        for k, color in enumerate([(255, 80, 0), (0, 255, 255), (255, 0, 255), (0, 200, 255), (255, 255, 0)]):
            band = np.zeros_like(f[:, :, 0])
            cv2.line(band, (0, 40 + 25 * k), (400, 0 + 25 * k), 255, 20)
            f[band > 0] = color
        f[:, :, :] = np.maximum(f, 20)
    elif background == "bright":
        f[:] = (235, 225, 215)
    elif background == "noise":
        f[:] = rng.integers(0, 60, f.shape, dtype=np.uint8)
    if text:
        x, y = text_xy or (X0 + 1, Y1 - 2)
        cv2.putText(f, word, (x, y), cv2.FONT_HERSHEY_SIMPLEX, .62, (255, 255, 255), 2, cv2.LINE_AA)
    return f


class TemplateTests(unittest.TestCase):
    def test_template_shape_and_plausibility(self):
        t = bp.build_template([frame(), frame("noise", seed=1), frame("noise", seed=2)])
        self.assertEqual(set(t), {"light", "contrast"})
        for template in t.values():
            self.assertEqual(template.shape, (Y1 - Y0, X1 - X0))
            self.assertTrue(.08 < np.count_nonzero(template) / template.size < .85)

    def test_template_rejects_frames_without_the_word(self):
        with self.assertRaises(ValueError):
            bp.build_template([frame(text=False)] * 3)

    def test_template_needs_frames(self):
        with self.assertRaises(ValueError):
            bp.build_template([])

    def test_consensus_ignores_per_frame_clutter(self):
        clean = bp.build_template([frame()] * 3)
        noisy = bp.build_template([frame("noise", seed=s) for s in range(5)])
        agreement = (clean["light"] == noisy["light"]).mean()
        self.assertGreater(agreement, .9)


class CueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = bp.build_template([frame(), frame("noise", seed=1), frame("noise", seed=2)])

    def test_word_on_dark_background_scores_high(self):
        self.assertGreater(bp.score(frame(), self.t), .95)

    def test_word_survives_small_position_shift(self):
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (4, 4)):
            with self.subTest(dx=dx, dy=dy):
                f = frame(text_xy=(X0 + 1 + dx, Y1 - 2 + dy))
                self.assertGreater(bp.score(f, self.t), bp.THRESHOLD)

    def test_word_over_saturated_stripes_still_scores_well(self):
        self.assertGreater(bp.score(frame("stripes"), self.t), bp.THRESHOLD)

    def test_word_over_noisy_background(self):
        self.assertGreater(bp.score(frame("noise", seed=9), self.t), bp.THRESHOLD)

    def test_no_word_scores_low_on_every_background(self):
        for bg in ("dark", "stripes", "bright", "noise"):
            with self.subTest(background=bg):
                self.assertLess(bp.score(frame(bg, text=False), self.t), .5)

    def test_other_text_in_the_same_place_scores_low(self):
        for word in ("Results", "VICTORY", "Shop", "Prepare", "Defeat"):
            with self.subTest(word=word):
                self.assertLess(bp.score(frame(word=word), self.t), bp.THRESHOLD)

    def test_text_elsewhere_does_not_score(self):
        f = frame(text=False)
        cv2.putText(f, "Phase", (900, 500), cv2.FONT_HERSHEY_SIMPLEX, .62, (255, 255, 255), 2, cv2.LINE_AA)
        self.assertLess(bp.score(f, self.t), .5)

    def test_wrong_frame_shape_is_rejected(self):
        for bad in (np.zeros((720, 1280, 3), np.uint8), np.zeros((1080, 1920), np.uint8)):
            with self.assertRaises(ValueError):
                bp.score(bad, self.t)

    def test_score_is_deterministic_and_does_not_modify_the_frame(self):
        f = frame("stripes")
        before = f.tobytes()
        a, b = bp.score(f, self.t), bp.score(f, self.t)
        self.assertEqual(a, b)
        self.assertEqual(f.tobytes(), before)


class CombinationRuleTests(unittest.TestCase):
    PHASES = ("unknown", "preparation", "combat", "match_ending", "post_match")

    def test_only_unknown_is_ever_upgraded_and_only_to_combat(self):
        for phase, score, known in itertools.product(self.PHASES, (0., .5, .87, .88, .99), (True, False)):
            out = bp.apply_candidate(phase, score, known)
            if phase == "unknown" and known and score >= bp.THRESHOLD:
                self.assertEqual(out, "combat")
            else:
                self.assertEqual(out, phase, (phase, score, known))

    def test_preparation_ending_and_post_match_are_never_overridden(self):
        for phase in ("preparation", "match_ending", "post_match", "combat"):
            self.assertEqual(bp.apply_candidate(phase, 1.0, True), phase)

    def test_requires_a_classifiable_f_icon(self):
        self.assertEqual(bp.apply_candidate("unknown", 1.0, False), "unknown")

    def test_threshold_is_the_existing_header_threshold_and_not_lowered(self):
        self.assertEqual(bp.THRESHOLD, .88)
        self.assertEqual(bp.apply_candidate("unknown", .879, True), "unknown")


class EndToEndOnSyntheticSequenceTests(unittest.TestCase):
    """Ability availability is untouched: the combination rule has no input from the ability
    detector and returns only a phase, so a stun cannot be hidden or created by it."""

    def test_rule_signature_has_no_ability_input(self):
        import inspect
        params = set(inspect.signature(bp.apply_candidate).parameters)
        self.assertEqual(params, {"baseline_phase", "cue_score", "rune_known", "threshold"})


if __name__ == "__main__":
    unittest.main()
