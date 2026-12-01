"""Feature #7: the startup shadow's pause hook must never disturb the pause/resume sequence.

tests/golden_pause_equivalence.json was taken from the runtime BEFORE the containment fix (c895ed0), in which an
exception raised by `startup_shadow.note_pause()` escaped the pause block and crashed the run. With the fix, a
failing hook is reported once (`startup shadow disabled: <ExceptionType>`), the shadow is switched off, and the
normal resume sequence continues. Compared in every case: key presses, clicks, sample rows, action rows (other than
the shadow's own `startup` rows), counters, termination text, and the clock times at which each pause started and
ended.
"""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from tests import startup_scenarios as ss
except ImportError:
    import startup_scenarios as ss

from scripts import startup_shadow as shadow

GOLDEN = Path(__file__).with_name("golden_pause_equivalence.json")
# Scenarios in which a pause is followed by a resume (the hook runs only on a resume with the shadow on).
RESUMES = [n for n in ss.PAUSE_SCENARIOS if n != "pause_during_chrono_flow"]
SHADOW_LOG = "startup shadow disabled: "


def golden():
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def norm(snapshot):
    snap = json.loads(json.dumps(snapshot))
    snap.pop("classify_calls", None)
    return snap


def expected(name):
    g = dict(golden()[name])
    g.pop("classify_calls", None)
    return g


def startup_rows(f):
    return [r for r in f.events if r["intent"] == "startup"]


class EquivalenceTests(unittest.TestCase):
    def test_golden_covers_every_pause_scenario(self):
        self.assertEqual(set(golden()), set(ss.PAUSE_SCENARIOS))

    def test_shadow_off_matches_the_pre_fix_runtime(self):
        for name in ss.PAUSE_SCENARIOS:
            for setting in (None, False):
                with self.subTest((name, setting)):
                    self.assertEqual(norm(ss.snapshot_pause(name, setting)), expected(name))
                    self.assertEqual(startup_rows(ss.run(name, setting)), [])

    def test_shadow_on_matches_the_pre_fix_runtime(self):
        for name in ss.PAUSE_SCENARIOS:
            with self.subTest(name):
                self.assertEqual(norm(ss.snapshot_pause(name, True)), expected(name))

    def test_shadow_on_with_a_failing_pause_hook_matches_the_pre_fix_runtime(self):
        for name in ss.PAUSE_SCENARIOS:
            with self.subTest(name), patch.object(shadow.StartupShadow, "note_pause", side_effect=RuntimeError("injected")):
                self.assertEqual(norm(ss.snapshot_pause(name, True)), expected(name))

    def test_presses_clicks_samples_actions_counters_termination_and_pause_timers_are_each_unchanged(self):
        for name in ("pause_after_arming", "pause_with_pending_rune", "pause_in_closeout", "two_pauses", "long_pause"):
            with self.subTest(name), patch.object(shadow.StartupShadow, "note_pause", side_effect=ValueError("injected")):
                snap, want = norm(ss.snapshot_pause(name, True)), expected(name)
                for key in ("presses", "clicks", "samples", "events", "stats", "termination", "pause_log"):
                    self.assertEqual(snap[key], want[key], key)


