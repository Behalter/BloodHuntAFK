"""Feature #6 (Arcana Store): catalog, weighted ranking, recognition interface, supervised controller, input arbiter.

Everything here is offline and synthetic: no real card is used (the owner supplies the catalog) and nothing is wired
into the runtime. The cards below are test fixtures named TEST_*.
"""
import itertools
import json
import re
import tempfile
import unittest
from pathlib import Path

from scripts import arcana_catalog as cat
from scripts import arcana_controller as ctl
from scripts import arcana_ranking as rk
from scripts import arcana_recognition as rec
from scripts import input_arbiter as arb
from scripts.lifecycle_timeline import combine

ROOT = Path(__file__).resolve().parent.parent

DATA = {"schema": 1, "hero": "thor", "cards": [
    {"id": "TEST_DAMAGE", "names": ["Test Damage"], "effects": {"damage": 3}, "cost": 4},
    {"id": "TEST_CLEAR", "names": ["Test Clear"], "effects": {"wave_clear": 3}},
    {"id": "TEST_BOSS", "names": ["Test Boss", "Test  Boss!"], "effects": {"boss_utility": 3}},
    {"id": "TEST_SURVIVE", "names": ["Test Survive"], "effects": {"survivability": 3}},
    {"id": "TEST_MIXED", "names": ["Test Mixed"], "effects": {"damage": 2, "wave_clear": 2, "survivability": -1}},
    {"id": "TEST_BAD", "names": ["Test Bad"], "effects": {"damage": 1, "survivability": -5}},
    {"id": "TEST_ZERO", "names": ["Test Zero"], "effects": {"utility": 0}},
]}
CATALOG = cat.build(DATA)


def offers(*specs):
    """(card_id, price) per slot; a card_id of None is an unrecognized offer. The game always shows exactly THREE
    offers, so fewer specs are padded with unrecognized slots."""
    padded = list(specs) + [(None, None)] * (3 - len(specs))
    return tuple(rk.Offer(i, c, p) for i, (c, p) in enumerate(padded))


class CatalogTests(unittest.TestCase):
    def test_a_valid_catalog_identifies_cards_by_normalized_name(self):
        self.assertEqual(CATALOG.identify("TEST DAMAGE"), "TEST_DAMAGE")
        self.assertEqual(CATALOG.identify("  test-damage "), "TEST_DAMAGE")
        self.assertEqual(CATALOG.identify("Test Boss"), "TEST_BOSS")
        self.assertEqual(CATALOG.identify("test boss!!"), "TEST_BOSS")

    def test_an_unknown_name_is_unknown_never_a_near_match(self):
        for name in ("Test Damag", "Test Damages", "", "damage", "Test Damage 2"):
            self.assertIsNone(CATALOG.identify(name), name)
        self.assertIsNone(cat.EMPTY.identify("Test Damage"))

    def test_load_reads_a_json_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.json"
            path.write_text(json.dumps(DATA), encoding="utf-8")
            self.assertEqual(cat.load(path).identify("Test Clear"), "TEST_CLEAR")
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(cat.CatalogError):
                cat.load(path)

    def invalid(self, mutate):
        data = json.loads(json.dumps(DATA))
        mutate(data)
        with self.assertRaises(cat.CatalogError):
            cat.build(data)

    def test_bad_catalogs_are_rejected(self):
        self.invalid(lambda d: d.update(schema=2))
        self.invalid(lambda d: d.update(cards={}))
        self.invalid(lambda d: d["cards"].append(dict(d["cards"][0])))                      # duplicate id
        self.invalid(lambda d: d["cards"][0]["effects"].update(dmg=3))                      # unknown effect
        self.invalid(lambda d: d["cards"][0]["effects"].update(damage=float("nan")))
        self.invalid(lambda d: d["cards"][0]["effects"].update(damage=float("inf")))
        self.invalid(lambda d: d["cards"][0]["effects"].update(damage=True))
        self.invalid(lambda d: d["cards"][0]["effects"].update(damage=6))                   # above the scale
        self.invalid(lambda d: d["cards"][0]["effects"].update(damage="3"))
        self.invalid(lambda d: d["cards"][0].update(effects={}))
        self.invalid(lambda d: d["cards"][0].update(names=[]))
        self.invalid(lambda d: d["cards"][0].update(names=["!!!"]))
        self.invalid(lambda d: d["cards"][0].update(id=" TEST_DAMAGE"))
        self.invalid(lambda d: d["cards"][0].update(cost=-1))
        self.invalid(lambda d: d["cards"][0].update(cost=2.5))
        self.invalid(lambda d: d["cards"][1]["names"].append("test damage"))                # ambiguous name

    def test_an_empty_card_list_is_a_valid_catalog_of_nothing(self):
        self.assertEqual(cat.build({"schema": 1, "cards": []}).cards, {})

    def test_no_arcana_data_is_packaged_into_the_game_profiles(self):
        """The shipped catalog lives in data/arcana (not packaged by build.ps1), never in profiles/."""
        names = [p.name.lower() for p in (ROOT / "profiles").rglob("*") if p.is_file()]
        # the allowed files are the observer's reference digits and the planner's card-name strips (small grey crops); no catalog,
        # ranking or preference data
        self.assertEqual(sorted(n for n in names if "arcana" in n), ["arcana_cards.npz", "arcana_templates.npz"])


