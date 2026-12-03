"""Synthetic accounting tests for the ISOLATED transaction and ownership models (scripts/arcana_transactions.py,
scripts/arcana_ledger.py): match scope, separation of confirmed, unresolved and rejected records, preservation of
historical unresolved records, no duplicate accounting entries, consistent ownership totals, corrupt or incomplete
persisted records, and explicit representation of unknown information.

Every input is synthetic and offline. Two kinds of statement are kept apart on purpose:
  VERIFIED accounting behavior  - what the model does with the records it is given (asserted here);
  ASSUMPTIONS about the game    - what the store shows after a purchase, when a match starts, how many points were
                                  earned. The model is given these by the caller and verifies none of them; tests
                                  that depend on such an input say so in their names (`declared_...`).
Nothing here sends input, reads a screen, imports the recognition prototypes or touches a user file."""
import ast
import json
import os
import tempfile
import unittest
from pathlib import Path

from scripts import arcana_ledger as led
from scripts import arcana_transactions as tx

ROOT = Path(__file__).resolve().parent.parent
# wide safeguards so that one test isolates ONE rule (the visit, round and streak rules have their own tests)
WIDE = dict(max_per_visit=99, max_per_opportunity=99, max_unverified_streak=99, max_per_match=5)


def book(**kw):
    params = dict(WIDE)
    params.update(kw)
    return tx.TransactionBook(**params)


def click(b, card="lethal_strike", slot=0, price=1, before=5, opportunity="A"):
    return b.begin(slot, card, price, before, opportunity)


def confirm(b, card="lethal_strike", **kw):
    t = click(b, card, **kw)
    b.operator_resolve(t["id"], "purchased", "seen in the owned list")
    return t


def reject(b, card="lethal_strike", **kw):
    t = click(b, card, **kw)
    b.operator_resolve(t["id"], "not_purchased", "balance and offers unchanged")
    return t


def leave_unresolved(b, card="lethal_strike", **kw):
    t = click(b, card, **kw)
    b.timeout(t["id"])
    b.operator_review(t["id"])                    # acknowledged, so the hold is lifted; the outcome is still unknown
    return t


def declared(b, match="m1"):
    b.new_match(match, "owner started a new match (declared by the caller)")
    return b


