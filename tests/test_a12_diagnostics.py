"""A12 diagnostics: observation-gap record, bounded trace retention, session timing summary. Offline; no game, no input.

What these tests pin:
  * the record is MEASURED values only and says the cause is not determined;
  * the watchdog still aborts at more than 2.5 s with the same outcome text, and the decisions (events, presses, clicks) are
    identical with the diagnostics working, failing, or absent;
  * the capped traces keep their first rows byte-for-byte, and later rows go to a bounded recent file;
  * a long simulated session stays bounded in memory and disk, and the overhead is small.
"""
import csv
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from bloodhunt.wave_state import Phase, Rune
from scripts import loop_timing
from scripts.arcana_observer import ArcanaObserver
from scripts.detector_trace import FIELDS, DetectorTrace
from scripts.diag_retention import RecentRows
from scripts.loop_timing import LoopTiming
from tests.test_detector_trace import BLOCKED, CLEAR, feed, read
from tests.test_stun_runtime_integration import ACTIVE, ARM, RuntimeFixture
from tests.test_storage_outcome_characterization import NEXT_MATCH, VERIFIED, WARNING


class LoopTimingTests(unittest.TestCase):
    def test_intervals_are_counted_and_a_restart_is_not_an_interval(self):
        t = LoopTiming()
        t.tick(0., None)                    # first tick
        t.tick(.5, 0.)                      # 0.5 s
        t.tick(1.1, .5)                     # 0.6 s
        t.tick(21., None)                   # after a routine: a restart, not an interval
        t.tick(21.5, 21.)
        self.assertEqual((t.ticks, t.intervals, t.restarts), (5, 3, 1))
        self.assertEqual(sum(t.histogram), 3)
        self.assertAlmostEqual(t.longest[0][0], .6)
        self.assertNotIn("20.0", t.summary_text())

    def test_gap_text_is_measured_only_and_names_no_cause(self):
        t = LoopTiming()
        t.tick(10., 9.5)
        t.work_done(10.2)
        t.waited(.3, 10.2, 10.5)
        text = t.gap_text(tick=13.6, last=10.)
        self.assertIn("measured gap 3.60s", text)
        self.assertIn("previous iteration work 0.20s", text)
        self.assertIn("asked 0.30s, took 0.30s", text)
        self.assertIn("unaccounted 3.10s", text)
        self.assertIn("the cause is not determined", text)
        for word in ("because", "caused by", "stall in", "antivirus", "disk"):
            self.assertNotIn(word, text)

    def test_a_missing_measurement_is_said_not_invented(self):
        t = LoopTiming()
        t.tick(10., 9.5)                    # the iteration left by another path: no work_done
        text = t.gap_text(tick=13.6, last=10.)
        self.assertIn("not measured", text)
        self.assertNotIn("unaccounted", text)

    def test_failures_switch_it_off_and_never_raise(self):
        t = LoopTiming()
        t.tick("not a number", None)
        t.tick(1., 0.)
        self.assertTrue(t.disabled)
        self.assertEqual(t.gap_text(5., 1.), "timing record unavailable")
        self.assertEqual(t.summary_text(), "loop timing: unavailable")

    def test_memory_stays_bounded_over_a_day_and_overhead_is_small(self):
        t = LoopTiming()
        now, last = 0., None
        started = time.perf_counter()
        for i in range(172_800):            # 24 h at 2 Hz
            now += .5 + (3. if i % 40_000 == 7 else 0.)
            t.tick(now, last, now)
            t.work_done(now + .1)
            t.waited(.4, now + .1, now + .5)
            last = now
        per_tick = (time.perf_counter() - started) / 172_800
        self.assertLessEqual(len(t.longest), loop_timing.TOP)
        self.assertEqual(sum(t.histogram), t.intervals)
        self.assertGreaterEqual(t.longest[0][0], 3.4)
        self.assertLess(per_tick, 5e-5, f"{per_tick * 1e6:.1f} microseconds per tick")


