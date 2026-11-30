"""Guarded boss-phase path (BUG-002): the orchestrator, the guard cues and the embedded templates.

Offline and synthetic: no recordings, no game. Real-world accuracy is measured by
docs/research/boss_phase_guard_experiment.py on the private recordings; these tests pin down the
rules that must never regress: what is upgraded, what is never touched, laziness, and failure isolation.
"""
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from bloodhunt.wave_state import Phase, Rune
from scripts import boss_phase_candidate as bp
from scripts import boss_phase_guard as bg
from scripts import boss_phase_runtime as rt
from scripts import boss_phase_templates as embedded
from scripts.analyze_video import Detection, F_GLYPH
from scripts.post_match_detector import ScreenObservation

X0, Y0, X1, Y1 = bp.BOX
EXPECTED_TEMPLATE_COUNTS = ([(256, 248), (245, 231)], [1620, 1752])
RING = (bg.BAND[0] + bg.RING_CENTER[0], bg.BAND[1] + bg.RING_CENTER[1])      # screen coordinates
F_MASK = np.zeros((F_GLYPH[3] - F_GLYPH[1], F_GLYPH[2] - F_GLYPH[0]), dtype=np.bool_)
F_MASK[12:-12, 15:-15] = True


def screen_frame(text=True, ring=True, panel=True, f_icon=True, noise_seed=None):
    f = np.zeros((1080, 1920, 3), dtype=np.uint8)
    if noise_seed is not None:
        f[:] = np.random.default_rng(noise_seed).integers(0, 50, f.shape, dtype=np.uint8)
    if f_icon:
        x0, y0, x1, y1 = F_GLYPH
        f[y0 + 12:y1 - 12, x0 + 15:x1 - 15] = (230, 230, 230)
    if text:
        cv2.putText(f, "Phase", (X0 + 1, Y1 - 2), cv2.FONT_HERSHEY_SIMPLEX, .62, (255, 255, 255), 2, cv2.LINE_AA)
    if panel:     # a synthetic stand-in for the boss panel frame: a long track with winged ends
        cv2.rectangle(f, (680, 136), (1250, 150), (200, 200, 200), 2)
        cv2.line(f, (600, 120), (680, 136), (200, 200, 200), 2)
        cv2.line(f, (1330, 120), (1250, 136), (200, 200, 200), 2)
        cv2.line(f, (640, 150), (960, 162), (200, 200, 200), 2)
        cv2.line(f, (960, 162), (1280, 150), (200, 200, 200), 2)
        cv2.rectangle(f, (700, 108), (860, 124), (150, 150, 150), 1)
    if ring:
        cv2.circle(f, RING, 21, (255, 255, 255), 2, cv2.LINE_AA)
    return f


def detection(phase=Phase.UNKNOWN):
    return Detection(phase, Rune.UNKNOWN, 0, 0, 0)


QUIET = ScreenObservation("unknown", ())


def make_cue(**kw):
    frames = [screen_frame(), screen_frame(noise_seed=1), screen_frame(noise_seed=2)]
    text = bp.build_template(frames)
    # the panel outline is built WITHOUT the portrait ring so the two guard cues are tested separately
    panel = bg.build_panel_template([bg.band(screen_frame(ring=False, noise_seed=s)) for s in (None, 1, 2)])
    return rt.BossPhaseCue(text_templates=text, panel_template=panel, **kw)


class UpgradeRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cue = make_cue()

    def apply(self, frame, phase=Phase.UNKNOWN, screen=QUIET, f_glyph=F_MASK, cue=None):
        return (cue or self.cue).apply(detection(phase), screen, frame, f_glyph)

    def test_all_evidence_upgrades_unknown_to_combat_with_the_classified_rune(self):
        d, info = self.apply(screen_frame())
        self.assertIs(d.phase, Phase.COMBAT)
        self.assertIs(d.rune, Rune.READY)               # from the existing F-icon reading
        self.assertEqual(info["applied"], 1)
        self.assertGreater(info["cue"], .88)
        self.assertGreater(info["panel"], bg.PANEL_THRESHOLD)
        self.assertGreater(info["ring"], bg.RING_THRESHOLD)

    def test_the_phase_word_alone_is_not_enough(self):
        """Preparation shows the Phase word too: without boss-panel evidence nothing is upgraded."""
        d, info = self.apply(screen_frame(panel=False, ring=False))
        self.assertIs(d.phase, Phase.UNKNOWN)
        self.assertEqual(info["applied"], 0)

    def test_each_guard_cue_is_required(self):
        for kw in (dict(panel=False), dict(ring=False)):
            with self.subTest(missing=kw):
                d, info = self.apply(screen_frame(**kw))
                self.assertIs(d.phase, Phase.UNKNOWN)
                self.assertEqual(info["applied"], 0)

    def test_the_phase_cue_is_required(self):
        d, info = self.apply(screen_frame(text=False))
        self.assertIs(d.phase, Phase.UNKNOWN)
        self.assertLess(info["cue"], .88)

    def test_a_classifiable_f_icon_is_required(self):
        d, info = self.apply(screen_frame(f_icon=False))
        self.assertIs(d.phase, Phase.UNKNOWN)
        self.assertEqual(info["applied"], 0)

    def test_only_unknown_phases_are_ever_touched(self):
        for phase in (Phase.PREPARATION, Phase.COMBAT, Phase.MATCH_ENDING, Phase.POST_MATCH):
            with self.subTest(phase=phase):
                d, info = self.apply(screen_frame(), phase=phase)
                self.assertIs(d.phase, phase)
                self.assertIsNone(info)             # the frame was not even looked at

    def test_post_match_classifier_evidence_blocks_the_upgrade(self):
        """A results screen plus an upgraded combat phase would create a conflicting-evidence stop."""
        for screen in (ScreenObservation("results", ()), ScreenObservation("unknown", ("mvp",)),
                       ScreenObservation("victory_banner", ("victory_banner",))):
            with self.subTest(screen=screen):
                d, info = self.apply(screen_frame(), screen=screen)
                self.assertIs(d.phase, Phase.UNKNOWN)
                self.assertIsNone(info)

    def test_missing_image_or_glyph_is_ignored_not_an_error(self):
        cue = make_cue()
        self.assertEqual(cue.apply(detection(), QUIET, object(), F_MASK)[1], None)
        self.assertEqual(cue.apply(detection(), QUIET, screen_frame(), None)[1], None)
        self.assertFalse(cue.disabled)

    def test_ability_is_not_an_input(self):
        import inspect
        self.assertEqual(list(inspect.signature(rt.BossPhaseCue.apply).parameters),
                         ["self", "detection", "screen", "image", "f_glyph"])

    def test_the_frame_is_never_modified(self):
        f = screen_frame()
        before = f.tobytes()
        self.apply(f)
        self.assertEqual(f.tobytes(), before)

    def test_clutter_does_not_defeat_the_cue(self):
        d, _ = self.apply(screen_frame(noise_seed=7))
        self.assertIs(d.phase, Phase.COMBAT)


class LazinessTests(unittest.TestCase):
    def test_guard_scores_are_only_computed_when_the_cheap_cue_passes(self):
        cue = make_cue()
        calls = []
        with patch.object(bg, "panel_score", side_effect=lambda *a: calls.append("panel") or 1.0), \
             patch.object(bg, "ring_score", side_effect=lambda *a: calls.append("ring") or 99.0):
            cue.apply(detection(), QUIET, screen_frame(text=False), F_MASK)
            self.assertEqual(calls, [])
            cue.apply(detection(), QUIET, screen_frame(), F_MASK)
            self.assertEqual(calls, ["panel", "ring"])

    def test_ring_is_not_computed_when_the_panel_is_missing(self):
        cue = make_cue()
        calls = []
        with patch.object(bg, "ring_score", side_effect=lambda *a: calls.append("ring") or 99.0):
            cue.apply(detection(), QUIET, screen_frame(panel=False), F_MASK)
        self.assertEqual(calls, [])


class FailureIsolationTests(unittest.TestCase):
    def test_an_error_disables_the_path_reports_once_and_never_raises(self):
        errors = []
        cue = make_cue(on_error=errors.append)
        bad = np.zeros((720, 1280, 3), dtype=np.uint8)           # not 1920x1080
        d, info = cue.apply(detection(), QUIET, bad, F_MASK)
        self.assertIsNone(info)
        self.assertTrue(cue.disabled)
        self.assertEqual(len(errors), 1)
        d2, info2 = cue.apply(detection(), QUIET, screen_frame(), F_MASK)      # stays off
        self.assertIs(d2.phase, Phase.UNKNOWN)
        self.assertEqual(len(errors), 1)

    def test_a_failing_error_callback_cannot_escape(self):
        def boom(_):
            raise RuntimeError("x")
        cue = make_cue(on_error=boom)
        cue.apply(detection(), QUIET, np.zeros((10, 10, 3), np.uint8), F_MASK)
        self.assertTrue(cue.disabled)