class MatchScope(unittest.TestCase):
    def test_a_new_book_has_an_unknown_match_and_says_so(self):
        b = book()
        self.assertIsNone(b.match)
        d = b.check()
        self.assertEqual(d.match_scope, "unknown")
        self.assertIn("match_unknown_points_ceiling_not_evaluable", d.caveats)
        self.assertIsNone(click(b)["match"])                       # never invented

    def test_declared_records_carry_their_match(self):
        b = declared(book(), "m1")
        self.assertEqual(click(b)["match"], "m1")
        self.assertEqual(b.check().match_scope, "declared")

    def test_new_match_needs_a_plain_id_a_basis_and_is_never_reused(self):
        b = book()
        for bad in ("", None, 5, "x" * 65, "a\nb"):
            with self.assertRaises(tx.TransactionError):
                b.new_match(bad, "basis")
        for bad in ("", "  ", None, "x" * 201):
            with self.assertRaises(tx.TransactionError):
                b.new_match("m1", bad)
        self.assertIsNone(b.match)                                 # refused declarations changed nothing
        declared(b, "m1")
        b.new_match("m2", "second")
        with self.assertRaises(tx.TransactionError):
            b.new_match("m1", "reusing an old scope would silently re-open it")
        self.assertEqual(b.match, "m2")

    def test_a_click_outstanding_at_the_boundary_becomes_unresolved_not_rejected(self):
        b = declared(book(), "m1")
        t = click(b)
        self.assertEqual(b.new_match("m2", "next match"), [t["id"]])
        r = b.get(t["id"])
        self.assertEqual(r["state"], tx.UNRESOLVED)
        self.assertEqual(r["match"], "m1")                         # stays with the match it was made in
        self.assertIn("match_ended", [e["kind"] for e in r["evidence"]])
        self.assertIn(t["id"], b.historical_unresolved())

    def test_older_unresolved_records_are_preserved_and_do_not_block_the_next_match(self):
        b = declared(book(), "m1")
        old = leave_unresolved(b)
        b.new_match("m2", "next match")
        self.assertEqual(b.get(old["id"])["state"], tx.UNRESOLVED)     # preserved, not cleared
        self.assertEqual(b.historical_unresolved(), [old["id"]])
        self.assertTrue(b.check().allowed)                             # D4: an old match no longer blocks
        self.assertEqual(len(b.records), 1)

    def test_the_same_unresolved_record_still_blocks_within_its_own_match(self):
        b = declared(book(), "m1")
        t = click(b)
        b.timeout(t["id"])                                             # unresolved, not yet reviewed
        self.assertIn("unresolved_transaction_not_reviewed", b.check().reasons)

    def test_an_old_unresolved_record_can_still_be_resolved_and_stays_in_its_match(self):
        b = declared(book(), "m1")
        old = leave_unresolved(b)
        b.new_match("m2", "next")
        b.operator_resolve(old["id"], "purchased", "owner saw it in the old match")
        self.assertEqual(b.get(old["id"])["state"], tx.CONFIRMED)
        self.assertEqual(b.owned_summary()["confirmed"], {})            # M11: it does not count toward match m2
        self.assertEqual(b.owned_summary()["confirmed_other_match_excluded"], 1)
        self.assertEqual(b.historical_unresolved(), [])

    def test_the_visit_counter_restarts_with_a_match_and_records_are_counted_per_match(self):
        b = declared(book(max_per_visit=1), "m1")
        confirm(b)
        self.assertIn("visit_limit", b.check().reasons)
        b.new_match("m2", "next")
        self.assertEqual(b.visit, 0)
        self.assertTrue(b.check().allowed)

    def test_records_of_unknown_match_count_conservatively_for_capacity_in_the_first_declared_match_only(self):
        b = book()
        leave_unresolved(b)                                            # made before any match was declared
        declared(b, "m1")
        self.assertIn("unresolved_exists_and_round_is_unknown", b.check().reasons)
        b.new_match("m2", "next")
        self.assertTrue(b.check().allowed)                             # it cannot block every later match forever

    def test_records_of_unknown_match_never_count_toward_ownership(self):
        b = book()
        confirm(b)
        declared(b, "m1")
        s = b.owned_summary()
        self.assertEqual(s["confirmed"], {})
        self.assertEqual(s["confirmed_unknown_match_excluded"], 1)
        self.assertEqual(b.export_verified(b.rebuild_ledger()), [])    # nothing attributable to m1

    def test_the_match_ceiling_counts_possibly_spent_points_and_rejected_clicks_free_capacity(self):
        b = declared(book(), "m1")
        for i in range(4):
            confirm(b, slot=i % 3)
        self.assertTrue(b.check().allowed)                             # four of five points possibly spent
        leave_unresolved(b)                                            # the fifth is unknown, so it counts
        self.assertIn("match_ceiling", b.check().reasons)
        b2 = declared(book(), "m1")
        for i in range(5):
            reject(b2)
        self.assertTrue(b2.check().allowed)                            # only rejected clicks release capacity

    def test_the_match_ceiling_is_not_evaluable_without_a_declared_match(self):
        b = book()
        for _ in range(6):
            reject(b)
            confirm(b)
        self.assertNotIn("match_ceiling", b.check().reasons)
        self.assertEqual(b.check().match_scope, "unknown")

    def test_the_ceiling_can_be_disabled_by_the_caller(self):
        b = declared(book(max_per_match=None), "m1")
        for _ in range(7):
            confirm(b)
        self.assertNotIn("match_ceiling", b.check().reasons)

    def test_a_streak_of_unverified_clicks_is_counted_per_match(self):
        b = declared(book(max_unverified_streak=2), "m1")
        leave_unresolved(b)
        leave_unresolved(b)
        self.assertIn("unverified_streak", b.check().reasons)
        b.new_match("m2", "next")
        self.assertNotIn("unverified_streak", b.check().reasons)


