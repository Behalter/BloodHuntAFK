"""Feature #7 Phase D (offline): deterministic adoption state machine and Rune policy. Pure; no runtime involved.

A Driver feeds the real StartupObserver (so assessments are what the classifier would produce) and steps the
machine every 0.5 s, like the runtime tick.
"""
import re
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from scripts import startup_adoption as ad
from scripts import startup_classifier as sc
from scripts.lifecycle_timeline import combine

try:
    from tests.test_startup_classifier import ROWS, chrono, row
except ImportError:
    from test_startup_classifier import ROWS, chrono, row

ROOT = Path(__file__).resolve().parent.parent


class Driver:
    def __init__(self, **defaults):
        self.observer = sc.StartupObserver()
        self.machine = ad.AdoptionMachine()
        self.t = 0.
        # The behavior tests model the FUTURE defeat/draw handling as present; the real default (False) is covered
        # by GateTests, which pass defeat_handling_available=False explicitly.
        self.defaults = {"defeat_handling_available": True, **defaults}
        self.decisions = []

    def tick(self, state, chrono_obs=None, **kw):
        r = row(state, self.t) if isinstance(state, str) else state
        a = self.observer.feed(self.t, r, chrono_obs)
        inputs = {**self.defaults, **kw}
        d = self.machine.step(self.t, ad.Inputs(a, self.observer.rune_run, **inputs))
        self.decisions.append(d)
        self.t += .5
        return d

    def run(self, state, n, **kw):
        d = None
        for _ in range(n):
            d = self.tick(state, **kw)
        return d

    def skip(self, seconds):
        self.t += seconds

    def hold(self, state, seconds, **kw):
        """Keep ticking every 0.5 s for `seconds` (a long skip would be a sampling gap and restart settling)."""
        d = None
        for _ in range(int(round(seconds / .5))):
            d = self.tick(state, **kw)
        return d

    def pause(self, seconds=3.):
        """What the runtime does on a pause: discard the observation and tell the machine it resumed."""
        self.observer.note_pause()
        self.t += seconds
        self.machine.resume(self.t)


def combat_row(rune):
    return combine(0., "combat", rune, "unknown", ())


# --------------------------------------------------------------------------------------------------------------------
class StartStateTests(unittest.TestCase):
    def test_preparation_is_a_normal_arm_and_fully_managed(self):
        d = Driver().run(sc.PREPARATION, 4)
        self.assertEqual((d.mode, d.status, d.report), (ad.ARM_NORMAL, "fully_managed", "fully_managed"))
        self.assertIn("arm_when_ready", d.future)

    def test_combat_with_a_ready_rune_is_adopted_partial(self):
        d = Driver(ability="clear").run(combat_row("ready"), 4)
        self.assertEqual((d.mode, d.status), (ad.ADOPT_COMBAT, "adopted_partial"))
        self.assertEqual(d.rune.action, "may_press")
        self.assertIn("rune_press", d.future)

    def test_combat_without_a_visible_rune_is_not_adopted(self):
        d = Driver(ability="clear").run(combat_row("unknown"), 8)
        self.assertEqual((d.mode, d.status), (ad.OBSERVE, ""))
        self.assertIn("rune_press", d.blocked)

    def test_early_post_match_start_is_adopted_but_has_no_coverage_evidence_yet(self):
        for state in (sc.MATCH_ENDING, sc.VICTORY_BANNER, sc.MVP):
            d = Driver().run(state, 4)
            with self.subTest(state):
                self.assertEqual((d.mode, d.status, d.coverage), (ad.ADOPT_CLOSEOUT, "adopted_partial", "unobserved"))

    def test_results_start_has_partial_coverage_and_summary_start_is_unobserved(self):
        self.assertEqual(Driver().run(sc.RESULTS, 4).coverage, "partial")
        self.assertEqual(Driver().run(sc.PROGRESSION, 4).coverage, "partial")
        d = Driver().run(sc.FINAL_SUMMARY, 4)
        self.assertEqual((d.coverage, d.status), ("unobserved", "adopted_partial"))

    def test_loading_screens_have_no_match_to_adopt(self):
        for state in (sc.MATCH_FOUND, sc.MAP_LOADING):
            d = Driver().run(state, 4)
            with self.subTest(state):
                self.assertEqual((d.mode, d.status, d.requires_approval), (ad.NEXT_MATCH_WAIT, "", ""))
                self.assertTrue({"rune", "replay", "space"} <= set(d.blocked))

    def test_hero_selection_without_the_confirm_evidence_holds_for_the_operator(self):
        d = Driver().run(sc.HERO_SELECTION, 4)
        self.assertEqual((d.mode, d.status), (ad.HOLD_OPERATOR, ""))
        self.assertIn("hero_confirm_evidence_missing", d.reason)

    def test_lobby_event_page_shop_and_unknown_hold(self):
        d = Driver().run(sc.UNKNOWN, 4, ) if False else None
        lobby = Driver()
        for _ in range(4):
            d = lobby.tick(sc.UNKNOWN, chrono(lobby=True, solo=True))
        self.assertEqual((d.mode, d.future), (ad.HOLD, ("lobby_start (phase E)",)))
        self.assertIn("start_click", d.blocked)
        d = Driver().run(sc.UNKNOWN, 4)
        self.assertEqual((d.mode, d.reason), (ad.HOLD, "state_not_recognized"))
        event = Driver()
        for _ in range(4):
            d = event.tick(sc.UNKNOWN, chrono(event="claim_candidate"))
        self.assertEqual(d.mode, ad.HOLD_OPERATOR)
        self.assertEqual(Driver().run(sc.BLESSING_SHOP, 4).mode, ad.PROTECTIVE_HOLD)

    def test_lobby_start_is_a_future_action_only_for_a_verified_solo_lobby(self):
        for solo, expected in ((True, ("lobby_start (phase E)",)), (False, ())):
            drv = Driver()
            for _ in range(4):
                d = drv.tick(sc.UNKNOWN, chrono(lobby=True, solo=solo))
            with self.subTest(solo):
                self.assertEqual((d.mode, d.future), (ad.HOLD, expected))
                self.assertEqual("solo Blood Hunt not verified" in d.reason, not solo)

    def test_unsettled_observation_never_adopts(self):
        d = Driver().tick(sc.COMBAT)
        self.assertEqual((d.mode, d.status), (ad.OBSERVE, ""))
        self.assertIn("everything", d.blocked)


class RunePolicyTests(unittest.TestCase):
    def test_only_a_stable_ready_rune_with_a_clear_ability_may_press(self):
        for rune in ("ready", "active", "cooldown", "unknown", "weird"):
            for run in (0, 1, 2, 5):
                for ability in ("clear", "blocked", "unknown"):
                    d = ad.rune_policy(rune, run, ability)
                    expected = rune == "ready" and run >= 2 and ability == "clear"
                    with self.subTest((rune, run, ability)):
                        self.assertEqual(d.action == "may_press", expected, d)

    def test_nothing_adopted_is_ever_acknowledged(self):
        for rune in ("ready", "active", "cooldown", "unknown"):
            self.assertFalse(ad.rune_policy(rune, 5, "clear").counts_as_acknowledged)

    def test_active_and_cooldown_are_observed_and_say_why(self):
        self.assertIn("pressed earlier by an unknown cause", ad.rune_policy("active", 3, "clear").reason)
        self.assertIn("wait until ready", ad.rune_policy("cooldown", 3, "clear").reason)

    def test_adopting_during_active_or_cooldown_does_not_press_and_claims_nothing(self):
        for rune in ("active", "cooldown"):
            d = Driver(ability="clear").run(combat_row(rune), 5)
            with self.subTest(rune):
                self.assertEqual((d.mode, d.status), (ad.ADOPT_COMBAT, "adopted_partial"))
                self.assertEqual(d.rune.action, "observe")
                self.assertIn("rune_press", d.blocked)
                self.assertEqual(d.counters["rune_attempts"], 0)
                self.assertEqual(d.counters["rune_acknowledged"], 0)

    def test_each_ability_state_gives_its_own_reason(self):
        self.assertIn("ability_blocked", ad.rune_policy("ready", 3, "blocked").reason)
        self.assertIn("ability_state_unknown", ad.rune_policy("ready", 3, "unknown").reason)
        self.assertIn("rune_ready_and_ability_clear", ad.rune_policy("ready", 3, "clear").reason)

    def test_a_blocked_or_unknown_ability_prevents_the_first_press(self):
        for ability in ("blocked", "unknown"):
            d = Driver(ability=ability).run(combat_row("ready"), 5)
            self.assertEqual(d.rune.action, "observe")

    def test_ready_after_cooldown_becomes_eligible_and_history_stays_unknown(self):
        drv = Driver(ability="clear")
        d = drv.run(combat_row("cooldown"), 4)
        self.assertEqual(d.rune.action, "observe")
        d = drv.run(combat_row("ready"), 3)
        self.assertEqual((d.rune.action, d.status), ("may_press", "adopted_partial"))
        self.assertEqual(d.counters["rune_acknowledged"], 0)

    def test_losing_the_rune_state_while_adopted_stops_pressing_but_keeps_the_identity(self):
        drv = Driver(ability="clear")
        drv.run(combat_row("ready"), 4)
        d = drv.run(combat_row("unknown"), 4)
        self.assertEqual((d.mode, d.status, d.rune.action), (ad.ADOPT_COMBAT, "adopted_partial", "observe"))


