"""BUG-003 proposal: pending-tap disposition after a pause. Pure logic; nothing is wired in."""
import itertools
import unittest
from pathlib import Path

from scripts.pause_recovery import pending_reconciled
from scripts.pending_reconciliation import classify_pending_after_pause as classify

SPECS = {"activate": ("combat", {"active"}),
         "cancel": ("preparation", {"cooldown", "ready"})}


def call(**kw):
    base = dict(origin="pause", pending_phase="combat", expected={"active"}, phase="preparation",
                rune="cooldown", ability_state="clear", retired_this_match=0)
    return classify(**{**base, **kw})


class DispositionTests(unittest.TestCase):
    def test_phase_ended_during_pause_is_obsolete(self):
        for intent, (pending_phase, expected) in SPECS.items():
            other = "preparation" if pending_phase == "combat" else "combat"
            for rune in ("ready", "active", "cooldown"):
                with self.subTest(intent=intent, rune=rune):
                    d = call(pending_phase=pending_phase, expected=expected, phase=other, rune=rune)
                    self.assertEqual((d.status, d.reason), ("obsolete", "phase_ended_during_pause"))

    def test_same_phase_expected_state_reconciles(self):
        d = call(phase="combat", rune="active")
        self.assertEqual((d.status, d.reason), ("reconciled", "same_phase_expected_state"))

    def test_same_phase_unexpected_state_stays_a_stop(self):
        for rune in ("ready", "cooldown"):
            self.assertEqual(call(phase="combat", rune=rune).status, "unresolved")

    def test_each_precondition_is_required_for_retirement(self):
        self.assertEqual(call(origin="hud").reason, "origin_not_pause")
        self.assertEqual(call(origin="pause_stun").reason, "origin_not_pause")
        self.assertEqual(call(origin="stun").reason, "origin_not_pause")
        for state in ("blocked", "unknown", None):
            self.assertEqual(call(ability_state=state).reason, "ability_not_clear")
        self.assertEqual(call(retired_this_match=1).reason, "retirement_limit")
        for phase, rune in (("unknown", "unknown"), ("combat", "unknown"), ("final_summary", "ready")):
            self.assertEqual(call(phase=phase, rune=rune).reason, "unreliable_observation")


class ExhaustiveTests(unittest.TestCase):
    def test_same_phase_and_non_pause_origins_match_todays_rule_exactly(self):
        """Where the proposal adds nothing, it must equal pending_reconciled: reconciled or stop."""
        for (intent, (pending_phase, expected)), origin, phase, rune, ability, retired in itertools.product(
                SPECS.items(), ("pause", "hud", "stun", "pause_stun"),
                ("preparation", "combat", "unknown", "final_summary"),
                ("ready", "active", "cooldown", "unknown"),
                ("clear", "blocked", "unknown", None), (0, 1)):
            if origin == "pause" and phase != pending_phase and phase in ("preparation", "combat"):
                continue          # the one case the proposal changes
            d = classify(origin=origin, pending_phase=pending_phase, expected=expected, phase=phase,
                         rune=rune, ability_state=ability, retired_this_match=retired)
            today = pending_reconciled(phase, rune, pending_phase, expected)
            with self.subTest(intent=intent, origin=origin, phase=phase, rune=rune):
                self.assertEqual(d.status == "reconciled", today)
                self.assertIn(d.status, ("reconciled", "unresolved"))

    def test_obsolete_only_under_the_full_conjunction(self):
        count = obsolete = 0
        for (intent, (pending_phase, expected)), origin, phase, rune, ability, retired in itertools.product(
                SPECS.items(), ("pause", "hud", "stun", "pause_stun"),
                ("preparation", "combat", "unknown", "final_summary"),
                ("ready", "active", "cooldown", "unknown"),
                ("clear", "blocked", "unknown", None), (0, 1, 2)):
            d = classify(origin=origin, pending_phase=pending_phase, expected=expected, phase=phase,
                         rune=rune, ability_state=ability, retired_this_match=retired)
            expect = (origin == "pause" and phase in ("preparation", "combat") and phase != pending_phase
                      and rune in ("ready", "active", "cooldown") and ability == "clear" and retired == 0)
            with self.subTest(intent=intent, origin=origin, phase=phase, rune=rune, ability=ability, retired=retired):
                self.assertEqual(d.status == "obsolete", expect)
            count += 1
            obsolete += d.status == "obsolete"
        self.assertEqual(count, 2 * 4 * 4 * 4 * 4 * 3)
        self.assertEqual(obsolete, 2 * 3)    # 2 intents x 3 Rune states, pause origin, clear, none retired


class StaysUnwiredTests(unittest.TestCase):
    """Proposal only until approved. The runtime patch removes this test deliberately."""

    def test_runtime_does_not_import_the_proposal(self):
        root = Path(__file__).resolve().parents[1]
        for path in list((root / "bloodhunt").glob("*.py")) + list((root / "scripts").glob("*.py")):
            if path.name != "pending_reconciliation.py":
                self.assertNotIn("pending_reconciliation", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