class SeparationOfOutcomes(unittest.TestCase):
    def setUp(self):
        self.b = declared(book(), "m1")
        self.t_conf = confirm(self.b, "lethal_strike", slot=0)
        self.t_rej = reject(self.b, "chain_lightning", slot=1)
        self.t_unres = leave_unresolved(self.b, "iron_body", slot=2)
        t = click(self.b, "iron_body", slot=2)
        self.b.observe_currency(t["id"], 4)                           # balance fell by the price: corroborating only
        self.t_corr = t

    def test_the_four_kinds_are_counted_separately(self):
        counts = self.b.points_summary()["counts"]
        self.assertEqual(counts, {"pending": 0, "corroborated": 1, "confirmed": 1, "rejected": 1, "unresolved": 1})

    def test_only_the_confirmed_click_is_certain_spending(self):
        s = self.b.points_summary()
        self.assertEqual(s["confirmed_points"], 1)
        self.assertEqual(s["possibly_spent_points"], 2)               # unresolved + corroborated; rejected costs nothing

    def test_a_corroborated_click_is_not_ownership(self):
        owned = self.b.owned_summary()
        self.assertEqual(owned["confirmed"], {"lethal_strike": 1})
        self.assertEqual(owned["upper"], {"lethal_strike": 1, "iron_body": 2})
        self.assertNotIn("chain_lightning", owned["upper"])           # rejected: nothing owned, nothing possible

    def test_ownership_is_never_reported_as_exact(self):
        self.assertIsNone(self.b.owned_summary()["exact"])

    def test_a_rejected_click_does_not_reach_the_ledger_and_an_unresolved_one_neither(self):
        ledger = led.OwnedLedger(match="m1")
        self.assertEqual(self.b.export_verified(ledger), [self.t_conf["id"]])
        self.assertEqual(ledger.snapshot(), {"lethal_strike": 1})

    def test_an_ambiguous_observation_never_becomes_an_acquisition(self):
        b = declared(book(), "m1")
        t = click(b)
        for reading in (None, 5, 4, 2, 9):                            # unread, unchanged, fell by price, fell by more, rose
            b.observe_currency(t["id"], reading)
        b.timeout(t["id"])
        self.assertNotEqual(b.get(t["id"])["state"], tx.CONFIRMED)
        self.assertEqual(b.owned_summary()["confirmed_total"], 0)
        self.assertEqual(b.export_verified(b.rebuild_ledger()), [])

    def test_a_terminal_outcome_is_not_silently_reversed(self):
        with self.assertRaises(tx.TransactionError):
            self.b.operator_resolve(self.t_conf["id"], "not_purchased", "I changed my mind")
        with self.assertRaises(tx.TransactionError):
            self.b.operator_resolve(self.t_rej["id"], "purchased", "I changed my mind")
        self.assertEqual(self.b.get(self.t_conf["id"])["state"], tx.CONFIRMED)
        self.assertEqual(self.b.get(self.t_rej["id"])["state"], tx.REJECTED)

    def test_repeating_the_same_statement_changes_nothing(self):
        before = self.b.owned_summary()
        self.b.operator_resolve(self.t_conf["id"], "purchased", "seen again")
        self.assertEqual(self.b.owned_summary(), before)