class RankingTests(unittest.TestCase):
    def pick(self, *specs, currency=100, **kw):
        return rk.rank(offers(*specs), CATALOG, currency, **kw)

    def test_the_stated_priority_order(self):
        self.assertEqual(self.pick(("TEST_SURVIVE", 1), ("TEST_BOSS", 1), ("TEST_DAMAGE", 1)).card_id, "TEST_DAMAGE")
        self.assertEqual(self.pick(("TEST_SURVIVE", 1), ("TEST_BOSS", 1)).card_id, "TEST_BOSS")
        self.assertEqual(self.pick(("TEST_SURVIVE", 1), ("TEST_CLEAR", 1)).card_id, "TEST_CLEAR")

    def test_damage_beats_wave_clear_only_by_the_tie_break_at_equal_weight(self):
        c = self.pick(("TEST_CLEAR", 1), ("TEST_DAMAGE", 1))
        self.assertEqual((c.card_id, c.score), ("TEST_DAMAGE", 15.0))
        self.assertEqual(rk.score_card(CATALOG.get("TEST_CLEAR"), rk.THOR_WEIGHTS)[0], 15.0)

    def test_a_mixed_card_is_scored_by_every_effect_including_drawbacks(self):
        score, parts = rk.score_card(CATALOG.get("TEST_MIXED"), rk.THOR_WEIGHTS)
        self.assertEqual(score, 2 * 5 + 2 * 5 - 1 * 2)
        self.assertEqual(sum(p[3] for p in parts), score)
        self.assertEqual({p[0] for p in parts}, {"damage", "wave_clear", "survivability"})

    def test_the_choice_does_not_depend_on_the_slot_order(self):
        specs = [("TEST_SURVIVE", 3), ("TEST_DAMAGE", 4), ("TEST_BOSS", 2)]
        chosen = {self.pick(*perm).card_id for perm in itertools.permutations(specs)}
        self.assertEqual(chosen, {"TEST_DAMAGE"})

    def test_ties_break_on_damage_then_wave_clear_then_the_lower_price_then_the_lower_slot(self):
        heavy = {"id": "TEST_TIE_PRICE_A", "names": ["Tie A"], "effects": {"damage": 3}}
        twin = {"id": "TEST_TIE_PRICE_B", "names": ["Tie B"], "effects": {"damage": 3}}
        c2 = cat.build({"schema": 1, "cards": [heavy, twin]})
        cheaper = rk.rank(offers(("TEST_TIE_PRICE_A", 9), ("TEST_TIE_PRICE_B", 5)), c2, 50)
        self.assertEqual((cheaper.card_id, cheaper.slot), ("TEST_TIE_PRICE_B", 1))
        same = rk.rank(offers(("TEST_TIE_PRICE_A", 5), ("TEST_TIE_PRICE_B", 5)), c2, 50)
        self.assertEqual((same.card_id, same.slot), ("TEST_TIE_PRICE_A", 0))

    def test_unknown_cards_are_never_bought(self):
        c = self.pick(("NOT_IN_CATALOG", 1), (None, 1), ("TEST_SURVIVE", 1))
        self.assertEqual((c.action, c.card_id), ("buy", "TEST_SURVIVE"))
        self.assertEqual([r.excluded for r in c.ranking], ["unknown_card", "not_recognized", ""])

    def test_no_recognized_card_is_a_skip_even_with_plenty_of_currency(self):
        for specs in ((("NOT_IN_CATALOG", 1),) * 3, ((None, None),) * 3):
            c = rk.rank(offers(*specs), CATALOG, 999)
            self.assertEqual(c.action, "skip", specs)
        self.assertEqual(rk.rank(offers(("TEST_DAMAGE", 1)), cat.EMPTY, 999).action, "skip")

    def test_unread_currency_or_price_holds_rather_than_assuming(self):
        self.assertEqual(self.pick(("TEST_DAMAGE", 4), currency=None).action, "hold")
        c = self.pick(("TEST_DAMAGE", None))
        self.assertEqual((c.action, c.reason.split(":")[0]), ("hold", "price_unread"))

    def test_insufficient_currency_skips_and_exact_currency_buys(self):
        self.assertEqual(self.pick(("TEST_DAMAGE", 5), currency=4).action, "skip")
        self.assertEqual(self.pick(("TEST_DAMAGE", 5), currency=5).action, "buy")
        self.assertEqual(self.pick(("TEST_DAMAGE", 5), currency=0).action, "skip")

    def test_an_unaffordable_best_card_no_longer_ends_the_search(self):
        """Superseded policy (PM): the next-best affordable positive-value card is bought; see
        AffordablePositiveValueTests."""
        c = self.pick(("TEST_DAMAGE", 50), ("TEST_SURVIVE", 1), currency=10)
        self.assertEqual((c.action, c.card_id), ("buy", "TEST_SURVIVE"))

    def test_a_card_that_is_not_worth_it_is_not_bought(self):
        for card in ("TEST_BAD", "TEST_ZERO"):
            self.assertEqual(self.pick((card, 1)).action, "skip", card)
        self.assertEqual(self.pick(("TEST_DAMAGE", 1), min_score=20).action, "skip")
        self.assertEqual(self.pick(("TEST_DAMAGE", 1), min_score=14.9).action, "buy")

    def test_custom_weights_change_the_choice(self):
        flipped = dict(rk.THOR_WEIGHTS, survivability=9.0, damage=1.0)
        self.assertEqual(self.pick(("TEST_DAMAGE", 1), ("TEST_SURVIVE", 1), weights=flipped).card_id, "TEST_SURVIVE")

    def test_the_weights_follow_the_owners_stated_order(self):
        w = rk.THOR_WEIGHTS
        self.assertEqual(w["damage"], w["wave_clear"])
        self.assertGreater(w["wave_clear"], w["boss_utility"])
        self.assertGreater(w["boss_utility"], w["survivability"])
        self.assertGreater(w["survivability"], w["utility"])
        self.assertEqual(set(w), set(cat.EFFECTS))

    def test_malformed_offers_hold(self):
        for bad in ((rk.Offer(0, "TEST_DAMAGE", 1), rk.Offer(0, "TEST_CLEAR", 1)), (rk.Offer(3, "TEST_DAMAGE", 1),)):
            self.assertEqual(rk.rank(bad, CATALOG, 99).action, "hold")

    def test_a_reading_with_fewer_or_more_than_three_offers_holds(self):
        """The game always shows exactly three offers: a different count is a failed reading, not a smaller store."""
        three = offers(("TEST_DAMAGE", 1), ("TEST_CLEAR", 1), ("TEST_BOSS", 1))
        for count in (0, 1, 2, 4):
            c = rk.rank(three[:count] if count < 3 else three + (rk.Offer(3, "TEST_BOSS", 1),), CATALOG, 99)
            with self.subTest(count):
                self.assertEqual((c.action, c.reason.split(":")[0]), ("hold", "incomplete_offer_set"))
        self.assertEqual(rk.rank(three, CATALOG, 99).action, "buy")

    def test_the_ranking_explains_every_offer_and_never_sends_input(self):
        c = self.pick(("TEST_DAMAGE", 1), ("NOT_IN_CATALOG", 1), ("TEST_BOSS", 1))
        self.assertEqual([r.slot for r in c.ranking], [0, 1, 2])
        self.assertTrue(all(r.contributions for r in c.ranking if not r.excluded))
        self.assertFalse(c.sends_input)

    def test_same_inputs_same_choice(self):
        a = self.pick(("TEST_DAMAGE", 4), ("TEST_BOSS", 2), ("TEST_MIXED", 3))
        self.assertEqual(a, self.pick(("TEST_DAMAGE", 4), ("TEST_BOSS", 2), ("TEST_MIXED", 3)))


