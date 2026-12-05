"""BUG-007: the Chrono Rush event-page claim amount on REAL pixels (offline, non-actuating).

Register section 0.83. In Phase D match 1 the bot reached the event page showing x800 and stopped itself after the
30 s claim-stage timeout: the "x0" glyph test (`fixed('zero')`) scored 0.826 on the "x8" of x800 against its 0.80
threshold, so the page classified `uncertain` and the claim stage never saw `claim_candidate`. The correction raises
that one threshold to 0.88 (observed: x800 at 0.78 to 0.83, true x0 at 0.93 and above, over nine sub-pixel phases).

Fixtures (tests/fixtures/chrono_real/event_page, see its README) are two small crops per frame, the event title and
the amount/button panel, pasted onto a black 1920x1080 canvas at their original place and shifted by 0 to 2 px in
each direction (the nine sub-pixel phases of the 1.5x downscale).

Two kinds of test live here and are labelled as such:
  * BEHAVIOURAL: they run the detector (and the flow) on the real pixels.
  * SOURCE PIN: they read the source. Behaviour tests cannot see a threshold moved inside the gap between the
    observed classes (0.83 to 0.93), so the constant is pinned by text, as for the Phase C thresholds.
`a7_event_golden.json` is the verdict of the UNMODIFIED A6/A7 detector for every fixture at every phase.
"""
import inspect
import json
import unittest
from pathlib import Path

import cv2
import numpy as np

from scripts import chrono_detector
from scripts.chrono_detector import REFERENCES, ChronoDetector, find, normalize
from scripts.chrono_flow import ChronoFlow

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "chrono_real" / "event_page"
DETECTOR = ChronoDetector.load(ROOT / "profiles" / "16x9" / "chrono_templates.npz")
MANIFEST = {m["name"]: m for m in json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))}
GOLDEN = json.loads((FIXTURES / "a7_event_golden.json").read_text(encoding="utf-8"))
PHASES = [(dx, dy) for dy in range(3) for dx in range(3)]
OLD_THRESHOLD, NEW_THRESHOLD = .80, .88


def frame(name, dx=0, dy=0):
    m = MANIFEST[name]
    canvas = np.zeros((1080, 1920, 3), np.uint8)
    for tag in ("title", "panel"):
        x0, y0, _, _ = m[tag]
        crop = cv2.imread(str(FIXTURES / f"{name}_{tag}.png"))
        h, w = crop.shape[:2]
        canvas[y0 + dy:y0 + dy + h, x0 + dx:x0 + dx + w] = crop
    return canvas


def zero_score(f):
    """The score the detector compares with its zero threshold (same search call as `classify`)."""
    _, (x, y, x2, y2), mask = REFERENCES["zero"]
    return float(find(normalize(f), DETECTOR.templates["zero"], (x - 4, y - 4, x2 + 4, y2 + 4), mask)[0])


def of(amount):
    return [n for n, m in MANIFEST.items() if m["amount"] == amount]


class FixtureSetTests(unittest.TestCase):
    def test_the_set_is_the_documented_one_and_every_file_exists(self):
        self.assertEqual(len(MANIFEST), 8)
        self.assertEqual(len(of("x800")), 4)
        self.assertEqual((len(of("x1300")), len(of("x100")), len(of("x0"))), (1, 1, 2))
        self.assertEqual(sorted(p.name for p in FIXTURES.glob("*.png")),
                         sorted(f"{n}_{t}.png" for n in MANIFEST for t in ("title", "panel")))

    def test_every_crop_is_small_and_never_a_full_frame(self):
        """The privacy exception (test_arcana_owner_labels) rests on this bound: the UID strip (bottom left) is outside."""
        for n in MANIFEST:
            for tag, (wmax, hmax) in (("title", (600, 120)), ("panel", (900, 260))):
                height, width = cv2.imread(str(FIXTURES / f"{n}_{tag}.png")).shape[:2]
                self.assertLessEqual((width, height), (wmax, hmax), n)
                self.assertLess((FIXTURES / f"{n}_{tag}.png").stat().st_size, 300_000, n)
                self.assertLess(MANIFEST[n][tag][3], 1000, n)             # nothing at or below y=1000 (UID strip near 1060)


class ZeroScoreBehaviourTests(unittest.TestCase):
    """BEHAVIOURAL: the amount class decides, at every phase."""
    def test_a_nonzero_amount_never_reaches_the_new_threshold_at_any_phase(self):
        for n in of("x800") + of("x1300") + of("x100"):
            for dx, dy in PHASES:
                self.assertLess(zero_score(frame(n, dx, dy)), NEW_THRESHOLD, (n, dx, dy))

    def test_a_true_zero_always_reaches_the_new_threshold_at_every_phase(self):
        for n in of("x0"):
            for dx, dy in PHASES:
                self.assertGreaterEqual(zero_score(frame(n, dx, dy)), NEW_THRESHOLD, (n, dx, dy))

    def test_the_reported_defect_is_real_x800_scored_above_the_old_threshold(self):
        """Why the old threshold failed: at least one phase of every x800 fixture exceeds 0.80, the live phase among them."""
        for n in of("x800"):
            scores = [zero_score(frame(n, dx, dy)) for dx, dy in PHASES]
            self.assertGreaterEqual(max(scores), OLD_THRESHOLD, n)
            self.assertGreaterEqual(zero_score(frame(n)), OLD_THRESHOLD, n)


