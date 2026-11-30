"""BUG-004 smelt postcondition model tests. Pure logic; no input, no game, no runtime wiring."""
import itertools
import unittest
from pathlib import Path

from scripts.storage_postcondition import Evidence, Verdict, evaluate, STAGES

GOOD = dict(stages={"rewards_acquired": True}, storage_warning_after_launch=False,
            next_match_seen=True, t_confirm=10., t_acquired=11., t_launch=20.)


def ev(**kw):
    return Evidence(**{**GOOD, **kw})


class VerdictTests(unittest.TestCase):
    def test_completed_input_alone_is_never_success(self):
        for completed in (True, False):
            v = evaluate(Evidence(input_completed=completed))
            self.assertEqual((v.status, v.reason), ("unverified", "input_completed_is_not_outcome"))

    def test_input_completed_never_changes_a_verdict(self):
        for kw in ({}, {"next_match_seen": None}, {"storage_warning_after_launch": True},
                   {"stages": {"forge_open": False}}):
            self.assertEqual(evaluate(ev(input_completed=True, **kw)),
                             evaluate(ev(input_completed=False, **kw)))

    def test_success_needs_outcome_evidence(self):
        self.assertEqual(evaluate(ev(input_completed=False)).status, "success")

    def test_warning_back_after_smelt_confirmed(self):
        v = evaluate(ev(storage_warning_after_launch=True))
        self.assertEqual((v.status, v.reason), ("failed", "smelted_but_storage_still_full"))

    def test_warning_back_without_smelt_evidence_localizes_to_rewards(self):
        for stages in ({}, {"rewards_acquired": None}):
            v = evaluate(ev(storage_warning_after_launch=True, stages=stages))
            self.assertEqual((v.status, v.reason, v.failed_stage),
                             ("failed", "smelt_not_confirmed_and_storage_still_full", "rewards_acquired"))

    def test_warning_back_reports_first_positively_absent_stage(self):
        v = evaluate(ev(storage_warning_after_launch=True,
                        stages={"filter_applied": False, "smelt_confirm_popup": False}))
        self.assertEqual(v.failed_stage, "filter_applied")

    def test_stage_positively_absent_fails_even_if_warning_not_seen(self):
        v = evaluate(ev(stages={"rewards_acquired": True, "forge_list_cleared": False}))
        self.assertEqual((v.status, v.reason, v.failed_stage),
                         ("failed", "required_screen_absent", "forge_list_cleared"))

    def test_missing_evidence_is_unverified_not_success(self):
        for field, value in (("next_match_seen", None), ("next_match_seen", False),
                             ("storage_warning_after_launch", None), ("stages", {}),
                             ("t_acquired", None), ("t_launch", None)):
            with self.subTest(field=field, value=value):
                self.assertEqual(evaluate(ev(**{field: value})).status, "unverified")

    def test_rewards_after_launch_is_not_ordered(self):
        self.assertEqual(evaluate(ev(t_acquired=25.)).status, "unverified")
        self.assertEqual(evaluate(ev(t_acquired=5.)).status, "unverified")

    def test_every_unlisted_stage_is_diagnostic_only_when_unassessable(self):
        self.assertEqual(evaluate(ev(stages={"rewards_acquired": True,
                                             **{s: None for s in STAGES if s != "rewards_acquired"}})).status,
                         "success")


class ExhaustiveOracleTests(unittest.TestCase):
    """Every combination of the tri-state evidence against an independently written oracle."""

    @staticmethod
    def oracle(acquired, warning, next_seen, order, other_absent):
        if warning is True:
            return "failed"
        if acquired is False or other_absent:
            return "failed"
        if acquired is True and warning is False and next_seen is True and order == "ok":
            return "success"
        return "unverified"

    def test_all_combinations(self):
        tri = (True, False, None)
        count = 0
        for acquired, warning, next_seen, order, other_absent in itertools.product(
                tri, tri, tri, ("ok", "bad", "missing"), (False, True)):
            times = {"ok": (10., 11., 20.), "bad": (10., 30., 20.), "missing": (10., None, 20.)}[order]
            stages = {"rewards_acquired": acquired}
            if other_absent:
                stages["forge_open"] = False
            e = Evidence(stages=stages, storage_warning_after_launch=warning, next_match_seen=next_seen,
                         t_confirm=times[0], t_acquired=times[1], t_launch=times[2])
            with self.subTest(acquired=acquired, warning=warning, next_seen=next_seen,
                              order=order, other_absent=other_absent):
                self.assertEqual(evaluate(e).status, self.oracle(acquired, warning, next_seen, order, other_absent))
            count += 1
        self.assertEqual(count, 3 * 3 * 3 * 3 * 2)

    def test_success_is_rare_and_exact(self):
        tri = (True, False, None)
        successes = 0
        for acquired, warning, next_seen in itertools.product(tri, tri, tri):
            e = ev(stages={"rewards_acquired": acquired}, storage_warning_after_launch=warning,
                   next_match_seen=next_seen)
            successes += evaluate(e).status == "success"
        self.assertEqual(successes, 1)


class StaysUnwiredTests(unittest.TestCase):
    """Design artifact only until a behavior change is separately approved.
    Delete this test deliberately when integrating."""

    def test_runtime_does_not_import_the_model(self):
        root = Path(__file__).resolve().parents[1]
        for path in list((root / "bloodhunt").glob("*.py")) + list((root / "scripts").glob("*.py")):
            if path.name == "storage_postcondition.py":
                continue
            self.assertNotIn("storage_postcondition", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
