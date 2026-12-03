"""Feature #6: the owner-verified Common Arcana catalog, three non-rerollable offers, stacks and purchase limits.

Offline and input-free. The facts come from the owner's overview of the 11 Common Arcana (recorded in GitHub Issue
#6) and are universal across characters (the file was `thor_common_catalog.json` until 2026-12-01); no balance or
purchase acknowledgement is assumed anywhere, and a card never carries its own price. The oracle in these tests reads
the raw JSON files, not the catalog objects, so it checks the code against the data.
"""
import itertools
import json
import random
import re
import unittest
from pathlib import Path

from scripts import arcana_catalog as cat
from scripts import arcana_controller as ctl
from scripts import arcana_ledger as ledger
from scripts import arcana_ranking as rk

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "arcana"
FACTS = json.loads((DATA / "common_catalog.json").read_text(encoding="utf-8"))
STRATEGY = json.loads((DATA / "thor_strategy_provisional.json").read_text(encoding="utf-8"))
CAT = cat.load_default()
IDS = [c["id"] for c in FACTS["cards"]]
POOL = ("Lethal Strike", "Deep Freeze", "Chain Lightning", "Close Quarters", "First Blood", "Boss Hunter",
        "Final Prey", "Iron Body", "Indomitable", "Ironclad", "Swift Evasion")
WEIGHTS = {"damage": 5, "wave_clear": 5, "boss_utility": 3, "survivability": 2, "utility": 1, "economy": 1}

# What the owner recorded for each card (Issue #6, 2026-12-01).
EXPECTED_TEXT = {
    "Lethal Strike": ("Total Damage Bonus +10%", {"total_damage_bonus_pct": 10}),
    "Deep Freeze": ("Damage has a 3% chance to freeze enemies for 0.5 s; frozen enemies explode on defeat. Duplicate Arcana "
                    "increase the explosion damage.", {"freeze_chance_pct": 3, "freeze_duration_s": 0.5}),
    "Chain Lightning": ("Damage has a 20% chance to trigger chain lightning against multiple targets. Duplicate Arcana "
                        "increase the trigger chance.", {"trigger_chance_pct": 20}),
    "Close Quarters": ("20% bonus damage against close-range enemies", {"close_range_damage_bonus_pct": 20}),
    "First Blood": ("30% bonus damage against healthy enemies", {"healthy_enemy_damage_bonus_pct": 30}),
    "Boss Hunter": ("20% bonus damage against bosses", {"boss_damage_bonus_pct": 20}),
    "Final Prey": ("30% increase to Ultimate Ability charge speed", {"ultimate_charge_speed_increase_pct": 30}),
    "Iron Body": ("15% Health Bonus", {"health_bonus_pct": 15}),
    "Indomitable": ("5% Damage Reduction", {"damage_reduction_pct": 5}),
    "Ironclad": ("5% Block Rate", {"block_rate_pct": 5}),
    "Swift Evasion": ("2% Dodge Rate", {"dodge_rate_pct": 2}),
}
NAME_TO_ID = {c["names"][0]: c["id"] for c in FACTS["cards"]}


def raw_score(card_id):
    return sum(v * WEIGHTS[k] for k, v in STRATEGY["ratings"][card_id].items())


def raw_rating(card_id, effect):
    return STRATEGY["ratings"][card_id].get(effect, 0)


def trio(ids, prices=(3, 3, 3)):
    return tuple(rk.Offer(i, ids[i], prices[i]) for i in range(3))


def oracle(offer_set, currency):
    """Independent statement of the policy over the raw data. Returns (action, slot)."""
    ranked = sorted((o for o in offer_set if o.card_id is not None),
                    key=lambda o: (-raw_score(o.card_id), -raw_rating(o.card_id, "damage"),
                                   -raw_rating(o.card_id, "wave_clear"),
                                   o.price if isinstance(o.price, int) and not isinstance(o.price, bool) and o.price >= 0 else 10 ** 9,
                                   o.slot))
    if not ranked:
        return "skip", None
    if raw_score(ranked[0].card_id) <= 0:
        return "skip", None
    if not (isinstance(currency, int) and not isinstance(currency, bool) and currency >= 0):
        return "hold", None
    for o in ranked:
        if raw_score(o.card_id) <= 0:
            break
        ok = isinstance(o.price, int) and not isinstance(o.price, bool) and o.price >= 0 and not o.price_ambiguous
        if not ok:
            return "hold", o.slot
        if o.price <= currency:
            return "buy", o.slot
    return "skip", None


