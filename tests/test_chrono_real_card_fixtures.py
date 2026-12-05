"""Chrono Rush card detection on REAL pixels (Phase A, offline, non-actuating).

Section 0.70 to 0.76 of docs/ACCEPTANCE_STATUS.md: in session 2 the unchanged detector scored a real, claimable
Chrono card 0.789 on the bot's own screen grab (threshold 0.80) and never recognized it, while every existing
test passed. Those tests paint the shipped templates' own masks onto a blank 1280x720 frame, so the heading scores
1.00 wherever it is painted. These tests use small crops of real 1920x1080 frames (tests/fixtures/chrono_real,
see its README) pasted back onto a black 1920x1080 canvas at their original place, shifted by 0 to 2 px in each
direction: the nine sub-pixel phases of the card's position against the 1.5x downscale to 1280x720.

Characterization only. Nothing here changes the detector, its thresholds or its references. Tests named
`current_*` pin what the detector does TODAY, including the defect; the one `expectedFailure` states the
recognition the product needs (every claimable card at every phase) and documents that it is not met. When a
correction is ever approved, those tests are updated on purpose, not silently.
"""
import json
import unittest
from pathlib import Path

import cv2
import numpy as np

from scripts.chrono_detector import REFERENCES, ChronoDetector, find, normalize
from scripts.chrono_flow import RewardLatch

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "chrono_real"
DETECTOR = ChronoDetector.load(ROOT / "profiles" / "16x9" / "chrono_templates.npz")
MANIFEST = {m["name"]: m for m in json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))}
PHASES = [(dx, dy) for dy in range(3) for dx in range(3)]


def frame(name, dx=0, dy=0):
    """The fixture's crop on a black 1920x1080 canvas, at its original place plus (dx, dy) pixels."""
    m = MANIFEST[name]
    crop = cv2.imread(str(FIXTURES / (name + ".png")))
    canvas = np.zeros((1080, 1920, 3), np.uint8)
    h, w = crop.shape[:2]
    canvas[m["y0"] + dy:m["y0"] + dy + h, m["x0"] + dx:m["x0"] + dx + w] = crop
    return canvas


def heading_and_message(f):
    """Heading score, and the claim-message score anchored to wherever the heading was found (computed even when
    the heading is below its threshold, which the runtime would not do)."""
    image = normalize(f)
    head, (x, y) = find(image, DETECTOR.templates["card"], (150, 90, 1130, 165), "light")
    msg = find(image, DETECTOR.templates["available"], (max(0, x - 109), y + 96, min(1280, x + 71), y + 126), "yellow")[0] if head > 0 else -1.
    return head, msg


def sweep(name):
    return [DETECTOR.classify(frame(name, dx, dy)).card for dx, dy in PHASES], \
           [heading_and_message(frame(name, dx, dy))[0] for dx, dy in PHASES]


def names(kind):
    return [n for n, m in MANIFEST.items() if m["kind"] == kind]


class FixtureSetTests(unittest.TestCase):
    def test_every_manifest_entry_has_its_file_and_the_set_is_the_documented_one(self):
        for n in MANIFEST:
            self.assertTrue((FIXTURES / (n + ".png")).is_file(), n)
        self.assertEqual(len(names("claimable")), 8)
        self.assertEqual(len(names("progress_only")), 2)
        self.assertEqual(len(names("negative")), 9)

    def test_a_card_crop_on_the_canvas_scores_what_the_full_frame_scored(self):
        for n, m in MANIFEST.items():
            score = DETECTOR.classify(frame(n)).scores["card"]
            if m["kind"] == "negative":
                self.assertLessEqual(score, m["full_heading"] + .0015, n)          # the crop covers less of the search window
            else:
                self.assertAlmostEqual(score, m["full_heading"], delta=.0015, msg=n)


class CurrentLiveBehaviourTests(unittest.TestCase):
    """What the unchanged A6 detector does with the bot's own grab of a real card (the session 2 failure)."""

    def test_current_a_live_grab_of_a_claimable_card_scores_below_the_threshold_and_is_absent(self):
        for n in ("live_B_1", "live_B_2", "live_B_3"):
            o = DETECTOR.classify(frame(n))
            self.assertAlmostEqual(o.scores["card"], .789, delta=.002, msg=n)       # the value logged in all 22 cycles
            self.assertEqual(o.card, "absent", n)                                  # a heading miss hides the whole card

    def test_current_the_recording_of_the_same_card_passes_at_the_same_place(self):
        for n in ("rec_B_1", "rec_B_2"):
            o = DETECTOR.classify(frame(n))
            self.assertGreaterEqual(o.scores["card"], .81, n)
            self.assertEqual(o.card, "available", n)

    def test_current_a_recorded_frame_with_a_message_dip_is_not_confirmed(self):
        o = DETECTOR.classify(frame("rec_B_3"))
        self.assertGreaterEqual(o.scores["card"], .80)
        self.assertEqual(o.card, "not_confirmed")                                  # message 0.697 against 0.70

    def test_current_session1_layout_is_marginal_even_on_recorded_frames(self):
        self.assertEqual(DETECTOR.classify(frame("rec_A_1")).card, "available")      # heading 0.802
        self.assertEqual(DETECTOR.classify(frame("rec_A_2")).card, "absent")         # heading 0.798, a real claimable card

    def test_current_live_message_margin_is_narrow(self):
        msgs = [heading_and_message(frame(n))[1] for n in ("live_B_1", "live_B_2", "live_B_3")]
        self.assertAlmostEqual(msgs[0], .765, delta=.01)
        self.assertAlmostEqual(msgs[2], .706, delta=.01)                             # 0.006 above the 0.70 threshold
        self.assertTrue(all(m >= .70 for m in msgs))


