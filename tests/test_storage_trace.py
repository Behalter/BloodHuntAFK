"""BUG-004 Phase 2: the storage routine observer is read-only. Offline; no game, no input."""
import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

import numpy as np

from bloodhunt import routines
from scripts import storage_trace
from scripts.storage_trace import FIELDS, StorageObserver, first_divergence

GRAB_COST = 0.03     # a real capture takes time; the fake clock charges for it


class Clock:
    now = 0.

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


STEPS = [
    {"name": "Prepare", "click": [10, 10], "wait": 1.0},
    {"name": "Forge tab", "click": [20, 10], "wait": 0.5},
    {"name": "Filter", "click": [30, 10], "wait": 0.5},
    {"name": "Rating box", "click": [40, 10], "wait": 0.3},
    {"name": "Type rating", "type": "{SMELT_RATING}", "wait": 0.3},
    {"name": "Select all", "click": [50, 10], "wait": 0.5},
    {"name": "Smelt", "click": [60, 10], "wait": 3.0},
    {"name": "Dismiss rewards", "key": "space", "wait": 0.5},
    {"name": "Start", "click": [70, 10], "wait": 0},
]


class World:
    """A fake game: each click that 'lands' changes the whole picture; dead steps change nothing."""

    def __init__(self, dead=(), guard_fails_after=None, grab_raises=False):
        self.clock = Clock()
        self.state = 0
        self.events = []
        self.dead = set(dead)
        self.guard_calls = 0
        self.guard_fails_after = guard_fails_after
        self.grab_raises = grab_raises
        self.grabs = 0
        self.screen = NS(size=(1920, 1080), to_screen=lambda p: tuple(p), grab=self.grab)

    def frame(self):
        return np.full((1080, 1920, 3), (self.state * 40) % 251, dtype=np.uint8)

    def grab(self):
        self.grabs += 1
        if self.grab_raises:
            raise RuntimeError("capture failed")
        self.clock.now += GRAB_COST
        return self.frame()

    def guard(self):
        self.guard_calls += 1
        return self.guard_fails_after is None or self.guard_calls <= self.guard_fails_after

    def landed(self, label):
        if label not in self.dead:
            self.state += 1

    def run(self, observer=None, steps=STEPS):
        w = self
        names = {tuple(s["click"]): s["name"] for s in steps if "click" in s}
        inputs = NS(
            click=lambda x, y: (w.events.append((round(w.clock.now, 3), "click", x, y)),
                                w.landed(names[(x, y)])),
            press=lambda key: (w.events.append((round(w.clock.now, 3), "press", key)), w.landed(key)),
            key_for=lambda ch: ch)
        with patch.object(routines, "time", w.clock), patch.object(routines, "inputs", inputs), \
                patch.object(routines, "winapi", NS(mouse_down=lambda: False)), \
                patch.object(routines, "log", lambda *_: None), \
                patch.object(routines, "check_typing", lambda *_: None), \
                patch.object(routines, "typed", lambda text: "5600"):
            kwargs = {} if observer is None else {"observer": observer}
            result = routines.run_guarded("storage_full", steps, w.screen, w.guard, **kwargs)
        return result


def observer(path, world, **kw):
    return StorageObserver(path, clock=world.clock.monotonic, **kw)


def read(path):
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class ReadOnlyEquivalenceTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "storage_trace.csv"

    def test_inputs_timing_and_result_identical_with_and_without_observer(self):
        plain = World()
        r1 = plain.run()
        watched = World()
        obs = observer(self.path, watched)
        self.addCleanup(obs.close)
        r2 = watched.run(obs)
        self.assertEqual((r1, r2), (True, True))
        self.assertEqual(watched.events, plain.events)       # every input at the same fake time
        self.assertEqual(watched.guard_calls >= plain.guard_calls, True)
        self.assertEqual(plain.grabs, 0)
        self.assertEqual(watched.grabs, len(STEPS))           # exactly one look per step

    def test_guard_failure_gives_same_result_and_inputs_and_records_incomplete(self):
        for after in (1, 5, 12, 25):
            with self.subTest(after=after):
                plain = World(guard_fails_after=after)
                r1 = plain.run()
                watched = World(guard_fails_after=after)
                path = Path(self.dir.name) / f"g{after}.csv"
                obs = observer(path, watched)
                self.addCleanup(obs.close)
                r2 = watched.run(obs)
                self.assertEqual(r1, r2)
                self.assertEqual(watched.events, plain.events[:len(watched.events)])
                self.assertEqual(len(watched.events), len(plain.events))
                if path.exists():
                    summary = [r for r in read(path) if r["step"] == "summary"][-1]
                    self.assertIn("completed=False", summary["note"])

    def test_observer_errors_cannot_change_the_routine(self):
        plain = World()
        r1 = plain.run()
        broken = World(grab_raises=True)
        errors = []
        obs = observer(self.path, broken, on_error=errors.append)
        self.addCleanup(obs.close)
        r2 = broken.run(obs)
        self.assertEqual((r1, r2), (True, True))
        self.assertEqual(broken.events, plain.events)
        self.assertTrue(obs.disabled)
        self.assertEqual(len(errors), 1)
        self.assertEqual(broken.grabs, 1)                     # switched off after the first failure

    def test_observer_that_raises_in_every_method_is_contained(self):
        class Bad:
            def begin(self, *a): raise RuntimeError("x")
            def after_step(self, *a): raise RuntimeError("x")
            def end(self, *a): raise RuntimeError("x")
        plain, bad = World(), World()
        self.assertEqual(bad.run(Bad()), plain.run())
        self.assertEqual(bad.events, plain.events)

    def test_no_observer_means_no_grab_and_no_file(self):
        w = World()
        w.run()
        self.assertEqual(w.grabs, 0)
        self.assertEqual(list(Path(self.dir.name).iterdir()), [])


class DivergenceRecordingTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "storage_trace.csv"

    def trace(self, **world_kw):
        w = World(**world_kw)
        obs = observer(self.path, w)
        self.addCleanup(obs.close)
        w.run(obs)
        return read(self.path)

    def test_header_matches_schema_and_all_steps_recorded(self):
        rows = self.trace()
        self.assertEqual(list(rows[0].keys()), list(FIELDS))
        steps = [r for r in rows if r["step"] != "summary"]
        self.assertEqual([r["name"] for r in steps], [s["name"] for s in STEPS])
        self.assertEqual(rows[-1]["step"], "summary")
        self.assertIn("completed=True", rows[-1]["note"])
        self.assertIn("first_suspect_no_effect=", rows[-1]["note"])

    def test_working_sequence_flags_nothing(self):
        rows = self.trace()
        self.assertTrue(all(r["suspect_no_effect"] in ("", "0") for r in rows if r["step"] != "summary"))
        self.assertEqual(rows[-1]["note"].split("first_suspect_no_effect=")[1], "")

    def test_first_step_that_should_change_the_screen_but_does_not_is_recorded(self):
        rows = self.trace(dead={"Select all", "Smelt"})
        self.assertEqual(rows[-1]["note"].split("first_suspect_no_effect=")[1], "Select all")
        select = next(r for r in rows if r["name"] == "Select all")
        self.assertEqual((select["suspect_no_effect"], select["expected_change"]), ("1", "1"))
        self.assertLess(float(select["change"]), storage_trace.NO_EFFECT_BELOW)

    def test_steps_that_may_not_change_the_screen_are_never_flagged(self):
        rows = self.trace(dead={"Rating box", "Type rating", "Dismiss rewards"})
        for name in ("Rating box", "Type rating", "Dismiss rewards"):
            row = next(r for r in rows if r["name"] == name)
            self.assertEqual((row["expected_change"], row["suspect_no_effect"]), ("", ""))
        self.assertEqual(rows[-1]["note"].split("first_suspect_no_effect=")[1], "")

    def test_final_step_with_no_wait_is_still_looked_at(self):
        rows = self.trace()
        start = next(r for r in rows if r["name"] == "Start")
        self.assertEqual(start["kind"], "click")
        self.assertNotEqual(start["change"], "")

    def test_first_divergence_helper(self):
        self.assertEqual(first_divergence([{"name": "a", "suspect_no_effect": 0},
                                           {"name": "b", "suspect_no_effect": 1},
                                           {"name": "c", "suspect_no_effect": 1}]), "b")
        self.assertIsNone(first_divergence([{"name": "a", "suspect_no_effect": None}]))

    def test_only_numbers_and_labels_are_written(self):
        self.trace()
        text = self.path.read_text(encoding="utf-8")
        self.assertLess(len(text), 8000)       # a whole routine is a few KB, never image data


class BoundsTests(unittest.TestCase):
    def test_row_cap(self):
        with tempfile.TemporaryDirectory() as d:
            w = World()
            obs = observer(Path(d) / "t.csv", w, max_rows=4)
            w.run(obs)
            obs.close()
            self.assertEqual(len(read(Path(d) / "t.csv")), 4)

    def test_existing_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "t.csv"
            path.write_text("keep", encoding="utf-8")
            w = World()
            plain = World()
            self.assertEqual(w.run(observer(path, w)), plain.run())
            self.assertEqual(path.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
