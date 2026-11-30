"""BUG-001 D1/D2: Chrono per-match summary and SPACE context text (observation only).

1. Equivalence: the runtime after the change is compared with a golden snapshot taken from the runtime BEFORE it
   (inputs, clicks, action rows, sample rows, counters, termination, detector-call count).
2. D1 semantics on mocked frames: positive, negative and interrupted sessions.
3. D2 text: legacy SPACE phrase preserved, suffix appended.
4. Tracker unit tests (pure bookkeeping).
"""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

try:
    from tests import chrono_scenarios as cs
except ImportError:
    import chrono_scenarios as cs

from scripts.chrono_diagnostics import ChronoMatchDiagnostics

GOLDEN = Path(__file__).with_name("golden_chrono_equivalence.json")


def summary_rows(f):
    return [r for r in f.events if r["intent"] == "chrono" and r["status"] == "match_summary"]


def fields(row):
    return dict(p.split("=", 1) for p in row["details"].split("; "))


def one(name):
    f = cs.run(name)
    rows = summary_rows(f)
    assert len(rows) == 1, (name, len(rows))
    return f, fields(rows[0])


class EquivalenceTests(unittest.TestCase):
    def test_every_scenario_matches_the_pre_change_runtime(self):
        golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
        self.assertEqual(set(golden), set(cs.SCENARIOS))
        for name in cs.SCENARIOS:
            with self.subTest(name):
                self.assertEqual(json.loads(json.dumps(cs.snapshot(name))), golden[name])

    def test_diagnostics_make_no_extra_detector_calls(self):
        golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
        for name in cs.SCENARIOS:
            with self.subTest(name):
                cs.run(name)
                self.assertEqual(cs.Counter.calls, golden[name]["classify_calls"])

    def test_the_only_new_rows_are_summaries_and_chrono_off_adds_none(self):
        for name in cs.SCENARIOS:
            with self.subTest(name):
                f = cs.run(name)
                new = [r for r in f.events if r["status"] == "match_summary"]
                self.assertEqual(len(new), 0 if name == "chrono_disabled" else 1)
                self.assertTrue(all(r["intent"] == "chrono" for r in new))


class SummaryOutcomeTests(unittest.TestCase):
    def test_exactly_one_summary_per_chrono_match_in_every_scenario(self):
        for name in cs.SCENARIOS:
            if name == "chrono_disabled":
                continue
            with self.subTest(name):
                self.assertEqual(len(summary_rows(cs.run(name))), 1)

    def test_summary_is_logged_before_replay_and_before_termination(self):
        f = cs.run("single_sighting_missed")
        order = [(r["intent"], r["status"]) for r in f.events]
        self.assertLess(order.index(("chrono", "match_summary")), order.index(("replay", "attempt")))
        f = cs.run("interrupted_by_stop")
        order = [(r["intent"], r["status"]) for r in f.events]
        self.assertLess(order.index(("chrono", "match_summary")), order.index(("", "terminated")))

    def test_claim_completed(self):
        _, s = one("full_claim")
        self.assertEqual((s["outcome"], s["evidence"], s["status"], s["ended_by"]),
                         ("claim_verified", "claimable_latched", "completed", "chrono_flow_done"))
        self.assertNotEqual(s["latched"], "none")
        self.assertNotEqual(s["collection_began"], "none")
        self.assertNotEqual(s["claim_verified"], "none")

    def test_latched_and_collection_began_but_not_verified(self):
        _, s = one("latched_flow_times_out")
        self.assertEqual((s["outcome"], s["evidence"], s["claim_verified"]),
                         ("collection_incomplete", "claimable_latched", "none"))
        self.assertEqual(s["status"], "interrupted")

    def test_storage_deferred_after_latch(self):
        _, s = one("storage_defers_the_claim")
        self.assertEqual(s["outcome"], "latched_not_collected")
        self.assertEqual(s["collection_began"], "none")

    def test_single_sighting_is_seen_once_and_not_latched(self):
        _, s = one("single_sighting_missed")
        self.assertEqual((s["evidence"], s["outcome"], s["longest_streak"], s["status"], s["ended_by"]),
                         ("claimable_seen_once", "not_latched", "1", "completed", "replay"))
        self.assertEqual(s["heading_best"], "0.970")
        self.assertEqual(s["message_best"], "0.930")

    def test_not_evaluated_versus_not_recognized_versus_not_claimable(self):
        self.assertEqual(one("no_eligible_screen")[1]["evidence"], "not_evaluated")
        self.assertEqual(one("no_card")[1]["evidence"], "not_recognized")
        self.assertEqual(one("progress_only_card")[1]["evidence"], "recognized_not_claimable")
        # not evaluated: no score claims; not recognized: evaluated and scored "absent"
        self.assertEqual(one("no_eligible_screen")[1]["evaluated"], "0")
        self.assertGreater(int(one("no_card")[1]["evaluated"]), 0)

    def test_below_threshold_heading_score_is_reported_but_not_recognized(self):
        _, s = one("heading_below_threshold")
        self.assertEqual((s["heading_best"], s["evidence"], s["first_recognized"]), ("0.620", "not_recognized", "none"))

    def test_progress_only_card_reports_the_message_score_and_no_claimable_time(self):
        _, s = one("progress_only_card")
        self.assertEqual((s["message_best"], s["first_claimable"]), ("0.420", "none"))
        self.assertNotEqual(s["first_recognized"], "none")
        self.assertIn("not_confirmed:3", s["states"])

    def test_cards_on_ineligible_screens_are_never_evaluated_as_cards(self):
        for name in ("card_on_ineligible_screens", "results_without_header"):
            with self.subTest(name):
                self.assertEqual(one(name)[1]["evidence"], "not_recognized")

    def test_flicker_keeps_longest_streak_one(self):
        _, s = one("flicker_between_sightings")
        self.assertEqual((s["longest_streak"], s["evidence"]), ("1", "claimable_seen_once"))

    def test_chrono_disabled_writes_no_summary(self):
        self.assertEqual(summary_rows(cs.run("chrono_disabled")), [])

    def test_space_timing_relative_to_window_and_first_sighting(self):
        _, s = one("card_at_second_eligible_sample")
        self.assertEqual(s["space"], "+0.50")
        self.assertEqual(s["space_vs_first_sighting"], "+0.00")          # SPACE in the same tick as the first sighting
        _, s = one("rc2_success_shape")
        self.assertEqual(s["space"], "+0.50|+3.50")
        self.assertEqual(s["space_vs_first_sighting"], "-1.00|+2.00")
        _, s = one("no_card")
        self.assertEqual(s["space_vs_first_sighting"], "none")