class IdentityAndVictoryTests(unittest.TestCase):
    def test_an_adopted_match_with_a_verified_victory_is_never_fully_managed(self):
        d = Driver().run(sc.MVP, 4, victory_verified=True)
        self.assertEqual(d.report, "adopted_partial_verified_victory")
        self.assertEqual((d.counters["verified_victories"], d.counters["fully_managed_matches"]), (1, 0))

    def test_an_adopted_match_without_a_verified_victory_counts_nothing(self):
        d = Driver().run(sc.MVP, 4)
        self.assertEqual(d.report, "adopted_partial")
        self.assertEqual((d.counters["verified_victories"], d.counters["fully_managed_matches"]), (0, 0))

    def test_a_fully_managed_match_is_counted_apart_from_an_adopted_one(self):
        drv = Driver()
        drv.run(sc.PREPARATION, 4)
        drv.run(combat_row("ready"), 3)
        d = drv.run(sc.MVP, 4, victory_verified=True)
        self.assertEqual((d.mode, d.report), (ad.MANAGED, "fully_managed"))
        self.assertEqual((d.counters["fully_managed_matches"], d.counters["verified_victories"]), (1, 1))

    def test_fully_managed_matches_are_never_gated_by_the_machine(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.PREPARATION, 4)
        for state in (combat_row("active"), sc.RESULTS, sc.FINAL_SUMMARY, sc.MATCH_FOUND):
            d = drv.run(state, 4)
            self.assertEqual((d.mode, d.blocked, d.future), (ad.MANAGED, (), ()), state)

    def test_a_new_preparation_after_an_adopted_match_starts_a_fully_managed_one(self):
        drv = Driver()
        drv.run(combat_row("ready"), 4)
        self.assertEqual(drv.tick(combat_row("ready")).status, "adopted_partial")
        d = drv.run(sc.PREPARATION, 4)
        self.assertEqual((d.mode, d.status), (ad.ARM_NORMAL, "fully_managed"))

    def test_the_same_victory_flag_gives_different_reports_for_different_identities(self):
        adopted = Driver().run(sc.MVP, 4, victory_verified=True).report
        managed = Driver()
        managed.run(sc.PREPARATION, 4)
        self.assertNotEqual(adopted, managed.run(sc.MVP, 4, victory_verified=True).report)


class ProtectionTests(unittest.TestCase):
    def test_defeat_or_draw_stops_and_stays_stopped(self):
        drv = Driver()
        drv.run(sc.MVP, 4)
        d = drv.tick(sc.MVP, defeat_seen=True)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertIn("defeat_or_draw", d.reason)
        d = drv.run(sc.MVP, 5)                       # good inputs afterwards change nothing
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))

    def test_focus_loss_stops_in_every_state_and_is_terminal(self):
        for state in (sc.PREPARATION, combat_row("ready"), sc.MVP, sc.FINAL_SUMMARY, sc.MATCH_FOUND, sc.UNKNOWN):
            drv = Driver()
            drv.run(state, 3)
            d = drv.tick(state, focus_ok=False)
            with self.subTest(state if isinstance(state, str) else "combat"):
                self.assertEqual((d.mode, d.terminal, d.future), (ad.PROTECTIVE_STOP, True, ()))
                self.assertIn("focus_loss", d.reason)
                self.assertEqual(drv.run(state, 3).mode, ad.PROTECTIVE_STOP)

    def test_conflicting_evidence_holds_then_stops_after_the_bound(self):
        bad = combine(0., "combat", "ready", "mvp", ("mvp",))
        drv = Driver()
        d = drv.run(bad, 2)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_HOLD, False))
        drv.skip(ad.CONFLICT_STOP_AFTER)
        d = drv.tick(bad)
        self.assertEqual((d.mode, d.reason), (ad.PROTECTIVE_STOP, "persistent_conflicting_evidence"))

    def test_conflict_that_clears_resets_the_bound(self):
        bad = combine(0., "combat", "ready", "mvp", ("mvp",))
        drv = Driver()
        drv.run(bad, 4)
        drv.run(sc.PREPARATION, 4)
        drv.run(bad, 4)
        self.assertNotEqual(drv.machine.mode, ad.PROTECTIVE_STOP)

    def test_a_closeout_that_never_verifies_a_victory_stops_after_the_existing_limit(self):
        drv = Driver()
        d = drv.run(sc.RESULTS, 4)
        self.assertEqual(d.mode, ad.ADOPT_CLOSEOUT)
        drv.skip(ad.CLOSEOUT_LIMIT)
        d = drv.tick(sc.RESULTS)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertIn("closeout_timeout", d.reason)

    def test_a_verified_victory_does_not_extend_the_closeout_limit(self):
        """The runtime stops 90 s after the closeout began whether or not a victory was verified."""
        drv = Driver()
        drv.run(sc.RESULTS, 4, victory_verified=True)
        drv.skip(ad.CLOSEOUT_LIMIT + 10)
        d = drv.tick(sc.RESULTS, victory_verified=True)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertIn("closeout_timeout", d.reason)

    def test_summary_without_a_verified_victory_holds_and_never_navigates(self):
        d = Driver().run(sc.FINAL_SUMMARY, 4, replay_button_active=True)
        self.assertTrue({"replay", "space"} <= set(d.blocked))
        self.assertNotIn("guarded_replay", d.future)

    def test_nothing_adopted_within_120_s_stops_like_the_existing_rule(self):
        drv = Driver()
        drv.run(sc.UNKNOWN, 4)
        drv.skip(ad.UNKNOWN_STOP_AFTER)
        d = drv.tick(sc.UNKNOWN)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertIn("120 s", d.reason)

    def test_the_120_s_limit_does_not_apply_once_a_match_is_adopted(self):
        drv = Driver(ability="clear")
        drv.run(combat_row("ready"), 4)
        drv.skip(ad.UNKNOWN_STOP_AFTER + 50)
        self.assertNotEqual(drv.tick(sc.UNKNOWN).mode, ad.PROTECTIVE_STOP)

    def test_pause_resume_keeps_identity_and_needs_a_fresh_observation(self):
        drv = Driver(ability="clear")
        drv.run(combat_row("ready"), 4)
        drv.machine.resume(drv.t)
        drv.observer = sc.StartupObserver()                # the runtime resets its observation too
        d = drv.tick(combat_row("ready"))
        self.assertEqual(d.mode, ad.OBSERVE)
        self.assertEqual(drv.machine.status, "adopted_partial")
        d = drv.run(combat_row("ready"), 3)
        self.assertEqual((d.mode, d.status), (ad.ADOPT_COMBAT, "adopted_partial"))

    def test_resume_never_clears_a_protective_stop(self):
        drv = Driver()
        drv.tick(sc.MVP, focus_ok=False)
        drv.machine.resume(drv.t)
        self.assertEqual(drv.tick(sc.MVP).mode, ad.PROTECTIVE_STOP)

    def test_resume_restarts_the_startup_clock_unconditionally_like_arm_since(self):
        drv = Driver()
        drv.run(sc.UNKNOWN, 2)
        drv.skip(ad.UNKNOWN_STOP_AFTER - 5)
        drv.pause(1.)
        self.assertEqual(drv.machine.first_t, drv.t)
        self.assertNotEqual(drv.tick(sc.UNKNOWN).mode, ad.PROTECTIVE_STOP)
        adopted = Driver(ability="clear")
        adopted.run(combat_row("ready"), 4)
        adopted.pause(1.)
        self.assertEqual(adopted.machine.first_t, adopted.t)


