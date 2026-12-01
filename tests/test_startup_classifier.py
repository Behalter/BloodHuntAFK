"""Feature #7 (screen-aware startup): offline classifier, observer, dry-run policy and adoption plan.

Rows are built with the real `combine()`, so the labels are exactly what the runtime would hand over. The
module under test is read-only: a test pins that it imports no capture, input or runtime code and that the
runtime does not import it.
"""
import re
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from scripts.lifecycle_timeline import combine
from scripts import startup_classifier as sc

ROOT = Path(__file__).resolve().parent.parent

# state -> (phase, rune, screen, markers)
ROWS = {
    sc.PREPARATION: ("preparation", "ready", "unknown", ()),
    sc.COMBAT: ("combat", "ready", "unknown", ()),
    sc.MATCH_ENDING: ("match_ending", "unknown", "unknown", ()),
    sc.POST_MATCH: ("post_match", "unknown", "unknown", ()),
    sc.VICTORY_BANNER: ("unknown", "unknown", "victory_banner", ("victory_banner",)),
    sc.MVP: ("unknown", "unknown", "mvp", ("mvp",)),
    sc.PROGRESSION: ("unknown", "unknown", "progression", ("acquired", "victory_header")),
    sc.RESULTS: ("unknown", "unknown", "results", ("victory_header",)),
    sc.FINAL_SUMMARY: ("unknown", "unknown", "final_summary", ("summary", "victory_header")),
    sc.MATCH_FOUND: ("unknown", "unknown", "match_found", ("match_found",)),
    sc.MAP_LOADING: ("unknown", "unknown", "map_loading", ("map_title",)),
    sc.HERO_SELECTION: ("unknown", "unknown", "hero_selection", ("hero_mode",)),
    sc.BLESSING_SHOP: ("unknown", "unknown", "blessing_shop", ("shop",)),
    sc.UNKNOWN: ("unknown", "unknown", "unknown", ()),
}


def row(state, t=0.):
    phase, rune, screen, markers = ROWS[state]
    return combine(t, phase, rune, screen, markers)


def chrono(card="absent", event="absent", lobby=False, popup=False, solo=False):
    return NS(card=card, event=event, lobby=lobby, reward_popup=popup, scores={}, solo_verified=solo)


def feed(observer, states, start=0., step=.5, chrono_obs=None):
    result = None
    for i, s in enumerate(states):
        result = observer.feed(start + i * step, row(s) if isinstance(s, str) else s, chrono_obs)
    return result


class FrameStateTests(unittest.TestCase):
    def test_every_runtime_label_maps_to_its_state(self):
        for state in ROWS:
            with self.subTest(state):
                self.assertEqual(sc.classify_frame(row(state)).state, state)

    def test_lobby_and_event_page_need_the_chrono_detector(self):
        self.assertEqual(sc.classify_frame(row(sc.UNKNOWN)).state, sc.UNKNOWN)
        f = sc.classify_frame(row(sc.UNKNOWN), chrono(lobby=True, solo=True))
        self.assertEqual(f.state, sc.LOBBY)
        self.assertIn("solo_verified", f.evidence)
        self.assertEqual(sc.classify_frame(row(sc.UNKNOWN), chrono(event="claim_candidate")).state, sc.CHRONO_EVENT)
        self.assertEqual(sc.classify_frame(row(sc.UNKNOWN), chrono(event="empty", popup=True)).state, sc.CHRONO_EVENT)
        self.assertEqual(sc.classify_frame(row(sc.UNKNOWN), chrono(popup=True)).state, sc.CHRONO_EVENT)

    def test_conflicts_are_never_resolved_silently(self):
        # marker present but the phase detector disagrees
        bad = combine(0., "combat", "ready", "mvp", ("mvp",))
        self.assertEqual(sc.classify_frame(bad).state, sc.CONFLICT)
        self.assertIn("classifier_disagreement", sc.classify_frame(bad).conflicts)
        # markers with no resolvable screen
        unresolved = combine(0., "unknown", "unknown", "unknown", ("summary",))
        self.assertEqual(sc.classify_frame(unresolved).state, sc.CONFLICT)
        # lobby and event page at once
        both = sc.classify_frame(row(sc.UNKNOWN), chrono(lobby=True, event="empty"))
        self.assertEqual((both.state, both.conflicts), (sc.CONFLICT, ("lobby_and_event_page",)))
        # menu evidence while the game says it is in a match or results
        for s in (sc.COMBAT, sc.PREPARATION, sc.RESULTS, sc.FINAL_SUMMARY):
            with self.subTest(s):
                self.assertEqual(sc.classify_frame(row(s), chrono(lobby=True)).state, sc.CONFLICT)
                self.assertEqual(sc.classify_frame(row(s), chrono(event="empty")).state, sc.CONFLICT)

    def test_a_claimable_card_counts_only_on_latch_feeding_screens(self):
        card = chrono(card="available")
        for s in ROWS:
            expected = s in (sc.PROGRESSION, sc.RESULTS)
            with self.subTest(s):
                self.assertEqual(sc.classify_frame(row(s), card).chrono_card, expected)

    def test_not_confirmed_card_is_not_a_claimable_card(self):
        self.assertFalse(sc.classify_frame(row(sc.RESULTS), chrono(card="not_confirmed")).chrono_card)

    def test_state_tables_are_complete_and_consistent(self):
        self.assertEqual(set(sc.ALL_STATES), set(sc.POLICY))
        self.assertEqual(set(sc.ALL_STATES), set(sc.FAMILY))
        self.assertEqual(len(sc.ALL_STATES), len(set(sc.ALL_STATES)))
        self.assertTrue(set(sc.CHRONO_WINDOW) < set(sc.POST_MATCH_SCREENS))
        self.assertNotIn(sc.FINAL_SUMMARY, sc.CHRONO_WINDOW)