class AffordablePositiveValueTests(unittest.TestCase):
    """Policy: buy the best AFFORDABLE POSITIVE-VALUE recognized card; abstain safely when that cannot be decided."""
    # TEST_DAMAGE 15, TEST_CLEAR 15, TEST_MIXED 18, TEST_BOSS 9, TEST_SURVIVE 6, TEST_BAD -5, TEST_ZERO 0
    def pick(self, specs, currency=100, **kw):
        return rk.rank(offers(*specs), CATALOG, currency, **kw)

    def test_the_best_card_is_bought_when_it_is_affordable(self):
        c = self.pick((("TEST_BOSS", 3), ("TEST_MIXED", 5), ("TEST_SURVIVE", 1)), currency=10)
        self.assertEqual((c.action, c.card_id, c.passed_over), ("buy", "TEST_MIXED", ()))
        self.assertEqual(c.reason, "highest_weighted_score")

    def test_an_unaffordable_best_card_falls_back_to_the_next_best_affordable_one(self):
        c = self.pick((("TEST_BOSS", 3), ("TEST_MIXED", 50), ("TEST_SURVIVE", 1)), currency=10)
        self.assertEqual((c.action, c.card_id, c.slot), ("buy", "TEST_BOSS", 0))
        self.assertEqual(c.passed_over, ((1, "TEST_MIXED", 50),))
        self.assertIn("passed over 1 better card", c.reason)

    def test_it_keeps_going_down_the_ranking_until_something_is_affordable(self):
        c = self.pick((("TEST_MIXED", 50), ("TEST_DAMAGE", 40), ("TEST_SURVIVE", 2)), currency=10)
        self.assertEqual((c.action, c.card_id), ("buy", "TEST_SURVIVE"))
        self.assertEqual([p[1] for p in c.passed_over], ["TEST_MIXED", "TEST_DAMAGE"])

    def test_when_nothing_is_affordable_it_skips_and_says_so(self):
        c = self.pick((("TEST_MIXED", 50), ("TEST_DAMAGE", 40), ("TEST_SURVIVE", 20)), currency=10)
        self.assertEqual(c.action, "skip")
        self.assertTrue(c.reason.startswith("no_affordable_positive_value_option"))
        self.assertEqual(len(c.passed_over), 3)

    def test_the_fallback_never_buys_a_card_that_is_not_positive_value(self):
        for cheap in ("TEST_BAD", "TEST_ZERO"):
            c = self.pick((("TEST_MIXED", 50), (cheap, 1)), currency=10)
            with self.subTest(cheap):
                self.assertEqual(c.action, "skip")
                self.assertEqual(c.passed_over, ((0, "TEST_MIXED", 50),))

    def test_a_better_card_with_an_unreadable_price_holds_rather_than_being_skipped(self):
        c = self.pick((("TEST_MIXED", None), ("TEST_SURVIVE", 1)), currency=10)
        self.assertEqual((c.action, c.slot), ("hold", 0))
        self.assertTrue(c.reason.startswith("price_unread"))

    def test_an_ambiguous_or_invalid_price_also_holds(self):
        ambiguous = (rk.Offer(0, "TEST_MIXED", 5, price_ambiguous=True), rk.Offer(1, "TEST_SURVIVE", 1), rk.Offer(2))
        c = rk.rank(ambiguous, CATALOG, 10)
        self.assertEqual((c.action, c.reason.split(":")[0]), ("hold", "price_ambiguous"))
        for bad in (-3, 2.5, True, "5"):
            c = self.pick((("TEST_MIXED", bad), ("TEST_SURVIVE", 1)), currency=10)
            with self.subTest(bad):
                self.assertEqual((c.action, c.reason.split(":")[0]), ("hold", "price_invalid"))

    def test_an_unreadable_price_below_an_affordable_better_card_does_not_matter(self):
        c = self.pick((("TEST_MIXED", 5), ("TEST_SURVIVE", None)), currency=10)
        self.assertEqual((c.action, c.card_id), ("buy", "TEST_MIXED"))
        c = rk.rank((rk.Offer(0, "TEST_MIXED", 5), rk.Offer(1, "TEST_SURVIVE", 3, price_ambiguous=True), rk.Offer(2)), CATALOG, 10)
        self.assertEqual((c.action, c.card_id), ("buy", "TEST_MIXED"))

    def test_an_unreadable_price_after_passing_over_unaffordable_cards_still_holds(self):
        c = self.pick((("TEST_MIXED", 50), ("TEST_BOSS", None), ("TEST_SURVIVE", 1)), currency=10)
        self.assertEqual((c.action, c.slot), ("hold", 1))
        self.assertEqual(c.passed_over, ((0, "TEST_MIXED", 50),))

    def test_when_nothing_is_worth_buying_an_unreadable_currency_does_not_turn_the_answer_into_a_hold(self):
        for currency in (None, -1, 2.5):
            c = self.pick((("TEST_BAD", 1), ("TEST_ZERO", 1)), currency=currency)
            with self.subTest(currency):
                self.assertEqual((c.action, c.reason.split(":")[0]), ("skip", "no_positive_value_option"))
        c = self.pick((("NOT_IN_CATALOG", 1),), currency=None)
        self.assertEqual(c.action, "skip")

    def test_unread_or_invalid_currency_holds_whatever_the_prices(self):
        for currency in (None, -1, 2.5, True, "10"):
            c = self.pick((("TEST_MIXED", 5), ("TEST_SURVIVE", 1)), currency=currency)
            with self.subTest(currency):
                self.assertEqual((c.action, c.reason.split(":")[0]),
                                 ("hold", "currency_unread" if currency is None else "currency_invalid"))

    def test_unknown_cards_are_excluded_and_do_not_block_a_recognized_purchase(self):
        c = self.pick((("NOT_IN_CATALOG", None), (None, None), ("TEST_SURVIVE", 3)), currency=10)
        self.assertEqual((c.action, c.card_id), ("buy", "TEST_SURVIVE"))
        c = self.pick((("NOT_IN_CATALOG", 1), ("TEST_MIXED", 50)), currency=10)
        self.assertEqual(c.action, "skip")

    def test_an_exactly_affordable_card_and_a_free_card_are_bought(self):
        self.assertEqual(self.pick((("TEST_MIXED", 10),), currency=10).action, "buy")
        self.assertEqual(self.pick((("TEST_MIXED", 0),), currency=0).action, "buy")
        self.assertEqual(self.pick((("TEST_MIXED", 1),), currency=0).action, "skip")

    def test_the_order_of_the_offers_does_not_change_the_choice(self):
        specs = [("TEST_MIXED", 50), ("TEST_BOSS", 3), ("TEST_SURVIVE", 1)]
        results = {(c.card_id, c.action) for c in (self.pick(p, currency=10) for p in itertools.permutations(specs))}
        self.assertEqual(results, {("TEST_BOSS", "buy")})

    def test_ties_among_affordable_cards_still_follow_damage_then_wave_clear_then_price_then_slot(self):
        c = self.pick((("TEST_CLEAR", 2), ("TEST_DAMAGE", 2)), currency=10)
        self.assertEqual(c.card_id, "TEST_DAMAGE")                              # equal score 15, damage breaks the tie
        c = self.pick((("TEST_DAMAGE", 50), ("TEST_CLEAR", 2), ("TEST_SURVIVE", 1)), currency=10)
        self.assertEqual(c.card_id, "TEST_CLEAR")                               # damage is unaffordable, the next tie member wins

    def test_every_weight_is_configurable_and_changes_the_fallback_order(self):
        specs = (("TEST_DAMAGE", 50), ("TEST_BOSS", 3), ("TEST_SURVIVE", 3))
        self.assertEqual(self.pick(specs, currency=10).card_id, "TEST_BOSS")
        flipped = dict(rk.THOR_WEIGHTS, survivability=9.0, boss_utility=1.0)
        self.assertEqual(self.pick(specs, currency=10, weights=flipped).card_id, "TEST_SURVIVE")
        for effect in cat.EFFECTS:
            self.assertIn(effect, rk.THOR_WEIGHTS)

    def test_the_approved_provisional_thor_weights(self):
        self.assertEqual(rk.THOR_WEIGHTS, {"damage": 5.0, "wave_clear": 5.0, "boss_utility": 3.0, "survivability": 2.0,
                                           "utility": 1.0, "economy": 1.0})

    def test_a_custom_threshold_moves_the_positive_value_line(self):
        c = self.pick((("TEST_MIXED", 50), ("TEST_SURVIVE", 1)), currency=10, min_score=7)
        self.assertEqual(c.action, "skip")                                      # survive scores 6, not above 7
        c = self.pick((("TEST_MIXED", 50), ("TEST_SURVIVE", 1)), currency=10, min_score=5)
        self.assertEqual((c.action, c.card_id), ("buy", "TEST_SURVIVE"))

    def test_the_policy_is_deterministic_and_sends_no_input(self):
        specs = (("TEST_MIXED", 50), ("TEST_BOSS", 3), (None, None))
        a, b = self.pick(specs, currency=10), self.pick(specs, currency=10)
        self.assertEqual(a, b)
        self.assertFalse(a.sends_input)

    def test_the_controller_acknowledges_the_fallback_purchase_by_its_own_price(self):
        tick = good(offers=offers(("TEST_MIXED", 50), ("TEST_BOSS", 3), ("TEST_SURVIVE", 1)), currency=10)
        c = live()
        s = c.step(0., tick)
        self.assertEqual((s.action, s.slot), ("click_offer", 1))                # the affordable TEST_BOSS, not the best card
        s = c.step(.5, good(offers=tick.offers, currency=7))                    # 10 - 3
        self.assertEqual(s.state, ctl.CONFIRMED)
        c2 = live()
        c2.step(0., tick)
        s = c2.step(.5, good(offers=tick.offers, currency=0))                   # 10 - 10 is not the price of the chosen card
        self.assertEqual(s.state, ctl.UNCONFIRMED)

    def test_the_controller_does_not_click_when_the_policy_abstains(self):
        for specs, currency in (((("TEST_MIXED", None), ("TEST_SURVIVE", 1)), 10), ((("TEST_MIXED", 50),), 10),
                                ((("TEST_MIXED", 5),), None), ((("NOT_IN_CATALOG", 1),), 10)):
            c = live()
            s = c.step(0., good(offers=offers(*specs), currency=currency))
            with self.subTest(specs):
                self.assertEqual((s.action, c.attempts), ("", 0))