class ChronoPriorityTests(unittest.TestCase):
    def test_adopted_closeout_with_chrono_feeds_the_latch_first_and_blocks_navigation(self):
        for state in sc.CHRONO_WINDOW:
            d = Driver(chrono_enabled=True).run(state, 4)
            with self.subTest(state):
                self.assertIn("latch_feed", d.future)
                self.assertTrue({"space", "replay"} <= set(d.blocked))
                self.assertNotIn("space_advance", d.future)

    def test_with_chrono_off_space_waits_for_a_verified_victory(self):
        d = Driver().run(sc.RESULTS, 4)
        self.assertIn("space", d.blocked)
        d = Driver().run(sc.RESULTS, 4, victory_verified=True)
        self.assertIn("space_advance", d.future)

    def test_summary_with_the_reward_latched_hands_over_to_the_chrono_flow(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.RESULTS, 3)
        d = drv.run(sc.FINAL_SUMMARY, 4, latch_available=True, victory_verified=True)
        self.assertEqual((d.mode, d.future), (ad.ADOPT_CLOSEOUT, ("chrono_flow",)))
        self.assertIn("replay", d.blocked)

    def test_summary_after_a_partial_or_unobserved_window_holds_for_the_operator(self):
        for start, label in ((sc.RESULTS, "chrono_window_partial"), (sc.PROGRESSION, "chrono_window_partial"),
                             (sc.FINAL_SUMMARY, "chrono_window_unobserved")):
            drv = Driver(chrono_enabled=True)
            drv.run(start, 3)
            d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
            with self.subTest(start):
                self.assertEqual(d.mode, ad.HOLD_OPERATOR)
                self.assertIn(label, d.reason)
                self.assertTrue({"replay", "space"} <= set(d.blocked))

    def test_summary_after_a_fully_watched_window_follows_the_normal_closeout(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.MVP, 2)
        drv.run(sc.RESULTS, 3)
        d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual((d.mode, d.coverage, d.future), (ad.ADOPT_CLOSEOUT, "full", ("guarded_replay",)))

    def test_an_early_first_screen_alone_never_unlocks_the_summary(self):
        for states in ([sc.MVP] * 3, [sc.MVP, sc.RESULTS], [sc.MATCH_ENDING] * 2 + [sc.MVP] * 2):
            drv = Driver(chrono_enabled=True)
            for s in states:
                drv.tick(s)
            d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
            with self.subTest(len(states)):
                self.assertEqual(d.mode, ad.HOLD_OPERATOR)
                self.assertNotEqual(d.coverage, "full")

    def test_coverage_stays_partial_until_the_window_is_seen_to_end(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.MVP, 2)
        self.assertEqual(drv.run(sc.RESULTS, 4).coverage, "partial")
        self.assertEqual(drv.run(sc.FINAL_SUMMARY, 2).coverage, "full")

    def test_a_match_watched_from_combat_has_full_coverage_at_the_summary(self):
        drv = Driver(chrono_enabled=True, ability="clear")
        drv.run(combat_row("ready"), 4)
        drv.run(sc.MATCH_ENDING, 2)
        drv.run(sc.MVP, 2)
        drv.run(sc.RESULTS, 3)
        d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual((d.mode, d.coverage), (ad.ADOPT_CLOSEOUT, "full"))
        self.assertEqual(d.status, "adopted_partial")

    def test_chrono_off_summary_needs_victory_and_an_active_button(self):
        cases = [(False, False, "victory_not_verified"), (True, False, "waiting for an active One More Round"),
                 (True, True, "verified victory and active button")]
        for victory, button, text in cases:
            d = Driver().run(sc.FINAL_SUMMARY, 4, victory_verified=victory, replay_button_active=button)
            with self.subTest((victory, button)):
                self.assertIn(text, d.reason)
                self.assertEqual("guarded_replay" in d.future, victory and button)


class JourneyTests(unittest.TestCase):
    def test_adopt_mid_combat_through_a_claimed_reward(self):
        drv = Driver(chrono_enabled=True, ability="clear")
        modes = [drv.run(combat_row("active"), 4).mode, drv.run(sc.MATCH_ENDING, 3).mode,
                 drv.run(sc.MVP, 3).mode, drv.run(sc.RESULTS, 3).mode]
        self.assertEqual(modes, [ad.ADOPT_COMBAT, ad.ADOPT_CLOSEOUT, ad.ADOPT_CLOSEOUT, ad.ADOPT_CLOSEOUT])
        d = drv.run(sc.FINAL_SUMMARY, 4, latch_available=True, victory_verified=True)
        self.assertEqual((d.future, d.report), (("chrono_flow",), "adopted_partial_verified_victory"))
        self.assertTrue(all(not x.sends_input for x in drv.decisions))

    def test_start_in_loading_then_normal_arm(self):
        drv = Driver()
        self.assertEqual(drv.run(sc.MAP_LOADING, 4).mode, ad.NEXT_MATCH_WAIT)
        d = drv.run(sc.PREPARATION, 4)
        self.assertEqual((d.mode, d.status), (ad.ARM_NORMAL, "fully_managed"))