class PointsAreAReportNotAnEligibilityRule(unittest.TestCase):
    def test_remaining_points_are_a_range_when_the_earned_count_is_declared(self):
        b = declared(book(), "m1")
        confirm(b)
        leave_unresolved(b)
        s = b.points_summary(points_earned=3)                         # declared by the caller, not inferred
        self.assertEqual((s["remaining_low"], s["remaining_high"], s["status"]), (1, 2, "evaluated"))

    def test_remaining_points_are_unknown_when_the_earned_count_is_not_declared(self):
        b = declared(book(), "m1")
        confirm(b)
        s = b.points_summary()
        self.assertEqual((s["remaining_low"], s["remaining_high"], s["status"]), (None, None, "unknown_points_earned"))

    def test_more_confirmed_spending_than_points_is_flagged_not_hidden(self):
        b = declared(book(), "m1")
        confirm(b)
        confirm(b)
        s = b.points_summary(points_earned=1)
        self.assertEqual((s["remaining_high"], s["status"]), (-1, "over_committed"))

    def test_an_unread_or_unexpected_price_is_listed_and_costs_the_confirmed_card_cost(self):
        b = declared(book(), "m1")
        a = click(b, price=None)
        b.operator_resolve(a["id"], "purchased", "seen in the owned list")
        c = click(b, price=2)
        b.operator_resolve(c["id"], "purchased", "seen in the owned list")
        s = b.points_summary()
        self.assertEqual(s["price_unread"], [a["id"]])
        self.assertEqual(s["price_unexpected"], [c["id"]])
        self.assertEqual(s["confirmed_points"], tx.CARD_COST + 2)    # the read price is used when it was read

    def test_the_declared_earned_count_must_be_a_whole_number(self):
        b = declared(book(), "m1")
        for bad in (-1, True, 1.5, "5"):
            with self.assertRaises(tx.TransactionError):
                b.points_summary(points_earned=bad)

    def test_summaries_are_scoped_to_the_current_match(self):
        b = declared(book(), "m1")
        confirm(b)
        b.new_match("m2", "next")
        self.assertEqual(b.points_summary()["confirmed_points"], 0)
        self.assertEqual(b.owned_summary()["confirmed"], {})

    def test_the_baseline_constants_are_the_confirmed_mechanics(self):
        self.assertEqual(tx.CARD_COST, 1)                              # M3
        self.assertEqual(tx.POINTS_PER_STANDARD_MATCH, 5)              # M2 (1 + 4 waves, none after the boss)
        self.assertEqual(tx.TransactionBook().max_per_match, 5)