class ObserverTests(unittest.TestCase):
    def test_needs_three_samples_spanning_one_second(self):
        o = sc.StartupObserver()
        a = o.feed(0., row(sc.PREPARATION))
        self.assertFalse(a.stable)
        a = o.feed(.5, row(sc.PREPARATION))
        self.assertFalse(a.stable)
        a = o.feed(1., row(sc.PREPARATION))
        self.assertTrue(a.stable)
        self.assertEqual((a.state, a.samples, a.span), (sc.PREPARATION, 3, 1.))

    def test_three_fast_samples_are_not_enough(self):
        o = sc.StartupObserver()
        a = feed(o, [sc.COMBAT] * 3, step=.1)
        self.assertFalse(a.stable)

    def test_two_sparse_samples_are_not_enough_even_if_they_span_a_second(self):
        a = feed(sc.StartupObserver(), [sc.COMBAT] * 2, step=1.5)
        self.assertEqual((a.samples, a.stable), (2, False))

    def test_a_state_change_restarts_the_run(self):
        o = sc.StartupObserver()
        a = feed(o, [sc.PREPARATION, sc.PREPARATION, sc.COMBAT])
        self.assertEqual((a.state, a.samples, a.stable), (sc.COMBAT, 1, False))

    def test_post_match_screens_settle_as_one_family(self):
        o = sc.StartupObserver()
        a = feed(o, [sc.VICTORY_BANNER, sc.MVP, sc.PROGRESSION, sc.RESULTS])
        self.assertTrue(a.stable)
        self.assertEqual((a.state, a.family), (sc.RESULTS, "post_match"))

    def test_post_match_family_does_not_absorb_other_families(self):
        o = sc.StartupObserver()
        a = feed(o, [sc.MVP, sc.MVP, sc.MATCH_FOUND])
        self.assertEqual((a.state, a.samples), (sc.MATCH_FOUND, 1))

    def test_unknown_interleaved_restarts_the_run(self):
        o = sc.StartupObserver()
        a = feed(o, [sc.MVP, sc.MVP, sc.UNKNOWN, sc.MVP])
        self.assertEqual((a.state, a.samples, a.stable), (sc.MVP, 1, False))

    def test_a_long_gap_or_clock_reset_restarts_the_window(self):
        o = sc.StartupObserver()
        feed(o, [sc.COMBAT, sc.COMBAT])
        a = o.feed(10., row(sc.COMBAT))
        self.assertEqual(a.samples, 1)
        a = o.feed(2., row(sc.COMBAT))
        self.assertEqual(a.samples, 1)

    def test_conflict_is_never_stable(self):
        o = sc.StartupObserver()
        bad = combine(0., "combat", "ready", "mvp", ("mvp",))
        a = feed(o, [bad] * 6)
        self.assertEqual((a.state, a.stable), (sc.CONFLICT, False))
        self.assertIn("classifier_disagreement", a.reason)

    def test_stable_unknown_is_reported_as_stable_unknown(self):
        a = feed(sc.StartupObserver(), [sc.UNKNOWN] * 4)
        self.assertEqual((a.state, a.stable), (sc.UNKNOWN, True))

    def test_flapping_between_screens_never_settles(self):
        a = feed(sc.StartupObserver(), [sc.COMBAT, sc.PREPARATION] * 6)
        self.assertFalse(a.stable)

    def test_card_seen_persists_after_the_screen_changes(self):
        o = sc.StartupObserver()
        o.feed(0., row(sc.RESULTS), chrono(card="available"))
        a = feed(o, [sc.FINAL_SUMMARY] * 4, start=.5)
        self.assertTrue(a.chrono_card_seen)

    def test_visible_rune_is_remembered_from_match_screens_only(self):
        o = sc.StartupObserver()
        feed(o, [sc.COMBAT])
        a = feed(o, [sc.MVP] * 3, start=.5)
        self.assertEqual(a.visible_rune, "ready")