class RecognitionTests(unittest.TestCase):
    def row(self, screen, phase="unknown"):
        markers = ("shop",) if screen == "blessing_shop" else ()
        return combine(0., phase, "unknown", screen, markers)

    def test_only_the_store_state_can_be_read_today(self):
        self.assertEqual(rec.READERS_AVAILABLE, {"store_open": True, "currency": False, "offers": False, "purchase_ack": False})

    def test_the_store_is_open_only_on_the_blessing_shop_label(self):
        self.assertEqual(rec.store_state(self.row("blessing_shop", "preparation")), "open")
        self.assertEqual(rec.store_state(self.row("unknown", "preparation")), "closed")
        self.assertEqual(rec.store_state(self.row("unknown", "combat")), "closed")
        for screen in ("unknown", "mvp", "results", "map_loading"):
            self.assertEqual(rec.store_state(self.row(screen)), "unknown", screen)

    def test_everything_else_is_unread_never_zero_or_empty_by_assumption(self):
        o = rec.observe(self.row("blessing_shop", "preparation"))
        self.assertEqual((o.store, o.currency, o.offers), ("open", None, ()))
        self.assertEqual(o.unread, ("currency", "offers", "purchase_ack"))

    def test_the_wave_phase_is_reported_only_when_the_runtime_sees_one(self):
        self.assertEqual(rec.observe(self.row("blessing_shop", "preparation")).phase, "preparation")
        self.assertEqual(rec.observe(self.row("unknown")).phase, "unknown")