class FactsTests(unittest.TestCase):
    def test_the_catalog_has_exactly_the_eleven_common_arcana_with_their_observed_names(self):
        self.assertEqual(len(CAT.cards), 11)
        self.assertEqual([c.names[0] for c in CAT.cards.values()], list(POOL))
        self.assertEqual(set(IDS), {NAME_TO_ID[n] for n in POOL})

    def test_each_card_carries_the_recorded_text_and_numbers(self):
        for name, (text, values) in EXPECTED_TEXT.items():
            card = CAT.get(NAME_TO_ID[name])
            with self.subTest(name):
                self.assertEqual(card.facts.text, text)
                self.assertEqual(card.facts.values, values)

    def test_names_identify_cards_exactly_and_nothing_else_does(self):
        for name in POOL:
            self.assertEqual(CAT.identify(name), NAME_TO_ID[name])
            self.assertEqual(CAT.identify(name.upper() + " "), NAME_TO_ID[name])
        for wrong in ("Lethal", "Chain Lightning II", "Boss Hunters", "Frost Nova", ""):
            self.assertIsNone(CAT.identify(wrong), wrong)

    def test_a_card_never_carries_its_own_price_and_the_fixed_cost_is_recorded_once(self):
        self.assertTrue(all(c.cost is None for c in CAT.cards.values()))
        self.assertNotIn("price", FACTS["mechanics"])                      # the old key is gone
        self.assertEqual(FACTS["mechanics"]["card_cost"], 1)
        self.assertEqual(CAT.mechanics["card_cost"], 1)
        text = (DATA / "common_catalog.json").read_text(encoding="utf-8").lower()
        for word in ('"price"', '"currency"', '"balance"'):
            self.assertNotIn(word, text)
        self.assertEqual(text.count('"card_cost"'), 1)
        for entry in FACTS["cards"]:                                       # no card entry names a cost key anywhere
            blob = json.dumps(entry).lower()
            for word in ("price", "cost", "currency", "balance"):
                self.assertNotIn(word, blob.replace("total damage", ""), entry["id"])

    def test_the_catalog_is_universal_and_names_no_character(self):
        self.assertNotIn("hero", FACTS)
        self.assertEqual(CAT.hero, "")
        self.assertFalse((DATA / "thor_common_catalog.json").exists())      # the former name
        self.assertIn("Formerly named thor_common_catalog.json", FACTS["source"])
        self.assertIn("universal across playable characters", FACTS["source"])
        self.assertNotIn("thor", json.dumps(FACTS).lower().replace("thor_common_catalog.json", ""))

    def test_a_different_economy_that_adds_up_is_accepted_so_the_rule_is_the_sum_not_the_numbers(self):
        data = json.loads(json.dumps(FACTS))
        data["mechanics"].update(points_after_boss=1, points_per_standard_match=6)
        self.assertEqual(cat.build_facts(data).mechanics["points_per_standard_match"], 6)

    def test_the_match_economy_is_recorded_and_adds_up(self):
        m = FACTS["mechanics"]
        self.assertEqual((m["points_at_match_start"], m["points_after_each_wave_before_boss"], m["waves_before_boss"],
                          m["points_after_boss"], m["points_per_standard_match"]), (1, 1, 4, 0, 5))
        self.assertEqual(m["points_at_match_start"] + m["points_after_each_wave_before_boss"] * m["waves_before_boss"]
                         + m["points_after_boss"], m["points_per_standard_match"])
        for key in ("unspent_points_accumulate", "pending_offer_set_unchanged_by_accumulation", "bonuses_reset_each_match", "repeats"):
            self.assertTrue(m[key], key)
        for key in ("reroll", "skip_or_swap"):
            self.assertFalse(m[key], key)
        self.assertEqual((m["shop_title"], m["offers_per_selection"], m["stacking"]), ("BLESSING SHOP", 3, "cumulative"))
        self.assertNotIn("earn", m)                                          # the old "1 Arcana per round" field is gone

    def test_the_overview_mechanics_are_recorded_as_the_owner_stated_them(self):
        m = CAT.mechanics
        self.assertEqual((m["offers_per_selection"], m["reroll"], m["repeats"], m["stacking"]), (3, False, True, "cumulative"))
        self.assertIn("amount: null", m["notes"])                            # duplicate magnitudes stay unquantified
        self.assertIn("BLESSING SHOP", CAT.source)
        self.assertIn("COMMON ARCANA", CAT.source)

    def test_only_chain_lightning_and_deep_freeze_state_a_duplicate_effect_and_neither_quantifies_it(self):
        with_dups = {c.card_id: c.facts.duplicates for c in CAT.cards.values() if c.facts.duplicates}
        self.assertEqual(set(with_dups), {"chain_lightning", "deep_freeze"})
        for card_id, effect in (("chain_lightning", "trigger_chance"), ("deep_freeze", "explosion_damage")):
            [d] = with_dups[card_id]
            self.assertEqual((d.effect, d.change, d.amount, d.amount_source), (effect, "increases", None, ""))

    def test_final_prey_is_the_ultimate_charge_speed_and_not_the_awakening_rune(self):
        card = CAT.get("final_prey")
        self.assertNotIn("Awakening", card.facts.text)
        self.assertIn("NOT Awakening Rune", card.facts.notes)
        self.assertIn("ultimate_charge_speed_increase_pct", card.facts.values)

    def test_no_screenshot_or_account_identifier_is_in_the_repository_data(self):
        files = [p for p in DATA.rglob("*") if p.is_file()]
        self.assertEqual(sorted(p.name for p in files), ["common_catalog.json", "thor_preference_order.json", "thor_strategy_provisional.json"])
        for p in files:
            text = p.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"\d{6,}", text), p.name)                 # no UID-like digit runs
            self.assertNotRegex(text.lower(), r"uid|username|account|gamertag|steam")
        self.assertIn("private", FACTS["source"])
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp"):
            self.assertEqual(list(DATA.rglob(ext)), [])


