"""Tests of the robustness evaluation's analyses. Every input here is SYNTHETIC (hand-made reads, random bands, drawn digits): these are test
inputs for the code, not gameplay evidence, and they say nothing about how the readers behave on the real game."""
import unittest
from pathlib import Path

import numpy as np

from scripts import arcana_offline_readers as rd
from scripts import arcana_recognition_assessment as ra
from scripts import arcana_robustness_assessment as rb

ROOT = Path(__file__).resolve().parent.parent
S, E1, E2, L1, L2, D, F = rb.CATEGORIES


def read(cat=S, proto="P1", truth="a", best="a", score=0.9, margin=0.4, std=70.0, known=True, rec="A", visit="V1", slot=0, offset=None, role=None,
         white=0.1, st=("a", "b", "c"), t=1.0):
    return {"rec": rec, "visit": visit, "t": t, "offset": offset, "phase": "x", "role": role, "category": cat, "slot": slot, "truth": truth, "set": st,
            "proto": proto, "best": best, "score": score, "margin": margin, "known": known, "std": std, "white": white}


class Helpers(unittest.TestCase):
    def test_category_follows_the_phase_and_the_role(self):
        self.assertEqual(rb.category("opening", None), S)
        self.assertEqual(rb.category("stable", None), S)
        self.assertEqual(rb.category("animation_early", "chosen"), E1)
        self.assertEqual(rb.category("animation_early", "other"), E2)
        self.assertEqual(rb.category("animation_late", "chosen"), L1)
        self.assertEqual(rb.category("animation_late", "other"), L2)
        self.assertEqual(rb.category("dark", "other"), D)
        self.assertEqual(rb.category("closing", "chosen"), D)
        self.assertEqual(rb.category("next_set_fade", None), F)

    def test_band_stats_tell_a_blank_band_from_a_drawn_one(self):
        flat = np.full((40, 220), 20, np.uint8)
        drawn = np.random.RandomState(1).randint(0, 255, (40, 220), dtype=np.uint8)
        self.assertEqual(rb.band_stats(flat), (0.0, 0.0))
        std, white = rb.band_stats(drawn)
        self.assertGreater(std, 50)
        self.assertTrue(0.05 < white < 0.2)

    def test_describe_and_fmt(self):
        self.assertIsNone(rb.describe([]))
        self.assertEqual(rb.describe([3.0, 1.0, 2.0]), (3, 1.0, 2.0, 3.0))
        self.assertEqual(rb.describe([1.0, 2.0, 3.0, 4.0]), (4, 1.0, 2.5, 4.0))
        self.assertEqual(rb.fmt(None), "-")
        self.assertEqual(rb.fmt((3, 1.0, 2.0, 3.0), 1), "1.0 / 2.0 / 3.0")

    def test_offset_bins(self):
        self.assertEqual(rb.offset_bin(0.0), (0.0, 0.1))
        self.assertEqual(rb.offset_bin(-0.05), (-0.10, 0.0))
        self.assertEqual(rb.offset_bin(0.85), (0.8, 0.9))
        self.assertIsNone(rb.offset_bin(1.5))
        self.assertIsNone(rb.offset_bin(-0.5))


