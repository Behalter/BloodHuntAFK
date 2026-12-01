"""Feature #7 Phase C: shadow-mode startup assessment (observation only, default OFF).

1. Equivalence: with the setting off (default) or on, the runtime does exactly what the pre-change runtime did
   (inputs, clicks, rows, samples, counters, termination); the only differences allowed with it on are the new
   `startup` rows and the Chrono detector calls the shadow needs on unknown frames, which are counted exactly.
2. What the rows say in each startup situation.
3. Failure containment and unit tests of the shadow wrapper.
"""
import csv
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

try:
    from tests import startup_scenarios as ss
except ImportError:
    import startup_scenarios as ss

from scripts import startup_shadow as shadow

GOLDEN = Path(__file__).with_name("golden_startup_equivalence.json")
CHRONO_OFF = {n for n, kw in ss.SCENARIOS.items() if kw.get("chrono") is False}


def golden():
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def rows(f, status=None):
    return [r for r in f.events if r["intent"] == "startup" and (status is None or r["status"] == status)]


def fields(row):
    return dict(p.split("=", 1) for p in row["details"].split("; "))


def assessments(name):
    return [fields(r) for r in rows(ss.run(name, True), "assessment")]


class EquivalenceTests(unittest.TestCase):
    def test_default_off_matches_the_pre_change_runtime_exactly(self):
        g = golden()
        self.assertEqual(set(g), set(ss.SCENARIOS))
        for name in ss.SCENARIOS:
            for setting in (None, False):
                with self.subTest((name, setting)):
                    self.assertEqual(json.loads(json.dumps(ss.snapshot(name, setting))), g[name])
                    self.assertEqual(rows(ss.run(name, setting)), [])

    def test_on_changes_no_input_row_sample_counter_or_outcome(self):
        g = golden()
        for name in ss.SCENARIOS:
            with self.subTest(name):
                snap = json.loads(json.dumps(ss.snapshot(name, True)))
                extra_calls = snap.pop("classify_calls") - g[name]["classify_calls"]
                expected = dict(g[name])
                expected.pop("classify_calls")
                self.assertEqual(snap, expected)
                self.assertGreaterEqual(extra_calls, 0)

    def test_extra_detector_calls_are_exactly_the_unknown_frames_before_arming(self):
        g = golden()
        for name in ss.SCENARIOS:
            with self.subTest(name):
                f = ss.run(name, True)
                extra = ss.Counter.calls - g[name]["classify_calls"]
                armed = [float(r["seconds"]) for r in f.events if r["status"] == "armed"]
                limit = armed[0] if armed else float("inf")
                unknown = sum(1 for s in f.samples if s["screen"] == "unknown" and float(s["seconds"]) <= limit)
                self.assertEqual(extra, 0 if name in CHRONO_OFF else unknown)

    def test_no_state_ever_sends_input_in_the_log(self):
        for name in ss.SCENARIOS:
            for r in rows(ss.run(name, True)):
                with self.subTest((name, r["status"])):
                    self.assertIn("sends_input=no", r["details"])

    def test_rows_keep_the_csv_schema_and_have_no_commas(self):
        for name in ss.SCENARIOS:
            f = ss.run(name, True)
            for r in f.events:
                self.assertEqual(set(r), {"seconds", "match", "intent", "status", "details"})
            for r in rows(f):
                self.assertNotIn(",", r["details"])

    def test_the_setting_is_off_by_default(self):
        import bloodhunt.settings as settings
        self.assertIs(settings.WAVE_STARTUP_SHADOW, False)