class ProposalTests(unittest.TestCase):
    def settled(self, state, chrono_obs=None, n=4):
        return feed(sc.StartupObserver(), [state] * n, chrono_obs=chrono_obs)

    def test_no_state_and_no_proposal_sends_input_in_this_phase(self):
        for state, pol in sc.POLICY.items():
            self.assertFalse(pol.sends_input, state)
        for state in ROWS:
            for enabled in (False, True):
                self.assertFalse(sc.propose(self.settled(state), enabled).sends_input, state)

    def test_unsettled_states_only_wait(self):
        a = feed(sc.StartupObserver(), [sc.PREPARATION])
        p = sc.propose(a)
        self.assertEqual((p.action, p.ready), ("wait", False))

    def test_hold_states_are_never_ready(self):
        for state in (sc.UNKNOWN, sc.BLESSING_SHOP):
            p = sc.propose(self.settled(state))
            self.assertEqual((p.action, p.ready), ("hold", False), state)
        for obs in (chrono(lobby=True), chrono(event="claim_candidate")):
            a = self.settled(sc.UNKNOWN, obs)
            self.assertEqual(sc.propose(a).action, "hold")
        conflict = feed(sc.StartupObserver(), [combine(0., "combat", "ready", "mvp", ("mvp",))] * 5)
        self.assertEqual(sc.propose(conflict).action, "hold")

    def test_every_hold_names_a_failure_path_and_every_action_names_its_acknowledgement(self):
        for state, pol in sc.POLICY.items():
            with self.subTest(state):
                self.assertTrue(pol.requires and pol.on_failure)
                self.assertTrue(pol.acknowledged_by)

    def test_settled_states_propose_their_policy_action(self):
        expected = {sc.PREPARATION: "arm_when_ready", sc.COMBAT: "adopt_running_match", sc.MVP: "adopt_closeout",
                    sc.RESULTS: "adopt_closeout", sc.FINAL_SUMMARY: "guarded_replay_future",
                    sc.MATCH_FOUND: "adopt_transition", sc.HERO_SELECTION: "adopt_transition"}
        for state, action in expected.items():
            with self.subTest(state):
                p = sc.propose(self.settled(state))
                self.assertEqual((p.action, p.ready), (action, True))

    def test_combat_without_a_visible_rune_waits(self):
        no_rune = combine(0., "combat", "unknown", "unknown", ())
        a = feed(sc.StartupObserver(), [no_rune] * 5)
        self.assertEqual(a.state, sc.COMBAT)
        p = sc.propose(a)
        self.assertEqual((p.action, p.ready), ("wait", False))

    def test_chrono_priority_applies_to_the_card_window_when_enabled(self):
        for state in sc.CHRONO_WINDOW:
            with self.subTest(state):
                on = sc.propose(self.settled(state), True)
                off = sc.propose(self.settled(state), False)
                self.assertTrue(on.chrono_priority)
                self.assertIn("latch", on.chrono_note)
                self.assertFalse(off.chrono_priority)
                self.assertEqual(off.chrono_note, "")

    def test_summary_start_is_flagged_as_after_the_card_window(self):
        p = sc.propose(self.settled(sc.FINAL_SUMMARY), True)
        self.assertTrue(p.chrono_priority)
        self.assertIn("chrono_window_unobserved", p.chrono_note)

    def test_other_states_have_no_chrono_priority(self):
        for state in (sc.PREPARATION, sc.COMBAT, sc.MATCH_FOUND, sc.HERO_SELECTION, sc.UNKNOWN):
            self.assertFalse(sc.propose(self.settled(state), True).chrono_priority, state)


