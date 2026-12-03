"""D-A1-1: a shop visit must be filed under the match it happened in, and uncertain attribution must stay distinguishable.

The runtime's match number advances late (only when it is ready to press F), so a visit made while the next match is loading used
to carry the old number. The observer now also follows the screens, and every row says how its number was reached.
"""
import unittest

from tests.test_arcana_observer import Harness

SHOP, OTHER = "blessing_shop", "unknown"
POST = ["progression", "progression", "results", "results", "final_summary", "final_summary"]


class Case(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.addCleanup(self.h.cleanup)

    def go(self, screens, match=1):
        for screen in screens:
            self.h.feed(screen, match=match)

    def visits(self):
        return [(r["visit"], r["match"], r["visit_in_match"], r["runtime_match"], r["attribution"])
                for r in self.h.events("visit_open")]

    def match_one_with_a_visit(self):
        self.go([OTHER] + [SHOP] * 2 + [OTHER] * 2)


class AttributionTests(Case):
    def test_the_defect_a_visit_while_the_next_match_loads_is_filed_under_the_next_match(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2 + ["map_loading"] * 2)         # the runtime counter is still 1
        self.go([SHOP] * 2 + [OTHER] * 2)
        self.assertEqual(self.visits(), [("1", "1", "1", "1", "session_start"), ("2", "2", "1", "1", "screen_only")])
        change = self.h.events("match_change")[0]
        self.assertIn("from=1;to=2;visits_in_previous=1;source=screen:match_found", change["detail"])

    def test_the_runtime_catching_up_confirms_it_and_says_which_visits(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2)
        self.go([SHOP] * 2 + [OTHER] * 2)
        self.go([OTHER] * 2, match=2)                                      # the runtime counter reaches 2
        confirmed = self.h.events("attribution_confirmed")
        self.assertEqual(len(confirmed), 1)
        self.assertEqual(confirmed[0]["detail"], "match=2;visits_in_match=1")
        self.assertEqual(len(self.h.events("match_change")), 1)            # no second match_change
        self.go([SHOP] * 2 + [OTHER] * 2, match=2)
        self.assertEqual([v[4] for v in self.visits()], ["session_start", "screen_only", "verified"])

    def test_a_visit_before_the_results_screens_stays_in_the_old_match(self):
        self.match_one_with_a_visit()
        self.go([SHOP] * 2 + [OTHER] * 2)
        self.go(POST)
        self.assertEqual([v[1] for v in self.visits()], ["1", "1"])
        self.assertEqual(self.h.events("match_change"), [])

    def test_a_match_that_never_gets_a_runtime_confirmation_stays_screen_only(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2 + [SHOP] * 2 + [OTHER] * 6)
        self.h.obs.finish(self.h.t, "x")
        self.assertEqual(self.h.events("attribution_confirmed"), [])
        self.assertEqual(self.visits()[1][4], "screen_only")
        self.assertIn("attribution=1:session_start,2:screen_only", self.h.events("session_summary")[0]["detail"])

    def test_the_summary_reports_every_match_and_its_basis_after_confirmation(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2 + [SHOP] * 2 + [OTHER] * 2)
        self.go([OTHER] * 2, match=2)
        self.h.obs.finish(self.h.t, "x")
        summary = self.h.events("session_summary")[0]["detail"]
        self.assertIn("per_match=1:1,2:1", summary)
        self.assertIn("attribution=1:session_start,2:verified", summary)

    def test_the_boundary_screens_of_the_next_match_are_now_logged_under_it(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2 + ["map_loading"] * 2 + ["hero_selection"] * 2)
        firsts = [(r["match"], r["detail"]) for r in self.h.events("screen_first")]
        self.assertEqual(firsts[-3:], [("2", "match_found"), ("2", "map_loading"), ("2", "hero_selection")])

    def test_one_new_match_per_post_match_period(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2 + ["map_loading"] * 2 + ["hero_selection"] * 2 + ["preparation"] * 3)
        self.assertEqual(len(self.h.events("match_change")), 1)

    def test_hero_selection_at_the_start_of_a_session_does_not_advance_the_match(self):
        self.go(["map_loading"] * 2 + ["hero_selection"] * 2 + ["preparation"] * 2 + [SHOP] * 2)
        self.assertEqual(self.h.events("match_change"), [])
        self.assertEqual(self.visits()[0][1], "1")

    def test_a_victory_banner_or_mvp_alone_is_not_a_finished_match(self):
        self.go(["victory_banner"] * 3 + ["mvp"] * 3 + ["match_found"] * 3)
        self.assertEqual(self.h.events("match_change"), [])

    def test_a_single_sample_is_not_a_boundary(self):
        self.go(POST + ["match_found", OTHER, "match_found", OTHER])
        self.assertEqual(self.h.events("match_change"), [])

    def test_a_single_results_sample_is_not_a_finished_match(self):
        self.go(["results", OTHER, "results", OTHER] + ["match_found"] * 3)
        self.assertEqual(self.h.events("match_change"), [])

    def test_map_loading_or_hero_selection_alone_also_start_the_next_match(self):
        for screen in ("map_loading", "hero_selection"):
            h = Harness()
            self.addCleanup(h.cleanup)
            for s in POST + [screen] * 2:
                h.feed(s)
            self.assertEqual(len(h.events("match_change")), 1, screen)

    def test_a_boundary_screen_seen_once_before_a_pause_and_once_after_is_not_confirmed(self):
        self.go(POST + ["match_found"])
        self.h.obs.note_pause(self.h.t)
        self.go(["match_found"])
        self.assertEqual(self.h.events("match_change"), [])

    def test_the_confirmation_names_only_the_visits_of_that_match(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2 + [SHOP] * 2 + [OTHER] * 2)      # match 2: one visit, screen evidence only
        self.go(["preparation"] * 2)
        self.go(POST + ["match_found"] * 2 + [SHOP] * 2 + [OTHER] * 2)      # match 3: one visit
        self.go([OTHER], match=3)
        confirmed = self.h.events("attribution_confirmed")
        self.assertEqual([r["detail"] for r in confirmed], ["match=3;visits_in_match=1"])

    def test_results_still_visible_behind_match_found_do_not_start_a_second_match(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2 + ["results"] * 2 + ["map_loading"] * 2 + ["hero_selection"] * 2)
        self.assertEqual(len(self.h.events("match_change")), 1)

    def test_a_match_that_really_begins_can_end_and_the_next_one_is_found(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2 + ["results"] * 2 + ["map_loading"] * 2 + ["preparation"] * 2)
        self.go(POST + ["match_found"] * 2)
        self.assertEqual([r["detail"][:22] for r in self.h.events("match_change")],
                         ["from=1;to=2;visits_in_", "from=2;to=3;visits_in_"])

    def test_without_a_seen_preparation_a_later_match_is_left_to_the_runtime_and_flagged(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2)                                # match 2 declared, its preparation never classified
        self.go(POST + ["match_found"] * 2)                                # not counted: match 2 was never seen to begin
        self.assertEqual(len(self.h.events("match_change")), 1)
        self.go([OTHER] * 2, match=2)
        self.go([OTHER] * 2, match=3)
        changes = self.h.events("match_change")
        self.assertIn("source=runtime", changes[-1]["detail"])
        self.go([SHOP] * 2 + [OTHER] * 2, match=3)
        self.assertEqual(self.visits()[-1][1:], ("3", "1", "3", "runtime_only"))

    def test_the_post_match_evidence_survives_a_pause(self):
        self.go(POST)
        self.h.obs.note_pause(self.h.t)
        self.go(["match_found"] * 2)
        self.assertEqual(len(self.h.events("match_change")), 1)

    def test_a_visit_still_open_when_a_new_match_is_recognised_is_closed_under_the_old_match(self):
        self.go(POST + [SHOP] * 3)
        self.h.obs.feed(self.h.t, 1, type("R", (), {"screen": "match_found"})(), {})
        self.h.t += self.h.step
        self.go(["match_found"])
        closed = self.h.events("visit_close")
        self.assertEqual(len(closed), 1)
        self.assertEqual((closed[0]["match"], "match_changed" in closed[0]["detail"]), ("1", True))


class FallbackTests(Case):
    def test_a_missed_boundary_falls_back_to_the_runtime_and_says_so(self):
        self.match_one_with_a_visit()
        self.go([OTHER] * 2, match=2)                                      # no boundary screen was classified
        self.go([SHOP] * 2 + [OTHER] * 2, match=2)
        self.assertEqual(self.visits()[1], ("2", "2", "1", "2", "runtime_only"))
        self.assertIn("source=runtime", self.h.events("match_change")[0]["detail"])
        self.assertEqual(self.h.events("attribution_confirmed"), [])

    def test_a_match_the_runtime_started_can_still_end_and_the_next_one_is_found_by_its_screens(self):
        self.match_one_with_a_visit()
        self.go([OTHER] * 2, match=2)                                      # the runtime counted match 2 (it was in preparation)
        self.go(POST + ["match_found"] * 2, match=2)
        self.assertEqual([r["detail"][:22] for r in self.h.events("match_change")],
                         ["from=1;to=2;visits_in_", "from=2;to=3;visits_in_"])

    def test_the_runtime_overtaking_a_declared_match_also_marks_it_as_begun(self):
        self.match_one_with_a_visit()
        self.go(POST + ["match_found"] * 2)                                # observer: match 2, not yet seen to begin
        self.go([OTHER] * 2, match=3)                                      # the runtime is already further on
        self.go(POST + ["match_found"] * 2, match=3)
        self.assertEqual(len(self.h.events("match_change")), 3)

    def test_a_fallback_match_is_not_promoted_by_later_agreement(self):
        self.match_one_with_a_visit()
        self.go([OTHER] * 2, match=2)
        self.go([SHOP] * 2 + [OTHER] * 2, match=2)
        self.go([SHOP] * 2 + [OTHER] * 2, match=2)
        self.assertEqual([v[4] for v in self.visits()], ["session_start", "runtime_only", "runtime_only"])

    def test_a_runtime_that_moves_before_the_boundary_is_confirmed_is_not_counted_twice(self):
        self.match_one_with_a_visit()
        self.go([OTHER] * 2, match=2)
        self.go(POST, match=2)
        self.go(["match_found"] * 2, match=3)                              # the runtime moved first this time
        self.assertEqual([r["detail"][-14:] for r in self.h.events("match_change")][-1], "source=runtime")
        self.assertEqual(len(self.h.events("match_change")), 2)
        self.assertEqual(self.h.rows()[-1]["match"], "3")

    def test_a_runtime_jump_of_two_is_flagged_once(self):
        self.go([OTHER] * 2, match=1)
        self.go([OTHER] * 4, match=3)
        mismatches = self.h.events("match_counter_mismatch")
        self.assertEqual(len(mismatches), 1)
        self.assertEqual(mismatches[0]["detail"], "runtime_jumped_from=1;to=3")

    def test_an_observer_two_matches_ahead_of_the_runtime_is_flagged_once(self):
        self.match_one_with_a_visit()
        for _ in range(3):
            self.go(POST + ["match_found"] * 2 + ["preparation"] * 2)
        mismatches = self.h.events("match_counter_mismatch")
        self.assertEqual(len(mismatches), 1)
        self.assertEqual(mismatches[0]["detail"], "observer=3;runtime=1")
        self.assertEqual(self.h.rows()[-1]["attribution"], "screen_only")


class NoRuntimeTests(Case):
    """Offline replay has no runtime counter: the number follows the screens, nothing is ever called verified."""

    def test_without_a_runtime_number_the_screens_alone_count_and_nothing_is_verified(self):
        for screen in [SHOP] * 2 + [OTHER] * 2 + POST + ["match_found"] * 2 + [SHOP] * 2 + [OTHER] * 2:
            self.h.obs.feed(self.h.t, None, type("R", (), {"screen": screen})(), {})
            self.h.t += self.h.step
        self.assertEqual([(v[1], v[3], v[4]) for v in self.visits()], [("1", "", "session_start"), ("2", "", "screen_only")])
        self.assertEqual(self.h.events("match_counter_mismatch"), [])


if __name__ == "__main__":
    unittest.main()
