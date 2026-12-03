"""Feature #6, stage B1: the plan-only planner on its own (scripted frames, no recording, no runtime)."""
import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from scripts import arcana_planner as ap

ORDER = ("lethal_strike", "first_blood", "iron_body", "ironclad")


def cards(*names):
    return tuple((n, .95, .4) for n in names)


class Scripted:
    """A reader that returns what the test says per call."""

    def __init__(self):
        self.next = (None, None, None, None)

    def __call__(self, image, refs, shop, wanted, digits):
        return self.next


def make(tmp, **kw):
    scripted = Scripted()
    observer = NS(match=1, basis="verified")
    planner = ap.ArcanaPlanner(Path(tmp) / "plan.csv", observer=observer, order=ORDER, refs={"x": []}, digits=None,
                               reader=scripted, **kw)
    return planner, scripted, observer


def rows(tmp):
    with open(Path(tmp) / "plan.csv", newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def step(planner, scripted, t, screen, reading):
    scripted.next = reading
    planner.feed(t, NS(screen=screen), object())


class PlannerTests(unittest.TestCase):
    def test_a_plan_is_written_for_the_owners_visit_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, _ = make(tmp)
            for t in range(3):
                step(planner, scripted, t, "combat", (True, None, None, None))
            for t in range(3, 9):
                step(planner, scripted, t, "blessing_shop", (False, 1, cards("iron_body", "lethal_strike", "ironclad"), None))
            for t in range(9, 12):
                step(planner, scripted, t, "combat", (False, None, None, None))
            planner.finish(12, "test")
            planner.close()
            r = rows(tmp)
            plans = [x for x in r if x["event"] == "plan"]
            self.assertEqual([(x["slot"], x["card"]) for x in plans], [("1", "lethal_strike")])
            self.assertEqual({x["event"] for x in r} & {"open_requested", "click_requested", "close_requested"}, set())
            self.assertTrue(r[-1]["detail"].startswith("would_click=1"))

    def test_rows_carry_the_observers_match_and_attribution(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, observer = make(tmp)
            observer.match, observer.basis = 2, "screen_only"
            for t in range(3):
                step(planner, scripted, t, "combat", (True, None, None, None))
            planner.close()
            self.assertEqual({(x["match"], x["attribution"]) for x in rows(tmp)}, {("2", "screen_only")})

    def test_a_reader_that_raises_disables_the_planner_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            messages = []
            planner, scripted, _ = make(tmp, on_error=messages.append)
            planner.reader = lambda *a: 1 / 0
            planner.feed(0, NS(screen="combat"), object())
            planner.feed(1, NS(screen="combat"), object())
            self.assertEqual(messages, ["arcana planner disabled: ZeroDivisionError"])
            self.assertTrue(planner.disabled)

    def test_it_is_not_usable_without_references_or_an_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(ap.ArcanaPlanner(Path(tmp) / "p.csv", order=(), refs={"x": []}, digits=None).usable)
            self.assertFalse(ap.ArcanaPlanner(Path(tmp) / "p.csv", order=ORDER, refs={}, digits=None).usable)
            self.assertTrue(ap.ArcanaPlanner(Path(tmp) / "p.csv", order=ORDER, refs={"x": []}, digits=None).usable)

    def test_the_row_cap_is_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, _ = make(tmp, max_rows=3)
            for t in range(40):
                step(planner, scripted, t, "blessing_shop" if t % 4 < 2 else "combat", (True, 1, cards("iron_body", "lethal_strike", "ironclad"), None))
            planner.close()
            self.assertLessEqual(len(rows(tmp)), 3)

    def test_the_real_reader_reports_unread_for_a_blank_frame(self):
        import numpy as np
        frame = np.zeros((1080, 1920, 3), np.uint8)
        badge, balance, cards_, highlight = ap.read_frame_for_plan(frame, {}, "open", True, None)
        self.assertFalse(badge)
        self.assertIsNone(balance)
        self.assertEqual([c[0] for c in cards_], [None, None, None])
        self.assertEqual(ap.read_frame_for_plan(frame, {}, "closed", False, None)[2:], (None, None))


if __name__ == "__main__":
    unittest.main()