def good(**kw):
    base = dict(store="open", stable=True, phase="preparation", currency=10,
                offers=offers(("TEST_SURVIVE", 3), ("TEST_DAMAGE", 4), ("TEST_BOSS", 2)),
                focus_ok=True, paused=False, lease_ok=True, rune_idle=True)
    base.update(kw)
    return ctl.Tick(**base)


def live(**kw):
    return ctl.ArcanaController(CATALOG, enabled=True, ui_verified=True, **kw)


class ControllerGateTests(unittest.TestCase):
    def test_it_is_off_by_default_and_does_nothing(self):
        c = ctl.ArcanaController(CATALOG)
        s = c.step(0., good())
        self.assertEqual((s.state, s.action, c.attempts), (ctl.DISABLED, "", 0))

    def test_enabled_but_unverified_only_plans(self):
        c = ctl.ArcanaController(CATALOG, enabled=True)
        s = c.step(0., good())
        self.assertEqual((s.action, s.dry_run, c.attempts), ("", True, 0))
        self.assertEqual(s.planned.card_id, "TEST_DAMAGE")
        self.assertEqual(len(c.planned), 1)

    def test_a_verified_store_clicks_the_best_affordable_offer_once(self):
        c = live()
        s = c.step(0., good())
        self.assertEqual((s.state, s.action, s.slot, c.attempts), (ctl.AWAIT_ACK, "click_offer", 1, 1))
        self.assertFalse(s.sends_input)

    def test_each_precondition_holds_with_its_own_reason(self):
        cases = (({"focus_ok": False}, "focus_lost"), ({"paused": True}, "paused"), ({"stable": False}, "store_not_stable"),
                 ({"phase": "combat"}, "phase_is_not_preparation"), ({"phase": "unknown"}, "phase_is_not_preparation"),
                 ({"rune_idle": False}, "rune_action_pending"), ({"lease_ok": False}, "input_not_granted"))
        for kw, reason in cases:
            c = live()
            s = c.step(0., good(**kw))
            with self.subTest(reason):
                self.assertEqual((s.state, s.action, s.reason, c.attempts), (ctl.HOLD, "", reason, 0))

    def test_a_closed_or_unknown_store_never_acts(self):
        for store in ("closed", "unknown"):
            c = live()
            self.assertEqual((c.step(0., good(store=store)).action, c.attempts), ("", 0))

    def test_unread_currency_unknown_cards_and_poor_offers_do_not_buy(self):
        for kw in ({"currency": None}, {"currency": 1}, {"offers": offers(("X", 1), ("Y", 1), (None, 1))},
                   {"offers": offers(("TEST_BAD", 1))}):
            c = live()
            s = c.step(0., good(**kw))
            with self.subTest(kw):
                self.assertEqual((s.action, c.attempts), ("", 0))


