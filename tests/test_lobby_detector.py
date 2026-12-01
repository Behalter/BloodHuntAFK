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
        for name in ("no_mode", "no_start", "only_solo_markers", "blank", "noise", "white"):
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
    def test_exact_mode_with_the_calibrated_label_gives_the_same_answer_as_the_chrono_detector(self):
        for name, frame in VARIANTS.items():
            with self.subTest(name):
                self.assertEqual(LOBBY.classify(frame, "exact").matches_chrono(), reference(frame))

    def test_auto_mode_gives_the_same_answer_as_exact_and_chrono(self):
        for name, frame in VARIANTS.items():
            with self.subTest(name):
                self.assertEqual(decision(LOBBY.classify(frame, "auto")), decision(LOBBY.classify(frame, "exact")))
                self.assertEqual(LOBBY.classify(frame, "auto").matches_chrono(), reference(frame))

    def test_the_1080p_path_agrees_with_the_chrono_detector(self):
        for name in ("full_solo_lobby", "lobby_without_team_solo", "no_start", "blank"):
            frame = lobby_frame(skip={"lobby_without_team_solo": ("team_solo",), "no_start": ("start",)}.get(name, ()),
                                names=ld.KEYS if name != "blank" else (), scale=1)
            big = cv2.resize(frame, (1920, 1080), interpolation=cv2.INTER_CUBIC)
            with self.subTest(name):
                expected = reference(big)
                self.assertEqual(LOBBY.classify(big, "exact").matches_chrono(), expected)
                self.assertEqual(LOBBY.classify(big, "auto").matches_chrono(), expected)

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


def glyph_columns(a):
    """Columns of the last ink run of a template: the difficulty digit of \"NIGHTMARE 1\"."""
    contrast = a.astype(float).std(axis=0)
    ink = contrast > .45 * contrast.max()
    end = len(ink) - 1
    while end > 0 and not ink[end]:
        end -= 1
    start = end
    while start > 0 and ink[start - 1]:
        start -= 1
    return start, end + 1


def frame_with_label(label):
    """A full solo lobby whose difficulty label is the given array (None = no label at all)."""
    f = lobby_frame(skip=("nightmare",))
    if label is not None:
        _, (x, y, x2, y2), _ = REFERENCES["nightmare"]
        f[y:y + label.shape[0], x:x + label.shape[1]] = label[:, :, None]
    return f


def altered_labels():
    base = CHRONO.templates["nightmare"]
    s, e = glyph_columns(base)
    blank = base.copy()
    blank[:, s:e] = int(np.median(base))
    heavy = base.copy()
    heavy[:, s:min(base.shape[1], e + (e - s))] = int(base.max() * .85)
    inverted = base.copy()
    inverted[:, s:e] = (255 - base[:, s:e].astype(int)).clip(0, 255).astype(np.uint8)
    return {"calibrated": base, "no_label": None, "digit_blanked": blank, "digit_heavier": heavy, "digit_inverted": inverted}