class RowSemanticsTests(unittest.TestCase):
    def last(self, name):
        """The startup picture: the first settled assessment, else the first one (a conflict never settles)."""
        rows_ = assessments(name)
        return next((a for a in rows_ if a["stable"] == "yes"), rows_[0])

    def test_every_session_with_the_setting_on_gets_exactly_one_summary(self):
        for name in ss.SCENARIOS:
            with self.subTest(name):
                self.assertEqual(len(rows(ss.run(name, True), "summary")), 1)

    def test_summary_says_armed_or_session_end_with_the_reason(self):
        s = fields(rows(ss.run("start_in_preparation", True), "summary")[0])
        self.assertEqual(s["ended_by"], "armed")
        s = fields(rows(ss.run("start_in_unknown_forever_times_out", True), "summary")[0])
        self.assertEqual(s["ended_by"], "session_end")
        self.assertIn("120 seconds", s["end_reason"])
        self.assertEqual(s["last_state"], "unknown")

    def test_combat_start_is_assessed_as_an_adoption_candidate_without_acting(self):
        a = self.last("start_in_combat")
        self.assertEqual((a["state"], a["stable"], a["action"], a["ready"]), ("combat", "yes", "adopt_running_match", "yes"))
        self.assertEqual(a["adoption"], "adopt:adopted_partial")
        self.assertEqual(ss.run("start_in_combat", True).presses, [])

    def test_results_start_keeps_chrono_priority_and_is_a_partial_adoption(self):
        a = self.last("start_in_results_chrono_on")
        self.assertEqual((a["action"], a["chrono_priority"], a["adoption"]), ("adopt_closeout", "yes", "adopt:adopted_partial"))
        off = self.last("start_in_results_chrono_off")
        self.assertEqual(off["chrono_priority"], "no")

    def test_final_summary_with_chrono_on_holds_for_the_operator(self):
        a = self.last("start_at_final_summary_chrono_on")
        self.assertEqual(a["action"], "hold_for_operator")
        self.assertIn("chrono_window_unobserved", a["abstain"])
        self.assertEqual((a["ready"], a["chrono_priority"]), ("no", "yes"))

    def test_final_summary_with_chrono_off_is_a_future_guarded_replay(self):
        a = self.last("start_at_final_summary_chrono_off")
        self.assertEqual((a["action"], a["chrono_priority"]), ("guarded_replay_future", "no"))

    def test_lobby_with_chrono_is_recognized_and_start_is_not_implemented(self):
        a = self.last("start_in_lobby")
        self.assertEqual((a["state"], a["action"], a["ready"]), ("lobby", "hold", "no"))
        self.assertIn("lobby_start_not_implemented", a["abstain"])
        self.assertNotIn("solo Blood Hunt not verified", a["abstain"])
        self.assertIn("solo_verified", a["evidence"])

    def test_lobby_without_the_chrono_detector_is_not_evaluated_not_guessed(self):
        a = self.last("start_in_lobby_chrono_off")
        self.assertEqual((a["state"], a["action"], a["abstain"]), ("unknown", "hold", "state_not_recognized"))

    def test_event_page_and_conflict_hold_with_their_reasons(self):
        self.assertEqual(self.last("start_on_event_page")["state"], "chrono_event")
        self.assertEqual(self.last("start_on_event_page")["action"], "hold")
        a = self.last("start_with_conflicting_evidence")
        self.assertEqual((a["state"], a["stable"], a["action"], a["abstain"]),
                         ("conflict", "no", "hold", "conflicting_evidence"))

    def test_unknown_forever_logs_few_rows_not_one_per_tick(self):
        f = ss.run("start_in_unknown_forever_times_out", True)
        self.assertLessEqual(len(rows(f, "assessment")), 4)
        self.assertGreater(len(f.samples), 200)

    def test_unknown_then_arm_logs_the_transition_and_arms_as_before(self):
        states = [a["state"] for a in assessments("start_in_unknown_then_arm")]
        self.assertEqual(states[0], "unknown")
        self.assertIn("preparation", states)
        self.assertEqual(fields(rows(ss.run("start_in_unknown_then_arm", True), "summary")[0])["ended_by"], "armed")

    def test_shadow_stops_when_the_bot_arms(self):
        f = ss.run("start_in_preparation", True)
        armed_at = next(float(r["seconds"]) for r in f.events if r["status"] == "armed")
        self.assertTrue(all(float(r["seconds"]) <= armed_at + .05 for r in rows(f, "assessment")))

    def test_interruptions_still_end_with_one_summary_and_the_original_stop_text(self):
        for name, text in (("focus_loss_during_startup", "focus loss"), ("stop_during_startup", "operator stop")):
            f = ss.run(name, True)
            self.assertEqual(len(rows(f, "summary")), 1)
            self.assertIn(text, fields(rows(f, "summary")[0])["end_reason"])
            self.assertEqual(f.termination(), golden()[name]["termination"])


