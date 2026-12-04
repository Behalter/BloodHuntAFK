"""Feature #6 observation-only milestone through the real wave runtime loop (synthetic frames, fake devices).

With WAVE_ARCANA_OBSERVE off the runtime must be exactly as before; with it on the observer must change no decision, press nothing
and click nothing, and a failure inside it must not disturb the run.
"""
import unittest

from bloodhunt.wave_state import Phase, Rune

from tests.test_stun_runtime_integration import ARM, ACTIVE, CLEAR, END, RuntimeFixture, combat, frame


def shop(strip=0., bal=None):
    f = frame(Phase.COMBAT, Rune.UNKNOWN, CLEAR, screen="blessing_shop", markers=("shop",))
    f.strip, f.bal = strip, bal
    return f


ONE = {"1": .98, "2": .2, "4": .1}
# a match with two shop visits: the second shows a big picture change (a selection animation) before it closes
FLOW = (ARM + [ACTIVE] * 2 + [shop(5., ONE)] * 4 + [shop(70., ONE)] * 2 + [ACTIVE] * 3
        + [shop(5., ONE)] * 4 + [ACTIVE] * 3 + [END] * 2)


SUMMARY = frame(Phase.POST_MATCH, screen="final_summary", markers=("victory_header", "summary"))
FOUND = frame(Phase.UNKNOWN, screen="match_found")
# a match, its summary, then the next match loading while the owner opens the shop (before the runtime counts the new match)
BOUNDARY_FLOW = (ARM + [ACTIVE] * 2 + [shop(5., ONE)] * 3 + [ACTIVE] * 2 + [END] + [SUMMARY] * 3 + [FOUND] * 3
                 + [shop(5., ONE)] * 3 + [FOUND] * 2)


def run(flow, **kw):
    return RuntimeFixture(flow, trace=False, **kw).run()


def comparable(f):
    return ([(r["seconds"], r["match"], r["intent"], r["status"], r["details"]) for r in f.events],
            [tuple(sorted(r.items())) for r in f.samples], f.presses, f.clicks)