class InterruptedSessionTests(unittest.TestCase):
    def test_every_interruption_writes_one_interrupted_summary_with_the_reason(self):
        for name in ("interrupted_by_stop", "interrupted_by_focus_loss", "interrupted_before_any_results",
                     "interrupted_mid_results_by_frames_ending", "interrupted_after_latch_before_replay",
                     "interrupted_mid_claim", "interrupted_by_pause_in_chrono_flow", "space_limit",
                     "latched_flow_times_out"):
            with self.subTest(name):
                f, s = one(name)
                self.assertEqual((s["status"], s["ended_by"]), ("interrupted", "session_end"))
                self.assertIn("end_reason=", summary_rows(f)[0]["details"])

    def test_session_end_reason_is_the_termination_text_without_separators(self):
        f, s = one("interrupted_by_focus_loss")
        reason = s["end_reason"]
        self.assertNotIn(",", reason)
        self.assertTrue(f.termination().replace(",", " /").replace(";", ":").startswith(reason.split()[0]))

    def test_interrupted_before_any_results_is_not_evaluated(self):
        _, s = one("interrupted_before_any_results")
        self.assertEqual((s["evidence"], s["eligible"], s["window"]), ("not_evaluated", "0", "none"))

    def test_interrupted_after_latch_records_the_latch(self):
        _, s = one("interrupted_after_latch_before_replay")
        self.assertEqual((s["outcome"], s["evidence"]), ("latched_not_collected", "claimable_latched"))

    def test_interrupted_mid_claim_still_reports_verified_claim(self):
        _, s = one("interrupted_mid_claim")
        self.assertEqual((s["outcome"], s["status"]), ("claim_verified", "interrupted"))

    def test_pause_in_results_resets_the_streak_and_the_summary_shows_it(self):
        _, s = one("interrupted_by_pause_in_results")
        self.assertEqual(s["longest_streak"], "1")
        self.assertEqual(s["evidence"], "claimable_seen_once")

    def test_stop_during_navigation_after_one_sighting(self):
        _, s = one("interrupted_by_stop")
        self.assertEqual((s["evidence"], s["outcome"]), ("claimable_seen_once", "not_latched"))


class SpaceTextTests(unittest.TestCase):
    LEGACY = "original SPACE template score=0.990"

    def spaces(self, name):
        return [r["details"] for r in cs.run(name).events if r["intent"] == "space" and r["status"] == "attempt"]

    def test_legacy_prefix_is_preserved_exactly_and_suffix_is_appended(self):
        for name in cs.SCENARIOS:
            for text in self.spaces(name):
                with self.subTest(name):
                    self.assertTrue(text.startswith(self.LEGACY + " ["), text)
                    self.assertTrue(text.endswith("]"))

    def test_suffix_shows_streak_latch_and_card_state(self):
        self.assertEqual(self.spaces("card_at_second_eligible_sample")[0],
                         self.LEGACY + " [latch_streak=1/2; latched=no; card=available]")
        self.assertEqual(self.spaces("no_card")[0], self.LEGACY + " [latch_streak=0/2; latched=no; card=absent]")
        self.assertEqual(self.spaces("progress_only_card")[0],
                         self.LEGACY + " [latch_streak=0/2; latched=no; card=not_confirmed]")
        self.assertEqual(self.spaces("rc2_success_shape")[1],
                         self.LEGACY + " [latch_streak=2/2; latched=yes; card=not_evaluated:latched]")

    def test_chrono_off_is_labelled_not_blank(self):
        self.assertEqual(self.spaces("chrono_disabled")[0], self.LEGACY + " [chrono=off]")

    def test_csv_schema_unchanged_and_no_comma_splits(self):
        for name in ("full_claim", "single_sighting_missed", "interrupted_by_stop"):
            f = cs.run(name)
            for r in f.events:
                with self.subTest((name, r["status"])):
                    self.assertEqual(set(r), {"seconds", "match", "intent", "status", "details"})
        for r in summary_rows(cs.run("interrupted_by_focus_loss")):
            self.assertNotIn(",", r["details"])


