"""BUG-004 smelt outcome model: synthetic regression tests. Pure logic; no input, no game, no screenshots, no runtime wiring.

Every record is SYNTHETIC. The `MANUAL` record reuses the owner-confirmed numbers of the one successful manual smelt
(docs/research/bug004_smelt_mechanics_baseline.md); it is a test input built from those numbers, not an image and not a
recognition result, and it carries no account identifier.

Verified behavior (what the model does with the records it is given) is asserted here. The game facts the records stand for
are ASSUMPTIONS beyond that one smelt: the reward item, the projection equalling the proceeds, and the unchanged list view.
"""
import ast
import itertools
import unittest
from dataclasses import replace
from pathlib import Path

from scripts.smelt_outcome import (EXPECTED_REWARD_ITEM, NUMBER_FIELDS, SmeltObservation, evaluate)
from scripts.storage_postcondition import Evidence, OPTIONAL_STAGES, STAGES
from scripts.storage_postcondition import evaluate as evaluate_postcondition

ROOT = Path(__file__).resolve().parent.parent

MANUAL = SmeltObservation(
    attempted=True, sequence_completed=True, reward_overlay_seen=True, reward_item="URU SHARD", reward_quantity=325_920,
    projected_proceeds=325_920, balance_before=168_169_280, balance_after=168_495_200,
    selected_before=765, total_before=871, selected_after=0, total_after=106, same_view=True,
    storage_warning_after_launch=False, next_match_seen=True)


def obs(**kw):
    return replace(MANUAL, **kw)


def only(**kw):
    """An observation with the given fields and nothing else."""
    return SmeltObservation(**kw)


class ReconciledSuccess(unittest.TestCase):
    def test_the_owner_confirmed_manual_smelt_reconciles(self):
        o = evaluate(MANUAL)
        self.assertEqual((o.operation, o.overall, o.missing), ("smelted_reconciled", "success", ()))
        self.assertEqual(o.reasons, ())

    def test_the_arithmetic_of_the_manual_record_is_exact(self):
        self.assertEqual(MANUAL.balance_before + MANUAL.reward_quantity, MANUAL.balance_after)
        self.assertEqual(MANUAL.projected_proceeds, MANUAL.reward_quantity)
        self.assertEqual(MANUAL.total_before - MANUAL.selected_before, MANUAL.total_after)

    def test_a_reconciled_smelt_is_not_overall_success_until_the_warning_is_positively_absent(self):
        for kw, storage in (({"storage_warning_after_launch": None}, "unchecked"),
                            ({"next_match_seen": None}, "absent_unconfirmed"),
                            ({"next_match_seen": False}, "absent_unconfirmed")):
            with self.subTest(kw=kw):
                o = evaluate(obs(**kw))
                self.assertEqual((o.operation, o.overall, o.checks["storage"]), ("smelted_reconciled", "unverified", storage))
                self.assertTrue(o.missing)

    def test_no_other_item_name_or_a_changed_expectation(self):
        self.assertEqual(evaluate(obs(reward_item="SOMETHING ELSE")).operation, "rewards_ambiguous")
        self.assertEqual(evaluate(obs(reward_item="SOMETHING ELSE"), expected_item=None).operation, "smelted_reconciled")
        self.assertEqual(evaluate(obs(reward_item="OTHER"), expected_item="OTHER").operation, "smelted_reconciled")
        self.assertEqual(EXPECTED_REWARD_ITEM, "URU SHARD")