class ArcanaRuntimeTests(unittest.TestCase):
    def test_off_by_default_writes_nothing_and_says_nothing(self):
        f = run(FLOW)
        self.assertIsNone(f.arcana_rows)
        self.assertFalse([line for line in f.app_logs if "Arcana" in line or "arcana" in line])

    def test_explicitly_off_is_the_same_as_unset(self):
        self.assertEqual(comparable(run(FLOW, arcana=False)), comparable(run(FLOW)))

    def test_on_changes_no_decision_and_sends_no_input(self):
        off, on = run(FLOW, arcana=False), run(FLOW, arcana=True)
        self.assertEqual(comparable(on), comparable(off))
        self.assertTrue(on.arcana_rows)

    def test_on_writes_the_visits_and_a_summary_and_announces_itself(self):
        f = run(FLOW, arcana=True)
        opens = [r for r in f.arcana_rows if r["event"] == "visit_open"]
        closes = [r for r in f.arcana_rows if r["event"] == "visit_close"]
        self.assertEqual(len(opens), 2)
        self.assertEqual(len(closes), 2)
        self.assertIn("picture_changed=1", closes[0]["detail"])
        self.assertIn("picture_changed=0", closes[1]["detail"])
        summary = [r for r in f.arcana_rows if r["event"] == "session_summary"]
        self.assertEqual(len(summary), 1)
        self.assertIn("visits=2;per_match=1:2", summary[0]["detail"])
        self.assertTrue([line for line in f.app_logs if "Arcana observation is ON" in line and "no purchases" in line])
        self.assertTrue([line for line in f.app_logs if "No reference digits found" in line])   # none in the synthetic install

    def test_a_visit_still_open_when_the_session_ends_is_closed_and_summarised(self):
        f = run(ARM + [ACTIVE] * 2 + [shop(5., ONE)] * 5, arcana=True)
        closes = [r for r in f.arcana_rows if r["event"] == "visit_close"]
        self.assertEqual(len(closes), 1)
        self.assertIn("session_end", closes[0]["detail"])
        self.assertEqual(sum(r["event"] == "session_summary" for r in f.arcana_rows), 1)

    def test_a_failing_observer_cannot_disturb_the_run(self):
        off = run(FLOW, arcana=False)
        broken = run(FLOW, arcana=True, arcana_reader=lambda image, digits: 1 / 0)
        self.assertEqual(comparable(broken), comparable(off))
        self.assertEqual([line for line in broken.app_logs if "arcana observer disabled" in line],
                         ["arcana observer disabled: ZeroDivisionError"])

    def test_a_visit_made_while_the_next_match_loads_is_filed_under_the_next_match_and_not_verified(self):
        off, on = run(BOUNDARY_FLOW, arcana=False, replay=True), run(BOUNDARY_FLOW, arcana=True, replay=True)
        self.assertEqual(comparable(on), comparable(off))                  # the runtime's own counter and decisions are untouched
        opens = [(r["match"], r["visit_in_match"], r["runtime_match"], r["attribution"])
                 for r in on.arcana_rows if r["event"] == "visit_open"]
        self.assertEqual(opens, [("1", "1", "1", "session_start"), ("2", "1", "1", "screen_only")])
        change = [r for r in on.arcana_rows if r["event"] == "match_change"]
        self.assertEqual(len(change), 1)
        self.assertIn("source=screen:match_found", change[0]["detail"])

    def test_a_pause_inside_a_visit_closes_it_and_the_run_carries_on(self):
        index = len(ARM) + 2 + 2
        f = run(FLOW, arcana=True, pause_after=index)
        off = run(FLOW, arcana=False, pause_after=index)
        self.assertEqual(comparable(f), comparable(off))
        self.assertTrue(any("paused" in r["detail"] for r in f.arcana_rows if r["event"] == "visit_close"))

    def test_the_observer_file_is_closed_when_the_session_ends(self):
        import scripts.arcana_observer as module              # imported first so the runtime reuses this module object
        from unittest.mock import patch
        with patch.object(module.ArcanaObserver, "close", autospec=True, side_effect=module.ArcanaObserver.close) as closing:
            run(FLOW, arcana=True)
        self.assertGreaterEqual(closing.call_count, 1)

    def test_the_observer_is_not_imported_while_the_setting_is_off(self):
        import subprocess
        import sys
        code = ("import sys, bloodhunt.wave_runtime;"
                "sys.exit(0 if 'scripts.arcana_observer' not in sys.modules else 1)")
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True).returncode, 0)


def planned_shop(names, balance=1):
    f = shop(5., ONE)
    f.badge, f.balance = False, balance
    f.cards = tuple((n, .95, .4) for n in names)
    return f


def closed_with_badge():
    f = frame(Phase.COMBAT, Rune.COOLDOWN, CLEAR)
    f.badge = True
    return f


PLAN_FLOW = (ARM + [ACTIVE] * 2 + [closed_with_badge()] * 16 + [planned_shop(("iron_body", "first_blood", "ironclad"))] * 5
             + [ACTIVE] * 3 + [END] * 2)