class HeroConfirmTests(unittest.TestCase):
    """A future guarded hero Confirm: a verified Thor portrait and an active Confirm button without Cancel (the
    runtime's existing evidence), safe focus, exactly one bounded click, acknowledged by Thor + Cancel. The selected
    difficulty is neither required nor read. Offline model only: nothing here clicks."""
    FULL = dict(hero_thor=True, hero_confirm_active=True)

    def at_hero(self, n=4, **kw):
        drv = Driver()
        return drv, drv.run(sc.HERO_SELECTION, n, **kw)

    def test_no_evidence_holds_and_names_everything_missing(self):
        """Two items are required, and no difficulty is among them."""
        _, d = self.at_hero()
        self.assertEqual(d.mode, ad.HOLD_OPERATOR)
        for name in ("verified_thor", "active_confirm_button_without_cancel"):
            self.assertIn(name, d.reason)
        self.assertNotIn("nightmare", d.reason.lower())
        self.assertIn("hero_confirm", d.blocked)
        self.assertNotIn("hero_confirm", d.future)

    def test_each_single_missing_item_holds_and_is_named(self):
        for missing, label in (("hero_thor", "verified_thor"),
                               ("hero_confirm_active", "active_confirm_button_without_cancel")):
            kw = {**self.FULL, missing: False}
            _, d = self.at_hero(**kw)
            with self.subTest(missing):
                self.assertEqual(d.mode, ad.HOLD_OPERATOR)
                self.assertIn(label, d.reason)
                self.assertEqual(d.reason.count(","), 0)                       # only that one item

    def test_a_visible_cancel_button_means_the_confirm_is_not_active(self):
        _, d = self.at_hero(**self.FULL, hero_cancel_visible=True)
        self.assertEqual(d.mode, ad.HOLD_OPERATOR)
        self.assertIn("active_confirm_button_without_cancel", d.reason)

    def test_the_evidence_the_runtime_already_reads_is_enough_and_no_difficulty_reader_is_needed(self):
        """The existing hero check reads the Thor portrait and the Confirm/Cancel button; no template on that screen
        reads the difficulty, and none is required."""
        _, d = self.at_hero(hero_thor=True, hero_confirm_active=True)
        self.assertEqual((d.mode, d.future), (ad.NEXT_MATCH_WAIT, ("hero_confirm",)))
        self.assertEqual(d.difficulty, "not_read")

    def test_complete_evidence_allows_exactly_one_future_confirm_and_still_needs_approval(self):
        _, d = self.at_hero(**self.FULL)
        self.assertEqual((d.mode, d.future, d.sends_input), (ad.NEXT_MATCH_WAIT, ("hero_confirm",), False))
        self.assertIn("PM approval", d.requires_approval)
        self.assertTrue({"rune", "replay", "space"} <= set(d.blocked))

    def test_after_the_click_the_confirm_is_never_offered_again(self):
        drv, _ = self.at_hero(**self.FULL)
        sent = drv.t
        for _ in range(8):
            d = drv.tick(sc.HERO_SELECTION, **self.FULL, hero_confirm_sent_at=sent)
            self.assertNotIn("hero_confirm", d.future)
            self.assertIn("hero_confirm", d.blocked)
            if d.terminal:
                break

    def test_acknowledgement_by_thor_and_cancel_hands_back_to_the_next_match_wait(self):
        drv, _ = self.at_hero(**self.FULL)
        d = drv.tick(sc.HERO_SELECTION, **self.FULL, hero_confirm_sent_at=drv.t - 1, hero_ack_seen=True)
        self.assertEqual((d.mode, d.future), (ad.NEXT_MATCH_WAIT, ("existing_next_match_wait",)))
        self.assertIn("acknowledged", d.reason)

    def test_an_unacknowledged_click_waits_then_stops_and_is_never_repeated(self):
        drv, _ = self.at_hero(**self.FULL)
        sent = drv.t
        d = drv.tick(sc.HERO_SELECTION, **self.FULL, hero_confirm_sent_at=sent)
        self.assertEqual(d.mode, ad.NEXT_MATCH_WAIT)
        self.assertIn("never repeated", d.reason)
        d = drv.hold(sc.HERO_SELECTION, ad.HERO_ACK_LIMIT - 1, **self.FULL, hero_confirm_sent_at=sent)
        self.assertEqual(d.mode, ad.NEXT_MATCH_WAIT)                        # still waiting, still no repeat
        self.assertNotIn("hero_confirm", d.future)
        d = drv.hold(sc.HERO_SELECTION, 1.5, **self.FULL, hero_confirm_sent_at=sent)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertIn("hero_confirm_not_acknowledged", d.reason)
        self.assertNotIn("hero_confirm", drv.tick(sc.HERO_SELECTION, **self.FULL).future)

    def test_focus_loss_at_hero_selection_stops_before_any_confirm(self):
        drv, _ = self.at_hero(**self.FULL)
        d = drv.tick(sc.HERO_SELECTION, **self.FULL, focus_ok=False)
        self.assertEqual((d.mode, d.future), (ad.PROTECTIVE_STOP, ()))

    def test_a_hero_screen_that_never_gets_evidence_is_bounded_by_the_runtime_limits(self):
        drv, _ = self.at_hero()
        drv.skip(ad.NEXT_MATCH_LIMIT + 1)
        d = drv.tick(sc.HERO_SELECTION)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertTrue(d.reason.startswith(("startup_timeout", "next_match_not_confirmed")), d.reason)

    def test_a_fully_managed_match_at_hero_selection_is_left_to_the_existing_flow(self):
        drv = Driver()
        drv.run(sc.PREPARATION, 4)
        d = drv.run(sc.HERO_SELECTION, 4)
        self.assertEqual((d.mode, d.future, d.blocked), (ad.MANAGED, (), ()))

    def test_the_next_match_timer_starts_at_the_first_transition_screen(self):
        drv = Driver()
        drv.run(sc.PREPARATION, 4)
        drv.run(sc.MAP_LOADING, 4)
        started = drv.machine.next_since
        drv.run(sc.HERO_SELECTION, 4)
        self.assertEqual(drv.machine.next_since, started)


class ConflictAccountingTests(unittest.TestCase):
    """10 s of CONTINUOUS conflicting evidence (offline design). Unknown and loading frames are separate."""
    BAD = combine(0., "combat", "ready", "mvp", ("mvp",))

    def test_continuous_conflict_is_reported_in_seconds_and_stops_after_the_bound(self):
        drv = Driver()
        seen = [drv.tick(self.BAD).conflict_seconds for _ in range(5)]
        self.assertEqual(seen, [0.0, .5, 1.0, 1.5, 2.0])
        drv.skip(ad.CONFLICT_STOP_AFTER)
        d = drv.tick(self.BAD)
        self.assertEqual((d.mode, d.reason), (ad.PROTECTIVE_STOP, "persistent_conflicting_evidence"))

    def test_the_bound_is_strictly_greater_than_ten_seconds(self):
        drv = Driver()
        drv.tick(self.BAD)
        drv.skip(ad.CONFLICT_STOP_AFTER - .5)
        self.assertEqual(drv.tick(self.BAD).mode, ad.PROTECTIVE_HOLD)
        self.assertEqual(drv.tick(self.BAD).mode, ad.PROTECTIVE_STOP)

    def test_a_transient_unknown_frame_ends_the_run_and_is_not_counted_as_conflict(self):
        drv = Driver()
        for _ in range(12):
            d = drv.tick(self.BAD)
        self.assertEqual(d.mode, ad.PROTECTIVE_HOLD)
        d = drv.tick(sc.UNKNOWN)
        self.assertEqual((d.mode, d.conflict_seconds), (ad.OBSERVE, 0.0))
        self.assertNotEqual(d.mode, ad.PROTECTIVE_HOLD)
        for _ in range(12):                                   # another 6 s: total conflict time above the bound
            d = drv.tick(self.BAD)
        self.assertEqual(d.mode, ad.PROTECTIVE_HOLD)
        self.assertLess(d.conflict_seconds, ad.CONFLICT_STOP_AFTER)

    def test_unknown_time_is_tracked_separately_and_does_not_feed_the_conflict_timer(self):
        drv = Driver()
        decisions = [drv.tick(sc.UNKNOWN) for _ in range(6)]
        self.assertEqual([d.conflict_seconds for d in decisions], [0.0] * 6)
        self.assertEqual(decisions[-1].unknown_seconds, 2.5)
        d = drv.tick(self.BAD)
        self.assertEqual((d.unknown_seconds, d.conflict_seconds), (0.0, 0.0))

    def test_loading_screens_also_end_a_conflict_run(self):
        for loading in (sc.MATCH_FOUND, sc.MAP_LOADING):
            drv = Driver()
            drv.run(self.BAD, 12)
            for _ in range(4):
                d = drv.tick(loading)
            with self.subTest(loading):
                self.assertEqual((d.mode, d.conflict_seconds, d.unknown_seconds), (ad.NEXT_MATCH_WAIT, 0.0, 0.0))

    def test_flapping_between_conflict_and_unknown_is_bounded_by_the_startup_limit_not_the_conflict_timer(self):
        drv = Driver()
        last = None
        for i in range(260):
            last = drv.tick(self.BAD if i % 2 else sc.UNKNOWN)
            if last.terminal:
                break
        self.assertTrue(last.terminal)
        self.assertTrue(last.reason.startswith("startup_timeout"), last.reason)

    def test_a_conflict_run_that_clears_does_not_carry_over(self):
        drv = Driver()
        drv.run(self.BAD, 16)
        drv.run(sc.PREPARATION, 4)
        d = drv.run(self.BAD, 2)
        self.assertEqual(d.mode, ad.PROTECTIVE_HOLD)
        self.assertLess(d.conflict_seconds, 2.0)

    def test_a_chrono_flow_owns_input_even_if_the_evidence_conflicts(self):
        drv = Driver()
        d = drv.tick(self.BAD, chrono_flow_active=True)
        self.assertEqual(d.mode, ad.CHRONO_FLOW)


