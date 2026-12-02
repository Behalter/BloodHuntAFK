"""BUG-005 (issue 5): characterization of the closeout timeout, in the mocked runtime. Development-machine evidence only.

These tests describe what the CURRENT runtime does after a match ends and Rune input is latched off ("closeout"). They
are not the intended behavior and they do not endorse it. They send no real input: the runtime runs against the
synthetic fixture used by the other integration tests (no capture, no clicks, no game).

What they establish, and what they do not:
  * the recorded failure CONDITION (closeout never verifies a victory while the skip control is visible) ends in
    `STOPPED: closeout timeout` after 90 s with no further input; the stop is silent about WHY the victory was never
    verified, except for the `closeout` and `nav_evidence` rows;
  * several different causes reach the same stop (no victory header, a victory without a verified summary, a verified
    summary whose replay button is not recognized), so the stop text alone cannot name the cause;
  * they do NOT show why the victory was not verified in the recorded overnight session. That needs the closeout rows
    of that session (private; not in this repository).
If one of these tests starts failing, the closeout logic changed: update docs/research/pre_chrono_core_defects_review.md
in the same change.
"""
import unittest

try:
    from tests.test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame
    from tests.ack_scenarios import SUMMARY
except ImportError:
    from test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame
    from ack_scenarios import SUMMARY

from bloodhunt.wave_state import Phase

BASE = ARM + [ACTIVE] * 3 + [END, END]                       # one match, then the ending banner (closeout begins)
VICTORY = frame(Phase.POST_MATCH, screen="victory_banner", markers=("victory_header",))
TIMEOUT = "STOPPED: closeout timeout; no further input."


def with_skip(f):
    f.skip = True                                            # the fixture reports the skip control as found
    return f


def run(frames, **kw):
    return RuntimeFixture(frames, trace=False, **kw).run()


def rows(f, status):
    return [r for r in f.events if r["status"] == status]


def seconds(row):
    return float(row["seconds"])


def legacy(text):
    """The stop phrase without the bracketed diagnostic fields added after it (scripts/stop_diagnostics.py)."""
    return text.split(" [")[0]


class CloseoutTimeoutCharacterization(unittest.TestCase):
    def assertTimedOutAfterNinetySeconds(self, f):
        self.assertEqual(legacy(f.termination()), TIMEOUT)
        start, stop = seconds(rows(f, "input_disabled")[0]), seconds(rows(f, "terminated")[0])
        self.assertGreaterEqual(stop - start, 90.0)
        self.assertLess(stop - start, 91.0)                  # one sample past the limit at the 0.5 s cadence

    def assertNoInputAfterCloseout(self, f):
        self.assertEqual(f.presses, [(4, "f")])              # only the earlier Rune activation
        self.assertEqual(f.clicks, [])

    def test_recorded_condition_skip_visible_and_victory_never_verified_stops_after_90_seconds(self):
        """The overnight session's signature: skip control found (score 1.000 there), no verified victory."""
        f = run(BASE + [with_skip(frame(Phase.UNKNOWN)) for _ in range(185)])
        self.assertTimedOutAfterNinetySeconds(f)
        self.assertNoInputAfterCloseout(f)                   # SPACE needs a verified victory, so nothing is pressed

    def test_the_stop_logs_the_victory_flag_and_the_scores_and_now_describes_what_was_observed(self):
        """Before the diagnostics change the stop text carried no cause; it now carries the observations (not a verdict)."""
        f = run(BASE + [with_skip(frame(Phase.UNKNOWN)) for _ in range(185)])
        evidence = rows(f, "nav_evidence")
        self.assertGreaterEqual(len(evidence), 15)           # one row about every 5 s while waiting
        self.assertTrue(all(r["details"].startswith("victory=False; ") for r in evidence))
        self.assertIn("click_skip=", evidence[0]["details"])
        self.assertIn("click_one_more_round=", evidence[0]["details"])
        stop = rows(f, "terminated")[0]["details"]
        self.assertTrue(stop.startswith(TIMEOUT + " ["))      # the legacy phrase first, then the fields
        self.assertIn("victory=not_verified/0", stop)
        self.assertIn("skip_button=seen/ever", stop)
        self.assertIn("replay_button=not_seen/never", stop)
        self.assertEqual(rows(f, "victory_seen"), [])

    def test_a_victory_without_a_verified_summary_reaches_the_same_stop(self):
        f = run(BASE + [VICTORY, VICTORY] + [frame(Phase.UNKNOWN) for _ in range(185)])
        self.assertTimedOutAfterNinetySeconds(f)
        self.assertEqual(len(rows(f, "victory_seen")), 1)
        self.assertNoInputAfterCloseout(f)

    def test_a_verified_summary_whose_replay_button_is_not_recognized_reaches_the_same_stop(self):
        f = run(BASE + [VICTORY, VICTORY] + [SUMMARY for _ in range(185)])         # replay button never found
        self.assertTimedOutAfterNinetySeconds(f)
        self.assertNoInputAfterCloseout(f)

    def test_a_summary_without_the_victory_header_stops_even_with_a_replay_button(self):
        """A defeat or draw screen, or a missed victory marker: the bot cannot tell which, and does not replay."""
        no_header = frame(Phase.POST_MATCH, screen="final_summary", markers=("summary",))
        f = run(BASE + [no_header for _ in range(185)], replay=True)
        self.assertTimedOutAfterNinetySeconds(f)
        self.assertNoInputAfterCloseout(f)

    def test_the_same_screens_with_a_verified_victory_replay_normally(self):
        """Control: the stop above comes from the missing verification, not from the fixture."""
        f = run(BASE + [VICTORY, VICTORY] + [SUMMARY for _ in range(5)], replay=True)
        self.assertEqual(len(rows(f, "match_complete")), 1)
        self.assertEqual(len(f.clicks), 1)
        self.assertNotEqual(legacy(f.termination()), TIMEOUT)

    def test_a_victory_with_the_skip_control_advances_by_space_up_to_the_bound_instead(self):
        f = run(BASE + [VICTORY, VICTORY] + [with_skip(frame(Phase.UNKNOWN)) for _ in range(185)])
        self.assertEqual(f.termination(), "STOPPED: bounded SPACE advancement limit.")
        self.assertEqual([k for _, k in f.presses].count("space"), 5)

    def test_the_timeout_does_not_trigger_before_90_seconds(self):
        f = run(BASE + [with_skip(frame(Phase.UNKNOWN)) for _ in range(170)])      # about 85 s of closeout
        self.assertEqual(f.termination(), "ABORTED: operator stop.")               # the fixture's own end of frames
        self.assertEqual(rows(f, "terminated")[0]["details"], "ABORTED: operator stop.")

    def test_gameplay_returning_is_a_different_stop_with_its_own_text(self):
        gameplay = frame(Phase.COMBAT)
        f = run(BASE + [with_skip(frame(Phase.UNKNOWN)) for _ in range(5)] + [gameplay, gameplay])
        self.assertEqual(f.termination(), "STOPPED: gameplay returned after Rune input was disabled.")


if __name__ == "__main__":
    unittest.main()
