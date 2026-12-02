"""Offline tests of the transaction-accounting model (scripts/arcana_transactions.py) and a characterization of the
existing purchase controller's accounting defect (BUG-006, "Unresolved Arcana transaction bypasses purchase limits"). Isolated temporary test data only;
nothing here sends input or touches a user file."""
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from scripts import arcana_catalog as cat
from scripts import arcana_controller as ctl
from scripts import arcana_ledger as led
from scripts import arcana_ranking as rk
from scripts import arcana_transactions as tx

ROOT = Path(__file__).resolve().parent.parent


def book(**kw):
    return tx.TransactionBook(**kw)


def click(b, opportunity="A", price=1, before=5, card="lethal_strike", slot=0):
    return b.begin(slot, card, price, before, opportunity)


# ---------------------------------------------------------------------------------------------------------------
# the existing controller: ACTUAL source behavior, preserved as a regression. These tests describe what the
# controller does TODAY, including the defect; they are not the intended behavior. If one starts failing the
# controller was changed: update docs/research/arcana_transaction_safety.md in the same change.
# ---------------------------------------------------------------------------------------------------------------
class LegacyControllerCharacterization(unittest.TestCase):
    CATALOG = cat.load_default()
    OFFERS = tuple(rk.Offer(slot=i, card_id=n, price=1) for i, n in enumerate(("lethal_strike", "chain_lightning", "iron_body")))

    def tick(self, **kw):
        base = dict(store="open", stable=True, phase="preparation", currency=5, offers=self.OFFERS, focus_ok=True,
                    paused=False, lease_ok=True, rune_idle=True, opportunity="round-A")
        base.update(kw)
        return ctl.Tick(**base)

    def controller(self):
        return ctl.ArcanaController(self.CATALOG, enabled=True, ui_verified=True)

    def test_defect_an_unconfirmed_click_does_not_use_up_the_round_limit(self):
        k = self.controller()
        self.assertEqual(k.step(0., self.tick()).action, "click_offer")
        s = k.step(4., self.tick(currency=5))                      # no evidence within the timeout
        self.assertEqual(s.state, ctl.UNCONFIRMED)
        k.operator_cleared()                                       # carries no outcome
        k.step(5., self.tick(store="closed"))
        again = k.step(6., self.tick())                            # the store reopens, same round
        self.assertEqual(again.action, "click_offer")              # DEFECT: a second click in the same round
        self.assertEqual(k.by_opportunity, {})                     # the first click was never counted
        self.assertEqual(k.attempts, 2)

    def test_actual_behavior_currency_fall_alone_is_called_confirmed(self):
        k = self.controller()
        k.step(0., self.tick())
        self.assertEqual(k.step(1., self.tick(currency=4)).state, ctl.CONFIRMED)

    def test_actual_behavior_state_is_in_memory_only(self):
        k = self.controller()
        k.step(0., self.tick())
        k.step(4., self.tick(currency=5))
        self.assertTrue(k.needs_operator)
        self.assertFalse(self.controller().needs_operator)         # a restart (a fresh object) has lost it

    def test_actual_behavior_missing_round_identity_skips_the_round_limit(self):
        k = self.controller()
        k.step(0., self.tick(opportunity=None))
        k.step(1., self.tick(opportunity=None, currency=4))        # confirmed
        k.step(2., self.tick(store="closed"))
        self.assertEqual(k.step(3., self.tick(opportunity=None, currency=4)).action, "click_offer")
        self.assertEqual(k.by_opportunity, {})

    def test_the_controller_is_unchanged_and_not_connected_to_the_new_model(self):
        self.assertNotIn("arcana_transactions", (ROOT / "scripts" / "arcana_controller.py").read_text(encoding="utf-8"))