class ProtectedCloseoutTests(unittest.TestCase):
    """An adopted match in the card window with Chrono on and no latch: SPACE and replay are held. Both ways a
    results screen can behave are covered, and every path ends in a latch, an operator decision or a safe stop."""

    def adopt_at_results(self, **kw):
        drv = Driver(chrono_enabled=True, **kw)
        drv.run(sc.RESULTS, 4)
        return drv

    def test_results_that_advance_by_themselves_end_at_an_operator_hold_never_a_navigation(self):
        drv = self.adopt_at_results()
        window = drv.run(sc.RESULTS, 8)
        self.assertEqual(window.mode, ad.ADOPT_CLOSEOUT)
        self.assertTrue({"space", "replay"} <= set(window.blocked))
        d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual(d.mode, ad.HOLD_OPERATOR)
        self.assertIn("chrono_window_partial", d.reason)
        for decision in drv.decisions:
            self.assertNotIn("space_advance", decision.future)
            self.assertNotIn("guarded_replay", decision.future)
            self.assertFalse(decision.sends_input)

    def test_the_operator_hold_at_the_summary_ends_in_the_existing_closeout_stop(self):
        drv = self.adopt_at_results()
        drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        d = None
        while drv.t < 200 and not (d and d.terminal):
            d = drv.tick(sc.FINAL_SUMMARY, victory_verified=True, replay_button_active=True)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertIn("closeout_timeout", d.reason)
        self.assertLess(drv.t, ad.CLOSEOUT_LIMIT + 8)

    def test_a_reward_latched_during_naturally_advancing_results_goes_to_the_chrono_flow(self):
        drv = self.adopt_at_results()
        drv.run(sc.RESULTS, 2, latch_available=True)
        d = drv.run(sc.FINAL_SUMMARY, 4, latch_available=True, victory_verified=True)
        self.assertEqual((d.mode, d.future), (ad.ADOPT_CLOSEOUT, ("chrono_flow",)))
        flow = drv.tick(sc.FINAL_SUMMARY, latch_available=True, chrono_flow_active=True)
        self.assertEqual((flow.mode, flow.future), (ad.CHRONO_FLOW, ("chrono_flow (owns input)",)))

    def test_results_that_need_space_hold_the_space_then_ask_the_operator_then_stop(self):
        drv = self.adopt_at_results()
        modes = {}
        d = None
        while drv.t < 100 and not (d and d.terminal):
            d = drv.tick(sc.RESULTS, victory_verified=True)
            modes.setdefault(d.mode, drv.t)
            self.assertTrue("space" in d.blocked or "everything" in d.blocked)      # held the whole time
            self.assertNotIn("space_advance", d.future)
        self.assertEqual(list(modes), [ad.ADOPT_CLOSEOUT, ad.HOLD_OPERATOR, ad.PROTECTIVE_STOP])
        self.assertGreater(modes[ad.HOLD_OPERATOR], ad.PROTECTED_WINDOW_LIMIT)
        self.assertLess(modes[ad.HOLD_OPERATOR], ad.PROTECTED_WINDOW_LIMIT + 3)
        self.assertGreaterEqual(modes[ad.PROTECTIVE_STOP], ad.CLOSEOUT_LIMIT)
        self.assertIn("closeout_timeout", d.reason)

    def test_the_operator_hold_says_why_and_that_a_manual_space_is_acceptable(self):
        drv = self.adopt_at_results()
        d = drv.hold(sc.RESULTS, ad.PROTECTED_WINDOW_LIMIT + 1, victory_verified=True)
        self.assertEqual(d.mode, ad.HOLD_OPERATOR)
        self.assertIn("results_not_advancing", d.reason)
        self.assertIn("operator may press SPACE", d.reason)

    def test_a_manual_space_by_the_operator_moves_on_to_the_summary_decision(self):
        drv = self.adopt_at_results()
        self.assertEqual(drv.hold(sc.RESULTS, ad.PROTECTED_WINDOW_LIMIT + 1, victory_verified=True).mode, ad.HOLD_OPERATOR)
        d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual(d.mode, ad.HOLD_OPERATOR)
        self.assertIn("chrono_window_partial", d.reason)

    def test_results_that_need_space_with_the_reward_latched_may_advance_after_a_verified_victory(self):
        drv = self.adopt_at_results()
        d = drv.run(sc.RESULTS, 4, latch_available=True)
        self.assertIn("space", d.blocked)                           # latched but no verified victory yet
        d = drv.run(sc.RESULTS, 2, latch_available=True, victory_verified=True)
        self.assertEqual((d.mode, "space_advance" in d.future, "space" in d.blocked), (ad.ADOPT_CLOSEOUT, True, False))
        d = drv.hold(sc.RESULTS, ad.PROTECTED_WINDOW_LIMIT + 1, latch_available=True, victory_verified=True)
        self.assertEqual(d.mode, ad.ADOPT_CLOSEOUT)                         # no operator hold once latched

    def test_with_chrono_off_results_that_need_space_follow_the_victory_rule_and_the_closeout_limit(self):
        drv = Driver()
        drv.run(sc.RESULTS, 4)
        d = drv.run(sc.RESULTS, 2)
        self.assertIn("space", d.blocked)
        d = drv.run(sc.RESULTS, 2, victory_verified=True)
        self.assertIn("space_advance", d.future)
        stuck = Driver()
        stuck.run(sc.RESULTS, 4)
        stuck.skip(ad.CLOSEOUT_LIMIT)
        d = stuck.tick(sc.RESULTS)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))

    def test_gameplay_returning_during_the_chrono_flow_is_a_terminal_stop(self):
        for state in (sc.PREPARATION, combat_row("ready"), sc.BLESSING_SHOP):
            drv = Driver(chrono_enabled=True)
            drv.run(sc.FINAL_SUMMARY, 3, chrono_flow_active=True)
            d = drv.tick(state, chrono_flow_active=True)
            with self.subTest(state if isinstance(state, str) else "combat"):
                self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
                self.assertEqual(d.reason, "gameplay_returned_during_chrono_flow")

    def test_protection_applies_to_adopted_matches_only(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.PREPARATION, 4)
        d = drv.run(sc.RESULTS, 4)
        self.assertEqual((d.mode, d.blocked), (ad.MANAGED, ()))

    def test_a_protected_window_never_sends_input_on_any_path(self):
        drv = self.adopt_at_results()
        for _ in range(60):
            drv.tick(sc.RESULTS, victory_verified=True)
        self.assertTrue(all(not d.sends_input for d in drv.decisions))