class ControllerAcknowledgementTests(unittest.TestCase):
    def test_the_click_is_acknowledged_by_the_currency_falling_by_exactly_the_price(self):
        c = live()
        c.step(0., good())
        s = c.step(.5, good(currency=6))                       # price 4, currency 10 -> 6
        self.assertEqual((s.state, c.visit_purchases, c.session_purchases), (ctl.CONFIRMED, 1, 1))

    def test_while_waiting_there_is_never_a_second_click(self):
        c = live()
        c.step(0., good())
        for i in range(1, 6):
            s = c.step(i * .5, good())
            self.assertEqual((s.state, s.action), (ctl.AWAIT_ACK, ""))
        self.assertEqual(c.attempts, 1)

    def test_a_confirmed_visit_buys_nothing_more(self):
        c = live()
        c.step(0., good())
        c.step(.5, good(currency=6))
        s = c.step(1., good(currency=6))
        self.assertEqual((s.state, s.action), (ctl.VISIT_DONE, ""))

    def test_a_second_purchase_in_a_visit_needs_the_limit_raised(self):
        c = live(max_per_visit=2)
        c.step(0., good())
        c.step(.5, good(currency=6))
        s = c.step(1., good(currency=6))
        self.assertEqual((s.action, c.attempts), ("click_offer", 2))

    def test_no_acknowledgement_in_time_is_unconfirmed_and_never_retried(self):
        c = live()
        c.step(0., good())
        s = c.step(ctl.ACK_TIMEOUT, good())
        self.assertEqual((s.state, s.needs_operator), (ctl.UNCONFIRMED, True))
        for i in range(10):
            t = c.step(4. + i, good())
            self.assertEqual(t.action, "")
        self.assertEqual(c.attempts, 1)

    def test_any_other_currency_change_is_unconfirmed_at_once(self):
        for after in (9, 5, 12, 0):
            c = live()
            c.step(0., good())
            s = c.step(.5, good(currency=after))
            with self.subTest(after):
                self.assertEqual((s.state, s.needs_operator), (ctl.UNCONFIRMED, True))
                self.assertIn("currency_changed_unexpectedly", s.reason)

    def test_the_store_closing_with_a_click_outstanding_is_not_assumed_to_have_worked(self):
        c = live()
        c.step(0., good())
        s = c.step(.5, good(store="closed"))
        self.assertEqual((s.state, c.session_purchases), (ctl.UNCONFIRMED, 0))

    def test_focus_loss_or_a_pause_with_a_click_outstanding_is_unconfirmed(self):
        for kw in ({"focus_ok": False}, {"paused": True}):
            c = live()
            c.step(0., good())
            s = c.step(.5, good(**kw))
            with self.subTest(kw):
                self.assertEqual((s.state, c.session_purchases), (ctl.UNCONFIRMED, 0))

    def test_an_unconfirmed_purchase_blocks_every_later_visit_until_the_operator_clears_it(self):
        c = live()
        c.step(0., good())
        c.step(5., good())
        c.step(6., good(store="closed"))
        s = c.step(7., good())
        self.assertEqual((s.action, s.needs_operator), ("", True))
        c.operator_cleared()
        c.step(8., good(store="closed"))
        self.assertEqual(c.step(9., good()).action, "click_offer")

    def test_a_new_visit_is_a_new_store_opening(self):
        c = live()
        c.step(0., good())
        c.step(.5, good(currency=6))
        c.step(1., good(store="closed"))
        s = c.step(2., good(currency=6))
        self.assertEqual((s.action, c.attempts, c.session_purchases), ("click_offer", 2, 1))

    def test_the_runaway_ceiling_stops_the_controller_far_beyond_any_plausible_session(self):
        """The old flat cap of three clicks per session is gone (see ControllerLimitTests); only a ceiling remains."""
        c = live(session_ceiling=2)
        for visit in range(2):
            c.step(visit * 10., good())
            c.step(visit * 10. + .5, good(currency=6))
            c.step(visit * 10. + 1., good(store="closed"))
        s = c.step(30., good())
        self.assertEqual((s.state, s.action), (ctl.LIMIT, ""))
        self.assertEqual(ctl.SESSION_CEILING, 1000)

    def test_the_counters_are_reported(self):
        c = live()
        c.step(0., good())
        s = c.step(.5, good(currency=6))
        self.assertEqual(s.counters, {"attempts": 1, "session_purchases": 1, "visit_purchases": 1,
                                      "consecutive_failures": 0})

    def test_identical_ticks_give_identical_steps(self):
        def play():
            c = live()
            return [c.step(i * .5, good(currency=10 if i < 3 else 6)) for i in range(8)]
        self.assertEqual(play(), play())


