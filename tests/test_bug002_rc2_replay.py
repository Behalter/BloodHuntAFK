"""BUG-002: the two original RC2 Kingpin failures, replayed in the mocked runtime. Development-machine evidence only; no input, no
capture, no game. Characterization: these tests describe what the runtime does with the recorded observation structure; they do
not change or endorse it, and they are not a stun-recovery acceptance result.

The data below are RUN-LENGTH ENCODINGS of the raw phase and Rune the detector reported in the last stretch of each private RC2
session (from the wave-5 preparation to the stop or the match ending). They hold no screenshot, timestamp or identifier. The
ability (stun) reading is not in the session files; it is CLEAR here except at the one sample where the session logged
`stun_detected`, which is a reconstruction. The recorded intervals the replays must reproduce (from the sessions' action logs):

  session 1 (RC2 stage 3, first Kingpin run): HUD suspended 1.51 s before the stun was detected; the stop
      "resume state not verified within 30 seconds" came 30.006 s after the stun; no fifth activation was ever attempted.
  session 2 (second Kingpin run): the match-ending latch came 10.989 s after the stun was detected, before the 30 s limit.

What this does NOT show: that the live stun was a cause (see test_without_any_stun...), what the ability detector read after the
stun, or anything about the real RC3 boss-phase cue (the cue is replaced by a stand-in; see tests/test_boss_phase_wiring.py).
"""
import unittest
from unittest.mock import patch

try:
    from tests.test_stun_runtime_integration import BLOCK, CLEAR, RuntimeFixture, frame, prep
    from tests.test_boss_phase_wiring import StandInCue, run as run_with_boss_setting
except ImportError:
    from test_stun_runtime_integration import BLOCK, CLEAR, RuntimeFixture, frame, prep
    from test_boss_phase_wiring import StandInCue, run as run_with_boss_setting

from bloodhunt.wave_state import Phase, Rune

PHASE = {"preparation": Phase.PREPARATION, "combat": Phase.COMBAT, "unknown": Phase.UNKNOWN, "match_ending": Phase.MATCH_ENDING}
RUNE = {"ready": Rune.READY, "active": Rune.ACTIVE, "cooldown": Rune.COOLDOWN, "unknown": Rune.UNKNOWN}

# (raw phase, raw Rune, number of 0.5 s samples), from the preparation that follows the fourth acknowledged cancel.
SESSION_1 = (("preparation", "cooldown", 18), ("preparation", "ready", 8), ("unknown", "unknown", 9), ("combat", "cooldown", 1),
             ("unknown", "unknown", 2), ("combat", "cooldown", 1), ("unknown", "unknown", 11), ("combat", "ready", 1),
             ("unknown", "unknown", 1), ("combat", "ready", 1), ("unknown", "unknown", 1), ("combat", "cooldown", 2),
             ("combat", "ready", 2), ("unknown", "unknown", 28), ("combat", "ready", 1), ("unknown", "unknown", 9))
SESSION_1_STUN_AT = 35          # the sample on which the session logged stun_detected
SESSION_2 = (("preparation", "cooldown", 18), ("preparation", "ready", 8), ("unknown", "unknown", 2), ("combat", "ready", 1),
             ("unknown", "unknown", 3), ("combat", "ready", 1), ("unknown", "unknown", 13), ("combat", "ready", 1),
             ("unknown", "unknown", 9), ("combat", "cooldown", 1), ("combat", "active", 1), ("match_ending", "unknown", 14))
SESSION_2_STUN_AT = 36

RECORDED = dict(s1_hud_to_stun=1.508, s1_stun_to_stop=30.006, s2_stun_to_match_ending=10.989)
TOLERANCE = 0.1                 # the mocked runtime samples every 0.5 s, so its intervals are multiples of 0.5 s


def build(runs, stun_at=None, boss=False):
    """Frames for the replay: three ready preparation frames to arm the controller, then the recorded runs."""
    frames, index, unknowns = [prep(Rune.READY) for _ in range(3)], 0, 0
    for phase, rune, count in runs:
        for _ in range(count):
            f = frame(PHASE[phase], RUNE[rune], ability=BLOCK.ability if index == stun_at else CLEAR)
            if boss and phase == "unknown":
                f.boss = True
                f.boss_rune = Rune.READY if unknowns < 4 else Rune.ACTIVE      # modeled: combat, ready then active
                unknowns += 1
            frames.append(f)
            index += 1
    return frames


def replay(runs, stun_at=None):
    return RuntimeFixture(build(runs, stun_at), trace=False).run()


def when(f, status):
    return float(next(r["seconds"] for r in f.events if r["status"] == status))


def legacy(text):
    return text.split(" [")[0]


class RecordedStructure(unittest.TestCase):
    def post_onset(self, runs):
        """The recognized gameplay runs after the preparation phase, as (phase, Rune, length)."""
        out, seen_unknown = [], False
        for phase, rune, count in runs:
            if phase == "unknown":
                seen_unknown = True
            elif seen_unknown:
                out.append((phase, rune, count))
        return out

    def test_the_boss_phase_never_gave_three_identical_recognized_observations(self):
        """The resume gate needs three consistent observations in a row. In both recordings the longest identical run after
        the onset was at most two samples, so the gate could not have passed whatever the stun did."""
        for name, runs in (("session 1", SESSION_1), ("session 2", SESSION_2)):
            longest = max(count for phase, rune, count in self.post_onset(runs) if phase != "match_ending")
            self.assertLessEqual(longest, 2, name)

    def test_most_of_the_boss_window_was_unknown(self):
        for runs, floor in ((SESSION_1, 0.75), (SESSION_2, 0.60)):
            after = [(p, n) for p, _, n in runs[2:] if p != "match_ending"]
            unknown = sum(n for p, n in after if p == "unknown")
            self.assertGreater(unknown / sum(n for _, n in after), floor)

    def test_the_two_windows_have_the_expected_length(self):
        self.assertEqual(sum(n for *_, n in SESSION_1), 96)
        self.assertEqual(sum(n for *_, n in SESSION_2), 72)