class PauseResumeTests(unittest.TestCase):
    """Pause and resume aligned with the runtime: arm_since, closeout_since and next_since restart; observation is
    discarded; identity, counters and the latch survive; an active ChronoFlow turns a pause into a stop."""

    def test_the_startup_limit_counts_from_the_resume(self):
        drv = Driver()
        drv.run(sc.UNKNOWN, 4)
        drv.skip(100)
        drv.pause(1.)
        drv.skip(ad.UNKNOWN_STOP_AFTER - 3)
        self.assertNotEqual(drv.tick(sc.UNKNOWN).mode, ad.PROTECTIVE_STOP)
        drv.skip(5)
        d = drv.tick(sc.UNKNOWN)
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertTrue(d.reason.startswith("startup_timeout"))

    def test_the_closeout_timer_restarts_on_resume(self):
        drv = Driver()
        drv.run(sc.MVP, 4)
        drv.skip(80)
        drv.pause(1.)
        self.assertEqual(drv.machine.closeout_since, drv.t)
        drv.skip(80)
        self.assertNotEqual(drv.run(sc.MVP, 4).mode, ad.PROTECTIVE_STOP)         # 160 s after the start, 82 after resume
        drv.skip(ad.CLOSEOUT_LIMIT)
        self.assertEqual(drv.tick(sc.MVP).mode, ad.PROTECTIVE_STOP)

    def test_the_next_match_timer_restarts_on_resume(self):
        drv = Driver()
        drv.run(sc.PREPARATION, 4)
        drv.run(sc.MATCH_FOUND, 4)
        drv.skip(100)
        drv.pause(1.)
        self.assertEqual(drv.machine.next_since, drv.t)
        drv.skip(100)
        self.assertNotEqual(drv.run(sc.MATCH_FOUND, 3).mode, ad.PROTECTIVE_STOP)
        drv.skip(ad.NEXT_MATCH_LIMIT)
        d = drv.tick(sc.MATCH_FOUND)
        self.assertEqual((d.mode, d.reason), (ad.PROTECTIVE_STOP, "next_match_not_confirmed (existing 120 s limit)"))

    def test_timers_that_were_never_started_stay_unset(self):
        drv = Driver()
        drv.run(sc.UNKNOWN, 2)
        drv.pause(1.)
        self.assertIsNone(drv.machine.closeout_since)
        self.assertIsNone(drv.machine.next_since)

    def test_a_pause_with_an_active_chrono_flow_is_a_terminal_stop(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.MVP, 2)
        drv.run(sc.RESULTS, 3, latch_available=True)
        d = drv.run(sc.FINAL_SUMMARY, 3, latch_available=True, chrono_flow_active=True)
        self.assertEqual(d.mode, ad.CHRONO_FLOW)
        drv.pause(2.)
        self.assertEqual(drv.machine.mode, ad.PROTECTIVE_STOP)
        self.assertIn("chrono_flow_interrupted_by_pause", drv.machine.stop_reason)
        d = drv.run(sc.FINAL_SUMMARY, 3, latch_available=True)         # flow gone, good inputs: still stopped
        self.assertEqual((d.mode, d.terminal), (ad.PROTECTIVE_STOP, True))
        self.assertIn("inspect the current screen", d.reason)

    def test_a_pause_after_the_flow_has_ended_is_not_a_stop(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.FINAL_SUMMARY, 3, chrono_flow_active=True)
        drv.run(sc.FINAL_SUMMARY, 2)                                   # the flow object is gone
        drv.pause(2.)
        self.assertEqual(drv.machine.mode, ad.OBSERVE)

    def test_identity_counters_and_the_latch_survive_a_pause(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.MVP, 2)
        drv.run(sc.RESULTS, 4, latch_available=True)
        before = drv.decisions[-1]
        drv.pause(2.)
        self.assertEqual((drv.machine.adopted, drv.machine.status), (True, "adopted_partial"))
        d = drv.run(sc.RESULTS, 4, latch_available=True)
        self.assertEqual((d.status, d.counters), (before.status, before.counters))
        d = drv.run(sc.FINAL_SUMMARY, 4, latch_available=True, victory_verified=True)
        self.assertEqual(d.future, ("chrono_flow",))

    def test_a_pause_makes_the_machine_observe_again_until_it_resettles(self):
        drv = Driver(ability="clear")
        drv.run(combat_row("ready"), 4)
        drv.pause(2.)
        d = drv.tick(combat_row("ready"))
        self.assertEqual(d.mode, ad.OBSERVE)
        self.assertEqual(d.status, "adopted_partial")
        d = drv.run(combat_row("ready"), 3)
        self.assertEqual(d.mode, ad.ADOPT_COMBAT)

    def test_a_pause_inside_the_card_window_leaves_partial_coverage_and_the_summary_holds(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.MVP, 2)
        drv.run(sc.RESULTS, 2)
        drv.pause(2.)
        drv.run(sc.RESULTS, 3)
        d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual((d.coverage, d.mode), ("partial", ad.HOLD_OPERATOR))
        undisturbed = Driver(chrono_enabled=True)
        undisturbed.run(sc.MVP, 2)
        undisturbed.run(sc.RESULTS, 5)
        d = undisturbed.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual((d.coverage, d.mode), ("full", ad.ADOPT_CLOSEOUT))

    def test_a_pause_clears_a_running_conflict_run(self):
        bad = combine(0., "combat", "ready", "mvp", ("mvp",))
        drv = Driver()
        drv.run(bad, 8)
        drv.pause(1.)
        self.assertEqual(drv.tick(bad).conflict_seconds, 0.0)

    def test_resume_never_clears_a_stop(self):
        drv = Driver()
        drv.tick(sc.MVP, focus_ok=False)
        drv.pause(1.)
        self.assertEqual(drv.tick(sc.MVP).mode, ad.PROTECTIVE_STOP)


class DifficultyAgnosticMachineTests(unittest.TestCase):
    """Nightmare 1 is the current acceptance configuration, not a restriction. The machine never requires, selects,
    resets or changes a difficulty, and never claims one was verified unless a reader actually recognized it."""
    DIFFICULTIES = ("", "nightmare_1", "nightmare_2", "nightmare_3", "nightmare_9", "a_future_value")

    @staticmethod
    def journey(difficulty):
        """A broad run through every start state and flow; returns every decision."""
        out = []
        for chrono_enabled in (False, True):
            for state in (sc.PREPARATION, combat_row("ready"), sc.MVP, sc.RESULTS, sc.FINAL_SUMMARY, sc.MATCH_FOUND,
                          sc.MAP_LOADING, sc.HERO_SELECTION, sc.UNKNOWN, sc.BLESSING_SHOP):
                drv = Driver(chrono_enabled=chrono_enabled, ability="clear", difficulty_recognized=difficulty,
                             hero_thor=True, hero_confirm_active=True)
                drv.run(state, 5)
                drv.run(sc.FINAL_SUMMARY, 3, victory_verified=True, replay_button_active=True)
                out.extend(drv.decisions)
        return out

    def test_there_is_no_input_for_a_required_difficulty(self):
        import dataclasses
        self.assertFalse([f.name for f in dataclasses.fields(ad.Inputs) if "nightmare" in f.name.lower()])
        self.assertFalse([f.name for f in dataclasses.fields(ad.Inputs) if f.name.startswith("hero_") and "difficulty" in f.name])

    def test_decisions_are_identical_whatever_difficulty_is_passed(self):
        import dataclasses
        reference = [dataclasses.replace(d, difficulty="x") for d in self.journey("")]
        for value in self.DIFFICULTIES[1:]:
            got = [dataclasses.replace(d, difficulty="x") for d in self.journey(value)]
            with self.subTest(value):
                self.assertEqual(got, reference)

    def test_a_difficulty_is_reported_only_if_it_was_recognized(self):
        self.assertTrue(all(d.difficulty == "not_read" for d in self.journey("")))
        for value in self.DIFFICULTIES[1:]:
            self.assertTrue(all(d.difficulty == value for d in self.journey(value)), value)

    def test_no_decision_text_mentions_nightmare_or_a_difficulty_requirement(self):
        for d in self.journey(""):
            text = " ".join([d.reason, d.requires_approval, " ".join(d.future), " ".join(d.blocked)]).lower()
            self.assertNotIn("nightmare", text)
            self.assertNotIn("difficulty", text)

    def test_every_future_action_is_enumerated_and_none_touches_the_difficulty(self):
        names = set()
        for value in ("", "nightmare_2"):
            for d in self.journey(value):
                names.update(d.future)
        self.assertTrue(names <= set(ad.FUTURE_ACTIONS), names - set(ad.FUTURE_ACTIONS))
        for name in ad.FUTURE_ACTIONS:
            for word in ("difficulty", "select", "change", "reset", "nightmare", "mode"):
                self.assertNotIn(word, name.lower())

    def test_no_module_contains_a_difficulty_changing_action(self):
        for module in ("startup_adoption", "startup_classifier", "startup_shadow", "lobby_detector"):
            src = (ROOT / "scripts" / f"{module}.py").read_text(encoding="utf-8").lower()
            for phrase in ("select_difficulty", "change_difficulty", "set_difficulty", "reset_difficulty", "pick_difficulty"):
                with self.subTest((module, phrase)):
                    self.assertNotIn(phrase, src)

    def test_hero_and_lobby_evidence_never_includes_a_difficulty(self):
        drv = Driver(hero_thor=True, hero_confirm_active=True)
        d = drv.run(sc.HERO_SELECTION, 4)
        self.assertEqual(d.future, ("hero_confirm",))
        lobby = Driver()
        for _ in range(4):
            d = lobby.tick(sc.UNKNOWN, chrono(lobby=True, solo=True))
        self.assertEqual(d.future, ("lobby_start (phase E)",))

    def test_the_policy_is_stated_in_the_module_documentation(self):
        doc = " ".join(ad.__doc__.split())
        for part in ("Nothing here selects, resets or changes it", "nothing requires a particular one",
                     "Nightmare 1 is the current acceptance configuration, not a restriction", "`not_read`"):
            self.assertIn(part, doc)