class DifficultyAgnosticTests(unittest.TestCase):
    """The user keeps whatever Nightmare difficulty they selected: the lobby verdict never depends on the label."""

    def test_the_lobby_and_solo_verdicts_are_the_same_whatever_the_label_looks_like(self):
        for mode in ("exact", "auto"):
            for name, label in altered_labels().items():
                with self.subTest((mode, name)):
                    o = LOBBY.classify(frame_with_label(label), mode)
                    self.assertEqual(decision(o), (True, True))

    def test_the_label_is_information_only_and_does_not_claim_a_difficulty(self):
        flags = {name: LOBBY.classify(frame_with_label(label), "exact").calibrated_label
                 for name, label in altered_labels().items()}
        self.assertTrue(flags["calibrated"])
        self.assertFalse(flags["no_label"])
        self.assertFalse(flags["digit_heavier"])                         # below its threshold in the simulation
        # False means "does not look like the calibrated label", never "a different difficulty": the name says so
        self.assertNotIn("difficulty", [f for f in vars(LOBBY.classify(frame_with_label(None), "exact"))])

    def test_chrono_parity_is_kept_through_matches_chrono_even_for_altered_labels(self):
        for name, label in altered_labels().items():
            frame = frame_with_label(label)
            with self.subTest(name):
                self.assertEqual(LOBBY.classify(frame, "exact").matches_chrono(), reference(frame))
                self.assertEqual(LOBBY.classify(frame, "auto").matches_chrono(), reference(frame))

    def test_the_label_is_scored_only_after_the_lobby_decision(self):
        self.assertNotIn(ld.LABEL_KEY, LOBBY.classify(VARIANTS["blank"], "exact").scores)
        self.assertNotIn(ld.LABEL_KEY, LOBBY.classify(VARIANTS["no_start"], "exact").scores)
        self.assertIn(ld.LABEL_KEY, LOBBY.classify(VARIANTS["full_solo_lobby"], "exact").scores)

    def test_the_label_is_in_no_decision_key_set(self):
        self.assertNotIn(ld.LABEL_KEY, ld.LOBBY_KEYS)
        self.assertNotIn(ld.LABEL_KEY, ld.SOLO_KEYS)
        self.assertIn(ld.LABEL_KEY, ld.KEYS)

    def test_the_prefilter_never_consults_the_label(self):
        o = LOBBY.classify(frame_with_label(None), "auto")
        self.assertEqual(decision(o), (True, True))
        blank = LOBBY.classify(VARIANTS["blank"], "auto")
        self.assertEqual(list(blank.scores), [ld.LOBBY_KEYS[0]])

    def test_a_missing_mode_or_start_still_rejects_whatever_the_label_says(self):
        for skip in ("blood_hunt", "start"):
            f = lobby_frame(skip=(skip,))
            with self.subTest(skip):
                self.assertFalse(LOBBY.classify(f, "exact").lobby)

    def test_a_calibrated_label_alone_is_not_a_lobby(self):
        f = lobby_frame(names=(ld.LABEL_KEY,))
        self.assertEqual(decision(LOBBY.classify(f, "exact")), (False, False))

    def test_solo_state_is_still_required_for_a_solo_verdict(self):
        for skip in ("team_solo", "autofill_off"):
            o = LOBBY.classify(lobby_frame(skip=(skip,)), "exact")
            with self.subTest(skip):
                self.assertEqual(decision(o), (True, False))


class EventIndependentTests(unittest.TestCase):
    """The core bot must work whether or not a Chrono Rush event is running: the lobby verdict never needs the icon."""

    def test_the_lobby_and_solo_verdicts_do_not_need_the_event_icon(self):
        for mode in ("exact", "auto"):
            o = LOBBY.classify(VARIANTS["no_event_icon"], mode)
            with self.subTest(mode):
                self.assertEqual(decision(o), (True, True))
                self.assertFalse(o.event_icon)

    def test_the_icon_is_reported_when_present_and_is_information_only(self):
        o = LOBBY.classify(VARIANTS["full_solo_lobby"], "exact")
        self.assertTrue(o.event_icon)
        self.assertEqual(decision(o), decision(LOBBY.classify(VARIANTS["no_event_icon"], "exact")))

    def test_the_observation_claims_no_inactive_event(self):
        """An absent icon is not evidence of an inactive event (it is 0.000 as a live-event lobby fades in)."""
        fields = set(vars(LOBBY.classify(VARIANTS["no_event_icon"], "exact")))
        self.assertTrue({"event_icon"} <= fields)
        self.assertFalse([f for f in fields if "inactive" in f or "no_event" in f])

    def test_chrono_parity_needs_both_the_icon_and_the_label(self):
        for name in ("full_solo_lobby", "no_event_icon", "lobby_without_team_solo"):
            frame = VARIANTS[name]
            with self.subTest(name):
                self.assertEqual(LOBBY.classify(frame, "exact").matches_chrono(), reference(frame))
        self.assertEqual(LOBBY.classify(VARIANTS["no_event_icon"], "exact").matches_chrono(), (False, False))

    def test_the_icon_is_in_no_decision_key_set_and_is_scored_after_the_decision(self):
        self.assertNotIn(ld.EVENT_KEY, ld.LOBBY_KEYS)
        self.assertNotIn(ld.EVENT_KEY, ld.SOLO_KEYS)
        self.assertIn(ld.EVENT_KEY, ld.KEYS)
        self.assertNotIn(ld.EVENT_KEY, LOBBY.classify(VARIANTS["blank"], "exact").scores)
        self.assertNotIn(ld.EVENT_KEY, LOBBY.classify(VARIANTS["no_start"], "exact").scores)

    def test_the_prefilter_never_consults_the_icon(self):
        o = LOBBY.classify(VARIANTS["no_event_icon"], "auto")
        self.assertTrue(o.lobby)
        self.assertEqual(LOBBY.classify(VARIANTS["blank"], "auto").scores.keys(), {ld.LOBBY_KEYS[0]})

    def test_an_icon_alone_is_not_a_lobby(self):
        self.assertEqual(decision(LOBBY.classify(lobby_frame(names=(ld.EVENT_KEY,)), "exact")), (False, False))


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
        self.assertEqual(ld.LABEL_THRESHOLD, .80)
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
