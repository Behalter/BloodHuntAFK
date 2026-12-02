"""Synthetic tests for scripts/arcana_contract_check.py: the READ-ONLY data-contract check across the isolated ranking,
transaction book and ledger. Every input is synthetic and offline. The check reports contradictions; these tests assert
that it reports them, never repairs them, keeps declared, observed and unknown facts apart, and changes nothing.
Nothing here sends input, reads a screen or touches a user file."""
import ast
import copy
import unittest
from pathlib import Path

from scripts import arcana_catalog as cat
from scripts import arcana_contract_check as cc
from scripts import arcana_ledger as led
from scripts import arcana_ranking as rk
from scripts import arcana_transactions as tx

ROOT = Path(__file__).resolve().parent.parent
CATALOG = cat.load_default()
WIDE = dict(max_per_visit=99, max_per_opportunity=99, max_unverified_streak=99, max_per_match=5)
CARD = "lethal_strike"


def book(**kw):
    params = dict(WIDE)
    params.update(kw)
    b = tx.TransactionBook(**params)
    b.new_match("m1", "synthetic match boundary")
    return b


def click(b, card=CARD, slot=0, price=1, before=5):
    return b.begin(slot, card, price, before, "A")


def confirmed(b, **kw):
    t = click(b, **kw)
    b.operator_resolve(t["id"], "purchased", "seen in the owned list")
    return t


def codes(report, severity=None):
    return report.codes(severity)


class CleanData(unittest.TestCase):
    def test_a_consistent_book_and_ledger_report_no_contradiction(self):
        b = book()
        confirmed(b)
        ledger = b.rebuild_ledger()
        report = cc.check_all(b, ledger, CATALOG, points_earned=5)
        self.assertTrue(report.consistent, report.findings)
        self.assertEqual(codes(report, cc.CONTRADICTION), [])

    def test_an_empty_book_is_consistent_and_says_what_is_unknown(self):
        b = tx.TransactionBook()
        report = cc.check_all(b)
        self.assertTrue(report.consistent)
        self.assertIn("BK_MATCH_UNKNOWN", codes(report, cc.UNKNOWN))
        self.assertIn("BK_NO_DECISIVE_INDICATOR", codes(report, cc.UNKNOWN))
        self.assertIn("PT_EARNED_UNKNOWN", codes(report, cc.UNKNOWN))


class DeclaredObservedUnknown(unittest.TestCase):
    def test_an_operator_confirmation_is_declared_never_observed(self):
        b = book()
        confirmed(b)
        p = cc.provenance(b, points_earned=5)
        self.assertEqual((p["confirmations_operator_declared"], p["confirmations_indicator_observed"]), (1, 0))
        self.assertEqual(p["decisive_indicators_registered"], [])
        self.assertEqual((p["match"], p["points_earned"]), ("declared", "declared"))

    def test_undeclared_points_and_match_stay_unknown(self):
        p = cc.provenance(tx.TransactionBook(), None)
        self.assertEqual((p["match"], p["points_earned"]), ("unknown", "unknown"))

    def test_a_registered_indicator_is_the_only_observed_confirmation(self):
        b = book(decisive_indicators=("badge_gone",))
        t = click(b)
        b.record_indicator(t["id"], "badge_gone", True, "synthetic frame")
        p = cc.provenance(b)
        self.assertEqual((p["confirmations_operator_declared"], p["confirmations_indicator_observed"]), (0, 1))
        self.assertTrue(cc.check_all(b, b.rebuild_ledger()).consistent)

    def test_an_indicator_confirmation_with_no_registered_indicator_is_a_contradiction(self):
        b = book()
        t = click(b)
        t["state"] = tx.CONFIRMED
        t["evidence"].append({"kind": "indicator_present:badge_gone", "detail": "forged"})
        self.assertIn("BK_INDICATOR_NOT_REGISTERED", codes(cc.check_all(b), cc.CONTRADICTION))

    def test_a_ledger_declared_complete_is_flagged_as_declared(self):
        b = book()
        confirmed(b)
        report = cc.check_all(b, b.rebuild_ledger(history_complete=True))
        self.assertIn("LG_HISTORY_DECLARED_COMPLETE", codes(report, cc.UNKNOWN))
        self.assertTrue(report.consistent)

    def test_an_unread_price_is_unknown_and_an_unexpected_price_is_an_anomaly(self):
        b = book()
        confirmed(b, price=None)
        click(b, slot=1, price=2)
        report = cc.check_all(b)
        self.assertIn("BK_PRICE_UNREAD", codes(report, cc.UNKNOWN))
        self.assertIn("BK_PRICE_UNEXPECTED", codes(report, cc.ANOMALY))
        self.assertTrue(report.consistent)


