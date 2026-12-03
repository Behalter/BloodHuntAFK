"""Feature #6 observation-only milestone: the Arcana observer module on its own (synthetic rows and readings)."""
import ast
import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

import cv2
import numpy as np

from scripts import arcana_observer as ao
from scripts import arcana_offline_readers as rd

ROOT = Path(__file__).resolve().parents[1]


def row(screen):
    return NS(screen=screen)


def strip(value=0.):
    return np.full((44, 60), value, np.float32)


class Harness:
    """Feeds the observer at 0.5 s steps and returns the CSV rows."""

    def __init__(self, step=.5, **kw):
        self.step = step
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "arcana_trace.csv"
        self.errors = []
        self.reads = []
        self.obs = ao.ArcanaObserver(self.path, on_error=self.errors.append, reader=self._reader, **kw)
        self.t = 0.

    def _reader(self, image, digits):
        return strip(image.get("strip", 0.)), image.get("scores")

    def feed(self, screen, match=1, **image):
        self.obs.feed(self.t, match, row(screen), image)
        self.t += self.step

    def run(self, screens, **image):
        for s in screens:
            self.feed(s, **image)

    def rows(self):
        if self.obs._file is not None:
            self.obs._file.flush()
        if not self.path.exists():
            return []
        with self.path.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def events(self, name):
        return [r for r in self.rows() if r["event"] == name]

    def cleanup(self):
        self.obs.close()
        self.dir.cleanup()


class VisitTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.addCleanup(self.h.cleanup)

    def test_a_visit_opens_after_two_shop_samples_and_closes_after_two_others(self):
        self.h.run(["unknown", "blessing_shop", "blessing_shop", "blessing_shop", "unknown", "unknown", "unknown"])
        opened, closed = self.h.events("visit_open"), self.h.events("visit_close")
        self.assertEqual(len(opened), 1)
        self.assertEqual(len(closed), 1)
        self.assertEqual(float(opened[0]["seconds"]), 0.5)           # the FIRST shop sample, not the confirming one
        self.assertEqual(float(closed[0]["seconds"]), 2.0)           # the first sample without the shop
        self.assertIn("duration=1.50", closed[0]["detail"])
        self.assertIn("next_screen=unknown", closed[0]["detail"])
        self.assertIn("screen_before=unknown", opened[0]["detail"])

    def test_one_shop_sample_is_not_a_visit(self):
        self.h.run(["unknown", "blessing_shop", "unknown", "unknown"])
        self.assertEqual(self.h.events("visit_open"), [])

    def test_one_missing_sample_does_not_end_a_visit(self):
        self.h.run(["blessing_shop"] * 3 + ["unknown"] + ["blessing_shop"] * 3 + ["unknown", "unknown"])
        self.assertEqual(len(self.h.events("visit_open")), 1)
        self.assertEqual(len(self.h.events("visit_close")), 1)

    def test_visits_are_numbered_overall_and_per_match(self):
        self.h.run(["blessing_shop"] * 2 + ["unknown"] * 2 + ["blessing_shop"] * 2 + ["unknown"] * 2)
        self.h.run(["blessing_shop"] * 2 + ["unknown"] * 2, )
        self.h.feed("blessing_shop", match=2)
        self.h.feed("blessing_shop", match=2)
        self.h.feed("unknown", match=2)
        self.h.feed("unknown", match=2)
        opens = self.h.events("visit_open")
        self.assertEqual([(r["visit"], r["match"], r["visit_in_match"]) for r in opens],
                         [("1", "1", "1"), ("2", "1", "2"), ("3", "1", "3"), ("4", "2", "1")])

    def test_a_match_change_closes_an_open_visit_and_reports_the_visits_of_the_old_match(self):
        self.h.run(["blessing_shop"] * 3)
        self.h.feed("blessing_shop", match=2)
        changes = self.h.events("match_change")
        self.assertEqual(len(changes), 1)
        self.assertIn("from=1;to=2;visits_in_previous=1", changes[0]["detail"])
        self.assertIn("match_changed", self.h.events("visit_close")[0]["detail"])

    def test_pause_closes_the_visit_and_forgets_partial_streaks(self):
        self.h.run(["blessing_shop"] * 3)
        self.h.obs.note_pause(self.h.t)
        self.assertIn("paused", self.h.events("visit_close")[0]["detail"])
        self.h.feed("blessing_shop")                  # a single sample after the pause is not yet a visit
        self.assertEqual(len(self.h.events("visit_open")), 1)

    def test_finish_closes_an_open_visit_and_writes_one_summary(self):
        self.h.run(["blessing_shop"] * 3)
        self.h.obs.finish(self.h.t, "ABORTED: operator stop.")
        rows = self.h.rows()
        self.assertIn("session_end", [r for r in rows if r["event"] == "visit_close"][0]["detail"])
        summary = [r for r in rows if r["event"] == "session_summary"]
        self.assertEqual(len(summary), 1)
        self.assertIn("visits=1", summary[0]["detail"])
        self.assertIn("per_match=1:1", summary[0]["detail"])
        self.assertIn("digits=none", summary[0]["detail"])

    def test_a_summary_row_is_written_even_with_no_shop(self):
        self.h.run(["unknown"] * 3)
        self.h.obs.finish(self.h.t, "x")
        self.assertIn("visits=0;per_match=none", self.h.events("session_summary")[0]["detail"])


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.addCleanup(self.h.cleanup)

    def test_each_boundary_screen_is_reported_once_per_match_after_two_samples(self):
        self.h.run(["final_summary"] * 3 + ["match_found"] * 2 + ["map_loading", "unknown", "map_loading"]
                   + ["hero_selection"] * 3 + ["preparation"] * 2)
        firsts = [r["detail"] for r in self.h.events("screen_first")]
        self.assertEqual(firsts, ["final_summary", "match_found", "hero_selection", "preparation"])

    def test_the_same_screens_are_reported_again_in_the_next_match(self):
        self.h.run(["final_summary"] * 2)
        for _ in range(2):
            self.h.feed("final_summary", match=2)
        rows = self.h.events("screen_first")
        self.assertEqual([(r["match"], r["detail"]) for r in rows], [("1", "final_summary"), ("2", "final_summary")])

    def test_the_shop_is_not_a_boundary_screen(self):
        self.h.run(["blessing_shop"] * 4)
        self.assertEqual(self.h.events("screen_first"), [])


class ReadingTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness(step=.1)
        self.addCleanup(self.h.cleanup)
        self.clear = {"1": .97, "2": .30, "4": .20}

    def samples(self):
        return self.h.events("visit_sample")

    def test_the_balance_is_not_reported_in_the_first_moments_of_a_visit(self):
        self.h.run(["blessing_shop"] * 8, scores=self.clear)
        first = self.samples()[0]
        self.assertEqual(first["balance"], "")
        self.assertIn("unsettled", first["detail"])
        self.assertEqual(first["bal_score"], "0.970")        # the scores are still logged
        self.assertIn("1", [x["balance"] for x in self.samples()])     # and the digit is reported once the visit has settled

    def test_a_clear_digit_is_reported_once_settled_and_summarised_at_close(self):
        self.h.run(["blessing_shop"] * 8 + ["unknown"] * 2, scores=self.clear)
        self.assertIn("1", [s["balance"] for s in self.samples()])
        self.assertIn("balances=1;", self.h.events("visit_close")[0]["detail"])

    def test_an_unclear_digit_stays_unread_and_is_never_called_zero(self):
        self.h.run(["blessing_shop"] * 4 + ["unknown"] * 2, scores={"1": .88, "2": .20})        # best below the limit
        self.h.run(["blessing_shop"] * 4 + ["unknown"] * 2, scores={"1": .96, "2": .90})        # margin below the limit
        self.assertTrue(all(s["balance"] == "" for s in self.samples()))
        self.assertTrue(all("balances=unread" in c["detail"] for c in self.h.events("visit_close")))

    def test_no_reference_digits_means_the_balance_is_unread(self):
        self.h.run(["blessing_shop"] * 4, scores=None)
        self.assertTrue(all(s["balance"] == "" and s["bal_score"] == "" for s in self.samples()))

    def test_a_changing_balance_is_recorded_as_a_sequence(self):
        self.h.run(["blessing_shop"] * 8, scores={"2": .97, "1": .2})
        self.h.run(["blessing_shop"] * 3, scores={"1": .97, "2": .2})
        self.h.run(["unknown"] * 2)
        self.assertIn("balances=2>1", self.h.events("visit_close")[0]["detail"])

    def test_a_big_picture_change_is_flagged_once_and_is_not_called_a_new_set(self):
        self.h.run(["blessing_shop"] * 3, strip=10.)
        self.h.run(["blessing_shop"] * 3, strip=60.)
        flagged = [s for s in self.samples() if "picture_changed" in s["detail"]]
        self.assertEqual(len(flagged), 1)
        self.h.run(["unknown"] * 2)
        self.assertIn("picture_changed=1", self.h.events("visit_close")[0]["detail"])

    def test_a_small_picture_change_is_not_a_new_set(self):
        self.h.run(["blessing_shop"] * 3, strip=10.)
        self.h.run(["blessing_shop"] * 3, strip=14.)
        self.assertFalse([s for s in self.samples() if "picture_changed" in s["detail"]])

    def test_decide_balance(self):
        self.assertEqual(ao.decide_balance(None), ("", None, None))
        self.assertEqual(ao.decide_balance({"5": .95, "4": .60})[0], "5")
        self.assertEqual(ao.decide_balance({"5": .95, "4": .90})[0], "")
        self.assertEqual(ao.decide_balance({"5": .85, "4": .10})[0], "")


