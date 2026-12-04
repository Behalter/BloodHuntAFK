"""Feature #6: the buying decision core and the card readers, offline. Nothing here sends input or opens a recording."""
import json
import unittest
from pathlib import Path

import numpy as np

from scripts import arcana_buyer as ab
from scripts import arcana_cards as ac

ROOT = Path(__file__).resolve().parent.parent
ORDER = ab.load_order(ROOT / ab.ORDER_RELATIVE)
SET_A = ("close_quarters", "first_blood", "ironclad")          # best: first_blood (slot 1)
SET_B = ("swift_evasion", "deep_freeze", "boss_hunter")        # best: boss_hunter (slot 2)


def cards(*names, score=0.95, margin=0.4):
    return tuple((n, score, margin) for n in names)


class Driver:
    """Feeds one scenario to a Buyer at 10 samples a second and records every decision."""

    def __init__(self, buyer, **fixed):
        self.buyer, self.t, self.fixed, self.log = buyer, 0.0, dict(match=1, attribution="verified", window_ok=True,
                                                                     rune_clear=True, focus_ok=True), []
        self.fixed.update(fixed)

    def run(self, n, **kw):
        out = []
        for _ in range(n):
            self.t = round(self.t + 0.1, 3)
            d = self.buyer.step(ab.Obs(now=self.t, **{**self.fixed, **kw}))
            out.append(d)
            self.log.append(d)
        return out

    def actions(self):
        return [d.action for d in self.log if d.action not in ("hold", "idle")]


def closed_hud(**kw):
    return dict(shop="closed", badge=True, **kw)


def shop_view(names, balance=1, **kw):
    return dict(shop="open", badge=True, balance=balance, cards=cards(*names), **kw)


def one_purchase(d, names=SET_A, balance=1, highlight=None, after=None):
    """open -> shop shows the set -> click -> consequence. `after` are the kwargs of the samples after the click."""
    d.run(12, **closed_hud())
    d.run(4, **shop_view(names, balance))
    d.run(8, **(after or dict(shop="closed", badge=False)))
    return d


class ClassifyTests(unittest.TestCase):
    def test_a_click_is_never_classified_as_failed(self):
        outcomes = {ab.classify(b, h, c, s, a)[0] for b in (None, 1, 2) for h in (False, True) for c in (False, True)
                    for s in (False, True) for a in (None, 0, 1, 2)}
        self.assertEqual(outcomes, {ab.CONFIRMED, ab.CORROBORATED, ab.UNKNOWN})

    def test_confirmed_needs_the_highlight_and_a_persistent_consequence(self):
        self.assertEqual(ab.classify(1, True, True, False, None)[0], ab.CONFIRMED)
        self.assertEqual(ab.classify(2, True, False, True, 1)[0], ab.CONFIRMED)
        self.assertEqual(ab.classify(2, True, False, False, 1)[0], ab.CONFIRMED)        # the set may repeat (seen once)

    def test_one_kind_of_evidence_is_corroborated(self):
        self.assertEqual(ab.classify(1, False, True, False, None)[0], ab.CORROBORATED)
        self.assertEqual(ab.classify(1, True, False, False, 1)[0], ab.CORROBORATED)

    def test_no_evidence_is_unknown_and_a_contradiction_is_unknown(self):
        self.assertEqual(ab.classify(1, False, False, False, 1)[0], ab.UNKNOWN)
        outcome, evidence = ab.classify(3, True, True, False, None)
        self.assertEqual(outcome, ab.UNKNOWN)
        self.assertIn("closed_with_points_remaining", evidence)

    def test_an_unread_balance_before_the_click_cannot_confirm_a_closure(self):
        self.assertEqual(ab.classify(None, True, True, False, None)[0], ab.CORROBORATED)        # only the highlight counts