class SessionOneReplay(unittest.TestCase):
    def test_the_replay_reproduces_the_recorded_failure(self):
        f = replay(SESSION_1, SESSION_1_STUN_AT)
        self.assertEqual(legacy(f.termination()), "STOPPED: resume state not verified within 30 seconds.")
        self.assertEqual(f.count("attempt"), 0)                                   # no fifth activation was ever attempted
        self.assertAlmostEqual(when(f, "stun_detected") - when(f, "hud_suspended"), RECORDED["s1_hud_to_stun"], delta=TOLERANCE)
        self.assertAlmostEqual(when(f, "terminated") - when(f, "stun_detected"), RECORDED["s1_stun_to_stop"], delta=TOLERANCE)
        order = [r["status"] for r in f.events if r["status"] in ("hud_suspended", "stun_detected", "stun_recovery_pending", "terminated")]
        self.assertEqual(order, ["hud_suspended", "stun_detected", "stun_recovery_pending", "terminated"])

    def test_the_stop_names_a_stun_recovery_that_never_obtained_a_stable_observation(self):
        text = replay(SESSION_1, SESSION_1_STUN_AT).termination()
        self.assertIn("origin=stun", text)
        self.assertIn("now=unknown/unknown", text)

    def test_without_any_stun_the_same_observations_stop_the_run_anyway(self):
        """The stun is not what stops it: with the ability reading clear throughout, the HUD-uncertainty recovery times out on
        the same phase observations (the standard detector's boss-phase blind spot, H4 of the recordings analysis)."""
        f = replay(SESSION_1)
        self.assertEqual(f.count("stun_detected"), 0)
        self.assertEqual(legacy(f.termination()), "STOPPED: HUD recovery not verified within 30 seconds.")
        self.assertEqual(f.count("attempt"), 0)

    def test_a_clear_ability_reading_after_the_stun_does_not_help(self):
        """Best case for recovery (the ability is clear on every sample after the stun): it still never completes."""
        f = replay(SESSION_1, SESSION_1_STUN_AT)
        self.assertEqual(f.count("stun_recovered"), 0)


class SessionTwoReplay(unittest.TestCase):
    def test_the_match_ended_before_the_recovery_limit(self):
        f = replay(SESSION_2, SESSION_2_STUN_AT)
        self.assertEqual(f.count("stun_detected"), 1)
        self.assertEqual(f.count("stun_recovered"), 0)
        self.assertEqual(f.count("hud_suspended"), 0)                             # recognized frames kept resetting the 3 s timer
        self.assertEqual(f.count("attempt"), 0)                                   # no fifth activation
        self.assertAlmostEqual(when(f, "input_disabled") - when(f, "stun_detected"), RECORDED["s2_stun_to_match_ending"],
                               delta=TOLERANCE)
        self.assertNotIn("resume state not verified", f.termination())

    def test_ending_evidence_still_wins_over_a_pending_recovery(self):
        f = replay(SESSION_2, SESSION_2_STUN_AT)
        self.assertEqual(f.count("input_disabled"), 1)
        self.assertEqual(f.count("closeout"), 1)


class ModeledBossPhaseCorrection(unittest.TestCase):
    """MODELED, not evidence. The real cue needs images, so a stand-in upgrades the unknown frames to combat (Rune ready, then
    active). It shows only that the runtime's existing recovery proceeds once the phase is recognized; it says nothing about
    whether the real cue does that in a live stun."""

    def test_with_recognition_modeled_the_same_structure_recovers_and_attempts_the_fifth_activation(self):
        f = run_with_boss_setting(build(SESSION_1, SESSION_1_STUN_AT, boss=True), True)
        self.assertEqual(f.count("stun_recovered"), 1)
        self.assertEqual(f.count("attempt"), 1)
        self.assertEqual(f.count("acknowledged"), 1)
        self.assertNotIn("resume state not verified", f.termination())

    def test_the_setting_off_still_reproduces_the_recorded_failure_on_the_same_frames(self):
        f = run_with_boss_setting(build(SESSION_1, SESSION_1_STUN_AT, boss=True), False)
        self.assertIn("resume state not verified", f.termination())


class RecoveryLogicIsUnchangedSinceRc2(unittest.TestCase):
    """A tripwire, not a specification. The stun-recovery code is byte-identical (line endings normalised) in the tested RC2
    build (2303bcb), frozen RC3 (51965f6) and the development branch when this test was written. RC3 changed only the INPUT to
    recovery (a default-off boss-phase cue that can turn unknown into combat) and added observation-only traces. If one of these
    files is deliberately changed, update the digest AND docs/research/bug002_final_engineering_assessment.md in the same change."""

    DIGESTS = {"stun_recovery.py": "1bee4a4dc940a9457f2caa327a30f0a2a1c1821b86b949ab5c70cc08927c89ee",
               "stun_runtime_policy.py": "45dcb63bac09f3ac45f816df9172b9aa3da3972471f7e0fb329ce7f74708f724",
               "pause_recovery.py": "697f9372516e95c59562a5d4767c1ce6f2bc42fc5d7d3d2a39a3801b551d57b4"}

    def test_the_recovery_modules_are_unchanged(self):
        import hashlib
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent / "scripts"
        for name, digest in self.DIGESTS.items():
            data = (root / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)


if __name__ == "__main__":
    unittest.main()
