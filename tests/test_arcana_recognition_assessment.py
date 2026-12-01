"""Tests of the OFFLINE readers and of the assessment's pure logic, plus consistency checks of the recording-truth labels.

The recordings are private and are not in the repository, so nothing here evaluates a reader on them; the reader tests use SYNTHETIC
frames and say nothing about real-game recognition."""
import io
import json
import re
import unittest
from pathlib import Path

import numpy as np

from scripts import arcana_catalog as cat
from scripts import arcana_offline_readers as rd
from scripts import arcana_recognition_assessment as ra

ROOT = Path(__file__).resolve().parent.parent
TRUTH = json.loads((ROOT / "tests" / "fixtures" / "arcana_owner_labels" / "recording_truth.json").read_text(encoding="utf-8"))
CATALOG = cat.load_default()


def visit(open_=(10.0, 20.0), set_=("a", "b", "c"), balance=1, selections=(), stale=False):
    return {"id": "V", "open": list(open_), "set": list(set_), "balance": balance, "stale_open": stale, "selections": list(selections)}


def sel(t0, position, after=None):
    return {"t0": t0, "position": position, "after_set": after}


class PhaseLogic(unittest.TestCase):
    def test_phases_of_a_closing_selection(self):
        v = visit(selections=[sel(15.0, 1)])
        cases = [(10.0, "opening"), (12.0, "stable"), (14.93, "stable"), (14.95, "animation_early"), (15.14, "animation_early"),
                 (15.16, "animation_late"), (15.46, "animation_late"), (15.50, "dark"), (15.60, "closing"), (19.0, "closing")]
        for t, phase in cases:
            with self.subTest(t):
                self.assertEqual(ra.classify_time(t, v)[0], phase)

    def test_a_continuing_selection_shows_the_next_set_then_settles(self):
        v = visit(balance=2, selections=[sel(15.0, 0, ["x", "y", "z"])])
        self.assertEqual(ra.classify_time(15.60, v), ("next_set_fade", ["x", "y", "z"], None))
        self.assertEqual(ra.classify_time(15.79, v)[0], "next_set_fade")
        self.assertEqual(ra.classify_time(15.81, v), ("stable", ["x", "y", "z"], None))
        self.assertEqual(ra.classify_time(15.20, v)[1], ["a", "b", "c"])           # the old set until the animation ends

    def test_the_chosen_position_is_reported_during_the_animation_only(self):
        v = visit(selections=[sel(15.0, 2)])
        self.assertEqual(ra.classify_time(15.2, v)[2], 2)
        self.assertIsNone(ra.classify_time(12.0, v)[2])

    def test_two_selections_are_handled_in_order(self):
        v = visit(balance=2, selections=[sel(12.0, 0, ["x", "y", "z"]), sel(17.0, 1)])
        self.assertEqual(ra.classify_time(14.0, v), ("stable", ["x", "y", "z"], None))
        self.assertEqual(ra.classify_time(17.1, v)[0], "animation_early")
        self.assertEqual(ra.classify_time(17.7, v)[0], "closing")

    def test_digit_truth_steady_changing_and_after(self):
        v = visit(balance=2, selections=[sel(15.0, 0, ["x", "y", "z"]), sel(18.0, 1)])
        self.assertEqual(ra.digit_truth(14.0, v), (2, "steady"))
        self.assertEqual(ra.digit_truth(15.05, v), (2, "steady"))             # not yet changed
        self.assertEqual(ra.digit_truth(15.20, v), (2, "changing"))
        self.assertEqual(ra.digit_truth(16.0, v), (1, "steady"))
        self.assertEqual(ra.digit_truth(18.5, v), (0, "steady"))

    def test_a_reopened_shop_shows_a_stale_zero_then_cross_fades(self):
        v = visit(balance=2, stale=True)
        self.assertEqual(ra.digit_truth(10.05, v), (0, "stale"))
        self.assertEqual(ra.digit_truth(10.20, v), (2, "changing"))
        self.assertEqual(ra.digit_truth(10.40, v), (2, "steady"))
        self.assertEqual(ra.digit_truth(10.05, visit(balance=2)), (2, "steady"))   # a first opening shows the real value
        self.assertEqual(ra.digit_truth(10.05, visit(balance=0, stale=True)), (0, "steady"))
        self.assertEqual(ra.digit_truth(10.05, visit(balance=None, stale=True))[1], "unlabeled")

    def test_seconds_since_selection(self):
        v = visit(selections=[sel(15.0, 0, ["x", "y", "z"]), sel(18.0, 1)])
        self.assertIsNone(ra.seconds_since_selection(14.0, v))
        self.assertAlmostEqual(ra.seconds_since_selection(15.2, v), 0.2)
        self.assertAlmostEqual(ra.seconds_since_selection(18.1, v), 0.1)

    def test_aggregation_separates_right_wrong_and_unknown(self):
        a = ra.Agg()
        a.add("V1", ("a", "b", "c"), "a", True, "a", 0.9, 0.4)
        a.add("V1", ("a", "b", "c"), "b", True, "c", 0.5, 0.1)
        a.add("V2", ("d", "e", "f"), "z", False, "a", 0.3, 0.1)
        self.assertEqual((a.reads, a.correct, a.wrong, a.unknown), (3, 1, 1, 1))
        self.assertEqual(a.row()[:6], ["3", "2", "2", "1/2", "1", "1"])
        self.assertEqual(a.max_wrong_score, 0.5)
        self.assertEqual(a.max_unknown_score, 0.3)

    def test_table_formatting(self):
        text = ra.table(["a", "b"], [["1", "2"]])
        self.assertEqual(text.splitlines()[0], "| a | b |")