class SeparationTests(unittest.TestCase):
    def test_the_facts_file_holds_no_rating_weight_or_score(self):
        for c in FACTS["cards"]:
            self.assertFalse({"effects", "ratings", "weight", "score"} & set(c), c["id"])
        self.assertNotIn("ratings", FACTS)

    def test_the_strategy_file_holds_no_card_text_and_says_it_is_provisional_and_unmeasured(self):
        self.assertEqual(STRATEGY["status"], "provisional")
        self.assertIn("NOT measured", STRATEGY["basis"])
        self.assertIn("meant to be edited", STRATEGY["basis"])
        text = json.dumps(STRATEGY)
        for card in EXPECTED_TEXT.values():
            self.assertNotIn(card[0], text)

    def test_every_card_is_rated_with_allowed_categories_on_the_zero_to_five_scale(self):
        self.assertEqual(set(STRATEGY["ratings"]), set(IDS))
        for card_id, ratings in STRATEGY["ratings"].items():
            for effect, value in ratings.items():
                self.assertIn(effect, cat.EFFECTS)
                self.assertTrue(0 <= value <= 5, (card_id, effect))

    def test_no_per_stack_improvement_is_invented(self):
        self.assertEqual(STRATEGY["duplicate_delta"], {})
        self.assertTrue(all(not c.duplicate_delta for c in CAT.cards.values()))

    def test_the_strategy_never_changes_the_facts(self):
        bare = cat.load_default(strategy_path=None)
        for card_id in IDS:
            self.assertEqual(bare.get(card_id).facts, CAT.get(card_id).facts)
            self.assertEqual(bare.get(card_id).effects, {})
            self.assertTrue(CAT.get(card_id).effects)

    def test_a_replaced_strategy_changes_scores_and_nothing_in_the_facts(self):
        swapped = json.loads(json.dumps(STRATEGY))
        swapped["ratings"]["iron_body"] = {"damage": 5}
        other = cat.apply_strategy(cat.load_default(strategy_path=None), swapped)
        self.assertEqual(rk.score_card(other.get("iron_body"), rk.THOR_WEIGHTS)[0], 25)
        self.assertEqual(other.get("iron_body").facts, CAT.get("iron_body").facts)

    def test_unrated_cards_are_never_bought(self):
        bare = cat.load_default(strategy_path=None)
        c = rk.rank(trio(IDS[:3]), bare, 99)
        self.assertEqual(c.action, "skip")
        self.assertEqual({r.excluded for r in c.ranking}, {"unrated_card"})

    def test_no_effect_is_counted_under_both_damage_and_boss_utility(self):
        r = STRATEGY["ratings"]
        self.assertNotIn("boss_utility", r["lethal_strike"])
        self.assertEqual(set(r["boss_hunter"]), {"boss_utility"})
        for card_id, ratings in r.items():
            self.assertFalse({"damage", "boss_utility"} <= set(ratings) and card_id != "x", card_id)

    def test_the_owners_clear_speed_candidates_outrank_everything_else_and_survivability_ranks_last(self):
        score = {i: raw_score(i) for i in IDS}
        top4 = {"lethal_strike", "chain_lightning", "close_quarters", "first_blood"}
        self.assertGreater(min(score[i] for i in top4), max(score[i] for i in IDS if i not in top4))
        self.assertGreater(score["boss_hunter"], max(score[i] for i in ("iron_body", "indomitable", "ironclad", "swift_evasion")))
        self.assertEqual(max(score, key=score.get), "lethal_strike")

    def test_the_catalog_loaders_reject_what_does_not_belong_in_a_facts_file(self):
        def bad(mutate):
            data = json.loads(json.dumps(FACTS))
            mutate(data)
            with self.assertRaises(cat.CatalogError):
                cat.build_facts(data)
        bad(lambda d: d["cards"][0]["facts"].update(price=3))
        bad(lambda d: d["cards"][0]["facts"].update(cost=3))
        bad(lambda d: d["cards"][0]["facts"]["values"].update(price_in_arcana=1))
        bad(lambda d: d["cards"][0].update(effects={"damage": 3}))
        bad(lambda d: d["cards"][0].update(weight=3))
        bad(lambda d: d["mechanics"].update(price=1))                                               # renamed card_cost
        bad(lambda d: d.update(hero="thor"))                                                          # universal: no hero
        bad(lambda d: d["mechanics"].update(card_cost=0))
        bad(lambda d: d["mechanics"].update(card_cost=True))
        bad(lambda d: d["mechanics"].update(card_cost=1.5))
        bad(lambda d: d["mechanics"].update(points_per_standard_match=6))                             # must add up
        bad(lambda d: d["mechanics"].update(points_after_boss=-1))
        bad(lambda d: d["mechanics"].update(points_after_boss=1))                                    # 1+4+1 is not 5
        bad(lambda d: d["mechanics"].update(points_at_match_start=-1, points_after_each_wave_before_boss=2,
                                            waves_before_boss=3))                                    # sums to 5 but starts negative
        bad(lambda d: d["cards"][0]["facts"].update(text=""))
        bad(lambda d: d["cards"][0]["facts"].update(values={}))
        bad(lambda d: d["cards"][1]["facts"]["duplicates"][0].update(amount=5))                       # a number needs a source
        bad(lambda d: d["cards"][1]["facts"]["duplicates"][0].update(change="doubles"))
        bad(lambda d: d["cards"][1].update(id=d["cards"][0]["id"]))
        bad(lambda d: d.update(kind="strategy"))

    def test_a_stated_duplicate_amount_is_accepted_only_with_its_source(self):
        data = json.loads(json.dumps(FACTS))
        data["cards"][2]["facts"]["duplicates"][0].update(amount=5, amount_source="game text, Chain Lightning")
        self.assertEqual(cat.build_facts(data).get("chain_lightning").facts.duplicates[0].amount, 5)

    def test_the_strategy_loader_rejects_bad_input(self):
        base = cat.load_default(strategy_path=None)

        def bad(mutate):
            data = json.loads(json.dumps(STRATEGY))
            mutate(data)
            with self.assertRaises(cat.CatalogError):
                cat.apply_strategy(base, data)
        bad(lambda d: d["ratings"].update(no_such_card={"damage": 1}))
        bad(lambda d: d["ratings"]["iron_body"].update(typo=1))
        bad(lambda d: d["ratings"]["iron_body"].update(survivability=9))
        bad(lambda d: d.update(status=""))
        bad(lambda d: d.update(kind="facts"))
        bad(lambda d: d["duplicate_delta"].update(no_such_card={"damage": 1}))