class ArcanaPlannerRuntimeTests(unittest.TestCase):
    def test_off_by_default_writes_nothing(self):
        f = run(PLAN_FLOW, arcana=True)
        self.assertIsNone(f.plan_rows)

    def test_plan_without_the_observer_is_off_and_says_so(self):
        f = run(PLAN_FLOW, arcana=False, arcana_plan=True)
        self.assertIsNone(f.plan_rows)
        self.assertTrue([line for line in f.app_logs if "need WAVE_ARCANA_OBSERVE" in line])

    def test_plan_changes_no_decision_and_sends_no_input(self):
        off, on = run(PLAN_FLOW, arcana=True), run(PLAN_FLOW, arcana=True, arcana_plan=True)
        self.assertEqual(comparable(on), comparable(off))

    def test_the_plan_names_the_best_ranked_offer_next_to_the_owners_visit(self):
        f = run(PLAN_FLOW, arcana=True, arcana_plan=True)
        plans = [r for r in f.plan_rows if r["event"] == "plan"]
        self.assertEqual([(r["slot"], r["card"]) for r in plans], [("1", "first_blood")])
        self.assertEqual(plans[0]["match"], "1")
        self.assertEqual(plans[0]["attribution"], "session_start")
        self.assertTrue([r for r in f.plan_rows if r["event"] == "would_open"])
        self.assertEqual([r for r in f.plan_rows if r["event"] == "session_summary"][0]["detail"].split(";")[0], "would_click=1")
        self.assertTrue([line for line in f.app_logs if "Arcana planning is ON" in line and "no purchases" in line])

    def test_a_failing_planner_cannot_disturb_the_run(self):
        off = run(PLAN_FLOW, arcana=True)
        from unittest.mock import patch
        import scripts.arcana_planner as planner
        with patch.object(planner.ArcanaPlanner, "_feed", side_effect=ZeroDivisionError):
            broken = run(PLAN_FLOW, arcana=True, arcana_plan=True)
        self.assertEqual(comparable(broken), comparable(off))
        self.assertEqual([line for line in broken.app_logs if "arcana planner disabled" in line], ["arcana planner disabled: ZeroDivisionError"])


def buy_shop(names, balance=1, highlight=None):
    f = planned_shop(names, balance)
    return f


def gap():
    f = frame(Phase.COMBAT, Rune.COOLDOWN, CLEAR)
    f.badge = False
    return f


# the Rune tap is at the start; the window opens 5 s later (ten ticks of 0.5 s), then the store is opened by the bot
BUY_FLOW = (ARM + [ACTIVE] * 2 + [closed_with_badge()] * 15 + [planned_shop(("iron_body", "first_blood", "ironclad"))] * 8
            + [gap()] * 6 + [END] * 2)
NO_POINT_FLOW = ARM + [ACTIVE] * 2 + [gap()] * 30 + [END] * 2
# a red effect over the badge box for one or two ticks (D-A3-1, recorded at stage B2), then nothing: no point is available
FLICKER_FLOW = (ARM + [ACTIVE] * 2 + [gap()] * 14 + [closed_with_badge()] * 2 + [gap()] * 14 + [END] * 2)