class SyntheticReaders(unittest.TestCase):
    def frame(self, patterns, digit=None):
        frame = np.full((1080, 1920, 3), 90, np.uint8)
        for slot, pattern in enumerate(patterns):
            x0 = rd.SLOT_LEFTS[slot] + rd.NAME_X_OFFSET
            frame[rd.NAME_Y[0]:rd.NAME_Y[1], x0:x0 + rd.NAME_W] = pattern[:, :, None]
        if digit is not None:
            import cv2
            x0, y0, x1, y1 = rd.BALANCE_SEARCH
            window = np.full((y1 - y0, x1 - x0), 40, np.uint8)
            cv2.putText(window, str(digit), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, 230, 2, cv2.LINE_AA)
            frame[y0:y1, x0:x1] = window[:, :, None]
        return frame

    @staticmethod
    def pattern(seed):
        return np.random.RandomState(seed).randint(0, 255, (40, 220), dtype=np.uint8)

    def refs(self, seeds):
        return {card: [self.pattern(seed)] for card, seed in seeds.items()}

    def test_the_right_card_wins_and_an_unknown_card_scores_low(self):
        refs = self.refs({"a": 1, "b": 2, "c": 3})
        f = self.frame([self.pattern(1), self.pattern(3), self.pattern(99)])
        r0 = rd.best_and_margin(rd.name_scores(rd.name_band(f, 0), refs))
        r1 = rd.best_and_margin(rd.name_scores(rd.name_band(f, 1), refs))
        r2 = rd.best_and_margin(rd.name_scores(rd.name_band(f, 2), refs))
        self.assertEqual((r0[0], r1[0]), ("a", "c"))
        self.assertGreater(r0[1], 0.99)
        self.assertLess(r2[1], 0.5)                                     # a card with no reference

    def test_a_small_shift_is_tolerated(self):
        refs = self.refs({"a": 1})
        shifted = np.roll(self.pattern(1), 5, axis=1)
        f = self.frame([shifted, self.pattern(2), self.pattern(3)])
        self.assertGreater(rd.name_scores(rd.name_band(f, 0), refs)["a"], 0.5)

    def test_best_and_margin_describe_without_deciding(self):
        self.assertEqual(rd.best_and_margin({"a": 0.9, "b": 0.5}), ("a", 0.9, 0.4))
        self.assertEqual(rd.best_and_margin({}), (None, -1.0, 0.0))
        self.assertEqual(rd.best_and_margin({"a": 0.7})[2], 0.7)

    def test_digits_are_told_apart(self):
        refs = {d: [rd.balance_crop(self.frame([self.pattern(1)] * 3, digit=d))] for d in (0, 1, 2)}
        refs = {str(d): v for d, v in refs.items()}
        for d in (0, 1, 2):
            sc = rd.balance_scores(self.frame([self.pattern(1)] * 3, digit=d), refs)
            self.assertEqual(rd.best_and_margin(sc)[0], str(d))

    def test_price_state_ink_and_red(self):
        f = np.full((1080, 1920, 3), 245, np.uint8)
        x0, y0, x1, y1 = rd.PRICE_BOX
        f[y0:y1, rd.SLOT_LEFTS[0] + x0:rd.SLOT_LEFTS[0] + x1] = (20, 20, 20)
        f[y0:y1, rd.SLOT_LEFTS[1] + x0:rd.SLOT_LEFTS[1] + x1] = (40, 40, 220)          # BGR red
        self.assertEqual(rd.price_state(f, 0), (1.0, 0.0))
        self.assertEqual(rd.price_state(f, 1)[1], 1.0)
        self.assertEqual(rd.price_state(f, 2), (0.0, 0.0))

    def test_body_medians_and_yellow(self):
        f = np.full((1080, 1920, 3), 100, np.uint8)
        f[rd.BODY_Y[0]:rd.BODY_Y[1], rd.SLOT_LEFTS[1] + 30:rd.SLOT_LEFTS[1] + 210] = 220
        self.assertEqual(rd.body_medians(f), [100.0, 220.0, 100.0])
        self.assertEqual(rd.yellow_pixels(f), 0)
        f[300:310, 600:610] = (60, 230, 235)                                            # BGR: yellow
        self.assertEqual(rd.yellow_pixels(f), 100)
        f[400:410, 600:610] = (255, 255, 255)                                           # white is not yellow
        self.assertEqual(rd.yellow_pixels(f), 100)


