"""Chrono Rush card detection on REAL pixels (Phase A, offline, non-actuating).

Section 0.70 to 0.76 of docs/ACCEPTANCE_STATUS.md: in session 2 the unchanged detector scored a real, claimable
Chrono card 0.789 on the bot's own screen grab (threshold 0.80) and never recognized it, while every existing
test passed. Those tests paint the shipped templates' own masks onto a blank 1280x720 frame, so the heading scores
1.00 wherever it is painted. These tests use small crops of real 1920x1080 frames (tests/fixtures/chrono_real,
see its README) pasted back onto a black 1920x1080 canvas at their original place, shifted by 0 to 2 px in each
direction: the nine sub-pixel phases of the card's position against the 1.5x downscale to 1280x720.

History. Phase A (register section 0.77) pinned the A6 detector's defect: the live card scored 0.789 and was
rejected, only 4 or 5 of the 9 phases passed, and the target test (every claimable card recognized at all nine
phases) was an `expectedFailure`. Phase C (section 0.80) adds the nine-phase card evaluation to
`ChronoDetector.classify` (thresholds and references unchanged), so that test now passes and the former
`current_*` tests describe the corrected behaviour. `tests/fixtures/chrono_real/a6_golden.json` is the frozen
verdict of the unmodified A6 detector for every fixture at every phase; `GoldenTests` holds the new detector to it
(identical wherever A6 said `available`, never worse elsewhere, unchanged for progress-only cards and negatives).
`heading_and_message` below is the single-phase measurement, which is what A6 used and which is still the
detector's first phase.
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

    def test_every_fixture_is_a_small_crop_never_a_full_frame(self):
        """The privacy exception for these images (test_arcana_owner_labels) rests on this bound."""
        for n in MANIFEST:
            height, width = cv2.imread(str(FIXTURES / (n + ".png"))).shape[:2]
            self.assertLessEqual(width, 400, n)
            self.assertLessEqual(height, 260, n)
            self.assertLess((FIXTURES / (n + ".png")).stat().st_size, 200_000, n)
        self.assertEqual(sorted(p.name for p in FIXTURES.glob("*.png")), sorted(n + ".png" for n in MANIFEST))

    def test_a_card_crop_on_the_canvas_scores_what_the_full_frame_scored(self):
        for n, m in MANIFEST.items():
            score = heading_and_message(frame(n))[0]                               # the single-phase score of the full frame
            if m["kind"] == "negative":
                self.assertLessEqual(score, m["full_heading"] + .0015, n)          # the crop covers less of the search window
            else:
                self.assertAlmostEqual(score, m["full_heading"], delta=.0015, msg=n)


class LiveBehaviourTests(unittest.TestCase):
    """The bot's own grab of a real card (the session 2 failure) and its recordings."""

    def test_the_single_phase_heading_of_the_live_card_is_still_0_789(self):
        """The first phase is what A6 evaluated: 0.789 on the live grab, below the 0.80 threshold, in all 22 cycles."""
        for n in ("live_B_1", "live_B_2", "live_B_3"):
            self.assertAlmostEqual(heading_and_message(frame(n))[0], .789, delta=.002, msg=n)

    def test_a_live_grab_of_a_claimable_card_is_recognized(self):
        for n in ("live_B_1", "live_B_2", "live_B_3"):
            o = DETECTOR.classify(frame(n))
            self.assertEqual(o.card, "available", n)                               # A6: absent
            self.assertGreaterEqual(o.scores["card"], .93, n)                      # the best phase
            self.assertGreaterEqual(o.scores["available"], .80, n)

    def test_the_recording_of_the_same_card_passes_at_the_same_place(self):
        for n in ("rec_B_1", "rec_B_2"):
            o = DETECTOR.classify(frame(n))
            self.assertGreaterEqual(o.scores["card"], .81, n)
            self.assertEqual(o.card, "available", n)

    def test_a_recorded_frame_with_a_single_phase_message_dip_is_recognized(self):
        self.assertAlmostEqual(heading_and_message(frame("rec_B_3"))[1], .697, delta=.002)   # A6: not_confirmed
        self.assertEqual(DETECTOR.classify(frame("rec_B_3")).card, "available")

    def test_session1_layout_is_recognized_including_the_frame_a6_missed(self):
        self.assertEqual(DETECTOR.classify(frame("rec_A_1")).card, "available")      # single phase 0.802
        self.assertAlmostEqual(heading_and_message(frame("rec_A_2"))[0], .798, delta=.002)
        self.assertEqual(DETECTOR.classify(frame("rec_A_2")).card, "available")      # A6: absent (0.798)

    def test_the_single_phase_live_message_margin_is_still_narrow(self):
        msgs = [heading_and_message(frame(n))[1] for n in ("live_B_1", "live_B_2", "live_B_3")]
        self.assertAlmostEqual(msgs[0], .765, delta=.01)
        self.assertAlmostEqual(msgs[2], .706, delta=.01)                             # 0.006 above the 0.70 threshold
        self.assertTrue(all(m >= .70 for m in msgs))