class BoundedAndSafeTests(unittest.TestCase):
    def test_sample_rows_per_visit_are_capped(self):
        h = Harness(step=.5)
        self.addCleanup(h.cleanup)
        for i in range(60):             # a digit that flips every sample would otherwise write a row every time
            h.feed("blessing_shop", scores={"1": .97, "2": .2} if i % 2 else {"2": .97, "1": .2})
        self.assertEqual(len(h.events("visit_sample")), ao.MAX_SAMPLE_ROWS_PER_VISIT)

    def test_the_file_is_capped(self):
        h = Harness(max_rows=7)
        self.addCleanup(h.cleanup)
        for _ in range(10):
            h.run(["blessing_shop"] * 2 + ["unknown"] * 2)
        self.assertEqual(len(h.rows()), 7)

    def test_a_failing_reader_switches_the_observer_off_without_raising(self):
        h = Harness()
        self.addCleanup(h.cleanup)
        h.obs.reader = lambda image, digits: 1 / 0
        h.run(["blessing_shop"] * 4)                              # must not raise
        self.assertEqual(h.errors, ["arcana observer disabled: ZeroDivisionError"])
        before = len(h.rows())
        h.run(["unknown", "blessing_shop"])
        self.assertEqual(len(h.rows()), before)
        self.assertEqual(len(h.errors), 1)

    def test_a_failing_error_callback_is_contained(self):
        h = Harness()
        self.addCleanup(h.cleanup)
        h.obs.reader = lambda image, digits: 1 / 0
        h.obs.on_error = lambda text: 1 / 0
        h.run(["blessing_shop"] * 3)

    def test_the_csv_holds_only_the_declared_columns_and_no_pictures(self):
        h = Harness()
        self.addCleanup(h.cleanup)
        h.run(["blessing_shop"] * 3 + ["unknown"] * 2, scores={"1": .97})
        rows = h.rows()
        self.assertTrue(rows)
        self.assertEqual(tuple(rows[0]), ao.FIELDS)
        self.assertTrue(all(len(v) < 120 for r in rows for v in r.values()))

    def test_the_observer_cannot_act(self):
        """No input, window, keyboard or mouse module is imported; the observer only reads frames and writes a file."""
        tree = ast.parse((ROOT / "scripts" / "arcana_observer.py").read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module or "")
                imported |= {f"{node.module}.{a.name}" for a in node.names}
        forbidden = ("bloodhunt", "ctypes", "pydirectinput", "pyautogui", "keyboard", "mouse", "win32", "pynput", "subprocess")
        self.assertEqual([m for m in imported if any(m == f or m.startswith(f + ".") for f in forbidden)], [])
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        self.assertEqual(used & {"click", "press", "SendInput", "keybd_event", "mouse_event", "SetCursorPos", "moveTo", "write_text"}, set())