class NoWeightForAttemptsAndGenericOverlays(unittest.TestCase):
    def test_an_attempt_with_no_observation_is_an_unknown_outcome(self):
        for completed in (False, True):
            o = evaluate(only(attempted=True, sequence_completed=completed))
            self.assertEqual((o.operation, o.overall), ("attempted_outcome_unknown", "unverified"))

    def test_nothing_sent_and_nothing_seen(self):
        self.assertEqual(evaluate(only()).operation, "not_attempted")

    def test_attempted_and_completed_never_change_a_verdict(self):
        for kw in ({}, {"balance_after": 1}, {"storage_warning_after_launch": True}, {"reward_item": None},
                   {"selected_before": 0}, {"reward_overlay_seen": None, "reward_item": None, "reward_quantity": None}):
            with self.subTest(kw=kw):
                a = evaluate(obs(attempted=True, sequence_completed=True, **kw))
                b = evaluate(obs(attempted=False, sequence_completed=False, **kw))
                self.assertEqual((a.operation, a.overall, a.reasons), (b.operation, b.overall, b.reasons))

    def test_the_generic_acquired_title_alone_is_never_success(self):
        for kw in (dict(reward_overlay_seen=True), dict(reward_overlay_seen=True, attempted=True, sequence_completed=True),
                   dict(reward_overlay_seen=True, storage_warning_after_launch=False, next_match_seen=True)):
            o = evaluate(only(**kw))
            self.assertEqual(o.operation, "rewards_ambiguous", kw)
            self.assertNotEqual(o.overall, "success", kw)
            self.assertIn("generic_overlay_without_item_and_quantity", o.reasons)

    def test_a_reward_read_but_not_cross_checked_is_ambiguous(self):
        o = evaluate(only(reward_overlay_seen=True, reward_item="URU SHARD", reward_quantity=325_920))
        self.assertEqual((o.operation, o.reasons), ("rewards_ambiguous", ("reward_not_cross_checked",)))

    def test_sequence_completion_with_a_clean_warning_check_is_not_success(self):
        o = evaluate(only(attempted=True, sequence_completed=True, storage_warning_after_launch=False, next_match_seen=True))
        self.assertEqual((o.operation, o.overall), ("attempted_outcome_unknown", "unverified"))


class MissingObservations(unittest.TestCase):
    def test_removing_any_required_observation_prevents_success(self):
        required = ("reward_overlay_seen", "reward_item", "reward_quantity", "projected_proceeds", "balance_before",
                    "balance_after", "selected_before", "total_before", "total_after", "same_view",
                    "storage_warning_after_launch", "next_match_seen")
        for name in required:
            with self.subTest(missing=name):
                o = evaluate(obs(**{name: None}))
                self.assertNotEqual(o.overall, "success")

    def test_a_missing_observation_is_never_read_as_agreement_or_disagreement(self):
        for name in ("projected_proceeds", "balance_before", "balance_after", "total_after", "same_view"):
            o = evaluate(obs(**{name: None}))
            self.assertNotIn(o.operation, ("currency_inconsistent", "inventory_inconsistent",
                                           "inventory_and_currency_inconsistent", "contradictory", "smelted_reconciled"), name)

    def test_one_agreeing_cross_check_with_the_rest_missing_is_partial_support(self):
        o = evaluate(only(reward_overlay_seen=True, reward_item="URU SHARD", reward_quantity=325_920,
                          projected_proceeds=325_920))
        self.assertEqual((o.operation, o.overall), ("smelted_partially_supported", "unverified"))
        self.assertTrue(o.reasons[0].startswith("cross_checks_missing:"))

    def test_currency_without_the_item_counts_is_partial_not_success(self):
        o = evaluate(obs(selected_before=None, total_before=None, total_after=None))
        self.assertEqual((o.operation, o.overall), ("smelted_partially_supported", "unverified"))

    def test_the_item_counts_need_the_same_view(self):
        for view in (None, False):
            o = evaluate(obs(same_view=view))
            self.assertEqual(o.operation, "smelted_partially_supported", view)
            self.assertIsNone(o.checks["remainder_matches"])
        o = evaluate(obs(same_view=False, total_after=5))                  # a different view: a different total is not an error
        self.assertNotEqual(o.operation, "inventory_inconsistent")


class Inconsistencies(unittest.TestCase):
    def test_inventory_count_inconsistent(self):
        for kw, reason in (({"total_after": 107}, "remaining_items_differ_from_total_minus_selected"),
                           ({"total_after": 105}, "remaining_items_differ_from_total_minus_selected"),
                           ({"selected_before": 900}, "selection_exceeds_list"),
                           ({"selected_after": 200, "total_after": 106}, "selection_exceeds_list")):
            with self.subTest(kw=kw):
                o = evaluate(obs(**kw))
                self.assertEqual((o.operation, o.overall), ("inventory_inconsistent", "inconsistent"), kw)
                self.assertIn(reason, o.reasons)

    def test_currency_balance_inconsistent(self):
        for kw, reason in (({"balance_after": 168_495_201}, "balance_change_differs_from_reward"),
                           ({"balance_after": 168_169_280}, "balance_change_differs_from_reward"),
                           ({"projected_proceeds": 300_000}, "projection_differs_from_reward"),
                           ({"reward_quantity": 325_921}, "projection_differs_from_reward")):
            with self.subTest(kw=kw):
                o = evaluate(obs(**kw))
                self.assertEqual((o.operation, o.overall), ("currency_inconsistent", "inconsistent"), kw)
                self.assertIn(reason, o.reasons)

    def test_both_at_once(self):
        o = evaluate(obs(total_after=1, balance_after=1_000))
        self.assertEqual((o.operation, o.overall), ("contradictory", "inconsistent"))      # the balance fell after a reward
        o = evaluate(obs(total_after=1, balance_after=168_495_201))
        self.assertEqual(o.operation, "inventory_and_currency_inconsistent")

    def test_contradictory_observations(self):
        cases = (obs(balance_after=100),                                                     # a reward that lowered the balance
                 obs(selected_before=0, total_after=106, balance_after=168_169_280),         # a reward with nothing selected
                 only(selected_before=0, total_before=10, reward_overlay_seen=True, reward_item="URU SHARD",
                      reward_quantity=5))
        for o in cases:
            r = evaluate(o)
            self.assertEqual((r.operation, r.overall), ("contradictory", "inconsistent"))

    def test_invalid_values_are_not_numbers(self):
        for name in NUMBER_FIELDS:
            for bad in (-1, True, 1.5, "5"):
                with self.subTest(field=name, bad=bad):
                    o = evaluate(obs(**{name: bad}))
                    self.assertEqual((o.operation, o.overall), ("invalid_observation", "inconsistent"))
                    self.assertEqual(o.reasons, ("invalid_value:" + name,))


