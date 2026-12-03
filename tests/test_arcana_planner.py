"""Feature #6, stage B1: the plan-only planner on its own (scripted frames, no recording, no runtime)."""
import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from scripts import arcana_buyer as ab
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

    def test_a_badge_box_filled_with_red_but_no_hud_label_is_not_a_badge(self):
        import numpy as np
        from scripts import arcana_cards as ac
        red = np.zeros((1080, 1920, 3), np.uint8)
        red[:, :] = (40, 30, 200)                                # a red scene: the box is full, the label is absent
        self.assertFalse(ap.read_frame_for_plan(red, {}, "closed", False, None)[0])
        lx0, ly0, _, _ = ac.LABEL_BOX
        red[ly0 + 2:ly0 + 12, lx0 + 4:lx0 + 70] = (235, 235, 235)
        self.assertTrue(ap.read_frame_for_plan(red, {}, "closed", False, None)[0])


class ActModeTests(unittest.TestCase):
    def make_act(self, tmp, allow=True):
        sent = []
        scripted = Scripted()
        planner = ap.ArcanaPlanner(Path(tmp) / "plan.csv", observer=NS(match=1, basis="verified"), order=ORDER, refs={"x": []},
                                   digits=None, reader=scripted, mode=ab.ACT, key="g",
                                   press=lambda key: sent.append(("press", key)) or allow,
                                   click=lambda point: sent.append(("click", point)) or allow)
        return planner, scripted, sent

    def visit(self, planner, scripted):
        t = 0
        for _ in range(12):                                  # the badge must persist (D-A3-1) before the store key goes out
            step(planner, scripted, t * 0.1, "combat", (True, None, None, None))
            t += 1
        for _ in range(8):
            step(planner, scripted, t * 0.1, "blessing_shop", (False, 1, cards("iron_body", "lethal_strike", "ironclad"), None))
            t += 1
        for _ in range(8):
            step(planner, scripted, t * 0.1, "combat", (False, None, None, None))
            t += 1

    def test_act_mode_sends_the_store_key_and_one_click_through_the_callbacks_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, sent = self.make_act(tmp)
            self.visit(planner, scripted)
            planner.close()
            self.assertEqual(sent, [("press", "g"), ("click", (960, 580))])         # lethal_strike sits in slot 1
            rows_ = rows(tmp)
            self.assertEqual([r["detail"].split(";")[:2] for r in rows_ if r["event"] == "sent"], [["open", "key=g"], ["click", "ok"]])
            self.assertEqual([r["event"] for r in rows_ if r["event"] in ("would_open", "would_click", "plan")], [])

    def test_a_refused_callback_is_logged_as_refused_and_the_buyer_goes_on_unknown_not_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, sent = self.make_act(tmp, allow=False)
            self.visit(planner, scripted)
            planner.close()
            details = [r["detail"] for r in rows(tmp) if r["event"] == "sent"]
            self.assertTrue(details)
            self.assertTrue(all("refused" in d for d in details))
            self.assertNotIn("failed", " ".join(r["detail"] for r in rows(tmp)))

    def test_without_callbacks_act_mode_cannot_send_anything(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, _ = self.make_act(tmp)
            planner.press = planner.click = None
            self.visit(planner, scripted)
            planner.close()
            self.assertTrue(all("refused" in r["detail"] for r in rows(tmp) if r["event"] == "sent"))

    def test_plan_mode_never_calls_a_callback_even_when_one_is_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            scripted = Scripted()
            planner = ap.ArcanaPlanner(Path(tmp) / "plan.csv", observer=NS(match=1, basis="verified"), order=ORDER, refs={"x": []},
                                       digits=None, reader=scripted, press=lambda k: sent.append(k), click=lambda p: sent.append(p))
            self.visit(planner, scripted)
            planner.close()
            self.assertEqual(sent, [])
            self.assertFalse(planner.fast)

    def test_the_runtime_samples_faster_only_in_act_mode_during_a_visit(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, _ = self.make_act(tmp)
            self.assertFalse(planner.fast)
            for t in range(12):
                step(planner, scripted, t * 0.1, "combat", (True, None, None, None))
            self.assertTrue(planner.fast)               # the store key was just requested
            planner.close()

    def test_losing_focus_mid_visit_ends_the_visit_and_sends_nothing_more(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, sent = self.make_act(tmp)
            scripted.next = (True, None, None, None)
            for t in range(12):
                planner.feed(t * 0.1, NS(screen="combat"), object())
            scripted.next = (False, 1, cards("iron_body", "lethal_strike", "ironclad"), None)
            planner.feed(1.2, NS(screen="blessing_shop"), object(), focus_ok=False)
            planner.feed(1.3, NS(screen="blessing_shop"), object(), focus_ok=False)
            planner.close()
            self.assertEqual(sent, [("press", "g")])
            self.assertIn("visit_interrupted", [r["event"] for r in rows(tmp)])

    def test_the_window_and_the_rune_state_from_the_runtime_gate_a_visit(self):
        with tempfile.TemporaryDirectory() as tmp:
            planner, scripted, sent = self.make_act(tmp)
            scripted.next = (True, None, None, None)
            for t in range(10):
                planner.feed(t * 0.1, NS(screen="combat"), object(), window_ok=False, rune_clear=True)
            for t in range(10, 20):
                planner.feed(t * 0.1, NS(screen="combat"), object(), window_ok=True, rune_clear=False)
            self.assertEqual(sent, [])
            planner.feed(2.1, NS(screen="combat"), object(), window_ok=True, rune_clear=True)
            self.assertEqual(sent, [("press", "g")])
            planner.close()


if __name__ == "__main__":
    unittest.main()
