"""Feature #7 Phase D (offline): the standalone read-only lobby detector.

Frames are synthetic: the shipped templates are painted at their reference boxes on a blank 1280x720 frame (and, for
the 1080p path, scaled up), so the tests run without recordings. The reference answer is ChronoDetector, whose lobby
test this detector must reproduce without constructing it. Real-recording parity and timings are measured by
docs/research/lobby_detector_parity.py and recorded in docs/research/startup_adoption_design.md.
"""
import re
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from scripts import lobby_detector as ld
from scripts.chrono_detector import REFERENCES, ChronoDetector
from scripts.lobby_detector import LobbyDetector

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "profiles" / "16x9" / "chrono_templates.npz"
CHRONO = ChronoDetector.load(BUNDLE)
LOBBY = LobbyDetector.load(BUNDLE)


def paint(frame, name, dx=0, dy=0):
    _, (x, y, x2, y2), kind = REFERENCES[name]
    t = CHRONO.templates[name]
    x, y = x + dx, y + dy
    if kind == "gray":
        frame[y:y + t.shape[0], x:x + t.shape[1]] = t[:, :, None]
    else:
        ys, xs = np.nonzero(t)
        frame[y + ys, x + xs] = (255, 255, 255)


def lobby_frame(skip=(), dx=0, dy=0, names=ld.KEYS, scale=1):
    f = np.zeros((720, 1280, 3), np.uint8)
    for name in names:
        if name not in skip:
            paint(f, name, dx, dy)
    return cv2.resize(f, (1280 * scale, 720 * scale), interpolation=cv2.INTER_CUBIC) if scale != 1 else f


def decision(o):
    return (o.lobby, o.solo_verified)


def reference(frame):
    o = CHRONO.classify(frame)
    return (o.lobby, o.solo_verified)


VARIANTS = {
    "full_solo_lobby": lobby_frame(),
    "no_event_icon": lobby_frame(skip=("lobby_event",)),
    "no_mode": lobby_frame(skip=("blood_hunt",)),
    "no_difficulty": lobby_frame(skip=("nightmare",)),
    "no_start": lobby_frame(skip=("start",)),
    "lobby_without_team_solo": lobby_frame(skip=("team_solo",)),
    "lobby_without_autofill_off": lobby_frame(skip=("autofill_off",)),
    "only_solo_markers": lobby_frame(names=ld.SOLO_KEYS),
    "shifted_within_margin": lobby_frame(dx=3, dy=-3),
    "shifted_far": lobby_frame(dx=25, dy=20),
    "blank": np.zeros((720, 1280, 3), np.uint8),
    "noise": np.random.default_rng(1).integers(0, 255, (720, 1280, 3), dtype=np.uint8),
    "white": np.full((720, 1280, 3), 255, np.uint8),
}


class DecisionTests(unittest.TestCase):
    def test_a_complete_solo_lobby_is_recognized(self):
        o = LOBBY.classify(VARIANTS["full_solo_lobby"], "exact")
        self.assertEqual(decision(o), (True, True))
        self.assertTrue(all(o.scores[k] > .95 for k in ld.KEYS))

    def test_each_missing_lobby_marker_rejects_the_lobby(self):
        for name in ("no_event_icon", "no_mode", "no_difficulty", "no_start", "only_solo_markers", "blank", "noise", "white"):
            with self.subTest(name):
                self.assertEqual(decision(LOBBY.classify(VARIANTS[name], "exact")), (False, False))

    def test_a_lobby_without_the_solo_markers_is_a_lobby_but_not_verified_solo(self):
        for name in ("lobby_without_team_solo", "lobby_without_autofill_off"):
            with self.subTest(name):
                self.assertEqual(decision(LOBBY.classify(VARIANTS[name], "exact")), (True, False))

    def test_small_shifts_are_tolerated_and_large_ones_are_not(self):
        self.assertTrue(LOBBY.classify(VARIANTS["shifted_within_margin"], "exact").lobby)
        self.assertFalse(LOBBY.classify(VARIANTS["shifted_far"], "exact").lobby)

    def test_scores_are_reported_only_for_what_was_evaluated(self):
        o = LOBBY.classify(VARIANTS["no_start"], "exact")
        self.assertEqual(set(o.scores), set(ld.LOBBY_KEYS))
        self.assertLess(o.scores["start"], ld.LOBBY_THRESHOLD)
        o = LOBBY.classify(VARIANTS["blank"], "exact")
        self.assertEqual(list(o.scores), [ld.LOBBY_KEYS[0]])