class GateTests(unittest.TestCase):
    """Unattended post-match adoption needs defeat and draw handling. The real default is that none exists."""
    NAVIGATION = {"space_advance", "chrono_flow", "guarded_replay"}

    def test_the_default_is_that_defeat_handling_is_not_available(self):
        self.assertIs(ad.Inputs(assessment=None).defeat_handling_available, False)

    def test_an_adopted_closeout_without_defeat_handling_may_only_observe(self):
        for chrono_enabled in (False, True):
            for latch in (False, True):
                for victory in (False, True):
                    for button in (False, True):
                        drv = Driver(defeat_handling_available=False, chrono_enabled=chrono_enabled)
                        drv.run(sc.MVP, 2)
                        drv.run(sc.RESULTS, 4, latch_available=latch, victory_verified=victory)
                        d = drv.run(sc.FINAL_SUMMARY, 4, latch_available=latch, victory_verified=victory,
                                    replay_button_active=button)
                        with self.subTest((chrono_enabled, latch, victory, button)):
                            for decision in drv.decisions:
                                self.assertFalse(set(decision.future) & self.NAVIGATION, decision)
                                self.assertFalse(decision.sends_input)
                            self.assertTrue(set(d.future) <= {"latch_feed"})

    def test_the_gate_is_reported_and_navigation_is_blocked(self):
        drv = Driver(defeat_handling_available=False)
        drv.run(sc.RESULTS, 4)
        d = drv.run(sc.RESULTS, 2, victory_verified=True)
        self.assertEqual(d.gates, ("defeat_draw_handling",))
        self.assertIn("navigation", d.blocked)
        self.assertIn("latch_feed", d.future)
        self.assertIn("[gated: defeat_draw_handling]", d.reason)

    def test_a_latched_reward_does_not_override_the_gate(self):
        drv = Driver(defeat_handling_available=False, chrono_enabled=True)
        drv.run(sc.RESULTS, 3, latch_available=True)
        d = drv.run(sc.FINAL_SUMMARY, 4, latch_available=True, victory_verified=True)
        self.assertEqual((d.mode, d.future, d.gates), (ad.ADOPT_CLOSEOUT, (), ("defeat_draw_handling",)))

    def test_lifting_the_gate_restores_the_navigation_decisions(self):
        drv = Driver(defeat_handling_available=True)
        drv.run(sc.MVP, 2)
        drv.run(sc.RESULTS, 3, victory_verified=True)
        d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual((d.future, d.gates), (("guarded_replay",), ()))

    def test_the_gate_does_not_touch_combat_adoption_or_fully_managed_matches(self):
        d = Driver(defeat_handling_available=False, ability="clear").run(combat_row("ready"), 4)
        self.assertEqual((d.mode, d.future, d.gates), (ad.ADOPT_COMBAT, ("rune_press",), ()))
        managed = Driver(defeat_handling_available=False, chrono_enabled=True)
        managed.run(sc.PREPARATION, 4)
        d = managed.run(sc.RESULTS, 4)
        self.assertEqual((d.mode, d.future, d.blocked, d.gates), (ad.MANAGED, (), (), ()))

    def test_the_gate_keeps_the_operator_holds_and_the_stops(self):
        drv = Driver(defeat_handling_available=False, chrono_enabled=True)
        drv.run(sc.RESULTS, 3)
        d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual(d.mode, ad.HOLD_OPERATOR)
        d = drv.tick(sc.FINAL_SUMMARY, focus_ok=False)
        self.assertEqual(d.mode, ad.PROTECTIVE_STOP)


class PreservedPhaseDDecisionsTests(unittest.TestCase):
    """Decisions that remain approved for offline design (PM assignment, task 3)."""

    def test_the_hero_acknowledgement_timer_starts_only_after_a_real_click(self):
        drv = Driver(hero_thor=True, hero_confirm_active=True)
        d = None
        while drv.t < 100:                                     # well past the 10 s acknowledgement value, no click
            d = drv.tick(sc.HERO_SELECTION)
            self.assertNotIn("hero_confirm_not_acknowledged", d.reason)
            self.assertFalse(d.terminal)
        self.assertEqual(d.future, ("hero_confirm",))
        sent = drv.t
        d = drv.hold(sc.HERO_SELECTION, ad.HERO_ACK_LIMIT - 1, hero_thor=True, hero_confirm_active=True,
                     hero_confirm_sent_at=sent)
        self.assertFalse(d.terminal)                           # the clock runs from the click, not before
        d = drv.hold(sc.HERO_SELECTION, 1.5, hero_thor=True, hero_confirm_active=True, hero_confirm_sent_at=sent)
        self.assertTrue(d.terminal)

    def test_twenty_seconds_never_advances_the_results_by_themselves(self):
        for seconds in (19.5, 20.5, 45, 85):
            drv = Driver(chrono_enabled=True)
            drv.run(sc.RESULTS, 4)
            drv.hold(sc.RESULTS, seconds, victory_verified=True)
            for d in drv.decisions:
                self.assertNotIn("space_advance", d.future)
                self.assertTrue(set(d.future) <= {"latch_feed"})
                self.assertFalse(d.sends_input)

    def test_incomplete_coverage_still_holds_for_the_operator(self):
        for start in (sc.RESULTS, sc.PROGRESSION, sc.FINAL_SUMMARY):
            drv = Driver(chrono_enabled=True)
            drv.run(start, 3)
            d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
            with self.subTest(start):
                self.assertEqual(d.mode, ad.HOLD_OPERATOR)

    def test_adopted_partial_is_kept_and_nothing_is_invented(self):
        drv = Driver(ability="clear")
        d = drv.run(combat_row("active"), 5)
        self.assertEqual((d.status, d.rune.counts_as_acknowledged), ("adopted_partial", False))
        self.assertTrue(all(v == 0 for k, v in d.counters.items()))
        d = Driver().run(sc.MVP, 4, victory_verified=True)
        self.assertEqual((d.report, d.counters["fully_managed_matches"], d.counters["matches_completed"]),
                         ("adopted_partial_verified_victory", 0, 0))

    def test_pause_focus_timeout_and_protective_stops_are_unchanged(self):
        drv = Driver()
        drv.tick(sc.MVP, focus_ok=False)
        self.assertEqual(drv.machine.mode, ad.PROTECTIVE_STOP)
        stuck = Driver()
        stuck.run(sc.RESULTS, 4)
        stuck.skip(ad.CLOSEOUT_LIMIT)
        self.assertEqual(stuck.tick(sc.RESULTS).mode, ad.PROTECTIVE_STOP)
        late = Driver()
        late.run(sc.UNKNOWN, 2)
        late.skip(ad.UNKNOWN_STOP_AFTER + 1)
        self.assertEqual(late.tick(sc.UNKNOWN).mode, ad.PROTECTIVE_STOP)

    def test_the_offline_design_values_are_unchanged(self):
        self.assertEqual((ad.PROTECTED_WINDOW_LIMIT, ad.HERO_ACK_LIMIT, ad.CONFLICT_STOP_AFTER), (20.0, 10.0, 10.0))
        self.assertEqual((ad.CLOSEOUT_LIMIT, ad.UNKNOWN_STOP_AFTER, ad.NEXT_MATCH_LIMIT), (90.0, 120.0, 120.0))