class PhaseTests(unittest.TestCase):
    """The score depends on the card's sub-pixel phase: the 1.5x downscale repeats every 3 px at 1920."""

    PASSING = {"live_B_1": 4, "live_B_2": 4, "live_B_3": 4, "rec_B_1": 4, "rec_B_2": 4, "rec_B_3": 4,
               "rec_A_1": 5, "rec_A_2": 4}

    def test_the_single_phase_heading_still_passes_in_only_four_or_five_of_nine_phases(self):
        """The sensitivity the nine-phase evaluation compensates for; it is a property of the images, not a defect fixed."""
        for n, expected in self.PASSING.items():
            _, heads = sweep(n)
            self.assertEqual(sum(h >= .80 for h in heads), expected, n)
            self.assertLess(min(heads), .76, n)
            self.assertGreater(max(heads), .93, n)

    def test_the_single_phase_pattern_is_stable_within_the_live_and_within_the_recorded_cards(self):
        live = [h >= .80 for h in sweep("live_B_1")[1]]
        recorded = [h >= .80 for h in sweep("rec_B_1")[1]]
        for n in ("live_B_2", "live_B_3"):
            self.assertEqual([h >= .80 for h in sweep(n)[1]], live, n)
        for n in ("rec_B_2", "rec_B_3"):
            self.assertEqual([h >= .80 for h in sweep(n)[1]], recorded, n)
        self.assertNotEqual(live, recorded)                                        # the live grab and the recording pass at different phases
        self.assertFalse(live[0])                                                  # the live card sits at a failing phase (0.789)
        self.assertTrue(recorded[0])

    def test_every_claimable_card_is_recognized_at_all_nine_phases(self):
        """The Phase A target (an expectedFailure under A6: 4 or 5 of 9 phases passed), now met: 72 of 72."""
        for n in names("claimable"):
            cards, _ = sweep(n)
            self.assertEqual(cards, ["available"] * 9, n)

    def test_progress_only_cards_are_never_available_at_any_phase(self):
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


RANK = {"absent": 0, "not_confirmed": 1, "available": 2}
GOLDEN = json.loads((FIXTURES / "a6_golden.json").read_text(encoding="utf-8"))


class PhasePathSourceTests(unittest.TestCase):
    def test_the_phase_path_uses_the_documented_thresholds(self):
        """The nine-phase path must apply the same heading (0.80) and message (0.70) thresholds as the first phase."""
        src = (ROOT / "scripts" / "chrono_detector.py").read_text(encoding="utf-8")
        self.assertIn("if heading >= .80:", src)
        self.assertIn("if h >= .80:", src)
        self.assertEqual(src.count("claim >= .70"), 2)
        self.assertEqual(src.count("find(image, self.templates['card'], (150, 90, 1130, 165), 'light')"), 1)


class GoldenTests(unittest.TestCase):
    """The new detector against the frozen verdicts of the unmodified A6 detector (generated before the change)."""

    def test_the_golden_covers_every_fixture_at_every_phase(self):
        self.assertEqual(len(GOLDEN), len(MANIFEST) * 9)

    def test_identical_wherever_a6_said_available_and_never_worse_elsewhere(self):
        improved = 0
        for key, old in GOLDEN.items():
            name, phase = key.split("@")
            if MANIFEST[name]["kind"] != "claimable":
                continue
            dx, dy = (int(v) for v in phase.split(","))
            o = DETECTOR.classify(frame(name, dx, dy))
            if old["card"] == "available":
                self.assertEqual(o.card, "available", key)
                self.assertAlmostEqual(o.scores["card"], old["heading"], places=5, msg=key)
                self.assertAlmostEqual(o.scores["available"], old["message"], places=5, msg=key)
            else:
                self.assertGreaterEqual(RANK[o.card], RANK[old["card"]], key)
                improved += RANK[o.card] > RANK[old["card"]]
        self.assertEqual(improved, 40)                      # 72 claimable cases, 32 recognized by A6

    def test_progress_only_cards_stay_not_available_and_negatives_are_unchanged(self):
        """A progress-only card at a phase where A6 missed the heading may now read `not_confirmed` (the heading is
        found, the message is not), as it already did at the passing phases; it is never `available`."""
        for key, old in GOLDEN.items():
            name, phase = key.split("@")
            kind = MANIFEST[name]["kind"]
            if kind == "claimable":
                continue
            dx, dy = (int(v) for v in phase.split(","))
            card = DETECTOR.classify(frame(name, dx, dy)).card
            if kind == "negative":
                self.assertEqual(card, old["card"], key)
            else:
                self.assertNotEqual(card, "available", key)
                self.assertGreaterEqual(RANK[card], RANK[old["card"]], key)
                if old["card"] == "not_confirmed":
                    self.assertEqual(card, "not_confirmed", key)

    def test_frames_that_are_not_1920_by_1080_never_take_the_phase_path(self):
        class Boom(ChronoDetector):
            def _card_at_other_phases(self, *a, **k):
                raise AssertionError("phase path taken")
        detector = Boom(DETECTOR.templates)
        for n in ("live_B_1", "rec_B_1", "neg_B_7"):
            small = cv2.resize(frame(n), (1280, 720), interpolation=cv2.INTER_AREA)
            detector.classify(small)                                              # the 1280x720 path is the A6 path
        detector.classify(frame("rec_B_1"))                                        # a recognized card needs no other phase


if __name__ == "__main__":
    unittest.main()