class Analyses(unittest.TestCase):
    def reads(self):
        return [read(), read(score=0.8, margin=0.3, std=60.0),
                read(cat=D, best="b", score=0.84, margin=0.5, std=1.0, offset=0.52, role="other"),           # a confident wrong read on a blank panel
                read(cat=L1, best="c", score=0.2, margin=0.05, std=80.0, offset=0.25, role="chosen"),
                read(cat=L1, best="a", score=0.9, margin=0.4, std=80.0, offset=0.25, role="chosen"),
                read(cat=F, best="b", score=0.3, margin=0.02, std=70.0, offset=0.65)]

    def test_settled_reference_uses_only_right_settled_reads_of_known_cards(self):
        ref = rb.settled_reference(self.reads(), "P1")
        self.assertEqual((ref["n"], ref["min_score"], ref["min_margin"]), (2, 0.8, 0.3))
        self.assertIsNone(rb.settled_reference([read(proto="P2")], "P1"))
        wrong_settled = self.reads() + [read(best="b", score=0.1, margin=0.0)]                       # a wrong settled read is not a reference
        self.assertEqual(rb.settled_reference(wrong_settled, "P1")["min_score"], 0.8)

    def test_taxonomy_counts_right_and_wrong_per_category(self):
        text = rb.taxonomy(self.reads(), "P1")
        row = [l for l in text.splitlines() if l.startswith("| late animation, chosen card")][0]
        self.assertIn("| 2 | 1 | 1 |", row)
        self.assertIn("a read as c (1)", row)
        self.assertNotIn("early animation", text)                                     # categories without reads are omitted

    def test_the_overlap_shows_a_wrong_read_that_looks_as_good_as_a_settled_one(self):
        ref, tbl, worst = rb.confidence_overlap(self.reads(), "P1")
        self.assertEqual(ref["min_score"], 0.8)
        dark = [l for l in tbl.splitlines() if l.startswith("| dark panel")][0]
        self.assertIn("| 1 | 1 | 0 | 1 |", dark)                  # one wrong read: above the lowest settled score and margin, below the settled median (0.9)
        self.assertEqual(worst[0]["score"], 0.84)

    def test_joint_overlap_needs_the_measures_together(self):
        (s_min, c_min, m_min), tbl = rb.joint_overlap(self.reads(), "P1")
        self.assertEqual((s_min, c_min, m_min), (0.8, 60.0, 0.3))
        cells = [c.strip() for c in tbl.splitlines()[2].strip("|").split("|")]
        self.assertEqual(cells, ["3", "1", "2", "1", "0", "1", "0", "0"])           # the blank panel passes score and margin, not contrast

    def test_contrast_table_bins_reads(self):
        text = rb.contrast_table(self.reads(), "P1")
        self.assertIn("| 0 to 15 | 1 | 1 | 100% |", text)

    def test_time_profile_counts_by_role_and_offset(self):
        text = rb.time_profile(self.reads(), "P1")
        row = [l for l in text.splitlines() if l.startswith("| +0.2 to +0.3 s")][0]
        self.assertIn("| 1/2 | 0.55 |", row)                                            # chosen: one right of two reads, mean score 0.55
        fade = [l for l in text.splitlines() if l.startswith("| +0.6 to +0.7 s")][0]
        self.assertIn("0/1", fade)

    def test_unknown_cards_are_tabulated_by_what_they_were_read_as(self):
        rs = [read(proto="P2", known=False, truth="z", best="a", score=0.4), read(proto="P2", known=False, truth="z", best="a", score=0.45),
              read(proto="P2", known=False, truth="z", best="b", score=0.8, cat=D)]
        text = rb.unknown_table(rs)
        self.assertIn("| z | 2 | 0.450 | a (2) | 1 | 0.800 |", text)
        known_too = rs + [read(proto="P2", known=True, truth="k", best="k", score=0.99)]
        self.assertNotIn("| k |", rb.unknown_table(known_too))                                  # a known card is not an unknown-card observation

    def test_position_tables_report_missing_combinations_and_position_effect(self):
        rs = [read(truth="a", slot=0, score=0.9), read(truth="a", slot=1, score=0.8), read(truth="b", slot=2, score=0.7)]
        grid, missing, eff = rb.position_tables(rs)
        self.assertEqual(missing, 3)                                                     # a lacks right; b lacks left and middle
        self.assertIn("no evidence", grid)
        self.assertIn("0.100", eff)

    def test_by_visit_table(self):
        rs = [read(visit="V1"), read(visit="V1", best="b"), read(visit="V1", cat=D, best="b")]
        text = rb.by_visit_table(rs)
        self.assertIn("| A V1 | a/b/c | 1/2 | 0/1 |", text)


class DigitAnalyses(unittest.TestCase):
    @staticmethod
    def window(digit):
        import cv2
        x0, y0, x1, y1 = rd.BALANCE_SEARCH
        w = np.full((y1 - y0, x1 - x0), 40, np.uint8)
        cv2.putText(w, str(digit), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, 230, 2, cv2.LINE_AA)
        return w

    def prep(self, visit, schedule):
        """schedule(t) -> the digit drawn at container time t; frames every 0.02 s across the visit."""
        refs = {str(d): [self.window(d)[rd.BALANCE_CORE[1] - rd.BALANCE_SEARCH[1]:rd.BALANCE_CORE[3] - rd.BALANCE_SEARCH[1],
                                        rd.BALANCE_CORE[0] - rd.BALANCE_SEARCH[0]:rd.BALANCE_CORE[2] - rd.BALANCE_SEARCH[0]]] for d in (0, 1, 2)}
        frames = []
        t = visit["open"][0]
        while t < visit["open"][1]:
            frames.append({"t": t, "visit": visit["id"], "title": 1.0, "window": self.window(schedule(t))})
            t += 0.02
        truth = {"recordings": {"A": {"visits": [visit]}}}
        return {"recs": {"A": frames}, "visits": {"A": {visit["id"]: visit}}, "digit_refs": refs}, truth

    def test_a_stale_zero_is_timed_from_the_opening(self):
        v = {"id": "V", "open": [10.0, 11.0], "set": ["a", "b", "c"], "balance": 1, "stale_open": True, "selections": []}
        prep, truth = self.prep(v, lambda t: 0 if t < 10.10 else 1)
        text = rb.stale_timeline(prep, truth)
        row = [l for l in text.splitlines() if "| A V |" in l][0]
        self.assertRegex(row, r"0 from 0\.00 then 1 from 0\.1[0-2]")
        self.assertIn("a visit that ended at zero", row)
        self.assertRegex(row, r"\| 0\.(09|10) \| 0\.1[0-2] \|$")

    def test_a_flicker_means_the_real_digit_is_not_yet_there_for_good(self):
        v = {"id": "V", "open": [10.0, 11.0], "set": ["a", "b", "c"], "balance": 1, "stale_open": True, "selections": []}
        prep, truth = self.prep(v, lambda t: 1 if 10.06 <= t < 10.10 else (0 if t < 10.30 else 1))   # 0, a brief 1, 0 again, then 1 for good
        row = [l for l in rb.stale_timeline(prep, truth).splitlines() if "| A V |" in l][0]
        self.assertRegex(row, r"\| 0\.(29|30|31) \| 0\.3[0-3] \|$")

    def test_a_first_opening_shows_no_stale_digit(self):
        v = {"id": "A1", "open": [10.0, 11.0], "set": ["a", "b", "c"], "balance": 1, "stale_open": False, "selections": []}
        prep, truth = self.prep(v, lambda t: 1)
        prep["visits"]["A"]["A1"] = v
        prep["recs"]["A"] = [dict(f, visit="A1") for f in prep["recs"]["A"]]
        row = [l for l in rb.stale_timeline(prep, truth).splitlines() if "| A A1 |" in l][0]
        self.assertIn("start of the match", row)
        self.assertIn("| none |", row)

    def test_an_unlabeled_visit_contributes_no_cross_fade_reads(self):
        v = {"id": "V", "open": [10.0, 12.0], "set": None, "balance": None, "stale_open": False,
             "selections": [{"t0": 11.0, "position": 0, "after_set": None}]}
        prep, truth = self.prep(v, lambda t: 1)
        t1, t2 = rb.crossfade_tables(prep)
        self.assertEqual(len(t1.splitlines()), 2)                                                 # header only
        self.assertEqual(len(t2.splitlines()), 2)

    def test_the_cross_fade_after_a_selection_is_profiled(self):
        v = {"id": "V", "open": [10.0, 12.0], "set": ["a", "b", "c"], "balance": 1, "stale_open": False,
             "selections": [{"t0": 11.0, "position": 0, "after_set": None}]}
        prep, truth = self.prep(v, lambda t: 1 if t < 11.20 else 0)
        t1, t2 = rb.crossfade_tables(prep)
        rows = {l.split("|")[1].strip(): [c.strip() for c in l.strip("|").split("|")] for l in t1.splitlines()[2:]}
        early = rows["+0.10 to +0.15 s"]
        late = rows["+0.25 to +0.30 s"]
        self.assertEqual((early[3], late[2]), ("0", "0"))                                # early reads are the old value, late reads the new
        self.assertGreater(int(early[2]), 0)
        self.assertGreater(int(late[3]), 0)