class ParityTests(unittest.TestCase):
    def test_exact_mode_gives_the_same_answer_as_the_chrono_detector(self):
        for name, frame in VARIANTS.items():
            with self.subTest(name):
                self.assertEqual(decision(LOBBY.classify(frame, "exact")), reference(frame))

    def test_auto_mode_gives_the_same_answer_as_exact_and_chrono(self):
        for name, frame in VARIANTS.items():
            with self.subTest(name):
                self.assertEqual(decision(LOBBY.classify(frame, "auto")), reference(frame))

    def test_the_1080p_path_agrees_with_the_chrono_detector(self):
        for name in ("full_solo_lobby", "lobby_without_team_solo", "no_start", "blank"):
            frame = lobby_frame(skip={"lobby_without_team_solo": ("team_solo",), "no_start": ("start",)}.get(name, ()),
                                names=ld.KEYS if name != "blank" else (), scale=1)
            big = cv2.resize(frame, (1920, 1080), interpolation=cv2.INTER_CUBIC)
            with self.subTest(name):
                expected = reference(big)
                self.assertEqual(decision(LOBBY.classify(big, "exact")), expected)
                self.assertEqual(decision(LOBBY.classify(big, "auto")), expected)

    def test_crop_mode_alone_is_not_trusted_to_accept_a_lobby(self):
        """It is documented as a prefilter: its scores can differ from exact, so `auto` always confirms with exact."""
        src = (ROOT / "scripts" / "lobby_detector.py").read_text(encoding="utf-8")
        auto = src[src.index('        if mode == "auto":'):src.index('        if mode == "exact":')]
        self.assertIn("return LobbyObservation(False, False", auto)
        self.assertNotIn("return LobbyObservation(True", auto)

    def test_auto_rejects_cheaply_with_a_single_prefilter_score(self):
        o = LOBBY.classify(VARIANTS["blank"], "auto")
        self.assertEqual((o.lobby, len(o.scores)), (False, 1))

    def test_prefilter_margin_is_wide_enough_for_the_measured_exact_to_crop_gap(self):
        """Measured on the two recordings: max |exact - crop| 0.098 for lobby templates, so a lobby template at the
        0.80 accept threshold scores at least 0.70 by crops; the prefilter at 0.60 leaves 0.10 more."""
        self.assertLessEqual(ld.PREFILTER, ld.LOBBY_THRESHOLD - .10 - .09)


class IndependenceTests(unittest.TestCase):
    def test_loading_needs_only_the_six_lobby_arrays(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "lobby_only.npz"
            np.savez(path, **{k: CHRONO.templates[k] for k in ld.KEYS})
            self.assertEqual(decision(LobbyDetector.load(path).classify(VARIANTS["full_solo_lobby"])), (True, True))

    def test_a_bundle_missing_a_lobby_template_is_rejected_by_name(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "short.npz"
            np.savez(path, **{k: CHRONO.templates[k] for k in ld.KEYS if k != "start"})
            with self.assertRaisesRegex(ValueError, "start"):
                LobbyDetector.load(path)

    def test_the_module_reads_no_settings_and_no_runtime_state(self):
        src = (ROOT / "scripts" / "lobby_detector.py").read_text(encoding="utf-8")
        imports = sorted(set(re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M)))
        self.assertEqual(imports, ["cv2", "dataclasses", "numpy", "scripts.chrono_detector"])
        code = src.split('"""', 2)[2]                     # everything after the module docstring
        for banned in ("WAVE_CHRONO", "settings", "bloodhunt", "winapi", "inputs", "ctypes", "environ"):
            self.assertNotIn(banned, code, banned)

    def test_same_templates_boxes_and_thresholds_as_the_chrono_detector(self):
        for name in ld.KEYS:
            self.assertTrue(np.array_equal(LOBBY.templates[name], CHRONO.templates[name]), name)
        self.assertEqual(ld.LOBBY_THRESHOLD, .80)
        self.assertEqual(ld.SOLO_THRESHOLDS, {"team_solo": .90, "autofill_off": .95})
        chrono_src = (ROOT / "scripts" / "chrono_detector.py").read_text(encoding="utf-8")
        self.assertIn("fixed('lobby_event') >= .80", chrono_src)
        self.assertIn("fixed('team_solo') >= .90 and fixed('autofill_off') >= .95", chrono_src)


class InputValidationTests(unittest.TestCase):
    def test_bad_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            LOBBY.classify(VARIANTS["blank"], "bogus")
        for mode in ("exact", "auto", "crops"):
            with self.assertRaises(ValueError):
                LOBBY.classify(np.zeros((720, 1280), np.uint8), mode)
            with self.assertRaises(ValueError):
                LOBBY.classify(np.zeros((720, 1280, 3), np.float32), mode)

    def test_invalid_templates_are_rejected(self):
        with self.assertRaises(ValueError):
            LobbyDetector({k: CHRONO.templates[k] for k in ld.KEYS[:-1]})
        bad = {k: CHRONO.templates[k].copy() for k in ld.KEYS}
        bad["start"] = np.zeros_like(bad["start"])
        with self.assertRaises(ValueError):
            LobbyDetector(bad)

    def test_classification_is_deterministic(self):
        f = VARIANTS["full_solo_lobby"]
        self.assertEqual(LOBBY.classify(f), LOBBY.classify(f))


if __name__ == "__main__":
    unittest.main()