class ArbiterTests(unittest.TestCase):
    def test_priority_order_is_the_documented_one(self):
        self.assertEqual(arb.PRIORITY, (arb.CHRONO_FLOW, arb.RUNE_PENDING, arb.CLOSEOUT, arb.SMELT, arb.STARTUP_NAV,
                                        arb.ARCANA))

    def test_a_higher_priority_owner_in_progress_blocks_every_lower_one(self):
        for i, high in enumerate(arb.PRIORITY):
            for low in arb.PRIORITY[i + 1:]:
                v = arb.InputArbiter().request(low, 0., 5., active=(high,))
                with self.subTest((high, low)):
                    self.assertEqual((v.allowed, v.reason), (False, f"higher_priority_active:{high}"))

    def test_lower_priority_activity_does_not_block_a_higher_owner_without_a_lease(self):
        for i, high in enumerate(arb.PRIORITY):
            for low in arb.PRIORITY[i + 1:]:
                self.assertTrue(arb.InputArbiter().request(high, 0., 5., active=(low,)).allowed, (high, low))

    def test_only_one_lease_at_a_time_and_it_is_never_preempted(self):
        a = arb.InputArbiter()
        self.assertTrue(a.request(arb.ARCANA, 0., 5.).allowed)
        v = a.request(arb.CHRONO_FLOW, 1., 5.)
        self.assertEqual((v.allowed, v.reason), (False, "held_by:arcana"))

    def test_the_longest_wait_is_the_holders_ttl(self):
        a = arb.InputArbiter()
        a.request(arb.ARCANA, 0., 5.)
        self.assertFalse(a.request(arb.CHRONO_FLOW, 4.99, 5.).allowed)
        self.assertTrue(a.request(arb.CHRONO_FLOW, 5., 5.).allowed)
        self.assertEqual(a.holder(5.), arb.CHRONO_FLOW)

    def test_only_the_holder_can_release(self):
        a = arb.InputArbiter()
        a.request(arb.STARTUP_NAV, 0., 5.)
        self.assertFalse(a.release(arb.ARCANA))
        self.assertEqual(a.holder(1.), arb.STARTUP_NAV)
        self.assertTrue(a.release(arb.STARTUP_NAV))
        self.assertTrue(a.request(arb.ARCANA, 1., 5.).allowed)

    def test_the_holder_may_renew_its_own_lease(self):
        a = arb.InputArbiter()
        a.request(arb.ARCANA, 0., 5.)
        self.assertTrue(a.request(arb.ARCANA, 3., 5.).allowed)
        self.assertEqual(a.holder(7.), arb.ARCANA)

    def test_bad_requests_are_rejected(self):
        a = arb.InputArbiter()
        for ttl in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                a.request(arb.ARCANA, 0., ttl)
        with self.assertRaises(ValueError):
            a.request("unknown_owner", 0., 5.)

    def test_a_pending_rune_blocks_purchases_through_the_controller_inputs(self):
        a = arb.InputArbiter()
        v = a.request(arb.ARCANA, 0., 5., active=(arb.RUNE_PENDING,))
        c = live()
        s = c.step(0., good(lease_ok=v.allowed, rune_idle=False))
        self.assertEqual((v.allowed, s.action), (False, ""))

    def test_a_chrono_flow_blocks_startup_navigation_and_purchases(self):
        for owner in (arb.STARTUP_NAV, arb.ARCANA, arb.SMELT, arb.CLOSEOUT):
            self.assertFalse(arb.InputArbiter().request(owner, 0., 5., active=(arb.CHRONO_FLOW,)).allowed, owner)

    def test_the_arbiter_is_deterministic(self):
        def play():
            a = arb.InputArbiter()
            return [a.request(o, t, 2., active=act) for o, t, act in
                    ((arb.ARCANA, 0., ()), (arb.STARTUP_NAV, 1., ()), (arb.STARTUP_NAV, 2.5, (arb.RUNE_PENDING,)),
                     (arb.CHRONO_FLOW, 2.5, (arb.ARCANA,)))]
        self.assertEqual(play(), play())