class BookContracts(unittest.TestCase):
    def forced(self, mutate, expected, severity=cc.CONTRADICTION):
        b = book()
        t = confirmed(b)
        mutate(b, t)
        self.assertIn(expected, codes(cc.check_all(b), severity))

    def test_confirmed_without_proof(self):
        self.forced(lambda b, t: t.update(evidence=[]), "BK_CONFIRMED_WITHOUT_PROOF")

    def test_rejected_without_an_operator_statement(self):
        self.forced(lambda b, t: t.update(state=tx.REJECTED, evidence=[]), "BK_REJECTED_WITHOUT_STATEMENT")

    def test_unknown_state(self):
        self.forced(lambda b, t: t.update(state="maybe"), "BK_STATE_UNKNOWN")

    def test_duplicate_and_malformed_ids(self):
        b = book()
        a, c = confirmed(b), confirmed(b, slot=1)
        c["id"] = a["id"]
        self.assertIn("BK_DUPLICATE_ID", codes(cc.check_all(b), cc.CONTRADICTION))
        c["id"] = "x9"
        self.assertIn("BK_ID_FORMAT", codes(cc.check_all(b), cc.CONTRADICTION))

    def test_next_id_that_would_reuse_an_id(self):
        self.forced(lambda b, t: setattr(b, "next_id", 1), "BK_NEXT_ID_LOW")

    def test_record_of_an_undeclared_match(self):
        self.forced(lambda b, t: t.update(match="ghost"), "BK_MATCH_UNDECLARED")

    def test_current_match_not_the_last_declared(self):
        b = book()
        b.new_match("m2", "second boundary")
        b.match = "m1"
        self.assertIn("BK_CURRENT_MATCH_NOT_LAST", codes(cc.check_all(b), cc.CONTRADICTION))

    def test_exported_flag_on_a_record_that_is_not_confirmed(self):
        b = book()
        t = click(b)
        t["exported"] = True
        self.assertIn("BK_EXPORTED_NOT_CONFIRMED", codes(cc.check_all(b), cc.CONTRADICTION))

    def test_card_missing_from_the_catalog(self):
        b = book()
        click(b, card="no_such_card")
        self.assertIn("BK_CARD_NOT_IN_CATALOG", codes(cc.check_all(b, catalog=CATALOG), cc.CONTRADICTION))
        self.assertNotIn("BK_CARD_NOT_IN_CATALOG", codes(cc.check_all(b)))

    def test_a_click_made_below_the_price_read(self):
        b = book()
        click(b, price=3, before=2)
        self.assertIn("BK_CLICK_UNAFFORDABLE", codes(cc.check_all(b), cc.CONTRADICTION))

    def test_visit_and_match_limits_exceeded_by_the_data(self):
        b = book()
        confirmed(b)
        confirmed(b, slot=1)
        b.max_per_visit = 1
        b.max_per_match = 1
        found = codes(cc.check_all(b), cc.CONTRADICTION)
        self.assertIn("BK_VISIT_OVER_LIMIT", found)
        self.assertIn("BK_MATCH_OVER_CEILING", found)

    def test_an_unresolved_or_rejected_record_is_not_called_confirmed(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        self.assertEqual(b.get(t["id"])["state"], tx.UNRESOLVED)
        self.assertEqual(cc.provenance(b)["confirmations_operator_declared"], 0)
        self.assertTrue(cc.check_all(b).consistent)


class PointsContracts(unittest.TestCase):
    def test_confirmed_spend_above_the_declared_points_is_a_contradiction(self):
        b = book()
        confirmed(b)
        confirmed(b, slot=1)
        self.assertIn("PT_OVER_COMMITTED", codes(cc.check_all(b, points_earned=1), cc.CONTRADICTION))

    def test_possible_spend_above_the_points_is_only_an_anomaly(self):
        b = book()
        confirmed(b, before=1)                         # one point declared and read
        t = click(b, slot=1, before=None)              # the balance was not read, so this click may or may not have been affordable
        b.timeout(t["id"])
        report = cc.check_all(b, points_earned=1)
        self.assertIn("PT_POSSIBLY_OVER_COMMITTED", codes(report, cc.ANOMALY))
        self.assertNotIn("PT_OVER_COMMITTED", codes(report))
        self.assertTrue(report.consistent)

    def test_a_rejected_click_does_not_count_against_the_points(self):
        b = book()
        t = click(b)
        b.operator_resolve(t["id"], "not_purchased", "balance unchanged")
        self.assertEqual(codes(cc.check_all(b, points_earned=5), cc.CONTRADICTION), [])


class LedgerContracts(unittest.TestCase):
    def test_ledger_of_another_match(self):
        b = book()
        confirmed(b)
        other = led.OwnedLedger(match="m9")
        report = cc.check_all(b, other)
        self.assertIn("LG_MATCH_DIFFERS", codes(report, cc.CONTRADICTION))
        self.assertNotIn("LG_RECONCILE", codes(report))        # different scopes are never compared

    def test_ledger_count_above_and_below_the_confirmed_records(self):
        b = book()
        confirmed(b)
        ledger = b.rebuild_ledger()
        ledger.record_verified(CARD, "extra evidence", source_id="elsewhere")
        self.assertIn("LG_RECONCILE", codes(cc.check_all(b, ledger), cc.CONTRADICTION))
        empty = led.OwnedLedger(match="m1")
        self.assertIn("LG_RECONCILE", codes(cc.check_all(b, empty), cc.CONTRADICTION))

    def test_an_unresolved_click_is_not_in_the_ledger_and_that_is_consistent(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        self.assertTrue(cc.check_all(b, b.rebuild_ledger()).consistent)

    def test_ledger_evidence_count_differs_from_its_total(self):
        b = book()
        confirmed(b)
        ledger = b.rebuild_ledger()
        ledger.evidence.pop()
        self.assertIn("LG_EVIDENCE_COUNT", codes(cc.check_all(b, ledger), cc.CONTRADICTION))

    def test_ledger_of_an_unknown_match_against_an_unknown_book_is_comparable(self):
        b = tx.TransactionBook(**WIDE)
        t = b.begin(0, CARD, 1, 5, "A")
        b.operator_resolve(t["id"], "purchased", "seen")
        self.assertEqual(codes(cc.check_all(b, b.rebuild_ledger()), cc.CONTRADICTION), [])


class RankingContracts(unittest.TestCase):
    def choice(self, currency=5):
        offers = (rk.Offer(0, CARD, 1), rk.Offer(1, None, None), rk.Offer(2, None, None))
        return rk.rank(offers, CATALOG, currency)

    def test_choice_and_record_that_agree(self):
        b = book()
        choice = self.choice()
        self.assertEqual(choice.action, "buy")
        t = click(b, card=choice.card_id, slot=choice.slot, price=choice.price, before=5)
        self.assertTrue(cc.check_all(b, choices=[(choice, t["id"], 5)]).consistent)

    def test_each_disagreement_is_reported_separately(self):
        b = book()
        choice = self.choice()
        t = click(b, card="other_card", slot=1, price=2, before=4)
        found = codes(cc.check_all(b, choices=[(choice, t["id"], 5)]), cc.CONTRADICTION)
        for code in ("CH_SLOT_DIFFERS", "CH_CARD_DIFFERS", "CH_PRICE_DIFFERS", "CH_CURRENCY_DIFFERS"):
            self.assertIn(code, found)

    def test_a_click_recorded_after_a_hold_or_skip(self):
        b = book()
        offers = (rk.Offer(0, CARD, 1), rk.Offer(1, None, None), rk.Offer(2, None, None))
        held = rk.rank(offers, CATALOG, None)
        self.assertEqual(held.action, "hold")
        t = click(b)
        self.assertIn("CH_RECORD_WITHOUT_BUY", codes(cc.check_all(b, choices=[(held, t["id"], None)]), cc.CONTRADICTION))

    def test_an_unknown_record_id_is_an_error_not_a_pass(self):
        with self.assertRaises(tx.TransactionError):
            cc.check_all(book(), choices=[(self.choice(), "t99", 5)])


class PartialAndContradictoryRecords(unittest.TestCase):
    """Incomplete or contradictory records must not look like independently confirmed facts (PM decisions 2026-12-02:
    corroboration is not confirmation, partial records keep their uncertainty, a declared boundary is not verified)."""

    def sequence(self, first_before, second_before, resolve_first=None, new_visit=False):
        b = book()
        t1 = b.begin(0, CARD, 1, first_before, "A")
        if resolve_first == "purchased":
            b.operator_resolve(t1["id"], "purchased", "seen in the owned list")
        elif resolve_first == "not_purchased":
            b.operator_resolve(t1["id"], "not_purchased", "balance unchanged")
        else:
            b.timeout(t1["id"])
            b.operator_review(t1["id"])                  # the book blocks the next click until an unresolved one is reviewed
        if new_visit:
            b.new_visit()
        t2 = b.begin(1, CARD, 1, second_before, "B")
        return cc.check_all(b, points_earned=5), b

    def test_a_balance_that_rose_within_one_visit_is_reported(self):
        report, _ = self.sequence(2, 5, "purchased")
        self.assertIn("BK_CURRENCY_SEQUENCE", codes(report, cc.CONTRADICTION))

    def test_a_balance_that_fell_by_more_than_the_price_after_a_confirmed_click_is_reported(self):
        report, _ = self.sequence(4, 1, "purchased")
        self.assertIn("BK_CURRENCY_SEQUENCE", codes(report, cc.CONTRADICTION))
        report, _ = self.sequence(4, 3, "purchased")
        self.assertNotIn("BK_CURRENCY_SEQUENCE", codes(report))

    def test_an_unresolved_click_allows_either_balance_but_not_a_third(self):
        for reading, expected in ((5, False), (4, False), (3, True)):
            with self.subTest(reading):
                report, _ = self.sequence(5, reading)
                self.assertEqual("BK_CURRENCY_SEQUENCE" in codes(report), expected)

    def test_a_rejected_click_allows_only_the_unchanged_balance(self):
        self.assertNotIn("BK_CURRENCY_SEQUENCE", codes(self.sequence(5, 5, "not_purchased")[0]))
        self.assertIn("BK_CURRENCY_SEQUENCE", codes(self.sequence(5, 4, "not_purchased")[0]))

    def test_a_new_visit_may_open_with_a_higher_balance(self):
        report, _ = self.sequence(1, 3, "purchased", new_visit=True)       # points earned between two openings
        self.assertNotIn("BK_CURRENCY_SEQUENCE", codes(report))

    def test_a_complete_history_cannot_hide_an_unresolved_click(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        ledger = b.rebuild_ledger(history_complete=True)
        self.assertEqual(ledger.exact(CARD), 0)                           # the ledger alone would state an exact zero
        self.assertIn("LG_EXACT_NOT_SUPPORTED", codes(cc.check_all(b, ledger), cc.CONTRADICTION))

    def test_a_complete_history_cannot_hide_a_confirmed_record_of_an_unknown_match(self):
        b = tx.TransactionBook(**WIDE)
        t = b.begin(0, CARD, 1, 5, "A")
        b.operator_resolve(t["id"], "purchased", "seen in the owned list")
        b.new_match("m1", "declared after the click")
        ledger = b.rebuild_ledger(history_complete=True)
        self.assertEqual(ledger.exact(CARD), 0)
        self.assertIn("LG_EXACT_NOT_SUPPORTED", codes(cc.check_all(b, ledger), cc.CONTRADICTION))

    def test_a_complete_history_with_only_confirmed_records_is_not_contradicted(self):
        b = book()
        confirmed(b)
        ledger = b.rebuild_ledger(history_complete=True)
        self.assertEqual(ledger.exact(CARD), 1)
        report = cc.check_all(b, ledger)
        self.assertNotIn("LG_EXACT_NOT_SUPPORTED", codes(report))
        self.assertIn("LG_HISTORY_DECLARED_COMPLETE", codes(report, cc.UNKNOWN))      # still a declaration

    def test_points_declared_for_an_unknown_match_keep_that_uncertainty(self):
        b = tx.TransactionBook(**WIDE)
        t = b.begin(0, CARD, 1, 5, "A")
        b.operator_resolve(t["id"], "purchased", "seen in the owned list")
        self.assertEqual(b.points_summary(5)["status"], "evaluated")      # the summary alone says evaluated
        self.assertIn("PT_SCOPE_UNKNOWN", codes(cc.check_all(b, points_earned=5), cc.UNKNOWN))
        self.assertNotIn("PT_SCOPE_UNKNOWN", codes(cc.check_all(book(), points_earned=5)))

    def test_one_record_cannot_carry_both_operator_statements_unreported(self):
        b = book()
        t = confirmed(b)
        t["evidence"].append({"kind": "operator_not_purchased", "detail": "forced contradicting statement"})
        self.assertIn("BK_CONTRADICTORY_STATEMENTS", codes(cc.check_all(b), cc.CONTRADICTION))

    def test_an_operator_confirmation_against_the_balance_is_reported_not_resolved(self):
        for reading, kind in ((5, "currency_unchanged"), (2, "currency_changed_unexpectedly")):
            with self.subTest(kind):
                b = book()
                t = click(b)
                b.observe_currency(t["id"], reading)
                b.operator_resolve(t["id"], "purchased", "seen in the owned list")
                report = cc.check_all(b, b.rebuild_ledger(), points_earned=5)
                self.assertIn("BK_CONFIRMED_AGAINST_CURRENCY", codes(report, cc.CONTRADICTION))
                self.assertFalse(report.consistent)
                self.assertEqual(report.provenance["confirmations_contradicted_by_currency"], 1)
                self.assertEqual(b.get(t["id"])["state"], tx.CONFIRMED)    # reported, never repaired or downgraded

    def test_a_confirmation_that_agrees_with_the_balance_is_not_flagged(self):
        b = book()
        t = click(b)
        b.observe_currency(t["id"], 4)                                    # fell by exactly the price: corroborating
        b.operator_resolve(t["id"], "purchased", "seen in the owned list")
        report = cc.check_all(b, b.rebuild_ledger(), points_earned=5)
        self.assertNotIn("BK_CONFIRMED_AGAINST_CURRENCY", codes(report))
        self.assertEqual(report.provenance["confirmations_contradicted_by_currency"], 0)

    def test_corroboration_alone_is_neither_confirmed_nor_observed_nor_owned(self):
        b = book()
        t = click(b)
        b.observe_currency(t["id"], 4)
        self.assertEqual(b.get(t["id"])["state"], tx.CORROBORATED)
        p = cc.provenance(b, 5)
        self.assertEqual((p["confirmations_operator_declared"], p["confirmations_indicator_observed"]), (0, 0))
        self.assertEqual(b.rebuild_ledger().snapshot(), {})
        self.assertEqual(b.owned_summary()["confirmed"], {})


class AccumulatedBalancesAndBoundary(unittest.TestCase):
    """Facts established from the recordings: unspent points accumulate (balances 4 and 5 are displayed), the unspent
    balance does not carry across a match boundary, and earned points are never displayed."""

    def one(self, before, earned, matches=("m1",), spend_first=False):
        b = tx.TransactionBook(**WIDE)
        for m in matches:
            b.new_match(m, "declared in the test")
        if spend_first:
            confirmed(b, before=before)
            before -= 1
        t = b.begin(1, CARD, 1, before, "A")
        b.timeout(t["id"])
        return b, cc.check_all(b, points_earned=earned)

    def test_accumulated_balances_of_four_and_five_are_accepted(self):
        for before in (4, 5):
            with self.subTest(before):
                report = self.one(before, 5)[1]
                self.assertTrue(report.consistent, report.findings)
                self.assertNotIn("BK_BALANCE_ABOVE_STANDARD", codes(report))

    def test_a_balance_left_over_from_before_a_boundary_contradicts_the_new_matchs_points(self):
        report = self.one(5, 1, matches=("m1", "m2"))[1]                  # 5 unspent last match, one point granted now
        self.assertIn("PT_BALANCE_ABOVE_DECLARED", codes(report, cc.CONTRADICTION))
        self.assertNotIn("PT_BALANCE_ABOVE_DECLARED", codes(self.one(1, 1, matches=("m1", "m2"))[1]))

    def test_confirmed_spends_count_toward_the_lower_bound_but_unresolved_clicks_do_not(self):
        report = self.one(5, 5, spend_first=True)[1]                       # confirmed spend, then a read of 4: 4 + 1 <= 5
        self.assertNotIn("PT_BALANCE_ABOVE_DECLARED", codes(report))
        b = tx.TransactionBook(**WIDE)
        b.new_match("m1", "declared in the test")
        first = click(b, before=5)
        b.timeout(first["id"])
        b.operator_review(first["id"])
        click(b, slot=1, before=5)                                         # the first click is unresolved: not counted as spent
        self.assertNotIn("PT_BALANCE_ABOVE_DECLARED", codes(cc.check_all(b, points_earned=5)))
        confirmed_then_5 = tx.TransactionBook(**WIDE)
        confirmed_then_5.new_match("m1", "declared in the test")
        confirmed(confirmed_then_5, before=5)
        confirmed_then_5.new_visit()
        click(confirmed_then_5, slot=1, before=5)                          # a spend was confirmed, yet the balance reads 5 again
        self.assertIn("PT_BALANCE_ABOVE_DECLARED", codes(cc.check_all(confirmed_then_5, points_earned=5), cc.CONTRADICTION))

    def test_a_history_that_starts_mid_match_is_not_called_inconsistent(self):
        report = self.one(4, 5)[1]                                         # the first record read 4: earlier spends unseen
        self.assertTrue(report.consistent, report.findings)

    def test_a_balance_above_the_standard_five_is_an_anomaly_not_a_contradiction(self):
        report = self.one(7, 7)[1]
        self.assertIn("BK_BALANCE_ABOVE_STANDARD", codes(report, cc.ANOMALY))
        self.assertTrue(report.consistent)
        self.assertIn("PT_BALANCE_ABOVE_DECLARED", codes(self.one(7, 5)[1], cc.CONTRADICTION))

    def test_declared_points_are_not_compared_when_the_match_is_unknown(self):
        b = tx.TransactionBook(**WIDE)
        click(b, before=5)
        self.assertNotIn("PT_BALANCE_ABOVE_DECLARED", codes(cc.check_all(b, points_earned=1)))   # PT_SCOPE_UNKNOWN covers it

    def test_unspent_points_and_unresolved_clicks_do_not_cross_a_boundary(self):
        b = tx.TransactionBook(**WIDE)
        b.new_match("m1", "declared in the test")
        t = click(b, before=5)
        b.timeout(t["id"])
        b.operator_review(t["id"])
        b.new_match("m2", "declared in the test")
        summary = b.points_summary(1)
        self.assertEqual((summary["remaining_low"], summary["remaining_high"]), (1, 1))     # the old click and balance are not here
        self.assertEqual(b.historical_unresolved(), [t["id"]])             # preserved as history, never lost
        self.assertTrue(cc.check_all(b, b.rebuild_ledger(), points_earned=1).consistent)


class NoSideEffects(unittest.TestCase):
    def test_the_check_changes_nothing_and_is_repeatable(self):
        b = book()
        confirmed(b)
        t = click(b, slot=1)
        b.timeout(t["id"])
        t["state"] = "maybe"                              # a contradiction the check must report, not repair
        ledger = b.rebuild_ledger()
        before = (b.dumps(), ledger.snapshot(), copy.deepcopy(ledger.evidence), [dict(r) for r in b.records])
        first = cc.check_all(b, ledger, CATALOG, points_earned=3)
        second = cc.check_all(b, ledger, CATALOG, points_earned=3)
        after = (b.dumps(), ledger.snapshot(), copy.deepcopy(ledger.evidence), [dict(r) for r in b.records])
        self.assertEqual(before, after)
        self.assertEqual(first, second)
        self.assertIn("BK_STATE_UNKNOWN", first.codes())
        self.assertIn("PT_NOT_EVALUABLE", first.codes(cc.UNKNOWN))     # reported as unknown, not guessed or crashed
        self.assertEqual(b.get(t["id"])["state"], "maybe")

    def test_the_module_imports_only_the_isolated_arcana_modules_and_selects_no_action(self):
        tree = ast.parse((ROOT / "scripts" / "arcana_contract_check.py").read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported |= {f"{node.module}.{a.name}" if node.module == "scripts" else node.module for a in node.names}
        self.assertEqual(imported, {"dataclasses", "scripts.arcana_transactions"})
        text = (ROOT / "scripts" / "arcana_contract_check.py").read_text(encoding="utf-8")
        for word in ("pydirectinput", "SendInput", "bloodhunt", "mss", "cv2", ".rank(", ".begin(", "click("):
            self.assertNotIn(word, text)

    def test_no_production_module_imports_it(self):
        for folder in ("bloodhunt",):
            for path in (ROOT / folder).glob("*.py"):
                self.assertNotIn("arcana_contract_check", path.read_text(encoding="utf-8"), path.name)
        self.assertNotIn("arcana_contract_check", (ROOT / "BloodHuntAFK.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