class ChronoEventStateTests(unittest.TestCase):
    """Chrono Rush is intermittent. Startup is not blocked outside event periods, a possible claim is never skipped,
    and unknown is never mistaken for inactive."""
    EVENTS = ("active", "inactive", "unknown")

    @staticmethod
    def summary_decision(start, enabled, event, latch=False, feed=True):
        drv = Driver(chrono_enabled=enabled, chrono_event=event, latch_feed_active=feed, defeat_handling_available=True)
        if start == "summary":
            pass
        elif start == "partial":
            drv.run(sc.RESULTS, 3, latch_available=latch)
        elif start == "full":
            drv.run(sc.MVP, 2)
            drv.run(sc.RESULTS, 3, latch_available=latch)
        return drv.run(sc.FINAL_SUMMARY, 4, latch_available=latch, victory_verified=True, replay_button_active=True)

    @staticmethod
    def expected(start, enabled, event, latch, feed):
        collecting = enabled and (event != "inactive" or latch)
        if collecting and latch:
            return "chrono_flow"
        if collecting and not (start == "full" and feed):
            return "hold_for_operator"
        return "guarded_replay"

    def outcome(self, d):
        return "hold_for_operator" if d.mode == ad.HOLD_OPERATOR else (d.future[0] if d.future else d.mode)

    def test_every_combination_follows_the_rule(self):
        for start in ("summary", "partial", "full"):
            for enabled in (False, True):
                for event in self.EVENTS:
                    for latch in (False, True):
                        for feed in (True, False):
                            d = self.summary_decision(start, enabled, event, latch, feed)
                            with self.subTest((start, enabled, event, latch, feed)):
                                self.assertEqual(self.outcome(d), self.expected(start, enabled, event, latch, feed))
                                self.assertEqual(d.collecting, enabled and (event != "inactive" or latch))

    def test_with_the_chrono_setting_off_startup_is_never_blocked_whatever_the_event_says(self):
        for event in self.EVENTS:
            d = self.summary_decision("summary", False, event)
            self.assertEqual((d.future, d.collecting), (("guarded_replay",), False), event)

    def test_a_known_inactive_event_does_not_block_startup_even_with_the_setting_on(self):
        for start in ("summary", "partial"):
            d = self.summary_decision(start, True, "inactive")
            with self.subTest(start):
                self.assertEqual((d.mode, d.future), (ad.ADOPT_CLOSEOUT, ("guarded_replay",)))

    def test_active_and_unknown_hold_when_the_window_was_not_fully_watched(self):
        for event in ("active", "unknown"):
            for start in ("summary", "partial"):
                d = self.summary_decision(start, True, event)
                with self.subTest((event, start)):
                    self.assertEqual(d.mode, ad.HOLD_OPERATOR)
                    self.assertNotIn("guarded_replay", d.future)

    def test_unknown_is_never_treated_as_inactive(self):
        for start in ("summary", "partial", "full"):
            for latch in (False, True):
                unknown = self.summary_decision(start, True, "unknown", latch)
                active = self.summary_decision(start, True, "active", latch)
                self.assertEqual((unknown.mode, unknown.future, unknown.blocked), (active.mode, active.future, active.blocked))

    def test_a_reward_that_is_already_latched_is_never_skipped_even_if_the_event_is_called_inactive(self):
        d = self.summary_decision("partial", True, "inactive", latch=True)
        self.assertEqual((d.future, d.collecting), (("chrono_flow",), True))
        self.assertIn("replay", d.blocked)

    def test_a_fully_watched_window_without_a_latch_is_not_a_claim_being_skipped(self):
        d = self.summary_decision("full", True, "active")
        self.assertEqual((d.mode, d.future, d.coverage), (ad.ADOPT_CLOSEOUT, ("guarded_replay",), "full"))

    def test_screens_seen_without_the_latch_feed_do_not_count_as_a_watched_window(self):
        d = self.summary_decision("full", True, "active", feed=False)
        self.assertEqual((d.mode, d.coverage), (ad.HOLD_OPERATOR, "unobserved"))
        self.assertIn("chrono_window_unobserved", d.reason)

    def test_while_the_event_is_inactive_the_results_do_not_hold_the_space_key(self):
        for event, held in (("inactive", False), ("active", True), ("unknown", True)):
            drv = Driver(chrono_enabled=True, chrono_event=event)
            drv.run(sc.RESULTS, 4)
            d = drv.run(sc.RESULTS, 2, victory_verified=True)
            with self.subTest(event):
                self.assertEqual("space_advance" in d.future, not held)
                self.assertEqual("space" in d.blocked, held)

    def test_the_event_status_is_a_hint_only_when_the_setting_is_on(self):
        for event in self.EVENTS:
            a = self.summary_decision("partial", False, event)
            b = self.summary_decision("partial", False, "unknown")
            self.assertEqual((a.mode, a.future), (b.mode, b.future))

    def test_a_chrono_flow_that_already_exists_still_owns_input_in_every_event_state(self):
        for event in self.EVENTS:
            drv = Driver(chrono_enabled=True, chrono_event=event)
            d = drv.tick(sc.FINAL_SUMMARY, chrono_flow_active=True)
            self.assertEqual(d.mode, ad.CHRONO_FLOW)


class PurityTests(unittest.TestCase):
    SEQUENCE = [(sc.UNKNOWN, {}), (sc.MVP, {}), (sc.MVP, {}), (sc.RESULTS, {"chrono_enabled": True}),
                (sc.RESULTS, {"chrono_enabled": True}), (sc.FINAL_SUMMARY, {"chrono_enabled": True}),
                (sc.FINAL_SUMMARY, {"chrono_enabled": True, "victory_verified": True}),
                (sc.FINAL_SUMMARY, {"chrono_enabled": True, "victory_verified": True, "focus_ok": False})]

    def play(self):
        drv = Driver()
        out = []
        for state, kw in self.SEQUENCE * 2:
            out.append(drv.tick(state, **kw))
        return out, drv.machine.trail

    def test_same_inputs_give_the_same_decisions_and_trail(self):
        a, b = self.play(), self.play()
        self.assertEqual(a, b)

    def test_no_decision_ever_sends_input(self):
        for d in self.play()[0]:
            self.assertFalse(d.sends_input)

    def test_modes_are_always_known(self):
        for d in self.play()[0]:
            self.assertIn(d.mode, ad.MODES)

    def test_module_imports_only_the_classifier_and_dataclasses(self):
        src = (ROOT / "scripts" / "startup_adoption.py").read_text(encoding="utf-8")
        imports = re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M)
        self.assertEqual(sorted(set(imports)), ["dataclasses", "scripts"])
        for banned in ("winapi", "pyautogui", "inputs.press", "ctypes", "subprocess"):
            self.assertNotIn(banned, src)
        self.assertIsNone(re.search(r"\b(import|from)\s+(time|random|datetime)\b|\btime\.(time|monotonic|sleep)\(", src))

    def test_the_runtime_imports_neither_the_machine_nor_the_lobby_detector(self):
        for path in list((ROOT / "bloodhunt").glob("*.py")) + [ROOT / "BloodHuntAFK.py"]:
            text = path.read_text(encoding="utf-8")
            for name in ("startup_adoption", "lobby_detector"):
                with self.subTest((path.name, name)):
                    self.assertNotIn(name, text)


if __name__ == "__main__":
    unittest.main()