class PmDecisionTests(unittest.TestCase):
    """PM decisions of Feature #7 phases B and C."""

    @staticmethod
    def summary_after(states, chrono_enabled):
        a = feed(sc.StartupObserver(), states)
        return a, sc.propose(a, chrono_enabled)

    def test_final_summary_with_chrono_on_and_the_window_unobserved_holds_for_the_operator(self):
        a, p = self.summary_after([sc.FINAL_SUMMARY] * 4, True)
        self.assertEqual(a.window_coverage, "unobserved")
        self.assertEqual((p.action, p.ready, p.chrono_priority), ("hold_for_operator", False, True))
        self.assertIn("chrono_window_unobserved", p.abstain)

    def test_final_summary_with_chrono_on_and_the_window_fully_observed_follows_the_normal_closeout(self):
        a, p = self.summary_after([sc.MVP, sc.MVP, sc.RESULTS, sc.RESULTS, sc.RESULTS] + [sc.FINAL_SUMMARY] * 3, True)
        self.assertEqual(a.window_coverage, "full")
        self.assertEqual((p.action, p.ready, p.abstain), ("adopt_closeout_summary", True, ""))

    def test_final_summary_with_chrono_off_is_a_future_guarded_replay(self):
        _, p = self.summary_after([sc.FINAL_SUMMARY] * 4, False)
        self.assertEqual((p.action, p.ready, p.chrono_priority, p.sends_input), ("guarded_replay_future", True, False, False))
        self.assertIn("active One More Round", p.requires)

    def test_the_window_is_not_observed_by_menu_or_transition_screens(self):
        a = feed(sc.StartupObserver(), [sc.MATCH_FOUND, sc.MATCH_FOUND, sc.FINAL_SUMMARY, sc.FINAL_SUMMARY, sc.FINAL_SUMMARY])
        self.assertEqual(a.window_coverage, "unobserved")

    def test_an_adopted_match_is_adopted_partial_never_fully_managed(self):
        for state in (sc.COMBAT, sc.MVP, sc.RESULTS, sc.FINAL_SUMMARY, sc.MATCH_FOUND):
            o = sc.StartupObserver()
            a = feed(o, [state] * 4)
            plan = sc.adoption_plan(a, o.rune_run)
            with self.subTest(state):
                self.assertTrue(plan.adopt)
                self.assertEqual(plan.flags["match_status"], "adopted_partial")
                self.assertEqual(plan.counters["fully_managed_matches"], 0)
                self.assertEqual(plan.counters["verified_victories"], 0)
                self.assertFalse(plan.flags["victory_verified"])

    def test_a_normal_arm_is_fully_managed(self):
        plan = sc.adoption_plan(feed(sc.StartupObserver(), [sc.PREPARATION] * 4))
        self.assertEqual(plan.flags["match_status"], "fully_managed")

    def test_verified_victory_is_reported_separately_from_full_management(self):
        self.assertEqual(sc.report_class(False, True), "fully_managed")
        self.assertEqual(sc.report_class(False, False), "fully_managed")
        self.assertEqual(sc.report_class(True, False), "adopted_partial")
        self.assertEqual(sc.report_class(True, True), "adopted_partial_verified_victory")
        self.assertNotEqual(sc.report_class(True, True), sc.report_class(False, True))

    def test_lobby_start_lists_every_pm_condition_and_is_not_implemented(self):
        o = sc.StartupObserver()
        a = feed(o, [sc.UNKNOWN] * 4, chrono_obs=chrono(lobby=True, solo=True))
        p = sc.propose(a)
        self.assertEqual((a.state, p.action, p.ready, p.sends_input, p.start_candidate), (sc.LOBBY, "hold", False, False, True))
        self.assertIn("lobby_start_not_implemented", p.abstain)
        for condition in ("verified Blood Hunt mode", "an actionable Start control", "party and matchmaking state",
                          "safe focus and input", "one bounded click", "match_found or map_loading",
                          "preserve the selected Nightmare difficulty"):
            self.assertIn(condition, p.chrono_note)
        self.assertNotIn("Nightmare 1", p.chrono_note)                      # not a requirement

    def test_lobby_without_solo_verification_is_not_a_start_candidate(self):
        a = feed(sc.StartupObserver(), [sc.UNKNOWN] * 4, chrono_obs=chrono(lobby=True, solo=False))
        p = sc.propose(a)
        self.assertFalse(p.start_candidate)
        self.assertIn("solo Blood Hunt not verified", p.abstain)

    def test_cue_is_evidence_only_and_never_changes_the_state(self):
        for cue in ("black", "anything"):
            f = sc.classify_frame(row(sc.UNKNOWN), None, cue)
            self.assertEqual(f.state, sc.UNKNOWN)
            self.assertIn(f"cue={cue}", f.evidence)
        self.assertEqual(sc.classify_frame(row(sc.MVP), None, "black").state, sc.MVP)

    def test_every_abstention_has_a_reason(self):
        for state in ROWS:
            for enabled in (False, True):
                p = sc.propose(feed(sc.StartupObserver(), [state] * 4), enabled)
                if p.action in ("hold", "hold_for_operator", "wait"):
                    with self.subTest((state, enabled)):
                        self.assertTrue(p.abstain)
        self.assertTrue(sc.propose(feed(sc.StartupObserver(), [sc.PREPARATION]), False).abstain)