class EmbeddedTemplateTests(unittest.TestCase):
    def test_templates_decode_to_plausible_masks(self):
        texts = embedded.text_templates()
        self.assertEqual(len(texts), 2)                      # one set per source recording
        for text in texts:
            self.assertEqual(set(text), {"light", "contrast"})
            for name, t in text.items():
                self.assertEqual(t.shape, (Y1 - Y0, X1 - X0), name)
                self.assertTrue(.08 < np.count_nonzero(t) / t.size < .85, name)
        panels = embedded.panel_templates()
        self.assertEqual(len(panels), 2)
        for panel in panels:
            self.assertEqual(panel.shape, (bg.PANEL[3] - bg.PANEL[1], bg.PANEL[2] - bg.PANEL[0]))
            self.assertTrue(.005 < np.count_nonzero(panel) / panel.size < .30)

    def test_templates_are_unchanged(self):
        """Pins the generated constants: regenerate deliberately with build_boss_phase_templates.py."""
        counts = ([(int(np.count_nonzero(t["light"])), int(np.count_nonzero(t["contrast"])))
                   for t in embedded.text_templates()],
                  [int(np.count_nonzero(p)) for p in embedded.panel_templates()])
        self.assertEqual(counts, EXPECTED_TEMPLATE_COUNTS)

    def test_default_construction_uses_the_embedded_templates(self):
        cue = rt.BossPhaseCue()
        self.assertFalse(cue.disabled)
        self.assertEqual((len(cue.texts), len(cue.panels)), (2, 2))
        self.assertEqual(cue.panels[0].shape, embedded.panel_templates()[0].shape)

    def test_corrupt_constants_are_rejected(self):
        with self.assertRaises(ValueError):
            embedded._decode((100, 100, ("eNpjYAAAAAIAAQ==",)))


class GuardCueTests(unittest.TestCase):
    def test_modes(self):
        p, r = bg.PANEL_THRESHOLD, bg.RING_THRESHOLD
        self.assertTrue(bg.guard_present(p, None, "panel"))
        self.assertFalse(bg.guard_present(p - .01, r, "panel"))
        self.assertTrue(bg.guard_present(None, r, "ring"))
        self.assertTrue(bg.guard_present(p, r, "both"))
        self.assertFalse(bg.guard_present(p, r - 1, "both"))
        self.assertTrue(bg.guard_present(p, r - 1, "either"))
        with self.assertRaises(ValueError):
            bg.guard_present(p, r, "other")

    def test_apply_guarded_only_upgrades_unknown_with_everything_present(self):
        for phase in ("preparation", "combat", "match_ending", "post_match"):
            self.assertEqual(bg.apply_guarded(phase, 1., True, 1., 100., "both"), phase)
        self.assertEqual(bg.apply_guarded("unknown", 1., True, 1., 100., "both"), "combat")
        self.assertEqual(bg.apply_guarded("unknown", .879, True, 1., 100., "both"), "unknown")
        self.assertEqual(bg.apply_guarded("unknown", 1., False, 1., 100., "both"), "unknown")
        self.assertEqual(bg.apply_guarded("unknown", 1., True, 0., 100., "both"), "unknown")

    def test_ring_alone_does_not_see_text_or_other_shapes(self):
        flat = bg.band(screen_frame(ring=False, panel=False, text=False))
        self.assertLess(bg.ring_score(flat), bg.RING_THRESHOLD)
        self.assertGreater(bg.ring_score(bg.band(screen_frame(ring=True, panel=False))), bg.RING_THRESHOLD)

    def test_thresholds_are_new_features_own_and_the_cue_threshold_is_unchanged(self):
        self.assertEqual(bp.THRESHOLD, .88)

    def test_bad_frame_shape_is_rejected(self):
        with self.assertRaises(ValueError):
            bg.band(np.zeros((720, 1280, 3), np.uint8))


if __name__ == "__main__":
    unittest.main()