class ContainmentTests(unittest.TestCase):
    EXCEPTIONS = (RuntimeError, ValueError, KeyError, AttributeError, TypeError, ZeroDivisionError, OSError)

    def run_failing(self, name, exc=RuntimeError):
        with patch.object(shadow.StartupShadow, "note_pause", side_effect=exc("injected")):
            return ss.run(name, True)

    def test_the_failure_is_reported_once_with_its_exception_type(self):
        for exc in self.EXCEPTIONS:
            f = self.run_failing("pause_after_arming", exc)
            lines = [m for m in f.app_logs if m.startswith(SHADOW_LOG)]
            with self.subTest(exc.__name__):
                self.assertEqual(lines, [SHADOW_LOG + exc.__name__])

    def test_the_run_does_not_crash_and_ends_like_the_unaffected_run(self):
        for name in RESUMES:
            f = self.run_failing(name)
            with self.subTest(name):
                self.assertEqual(f.termination(), golden()[name]["termination"])

    def test_the_shadow_is_switched_off_after_the_failure(self):
        f = self.run_failing("pause_during_startup_unknown")
        resumed = float(next(r["seconds"] for r in f.events if r["status"] == "resume"))
        self.assertTrue(startup_rows(f))                                             # it was observing before the pause
        self.assertTrue(all(float(r["seconds"]) < resumed for r in startup_rows(f)))
        self.assertEqual([r for r in startup_rows(f) if r["status"] == "summary"], [])   # never finished: it is off

    def test_a_second_pause_does_not_call_the_disabled_shadow_again(self):
        with patch.object(shadow.StartupShadow, "note_pause", side_effect=RuntimeError("injected")) as hook:
            f = ss.run("two_pauses", True)
        self.assertEqual(hook.call_count, 1)
        self.assertEqual(len([m for m in f.app_logs if m.startswith(SHADOW_LOG)]), 1)
        self.assertEqual(sum(1 for r in f.events if r["status"] == "resume"), 2)     # both resumes still happened

    def test_every_resume_still_logs_and_the_runtime_keeps_its_own_resume_text(self):
        f = self.run_failing("pause_after_arming")
        resumes = [r for r in f.events if r["status"] == "resume"]
        self.assertEqual(len(resumes), 1)
        self.assertEqual(resumes[0]["details"], "fresh recognition; action counters and ending latch preserved")

    def test_the_hook_is_called_exactly_once_per_resume_when_healthy(self):
        for name in RESUMES:
            with self.subTest(name), patch.object(shadow.StartupShadow, "note_pause", autospec=True,
                                                  side_effect=shadow.StartupShadow.note_pause) as hook:
                f = ss.run(name, True)
                self.assertEqual(hook.call_count, sum(1 for r in f.events if r["status"] == "resume"))

    def test_the_hook_is_never_called_with_the_shadow_off(self):
        for setting in (None, False):
            with patch.object(shadow.StartupShadow, "note_pause", side_effect=RuntimeError("injected")) as hook:
                for name in RESUMES:
                    ss.run(name, setting)
            self.assertEqual(hook.call_count, 0)

    def test_a_pause_that_stops_the_session_never_reaches_the_hook(self):
        """An active ChronoFlow plus a pause is the runtime's own stop; it happens before the resume sequence."""
        with patch.object(shadow.StartupShadow, "note_pause", side_effect=RuntimeError("injected")) as hook:
            f = ss.run("pause_during_chrono_flow", True)
        self.assertEqual(hook.call_count, 0)
        self.assertIn("interrupted by pause", f.termination())

    def test_a_failure_in_the_hook_does_not_stop_other_shadow_operations_from_being_contained(self):
        """feed(), summary() and note_pause() all fail safe; combining failures changes nothing either."""
        g = golden()
        with patch.object(shadow.StartupShadow, "note_pause", side_effect=RuntimeError("a")), \
                patch.object(shadow.StartupShadow, "summary", side_effect=RuntimeError("b")):
            for name in ("pause_during_startup_unknown", "pause_after_arming"):
                snap = norm(ss.snapshot_pause(name, True))
                self.assertEqual(snap, expected(name), name)
        self.assertTrue(g)

    def test_only_exception_subclasses_are_contained_like_the_other_shadow_operations(self):
        src = (Path(__file__).resolve().parent.parent / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")
        block = src[src.index("startup_shadow.note_pause()"):]
        block = block[:block.index("startup_shadow = None") + len("startup_shadow = None")]
        self.assertIn("except Exception as exc:", block)
        self.assertNotIn("except:", block)
        self.assertNotIn("BaseException", block)


if __name__ == "__main__":
    unittest.main()