class NoDuplicateAccounting(unittest.TestCase):
    def test_exporting_twice_counts_once(self):
        b = declared(book(), "m1")
        confirm(b)
        ledger = led.OwnedLedger(match="m1")
        self.assertEqual(len(b.export_verified(ledger)), 1)
        self.assertEqual(b.export_verified(ledger), [])
        self.assertEqual(ledger.total(), 1)

    def test_the_ledger_ignores_a_repeated_source_id(self):
        ledger = led.OwnedLedger(match="m1")
        self.assertTrue(ledger.record_verified("iron_body", "seen", source_id="m1:t1"))
        self.assertFalse(ledger.record_verified("iron_body", "seen again", source_id="m1:t1"))
        self.assertEqual(ledger.at_least("iron_body"), 1)
        self.assertEqual(len(ledger.evidence), 1)

    def test_without_a_source_id_the_ledger_behaves_as_before(self):
        ledger = led.OwnedLedger()
        ledger.record_verified("iron_body", "seen")
        ledger.record_verified("iron_body", "seen")                    # stacking is legitimate (M10)
        self.assertEqual(ledger.at_least("iron_body"), 2)
        self.assertTrue(ledger.history_complete is False)

    def test_a_replayed_export_after_the_flag_was_lost_still_counts_once(self):
        b = declared(book(), "m1")
        t = confirm(b)
        ledger = led.OwnedLedger(match="m1")
        b.export_verified(ledger)
        b.get(t["id"])["exported"] = False                             # the flag is lost (for example a restored copy)
        self.assertEqual(b.export_verified(ledger), [])                # the ledger refuses the repeated source
        self.assertEqual(ledger.total(), 1)
        self.assertTrue(b.get(t["id"])["exported"])

    def test_rebuild_is_repeatable_and_equals_the_exported_ledger(self):
        b = declared(book(), "m1")
        confirm(b, "iron_body")
        confirm(b, "iron_body")
        confirm(b, "lethal_strike")
        exported = led.OwnedLedger(match="m1")
        b2 = declared(book(), "m1")
        for card in ("iron_body", "iron_body", "lethal_strike"):
            confirm(b2, card)
        b2.export_verified(exported)
        self.assertEqual(b.rebuild_ledger().snapshot(), b.rebuild_ledger().snapshot())
        self.assertEqual(b.rebuild_ledger().snapshot(), exported.snapshot())
        self.assertEqual(b.rebuild_ledger().snapshot(), {"iron_body": 2, "lethal_strike": 1})

    def test_ids_are_never_reused_across_matches(self):
        b = declared(book(), "m1")
        a = confirm(b)
        b.new_match("m2", "next")
        c = confirm(b)
        self.assertNotEqual(a["id"], c["id"])
        self.assertEqual(len({r["id"] for r in b.records}), len(b.records))

    def test_a_ledger_for_another_match_or_an_unknown_one_is_refused(self):
        b = declared(book(), "m1")
        confirm(b)
        for ledger in (led.OwnedLedger(match="m2"), led.OwnedLedger()):
            with self.assertRaises(tx.TransactionError):
                b.export_verified(ledger)
            self.assertEqual(ledger.total(), 0)
        u = book()
        with self.assertRaises(tx.TransactionError):
            u.export_verified(led.OwnedLedger(match="m1"))

    def test_a_confirmed_record_of_an_older_match_is_not_exported_into_the_new_ledger(self):
        b = declared(book(), "m1")
        confirm(b)
        b.new_match("m2", "next")
        ledger = led.OwnedLedger(match="m2")
        self.assertEqual(b.export_verified(ledger), [])
        self.assertEqual(ledger.total(), 0)


class OwnershipTotalsAreConsistent(unittest.TestCase):
    def test_book_and_ledger_reconcile(self):
        b = declared(book(), "m1")
        for card in ("iron_body", "iron_body", "boss_hunter"):
            confirm(b, card)
        leave_unresolved(b, "iron_body")
        ledger = led.OwnedLedger(match="m1")
        b.export_verified(ledger)
        self.assertEqual(b.reconcile(ledger), [])
        self.assertEqual(ledger.total(), b.owned_summary()["confirmed_total"])
        self.assertEqual(ledger.total(), sum(ledger.snapshot().values()))

    def test_the_lower_bound_never_exceeds_the_upper_bound(self):
        b = declared(book(), "m1")
        confirm(b, "iron_body")
        leave_unresolved(b, "iron_body")
        reject(b, "iron_body")
        s = b.owned_summary()
        self.assertEqual((s["confirmed_total"], s["upper_total"]), (1, 2))
        for card, n in s["confirmed"].items():
            self.assertLessEqual(n, s["upper"][card])

    def test_a_drifting_ledger_is_reported(self):
        b = declared(book(), "m1")
        confirm(b, "iron_body")
        ledger = led.OwnedLedger(match="m1")
        b.export_verified(ledger)
        ledger.record_verified("iron_body", "an unrecorded extra")
        self.assertTrue(any("iron_body" in p for p in b.reconcile(ledger)))
        missing = led.OwnedLedger(match="m1")
        self.assertTrue(b.reconcile(missing))
        self.assertEqual(b.reconcile(led.OwnedLedger(match="m2")), ["ledger_match_differs"])

    def test_ownership_survives_a_restart_by_rebuilding_the_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "tx.json")
            b = declared(book(), "m1")
            confirm(b, "iron_body")
            confirm(b, "iron_body")
            before = b.rebuild_ledger().snapshot()
            b.save(path)
            loaded, status = tx.TransactionBook.load(path, **WIDE)
            self.assertEqual(status, tx.LOAD_OK)
            self.assertEqual(loaded.rebuild_ledger().snapshot(), before)
            self.assertEqual(loaded.reconcile(loaded.rebuild_ledger()), [])

    def test_the_ledger_is_scoped_and_unknown_by_default(self):
        ledger = led.OwnedLedger()
        self.assertIsNone(ledger.match)
        self.assertIsNone(ledger.exact("iron_body"))                   # the history before tracking is unknown