class CoverageTests(unittest.TestCase):
    """Chrono reward-window coverage: full, partial and unobserved are evidence, not a guess from the first screen."""

    @staticmethod
    def observe(states, step=.5, pause_at=None, gap_at=None):
        o = sc.StartupObserver()
        t = 0.
        a = None
        for i, s in enumerate(states):
            if pause_at == i:
                o.note_pause()
                t += 3
            if gap_at == i:
                t += 5
            a = o.feed(t, row(s) if isinstance(s, str) else s)
            t += step
        return a

    FULL = [sc.MVP, sc.MVP, sc.RESULTS, sc.RESULTS, sc.RESULTS, sc.FINAL_SUMMARY]

    def test_values_are_only_the_documented_ones(self):
        values = {self.observe(self.FULL[:n]).window_coverage for n in range(1, len(self.FULL) + 1)}
        self.assertLessEqual(values, {"n/a", "unobserved", "partial", "full"})

    def test_no_post_match_screen_is_not_applicable(self):
        self.assertEqual(self.observe([sc.COMBAT] * 4).window_coverage, "n/a")
        self.assertEqual(self.observe([sc.MATCH_FOUND] * 4).window_coverage, "n/a")

    def test_an_early_first_screen_alone_never_gives_full_coverage(self):
        for state in sc.EARLY_WINDOW:
            a = self.observe([state] * 6)
            with self.subTest(state):
                self.assertEqual((a.window_coverage, a.window_began), ("unobserved", "early"))

    def test_full_needs_the_whole_window_watched_and_then_seen_to_end(self):
        self.assertEqual(self.observe(self.FULL).window_coverage, "full")
        self.assertEqual(self.observe(self.FULL[:-1]).window_coverage, "partial")        # still on the results screen
        self.assertEqual(self.observe([sc.MVP, sc.RESULTS, sc.FINAL_SUMMARY]).window_coverage, "partial")  # 1 card sample

    def test_a_late_start_is_partial_and_a_summary_start_is_unobserved(self):
        for state in sc.CARD_SCREENS:
            a = self.observe([state] * 3 + [sc.FINAL_SUMMARY] * 3)
            with self.subTest(state):
                self.assertEqual((a.window_coverage, a.window_began), ("partial", "late"))
        a = self.observe([sc.FINAL_SUMMARY] * 4)
        self.assertEqual((a.window_coverage, a.window_began), ("unobserved", "summary"))

    def test_an_early_start_that_jumps_to_the_summary_never_saw_a_card_screen(self):
        self.assertEqual(self.observe([sc.MVP, sc.MVP, sc.FINAL_SUMMARY, sc.FINAL_SUMMARY]).window_coverage, "unobserved")
        self.assertEqual(self.observe([sc.MVP, sc.UNKNOWN, sc.UNKNOWN, sc.FINAL_SUMMARY]).window_coverage, "unobserved")

    def test_watching_the_match_end_from_combat_counts_as_a_full_start(self):
        a = self.observe([sc.COMBAT, sc.COMBAT, sc.MATCH_ENDING, sc.MVP, sc.RESULTS, sc.RESULTS, sc.FINAL_SUMMARY])
        self.assertEqual((a.window_coverage, a.window_began), ("full", "from_match"))

    def test_unknown_before_the_first_card_screen_does_not_break_continuity(self):
        a = self.observe([sc.MVP, sc.UNKNOWN, sc.RESULTS, sc.RESULTS, sc.RESULTS, sc.FINAL_SUMMARY])
        self.assertEqual(a.window_coverage, "full")

    def test_unknown_conflict_or_overlay_inside_the_card_screens_breaks_continuity(self):
        bad = combine(0., "combat", "ready", "mvp", ("mvp",))
        for hole in (sc.UNKNOWN, bad, sc.BLESSING_SHOP):
            a = self.observe([sc.MVP, sc.RESULTS, hole, sc.RESULTS, sc.RESULTS, sc.FINAL_SUMMARY])
            with self.subTest(hole if isinstance(hole, str) else "conflict"):
                self.assertEqual(a.window_coverage, "partial")

    def test_a_sampling_gap_inside_the_window_breaks_continuity_but_one_after_it_does_not(self):
        self.assertEqual(self.observe(self.FULL, gap_at=3).window_coverage, "partial")
        a = self.observe(self.FULL + [sc.FINAL_SUMMARY], gap_at=6)
        self.assertEqual(a.window_coverage, "full")

    def test_a_pause_inside_the_window_is_partial_and_one_before_it_is_not(self):
        self.assertEqual(self.observe(self.FULL, pause_at=3).window_coverage, "partial")
        a = self.observe([sc.COMBAT, sc.COMBAT, sc.MATCH_ENDING, sc.MVP, sc.RESULTS, sc.RESULTS, sc.FINAL_SUMMARY], pause_at=2)
        self.assertEqual(a.window_coverage, "full")                       # the pause fell before the window began

    def test_a_pause_between_combat_and_the_ending_loses_the_from_match_start_only(self):
        a = self.observe([sc.COMBAT, sc.COMBAT, sc.MATCH_ENDING, sc.MATCH_ENDING], pause_at=2)
        self.assertEqual(a.window_began, "early")

    def test_leaving_the_card_screens_for_a_known_state_ends_the_window(self):
        a = self.observe([sc.MVP, sc.RESULTS, sc.RESULTS, sc.MATCH_FOUND])
        self.assertEqual(a.window_coverage, "full")

    def test_results_that_flicker_with_mvp_still_count_and_the_window_can_reopen(self):
        a = self.observe([sc.MVP, sc.RESULTS, sc.MVP, sc.RESULTS, sc.FINAL_SUMMARY])
        self.assertEqual(a.window_coverage, "full")

    def test_a_new_match_resets_the_tracker(self):
        a = self.observe(self.FULL + [sc.COMBAT])
        self.assertEqual((a.window_coverage, a.window_began), ("n/a", ""))

    def test_the_summary_proposal_follows_coverage(self):
        for states, action, label in ((self.FULL + [sc.FINAL_SUMMARY] * 2, "adopt_closeout_summary", None),
                                      ([sc.RESULTS] * 3 + [sc.FINAL_SUMMARY] * 3, "hold_for_operator", "chrono_window_partial"),
                                      ([sc.FINAL_SUMMARY] * 4, "hold_for_operator", "chrono_window_unobserved")):
            a = self.observe(states)
            p = sc.propose(a, True)
            with self.subTest(label or "full"):
                self.assertEqual(p.action, action)
                if label:
                    self.assertIn(label, p.abstain)
                    self.assertIn(label, p.chrono_note)

    def test_hero_selection_proposal_names_the_missing_evidence(self):
        p = sc.propose(feed(sc.StartupObserver(), [sc.HERO_SELECTION] * 4), True)
        self.assertEqual(p.abstain, "hero_confirm_evidence_not_read_at_startup")
        for text in ("verified Thor portrait", "active Confirm button", "preserve the selected Nightmare difficulty"):
            self.assertIn(text, p.chrono_note)
        self.assertNotIn("Nightmare 1", p.chrono_note)
        self.assertFalse(p.sends_input)