class ArcanaBuyRuntimeTests(unittest.TestCase):
    def g_presses(self, f):
        return [p for p in f.presses if p[1] == "g"]

    def test_buying_is_off_by_default_and_sends_no_store_key_and_no_card_click(self):
        f = run(BUY_FLOW, arcana=True)
        self.assertEqual(self.g_presses(f), [])
        self.assertEqual(f.clicks, [])
        f = run(BUY_FLOW, arcana=True, arcana_plan=True)
        self.assertEqual(self.g_presses(f), [])
        self.assertEqual(f.clicks, [])

    def test_with_the_setting_on_the_bot_opens_the_store_clicks_the_best_card_and_does_not_press_g_again(self):
        f = run(BUY_FLOW, arcana=True, arcana_buy=True)
        self.assertEqual(len(self.g_presses(f)), 1)
        self.assertEqual([c[1] for c in f.clicks], [(960, 580)])                     # slot 1, first_blood, by the owner's order
        sent = [r for r in f.plan_rows if r["event"] == "sent"]
        self.assertEqual([r["detail"].split(";")[0:3] for r in sent], [["open", "key=g", "ok"], ["click", "ok", "x=960"]])
        self.assertEqual([r["detail"].split(";")[0] for r in sent], ["open", "click"])
        outcomes = [r for r in f.plan_rows if r["event"] == "click_outcome"]
        self.assertEqual(len(outcomes), 1)
        self.assertNotIn("failed", outcomes[0]["detail"])
        self.assertTrue([line for line in f.app_logs if "Arcana BUYING is ON" in line])

    def test_the_rune_decisions_are_the_same_with_buying_on_when_no_point_is_available(self):
        off, on = run(NO_POINT_FLOW, arcana=True), run(NO_POINT_FLOW, arcana=True, arcana_buy=True)
        self.assertEqual([p for p in on.presses if p[1] != "g"], off.presses)
        self.assertEqual(self.g_presses(on), [])
        self.assertEqual(on.clicks, off.clicks)

    def test_a_flicker_of_the_badge_never_opens_the_store(self):
        f = run(FLICKER_FLOW, arcana=True, arcana_buy=True)
        self.assertEqual(self.g_presses(f), [])
        self.assertEqual(f.clicks, [])

    def test_a_badge_that_stays_does_open_the_store(self):
        steady = ARM + [ACTIVE] * 2 + [gap()] * 12 + [closed_with_badge()] * 5 + [planned_shop(("iron_body", "first_blood", "ironclad"))] * 8 + [gap()] * 6 + [END] * 2
        f = run(steady, arcana=True, arcana_buy=True)
        self.assertEqual(len(self.g_presses(f)), 1)

    def test_no_visit_starts_within_five_seconds_of_a_rune_tap(self):
        flow = ARM + [ACTIVE] * 2 + [closed_with_badge()] * 6 + [END] * 2          # about 3 s after the tap
        f = run(flow, arcana=True, arcana_buy=True)
        self.assertEqual(self.g_presses(f), [])

    def test_buying_without_the_observer_is_off_and_says_so(self):
        f = run(BUY_FLOW, arcana=False, arcana_buy=True)
        self.assertEqual(self.g_presses(f), [])
        self.assertEqual(f.clicks, [])
        self.assertTrue([line for line in f.app_logs if "need WAVE_ARCANA_OBSERVE" in line])

    def test_a_store_key_that_is_one_of_the_bots_own_keys_turns_buying_off(self):
        for key in ("f", "x", "space", "", "nonsense"):
            f = run(BUY_FLOW, arcana=True, arcana_buy=True, arcana_key=key)
            self.assertEqual(self.g_presses(f), [], key)
            self.assertEqual([p for p in f.presses if p[1] == key and key not in ("f", "")], [], key)
            self.assertEqual(f.clicks, [], key)
            self.assertTrue([line for line in f.app_logs if "buying is off" in line], key)

    def test_a_different_store_key_is_the_one_pressed(self):
        f = run(BUY_FLOW, arcana=True, arcana_buy=True, arcana_key="g")
        self.assertEqual([p[1] for p in f.presses if p[1] not in ("f",)], ["g"])


    def test_a_pending_rune_tap_blocks_a_visit_even_when_the_five_second_rule_is_out_of_the_way(self):
        from unittest.mock import patch
        from bloodhunt import wave_runtime
        flow = ARM + [closed_with_badge()] * 6 + [END] * 2          # the tap is awaiting its acknowledgement for the first ticks
        with patch.object(wave_runtime, "ARCANA_AFTER_F", 0.0):
            f = run(flow, arcana=True, arcana_buy=True)
        self.assertEqual(self.g_presses(f), [])

    def test_a_hud_that_shows_no_settled_rune_state_blocks_a_visit(self):
        unsettled = frame(Phase.COMBAT, Rune.UNKNOWN, CLEAR)
        unsettled.badge = True
        flow = ARM + [ACTIVE] * 2 + [unsettled] * 30 + [END] * 2
        f = run(flow, arcana=True, arcana_buy=True)
        self.assertEqual(self.g_presses(f), [])


    def test_a_store_key_that_reads_as_held_is_never_pressed(self):
        f = run(BUY_FLOW, arcana=True, arcana_buy=True, held_keys=(0x47,))
        self.assertEqual(self.g_presses(f), [])

    def test_a_held_mouse_button_blocks_the_card_click(self):
        f = run(BUY_FLOW, arcana=True, arcana_buy=True, mouse_down=True)
        self.assertEqual(f.clicks, [])

    def test_the_mouse_goes_back_to_the_middle_of_the_game_after_the_card_click(self):
        f = run(BUY_FLOW, arcana=True, arcana_buy=True)
        self.assertEqual(f.click_kwargs, [{"park": (960, 540)}])


