"""Tests of the LABELS-ONLY manifest for the owner's 28 private frames and of the offline title-assessment tool.

The images are private and are not in the repository, so nothing here evaluates a reader on them. The manifest is one
labeler's reading of the frames; the tool tests use SYNTHETIC frames and say nothing about real-game recognition."""
import contextlib
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from scripts import arcana_catalog as cat
from scripts import arcana_fixtures as fx
from scripts import arcana_title_assessment as ta

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "tests" / "fixtures" / "arcana_owner_labels" / "owner_frames_labels.json"
CATALOG = cat.load_default()


def fixtures():
    return fx.load_file(MANIFEST, CATALOG)


class OwnerLabelManifest(unittest.TestCase):
    def test_every_label_passes_the_framework_validation(self):
        fs = fixtures()
        self.assertEqual(len(fs), 28)
        self.assertEqual(sum(1 for f in fs if f.screen == "arcana_store"), 17)
        self.assertEqual(sum(1 for f in fs if f.kind == "negative"), 11)
        self.assertEqual(sorted(f.kind for f in fs if f.kind == "ambiguous"), ["ambiguous", "ambiguous"])
        for f in fs:
            self.assertEqual((f.origin, f.resolution), ("owner", "1920x1080"))
            self.assertTrue(f.file.startswith(fx.PRIVATE_DIR + "/"))

    def test_all_eleven_cards_are_labeled_and_three_have_only_one_example_set(self):
        sets = {}
        for f in fixtures():
            if f.screen == "arcana_store" and f.kind == "positive":
                triple = tuple(o.card for o in f.offers)
                for card in triple:
                    sets.setdefault(card, set()).add(triple)
        self.assertEqual(set(sets), set(CATALOG.cards))
        self.assertEqual(sorted(c for c, s in sets.items() if len(s) == 1), ["final_prey", "lethal_strike", "swift_evasion"])

    def test_eight_distinct_offer_sets_and_every_price_is_one(self):
        triples = {tuple(o.card for o in f.offers) for f in fixtures() if f.kind == "positive" and f.screen == "arcana_store"}
        self.assertEqual(len(triples), 8)
        for f in fixtures():
            for o in f.offers:
                self.assertIn(o.price, (1, None))

    def test_the_recorded_balances_and_the_unchanged_pending_set(self):
        by_id = {f.id: f for f in fixtures()}
        cards = lambda i: tuple(o.card for o in by_id[i].offers)
        self.assertEqual(cards("b-s027"), cards("b-s129"))
        self.assertEqual((by_id["b-s027"].currency, by_id["b-s029"].currency, by_id["b-s129"].currency, by_id["b-s131"].currency), (0, 0, 2, 2))
        self.assertEqual((by_id["b-s133"].currency, by_id["b-s135"].currency), (1, 1))
        self.assertNotEqual(cards("b-s131"), cards("b-s133"))

    def test_unreadable_is_labeled_as_unreadable_not_as_absent(self):
        f = {x.id: x for x in fixtures()}["a-v04-transition-125-0s"]
        self.assertIsNone(f.currency)
        self.assertIn("currency", f.unreadable)
        self.assertTrue(all(o.price is None and o.owned is None and o.obstructed for o in f.offers))
        self.assertEqual(f.offers[0].card, "first_blood")

    def test_the_manifest_holds_no_identifier_path_or_image(self):
        text = MANIFEST.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\d{8,}", text))                         # no account or session number
        self.assertIsNone(re.search(r"[A-Za-z]:\\|/Users/|@|\buid\b", text, re.IGNORECASE))
        tracked = subprocess.run(["git", "ls-files", "tests/fixtures"], cwd=ROOT, capture_output=True, text=True).stdout
        self.assertEqual([l for l in tracked.splitlines() if l.lower().endswith((".png", ".jpg", ".jpeg", ".mp4"))], [])

    def test_the_framework_scores_a_silent_reader_on_the_real_labels_as_all_abstentions(self):
        report = fx.evaluate(fixtures(), lambda f: {})
        self.assertTrue(report.evidence)                                    # owner fixtures exist...
        self.assertEqual(report.total("owner", fx.CORRECT), 0)              # ...but no reader has been scored
        self.assertEqual(report.total("owner", fx.FALSE_CERTAINTY), 0)


class TitleAssessmentTool(unittest.TestCase):
    detector = ta.load_production_detector(str(ROOT))

    def synthetic(self, with_title):
        frame = np.zeros((1080, 1920, 3), np.uint8)
        if with_title:
            template = self.detector.templates["shop"]
            frame[200:230, 890:1030] = template[:, :, None]
        return frame

    def test_the_production_detector_is_built_exactly_as_the_runtime_builds_it(self):
        self.assertEqual(self.detector.threshold, 0.85)                       # the existing default, not chosen here
        self.assertEqual(self.detector.templates["shop"].shape, (30, 140))

    def test_synthetic_title_and_blank_frames(self):
        rows = ta.assess([("t", True, self.synthetic(True)), ("b", False, self.synthetic(False))], self.detector)
        self.assertEqual((rows[0].label, rows[1].label), (ta.STORE_LABEL, "unknown"))
        self.assertGreater(rows[0].shop_score, 0.99)

    def test_the_summary_is_descriptive_and_states_no_accuracy(self):
        rows = ta.assess([("t", True, self.synthetic(True)), ("b", False, self.synthetic(False))], self.detector)
        text = ta.summarize(rows, self.detector.threshold)
        self.assertIn("DESCRIPTIVE ONLY", text)
        self.assertIn("not general recognition accuracy", text)
        self.assertIn("reported, not chosen here", text)

    def test_the_tool_sets_no_threshold_of_its_own(self):
        text = (ROOT / "scripts" / "arcana_title_assessment.py").read_text(encoding="utf-8")
        for word in ("threshold=", "threshold =", "set_threshold", "tolerance"):
            self.assertNotIn(word, text)

    def test_missing_images_are_reported_not_fatal(self):
        with tempfile.TemporaryDirectory() as empty, contextlib.redirect_stdout(io.StringIO()) as out:
            code = ta.main([str(MANIFEST), empty])
        self.assertEqual(code, 1)
        self.assertIn("unreadable or not 1920x1080 and skipped", out.getvalue())

    def test_the_tool_is_not_imported_by_the_runtime(self):
        self.assertNotIn("arcana", (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8").lower())


if __name__ == "__main__":
    unittest.main()