class ThreeOfferTests(unittest.TestCase):
    TRIPLES = list(itertools.combinations(IDS, 3))

    def test_there_are_165_possible_three_card_sets_and_each_matches_the_oracle(self):
        self.assertEqual(len(self.TRIPLES), 165)
        for ids in self.TRIPLES:
            offers = trio(ids)
            c = rk.rank(offers, CAT, 99)
            action, slot = oracle(offers, 99)
            with self.subTest(ids):
                self.assertEqual((c.action, c.slot), (action, slot))
                self.assertEqual(c.action, "buy")
                self.assertIn(c.card_id, ids)                       # only ever one of the three offered cards

    def test_the_chosen_score_does_not_depend_on_which_slot_each_card_is_in(self):
        for ids in self.TRIPLES:
            scores = {rk.rank(trio(perm), CAT, 99).score for perm in itertools.permutations(ids)}
            with self.subTest(ids):
                self.assertEqual(len(scores), 1)

    def test_the_card_is_order_independent_unless_two_cards_tie_exactly_and_then_the_lower_slot_wins(self):
        for ids in self.TRIPLES:
            cards = {rk.rank(trio(perm), CAT, 99).card_id for perm in itertools.permutations(ids)}
            with self.subTest(ids):
                if len(cards) > 1:
                    self.assertTrue(cards <= {"close_quarters", "first_blood"})             # identical provisional ratings
                    for perm in itertools.permutations(ids):
                        if perm[0] in cards:
                            self.assertEqual(rk.rank(trio(perm), CAT, 99).card_id, perm[0] if perm[0] in cards else None)

    def test_exactly_three_offers_are_required_and_there_is_no_reroll(self):
        three = trio(("lethal_strike", "iron_body", "boss_hunter"))
        for bad in (three[:2], three[:1], (), three + (rk.Offer(3, "boss_hunter", 1),)):
            self.assertEqual(rk.rank(bad, CAT, 99).action, "hold")
        actions = set()
        rng = random.Random(6)
        for _ in range(300):
            ids = [rng.choice(IDS) for _ in range(3)]
            actions.add(rk.rank(trio(ids, (rng.randint(0, 9),) * 3), CAT, rng.choice([None, 0, 3, 99])).action)
        self.assertTrue(actions <= {"buy", "skip", "hold"})
        for module in ("arcana_ranking", "arcana_controller"):
            code = (ROOT / "scripts" / f"{module}.py").read_text(encoding="utf-8").split('"""', 2)[2]
            self.assertNotIn("reroll", code.lower(), module)

    def test_a_set_of_only_defensive_cards_still_buys_the_best_of_them_not_a_better_card_it_was_not_offered(self):
        c = rk.rank(trio(("swift_evasion", "ironclad", "iron_body")), CAT, 99)
        self.assertEqual((c.action, c.card_id), ("buy", "iron_body"))

    def test_the_same_card_may_appear_twice_in_one_set(self):
        c = rk.rank(trio(("chain_lightning", "chain_lightning", "iron_body"), (5, 2, 1)), CAT, 99)
        self.assertEqual((c.action, c.card_id, c.slot), ("buy", "chain_lightning", 1))        # equal cards: the cheaper slot
        c = rk.rank(trio(("chain_lightning", "chain_lightning", "iron_body"), (2, 2, 1)), CAT, 99)
        self.assertEqual(c.slot, 0)
        self.assertEqual(sum(1 for r in c.ranking if r.card_id == "chain_lightning"), 2)

    def test_affordability_with_the_real_cards(self):
        c = rk.rank(trio(("lethal_strike", "chain_lightning", "iron_body"), (50, 3, 1)), CAT, 10)
        self.assertEqual((c.action, c.card_id), ("buy", "chain_lightning"))
        self.assertEqual(c.passed_over, ((0, "lethal_strike", 50),))
        c = rk.rank(trio(("lethal_strike", "chain_lightning", "iron_body"), (50, 40, 30)), CAT, 10)
        self.assertEqual(c.action, "skip")
        c = rk.rank(trio(("lethal_strike", "chain_lightning", "iron_body"), (None, 3, 1)), CAT, 10)
        self.assertEqual(c.action, "hold")                                                    # a better card's price is unread
        c = rk.rank(trio(("lethal_strike", "chain_lightning", "iron_body"), (3, 3, 1)), CAT, None)
        self.assertEqual(c.action, "hold")

    def test_property_test_over_seeded_random_scenarios(self):
        rng = random.Random(20261201)
        for n in range(3000):
            ids = [rng.choice(IDS + [None, "not_in_catalog"]) for _ in range(3)]
            prices = [rng.choice([None, 0, 1, 2, 3, 5, 8, 13, -1, 2.5, True]) for _ in range(3)]
            ambiguous = [rng.random() < .08 for _ in range(3)]
            offers = tuple(rk.Offer(i, ids[i], prices[i], ambiguous[i]) for i in range(3))
            currency = rng.choice([None, 0, 1, 4, 9, 100, -2, 3.5])
            c = rk.rank(offers, CAT, currency)
            expected = oracle(tuple(o for o in offers if o.card_id in IDS), currency)
            with self.subTest(n):
                self.assertEqual(c.action, expected[0], (ids, prices, ambiguous, currency))
                if c.action == "buy":
                    self.assertEqual(c.slot, expected[1], (ids, prices, ambiguous, currency))
                if c.action == "buy":
                    self.assertIn(offers[c.slot].card_id, IDS)
                    self.assertGreater(c.score, 0)
                    self.assertLessEqual(c.price, currency)
                self.assertFalse(c.sends_input)