def badge_frame(f):
    f.badge = True
    return f


class VisitWindowTests(unittest.TestCase):
    """D-A4-2: a visit may not start from a HUD state in which the Rune controller is about to tap (B3, stage 3 on A4)."""

    def test_the_states_from_which_the_controller_taps_are_closed_and_the_calm_ones_are_open(self):
        from bloodhunt.wave_runtime import visit_window_open as window
        self.assertFalse(window("preparation", "active", None))          # the wave-end cancel is due
        self.assertFalse(window("combat", "ready", None))                # an activation is due
        for screen, rune in (("preparation", "ready"), ("preparation", "cooldown"), ("combat", "cooldown"), ("combat", "active")):
            self.assertTrue(window(screen, rune, None), (screen, rune))
        for screen, rune in (("preparation", "unknown"), ("combat", "unknown"), ("blessing_shop", "cooldown"), ("unknown", "ready")):
            self.assertFalse(window(screen, rune, None), (screen, rune))

    def test_the_five_second_rule_still_applies(self):
        from bloodhunt.wave_runtime import visit_window_open as window
        self.assertFalse(window("combat", "cooldown", 4.9))
        self.assertTrue(window("combat", "cooldown", 5.0))

    def g_presses(self, f):
        return [p for p in f.presses if p[1] == "g"]

    def test_a_badge_at_the_wave_end_opens_the_store_only_after_the_cancel_is_acknowledged(self):
        from unittest.mock import patch
        from bloodhunt import wave_runtime
        wave_end = [badge_frame(frame(Phase.PREPARATION, Rune.ACTIVE, CLEAR)) for _ in range(4)]
        after = [badge_frame(frame(Phase.PREPARATION, Rune.COOLDOWN, CLEAR)) for _ in range(40)]
        with patch.object(wave_runtime, "ARCANA_AFTER_F", 0.0):                 # only the new state gate and the pending gate act
            f = run(ARM + [ACTIVE] * 2 + wave_end + after + [END] * 2, arcana=True, arcana_buy=True)
        acknowledged = [float(r["seconds"]) for r in f.events if r["intent"] == "cancel" and r["status"] == "acknowledged"]
        opened = [float(r["seconds"]) for r in f.events if r["intent"] == "arcana"]
        self.assertTrue(acknowledged and opened)
        self.assertGreaterEqual(opened[0], acknowledged[0])
        self.assertFalse([r for r in f.events if "overlay" in r["details"]])

    def stalled_in(self, screen_phase, rune, guarded):
        """A badge shows while the HUD sits in a state from which the controller would tap; a blocked-ability frame keeps the
        controller itself from tapping, so only the visit gate is under test."""
        from unittest.mock import patch
        from bloodhunt import wave_runtime
        from tests.test_stun_runtime_integration import BLOCKED
        flow = ARM[:2] + [badge_frame(frame(screen_phase, rune, BLOCKED)) for _ in range(40)] + [END] * 2
        extra = patch.object(wave_runtime, "RUNE_TAP_STATES", wave_runtime.RUNE_TAP_STATES if guarded else ())
        with patch.object(wave_runtime, "ARCANA_AFTER_F", 0.0), extra:
            return run(flow, arcana=True, arcana_buy=True)

    def test_a_badge_in_a_state_from_which_the_controller_taps_opens_nothing(self):
        self.assertEqual(self.g_presses(self.stalled_in(Phase.COMBAT, Rune.READY, True)), [])

    def test_the_same_flow_without_the_state_gate_does_open(self):
        self.assertTrue(self.g_presses(self.stalled_in(Phase.COMBAT, Rune.READY, False)))

if __name__ == "__main__":
    unittest.main()