class RuntimeRecordTests(unittest.TestCase):
    FRAMES = ARM + [ACTIVE] * 6

    def test_a_stall_still_aborts_and_the_record_is_in_the_log(self):
        f = RuntimeFixture(self.FRAMES, trace=False, stall={1: 3.}).run()
        self.assertEqual(f.termination(), "ABORTED: observation gap.")
        lines = [x for x in f.app_logs if str(x).startswith("gap_diagnostic")]
        self.assertEqual(len(lines), 1)
        self.assertIn("measured gap 3.", lines[0])
        self.assertIn("the cause is not determined", lines[0])

    def test_the_threshold_is_unchanged(self):
        for stall, aborts in ((2.49, False), (2.51, True)):
            f = RuntimeFixture(self.FRAMES, trace=False, stall={1: stall}).run()
            self.assertEqual(f.termination() == "ABORTED: observation gap.", aborts, stall)

    def test_a_clean_run_writes_a_timing_summary(self):
        f = RuntimeFixture(self.FRAMES, trace=False).run()
        lines = [x for x in f.app_logs if str(x).startswith("timing_summary")]
        self.assertEqual(len(lines), 1)
        self.assertIn("ticks=", lines[0])
        self.assertFalse([x for x in f.app_logs if str(x).startswith("gap_diagnostic")])

    def test_the_action_log_has_no_new_rows(self):
        f = RuntimeFixture(self.FRAMES, trace=False, stall={1: 3.}).run()
        statuses = {r["status"] for r in f.events}
        self.assertFalse(statuses & {"gap_diagnostic", "timing_summary"})

    def snapshot(self, f):
        return (f.events, f.presses, f.clicks, f.termination())

    def test_decisions_are_identical_when_the_diagnostics_fail_or_are_absent(self):
        scenarios = [dict(frames=self.FRAMES), dict(frames=self.FRAMES, stall={1: 3.}),
                     dict(frames=VERIFIED + [WARNING] * 2 + [NEXT_MATCH] * 3, storage=True, routine_seconds=20.)]

        class Broken(LoopTiming):
            def _tick(self, *a):
                raise RuntimeError("diagnostic failure")

            def _set(self, *a):
                raise RuntimeError("diagnostic failure")

        for kwargs in scenarios:
            with self.subTest(kwargs=sorted(kwargs)):
                normal = RuntimeFixture(trace=False, **kwargs).run()
                with patch.object(loop_timing, "LoopTiming", Broken):
                    broken = RuntimeFixture(trace=False, **kwargs).run()
                with patch.object(loop_timing, "LoopTiming", side_effect=RuntimeError("cannot construct")):
                    absent = RuntimeFixture(trace=False, **kwargs).run()
                self.assertEqual(self.snapshot(broken), self.snapshot(normal))
                self.assertEqual(self.snapshot(absent), self.snapshot(normal))


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)

    def run_trace(self, name, **kw):
        path = self.root / name / "detector_trace.csv"
        path.parent.mkdir()
        t = DetectorTrace(path, pre_rows=5, post_rows=20, unknown_run=3, **kw)
        now = 0.
        for incident in range(12):
            now = feed(t, Phase.COMBAT, Rune.ACTIVE, 30, start=now, match=incident + 1)
            now = feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 25, start=now, match=incident + 1)
        t.close()
        return path, t

    def test_the_first_rows_are_identical_to_the_uncapped_behaviour(self):
        capped_with_ring, _ = self.run_trace("a", max_rows=60, recent_rows=40)
        capped_without, _ = self.run_trace("b", max_rows=60, recent_rows=0)       # the A11 behaviour: drop past the cap
        self.assertEqual(capped_with_ring.read_bytes(), capped_without.read_bytes())

    def test_rows_past_the_cap_go_to_a_bounded_recent_file_with_the_last_incident(self):
        path, t = self.run_trace("c", max_rows=60, recent_rows=40)
        recent = path.with_name("detector_trace_recent.csv")
        self.assertEqual(len(read(path)), 60)
        rows = read(recent)
        self.assertEqual(len(rows), 40)
        self.assertEqual(rows[-1]["match"], "12")                       # the last incident is kept
        self.assertEqual(list(rows[0].keys()), list(FIELDS))             # same columns: readable the same way
        self.assertGreater(t.recent.dropped, 0)
        self.assertIn("cap reached", t.retention_text())
        self.assertFalse(list(path.parent.glob("*.tmp")))

    def test_no_recent_file_when_the_cap_is_not_reached(self):
        path, t = self.run_trace("d", max_rows=10_000, recent_rows=40)
        self.assertFalse(path.with_name("detector_trace_recent.csv").exists())
        self.assertIn("cap not reached", t.retention_text())

    def test_a_failing_recent_file_never_disturbs_the_head_file_or_the_caller(self):
        errors = []
        path = self.root / "e" / "detector_trace.csv"
        path.parent.mkdir()
        (path.parent / "detector_trace_recent.csv").mkdir()           # cannot be replaced by a file
        t = DetectorTrace(path, pre_rows=5, post_rows=20, unknown_run=3, max_rows=60, recent_rows=40, on_error=errors.append)
        now = 0.
        for incident in range(12):
            now = feed(t, Phase.COMBAT, Rune.ACTIVE, 30, start=now, match=incident + 1)
            now = feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 25, start=now, match=incident + 1)
        t.close()
        self.assertEqual(len(read(path)), 60)
        self.assertEqual(len(errors), 1)
        self.assertTrue(t.recent.disabled)
        self.assertFalse(t.disabled)

    def test_the_arcana_trace_keeps_its_head_and_a_recent_ring(self):
        path = self.root / "arcana_trace.csv"
        obs = ArcanaObserver(path, max_rows=5, recent_rows=4)
        for i in range(30):
            obs._write(float(i), "visit_close" if i % 3 == 2 else "visit_sample", detail=str(i))
        obs.close()
        head, recent = read(path), read(path.with_name("arcana_trace_recent.csv"))
        self.assertEqual([r["detail"] for r in head], ["0", "1", "2", "3", "4"])
        self.assertEqual([r["detail"] for r in recent], ["26", "27", "28", "29"])
        self.assertIn("21 older rows dropped", obs.retention_text())

    def test_a_simulated_day_stays_bounded_and_the_ring_is_cheap(self):
        path = self.root / "day" / "detector_trace.csv"
        path.parent.mkdir()
        t = DetectorTrace(path)                                         # the real defaults: 2,000 head rows, 1,500 recent
        now, frames = 0., 0
        started = time.perf_counter()
        for incident in range(288):                                     # one every five minutes for 24 hours
            now = feed(t, Phase.COMBAT, Rune.ACTIVE, 270, start=now, match=incident + 1)
            now = feed(t, Phase.UNKNOWN, Rune.UNKNOWN, 30, start=now, match=incident + 1)
            frames += 300
        t.close()
        per_frame = (time.perf_counter() - started) / frames
        self.assertEqual(len(read(path)), 2000)
        recent = read(path.with_name("detector_trace_recent.csv"))
        self.assertLessEqual(len(recent), 1500)
        self.assertEqual(recent[-1]["match"], "288")
        self.assertLess(path.stat().st_size + path.with_name("detector_trace_recent.csv").stat().st_size, 3_000_000)
        self.assertLess(per_frame, 5e-4, f"{per_frame * 1e6:.0f} microseconds per frame")

    def test_the_recent_ring_unit(self):
        path = self.root / "ring.csv"
        ring = RecentRows(path, ("a", "b"), 3)
        for i in range(10):
            ring.add((i, "x"))
        ring.flush()
        with path.open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows, [["a", "b"], ["7", "x"], ["8", "x"], ["9", "x"]])
        self.assertEqual(ring.dropped, 7)


if __name__ == "__main__":
    unittest.main()
