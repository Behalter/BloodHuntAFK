"""BUG-003 validation: wave identity, long pauses and repeated pauses (characterization only).

These pin down what the runtime does TODAY. They change no behavior. Where today's behavior is an
exposure (a long pause followed by the same phase is recorded as an acknowledgement although the
runtime cannot know it is the same wave), the test asserts it and says so.

Evidence label: mocked integration testing on the development machine; not Windows acceptance.
Why 14 s: phase durations measured in the private RC2 session samples are in
docs/proposals/bug003/DECISION_TABLE.md (preparation 14.5 to 15.0 s, combat 19 to 48.5 s).
"""
import unittest

try:
    from tests.test_stun_runtime_integration import ARM, ACTIVE, READY, RuntimeFixture, prep
except ImportError:
    from test_stun_runtime_integration import ARM, ACTIVE, READY, RuntimeFixture, prep

from bloodhunt.wave_state import Rune

PA, PC = prep(Rune.ACTIVE), prep(Rune.COOLDOWN)
CANCEL_BASE = ARM + [ACTIVE] * 3 + [PA] * 3          # cancel tap at frame 9
UNRESOLVED = "STOPPED: pre-pause Rune tap unresolved; no automatic retry."


def run(frames, **kw):
    return RuntimeFixture(frames, trace=False, **kw).run()


def legacy(text):
    """The stop phrase without the bracketed diagnostic fields added after it (scripts/stop_diagnostics.py)."""
    return text.split(" [")[0]


class PauseLengthIsRecordedTests(unittest.TestCase):
    def test_pause_log_measures_the_configured_length(self):
        f = run(ARM + [ACTIVE] * 10, pause_after=5, pause_seconds=37.)
        (start, end), = f.pause_log
        self.assertAlmostEqual(end - start, 37., places=3)

    def test_fixture_supports_several_cycles_with_their_own_lengths(self):
        f = run(ARM + [ACTIVE] * 30, pause_after=[6, 12], pause_seconds=[2., 9.])
        self.assertEqual([round(b - a, 3) for a, b in f.pause_log], [2., 9.])


class WaveIdentityTests(unittest.TestCase):
    """The runtime tracks the generic phase, not the wave."""

    def test_long_pause_then_same_phase_is_recorded_as_an_acknowledgement_today(self):
        """EXPOSURE: after 40 s the same phase may be another wave, yet the tap is 'reconciled'."""
        for frames, kw, intent in ((CANCEL_BASE + [PC] * 8, dict(pause_after=10), "cancel"),
                                   (ARM + [ACTIVE] * 10, dict(pause_after=5), "activate")):
            with self.subTest(intent=intent):
                f = run(frames, pause_seconds=40., **kw)
                self.assertEqual(f.count("reconciled", intent), 1)
                self.assertNotEqual(legacy(f.termination()), UNRESOLVED)
                self.assertEqual(f.count("interrupted"), 0)

    def test_short_pause_then_same_phase_reconciles_as_intended(self):
        f = run(ARM + [ACTIVE] * 10, pause_after=5, pause_seconds=5.)
        self.assertEqual(f.count("reconciled", "activate"), 1)

    def test_the_same_observation_gives_the_same_result_whatever_the_pause_length_today(self):
        def tap_outcome(seconds):
            f = run(ARM + [ACTIVE] * 10, pause_after=5, pause_seconds=seconds)
            return [r["status"] for r in f.events if r["intent"] == "activate"][-1]
        outcomes = {seconds: tap_outcome(seconds) for seconds in (1., 14., 40., 300.)}
        self.assertEqual(set(outcomes.values()), {"reconciled"})   # pause length is not consulted today


class RepeatedPauseTests(unittest.TestCase):
    def test_two_pauses_with_nothing_pending_both_resume(self):
        f = run(ARM + [ACTIVE] * 40, pause_after=[8, 16], pause_seconds=[1., 1.])
        self.assertEqual((f.count("paused"), f.count("resume"), f.count("recovered")), (2, 2, 2))
        self.assertIn("operator stop", f.termination())
        self.assertEqual(f.presses, [(4, "f")])

    def test_a_pending_tap_in_each_of_two_short_pauses_reconciles_each_time(self):
        frames = ARM + [READY] + [ACTIVE] * 6 + [PA] * 6 + [PC] * 8
        f = run(frames, pause_after=[5, 17], pause_seconds=[1., 1.])
        self.assertEqual([r["intent"] for r in f.events if r["status"] == "reconciled"], ["activate", "cancel"])
        self.assertIn("operator stop", f.termination())

    def test_second_pause_with_unresolved_tap_still_stops(self):
        frames = ARM + [READY] + [ACTIVE] * 6 + [PA] * 6 + [PA] * 8
        f = run(frames, pause_after=[5, 17], pause_seconds=[1., 1.])
        self.assertEqual(legacy(f.termination()), UNRESOLVED)
        self.assertEqual(f.count("reconciled", "activate"), 1)

    def test_counters_survive_a_pause(self):
        f = run(ARM + [ACTIVE] * 40, pause_after=[8, 16], pause_seconds=[1., 1.])
        self.assertEqual(f.status.stats["Rune acknowledgements"], 1)


if __name__ == "__main__":
    unittest.main()