class StackTests(unittest.TestCase):
    def test_without_a_ledger_a_repeat_scores_like_the_first_copy(self):
        a = rk.rank(trio(("chain_lightning", "iron_body", "ironclad")), CAT, 99)
        self.assertEqual(a.score, raw_score("chain_lightning"))
        self.assertEqual(a.ranking[0].owned_at_least, 0)

    def test_verified_owned_counts_never_change_a_score_the_game_does_not_quantify(self):
        led = ledger.OwnedLedger()
        base = rk.rank(trio(("chain_lightning", "deep_freeze", "lethal_strike")), CAT, 99).score
        for _ in range(3):
            led.record_verified("chain_lightning", "owned-cards panel read")
        led.record_verified("deep_freeze", "owned-cards panel read")
        scores = rk.rank(trio(("chain_lightning", "deep_freeze", "lethal_strike")), CAT, 99, ledger=led)
        self.assertEqual(scores.score, base)
        by_id = {r.card_id: r for r in scores.ranking}
        self.assertEqual(by_id["chain_lightning"].score, raw_score("chain_lightning"))
        self.assertEqual(by_id["deep_freeze"].score, raw_score("deep_freeze"))

    def test_chain_lightning_and_deep_freeze_duplicate_effects_are_flagged_unquantified_and_unscored(self):
        led = ledger.OwnedLedger()
        led.record_verified("chain_lightning", "owned-cards panel read")
        led.record_verified("chain_lightning", "owned-cards panel read")
        c = rk.rank(trio(("chain_lightning", "deep_freeze", "iron_body")), CAT, 99, ledger=led)
        by_id = {r.card_id: r for r in c.ranking}
        [chain] = by_id["chain_lightning"].stack_notes
        for part in ("trigger_chance", "increases", "amount not stated by the game", "not scored", "owned at least 2"):
            self.assertIn(part, chain)
        [freeze] = by_id["deep_freeze"].stack_notes
        for part in ("explosion_damage", "increases", "amount not stated by the game", "not scored"):
            self.assertIn(part, freeze)
        self.assertNotIn("owned at least", freeze)
        self.assertEqual(by_id["iron_body"].stack_notes, ())
        self.assertNotRegex(chain + freeze, r"\d+(\.\d+)?%")                        # no invented percentage

    def test_the_other_nine_cards_have_no_duplicate_notes(self):
        others = [i for i in IDS if i not in ("chain_lightning", "deep_freeze")]
        for card_id in others:
            self.assertEqual(rk.stack_notes(CAT.get(card_id), 3), (), card_id)

    def test_a_per_copy_delta_supplied_by_the_owner_is_scored_and_only_for_verified_copies(self):
        strategy = json.loads(json.dumps(STRATEGY))
        strategy["duplicate_delta"] = {"chain_lightning": {"wave_clear": 1}}
        custom = cat.apply_strategy(cat.load_default(strategy_path=None), strategy)
        led = ledger.OwnedLedger()
        base = rk.rank(trio(("chain_lightning", "iron_body", "ironclad")), custom, 99, ledger=led).score
        led.record_verified("chain_lightning", "owned-cards panel read")
        led.record_verified("chain_lightning", "owned-cards panel read")
        c = rk.rank(trio(("chain_lightning", "iron_body", "ironclad")), custom, 99, ledger=led)
        self.assertEqual(c.score, base + 2 * 1 * WEIGHTS["wave_clear"])
        self.assertEqual(rk.rank(trio(("chain_lightning", "iron_body", "ironclad")), custom, 99).score, base)   # no ledger
        self.assertEqual([r for r in c.ranking if r.card_id == "chain_lightning"][0].stack_notes[0].count("not scored"), 0)

    def test_the_ledger_only_records_verified_acquisitions(self):
        led = ledger.OwnedLedger()
        for bad in ("", "   ", None, 5):
            with self.assertRaises(ValueError):
                led.record_verified("chain_lightning", bad)
        with self.assertRaises(ValueError):
            led.record_verified("", "panel")
        self.assertEqual(led.snapshot(), {})
        led.record_verified("chain_lightning", "owned-cards panel read")
        self.assertEqual(led.at_least("chain_lightning"), 1)

    def test_counts_are_lower_bounds_unless_the_history_is_declared_complete(self):
        led = ledger.OwnedLedger()
        led.record_verified("iron_body", "panel")
        self.assertEqual((led.at_least("iron_body"), led.exact("iron_body")), (1, None))
        self.assertEqual(led.at_least("lethal_strike"), 0)
        complete = ledger.OwnedLedger(history_complete=True)
        self.assertEqual(complete.exact("iron_body"), 0)

    def test_ranking_and_the_controller_never_record_an_acquisition_on_their_own(self):
        led = ledger.OwnedLedger()
        offers = trio(("lethal_strike", "iron_body", "boss_hunter"), (4, 2, 3))
        for _ in range(5):
            rk.rank(offers, CAT, 99, ledger=led)
        c = ctl.ArcanaController(CAT, enabled=True, ui_verified=True, ledger=led)
        c.step(0., ctl.Tick("open", True, "preparation", 10, offers, True, False, True, True))
        s = c.step(.5, ctl.Tick("open", True, "preparation", 6, offers, True, False, True, True))
        self.assertEqual(s.state, ctl.CONFIRMED)
        self.assertEqual(led.snapshot(), {})                                          # a currency drop is not verification


