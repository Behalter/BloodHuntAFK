"""BUG-003 proposal (revision 2): pending-tap disposition after a pause. Pure logic; not wired in."""
import itertools
import unittest
from pathlib import Path

from scripts.pause_recovery import pending_reconciled
from scripts.pending_reconciliation import (PHASE_MIN_SECONDS, classify_pending_after_pause as classify)

SPECS = {"activate": ("combat", {"active"}),
         "cancel": ("preparation", {"cooldown", "ready"})}
SHORT, LONG = 5., 40.


def call(**kw):
    base = dict(origin="pause", pending_phase="combat", expected={"active"}, phase="preparation",
                rune="cooldown", ability_state="clear", retired_this_match=0, pause_seconds=SHORT)
    return classify(**{**base, **kw})


class DispositionTests(unittest.TestCase):
    def test_phase_ended_during_pause_is_obsolete(self):
        for intent, (pending_phase, expected) in SPECS.items():
            other = "preparation" if pending_phase == "combat" else "combat"
            for rune in ("ready", "active", "cooldown"):
                for pause in (SHORT, LONG, None):
                    with self.subTest(intent=intent, rune=rune, pause=pause):
                        d = call(pending_phase=pending_phase, expected=expected, phase=other,
                                 rune=rune, pause_seconds=pause)
                        self.assertEqual((d.status, d.reason), ("obsolete", "phase_ended_during_pause"))

    def test_short_pause_same_phase_follows_todays_rule(self):
        self.assertEqual(call(phase="combat", rune="active").status, "reconciled")
        for rune in ("ready", "cooldown"):
            self.assertEqual(call(phase="combat", rune=rune).status, "unresolved")

    def test_long_pause_same_phase_cannot_reconcile(self):
        """The same phase after a long pause may be a different wave: never acknowledge it."""
        for pause in (PHASE_MIN_SECONDS, LONG, 600., None):
            for rune in ("ready", "active", "cooldown"):
                with self.subTest(pause=pause, rune=rune):
                    d = call(phase="combat", rune=rune, pause_seconds=pause)
                    self.assertEqual((d.status, d.reason), ("obsolete", "wave_unidentifiable_after_long_pause"))

    def test_boundary_of_the_long_pause_rule(self):
        self.assertEqual(call(phase="combat", rune="active", pause_seconds=PHASE_MIN_SECONDS - .001).status,
                         "reconciled")
        self.assertEqual(call(phase="combat", rune="active", pause_seconds=PHASE_MIN_SECONDS).status, "obsolete")

    def test_each_precondition_is_required_for_retirement(self):
        for origin in ("hud", "pause_stun", "stun"):
            self.assertEqual(call(origin=origin).reason, "origin_not_pause")
        for state in ("blocked", "unknown", None):
            self.assertEqual(call(ability_state=state).reason, "ability_not_clear")
            self.assertEqual(call(ability_state=state, phase="combat", pause_seconds=LONG).reason,
                             "ability_not_clear")
        self.assertEqual(call(retired_this_match=1).reason, "retirement_limit")
        for phase, rune in (("unknown", "unknown"), ("combat", "unknown"), ("final_summary", "ready")):
            self.assertEqual(call(phase=phase, rune=rune).reason, "unreliable_observation")

    def test_phase_min_is_below_the_shortest_observed_preparation(self):
        self.assertLessEqual(PHASE_MIN_SECONDS, 14.5)


class ExhaustiveTests(unittest.TestCase):
    ORIGINS = ("pause", "hud", "stun", "pause_stun")
    PHASES = ("preparation", "combat", "unknown", "final_summary")
    RUNES = ("ready", "active", "cooldown", "unknown")
    ABILITY = ("clear", "blocked", "unknown", None)

    def test_unchanged_cases_match_todays_rule_exactly(self):
        """Non-pause origins, and short pauses in the same phase: reconciled or stop, as today."""
        n = 0
        for (intent, (pphase, expected)), origin, phase, rune, ability, retired, pause in itertools.product(
                SPECS.items(), self.ORIGINS, self.PHASES, self.RUNES, self.ABILITY, (0, 1), (SHORT, LONG, None)):
            plain_pause_change = origin == "pause" and phase in ("preparation", "combat") and (
                phase != pphase or pause in (LONG, None))
            if plain_pause_change:
                continue
            d = classify(origin=origin, pending_phase=pphase, expected=expected, phase=phase, rune=rune,
                         ability_state=ability, retired_this_match=retired, pause_seconds=pause)
            with self.subTest(intent=intent, origin=origin, phase=phase, rune=rune, pause=pause):
                self.assertEqual(d.status == "reconciled", pending_reconciled(phase, rune, pphase, expected))
                self.assertIn(d.status, ("reconciled", "unresolved"))
            n += 1
        self.assertGreater(n, 500)

    def test_retirement_only_under_the_full_conjunction(self):
        total = retired_count = 0
        for (intent, (pphase, expected)), origin, phase, rune, ability, retired, pause in itertools.product(
                SPECS.items(), self.ORIGINS, self.PHASES, self.RUNES, self.ABILITY, (0, 1, 2), (SHORT, LONG, None)):
            d = classify(origin=origin, pending_phase=pphase, expected=expected, phase=phase, rune=rune,
                         ability_state=ability, retired_this_match=retired, pause_seconds=pause)
            gameplay = phase in ("preparation", "combat") and rune in ("ready", "active", "cooldown")
            identity_lost = phase != pphase or pause in (LONG, None)
            expect = (origin == "pause" and gameplay and identity_lost and ability == "clear" and retired == 0)
            with self.subTest(intent=intent, origin=origin, phase=phase, rune=rune, ability=ability,
                              retired=retired, pause=pause):
                self.assertEqual(d.status == "obsolete", expect)
            total += 1
            retired_count += d.status == "obsolete"
        self.assertEqual(total, 2 * 4 * 4 * 4 * 4 * 3 * 3)
        # pause origin, clear ability, none retired, gameplay observation, identity lost:
        #   phase differs: 2 intents x 1 other phase x 3 runes x 3 pauses
        #   same phase with a long pause: 2 intents x 3 runes x 2 pauses (long, unknown)
        self.assertEqual(retired_count, 2 * 3 * 3 + 2 * 3 * 2)

    def test_an_expected_state_is_never_acknowledged_after_a_long_pause(self):
        for (intent, (pphase, expected)), rune in itertools.product(SPECS.items(), ("ready", "active", "cooldown")):
            for pause in (LONG, None):
                d = classify(origin="pause", pending_phase=pphase, expected=expected, phase=pphase, rune=rune,
                             ability_state="clear", retired_this_match=0, pause_seconds=pause)
                self.assertNotEqual(d.status, "reconciled")


class StaysUnwiredTests(unittest.TestCase):
    """Proposal only until approved. The runtime patch removes this test deliberately."""

    def test_runtime_does_not_import_the_proposal(self):
        root = Path(__file__).resolve().parents[1]
        for path in list((root / "bloodhunt").glob("*.py")) + list((root / "scripts").glob("*.py")):
            if path.name != "pending_reconciliation.py":
                self.assertNotIn("pending_reconciliation", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