class EventClassBehaviourTests(unittest.TestCase):
    """BEHAVIOURAL: the verdict the claim stage sees."""
    def test_the_live_phase_of_every_claimable_page_is_a_claim_candidate(self):
        for n in of("x800") + of("x1300") + of("x100"):
            o = DETECTOR.classify(frame(n))
            self.assertEqual((o.event, o.reward_popup, o.lobby), ("claim_candidate", False, False), n)

    def test_the_x0_pages_are_never_a_claim_candidate_at_any_phase(self):
        for n in of("x0"):
            for dx, dy in PHASES:
                self.assertNotEqual(DETECTOR.classify(frame(n, dx, dy)).event, "claim_candidate", (n, dx, dy))

    def test_the_popup_page_is_empty_at_the_live_phase(self):
        self.assertEqual(DETECTOR.classify(frame("ev_x0_popup_rec")).event, "empty")

    def test_idle_x0_stays_uncertain_CHARACTERIZATION_not_a_requirement(self):
        """Outstanding observation (register 0.83): an idle x0 page (dimmed CLAIM text, button background still yellow)
        classifies `uncertain`. Unchanged by BUG-007; pinned only so a later change shows up, not endorsed."""
        self.assertEqual(DETECTOR.classify(frame("ev_x0_idle_shot")).event, "uncertain")

    def test_every_claimable_page_is_a_claim_candidate_at_every_phase_where_the_gate_is_open(self):
        for n in of("x800") + of("x1300") + of("x100"):
            for dx, dy in PHASES:
                event = DETECTOR.classify(frame(n, dx, dy)).event
                self.assertIn(event, ("claim_candidate", "absent"), (n, dx, dy))   # never `uncertain`, never `empty`

    def test_the_claim_stage_accepts_the_live_x800_page_on_two_consecutive_observations(self):
        """BEHAVIOURAL, through the flow: this is the match 1 stall. The same frames made the old threshold time out."""
        for n in of("x800"):
            flow = ChronoFlow(0.)
            flow.stage, flow.since = "claim", 0.
            intents = [flow.observe(t, DETECTOR.classify(frame(n))) for t in (.5, 1.)]
            self.assertEqual(intents, [None, "claim_tokens"], n)
            self.assertEqual(flow.stage, "verify")


class GoldenComparisonTests(unittest.TestCase):
    """BEHAVIOURAL regression against the unmodified detector's recorded verdicts."""
    def test_scores_are_unchanged_and_only_the_misread_x800_phases_change_verdict(self):
        changed = []
        for n in MANIFEST:
            for (dx, dy), (old_event, old_zero) in zip(PHASES, GOLDEN[n]):
                f = frame(n, dx, dy)
                event = DETECTOR.classify(f).event
                if old_event != "absent":
                    self.assertAlmostEqual(zero_score(f), old_zero, places=3, msg=(n, dx, dy))
                if event != old_event:
                    changed.append((n, dx, dy, old_event, event, old_zero))
        for n, dx, dy, old_event, event, old_zero in changed:
            self.assertIn(n, of("x800"), (n, dx, dy))
            self.assertEqual((old_event, event), ("uncertain", "claim_candidate"), (n, dx, dy))
            self.assertGreaterEqual(old_zero, OLD_THRESHOLD)
            self.assertLess(old_zero, NEW_THRESHOLD)
        self.assertGreaterEqual(len(changed), 4)       # at least the four live-phase x800 pages (one per fixture)

    def test_the_other_classes_are_identical_to_the_old_detector_at_every_phase(self):
        for n in of("x1300") + of("x100") + of("x0"):
            for (dx, dy), (old_event, _) in zip(PHASES, GOLDEN[n]):
                self.assertEqual(DETECTOR.classify(frame(n, dx, dy)).event, old_event, (n, dx, dy))


class SourcePinTests(unittest.TestCase):
    """SOURCE PIN (not behavioural): the protective gates and the one changed constant, by text."""
    SRC = inspect.getsource(chrono_detector.ChronoDetector.classify)

    def test_the_zero_threshold_is_the_new_constant_and_only_that(self):
        self.assertEqual(self.SRC.count("fixed('zero') >= .88"), 1)
        self.assertNotIn("fixed('zero') >= .80", self.SRC)

    def test_the_title_label_and_brightness_gates_are_unchanged(self):
        self.assertEqual(self.SRC.count("if fixed('event_title') >= .80 and fixed('claim_label') >= .80:"), 1)
        self.assertEqual(self.SRC.count("if zero and bright < .10:"), 1)
        self.assertEqual(self.SRC.count("elif not zero and bright > .60:"), 1)
        self.assertEqual(self.SRC.count("popup = fixed('reward') >= .80"), 1)

    def test_the_card_path_thresholds_of_the_bug001_correction_are_unchanged(self):
        self.assertEqual(self.SRC.count("if heading >= .80:"), 1)
        self.assertEqual(self.SRC.count("claim >= .70"), 1)


if __name__ == "__main__":
    unittest.main()