class NoEligibleEquipment(unittest.TestCase):
    def test_nothing_selected_or_listed(self):
        for kw in ({"selected_before": 0}, {"total_before": 0, "selected_before": 0}):
            o = evaluate(only(attempted=True, selected_before=0, total_before=kw.get("total_before", 10),
                              projected_proceeds=0))
            self.assertEqual((o.operation, o.overall), ("no_eligible_equipment", "unverified"))

    def test_an_empty_list_alone_means_nothing_to_smelt(self):
        o = evaluate(only(attempted=True, total_before=0))
        self.assertEqual(o.operation, "no_eligible_equipment")

    def test_a_zero_reward_that_agrees_with_a_zero_projection_is_not_a_smelt(self):
        o = evaluate(obs(reward_quantity=0, projected_proceeds=0, balance_after=168_169_280, total_after=106))
        self.assertNotEqual(o.operation, "smelted_reconciled")
        self.assertEqual(o.operation, "rewards_ambiguous")
        self.assertNotEqual(o.overall, "success")

    def test_the_warning_returning_when_nothing_is_eligible_is_a_failure(self):
        o = evaluate(only(selected_before=0, total_before=10, storage_warning_after_launch=True))
        self.assertEqual((o.operation, o.overall), ("no_eligible_equipment", "failed"))
        self.assertIn("storage_full_and_no_eligible_equipment", o.reasons)

    def test_nothing_eligible_is_never_success_even_with_a_clean_warning_check(self):
        o = evaluate(only(selected_before=0, total_before=10, storage_warning_after_launch=False, next_match_seen=True))
        self.assertNotEqual(o.overall, "success")


class StorageWarning(unittest.TestCase):
    def test_a_returning_warning_after_a_reconciled_smelt_fails(self):
        o = evaluate(obs(storage_warning_after_launch=True))
        self.assertEqual((o.operation, o.overall), ("smelted_reconciled", "failed"))
        self.assertIn("smelted_but_storage_still_full", o.reasons)

    def test_a_returning_warning_without_a_reconciled_smelt_fails(self):
        for kw in ({}, {"reward_item": None, "reward_overlay_seen": None, "reward_quantity": None}):
            o = evaluate(only(attempted=True, sequence_completed=True, storage_warning_after_launch=True, **kw))
            self.assertEqual(o.overall, "failed")
            self.assertIn("storage_still_full_smelt_not_reconciled", o.reasons)

    def test_a_warning_with_inconsistent_numbers_is_inconsistent_not_failed(self):
        self.assertEqual(evaluate(obs(storage_warning_after_launch=True, balance_after=1)).overall, "inconsistent")

    def test_only_a_confirmed_absence_counts(self):
        self.assertEqual(evaluate(obs(storage_warning_after_launch=False, next_match_seen=True)).overall, "success")
        for nm in (None, False):
            self.assertEqual(evaluate(obs(next_match_seen=nm)).overall, "unverified")


