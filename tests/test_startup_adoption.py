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
        self.defaults = defaults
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

    def test_early_post_match_start_is_adopted_with_full_window_coverage(self):
        for state in (sc.MATCH_ENDING, sc.VICTORY_BANNER, sc.MVP):
            d = Driver().run(state, 4)
            with self.subTest(state):
                self.assertEqual((d.mode, d.status, d.coverage), (ad.ADOPT_CLOSEOUT, "adopted_partial", "full"))

    def test_results_start_has_partial_coverage_and_summary_start_none(self):
        self.assertEqual(Driver().run(sc.RESULTS, 4).coverage, "partial")
        self.assertEqual(Driver().run(sc.PROGRESSION, 4).coverage, "partial")
        d = Driver().run(sc.FINAL_SUMMARY, 4)
        self.assertEqual((d.coverage, d.status), ("none", "adopted_partial"))

    def test_loading_screens_have_no_match_to_adopt(self):
        for state in (sc.MATCH_FOUND, sc.MAP_LOADING):
            d = Driver().run(state, 4)
            with self.subTest(state):
                self.assertEqual((d.mode, d.status, d.requires_approval), (ad.NEXT_MATCH_WAIT, "", ""))
                self.assertTrue({"rune", "replay", "space"} <= set(d.blocked))

    def test_hero_selection_needs_approval_because_the_existing_hero_check_clicks(self):
        d = Driver().run(sc.HERO_SELECTION, 4)
        self.assertEqual((d.mode, d.status), (ad.NEXT_MATCH_WAIT, ""))
        self.assertIn("hero confirmation click", d.requires_approval)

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
        self.assertIn("possible defeat or draw", d.reason)

    def test_a_verified_victory_disarms_the_closeout_stop(self):
        drv = Driver()
        drv.run(sc.RESULTS, 4, victory_verified=True)
        drv.skip(ad.CLOSEOUT_LIMIT + 10)
        self.assertNotEqual(drv.tick(sc.RESULTS, victory_verified=True).mode, ad.PROTECTIVE_STOP)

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

    def test_resume_restarts_the_startup_limit_only_when_nothing_is_adopted(self):
        drv = Driver()
        drv.run(sc.UNKNOWN, 2)
        drv.skip(ad.UNKNOWN_STOP_AFTER - 5)
        drv.machine.resume(drv.t)
        self.assertNotEqual(drv.tick(sc.UNKNOWN).mode, ad.PROTECTIVE_STOP)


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

    def test_summary_after_a_partial_or_missing_window_holds_for_the_operator(self):
        for start in (sc.RESULTS, sc.PROGRESSION, sc.FINAL_SUMMARY):
            drv = Driver(chrono_enabled=True)
            drv.run(start, 3)
            d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
            with self.subTest(start):
                self.assertEqual(d.mode, ad.HOLD_OPERATOR)
                self.assertIn("chrono_window_unobserved", d.reason)
                self.assertTrue({"replay", "space"} <= set(d.blocked))

    def test_summary_after_a_full_window_follows_the_normal_closeout(self):
        drv = Driver(chrono_enabled=True)
        drv.run(sc.MVP, 3)
        d = drv.run(sc.FINAL_SUMMARY, 4, victory_verified=True, replay_button_active=True)
        self.assertEqual((d.mode, d.coverage, d.future), (ad.ADOPT_CLOSEOUT, "full", ("guarded_replay",)))

    def test_a_match_watched_from_combat_has_full_coverage_at_the_summary(self):
        drv = Driver(chrono_enabled=True, ability="clear")
        drv.run(combat_row("ready"), 4)
        drv.run(sc.MATCH_ENDING, 3)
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