class DifficultyPolicyTests(unittest.TestCase):
    """The game keeps whatever Nightmare difficulty the user selected; startup never requires, selects or changes one."""

    def test_the_policy_says_preserve_never_change_and_never_claim(self):
        text = sc.DIFFICULTY_POLICY
        for part in ("preserve the selected Nightmare difficulty", "never select, reset or change it",
                     "never require a particular one", "do not claim one was verified unless it was actually recognized"):
            self.assertIn(part, text)

    def test_no_policy_proposal_or_note_requires_nightmare_1(self):
        for state, pol in sc.POLICY.items():
            for text in (pol.requires, pol.acknowledged_by, pol.on_failure):
                with self.subTest((state, text[:30])):
                    self.assertNotIn("Nightmare 1", text)
        self.assertNotIn("Nightmare 1", sc.LOBBY_START_REQUIREMENTS)
        for state in ROWS:
            for enabled in (False, True):
                p = sc.propose(feed(sc.StartupObserver(), [state] * 4), enabled)
                for text in (p.chrono_note, p.abstain, p.reason, p.requires):
                    self.assertNotIn("Nightmare 1", text)

    def test_the_lobby_and_hero_requirements_carry_the_policy(self):
        self.assertIn(sc.DIFFICULTY_POLICY, sc.LOBBY_START_REQUIREMENTS)
        self.assertIn("never required", sc.POLICY[sc.HERO_SELECTION].requires)
        self.assertIn("never required", sc.POLICY[sc.LOBBY].requires)
        self.assertIn("actionable Start control", sc.POLICY[sc.LOBBY].requires)

    def test_a_lobby_observation_without_chrono_fields_classifies_the_lobby(self):
        """The standalone difficulty-agnostic detector's observation has only lobby and solo_verified."""
        for solo in (True, False):
            only_lobby = NS(lobby=True, solo_verified=solo)
            a = feed(sc.StartupObserver(), [sc.UNKNOWN] * 4, chrono_obs=only_lobby)
            with self.subTest(solo):
                self.assertEqual((a.state, a.lobby_solo), (sc.LOBBY, solo))

    def test_a_non_lobby_observation_without_chrono_fields_stays_unknown(self):
        a = feed(sc.StartupObserver(), [sc.UNKNOWN] * 4, chrono_obs=NS(lobby=False, solo_verified=False))
        self.assertEqual(a.state, sc.UNKNOWN)


