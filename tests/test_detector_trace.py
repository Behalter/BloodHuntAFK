"""Detector trace unit tests (BUG-002 diagnostics). Offline; no game, no input."""
import csv
import itertools
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from bloodhunt.wave_state import Phase, Rune
from scripts import analyze_video, detector_trace
from scripts.analyze_video import Detection, F_GLYPH, classify_rune, detect, rune_detail
from scripts.detector_trace import FIELDS, DetectorTrace, replay_phase
from scripts.lifecycle_timeline import combine
from scripts.post_match_detector import ScreenObservation
from scripts.stun_recovery import classify_scores

CLEAR = classify_scores(.2, .2, .99)
BLOCKED = classify_scores(.33, .92, 0.)


def feed(trace, phase, rune, n=1, ability=CLEAR, start=0., match=1, screen="unknown"):
    """Record n identical frames; returns the next timestamp."""
    t = start
    for _ in range(n):
        d = Detection(phase, rune, 0, 0, 0)
        row = combine(t, d.phase.value, d.rune.value, screen)
        trace.record(t, match, d, ScreenObservation(screen, ()), row, ability)
        t += .5
    return t


def read(path):
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class TraceBoundsTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "detector_trace.csv"

    def trace(self, **kw):
        t = DetectorTrace(self.path, **kw)
        self.addCleanup(t.close)
        return t

    def test_clean_run_creates_no_file_and_ring_is_bounded(self):
        t = self.trace(pre_rows=10)
        feed(t, Phase.COMBAT, Rune.ACTIVE, 500)
        self.assertFalse(self.path.exists())
        self.assertEqual(len(t.ring), 10)

    def test_unknown_run_writes_preroll_and_tags_trigger_frame(self):
        t = self.trace(pre_rows=10, unknown_run=4)
        now = feed(t, Phase.COMBAT, Rune.ACTIVE, 30)
        feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 6, start=now)
        rows = read(self.path)
        self.assertEqual(list(rows[0].keys()), list(FIELDS))
        tagged = [i for i, r in enumerate(rows) if r["trigger"]]
        self.assertEqual(len(tagged), 1)
        self.assertEqual(rows[tagged[0]]["trigger"], "unknown_run")
        self.assertEqual(rows[tagged[0]]["label_screen"], "unknown")
        # pre-roll: ring held 10 rows when the 4th unknown frame arrived
        self.assertEqual(tagged[0], 9)
        self.assertEqual(rows[0]["label_screen"], "combat")
        self.assertEqual(len(rows), 12)  # 10 ring rows + 2 later unknown frames

    def test_one_trigger_per_unknown_stretch(self):
        t = self.trace(unknown_run=3)
        now = feed(t, Phase.COMBAT, Rune.ACTIVE, 5)
        now = feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 50, start=now)
        self.assertEqual(sum(1 for r in read(self.path) if r["trigger"]), 1)

    def test_window_ends_after_calm_rows_and_stops_growing(self):
        t = self.trace(pre_rows=5, unknown_run=3, calm_rows=10)
        now = feed(t, Phase.COMBAT, Rune.ACTIVE, 8)
        now = feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 3, start=now)
        now = feed(t, Phase.COMBAT, Rune.ACTIVE, 10, start=now)
        size = len(read(self.path))
        feed(t, Phase.COMBAT, Rune.ACTIVE, 100, start=now)
        self.assertEqual(len(read(self.path)), size)

    def test_blocked_ability_keeps_window_open(self):
        t = self.trace(pre_rows=5, unknown_run=3, calm_rows=10)
        now = feed(t, Phase.COMBAT, Rune.ACTIVE, 8)
        now = feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 3, start=now)
        now = feed(t, Phase.COMBAT, Rune.COOLDOWN, 30, ability=BLOCKED, start=now)
        self.assertEqual(sum(1 for r in read(self.path) if r["ab_state"] == "blocked"), 30)

    def test_post_window_cap(self):
        t = self.trace(pre_rows=5, post_rows=50, unknown_run=3, max_rows=10_000)
        now = feed(t, Phase.COMBAT, Rune.ACTIVE, 8)
        feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 1000, start=now)
        self.assertLessEqual(len(read(self.path)), 5 + 50 + 1)

    def test_row_cap(self):
        t = self.trace(pre_rows=5, post_rows=500, unknown_run=3, max_rows=30)
        now = feed(t, Phase.COMBAT, Rune.ACTIVE, 8)
        feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 200, start=now)
        self.assertEqual(len(read(self.path)), 30)
        self.assertEqual(t.rows_written, 30)

    def test_bounds_must_be_positive(self):
        with self.assertRaises(ValueError):
            DetectorTrace(self.path, max_rows=0)


class TraceNoteTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "detector_trace.csv"

    def test_stun_detected_note_flushes_preroll(self):
        t = DetectorTrace(self.path, pre_rows=6)
        self.addCleanup(t.close)
        feed(t, Phase.COMBAT, Rune.ACTIVE, 20)
        t.note("stun_detected", 10.)
        rows = read(self.path)
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[-1]["trigger"], "stun_detected")

    def test_quiet_terminations_do_not_trigger(self):
        t = DetectorTrace(self.path)
        self.addCleanup(t.close)
        feed(t, Phase.COMBAT, Rune.ACTIVE, 10)
        for details in ("STOPPED: MAX_HOURS reached.", "ABORTED: operator stop."):
            t.note("terminated", 5., details)
        t.note("action_ack", 5., "")
        self.assertFalse(self.path.exists())

    def test_other_terminations_trigger(self):
        t = DetectorTrace(self.path)
        self.addCleanup(t.close)
        feed(t, Phase.COMBAT, Rune.ACTIVE, 10)
        t.note("terminated", 5., "STOPPED: closeout timeout; no further input.")
        self.assertEqual(read(self.path)[-1]["trigger"], "terminated")


class TraceIsolationTests(unittest.TestCase):
    def test_unwritable_path_disables_trace_without_raising(self):
        errors = []
        t = DetectorTrace(Path("Z:/no/such/dir/detector_trace.csv"), unknown_run=2,
                          on_error=errors.append)
        now = feed(t, Phase.COMBAT, Rune.ACTIVE, 5)
        feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 10, start=now)
        self.assertTrue(t.disabled)
        self.assertEqual(len(errors), 1)
        feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 10)  # still silent
        t.note("stun_detected", 1.)
        self.assertEqual(len(errors), 1)

    def test_existing_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "detector_trace.csv"
            path.write_text("keep", encoding="utf-8")
            t = DetectorTrace(path, unknown_run=2)
            now = feed(t, Phase.COMBAT, Rune.ACTIVE, 3)
            feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 5, start=now)
            self.assertTrue(t.disabled)
            self.assertEqual(path.read_text(encoding="utf-8"), "keep")

    def test_malformed_input_disables_instead_of_raising(self):
        t = DetectorTrace(Path("unused.csv"))
        t.record(0., 1, object(), object(), object(), None)
        self.assertTrue(t.disabled)