class PurityTests(unittest.TestCase):
    MODULES = ("arcana_catalog", "arcana_ranking", "arcana_recognition", "arcana_controller", "arcana_ledger", "input_arbiter")

    def test_the_modules_import_no_capture_input_or_runtime_code(self):
        for name in self.MODULES:
            src = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8")
            imports = set(re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M))
            with self.subTest(name):
                self.assertFalse(imports - {"json", "math", "re", "dataclasses", "scripts", "pathlib"}, imports)
                self.assertIsNone(re.search(r"winapi|\binputs\.|\.click\(|\.press\(|ctypes|subprocess", src.split('"""', 2)[2]))

    def test_nothing_in_the_runtime_imports_them(self):
        for path in list((ROOT / "bloodhunt").glob("*.py")) + [ROOT / "BloodHuntAFK.py"]:
            text = path.read_text(encoding="utf-8")
            for name in self.MODULES:
                with self.subTest((path.name, name)):
                    self.assertNotIn(name, text)

    def test_the_only_arcana_setting_is_the_default_off_observation_switch(self):
        import bloodhunt.settings as settings
        # the Arcana settings are the observation switch and the plan-only switch, all three switches are off by default
        self.assertEqual([n for n in dir(settings) if "ARCANA" in n.upper()], ["ARCANA_KEY", "WAVE_ARCANA_BUY", "WAVE_ARCANA_OBSERVE", "WAVE_ARCANA_PLAN"])
        self.assertFalse(settings.WAVE_ARCANA_OBSERVE)
        self.assertFalse(settings.WAVE_ARCANA_PLAN)
        self.assertFalse(settings.WAVE_ARCANA_BUY)
        self.assertEqual(settings.ARCANA_KEY, "g")


if __name__ == "__main__":
    unittest.main()
