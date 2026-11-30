"""Guarded boss-phase path wiring (BUG-002): default OFF equals the verified runtime.

Mocked integration testing on the development machine; not Windows acceptance. The cue itself is
replaced by a stand-in here (the mocked runtime's frames are not images); its real behavior is covered
by tests/test_boss_phase_runtime.py and, on real recordings, by docs/research/boss_phase_guard_experiment.py.
"""
import unittest
from dataclasses import replace
from unittest.mock import patch

try:
    from tests.test_stun_runtime_integration import (
        ACTIVE, ARM, BLOCK, CLEAR, END, READY, TRACE_SCENARIOS, RuntimeFixture, frame)
except ImportError:
    from test_stun_runtime_integration import (
        ACTIVE, ARM, BLOCK, CLEAR, END, READY, TRACE_SCENARIOS, RuntimeFixture, frame)

from bloodhunt import settings as default_settings
from bloodhunt.wave_state import Phase, Rune
from scripts import boss_phase_runtime as brt


class StandInCue:
    """Upgrades only frames flagged as boss frames, like the real cue on a boss panel."""
    built = []

    def __init__(self, on_error=None):
        self.upgrades = 0
        self.disabled = False
        StandInCue.built.append(self)

    def apply(self, d, screen, image, f_glyph):
        if getattr(image, "boss", False):
            self.upgrades += 1
            rune = getattr(image, "boss_rune", Rune.READY)
            return replace(d, phase=Phase.COMBAT, rune=rune), {"cue": .95, "panel": .4, "ring": 100., "applied": 1}
        return d, None


class MustNotBeBuilt:
    def __init__(self, *a, **k):
        raise AssertionError("the boss-phase cue must not even be constructed when the setting is off")


def boss(rune=Rune.READY, ability=CLEAR):
    f = frame(Phase.UNKNOWN, Rune.UNKNOWN, ability=ability)
    f.boss, f.boss_rune = True, rune
    return f


WEDGE = ARM + [BLOCK] + [boss(Rune.READY) for _ in range(4)] + [boss(Rune.ACTIVE) for _ in range(70)]


def run(frames, setting, cue=StandInCue, **kw):
    StandInCue.built = []
    with patch.object(brt, "BossPhaseCue", cue):
        return RuntimeFixture(frames, boss=setting, **kw).run()


class DefaultOffTests(unittest.TestCase):
    def test_the_shipped_default_is_off(self):
        self.assertIs(default_settings.WAVE_BOSS_PHASE, False)

    def test_absent_or_false_never_constructs_the_cue(self):
        for setting in (None, False):
            f = run(WEDGE, setting, cue=MustNotBeBuilt)
            self.assertEqual(f.count("boss_phase"), 0)
            self.assertNotIn("boss phase upgrades", f.status.stats)

    def test_absent_equals_false_on_every_scenario(self):
        for name, kwargs in TRACE_SCENARIOS.items():
            with self.subTest(scenario=name):
                a, b = run(kwargs["frames"], None, cue=MustNotBeBuilt), run(kwargs["frames"], False, cue=MustNotBeBuilt)
                self.assertEqual(a.events, b.events)
                self.assertEqual(a.samples, b.samples)
                self.assertEqual(a.presses, b.presses)

    def test_off_still_reproduces_the_recorded_wedge(self):
        f = run(WEDGE, False)
        self.assertIn("resume state not verified within 30 seconds", f.termination())   # the verified runtime's wedge


class EnabledTests(unittest.TestCase):
    def test_when_on_the_standard_runtime_is_untouched_on_frames_the_cue_does_not_claim(self):
        """Frames whose baseline phase is already known (or that the cue ignores) decide identically."""
        for name, kwargs in TRACE_SCENARIOS.items():
            with self.subTest(scenario=name):
                off = run(kwargs["frames"], False, **{k: v for k, v in kwargs.items() if k != "frames"})
                on = run(kwargs["frames"], True, **{k: v for k, v in kwargs.items() if k != "frames"})
                self.assertEqual(on.events, off.events)
                self.assertEqual(on.samples, off.samples)
                self.assertEqual(on.presses, off.presses)
                self.assertEqual(on.clicks, off.clicks)
                self.assertEqual(len(StandInCue.built), 1)

    def test_with_the_real_cue_and_non_image_frames_nothing_changes(self):
        """The mocked runtime's frames are not images: the real cue looks at nothing."""
        for name, kwargs in TRACE_SCENARIOS.items():
            with self.subTest(scenario=name):
                off = RuntimeFixture(kwargs["frames"], boss=False, **{k: v for k, v in kwargs.items() if k != "frames"}).run()
                on = RuntimeFixture(kwargs["frames"], boss=True, **{k: v for k, v in kwargs.items() if k != "frames"}).run()
                self.assertEqual(on.events, off.events)
                self.assertEqual(on.samples, off.samples)

    def test_on_recovers_from_the_boss_phase_stun_wedge(self):
        off = run(WEDGE, False)
        on = run(WEDGE, True)
        self.assertIn("resume state not verified", off.termination())
        self.assertEqual(on.count("stun_recovered"), 1)
        self.assertNotIn("resume state not verified", on.termination())
        self.assertEqual(on.count("boss_phase"), 1)                       # logged once per session
        self.assertGreater(on.status.stats["boss phase upgrades"], 1)

    def test_on_keeps_every_protective_behavior_during_the_boss_phase(self):
        """Focus loss, stop and pause behave as with the standard detector while the cue is active."""
        for kw, expect in ((dict(focus_after=8), "focus loss"), (dict(stop_after=8), "operator stop")):
            with self.subTest(kw=kw):
                f = run(WEDGE, True, **kw)
                self.assertIn(expect, f.termination())
        f = run(WEDGE, True, pause_after=8)
        self.assertGreaterEqual(f.count("paused"), 1)

    def test_a_results_screen_is_never_upgraded_to_combat(self):
        """The cue ignores frames the post-match classifier recognises (that is in the real cue; the stand-in
        mirrors it by only flagging boss frames), and ending evidence still wins."""
        f = run(ARM + [BLOCK] + [boss(Rune.READY) for _ in range(4)] + [END, END], True)
        self.assertEqual(f.count("input_disabled"), 1)


class TraceColumnTests(unittest.TestCase):
    def test_boss_scores_are_in_the_trace_when_on_and_blank_when_off(self):
        StandInCue.built = []
        with patch.object(brt, "BossPhaseCue", StandInCue):
            on = RuntimeFixture(WEDGE, boss=True, trace=True).run()
            off = RuntimeFixture(WEDGE, boss=False, trace=True).run()
        self.assertIsNotNone(on.trace_rows)
        self.assertIn("boss_cue", on.trace_rows[0])
        filled = [r for r in on.trace_rows if r["boss_applied"] == "1"]
        self.assertTrue(filled)
        self.assertEqual(float(filled[0]["boss_cue"]), .95)
        self.assertEqual(float(filled[0]["boss_panel"]), .4)
        self.assertEqual(float(filled[0]["boss_ring"]), 100.)
        self.assertTrue(all(r["boss_cue"] == "" for r in off.trace_rows))

    def test_trace_schema_has_the_four_new_trailing_columns(self):
        from scripts.detector_trace import FIELDS
        self.assertEqual(FIELDS[-4:], ("boss_cue", "boss_panel", "boss_ring", "boss_applied"))


if __name__ == "__main__":
    unittest.main()