class TraceContentTests(unittest.TestCase):
    def test_image_probe_and_coverages_recorded(self):
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        x0, y0, x1, y1 = F_GLYPH
        frame[y0 + 12:y1 - 12, x0 + 15:x1 - 15] = (230, 230, 230)
        mask = np.zeros((y1 - y0, x1 - x0), dtype=np.bool_)
        mask[12:-12, 15:-15] = True
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "t.csv"
            t = DetectorTrace(path)
            d_ = Detection(Phase.UNKNOWN, Rune.UNKNOWN, .1, .2, .3, .4, .5, 7, .6)
            row = combine(1., "unknown", "unknown", "unknown")
            t.record(1., 1, d_, ScreenObservation("unknown", ("a", "b")), row, BLOCKED,
                     image=frame, f_glyph=mask, recovery="stun", closeout=False, pending="activate")
            t.note("stun_detected", 1.)
            r = read(path)[0]
            t.close()
            self.assertEqual(r["rune_probe"], "ready")      # visible even though phase masked it
            self.assertEqual(r["raw_rune_masked"], "unknown")
            self.assertEqual(float(r["cov_white"]), 1.0)
            self.assertEqual(r["post_markers"], "a;b")
            self.assertEqual((r["ab_state"], r["recovery"], r["pending"]), ("blocked", "stun", "activate"))
            self.assertEqual(r["boss_bar_run"], "7")
            self.assertEqual(r["route_banner"], "0")

    def test_missing_ability_and_nan_are_blank(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "t.csv"
            t = DetectorTrace(path)
            d_ = Detection(Phase.UNKNOWN, Rune.UNKNOWN, float("nan"), 0, 0)
            t.record(1., 1, d_, ScreenObservation("unknown", ()),
                     combine(1., "unknown", "unknown", "unknown"), None)
            t.note("hud_suspended", 1.)
            r = read(path)[0]
            t.close()
            self.assertEqual((r["incoming"], r["ab_state"], r["ab_label"], r["cov_red"]), ("", "", "", ""))


class RuneDetailEquivalenceTests(unittest.TestCase):
    COLORS = [(230, 230, 230), (20, 190, 230), (25, 48, 112), (32, 32, 32), (0, 0, 0),
              (140, 140, 140), (60, 60, 200), (230, 200, 120)]

    def test_rune_matches_classify_rune_for_every_input(self):
        x0, y0, x1, y1 = F_GLYPH
        mask = np.zeros((y1 - y0, x1 - x0), dtype=np.bool_)
        mask[12:-12, 15:-15] = True
        for color in self.COLORS:
            frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
            frame[y0 + 12:y1 - 12, x0 + 15:x1 - 15] = color
            for part in (1.0, .85, .75, .5):          # partial occlusion of the icon
                f = frame.copy()
                cut = int((x1 - x0 - 30) * part)
                f[y0 + 12:y1 - 12, x0 + 15 + cut:x1 - 15] = 0
                with self.subTest(color=color, part=part):
                    self.assertIs(rune_detail(f, mask)[0], classify_rune(f, mask))

    def test_sparse_reference_is_unknown_with_no_coverage(self):
        mask = np.zeros((F_GLYPH[3] - F_GLYPH[1], F_GLYPH[2] - F_GLYPH[0]), dtype=np.bool_)
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        self.assertEqual(rune_detail(frame, mask), (Rune.UNKNOWN, None))
        self.assertIs(classify_rune(frame, mask), Rune.UNKNOWN)


class ReadOnlyTests(unittest.TestCase):
    """The extra F-icon classification must observe only: no input is mutated."""

    def make(self):
        frame = np.random.default_rng(7).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
        x0, y0, x1, y1 = F_GLYPH
        mask = np.zeros((y1 - y0, x1 - x0), dtype=np.bool_)
        mask[12:-12, 15:-15] = True
        return frame, mask

    def test_rune_detail_does_not_modify_frame_or_mask(self):
        frame, mask = self.make()
        before_f, before_m = frame.tobytes(), mask.tobytes()
        rune_detail(frame, mask)
        self.assertEqual(frame.tobytes(), before_f)
        self.assertEqual(mask.tobytes(), before_m)

    def test_record_does_not_modify_frame_or_detection_inputs(self):
        frame, mask = self.make()
        before_f, before_m = frame.tobytes(), mask.tobytes()
        with tempfile.TemporaryDirectory() as d:
            t = DetectorTrace(Path(d) / "t.csv")
            self.addCleanup(t.close)
            det = Detection(Phase.COMBAT, Rune.READY, .1, .2, .3, .4, .5, 6, .7)
            obs = ScreenObservation("unknown", ("m",))
            row = combine(1., "combat", "ready", "unknown")
            t.record(1., 1, det, obs, row, CLEAR, image=frame, f_glyph=mask)
            t.note("stun_detected", 1.)
            t.close()
            self.assertEqual((det.incoming_score, det.phase), (.1, Phase.COMBAT))
        self.assertEqual(frame.tobytes(), before_f)
        self.assertEqual(mask.tobytes(), before_m)

    def test_trace_returns_nothing_a_caller_could_act_on(self):
        frame, mask = self.make()
        with tempfile.TemporaryDirectory() as d:
            t = DetectorTrace(Path(d) / "t.csv")
            self.addCleanup(t.close)
            det = Detection(Phase.UNKNOWN, Rune.UNKNOWN, 0, 0, 0)
            row = combine(1., "unknown", "unknown", "unknown")
            self.assertIsNone(t.record(1., 1, det, ScreenObservation("unknown", ()), row, None,
                                       image=frame, f_glyph=mask))
            self.assertIsNone(t.note("stun_detected", 1.))
            t.close()


class ReplayPhaseTests(unittest.TestCase):
    """The trace's logged scores must reproduce detect()'s phase at every threshold edge."""

    def test_replay_matches_detect_at_threshold_boundaries(self):
        names = ("incoming", "combat", "victory", "boss_objective", "ending", "phase_header")
        cal = type("Cal", (), {n: object() for n in names})()
        cal.f_glyph = np.ones((2, 2), dtype=np.bool_)
        edges = {"incoming": (.77, .78), "combat": (.85, .86), "victory": (.89, .90),
                 "boss_objective": (.89, .90), "ending": (.89, .90), "phase_header": (.87, .88)}
        checked = 0
        for values in itertools.product(*(edges[n] for n in names)):
            scores = dict(zip(names, values))
            by_template = {id(getattr(cal, n)): scores[n] for n in names}
            for bar, rune in itertools.product((179, 180), (Rune.UNKNOWN, Rune.READY)):
                with patch.object(analyze_video, "match_score",
                                  lambda frame, template, search: by_template[id(template)]), \
                     patch.object(analyze_video, "boss_health_bar_run", lambda frame: bar), \
                     patch.object(analyze_video, "classify_rune", lambda frame, mask: rune):
                    d = detect(None, cal)
                replayed = replay_phase(d.incoming_score, d.combat_score, d.phase_header_score,
                                        d.boss_objective_score, d.boss_bar_run, d.ending_score,
                                        d.victory_score, rune is not Rune.UNKNOWN)
                self.assertEqual(replayed, d.phase.value, (scores, bar, rune))
                checked += 1
        self.assertEqual(checked, 2 ** 6 * 4)


if __name__ == "__main__":
    unittest.main()