def tick(currency=10, opportunity=None, store="open", offers=None):
    offers = offers or trio(("lethal_strike", "iron_body", "boss_hunter"), (4, 2, 3))
    return ctl.Tick(store, True, "preparation", currency, offers, True, False, True, True, opportunity)


class ControllerLimitTests(unittest.TestCase):
    """The owner earns one Arcana per round across many rounds: the old flat three-clicks-per-session cap is gone."""

    def buy(self, c, t, opportunity=None, price=4):
        c.step(t, tick(10, opportunity))
        s = c.step(t + .5, tick(10 - price, opportunity))
        c.step(t + 1., tick(10 - price, opportunity, store="closed"))
        return s

    def test_many_rounds_of_confirmed_purchases_are_never_stopped_by_a_small_session_cap(self):
        c = ctl.ArcanaController(CAT, enabled=True, ui_verified=True)
        states = [self.buy(c, i * 10., opportunity=i).state for i in range(60)]
        self.assertEqual(set(states), {ctl.CONFIRMED})
        self.assertEqual((c.attempts, c.session_purchases), (60, 60))

    def test_there_is_no_session_attempt_limit_parameter_any_more(self):
        with self.assertRaises(TypeError):
            ctl.ArcanaController(CAT, max_attempts=3)

    def test_one_purchase_per_earning_round(self):
        c = ctl.ArcanaController(CAT, enabled=True, ui_verified=True)
        self.assertEqual(self.buy(c, 0., opportunity="round-1").state, ctl.CONFIRMED)
        s = c.step(10., tick(6, "round-1"))
        self.assertEqual((s.state, s.action), (ctl.OPPORTUNITY_DONE, ""))
        s = c.step(20., tick(6, "round-2"))
        self.assertEqual((s.action, c.attempts), ("click_offer", 2))

    def test_the_per_round_allowance_is_configurable(self):
        c = ctl.ArcanaController(CAT, enabled=True, ui_verified=True, max_per_visit=2, max_per_opportunity=2)
        c.step(0., tick(10, "r"))
        c.step(.5, tick(6, "r"))
        s = c.step(1., tick(6, "r"))
        self.assertEqual(s.action, "click_offer")

    def test_without_a_round_identifier_only_the_per_visit_rule_applies(self):
        c = ctl.ArcanaController(CAT, enabled=True, ui_verified=True)
        self.assertEqual(self.buy(c, 0.).state, ctl.CONFIRMED)
        self.assertEqual(c.step(10., tick(6)).action, "click_offer")

    def fail(self, c, t, opportunity=None):
        c.step(t, tick(10, opportunity))
        s = c.step(t + ctl.ACK_TIMEOUT, tick(10, opportunity))
        c.step(t + ctl.ACK_TIMEOUT + 1, tick(10, opportunity, store="closed"))
        c.operator_cleared()
        return s

    def test_three_unconfirmed_purchases_in_a_row_stop_the_controller_until_the_operator_resets(self):
        c = ctl.ArcanaController(CAT, enabled=True, ui_verified=True)
        for i in range(3):
            self.assertEqual(self.fail(c, i * 20.).state, ctl.UNCONFIRMED)
        s = c.step(100., tick(10))
        self.assertEqual((s.state, s.action), (ctl.LIMIT, ""))
        self.assertIn("failure_breaker", s.reason)
        c.breaker_reset()
        self.assertEqual(c.step(101., tick(10)).action, "click_offer")

    def test_a_confirmed_purchase_resets_the_failure_count(self):
        c = ctl.ArcanaController(CAT, enabled=True, ui_verified=True)
        self.fail(c, 0.)
        self.fail(c, 20.)
        self.assertEqual(self.buy(c, 40.).state, ctl.CONFIRMED)
        self.fail(c, 60.)
        self.fail(c, 80.)
        self.assertNotEqual(c.step(100., tick(10)).state, ctl.LIMIT)
        self.assertEqual(c.failures, 2)

    def test_an_unconfirmed_purchase_still_needs_the_operator_before_anything_else(self):
        c = ctl.ArcanaController(CAT, enabled=True, ui_verified=True)
        c.step(0., tick(10))
        c.step(ctl.ACK_TIMEOUT, tick(10))
        c.step(10., tick(10, store="closed"))
        self.assertEqual(c.step(11., tick(10)).action, "")

    def test_the_runaway_ceiling_is_far_above_a_plausible_session(self):
        self.assertGreaterEqual(ctl.SESSION_CEILING, 500)

    def test_the_price_comes_from_the_screen_never_from_the_catalog(self):
        data = {"schema": 1, "cards": [{"id": "TEST_A", "names": ["Test A"], "effects": {"damage": 3}, "cost": 99}]}
        c = ctl.ArcanaController(cat.build(data), enabled=True, ui_verified=True)
        offers = (rk.Offer(0, "TEST_A", 4), rk.Offer(1), rk.Offer(2))
        s = c.step(0., tick(10, offers=offers))
        self.assertEqual(s.action, "click_offer")                                      # affordable at the screen price 4
        s = c.step(.5, tick(6, offers=offers))
        self.assertEqual(s.state, ctl.CONFIRMED)                                       # acknowledged by 4, not by 99

    def test_the_controller_gives_its_verified_ledger_to_the_ranking(self):
        led = ledger.OwnedLedger()
        led.record_verified("chain_lightning", "owned-cards panel read")
        led.record_verified("chain_lightning", "owned-cards panel read")
        c = ctl.ArcanaController(CAT, enabled=True, ledger=led)
        s = c.step(0., tick(10, offers=trio(("chain_lightning", "iron_body", "ironclad"), (3, 2, 1))))
        chain = [r for r in s.planned.ranking if r.card_id == "chain_lightning"][0]
        self.assertEqual(chain.owned_at_least, 2)
        self.assertIn("owned at least 2", chain.stack_notes[0])

    def test_the_dry_run_default_plans_with_the_real_catalog_and_clicks_nothing(self):
        c = ctl.ArcanaController(CAT, enabled=True)
        s = c.step(0., tick(10))
        self.assertEqual((s.action, s.dry_run, s.planned.card_id), ("", True, "lethal_strike"))
        self.assertEqual(c.attempts, 0)


if __name__ == "__main__":
    unittest.main()