class NameReads(unittest.TestCase):
    def test_reads_cover_every_card_position_and_protocol_with_categories(self):
        pat = lambda seed: np.random.RandomState(seed).randint(0, 255, (40, 220), dtype=np.uint8)
        v = {"id": "V", "open": [10.0, 12.0], "set": ["a", "b", "c"], "balance": 1, "stale_open": False,
             "selections": [{"t0": 11.0, "position": 1, "after_set": None}]}
        frames = [{"t": t, "visit": "V", "title": 1.0, "bands": [pat(1), pat(2), pat(3)]} for t in (10.5, 11.1, 11.6)]
        refs = {"a": [pat(1)], "b": [pat(2)]}                                           # card c is unknown to this reader
        full = {"a": [pat(1)], "b": [pat(2)], "c": [pat(3)]}
        prep = {"recs": {"A": frames, "B": []}, "visits": {"A": {"V": v}}, "p1": full, "p2": {"A": full, "B": refs}}      # frames of A are read with B's reference
        reads = rb.build_name_reads(prep)
        self.assertEqual(len(reads), 3 * 3 * 2)
        self.assertEqual({x["proto"] for x in reads}, {"P1", "P2"})
        cats = {x["category"] for x in reads if x["t"] == 11.1}
        self.assertEqual(cats, {E1, E2})                                                  # 0.1 s after a selection: chosen and other cards
        self.assertEqual({x["category"] for x in reads if x["t"] == 11.6}, {D})
        self.assertEqual({x["category"] for x in reads if x["t"] == 10.5}, {S})
        unknown = [x for x in reads if x["proto"] == "P2" and not x["known"]]
        self.assertEqual({x["truth"] for x in unknown}, {"c"})
        self.assertTrue(all(x["best"] == x["truth"] for x in reads if x["proto"] == "P1"))


class Boundaries(unittest.TestCase):
    def test_not_in_the_runtime_and_no_threshold_or_input(self):
        runtime = (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8").lower()
        self.assertNotIn("arcana", runtime)
        text = (ROOT / "scripts" / "arcana_robustness_assessment.py").read_text(encoding="utf-8")
        for word in ("threshold =", "threshold=", "set_threshold", "tolerance", "pyautogui", "keyboard", "click(", "press(", "subprocess", "socket"):
            self.assertNotIn(word, text)

    def test_the_report_states_it_defines_no_rule(self):
        text = (ROOT / "scripts" / "arcana_robustness_assessment.py").read_text(encoding="utf-8")
        self.assertIn("not a rule", text)
        self.assertIn("NO threshold, gate or timing rule", text)

    def test_main_prints_usage_for_wrong_arguments(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(rb.main([]), 2)
        self.assertIn("Usage", out.getvalue())


if __name__ == "__main__":
    unittest.main()