class PhaseTests(unittest.TestCase):
    """The score depends on the card's sub-pixel phase: the 1.5x downscale repeats every 3 px at 1920."""

    PASSING = {"live_B_1": 4, "live_B_2": 4, "live_B_3": 4, "rec_B_1": 4, "rec_B_2": 4, "rec_B_3": 4,
               "rec_A_1": 5, "rec_A_2": 4}

    def test_current_only_four_or_five_of_nine_phases_pass_the_heading_threshold(self):
        for n, expected in self.PASSING.items():
            _, heads = sweep(n)
            self.assertEqual(sum(h >= .80 for h in heads), expected, n)
            self.assertLess(min(heads), .76, n)
            self.assertGreater(max(heads), .93, n)

    def test_current_the_phase_pattern_is_stable_within_the_live_and_within_the_recorded_cards(self):
        live = [h >= .80 for h in sweep("live_B_1")[1]]
        recorded = [h >= .80 for h in sweep("rec_B_1")[1]]
        for n in ("live_B_2", "live_B_3"):
            self.assertEqual([h >= .80 for h in sweep(n)[1]], live, n)
        for n in ("rec_B_2", "rec_B_3"):
            self.assertEqual([h >= .80 for h in sweep(n)[1]], recorded, n)
        self.assertNotEqual(live, recorded)                                        # the live grab and the recording pass at different phases
        self.assertFalse(live[0])                                                  # the live card sits at a failing phase (0.789)
        self.assertTrue(recorded[0])

    @unittest.expectedFailure
    def test_target_every_claimable_card_is_recognized_at_all_nine_phases(self):
        """The recognition the product needs. FAILS today (4 or 5 of 9 pass). When a correction is approved and
        this starts passing, remove the decorator and keep the test."""
        for n in names("claimable"):
            if n == "rec_B_3":
                continue                                                           # its message dips below 0.70 (own test)
            cards, _ = sweep(n)
            self.assertEqual(cards, ["available"] * 9, n)

    def test_current_progress_only_cards_are_never_available_at_any_phase(self):
        for n in names("progress_only"):
            self.assertNotIn("available", sweep(n)[0], n)                          # message about 0.08; must stay so


class NegativeTests(unittest.TestCase):
    def test_non_card_frames_are_absent_at_every_phase_with_low_heading_scores(self):
        for n in names("negative"):
            cards, heads = sweep(n)
            self.assertEqual(cards, ["absent"] * 9, n)
            self.assertLess(max(heads), .60, n)                                    # highest seen 0.20 here, 0.569 on the full corpus


class SyntheticContrastTests(unittest.TestCase):
    """Why the existing suite could not see the defect: its synthetic card is the template itself."""

    def test_synthetic_template_paints_score_one_at_every_offset_but_real_cards_do_not(self):
        template = DETECTOR.templates["card"]
        x0, y0 = REFERENCES["card"][1][:2]
        synthetic = []
        for dx, dy in PHASES:
            f = np.zeros((720, 1280, 3), np.uint8)
            ys, xs = np.nonzero(template)
            f[y0 + dy + ys, x0 + dx + xs] = (255, 255, 255)
            synthetic.append(DETECTOR.classify(f).scores["card"])
        self.assertGreater(min(synthetic), .999)                                   # phase-blind
        self.assertLess(min(sweep("live_B_1")[1]), .76)                           # real pixels are not


class LatchReplayTests(unittest.TestCase):
    """The latch resets on any sample that is not `available`; a dip is not simply absorbed (PM review)."""

    @staticmethod
    def latched_at(seq):
        latch = RewardLatch()
        for i, c in enumerate(seq, 1):
            if latch.observe({"A": "available", "n": "not_confirmed", ".": "absent"}[c], True):
                return i
        return None

    def test_recorded_session2_class_sequences_latch_as_replayed(self):
        # 0.5 s sampling of the recorded session 2 scores (A available, n not_confirmed, . absent)
        for seq, expected in (("AAAAAA", 2), (".AAAAAA", 3), ("..AAAAA", 4), ("AAnAAA", 2), (".AAAAnA", 3)):
            self.assertEqual(self.latched_at(seq), expected, seq)

    def test_a_dip_before_the_latch_postpones_it_and_a_late_one_can_lose_it(self):
        self.assertEqual(self.latched_at("AnAAAA"), 4)                              # postponed
        self.assertEqual(self.latched_at(".AnAAAA"), 5)                             # postponed by the dip
        self.assertIsNone(self.latched_at(".AnAnA"))                                # lost: never two in a row
        self.assertIsNone(self.latched_at("An"))                                    # lost: the card left after one sample


if __name__ == "__main__":
    unittest.main()