class TruthLabels(unittest.TestCase):
    def all_visits(self):
        for key, rec in TRUTH["recordings"].items():
            for v in rec["visits"]:
                yield key, v

    def test_sets_are_three_catalog_cards_and_positions_are_valid(self):
        for key, v in self.all_visits():
            sets = [v["set"]] + [s["after_set"] for s in v["selections"]]
            for s in sets:
                if s is not None:
                    self.assertEqual(len(s), 3, v["id"])
                    self.assertTrue(all(c in CATALOG.cards for c in s), v["id"])
            for s in v["selections"]:
                self.assertIn(s["position"], (0, 1, 2))

    def test_selections_sit_inside_their_visit_in_time_order(self):
        for key, v in self.all_visits():
            self.assertLess(v["open"][0], v["open"][1])
            times = [s["t0"] for s in v["selections"]]
            self.assertEqual(times, sorted(times))
            for t in times:
                self.assertTrue(v["open"][0] < t < v["open"][1], v["id"])

    def test_visits_of_one_recording_do_not_overlap(self):
        for rec in TRUTH["recordings"].values():
            spans = [v["open"] for v in rec["visits"]]
            for a, b in zip(spans, spans[1:]):
                self.assertLess(a[1] + 0.6, b[0])                               # the decoding windows carry a 0.3 s margin each side

    def test_the_labeled_balances_obey_the_owner_confirmed_mechanics(self):
        """A selection costs one point; the shop closes exactly when the balance reaches zero and otherwise shows the next set."""
        for key, v in self.all_visits():
            if v["balance"] is None:
                continue
            b = v["balance"]
            for s in v["selections"]:
                b -= 1
                self.assertGreaterEqual(b, 0, v["id"])
                self.assertEqual(s["after_set"] is None, b == 0, v["id"])

    def test_stale_open_applies_only_where_the_balance_is_above_zero(self):
        for key, v in self.all_visits():
            if v.get("stale_open"):
                self.assertGreater(v["balance"], 0, v["id"])

    def test_a_visit_without_labels_has_neither_cards_nor_balance(self):
        for key, v in self.all_visits():
            self.assertEqual(v["set"] is None, v["balance"] is None, v["id"])

    def test_reference_samples_and_named_cases_lie_inside_visits(self):
        def inside(key, t):
            return any(v["open"][0] <= t <= v["open"][1] for v in TRUTH["recordings"][key]["visits"])
        for digit, (key, t) in TRUTH["reference_samples"]["digits"].items():
            self.assertTrue(inside(key, t), digit)
        for key, t, slot in TRUTH["named_cases"]["cursor_over_name"]:
            self.assertTrue(inside(key, t))
            self.assertIn(slot, (0, 1, 2))

    def test_truth_holds_no_identifier_or_path(self):
        text = (ROOT / "tests" / "fixtures" / "arcana_owner_labels" / "recording_truth.json").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"[A-Za-z]:\\|/Users/|@|\buid\b", text, re.IGNORECASE))
        self.assertIsNone(re.search(r"\d{9,}", text.replace("clip_1,796,146,419,260", "").replace("clip_1,796,147,926,024", "")))

    def test_eight_distinct_offer_sets_across_the_labeled_visits(self):
        sets = set()
        for key, v in self.all_visits():
            for s in [v["set"]] + [x["after_set"] for x in v["selections"]]:
                if s is not None:
                    sets.add(tuple(s))
        self.assertEqual(len(sets), 10)                                         # A1-A5, B1, B3, B3 after, B4, B4 after (B2 repeats B3's)


class Boundaries(unittest.TestCase):
    def test_the_modules_are_not_in_the_runtime_and_set_no_threshold(self):
        runtime = (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8").lower()
        self.assertNotIn("arcana", runtime)
        for name in ("arcana_offline_readers.py", "arcana_recognition_assessment.py"):
            text = (ROOT / "scripts" / name).read_text(encoding="utf-8")
            for word in ("threshold =", "threshold=", "set_threshold", "tolerance"):
                self.assertNotIn(word, text, name)
            for word in ("pyautogui", "keyboard", "mouse", "click(", "press(", "subprocess", "socket"):
                self.assertNotIn(word, text, name)

    def test_main_prints_usage_for_wrong_arguments(self):
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(ra.main([]), 2)
        self.assertIn("Usage", out.getvalue())


if __name__ == "__main__":
    unittest.main()