class AdoptionTests(unittest.TestCase):
    def assess(self, state, n=4):
        o = sc.StartupObserver()
        a = feed(o, [state] * n)
        return a, o.rune_run

    def test_nothing_is_ever_invented(self):
        for state in ROWS:
            a, rune_run = self.assess(state)
            plan = sc.adoption_plan(a, rune_run)
            with self.subTest(state):
                self.assertTrue(all(v == 0 for v in plan.counters.values()), plan.counters)
                self.assertFalse(plan.flags["rune_history_known"])
                self.assertFalse(plan.flags["chrono_latched"])

    def test_unstable_state_adopts_nothing(self):
        a = feed(sc.StartupObserver(), [sc.COMBAT])
        self.assertFalse(sc.adoption_plan(a, 1).adopt)

    def test_mid_match_needs_a_visible_rune_run(self):
        a, rune_run = self.assess(sc.COMBAT)
        self.assertTrue(sc.adoption_plan(a, rune_run).adopt)
        self.assertFalse(sc.adoption_plan(a, 1).adopt)
        self.assertFalse(sc.adoption_plan(a, 0).adopt)

    def test_preparation_is_a_normal_arm_not_an_adoption(self):
        a, _ = self.assess(sc.PREPARATION)
        plan = sc.adoption_plan(a)
        self.assertTrue(plan.adopt)
        self.assertFalse(plan.flags["adopted"])

    def test_closeout_adoption_reports_coverage_evidence_never_the_first_screen(self):
        expected = {sc.MATCH_ENDING: "unobserved", sc.VICTORY_BANNER: "unobserved", sc.MVP: "unobserved",
                    sc.PROGRESSION: "partial", sc.RESULTS: "partial", sc.FINAL_SUMMARY: "unobserved"}
        for state, coverage in expected.items():
            a, _ = self.assess(state)
            plan = sc.adoption_plan(a)
            with self.subTest(state):
                self.assertTrue(plan.adopt)
                self.assertEqual(plan.flags["chrono_window"], coverage)
                self.assertNotIn("chrono_window_partial", plan.flags)
                self.assertNotIn("chrono_window_complete", plan.flags)

    def test_no_match_to_adopt_for_menus_overlays_and_unknown(self):
        for state in (sc.UNKNOWN, sc.BLESSING_SHOP):
            a, _ = self.assess(state)
            self.assertFalse(sc.adoption_plan(a).adopt, state)
        for obs in (chrono(lobby=True), chrono(event="empty")):
            a = feed(sc.StartupObserver(), [sc.UNKNOWN] * 4, chrono_obs=obs)
            self.assertFalse(sc.adoption_plan(a).adopt)

    def test_transition_screens_start_the_next_match_wait_without_counting_a_match(self):
        for state in sc.TRANSITION_SCREENS:
            a, _ = self.assess(state)
            plan = sc.adoption_plan(a)
            with self.subTest(state):
                self.assertTrue(plan.adopt)
                self.assertEqual(plan.counters["matches_completed"], 0)