class InsideTheShopTests(unittest.TestCase):
    """The HUD badge is hidden while the shop is open (read on both recordings): inside it only the balance, or what was seen
    before the shop opened, counts."""

    def test_a_hidden_badge_inside_the_shop_is_not_zero_points(self):
        d = Driver(ab.Buyer(ORDER, ab.ACT))
        d.run(12, **closed_hud())
        d.run(16, shop="open", badge=False, balance=None, cards=cards(*SET_A))
        self.assertIn("click", d.actions())

    def test_without_any_earlier_badge_unread_points_hold_instead_of_buying(self):
        d = Driver(ab.Buyer(ORDER, ab.ACT))
        d.run(3, shop="closed", badge=None)
        d.run(8, shop="open", badge=False, balance=None, cards=cards(*SET_A))
        self.assertNotIn("click", d.actions())

    def test_a_shop_left_open_after_a_click_has_points_even_if_the_balance_cannot_be_read(self):
        d = Driver(ab.Buyer(ORDER, ab.ACT))
        d.run(12, **closed_hud())
        d.run(16, shop="open", badge=False, balance=None, cards=cards(*SET_A))
        d.run(10, shop="open", badge=False, balance=None, cards=cards(*SET_B))      # balance 3 has no reference digit
        d.run(10, shop="open", badge=False, balance=None, cards=cards(*SET_A))
        self.assertEqual([x.card for x in d.log if x.action == "click"][:2], ["first_blood", "boss_hunter"])
        self.assertEqual(d.buyer.outcomes[0][3], ab.CORROBORATED)
        self.assertIn("set_changed_balance_unread", d.buyer.outcomes[0][4])

    def test_the_owners_visit_that_the_buyer_ended_early_is_not_picked_up_again_every_sample(self):
        d = Driver(ab.Buyer(ORDER, ab.PLAN))
        d.run(2, shop="closed", badge=False)
        d.run(40, shop="open", badge=False, balance=0, cards=cards(*SET_A))       # a read zero: nothing to plan
        self.assertEqual([e[1] for e in d.buyer.events].count("visit_seen"), 1)
        d.run(3, shop="closed", badge=True)
        d.run(10, **shop_view(SET_A))
        self.assertEqual([x.card for x in d.log if x.action == "would_click"], ["first_blood"])