class ExhaustiveOracle(unittest.TestCase):
    """Overall success against an independently written oracle, over every combination of the evidence."""

    def test_success_is_exactly_the_fully_reconciled_confirmed_case(self):
        count = successes = 0
        for proj, bal, inv, content, storage in itertools.product(
                ("ok", "bad", "missing"), ("ok", "bad", "missing"), ("ok", "bad", "missing"), ("read", "generic", "none"),
                ("absent_confirmed", "absent_unconfirmed", "returned", "unchecked")):
            kw = dict(attempted=True, sequence_completed=True)
            if content != "none":
                kw["reward_overlay_seen"] = True
            if content == "read":
                kw.update(reward_item="URU SHARD", reward_quantity=100)
            if proj != "missing" and content == "read":
                kw["projected_proceeds"] = 100 if proj == "ok" else 90
            if bal != "missing" and content == "read":
                kw.update(balance_before=1000, balance_after=1100 if bal == "ok" else 1090)
            if inv != "missing":
                kw.update(selected_before=10, total_before=50, total_after=40 if inv == "ok" else 41, same_view=True)
            kw["storage_warning_after_launch"] = {"returned": True, "unchecked": None}.get(storage, False)
            kw["next_match_seen"] = True if storage == "absent_confirmed" else None
            got = evaluate(SmeltObservation(**kw)).overall
            applied_bad = [name for name, v, applies in (("proj", proj, content == "read"), ("bal", bal, content == "read"),
                                                         ("inv", inv, True)) if applies and v == "bad"]
            expect = ("success" if (proj, bal, inv, content, storage) == ("ok", "ok", "ok", "read", "absent_confirmed")
                      else "inconsistent" if applied_bad else None)
            if expect in ("success", "inconsistent"):
                self.assertEqual(got, expect, (proj, bal, inv, content, storage))
            else:
                self.assertIn(got, ("unverified", "failed"), (proj, bal, inv, content, storage))
            successes += got == "success"
            count += 1
        self.assertEqual(count, 3 * 3 * 3 * 3 * 4)
        self.assertEqual(successes, 1)


class OptionalPopupInThePostconditionModel(unittest.TestCase):
    """The screen-ordering model must not fail a smelt because no confirmation popup was seen (owner-confirmed: none appears
    for a selection without Legendary gear; the original author tied it to Legendary gear)."""

    GOOD = dict(stages={"rewards_acquired": True}, storage_warning_after_launch=False, next_match_seen=True,
                t_confirm=10., t_acquired=11., t_launch=20.)

    def test_the_popup_is_optional(self):
        self.assertEqual(OPTIONAL_STAGES, ("smelt_confirm_popup",))
        for value in (True, False, None):
            e = Evidence(**{**self.GOOD, "stages": {"rewards_acquired": True, "smelt_confirm_popup": value}})
            self.assertEqual(evaluate_postcondition(e).status, "success", value)

    def test_the_other_stages_are_still_required_when_absent(self):
        for stage in STAGES:
            if stage in OPTIONAL_STAGES or stage == "rewards_acquired":
                continue
            e = Evidence(**{**self.GOOD, "stages": {"rewards_acquired": True, stage: False}})
            self.assertEqual(evaluate_postcondition(e).status, "failed", stage)

    def test_a_positively_absent_rewards_screen_still_fails(self):
        e = Evidence(**{**self.GOOD, "stages": {"rewards_acquired": False}})
        self.assertEqual(evaluate_postcondition(e).status, "failed")


class Isolation(unittest.TestCase):
    def test_the_model_imports_only_dataclasses(self):
        tree = ast.parse((ROOT / "scripts" / "smelt_outcome.py").read_text(encoding="utf-8"))
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names.append(node.module)
        self.assertEqual(names, ["dataclasses"])

    def test_nothing_in_the_runtime_or_scripts_imports_it(self):
        for path in list((ROOT / "bloodhunt").glob("*.py")) + list((ROOT / "scripts").glob("*.py")):
            if path.name == "smelt_outcome.py":
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    imported = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    imported = [node.module or ""] + [(node.module or "") + "." + a.name for a in node.names]
                else:
                    continue
                for name in imported:
                    self.assertNotIn("smelt_outcome", name, path.name)

    def test_the_model_carries_no_input_recognition_or_navigation_words(self):
        code = [n for n in ast.walk(ast.parse((ROOT / "scripts" / "smelt_outcome.py").read_text(encoding="utf-8")))
                if isinstance(n, (ast.Name, ast.Attribute))]
        ids = {getattr(n, "id", getattr(n, "attr", "")) for n in code}
        for word in ("click", "press", "send_input", "SendInput", "cv2", "numpy", "mss", "retry", "navigate"):
            self.assertNotIn(word, ids)


if __name__ == "__main__":
    unittest.main()