class ReferenceDigitTests(unittest.TestCase):
    def make(self, directory, **arrays):
        path = Path(directory) / "arcana_templates.npz"
        np.savez_compressed(path, **arrays)
        return path

    def crop(self, seed=1):
        rng = np.random.default_rng(seed)
        return rng.integers(0, 255, (32, 28), dtype=np.uint8)

    def test_a_missing_file_is_none(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(ao.load_digits(Path(d) / "nothing.npz"))

    def test_a_valid_file_loads(self):
        with tempfile.TemporaryDirectory() as d:
            path = self.make(d, schema=np.array(1, np.uint8), digit_1=self.crop(1), digit_4=self.crop(2))
            self.assertEqual(sorted(ao.load_digits(path)), ["1", "4"])

    def test_bad_files_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            for arrays in ({"digit_1": self.crop()},                                               # no schema
                           {"schema": np.array(2, np.uint8), "digit_1": self.crop()},              # wrong schema
                           {"schema": np.array(1, np.uint8), "digit_1": self.crop()[:20]},         # wrong shape
                           {"schema": np.array(1, np.uint8), "digit_1": np.zeros((32, 28), np.uint8)},   # flat
                           {"schema": np.array(1, np.uint8), "digit_12": self.crop()},             # bad key
                           {"schema": np.array(1, np.uint8), "digit_1": self.crop(), "extra": self.crop()}):
                with self.subTest(keys=sorted(arrays)):
                    path = self.make(d, **arrays)
                    with self.assertRaises(ValueError):
                        ao.load_digits(path)
                    path.unlink()

    def test_export_writes_a_loadable_file_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            video = str(Path(d) / "ref.avi")
            writer = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"MJPG"), 10, (1920, 1080))
            rng = np.random.default_rng(3)
            for _ in range(12):
                writer.write(rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8))
            writer.release()
            out = Path(d) / "out.npz"
            ao.export_digits([("1", video, 0.2), ("2", video, 0.7)], out)
            self.assertEqual(sorted(ao.load_digits(out)), ["1", "2"])
            with self.assertRaises(ValueError):
                ao.export_digits([("1", video, 0.2)], out)
            with self.assertRaises(ValueError):
                ao.export_digits([("1", video, 0.2), ("1", video, 0.3)], Path(d) / "dup.npz")

    def test_the_shipped_reference_file_reads_its_own_digits_and_tells_them_apart(self):
        digits = ao.load_digits(ROOT / ao.DIGITS_RELATIVE)
        self.assertEqual(sorted(digits), ["0", "1", "2", "4", "5"])
        x0, y0, x1, y1 = rd.BALANCE_CORE
        for digit, crops in digits.items():
            frame = np.full((1080, 1920, 3), 40, np.uint8)
            frame[y0:y1, x0:x1] = crops[0][:, :, None]
            text, score, margin = ao.decide_balance(rd.balance_scores(frame, digits))
            self.assertEqual(text, digit)
            self.assertGreater(score, .99)
            self.assertGreater(margin, ao.BALANCE_MIN_MARGIN)

    def test_read_frame_returns_a_strip_and_scores_for_a_blank_frame(self):
        frame = np.zeros((1080, 1920, 3), np.uint8)
        strip_, scores = ao.read_frame(frame, None)
        self.assertEqual(strip_.shape, (rd.NAME_Y[1] - rd.NAME_Y[0] + 5, rd.SLOT_LEFTS[2] + 230 - rd.SLOT_LEFTS[0]))
        self.assertIsNone(scores)


if __name__ == "__main__":
    unittest.main()