class PolicyTests(unittest.TestCase):
    def test_the_owner_order_is_loaded_in_full(self):
        self.assertEqual(ORDER, ("lethal_strike", "first_blood", "chain_lightning", "boss_hunter", "close_quarters", "deep_freeze",
                                 "iron_body", "indomitable", "ironclad", "swift_evasion", "final_prey"))

    def test_bad_order_files_give_an_empty_order(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            for text in ("", "{", json.dumps({"order": []}), json.dumps({"order": ["a", "a"]}), json.dumps({"order": [1]}),
                         json.dumps({"nope": 1})):
                path = Path(tmp) / "o.json"
                path.write_text(text, encoding="utf-8")
                self.assertEqual(ab.load_order(path), ())
        self.assertEqual(ab.load_order(Path("missing.json")), ())

    def test_best_ranked_offer_wins_and_ties_go_to_the_lower_slot(self):
        b = ab.Buyer(ORDER)
        self.assertEqual(b.choose(cards(*SET_A)), (1, "first_blood"))
        self.assertEqual(b.choose(cards(*SET_B)), (2, "boss_hunter"))
        self.assertEqual(b.choose(cards("iron_body", "lethal_strike", "lethal_strike")), (1, "lethal_strike"))

    def test_every_pair_of_cards_picks_the_better_ranked(self):
        b = ab.Buyer(ORDER)
        for i, a in enumerate(ORDER):
            for j, c in enumerate(ORDER):
                if i != j:
                    self.assertEqual(b.choose(cards(a, c, "final_prey"))[1], ORDER[min(i, j)])

    def test_a_card_outside_the_order_is_never_chosen(self):
        self.assertIsNone(ab.Buyer(ORDER).choose(cards("lethal_strike", "mystery", "first_blood")))


class ActModeTests(unittest.TestCase):
    def make(self, **kw):
        return Driver(ab.Buyer(ORDER, ab.ACT), **kw)

    def test_one_point_one_purchase_end_to_end(self):
        d = self.make()
        one_purchase(d, highlight=None)
        self.assertEqual(d.actions(), ["open", "click"])
        click = [x for x in d.log if x.action == "click"][0]
        self.assertEqual((click.slot, click.card), (1, "first_blood"))
        self.assertEqual(d.buyer.outcomes[0][3], ab.CORROBORATED)               # closed after a balance of 1, no highlight seen
        self.assertEqual(d.buyer.purchases, 1)
        self.assertEqual(d.buyer.state, ab.IDLE)

    def test_the_highlight_makes_it_confirmed(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(4, **shop_view(SET_A))
        d.run(2, **shop_view(SET_A, highlight=(False, True, False)))
        d.run(6, shop="closed", badge=False)
        self.assertEqual(d.buyer.outcomes[0][3], ab.CONFIRMED)

    def test_no_open_without_points_or_with_unknown_points(self):
        for badge in (False, None):
            d = self.make()
            d.run(10, shop="closed", badge=badge)
            self.assertEqual(d.actions(), [])

    def test_no_open_while_the_window_is_closed_or_the_rune_is_busy_or_the_match_is_unknown(self):
        for kw in ({"window_ok": False}, {"rune_clear": False}, {"match": None}, {"attribution": ""}, {"focus_ok": False},
                   {"paused": True}):
            d = self.make()
            d.run(10, **closed_hud(**kw))
            self.assertEqual(d.actions(), [], kw)

    def test_an_unread_slot_holds_and_then_closes_without_a_click(self):
        d = self.make()
        d.run(12, **closed_hud())
        partial = dict(shop="open", badge=True, balance=1, cards=((SET_A[0], .9, .4), (None, .3, .0), (SET_A[2], .9, .4)))
        d.run(40, **partial)
        self.assertEqual(d.actions(), ["open", "close"])
        self.assertEqual(d.buyer.purchases, 0)

    def test_a_single_good_sample_is_not_enough(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(2, **shop_view(SET_A))                  # the shop is seen after two samples; one more agreeing read is needed
        self.assertNotIn("click", d.actions())
        d.run(1, **shop_view(SET_A))
        self.assertIn("click", d.actions())

    def test_balance_unread_falls_back_to_the_badge_but_a_read_zero_blocks(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(16, shop="open", badge=True, balance=None, cards=cards(*SET_A))
        self.assertIn("click", d.actions())
        d = self.make()
        d.run(12, **closed_hud())
        d.run(6, shop="open", badge=True, balance=0, cards=cards(*SET_A))
        self.assertNotIn("click", d.actions())

    def test_the_ceiling_is_five_possible_purchases_per_match(self):
        d = self.make()
        for _ in range(5):
            one_purchase(d)
            d.run(15, shop="closed", badge=False)          # the points are spent: the badge is gone
        self.assertEqual(d.buyer.purchases, 5)
        before = len(d.actions())
        d.run(30, **closed_hud())
        self.assertEqual(len(d.actions()), before)
        self.assertEqual(d.log[-1].reason, "match_ceiling")
        d.run(5, **closed_hud(match=2))                # a new match: the budget is new
        self.assertIn("open", [x.action for x in d.log[-5:]])

    def fifth_purchase(self, after_open_samples):
        """Four purchases, then a fifth whose shop stays on screen (balance 0, the game closing it) for some samples."""
        d = self.make()
        for _ in range(4):
            one_purchase(d)
            d.run(15, shop="closed", badge=False)
        d.run(12, **closed_hud())
        d.run(4, **shop_view(SET_A, 1))
        shown = dict(shop="open", badge=False, balance=0, cards=cards(*SET_A))
        d.run(after_open_samples, **shown)
        return d

    def test_after_the_last_point_the_bot_waits_for_the_game_to_close_the_store_and_sends_no_g(self):
        """D-A5-1 (stage B3 on A5): a closing G pressed while the game was closing the store reopened it."""
        d = self.fifth_purchase(12)                      # the shop is still drawn for 1.2 s after the click
        d.run(10, shop="closed", badge=False)
        self.assertEqual(d.buyer.purchases, 5)
        self.assertEqual(d.actions().count("click"), 5)
        self.assertNotIn("close", d.actions())
        self.assertFalse(d.buyer.session_stopped)

    def test_a_store_that_does_not_close_by_itself_is_closed_once_the_wait_is_over(self):
        d = self.fifth_purchase(40)                      # 4 s on screen: the game did not close it
        self.assertEqual(d.actions().count("close"), 1)
        first_close = [i for i, x in enumerate(d.log) if x.action == "close"][0]
        click = [i for i, x in enumerate(d.log) if x.action == "click"][-1]
        self.assertGreaterEqual((first_close - click) * 0.1, ab.Config().autoclose_wait - 0.11)

    def test_the_wait_applies_to_the_no_points_close_as_well(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(4, **shop_view(SET_A, 1))
        d.run(12, shop="open", badge=False, balance=0, cards=cards(*SET_A))
        d.run(10, shop="closed", badge=False)
        self.assertNotIn("close", d.actions())

    def test_several_points_in_one_visit_buy_one_card_per_set(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(4, **shop_view(SET_A, balance=2))
        d.run(10, **shop_view(SET_B, balance=1))       # the next set, one point fewer
        d.run(6, shop="closed", badge=False)
        self.assertEqual([x.card for x in d.log if x.action == "click"], ["first_blood", "boss_hunter"])
        self.assertEqual([o[3] for o in d.buyer.outcomes], [ab.CORROBORATED, ab.CORROBORATED])

    def test_g_is_not_repeated_blindly(self):
        d = self.make()
        d.run(12, **closed_hud())
        out = d.run(60, **closed_hud())                # the shop never opens
        opens = [i for i, x in enumerate(d.log) if x.action == "open"]
        self.assertEqual(len(opens), 2)                # at most two attempts
        self.assertGreaterEqual((opens[1] - opens[0]) * 0.1, 1.5)            # after the timeout and the retry gap
        self.assertEqual(d.log[-1].reason, "open_attempts_used")
        self.assertEqual(d.buyer.outcomes, [])        # an unanswered G is neither a purchase nor a failure

    def test_a_visit_over_budget_is_closed(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(80, shop="open", badge=True, balance=1, cards=cards(*SET_A)[:2] + ((None, 0, 0),))
        self.assertIn("close", d.actions())
        self.assertNotIn("click", d.actions())

    def test_a_shop_that_cannot_be_closed_stops_the_session(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(60, shop="open", badge=True, balance=1, cards=((None, 0, 0),) * 3)
        self.assertTrue(d.buyer.session_stopped)
        n = len(d.actions())
        d.run(30, **closed_hud())
        self.assertEqual(len(d.actions()), n)

    def test_a_card_that_is_not_in_the_order_closes_the_shop(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(8, **shop_view(("lethal_strike", "mystery", "first_blood")))
        self.assertEqual(d.actions(), ["open", "close"])

    def test_no_consequence_is_unknown_stops_the_match_and_three_in_a_row_stop_the_session(self):
        d = self.make()
        for match in (1, 2, 3):
            d.run(12, **closed_hud(match=match))
            d.run(4, **shop_view(SET_A, match=match))
            d.run(30, **shop_view(SET_A, match=match))      # nothing changes after the click
            d.run(30, **closed_hud(match=match))
            self.assertEqual(d.buyer.outcomes[-1][3], ab.UNKNOWN)
        self.assertTrue(d.buyer.session_stopped)

    def test_an_unknown_outcome_blocks_the_rest_of_that_match_only(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(4, **shop_view(SET_A))
        d.run(30, **shop_view(SET_A))
        d.run(30, **closed_hud())
        n = len(d.actions())
        d.run(20, **closed_hud())
        self.assertEqual(len(d.actions()), n)
        self.assertEqual(d.log[-1].reason, "stopped_for_this_match")
        d.run(5, **closed_hud(match=2))
        self.assertIn("open", [x.action for x in d.log[-5:]])

    def test_the_shop_closing_after_the_last_point_is_not_a_failure(self):
        d = self.make()
        one_purchase(d)
        self.assertNotIn(ab.UNKNOWN, [o[3] for o in d.buyer.outcomes])
        self.assertFalse(d.buyer.match_stopped)

    def test_a_pause_with_a_click_outstanding_is_unknown_and_never_assumed(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(4, **shop_view(SET_A))
        d.run(2, **shop_view(SET_A, paused=True))
        self.assertEqual(d.buyer.outcomes[-1][3:], (ab.UNKNOWN, ("interrupted",)))
        self.assertEqual(d.buyer.state, ab.IDLE)

    def test_focus_loss_before_the_click_ends_the_visit_without_an_outcome(self):
        d = self.make()
        d.run(12, **closed_hud())
        d.run(2, **shop_view(SET_A, focus_ok=False))
        self.assertEqual(d.buyer.outcomes, [])
        self.assertEqual(d.buyer.state, ab.IDLE)

    def test_a_shop_opened_by_the_owner_is_never_clicked_in_act_mode(self):
        d = self.make()
        d.run(2, shop="closed", badge=False)
        d.run(20, **shop_view(SET_A))
        d.run(10, shop="closed", badge=False)
        self.assertNotIn("click", d.actions())
        self.assertNotIn("open", d.actions())
        self.assertNotIn("close", d.actions())
        self.assertEqual(d.buyer.purchases, 0)

    def test_attribution_labels_that_are_not_known_block_a_purchase(self):
        d = self.make(attribution="mystery")
        d.run(10, **closed_hud())
        self.assertEqual(d.actions(), [])


class TimingAndGuardTests(unittest.TestCase):
    def test_the_ceiling_also_closes_a_visit_that_is_still_open(self):
        b = ab.Buyer(ORDER, ab.ACT)
        d = Driver(b)
        d.run(12, **closed_hud())
        b.purchases = 5                                  # five possible purchases already, yet the shop stands open
        d.run(6, **shop_view(SET_A))
        self.assertNotIn("click", d.actions())
        self.assertIn("close", d.actions())

    def test_a_second_g_waits_for_the_retry_gap_after_the_screen_reads_closed(self):
        cfg = ab.Config(open_timeout=0.3, retry_gap=1.0)
        d = Driver(ab.Buyer(ORDER, ab.ACT, cfg))
        d.run(40, **closed_hud())
        opens = [i for i, x in enumerate(d.log) if x.action == "open"]
        self.assertEqual(len(opens), 2)
        self.assertGreaterEqual((opens[1] - opens[0]) * 0.1, 1.0 - 1e-9)

    def test_names_that_never_agree_twice_are_never_clicked(self):
        d = Driver(ab.Buyer(ORDER, ab.ACT))
        d.run(12, **closed_hud())
        for i in range(40):
            d.run(1, **shop_view(SET_A if i % 2 else SET_B))
        self.assertNotIn("click", d.actions())
        self.assertIn("close", d.actions())

    def test_the_visit_budget_closes_a_visit_whatever_the_other_timeouts_are(self):
        cfg = ab.Config(read_timeout=1000.0, visit_budget=2.0)
        d = Driver(ab.Buyer(ORDER, ab.ACT, cfg))
        d.run(12, **closed_hud())
        d.run(40, shop="open", badge=True, balance=1, cards=((None, 0, 0),) * 3)
        close_at = [i for i, x in enumerate(d.log) if x.action == "close"]
        self.assertTrue(close_at)
        self.assertLess((close_at[0] - 3) * 0.1, 3.0)
        self.assertIn("visit_budget", [e[1] for e in d.buyer.events])

    def test_plan_mode_says_would_open_again_for_each_new_window(self):
        d = Driver(ab.Buyer(ORDER, ab.PLAN))
        d.run(12, **closed_hud())
        d.run(3, shop="closed", badge=False)
        d.run(12, **closed_hud())
        self.assertEqual([x.action for x in d.log].count("would_open"), 2)


class BadgePersistenceTests(unittest.TestCase):
    """D-A3-1: on the recorded B2 run a red effect read as the badge for about 0.2 s and the bot opened an empty shop."""

    def make(self, mode=ab.ACT, **cfg):
        return Driver(ab.Buyer(ORDER, mode, ab.Config(**cfg) if cfg else None))

    def test_a_short_flicker_never_opens_the_shop(self):
        d = self.make()
        d.run(10, shop="closed", badge=False)
        d.run(2, shop="closed", badge=True)                 # about 0.2 s, as recorded
        d.run(40, shop="closed", badge=False)
        self.assertEqual(d.actions(), [])

    def test_flickers_with_gaps_never_add_up(self):
        d = self.make()
        for _ in range(8):
            d.run(4, shop="closed", badge=True)
            d.run(1, shop="closed", badge=False)
        self.assertEqual(d.actions(), [])

    def test_an_unread_badge_breaks_the_run(self):
        d = self.make()
        d.run(6, shop="closed", badge=True)
        d.run(1, shop="closed", badge=None)
        d.run(6, shop="closed", badge=True)
        self.assertEqual(d.actions(), [])
        d.run(6, shop="closed", badge=True)
        self.assertEqual(d.actions(), ["open"])

    def test_a_persistent_badge_opens_only_after_the_hold(self):
        d = self.make()
        out = d.run(20, shop="closed", badge=True)
        first = [i for i, x in enumerate(out) if x.action == "open"]
        self.assertEqual(len(first), 1)
        self.assertGreaterEqual((first[0]) * 0.1, ab.Config().badge_hold - 0.1 - 1e-9)       # t of the open minus the first present sample

    def test_the_hold_is_the_configured_one(self):
        d = self.make(badge_hold=3.0)
        d.run(25, shop="closed", badge=True)
        self.assertEqual(d.actions(), [])
        d.run(10, shop="closed", badge=True)
        self.assertEqual(d.actions(), ["open"])

    def test_a_badge_not_yet_persistent_is_unknown_not_no_points_for_the_owners_shop(self):
        d = self.make(ab.PLAN)
        d.run(3, shop="closed", badge=True)                   # the owner opens the shop at once
        d.run(6, shop="open", badge=False, balance=None, cards=cards(*SET_A))
        self.assertNotIn("would_click", d.actions())          # unknown points: hold, never a guess
        self.assertEqual(d.log[-1].reason, "points_unknown")
        d.run(3, shop="open", badge=False, balance=1, cards=cards(*SET_A))
        self.assertIn("would_click", d.actions())              # the read balance decides

    def test_a_flicker_before_a_real_badge_does_not_start_the_hold_early(self):
        d = self.make()
        d.run(2, shop="closed", badge=True)
        d.run(3, shop="closed", badge=False)
        out = d.run(20, shop="closed", badge=True)
        first = [i for i, x in enumerate(out) if x.action == "open"]
        self.assertGreaterEqual(first[0] * 0.1, ab.Config().badge_hold - 0.1 - 1e-9)

    def test_an_absent_badge_is_no_points_and_an_unread_one_is_unknown(self):
        d = self.make()
        d.run(5, shop="closed", badge=False)
        self.assertEqual(d.log[-1].reason, "no_points")
        d = self.make()
        d.run(5, shop="closed", badge=None)
        self.assertEqual(d.log[-1].reason, "points_unknown")
        d = self.make()
        d.run(5, shop="closed", badge=True)                    # present, not yet persistent
        self.assertEqual(d.log[-1].reason, "points_unknown")

    def test_a_zero_balance_read_in_the_shop_still_blocks_a_click(self):
        d = self.make()
        d.run(12, shop="closed", badge=True)
        d.run(10, shop="open", badge=False, balance=0, cards=cards(*SET_A))
        self.assertNotIn("click", d.actions())


class BalanceWaitTests(unittest.TestCase):
    """D-A3-1, second half: the bot's own first click waits for the settled in-shop balance, so a zero is seen before the click."""

    def make(self, mode=ab.ACT):
        d = Driver(ab.Buyer(ORDER, mode))
        d.run(12, **closed_hud())
        return d

    def test_the_first_click_waits_for_the_balance_and_goes_when_it_reads_one(self):
        d = self.make()
        d.run(8, shop="open", badge=False, balance=None, cards=cards(*SET_A))
        self.assertNotIn("click", d.actions())
        self.assertEqual(d.log[-1].reason, "waiting_for_balance")
        d.run(2, shop="open", badge=False, balance=1, cards=cards(*SET_A))
        self.assertIn("click", d.actions())

    def test_a_zero_read_while_waiting_closes_the_shop_and_never_clicks(self):
        d = self.make()
        d.run(6, shop="open", badge=False, balance=None, cards=cards(*SET_A))
        d.run(4, shop="open", badge=False, balance=0, cards=cards(*SET_A))
        self.assertNotIn("click", d.actions())
        self.assertIn("close", d.actions())

    def test_a_balance_that_never_reads_is_waited_for_then_the_persisted_badge_decides(self):
        d = self.make()
        out = d.run(30, shop="open", badge=False, balance=None, cards=cards(*SET_A))
        first = [i for i, x in enumerate(out) if x.action == "click"]
        self.assertEqual(len(first), 1)
        self.assertGreaterEqual(first[0] * 0.1, ab.Config().balance_wait - 0.3)
        self.assertIn("balance_unread", [e[1] for e in d.buyer.events])

    def test_the_wait_applies_to_the_bots_own_visit_only(self):
        d = Driver(ab.Buyer(ORDER, ab.PLAN))
        d.run(3, shop="closed", badge=True)
        d.run(6, shop="open", badge=False, balance=1, cards=cards(*SET_A))
        self.assertIn("would_click", d.actions())              # plan mode never waits
        d = Driver(ab.Buyer(ORDER, ab.ACT))
        d.run(12, **closed_hud(window_ok=False))                                   # a persistent badge, but the bot may not open
        d.run(4, shop="open", badge=False, balance=None, cards=cards(*SET_A))      # the owner opens it: never ours to click
        self.assertIn("would_click", d.actions())                                  # a plan, with no waiting
        self.assertNotIn("click", d.actions())
        self.assertNotIn("waiting_for_balance", [x.reason for x in d.log])

    def test_later_sets_of_the_same_visit_do_not_wait_again(self):
        d = self.make()
        d.run(16, shop="open", badge=False, balance=2, cards=cards(*SET_A))
        self.assertEqual(len([x for x in d.log if x.action == "click"]), 1)
        d.run(6, shop="open", badge=False, balance=None, cards=cards(*SET_B))       # balance 3 cannot be read
        self.assertEqual(len([x for x in d.log if x.action == "click"]), 2)


class PlanModeTests(unittest.TestCase):
    def test_plan_mode_never_opens_clicks_or_closes(self):
        d = Driver(ab.Buyer(ORDER, ab.PLAN))
        d.run(12, **closed_hud())
        d.run(30, **shop_view(SET_A))
        d.run(10, shop="closed", badge=False)
        self.assertFalse({x.action for x in d.log} & {"open", "click", "close"})
        self.assertEqual(d.buyer.purchases, 0)
        self.assertEqual(d.buyer.outcomes, [])

    def test_plan_mode_says_what_it_would_do_next_to_the_owners_visit(self):
        d = Driver(ab.Buyer(ORDER, ab.PLAN))
        d.run(12, **closed_hud())
        d.run(30, **shop_view(SET_A))
        d.run(10, shop="closed", badge=False)
        would = [x for x in d.log if x.action == "would_click"]
        self.assertEqual([(x.slot, x.card) for x in would], [(1, "first_blood")])
        self.assertEqual([x.action for x in d.log if x.action == "would_open"], ["would_open"])        # once per window
        self.assertIn("plan_followed", [e[1] for e in d.buyer.events])

    def test_plan_mode_plans_once_per_set_however_long_the_owner_takes(self):
        d = Driver(ab.Buyer(ORDER, ab.PLAN))
        d.run(12, **closed_hud())
        d.run(50, **shop_view(SET_A))                  # five seconds with no purchase
        self.assertEqual([x.card for x in d.log if x.action == "would_click"], ["first_blood"])

    def test_plan_mode_follows_a_two_point_visit(self):
        d = Driver(ab.Buyer(ORDER, ab.PLAN))
        d.run(12, **closed_hud())
        d.run(12, **shop_view(SET_A, balance=2))
        d.run(12, **shop_view(SET_B, balance=1))
        d.run(10, shop="closed", badge=False)
        self.assertEqual([x.card for x in d.log if x.action == "would_click"], ["first_blood", "boss_hunter"])


class ReaderTests(unittest.TestCase):
    BUNDLE = ROOT / ac.BUNDLE_RELATIVE

    def frame(self):
        return np.full((1080, 1920, 3), 40, np.uint8)

    def test_the_shipped_bundle_holds_every_catalog_card_and_only_bands(self):
        refs = ac.load_cards(self.BUNDLE)
        catalog = [c["id"] for c in json.loads((ROOT / "data/arcana/common_catalog.json").read_text(encoding="utf-8"))["cards"]]
        self.assertEqual(sorted(refs), sorted(catalog))
        for bands in refs.values():
            for band in bands:
                self.assertEqual(band.shape, (ac.NAME_Y[1] - ac.NAME_Y[0], ac.NAME_W))
                self.assertEqual(band.dtype, np.uint8)

    def test_a_missing_or_wrong_bundle_reads_as_no_references(self):
        self.assertEqual(ac.load_cards(Path("missing.npz")), {})
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.npz"
            np.savez(path, schema=np.array(99), card_a=np.zeros((1, 40, 220), np.uint8))
            self.assertEqual(ac.load_cards(path), {})

    def test_a_reference_band_placed_in_a_frame_is_read_and_a_blank_one_is_unread(self):
        refs = ac.load_cards(self.BUNDLE)
        f = np.zeros((1080, 1920, 3), np.uint8)
        for slot, card in enumerate(("lethal_strike", "swift_evasion", "final_prey")):
            band = refs[card][0]
            x0 = ac.SLOT_LEFTS[slot] + ac.NAME_X_OFFSET
            f[ac.NAME_Y[0]:ac.NAME_Y[1], x0:x0 + ac.NAME_W] = band[:, :, None]
        self.assertEqual([c[0] for c in ac.read_cards(f, refs)], ["lethal_strike", "swift_evasion", "final_prey"])
        blank = ac.read_cards(self.frame(), refs)
        self.assertEqual([c[0] for c in blank], [None, None, None])
        self.assertEqual(ac.read_cards(f, {}), ((None, -1.0, 0.0),) * 3)

    def test_the_badge_is_present_only_with_the_red_card_icon(self):
        f = self.frame()
        self.assertFalse(ac.badge_present(f))
        x0, y0, x1, y1 = ac.BADGE_BOX
        f[y0 + 5:y0 + 20, x0 + 5:x0 + 20] = (60, 60, 230)          # BGR red icon
        self.assertTrue(ac.badge_present(f))
        g = self.frame()
        g[y0 + 5:y0 + 20, x0 + 5:x0 + 20] = (230, 230, 230)        # white: the G key cap or text, not the icon
        self.assertFalse(ac.badge_present(g))

    def test_the_badge_counts_only_beside_the_hud_label(self):
        f = self.frame()
        x0, y0, x1, y1 = ac.BADGE_BOX
        f[y0 + 5:y0 + 20, x0 + 5:x0 + 20] = (60, 60, 230)
        self.assertTrue(ac.badge_present(f))
        self.assertFalse(ac.hud_label_present(f))
        self.assertFalse(ac.badge_visible(f))                  # a red scene or effect with no label beside it
        lx0, ly0, lx1, ly1 = ac.LABEL_BOX
        f[ly0 + 2:ly0 + 12, lx0 + 4:lx0 + 70] = (235, 235, 235)   # white label text
        self.assertTrue(ac.hud_label_present(f))
        self.assertTrue(ac.badge_visible(f))
        g = self.frame()
        g[ly0 + 2:ly0 + 12, lx0 + 4:lx0 + 70] = (235, 235, 235)
        self.assertFalse(ac.badge_visible(g))                  # the label alone is not a badge

    def test_a_red_hud_less_scene_fills_the_badge_box_but_is_not_a_badge(self):
        f = self.frame()
        f[:, :] = (40, 30, 200)                                # the red boss arena of the B2 recording, no HUD
        self.assertTrue(ac.badge_present(f))
        self.assertFalse(ac.badge_visible(f))

    def test_the_gates_reject_a_weak_score_and_an_ambiguous_margin(self):
        refs = ac.load_cards(self.BUNDLE)
        band = refs["lethal_strike"][0]
        f = np.zeros((1080, 1920, 3), np.uint8)
        x0 = ac.SLOT_LEFTS[0] + ac.NAME_X_OFFSET
        f[ac.NAME_Y[0]:ac.NAME_Y[1], x0:x0 + ac.NAME_W] = band[:, :, None]
        self.assertEqual(ac.read_slot(f, 0, {"a": [band]})[0], "a")
        self.assertIsNone(ac.read_slot(f, 0, {"a": [band], "b": [band]})[0])        # identical references: no margin
        rng = np.random.default_rng(3)
        noisy = np.clip(band.astype(np.float32) * 0.4 + rng.normal(0, 60, band.shape) + 60, 0, 255).astype(np.uint8)
        f[ac.NAME_Y[0]:ac.NAME_Y[1], x0:x0 + ac.NAME_W] = noisy[:, :, None]
        _, score, margin = ac.read_slot(f, 0, {"a": [band]})
        self.assertTrue(ac.NAME_MIN_MARGIN < score < ac.NAME_MIN_SCORE, score)      # the scenario: a margin that passes, a score that does not
        self.assertIsNone(ac.read_slot(f, 0, {"a": [band]})[0])

    def test_the_click_points_lie_inside_the_card_bodies(self):
        for slot in range(3):
            x, y = ac.slot_point(slot)
            self.assertTrue(ac.SLOT_LEFTS[slot] < x < ac.SLOT_LEFTS[slot] + ac.CARD_WIDTH)
            self.assertTrue(ac.BODY_Y[0] <= y <= ac.BODY_Y[1])

    def test_the_highlight_is_only_a_bright_card_body(self):
        f = self.frame()
        self.assertEqual(ac.highlighted(f), (False, False, False))
        x = ac.SLOT_LEFTS[1] + ac.BODY_X[0]
        f[ac.BODY_Y[0]:ac.BODY_Y[1], x:x + 160] = 240
        self.assertEqual(ac.highlighted(f), (False, True, False))


class IsolationTests(unittest.TestCase):
    def test_neither_module_imports_input_or_the_runtime(self):
        for name in ("arcana_buyer.py", "arcana_cards.py"):
            text = (ROOT / "scripts" / name).read_text(encoding="utf-8")
            for bad in ("pydirectinput", "pyautogui", "SendInput", "bloodhunt", "keyboard", "mouse"):
                self.assertNotIn(f"import {bad}", text)
                self.assertNotIn(f"from {bad}", text)

    def test_the_runtime_reaches_the_buyer_only_through_the_planner_and_acts_only_behind_the_buy_setting(self):
        for path in (ROOT / "bloodhunt").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("arcana_buyer", text)
            self.assertNotIn("arcana_cards", text)
        runtime = (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")
        self.assertEqual(runtime.count('.mode = arcana_planner.buyer.mode = "act"'), 1)
        before_act = runtime[:runtime.index('.mode = arcana_planner.buyer.mode = "act"')]
        self.assertIn('getattr(settings, "WAVE_ARCANA_BUY", False)', before_act[-900:])
        # the runner sends only through two callbacks, and each calls the same guard as every other input first
        planner = (ROOT / "scripts" / "arcana_planner.py").read_text(encoding="utf-8")
        self.assertNotIn("inputs", planner)
        self.assertEqual(planner.count("self.press("), 1)
        self.assertEqual(planner.count("self.click("), 1)
        for name in ("arcana_press", "arcana_click"):
            body = runtime[runtime.index(f"def {name}("):]
            body = body[:body.index("\n                def ", 10)]
            self.assertIn("safe_input()", body)
        self.assertEqual(runtime.count("inputs.click(*screen.to_screen(point), park="), 1)


if __name__ == "__main__":
    unittest.main()
