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
from scripts import arcana_label_consistency as lc
from scripts import arcana_title_assessment as ta

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "tests" / "fixtures" / "arcana_owner_labels" / "owner_frames_labels.json"
CATALOG = cat.load_default()


def fixtures():
    return fx.load_file(MANIFEST, CATALOG)


class OwnerLabelManifest(unittest.TestCase):
    def test_every_label_passes_the_framework_validation(self):
        fs = fixtures()
        self.assertEqual(len(fs), 30)
        self.assertEqual(sum(1 for f in fs if f.screen == "arcana_store"), 17)
        self.assertEqual(sum(1 for f in fs if f.kind == "negative"), 13)
        self.assertEqual(sorted(f.kind for f in fs if f.kind == "ambiguous"), ["ambiguous", "ambiguous"])
        for f in fs:
            self.assertEqual(f.origin, "owner")
            # the two overview screenshots are 1919x1079 and 1918x1079; every other frame is exactly 1920x1080
            self.assertEqual(f.resolution, {"c-overview-scroll-1": "1919x1079", "c-overview-scroll-2": "1918x1079"}.get(f.id, "1920x1080"))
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
        images = [l for l in tracked.splitlines() if l.lower().endswith((".png", ".jpg", ".jpeg", ".mp4"))]
        # The one exception: the small Chrono card crops the owner reviewed for privacy (docs/ACCEPTANCE_STATUS.md
        # section 0.77, tests/fixtures/chrono_real/README.md). Only files named in that folder's manifest are allowed;
        # test_chrono_real_card_fixtures also bounds their size so a full frame cannot be added under this exception.
        chrono = json.loads((ROOT / "tests" / "fixtures" / "chrono_real" / "manifest.json").read_text(encoding="utf-8"))
        allowed = {f"tests/fixtures/chrono_real/{m['name']}.png" for m in chrono}
        # BUG-007 (section 0.83): the small Chrono event-page crops (title and amount panel, no UID strip), same review.
        event = json.loads((ROOT / "tests" / "fixtures" / "chrono_real" / "event_page" / "manifest.json").read_text(encoding="utf-8"))
        allowed |= {f"tests/fixtures/chrono_real/event_page/{m['name']}_{t}.png" for m in event for t in ("title", "panel")}
        self.assertEqual(sorted(set(images) - allowed), [])

    def test_tags_are_a_fixed_vocabulary_with_the_counted_totals(self):
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        counts = {}
        for f in manifest["fixtures"]:
            if f["screen"] != "arcana_store":
                self.assertEqual(f["tags"], [])                               # gameplay frames carry no store tags
            for tag in f["tags"]:
                counts[tag] = counts.get(tag, 0) + 1
        self.assertEqual(counts, {"cursor": 17, "cursor_over_description": 11, "cursor_over_name": 2, "dialogue_over_hint": 8,
                                  "loot_toasts": 9, "selection_animation_full": 1, "selection_animation_start": 1})

    def test_the_labeling_notes_state_what_owned_absent_means(self):
        notes = json.loads(MANIFEST.read_text(encoding="utf-8"))["labeling_notes"]
        self.assertIn("does not mean the card is not owned", notes)
        self.assertIn("One labeler", notes)

    def test_frames_are_correlated_clusters_not_independent_encounters(self):
        """The 30 images form eleven clusters of near-duplicate frames; frames of one cluster must agree with each other."""
        clusters = {}
        for f in fixtures():
            key = "c" if f.id.startswith("c-") else f.id[:6] if f.id.startswith("a-") else {"b-s023": "b-1", "b-s027": "b-2", "b-s029": "b-2", "b-s129": "b-3",
                                                          "b-s131": "b-3", "b-s133": "b-4", "b-s135": "b-4", "b-s137": "b-5"}[f.id]
            clusters.setdefault(key, []).append(f)
        self.assertEqual(len(clusters), 11)                                  # the two overview shots are one cluster
        for key, members in clusters.items():
            store = [m for m in members if m.screen == "arcana_store" and m.kind == "positive"]
            with self.subTest(key):
                self.assertEqual(len({tuple(o.card for o in m.offers) for m in store}), 1 if store else 0)
                self.assertEqual(len({m.currency for m in store}), 1 if store else 0)
        # the 17 store frames come from nine store clusters and eight distinct offer sets
        self.assertEqual(sum(1 for ms in clusters.values() if any(m.screen == "arcana_store" for m in ms)), 9)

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
        self.assertIn("unreadable or not 16:9 and skipped", out.getvalue())

    def test_the_tool_is_not_imported_by_the_runtime(self):
        from tests.arcana_guard import assert_runtime_wires_only_the_observer
        assert_runtime_wires_only_the_observer(self)