class CoverageReportingTests(unittest.TestCase):
    """Chrono reward-window coverage in the advisory rows: full, partial and unobserved."""
    ALLOWED = {"n/a", "unobserved", "partial", "full"}

    def last_row(self, name):
        return assessments(name)[-1]

    def test_every_row_carries_a_known_coverage_value_and_the_summary_reports_the_last(self):
        for name in list(ss.SCENARIOS) + list(ss.EXTRA_SCENARIOS):
            f = ss.run(name, True)
            for r in rows(f, "assessment"):
                with self.subTest((name, r["seconds"])):
                    self.assertIn(fields(r)["chrono_window"], self.ALLOWED)
            self.assertIn(fields(rows(f, "summary")[0])["chrono_window"], self.ALLOWED)

    def test_a_fully_watched_window_is_reported_full_and_proposes_the_normal_closeout(self):
        a = self.last_row("results_window_undisturbed")
        self.assertEqual((a["chrono_window"], a["action"], a["abstain"]), ("full", "adopt_closeout_summary", "none"))

    def test_a_pause_inside_the_window_is_reported_partial_and_holds_for_the_operator(self):
        a = self.last_row("pause_inside_results_window")
        self.assertEqual((a["chrono_window"], a["action"]), ("partial", "hold_for_operator"))
        self.assertIn("chrono_window_partial", a["abstain"])

    def test_a_pause_before_the_window_does_not_reduce_coverage(self):
        self.assertEqual(self.last_row("pause_before_the_window")["chrono_window"], "full")

    def test_a_start_on_the_card_screens_is_partial_and_a_summary_start_is_unobserved(self):
        self.assertEqual(self.last_row("start_in_results_chrono_on")["chrono_window"], "partial")
        a = self.last_row("start_at_final_summary_chrono_on")
        self.assertEqual((a["chrono_window"], a["action"]), ("unobserved", "hold_for_operator"))
        self.assertIn("chrono_window_unobserved", a["abstain"])

    def test_an_early_screen_alone_is_reported_unobserved_not_full(self):
        states = [fields(r)["chrono_window"] for r in rows(ss.run("results_window_undisturbed", True), "assessment")]
        self.assertEqual(states[0], "unobserved")                      # at the first MVP frame
        self.assertIn("partial", states)                               # on the card screens, before the window ends
        self.assertEqual(states[-1], "full")

    def test_a_change_of_coverage_alone_writes_a_new_row(self):
        s = shadow.StartupShadow(True)
        from tests.test_startup_classifier import row
        out = []
        for i, state in enumerate(["mvp", "mvp", "mvp", "mvp", "results", "results", "results", "results"]):
            out += s.feed(i * .5, row(state))
        coverages = [fields({"details": d})["chrono_window"] for _, d in out]
        self.assertEqual(coverages[0], "unobserved")
        self.assertIn("partial", coverages)

    def test_the_wrapper_records_a_pause_as_a_break_in_the_window(self):
        from tests.test_startup_classifier import row
        for pause, expected in ((False, "full"), (True, "partial")):
            s = shadow.StartupShadow(True)
            for i, state in enumerate(["mvp", "mvp", "results", "results", "results", "final_summary"]):
                if pause and i == 4:
                    s.note_pause()
                s.feed(i * .5, row(state))
            with self.subTest(pause):
                self.assertEqual(s.last[0].window_coverage, expected)

    def test_extra_scenarios_change_nothing_with_the_shadow_on(self):
        for name in ss.EXTRA_SCENARIOS:
            off, on = ss.snapshot(name, None), ss.snapshot(name, True)
            with self.subTest(name):
                calls = on.pop("classify_calls") - off.pop("classify_calls")
                self.assertEqual(on, off)
                self.assertGreaterEqual(calls, 0)