class PersistenceAndRecovery(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "tx.json")

    def tearDown(self):
        self.dir.cleanup()

    def write(self, body):
        Path(self.path).write_text(json.dumps({"body": body, "sha256": tx.TransactionBook._digest(body)}), encoding="utf-8")

    def body_of(self, b):
        return json.loads(b.dumps())["body"]

    def sample(self):
        b = declared(book(), "m1")
        confirm(b, "iron_body")
        leave_unresolved(b, "lethal_strike")
        b.new_match("m2", "next")
        reject(b, "boss_hunter")
        return b

    def test_matches_records_and_the_current_match_survive_a_round_trip(self):
        b = self.sample()
        b.save(self.path)
        loaded, status = tx.TransactionBook.load(self.path, **WIDE)
        self.assertEqual(status, tx.LOAD_OK)
        self.assertEqual((loaded.match, [m["id"] for m in loaded.matches]), ("m2", ["m1", "m2"]))
        self.assertEqual([(r["id"], r["match"], r["state"]) for r in loaded.records],
                         [(r["id"], r["match"], r["state"]) for r in b.records])

    def test_historical_unresolved_records_survive_the_round_trip(self):
        b = self.sample()
        b.save(self.path)
        loaded, _ = tx.TransactionBook.load(self.path, **WIDE)
        self.assertEqual(loaded.historical_unresolved(), b.historical_unresolved())
        self.assertEqual(loaded.historical_unresolved(), ["t2"])
        self.assertTrue(loaded.check().allowed)

    def test_a_click_outstanding_at_a_restart_stays_in_its_match_as_unresolved(self):
        b = declared(book(), "m1")
        t = click(b)
        b.save(self.path)
        loaded, _ = tx.TransactionBook.load(self.path, **WIDE)
        r = loaded.get(t["id"])
        self.assertEqual((r["state"], r["match"], r["reviewed"]), (tx.UNRESOLVED, "m1", False))
        self.assertEqual(loaded.recovered, [t["id"]])
        self.assertFalse(loaded.check().allowed)                       # still blocks inside its own match

    def test_a_schema_1_file_is_migrated_with_every_match_unknown(self):
        old = {"schema": 1, "visit": 0, "next_id": 3, "records": [
            {"id": "t1", "slot": 0, "card_id": "iron_body", "price": 1, "currency_before": 5, "visit": 0, "opportunity": None,
             "state": "unresolved", "reason": "timed out", "reviewed": False, "exported": False,
             "evidence": [{"kind": "timeout", "detail": "x"}]}]}
        self.write(old)
        loaded, status = tx.TransactionBook.load(self.path, **WIDE)
        self.assertEqual(status, tx.LOAD_OK)
        self.assertIsNone(loaded.get("t1")["match"])                   # never guessed
        self.assertIsNone(loaded.match)
        self.assertFalse(loaded.check().allowed)                       # the old unresolved record still blocks
        loaded.save(self.path)
        self.assertEqual(self.body_of(loaded)["schema"], tx.SCHEMA)
        self.assertEqual(json.loads(Path(self.path).read_text(encoding="utf-8"))["body"]["schema"], 2)

    def test_incomplete_or_inconsistent_records_make_the_whole_file_corrupt(self):
        cases = {
            "match key missing": lambda b: b["records"][0].pop("match"),
            "record match undeclared": lambda b: b["records"][0].update(match="ghost"),
            "current match differs from the last declared": lambda b: b.update(match="m1"),
            "current match set without any declared": lambda b: b.update(matches=[]),
            "declared match without current": lambda b: b.update(match=None),
            "duplicate match ids": lambda b: b["matches"].append(dict(b["matches"][0])) or b.update(match="m1"),
            "match entry extra field": lambda b: b["matches"][0].update(extra=1),
            "match basis empty": lambda b: b["matches"][0].update(basis=" "),
            "matches not a list": lambda b: b.update(matches="m1"),
            "confirmed without proof": lambda b: b["records"][0].update(evidence=[]),
            "rejected without a statement": lambda b: b["records"][2].update(evidence=[]),
            "exported but not confirmed": lambda b: b["records"][1].update(exported=True),
            "corroborated without its signal": lambda b: b["records"][1].update(state="corroborated"),
            "id of an unknown shape": lambda b: b["records"][0].update(id="x1"),
            "next id at an existing id": lambda b: b.update(next_id=3),
            "next id below an existing id": lambda b: b.update(next_id=1),
            "next id a bool": lambda b: b.update(next_id=True),
            "visit counter negative": lambda b: b.update(visit=-1),
            "reason missing": lambda b: b["records"][0].pop("reason"),
            "unsupported schema": lambda b: b.update(schema=3),
            "records too many": lambda b: b.update(records=b["records"] * 2000),
        }
        for name, mutate in cases.items():
            body = self.body_of(self.sample())
            mutate(body)
            self.write(body)
            loaded, status = tx.TransactionBook.load(self.path, **WIDE)
            self.assertEqual(status, tx.LOAD_CORRUPT, name)
            self.assertFalse(loaded.available, name)
            self.assertFalse(loaded.check().allowed, name)
            self.assertEqual(loaded.records, [], name)                  # never partly loaded

    def test_a_corrupt_file_is_not_overwritten_by_an_empty_book(self):
        body = self.body_of(self.sample())
        body["records"][0]["evidence"] = []
        self.write(body)
        content = Path(self.path).read_text(encoding="utf-8")
        loaded, _ = tx.TransactionBook.load(self.path, **WIDE)
        with self.assertRaises(tx.TransactionError):
            loaded.save(self.path)
        self.assertEqual(Path(self.path).read_text(encoding="utf-8"), content)

    def test_a_file_over_the_ceiling_loads_and_still_blocks(self):
        b = declared(book(max_per_match=2), "m1")
        for _ in range(2):
            confirm(b)
        b.save(self.path)
        again, status = tx.TransactionBook.load(self.path, **dict(WIDE, max_per_match=1))
        self.assertEqual(status, tx.LOAD_OK)
        self.assertTrue(again.points_summary()["over_match_ceiling"])
        self.assertIn("match_ceiling", again.check().reasons)

    def test_the_saved_file_holds_no_identifying_field(self):
        b = self.sample()
        b.save(self.path)
        body = json.loads(Path(self.path).read_text(encoding="utf-8"))["body"]
        self.assertEqual(set(body), {"schema", "visit", "next_id", "match", "matches", "records"})
        for m in body["matches"]:
            self.assertEqual(set(m), {"id", "basis"})