class ReadOnlyGuaranteeTests(unittest.TestCase):
    def test_module_has_no_capture_input_or_runtime_imports(self):
        src = (ROOT / "scripts" / "startup_classifier.py").read_text(encoding="utf-8")
        imports = re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M)
        self.assertEqual(sorted(set(imports)), ["dataclasses"])
        for banned in ("winapi", "pyautogui", "keyboard", "mss", "ctypes", "subprocess", "inputs.press"):
            self.assertNotIn(banned, src)

    def test_runtime_does_not_import_the_startup_classifier(self):
        for path in list((ROOT / "bloodhunt").glob("*.py")) + [ROOT / "BloodHuntAFK.py"]:
            with self.subTest(path.name):
                self.assertNotIn("startup_classifier", path.read_text(encoding="utf-8"))


class SequenceTests(unittest.TestCase):
    """State sequences shaped like the two Nov 28 recordings (state names only, no frames)."""

    def test_start_in_the_middle_of_the_results_flow_keeps_chrono_priority(self):
        o = sc.StartupObserver()
        a = feed(o, [sc.MVP, sc.MVP, sc.PROGRESSION, sc.RESULTS], chrono_obs=chrono(card="available"))
        p = sc.propose(a, True)
        self.assertEqual((p.action, p.chrono_priority, a.chrono_card_seen), ("adopt_closeout", True, True))
        self.assertEqual(sc.adoption_plan(a).flags["chrono_window"], "partial")

    def test_start_during_the_gap_between_post_match_screens_waits_then_settles(self):
        o = sc.StartupObserver()
        a = feed(o, [sc.UNKNOWN, sc.VICTORY_BANNER])
        self.assertFalse(sc.propose(a).ready)
        a = feed(o, [sc.MVP, sc.MVP], start=1.)
        self.assertTrue(sc.propose(a).ready)

    def test_boss_phase_combat_that_reads_as_unknown_holds_instead_of_guessing(self):
        a = feed(sc.StartupObserver(), [sc.UNKNOWN] * 10)
        p = sc.propose(a, True)
        self.assertEqual((p.action, p.ready, sc.adoption_plan(a).adopt), ("hold", False, False))


if __name__ == "__main__":
    unittest.main()