class ContainmentTests(unittest.TestCase):
    def test_a_failing_shadow_never_changes_the_run(self):
        g = golden()
        for name in ("start_in_unknown_then_arm", "start_in_combat", "start_in_lobby"):
            with self.subTest(name), patch.object(shadow.StartupShadow, "feed", side_effect=RuntimeError("boom")):
                snap = json.loads(json.dumps(ss.snapshot(name, True)))
                self.assertEqual(snap["events"], g[name]["events"])
                self.assertEqual(snap["presses"], g[name]["presses"])
                self.assertEqual(snap["termination"], g[name]["termination"])
                self.assertEqual(rows(ss.run(name, True), "assessment"), [])

    def test_a_failing_summary_never_changes_the_run(self):
        g = golden()
        with patch.object(shadow.StartupShadow, "summary", side_effect=RuntimeError("boom")):
            snap = json.loads(json.dumps(ss.snapshot("start_in_unknown_then_arm", True)))
        self.assertEqual(snap["events"], g["start_in_unknown_then_arm"]["events"])
        self.assertEqual(snap["termination"], g["start_in_unknown_then_arm"]["termination"])


class WrapperUnitTests(unittest.TestCase):
    @staticmethod
    def row(state="unknown", t=0.):
        from tests.test_startup_classifier import ROWS, row
        return row(state, t)

    def test_rows_only_when_the_picture_changes(self):
        s = shadow.StartupShadow(False)
        out = [s.feed(i * .5, self.row("combat")) for i in range(8)]
        self.assertEqual([len(o) for o in out], [1, 0, 1, 0, 0, 0, 0, 0])      # first sample, then the settle

    def test_rows_are_capped(self):
        s = shadow.StartupShadow(False)
        total = 0
        for i in range(400):
            total += len(s.feed(i * .5, self.row("combat" if i % 2 else "preparation")))
        self.assertLessEqual(total, shadow.MAX_ROWS)
        self.assertEqual(s.summary("session_end")[1].count("rows=60+"), 1)

    def test_summary_is_returned_once(self):
        s = shadow.StartupShadow(False)
        s.feed(0., self.row("combat"))
        self.assertIsNotNone(s.summary("armed"))
        self.assertIsNone(s.summary("session_end"))

    def test_summary_without_samples_is_well_formed(self):
        status, details = shadow.StartupShadow(True).summary("session_end", "a, b; c")
        self.assertEqual(status, "summary")
        self.assertIn("first_stable=none", details)
        self.assertNotIn(",", details)

    def test_first_stable_time_is_relative_to_the_first_sample(self):
        s = shadow.StartupShadow(False)
        for i in range(5):
            s.feed(10 + i * .5, self.row("mvp"))
        self.assertEqual(s.first_stable, ("mvp", 1.0))

    def test_chrono_is_wanted_only_for_unknown_frames_when_enabled(self):
        self.assertTrue(shadow.StartupShadow(True).wants_chrono("unknown"))
        self.assertFalse(shadow.StartupShadow(True).wants_chrono("results"))
        self.assertFalse(shadow.StartupShadow(False).wants_chrono("unknown"))

    def test_black_cue(self):
        self.assertEqual(shadow.black_cue(np.zeros((1080, 1920, 3), np.uint8)), "black")
        self.assertIsNone(shadow.black_cue(np.full((1080, 1920, 3), 120, np.uint8)))
        self.assertIsNone(shadow.black_cue(object()))

    def test_black_cue_is_evidence_and_an_abstention_reason_never_a_state(self):
        s = shadow.StartupShadow(False)
        out = []
        for i in range(4):
            out += s.feed(i * .5, self.row("unknown"), None, "black")
        d = fields({"details": out[-1][1]})
        self.assertEqual((d["state"], d["abstain"]), ("unknown", "transition_black_frame_wait"))
        self.assertIn("cue=black", d["evidence"])


if __name__ == "__main__":
    unittest.main()