class UnknownIsExplicit(unittest.TestCase):
    def test_unknown_match_round_and_price_are_stored_as_none(self):
        b = book()
        t = b.begin(0, "iron_body", None, None, None)
        self.assertEqual((t["match"], t["opportunity"], t["price"], t["currency_before"]), (None, None, None, None))
        self.assertEqual(b.check().round_limit, "not_evaluable_unknown_round")

    def test_unknown_points_and_ownership_are_not_turned_into_numbers(self):
        b = declared(book(), "m1")
        s = b.points_summary()
        self.assertIsNone(s["points_earned"])
        self.assertIsNone(s["remaining_low"])
        self.assertIsNone(b.owned_summary()["exact"])

    def test_a_declared_match_still_leaves_the_round_unknown(self):
        b = declared(book(), "m1")
        click(b, opportunity=None)
        self.assertEqual(b.get("t1")["opportunity"], None)

    def test_the_basis_of_a_declared_match_is_the_callers_statement_and_is_recorded(self):
        b = declared(book(), "m1")
        self.assertEqual(b.matches[0]["basis"], "owner started a new match (declared by the caller)")


class StaleDescriptionsAreGone(unittest.TestCase):
    """The mechanics were confirmed on 2026-12-01 (docs/research/arcana_requirements_baseline.md). These text checks
    keep descriptions that contradict them out of the isolated models and out of the legacy controller's docstring."""
    STALE = ("earned once per round", "one Arcana is earned per round", "provisional id BUG-006", "unfiled",
             "persistent ownership", "across matches")

    def doc(self, name):
        return ast.get_docstring(ast.parse((ROOT / "scripts" / name).read_text(encoding="utf-8"))) or ""

    def test_no_model_docstring_carries_a_stale_statement(self):
        for name in ("arcana_transactions.py", "arcana_ledger.py", "arcana_controller.py"):
            text = self.doc(name)
            for phrase in self.STALE:
                if phrase == "across matches":
                    continue
                self.assertNotIn(phrase.lower(), text.lower(), f"{name}: {phrase}")

    def test_the_models_state_the_match_scope_and_the_five_point_economy(self):
        t, l = self.doc("arcana_transactions.py"), self.doc("arcana_ledger.py")
        for needle in ("MATCH-SCOPED", "five Arcana points", "reset at the start of each match"):
            self.assertIn(needle.lower(), t.lower())
        self.assertIn("reset at the start of each match", l.lower())
        self.assertIn("never carry across a match boundary", l)

    def test_the_controller_docstring_flags_the_obsolete_limits_and_the_open_defect(self):
        text = self.doc("arcana_controller.py")
        self.assertIn("BUG-006", text)
        self.assertIn("obsolete", text.lower())


