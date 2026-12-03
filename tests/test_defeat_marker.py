"""Feature #7: the positive DEFEAT header marker (scripts/defeat_marker.py). Synthetic images plus the tracked bundle."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from scripts import defeat_marker as dm
from scripts.post_match_detector import ScreenObservation
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / BUNDLE_RELATIVE


def banner(seed):
    """A textured banner-sized patch: distinct seeds give unrelated patches."""
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, dm._shape(), dtype=np.uint8)


def frame_with(patch):
    frame = np.zeros((1080, 1920, 3), np.uint8)
    x0, y0, x1, y1 = dm.DEFEAT_BOX
    frame[y0:y1, x0:x1] = patch[:, :, None]
    return frame


def obs(screen, *markers):
    return ScreenObservation(screen, tuple(sorted(markers)))


class MarkerTests(unittest.TestCase):
    def setUp(self):
        self.marker = dm.DefeatMarker(banner(1))

    def test_the_same_banner_hits_and_an_unrelated_one_does_not(self):
        self.assertGreater(self.marker.score(frame_with(banner(1))), 0.99)
        self.assertTrue(self.marker.hit(frame_with(banner(1))))
        self.assertLess(self.marker.score(frame_with(banner(2))), 0.3)
        self.assertFalse(self.marker.hit(frame_with(banner(2))))

    def test_the_threshold_sits_between_a_partial_match_and_a_full_one(self):
        a, b = banner(1).astype(float), banner(2).astype(float)
        half = np.clip(0.5 * a + 0.5 * b, 0, 255).astype(np.uint8)       # correlation about 0.7
        nearly = np.clip(0.95 * a + 0.05 * b, 0, 255).astype(np.uint8)   # correlation above 0.99
        self.assertTrue(0.5 < self.marker.score(frame_with(half)) < 0.85)
        self.assertFalse(self.marker.hit(frame_with(half)))
        self.assertTrue(self.marker.hit(frame_with(nearly)))

    def test_a_blank_frame_is_not_a_hit_and_not_an_error(self):
        self.assertFalse(self.marker.hit(np.zeros((1080, 1920, 3), np.uint8)))

    def test_only_a_1080p_frame_is_accepted(self):
        with self.assertRaises(ValueError):
            self.marker.score(np.zeros((720, 1280, 3), np.uint8))

    def test_a_flat_or_misshapen_template_is_refused(self):
        with self.assertRaises(ValueError):
            dm.DefeatMarker(np.zeros(dm._shape(), np.uint8))
        with self.assertRaises(ValueError):
            dm.DefeatMarker(banner(1)[:10])


class AdjustTests(unittest.TestCase):
    def test_no_defeat_hit_changes_nothing(self):
        for o in (obs("unknown", "summary"), obs("results", "victory_header"), obs("unknown")):
            self.assertIs(dm.adjust(o, False), o)

    def test_each_defeat_screen_is_labelled_from_positive_evidence(self):
        self.assertEqual(dm.adjust(obs("unknown", "acquired"), True), obs("progression", "acquired", "defeat_header"))
        self.assertEqual(dm.adjust(obs("unknown", "summary"), True), obs("final_summary", "defeat_header", "summary"))
        self.assertEqual(dm.adjust(obs("unknown"), True), obs("results", "defeat_header"))

    def test_progression_and_summary_together_stay_unresolved(self):
        r = dm.adjust(obs("unknown", "acquired", "summary"), True)
        self.assertEqual(r.screen, "unknown")
        self.assertIn("defeat_header", r.markers)

    def test_both_banners_at_once_are_left_alone(self):
        o = obs("unknown", "acquired", "victory_header", "summary")
        self.assertIs(dm.adjust(o, True), o)

    def test_a_screen_the_classifier_already_named_keeps_its_name(self):
        for screen in ("match_found", "map_loading", "hero_selection", "mvp", "victory_banner"):
            r = dm.adjust(obs(screen, "match_found"), True)
            self.assertEqual(r.screen, screen)
        r = dm.adjust(obs("unknown", "mvp"), True)          # a competing marker: no label from the banner alone
        self.assertEqual(r.screen, "unknown")

    def test_a_defeat_is_never_labelled_a_victory(self):
        for o in (obs("unknown", "acquired"), obs("unknown", "summary"), obs("unknown")):
            self.assertNotIn("victory_header", dm.adjust(o, True).markers)


class BundleTests(unittest.TestCase):
    def test_the_tracked_bundle_has_the_defeat_header_and_still_loads(self):
        self.assertIsNotNone(dm.load_optional(BUNDLE))
        wave, post, hero = load_bundle(BUNDLE)
        self.assertIn("victory_header", post.templates)

    def test_the_victory_header_is_not_a_defeat(self):
        marker = dm.load_optional(BUNDLE)
        _, post, _ = load_bundle(BUNDLE)
        victory = post.templates["victory_header"]
        self.assertEqual(victory.shape, dm._shape())
        self.assertLess(marker.score(frame_with(victory)), 0.5)
        self.assertGreater(marker.score(frame_with(marker.template)), 0.99)

    def _bundle_without_defeat(self, directory):
        with np.load(BUNDLE, allow_pickle=False) as data:
            arrays = {k: data[k] for k in data.files if k != dm.DEFEAT_KEY}
        path = Path(directory) / "old.npz"
        np.savez_compressed(path, **arrays)
        return path

    def test_a_bundle_without_the_key_still_loads_and_has_no_marker(self):
        with tempfile.TemporaryDirectory() as d:
            path = self._bundle_without_defeat(d)
            load_bundle(path)
            self.assertIsNone(dm.load_optional(path))

    def test_any_other_extra_entry_is_still_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with np.load(BUNDLE, allow_pickle=False) as data:
                arrays = {k: data[k] for k in data.files}
            arrays["post_something_else"] = np.zeros(3, np.uint8)
            path = Path(d) / "extra.npz"
            np.savez_compressed(path, **arrays)
            with self.assertRaises(ValueError):
                load_bundle(path)

    def test_a_missing_required_entry_is_still_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with np.load(BUNDLE, allow_pickle=False) as data:
                arrays = {k: data[k] for k in data.files if k != "post_summary"}
            path = Path(d) / "short.npz"
            np.savez_compressed(path, **arrays)
            with self.assertRaises(ValueError):
                load_bundle(path)

    def test_the_export_refuses_to_overwrite_and_to_add_twice(self):
        with tempfile.TemporaryDirectory() as d:
            existing = Path(d) / "x.npz"
            existing.write_bytes(b"x")
            with self.assertRaises(ValueError):
                dm.add_to_bundle(BUNDLE, "none.mp4", 0, existing)
            with self.assertRaises(ValueError):
                dm.add_to_bundle(BUNDLE, "none.mp4", 0, Path(d) / "y.npz")


if __name__ == "__main__":
    unittest.main()