class NotIntegrated(unittest.TestCase):
    def test_the_runtime_does_not_import_any_arcana_module(self):
        runtime = (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")
        self.assertNotIn("arcana", runtime.lower())

    def test_the_model_sends_no_input_and_reads_no_screen(self):
        text = (ROOT / "scripts" / "arcana_transactions.py").read_text(encoding="utf-8")
        for word in ("pyautogui", "mouse", "keyboard", "click(", "press(", "grab", "ImageGrab", "subprocess", "socket"):
            self.assertNotIn(word, text)


# ---------------------------------------------------------------------------------------------------------------
# the corrected model
# ---------------------------------------------------------------------------------------------------------------
class SameScenarioIsBlocked(unittest.TestCase):
    def test_the_defect_scenario_is_blocked_by_the_model(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        b.operator_review(t["id"])                                 # the operator looked; no outcome
        b.new_visit()                                              # the store reopened
        decision = b.check("A")
        self.assertFalse(decision.allowed)
        self.assertIn("round_limit", decision.reasons)
        with self.assertRaises(tx.TransactionError):
            click(b)


class UnresolvedAndTimeout(unittest.TestCase):
    def test_a_timeout_makes_a_pending_click_unresolved_never_rejected(self):
        b = book()
        t = click(b)
        self.assertEqual(t["state"], tx.PENDING)
        b.timeout(t["id"])
        self.assertEqual(t["state"], tx.UNRESOLVED)
        b.timeout(t["id"])                                         # idempotent
        self.assertEqual(t["state"], tx.UNRESOLVED)
        self.assertEqual([e["kind"] for e in t["evidence"]], ["timeout"])

    def test_a_pending_click_blocks_every_other_purchase(self):
        b = book()
        click(b)
        self.assertIn("transaction_outstanding", b.check("B").reasons)

    def test_an_unreviewed_unresolved_click_blocks_even_a_different_round_and_visit(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        b.new_visit()
        self.assertIn("unresolved_transaction_not_reviewed", b.check("B").reasons)

    def test_interruptions_make_pending_unresolved(self):
        for why in ("focus_loss", "pause", "store_closed"):
            b = book()
            t = click(b)
            b.interrupted(t["id"], why)
            self.assertEqual(t["state"], tx.UNRESOLVED)

    def test_only_a_rejected_transaction_releases_capacity(self):
        for state, free in ((tx.PENDING, False), (tx.CORROBORATED, False), (tx.CONFIRMED, False),
                            (tx.UNRESOLVED, False), (tx.REJECTED, True)):
            b = book()
            t = click(b)
            t["state"], t["reviewed"] = state, True
            b.new_visit()
            with self.subTest(state):
                allowed_round = "round_limit" not in b.check("A").reasons
                self.assertEqual(allowed_round, free)


class OperatorAcknowledgement(unittest.TestCase):
    def test_a_review_is_not_an_outcome_and_frees_nothing(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        b.operator_review(t["id"])
        self.assertEqual(t["state"], tx.UNRESOLVED)
        self.assertTrue(t["reviewed"])
        self.assertNotIn("unresolved_transaction_not_reviewed", b.check("B").reasons)   # the hold on OTHER rounds lifts
        b.new_visit()
        self.assertTrue(b.check("B").allowed)                      # another known round, new visit
        self.assertFalse(b.check("A").allowed)                     # the same round still counts the click as used

    def test_an_unknown_outcome_statement_resolves_nothing(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        b.operator_resolve(t["id"], "unknown", "the store closed before I could look")
        self.assertEqual(t["state"], tx.UNRESOLVED)
        self.assertFalse(b.check("A").allowed)

    def test_only_a_stated_not_purchased_frees_capacity(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        b.operator_resolve(t["id"], "not_purchased", "balance and offers unchanged on my screen")
        self.assertEqual(t["state"], tx.REJECTED)
        b.new_visit()
        self.assertTrue(b.check("A").allowed)

    def test_a_stated_purchase_is_confirmed_and_counts(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        b.operator_resolve(t["id"], "purchased", "the card is in my owned list")
        self.assertEqual(t["state"], tx.CONFIRMED)
        b.new_visit()
        self.assertFalse(b.check("A").allowed)

    def test_an_outcome_needs_a_statement_and_a_valid_outcome(self):
        b = book()
        t = click(b)
        for bad in ("", "   ", None, "x" * 201, "bad\x00char"):
            with self.subTest(bad), self.assertRaises(tx.TransactionError):
                b.operator_resolve(t["id"], "purchased", bad)
        with self.assertRaises(tx.TransactionError):
            b.operator_resolve(t["id"], "maybe", "reason")
        self.assertEqual(t["state"], tx.PENDING)


class StoreReopenAndRoundIdentity(unittest.TestCase):
    def test_a_new_visit_clears_nothing(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        for _ in range(3):
            b.new_visit()
        self.assertEqual(t["state"], tx.UNRESOLVED)
        self.assertFalse(t["reviewed"])
        self.assertFalse(b.check("A").allowed)

    def test_unknown_round_is_stored_as_none_and_never_invented(self):
        b = book()
        t = click(b, opportunity=None)
        self.assertIsNone(t["opportunity"])
        self.assertEqual(b.check(None).round_limit, "not_evaluable_unknown_round")
        self.assertNotIn("round_limit", b.check(None).reasons)     # not claimed as evaluated
        self.assertEqual(json.loads(b.dumps())["body"]["records"][0]["opportunity"], None)

    def test_unknown_round_with_something_unresolved_blocks(self):
        b = book()
        t = click(b, opportunity=None)
        b.timeout(t["id"])
        b.operator_review(t["id"])
        b.new_visit()
        self.assertIn("unresolved_exists_and_round_is_unknown", b.check(None).reasons)

    def test_records_of_unknown_round_count_against_a_known_round_conservatively(self):
        b = book()
        t = click(b, opportunity=None)
        b.timeout(t["id"])
        b.operator_review(t["id"])
        b.new_visit()
        self.assertIn("round_limit", b.check("A").reasons)

    def test_a_confirmed_unknown_round_purchase_from_an_earlier_visit_is_reported_as_a_caveat_not_counted(self):
        b = book()
        t = click(b, opportunity=None)
        b.operator_resolve(t["id"], "purchased", "seen in the owned list")
        b.new_visit()
        d = b.check("A")
        self.assertTrue(d.allowed)
        self.assertTrue(any("unknown_round" in c for c in d.caveats))

    def test_the_visit_limit_applies_without_a_round(self):
        b = book()
        t = click(b, opportunity=None)
        b.operator_resolve(t["id"], "purchased", "seen in the owned list")
        self.assertIn("visit_limit", b.check(None).reasons)


class AmbiguousConfirmationEvidence(unittest.TestCase):
    def test_a_currency_fall_corroborates_but_never_confirms(self):
        b = book()
        t = click(b)
        b.observe_currency(t["id"], 4)
        self.assertEqual(t["state"], tx.CORROBORATED)
        self.assertEqual(b.export_verified(led.OwnedLedger()), [])
        ledger = led.OwnedLedger()
        b.export_verified(ledger)
        self.assertEqual(ledger.at_least("lethal_strike"), 0)

    def test_a_corroborated_click_still_counts_and_survives_a_timeout(self):
        b = book()
        t = click(b)
        b.observe_currency(t["id"], 4)
        b.timeout(t["id"])
        self.assertEqual(t["state"], tx.CORROBORATED)
        b.new_visit()
        self.assertFalse(b.check("A").allowed)

    def test_other_balance_changes_are_ambiguous_not_failures(self):
        for now in (7, 3, 0):
            b = book()
            t = click(b)
            b.observe_currency(t["id"], now)
            with self.subTest(now):
                self.assertEqual(t["state"], tx.UNRESOLVED)
                self.assertNotEqual(t["state"], tx.REJECTED)

    def test_unchanged_unread_or_uninterpretable_balances_decide_nothing(self):
        b = book()
        t = click(b)
        b.observe_currency(t["id"], 5)                             # unchanged
        b.observe_currency(t["id"], None)                          # unread
        self.assertEqual(t["state"], tx.PENDING)
        bb = book()
        u = bb.begin(0, "iron_body", None, 5, "A")
        bb.observe_currency(u["id"], 4)
        self.assertEqual(u["state"], tx.PENDING)
        v = book()
        w = v.begin(0, "iron_body", 1, None, "A")                  # balance unread at click time
        v.observe_currency(w["id"], 4)
        self.assertEqual(w["state"], tx.PENDING)

    def test_an_unregistered_indicator_cannot_confirm(self):
        b = book()
        t = click(b)
        with self.assertRaises(tx.TransactionError):
            b.record_indicator(t["id"], "toast", True, "frame 12")
        self.assertEqual(t["state"], tx.PENDING)

    def test_a_registered_indicator_present_confirms_and_absent_never_rejects(self):
        b = book(decisive_indicators=("offer_slot_replaced",))
        t = click(b)
        b.record_indicator(t["id"], "offer_slot_replaced", False, "frame 3")
        self.assertEqual(t["state"], tx.UNRESOLVED)
        b.record_indicator(t["id"], "offer_slot_replaced", True, "frame 9")
        self.assertEqual(t["state"], tx.CONFIRMED)
        ledger = led.OwnedLedger()
        self.assertEqual(b.export_verified(ledger), [t["id"]])
        self.assertEqual(ledger.at_least("lethal_strike"), 1)
        self.assertEqual(b.export_verified(ledger), [])            # exported once

    def test_a_confirmed_record_without_its_proof_never_reaches_the_ledger(self):
        b = book()
        t = click(b)
        t["state"] = tx.CONFIRMED                                  # forced, as a damaged record might be
        ledger = led.OwnedLedger()
        self.assertEqual(b.export_verified(ledger), [])
        self.assertEqual(ledger.at_least("lethal_strike"), 0)

    def test_the_default_book_registers_no_indicator(self):
        self.assertEqual(book().decisive_indicators, ())

    def test_an_operator_confirmed_purchase_reaches_the_ledger_with_its_evidence(self):
        b = book()
        t = click(b)
        b.timeout(t["id"])
        b.operator_resolve(t["id"], "purchased", "owned list shows it")
        ledger = led.OwnedLedger()
        b.export_verified(ledger)
        self.assertEqual(ledger.at_least("lethal_strike"), 1)
        self.assertIn("owned list shows it", ledger.evidence[0][1])


class FailureBreaker(unittest.TestCase):
    def test_three_unverified_in_a_row_block_until_a_verified_outcome(self):
        b = book(max_per_visit=9, max_per_opportunity=9)
        for i in range(3):
            t = click(b, opportunity=f"r{i}")
            b.timeout(t["id"])
            b.operator_review(t["id"])
        self.assertIn("unverified_streak", b.check("r9").reasons)
        b.operator_resolve("t3", "unknown", "could not tell")        # an unknown outcome resolves nothing
        self.assertIn("unverified_streak", b.check("r9").reasons)
        b.operator_resolve("t3", "purchased", "seen in the owned list")
        self.assertNotIn("unverified_streak", b.check("r9").reasons)

    def test_two_unverified_in_a_row_do_not_trip_it(self):
        b = book(max_per_visit=9, max_per_opportunity=9)
        for i in range(2):
            t = click(b, opportunity=f"r{i}")
            b.timeout(t["id"])
            b.operator_review(t["id"])
        self.assertNotIn("unverified_streak", b.check("r9").reasons)


class Persistence(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "tx.json")

    def test_round_trip_keeps_every_record_and_counter(self):
        b = book()
        t = click(b, opportunity="A")
        b.timeout(t["id"])
        b.operator_review(t["id"])
        b.new_visit()
        b.save(self.path)
        loaded, status = tx.TransactionBook.load(self.path)
        self.assertEqual(status, tx.LOAD_OK)
        self.assertEqual((loaded.visit, loaded.next_id), (b.visit, b.next_id))
        self.assertEqual(loaded.records, b.records)
        self.assertFalse(loaded.check("A").allowed)

    def test_a_pending_click_becomes_unresolved_and_unreviewed_after_a_restart(self):
        b = book()
        t = click(b)
        b.save(self.path)
        loaded, status = tx.TransactionBook.load(self.path)
        r = loaded.get(t["id"])
        self.assertEqual((status, r["state"], r["reviewed"]), (tx.LOAD_OK, tx.UNRESOLVED, False))
        self.assertEqual(loaded.recovered, [t["id"]])
        self.assertIn("restart", [e["kind"] for e in r["evidence"]])
        self.assertIn("unresolved_transaction_not_reviewed", loaded.check("B").reasons)

    def test_recovery_keeps_ids_unique(self):
        b = book(max_per_visit=9, max_per_opportunity=9)
        click(b, opportunity="A")
        b.save(self.path)
        loaded, _ = tx.TransactionBook.load(self.path, max_per_visit=9, max_per_opportunity=9)
        loaded.operator_resolve("t1", "not_purchased", "unchanged")
        self.assertEqual(click(loaded, opportunity="B")["id"], "t2")

    def test_an_absent_file_blocks_until_a_fresh_start_is_declared(self):
        loaded, status = tx.TransactionBook.load(self.path)
        self.assertEqual(status, tx.LOAD_ABSENT)
        self.assertFalse(loaded.check("A").allowed)
        self.assertTrue(any("records_unavailable" in r for r in loaded.check("A").reasons))
        loaded.declare_fresh_start("first run on this machine")
        self.assertTrue(loaded.check("A").allowed)
        with self.assertRaises(tx.TransactionError):
            tx.TransactionBook.load(self.path)[0].declare_fresh_start(" ")

    def test_corrupt_files_are_unavailable_never_empty_and_never_overwritten(self):
        good = book()
        t = click(good)
        good.timeout(t["id"])
        good.save(self.path)
        text = Path(self.path).read_text(encoding="utf-8")
        wrapper = json.loads(text)
        tampered = json.loads(text)
        tampered["body"]["records"][0]["state"] = tx.REJECTED       # tamper without fixing the checksum
        wrong_schema = dict(wrapper)
        wrong_schema["body"] = dict(wrapper["body"], schema=99)
        cases = {"garbage": "{not json", "empty": "", "truncated": text[:len(text) // 2], "checksum": json.dumps(tampered),
                 "schema": json.dumps(wrong_schema), "not_an_object": "[]", "binary": "\x00\x01"}
        for name, content in cases.items():
            Path(self.path).write_text(content, encoding="utf-8")
            loaded, status = tx.TransactionBook.load(self.path)
            with self.subTest(name):
                self.assertIn(status, (tx.LOAD_CORRUPT,))
                self.assertFalse(loaded.check("A").allowed)
                self.assertEqual(loaded.records, [])
                with self.assertRaises(tx.TransactionError):
                    loaded.save(self.path)
                self.assertEqual(Path(self.path).read_text(encoding="utf-8"), content)    # untouched

    def test_structurally_bad_records_with_a_valid_checksum_are_corrupt(self):
        base = book()
        click(base)
        for mutate in (lambda r: r.update(state="bogus"), lambda r: r.update(slot=7), lambda r: r.update(price=-1),
                       lambda r: r.update(price=True), lambda r: r.update(visit=-1), lambda r: r.update(reviewed="yes"),
                       lambda r: r.update(evidence="x"), lambda r: r.update(opportunity=True), lambda r: r.update(card_id="")):
            body = json.loads(base.dumps())["body"]
            mutate(body["records"][0])
            Path(self.path).write_text(json.dumps({"body": body, "sha256": tx.TransactionBook._digest(body)}), encoding="utf-8")
            loaded, status = tx.TransactionBook.load(self.path)
            self.assertEqual(status, tx.LOAD_CORRUPT)
        body = json.loads(base.dumps())["body"]
        body["records"].append(dict(body["records"][0]))            # duplicate id
        body["next_id"] = 9                                         # the counters alone would not catch it
        Path(self.path).write_text(json.dumps({"body": body, "sha256": tx.TransactionBook._digest(body)}), encoding="utf-8")
        self.assertEqual(tx.TransactionBook.load(self.path)[1], tx.LOAD_CORRUPT)

    def test_an_unreadable_path_is_unavailable(self):
        loaded, status = tx.TransactionBook.load(self.dir.name)      # a folder, not a file
        self.assertIn(status, (tx.LOAD_UNAVAILABLE, tx.LOAD_ABSENT, tx.LOAD_CORRUPT))
        self.assertFalse(loaded.check("A").allowed)

    def test_save_is_atomic_and_leaves_no_temp_file(self):
        b = book()
        click(b)
        b.save(self.path)
        b.save(self.path)
        self.assertEqual(sorted(os.listdir(self.dir.name)), ["tx.json"])

    def test_the_saved_file_holds_only_the_fixed_fields_and_no_identifying_data(self):
        b = book()
        t = click(b, opportunity="A")
        b.operator_resolve(t["id"], "purchased", "seen in the owned list")
        b.save(self.path)
        body = json.loads(Path(self.path).read_text(encoding="utf-8"))["body"]
        self.assertEqual(set(body), {"schema", "visit", "next_id", "match", "matches", "records"})   # schema 2 added the match scope
        self.assertEqual(set(body["records"][0]), {"id", "slot", "card_id", "price", "currency_before", "visit",
                                                    "opportunity", "match", "state", "reason", "reviewed", "exported", "evidence"})
        text = Path(self.path).read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"[A-Za-z]:\\|/Users/|@", text))        # no path or address


class Validation(unittest.TestCase):
    def test_begin_validates_its_inputs(self):
        b = book()
        for args in ((3, "x", 1, 5), (0, "", 1, 5), (0, None, 1, 5), (0, "x", -1, 5), (0, "x", True, 5),
                     (0, "x", 1.5, 5), (0, "x", 1, -1)):
            with self.subTest(args), self.assertRaises(tx.TransactionError):
                b.begin(*args)

    def test_a_purchase_cannot_bypass_the_check(self):
        b = book(session_ceiling=1)
        t = click(b)
        b.operator_resolve(t["id"], "not_purchased", "unchanged")
        with self.assertRaises(tx.TransactionError):
            click(b)

    def test_unknown_transaction_id(self):
        with self.assertRaises(tx.TransactionError):
            book().timeout("t99")


if __name__ == "__main__":
    unittest.main()