class LabelConsistencyTool(unittest.TestCase):
    """SYNTHETIC frames: they test the tool, not any recognizer."""

    def frame_with(self, cards):
        frame = np.full((1080, 1920, 3), 90, np.uint8)
        for slot, card in enumerate(cards):
            x0 = lc.SLOT_LEFTS[slot] + 10
            pattern = np.random.RandomState(sum(map(ord, card))).randint(0, 255, (40, 220), dtype=np.uint8)
            frame[428:468, x0:x0 + 220] = pattern[:, :, None]
        return frame

    def test_same_label_bands_agree_and_different_label_bands_do_not(self):
        f1, f2 = self.frame_with(["aa", "bb", "cc"]), self.frame_with(["cc", "aa", "bb"])
        instances = []
        for fid, frame, cards in (("f1", f1, ["aa", "bb", "cc"]), ("f2", f2, ["cc", "aa", "bb"])):
            for slot, card in enumerate(cards):
                instances.append((fid, slot, card, lc.name_band(frame, slot)))
        result = lc.name_consistency(instances)
        self.assertGreater(result["same_min"], 0.99)
        self.assertLess(result["different_max"], 0.5)
        self.assertEqual((result["same_pairs"], result["different_pairs"]), (3, 12))

    def test_a_mislabeled_instance_shows_up_as_a_weak_same_label_pair(self):
        f1 = self.frame_with(["aa", "bb", "cc"])
        wrong = [("f1", 0, "aa", lc.name_band(f1, 0)), ("f2", 1, "aa", lc.name_band(f1, 1))]   # the second is really "bb"
        self.assertLess(lc.name_consistency(wrong)["same_min"], 0.5)

    def test_pixel_measures(self):
        frame = np.zeros((1080, 1920, 3), np.uint8)
        self.assertEqual(lc.toast_difference(frame, frame), 0.0)
        other = frame.copy()
        other[672:795, 388:572] = 200
        self.assertGreater(lc.toast_difference(other, frame), 100)
        self.assertGreater(lc.toast_difference(frame, other), 100)               # the sign of the difference does not matter
        red = frame.copy()
        red[690:718, 700:716, 2] = 220                                          # BGR: the red channel
        self.assertEqual(lc.red_price_share(frame), 0.0)
        self.assertEqual(lc.red_price_share(red), 1.0)

    def test_the_animation_frame_is_not_counted_as_a_clean_name_band(self):
        import cv2
        with tempfile.TemporaryDirectory() as root:
            cards = ["boss_hunter", "iron_body", "chain_lightning"]
            for name in ("clean.png", "anim.png"):
                cv2.imwrite(os.path.join(root, name), self.frame_with(cards))
            offers = [{"slot": i, "card": c, "price": 1, "owned": "absent", "obstructed": False} for i, c in enumerate(cards)]
            anim_offers = [dict(o, obstructed=True) for o in offers]
            base = {"origin": "owner", "screen": "arcana_store", "resolution": "1920x1080", "currency": 1, "confirmation": "absent",
                    "arrangement": "three_across", "tags": []}
            manifest = {"schema": 1, "fixtures": [
                dict(base, id="clean", kind="positive", file=fx.PRIVATE_DIR + "/clean.png", offers=offers),
                dict(base, id="anim", kind="ambiguous", file=fx.PRIVATE_DIR + "/anim.png", offers=anim_offers, confirmation="ambiguous")]}
            path = os.path.join(root, "labels.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(manifest, handle)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = lc.main([path, root])
        self.assertEqual(code, 0)
        self.assertIn("3 card instances", out.getvalue())

    def test_missing_images_are_reported_not_fatal(self):
        with tempfile.TemporaryDirectory() as empty, contextlib.redirect_stdout(io.StringIO()) as out:
            code = lc.main([str(MANIFEST), empty])
        self.assertEqual(code, 1)
        self.assertIn("skipped", out.getvalue())

    def test_the_tool_sets_no_threshold_and_is_not_in_the_runtime(self):
        text = (ROOT / "scripts" / "arcana_label_consistency.py").read_text(encoding="utf-8")
        for word in ("threshold =", "threshold=", "tolerance"):
            self.assertNotIn(word, text)
        from tests.arcana_guard import assert_runtime_wires_only_the_observer
        assert_runtime_wires_only_the_observer(self)


if __name__ == "__main__":
    unittest.main()