class StaysIsolated(unittest.TestCase):
    FORBIDDEN = ("arcana_controller", "arcana_ranking", "arcana_offline_readers", "arcana_recognition_assessment",
                 "arcana_robustness_assessment", "arcana_fixtures", "wave_runtime", "input_arbiter", "cv2", "numpy",
                 "pyautogui", "pydirectinput", "ctypes", "subprocess", "socket")

    def imports(self, name):
        tree = ast.parse((ROOT / "scripts" / name).read_text(encoding="utf-8"))
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                found.add(node.module or "")
                found.update(f"{node.module}.{a.name}" for a in node.names)
        return found

    def test_the_accounting_modules_import_no_controller_recognizer_runtime_or_input_module(self):
        for name in ("arcana_transactions.py", "arcana_ledger.py"):
            for imported in self.imports(name):
                for bad in self.FORBIDDEN:
                    self.assertNotIn(bad, imported, f"{name} imports {imported}")

    def test_the_transaction_model_depends_only_on_the_ledger(self):
        local = {i for i in self.imports("arcana_transactions.py") if i.startswith("scripts")}
        self.assertEqual(local, {"scripts.arcana_ledger", "scripts.arcana_ledger.OwnedLedger"})

    def test_the_controller_does_not_use_the_transaction_model(self):
        for imported in self.imports("arcana_controller.py"):
            self.assertNotIn("arcana_transactions", imported)

    def test_the_runtime_still_imports_no_arcana_module(self):
        from tests.arcana_guard import assert_runtime_wires_only_the_observer
        assert_runtime_wires_only_the_observer(self)


if __name__ == "__main__":
    unittest.main()