class TrackerUnitTests(unittest.TestCase):
    @staticmethod
    def o(card, heading=None, claim=None):
        return cs.obs(card, heading=heading, claim=claim)

    def test_fresh_tracker(self):
        d = ChronoMatchDiagnostics(3)
        self.assertEqual((d.evidence(), d.outcome()), ("not_evaluated", "not_latched"))
        self.assertIn("card=not_evaluated:no_tick_yet", d.space_text())
        self.assertIn("eligible=0", d.summary("session_end", "x"))

    def test_best_scores_and_first_times(self):
        d = ChronoMatchDiagnostics(1)
        d.tick(1.0, True, self.o("absent", .5), 0, False)
        d.tick(1.5, True, self.o("not_confirmed", .9, .4), 0, False)
        d.tick(2.0, True, self.o("available", .85, .75), 1, False)
        d.tick(2.5, True, self.o("not_confirmed", .88, .6), 0, False)
        self.assertEqual((d.heading_best, d.message_best), (.9, .75))
        self.assertEqual((d.first_recognized, d.first_claimable, d.longest_streak), (1.5, 2.0, 1))
        self.assertEqual(d.evidence(), "claimable_seen_once")

    def test_unknown_card_state_counts_as_absent(self):
        d = ChronoMatchDiagnostics(1)
        d.tick(1.0, True, self.o("weird"), 0, False)
        self.assertEqual(d.states["absent"], 1)

    def test_latched_ticks_without_observation_are_not_evaluations(self):
        d = ChronoMatchDiagnostics(1)
        d.tick(1.0, True, self.o("available", .97, .9), 1, False)
        d.tick(1.5, True, self.o("available", .97, .9), 2, True)
        d.note_latched(1.5)
        d.tick(2.0, True, None, 2, True)
        self.assertEqual((d.eligible, d.evaluated), (3, 2))
        self.assertTrue(d.space_text().endswith("card=not_evaluated:latched]"))
        self.assertEqual(d.evidence(), "claimable_latched")

    def test_ineligible_tick_is_labelled(self):
        d = ChronoMatchDiagnostics(1)
        d.tick(1.0, False, None, 0, False)
        self.assertTrue(d.space_text().endswith("card=not_evaluated:ineligible_frame]"))
        self.assertEqual(d.evidence(), "not_evaluated")

    def test_outcome_precedence(self):
        d = ChronoMatchDiagnostics(1)
        d.note_latched(1.0)
        self.assertEqual(d.outcome(), "latched_not_collected")
        d.note_begin(2.0)
        self.assertEqual(d.outcome(), "collection_incomplete")
        d.note_claim_verified(3.0)
        self.assertEqual(d.outcome(), "claim_verified")

    def test_first_times_are_not_overwritten(self):
        d = ChronoMatchDiagnostics(1)
        d.note_latched(1.0)
        d.note_latched(2.0)
        d.note_begin(3.0)
        d.note_begin(4.0)
        self.assertEqual((d.latched_at, d.began_at), (1.0, 3.0))

    def test_deferred_counts_and_clears_the_latched_flag(self):
        d = ChronoMatchDiagnostics(1)
        d.tick(1.0, True, None, 2, True)
        d.note_deferred(1.5)
        self.assertEqual(d.deferred, 1)
        self.assertIn("latched=no", d.space_text())

    def test_end_reason_is_sanitized(self):
        s = ChronoMatchDiagnostics(1).summary("session_end", "STOPPED: a, b; c\n d")
        self.assertNotIn(",", s)
        self.assertEqual(s.count("end_reason="), 1)
        self.assertNotIn("\n", s)

    def test_completed_versus_interrupted(self):
        for ended, status in (("replay", "completed"), ("chrono_flow_done", "completed"),
                              ("session_end", "interrupted"), ("next_match", "interrupted")):
            self.assertIn(f"status={status}", ChronoMatchDiagnostics(1).summary(ended))

    def test_summary_never_contains_commas(self):
        d = ChronoMatchDiagnostics(1)
        d.tick(1.0, True, self.o("available", .97, .93), 1, False)
        d.note_space(1.0)
        self.assertNotIn(",", d.summary("replay"))

    def test_observation_without_scores_attribute_is_tolerated(self):
        d = ChronoMatchDiagnostics(1)
        d.tick(1.0, True, NS(card="absent"), 0, False)
        self.assertEqual((d.heading_best, d.message_best), (None, None))


if __name__ == "__main__":
    unittest.main()
