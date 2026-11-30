"""Chrono Rush reward-card detection (BUG-001): claimable versus progress-only cards, and the detector's tolerances.

Characterization only; no runtime change. Frames are synthetic: the shipped templates' own masks are painted onto a
blank 1280x720 frame at the reference positions, so these tests run without recordings. They pin down WHAT THE
DETECTOR ACCEPTS TODAY. Real-card margins measured on the private Nov 28 recordings are in
docs/research/chrono_timing_analysis.md (the Kingpin-clip card scored 0.81 against the 0.80 heading threshold).
"""
import unittest
from pathlib import Path

import numpy as np

from scripts.chrono_detector import REFERENCES, ChronoDetector

ROOT = Path(__file__).resolve().parents[1]
DETECTOR = ChronoDetector.load(ROOT / "profiles" / "16x9" / "chrono_templates.npz")
HEADING_AT = REFERENCES["card"][1][:2]               # (485, 119) in 1280x720
CLAIM_AT = REFERENCES["available"][1][:2]            # (382, 221)
WHITE, YELLOW = (255, 255, 255), (0, 200, 255)       # BGR; hue about 24, saturated, bright


def paint(frame, template, x, y, color, drop=0.0, seed=0):
    ys, xs = np.nonzero(template)
    if drop:
        keep = np.random.default_rng(seed).random(len(ys)) >= drop
        ys, xs = ys[keep], xs[keep]
    frame[y + ys, x + xs] = color


def card_frame(heading=True, claim=True, dx=0, dy=0, claim_dx=0, claim_dy=0, heading_drop=0., claim_drop=0.):
    """A reward card: heading at its reference place (shifted by dx, dy); the claim message at its reference
    OFFSET from the heading (shifted by claim_dx, claim_dy)."""
    f = np.zeros((720, 1280, 3), dtype=np.uint8)
    hx, hy = HEADING_AT[0] + dx, HEADING_AT[1] + dy
    if heading:
        paint(f, DETECTOR.templates["card"], hx, hy, WHITE, heading_drop)
    if claim:
        paint(f, DETECTOR.templates["available"], hx + CLAIM_AT[0] - HEADING_AT[0] + claim_dx,
              hy + CLAIM_AT[1] - HEADING_AT[1] + claim_dy, YELLOW, claim_drop)
    return f


def classify(frame):
    return DETECTOR.classify(frame)


class CardStateTests(unittest.TestCase):
    def test_claimable_card_is_available(self):
        o = classify(card_frame())
        self.assertEqual(o.card, "available")
        self.assertGreater(o.scores["card"], .99)
        self.assertGreater(o.scores["available"], .99)

    def test_progress_only_card_is_never_available(self):
        """Heading present, no claim message: the 'not_confirmed' state, which the latch ignores."""
        o = classify(card_frame(claim=False))
        self.assertEqual(o.card, "not_confirmed")
        self.assertGreater(o.scores["card"], .99)

    def test_no_card_is_absent(self):
        self.assertEqual(classify(card_frame(heading=False, claim=False)).card, "absent")

    def test_a_claim_message_without_the_chrono_heading_is_absent(self):
        """A neighboring event card with its own claim message must not count."""
        self.assertEqual(classify(card_frame(heading=False, claim=True)).card, "absent")

    def test_a_neighbor_claim_message_does_not_claim_the_chrono_card(self):
        """The message must belong to THIS card: a claim message elsewhere leaves a progress-only Chrono card unconfirmed."""
        f = card_frame(claim=False)
        paint(f, DETECTOR.templates["available"], CLAIM_AT[0] + 300, CLAIM_AT[1], YELLOW)
        self.assertEqual(classify(f).card, "not_confirmed")

    def test_blank_frame_and_state_are_consistent(self):
        o = classify(np.zeros((720, 1280, 3), np.uint8))
        self.assertEqual((o.card, o.event, o.lobby, o.reward_popup), ("absent", "absent", False, False))


class PlacementToleranceTests(unittest.TestCase):
    """Where the detector looks. Characterizes the search windows; a card outside them is silently missed."""

    def test_the_card_may_sit_anywhere_in_the_heading_search_window(self):
        for dx in (-330, -150, 0, 150, 550):
            with self.subTest(dx=dx):
                self.assertEqual(classify(card_frame(dx=dx)).card, "available")

    def test_a_card_beyond_the_window_edges_is_absent(self):
        """Heading search box is x 150-1130, y 90-165 at 1280x720: documented blind spots."""
        for kw in (dict(dx=-340), dict(dx=565), dict(dy=60), dict(dy=-35)):
            with self.subTest(**kw):
                self.assertEqual(classify(card_frame(**kw)).card, "absent")

    def test_the_claim_message_must_sit_within_a_few_pixels_of_its_reference_offset(self):
        """The message is searched in a 180x30 box anchored to the heading; its offset is rigid."""
        for kw in (dict(claim_dx=0), dict(claim_dx=5), dict(claim_dx=-5), dict(claim_dy=3), dict(claim_dy=-4)):
            with self.subTest(**kw):
                self.assertEqual(classify(card_frame(**kw)).card, "available")
        for kw in (dict(claim_dx=12), dict(claim_dx=-14), dict(claim_dy=8), dict(claim_dy=-12)):
            with self.subTest(**kw):
                self.assertEqual(classify(card_frame(**kw)).card, "not_confirmed")     # silent: looks like progress-only


class MarginTests(unittest.TestCase):
    """How much degradation each threshold absorbs. The heading threshold is 0.80 and the message threshold 0.70."""

    def test_heading_survives_light_degradation_and_fails_when_heavily_degraded(self):
        scores = {}
        for drop in (0.0, .05, .10, .20, .30, .40):
            scores[drop] = classify(card_frame(heading_drop=drop)).scores["card"]
        self.assertEqual(list(scores.values()), sorted(scores.values(), reverse=True))      # monotonic
        self.assertEqual(classify(card_frame(heading_drop=.05)).card, "available")
        self.assertNotEqual(classify(card_frame(heading_drop=.40)).card, "available")
        self.assertEqual(classify(card_frame(heading_drop=.40)).card, "absent")             # a heading miss hides the whole card

    def test_message_threshold_is_independent_of_the_heading(self):
        self.assertEqual(classify(card_frame(claim_drop=.05)).card, "available")
        o = classify(card_frame(claim_drop=.60))
        self.assertEqual(o.card, "not_confirmed")                                           # heading found, message lost
        self.assertGreater(o.scores["card"], .99)

    def test_thresholds_are_the_documented_ones(self):
        """If these change, the offline margins in the timing analysis must be re-measured."""
        src = (ROOT / "scripts" / "chrono_detector.py").read_text(encoding="utf-8")
        self.assertIn("if heading >= .80:", src)
        self.assertIn("claim >= .70", src)


if __name__ == "__main__":
    unittest.main()
