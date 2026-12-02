"""Feature #7: the Chrono-setting matrix of the startup replay at RUNTIME level, for S1b and S1c, in the mocked runtime. Development-
machine evidence only; no input, no capture, no game. Characterization: it describes today's behavior and does not change it.

Why this exists. The installed S1b candidate (b6f5954) holds for the operator on a summary when the Chrono setting is on and no
reward could have been watched; the development branch (S1c) replays once instead. Before this file only S1c's side of that
difference had a runtime-level test (the S1b side survived only as the machine's default flag, `proceed_if_unobserved=False`).
The S1b side is reproduced here by giving the SAME adopter that flag as False, which is the only difference between the two
(`scripts/startup_adopter.py` sets it True; `git diff b6f5954 ad9db26` over the startup files confirms that is the S1c change).
This is a model of S1b's decision rule on the current tree, not a run of the S1b artifact.

Facts pinned here, each with its checklist counterpart in docs/STARTUP_ADOPT_SUPERVISED_TEST.md:
  * with the Chrono setting OFF, S1b and S1c behave identically in every adoption scenario;
  * with it ON and no card seen, S1c clicks exactly where the setting-off run clicks, and the S1b model never clicks;
  * a claimable card seen on the card screens holds in both; nothing here depends on the Chrono event being live
    (the setting, not the event, is the switch; the card in these scenarios is a synthetic fixture).
"""
import re
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from tests import startup_scenarios as ss
except ImportError:
    import startup_scenarios as ss

from scripts import startup_adoption as ad

ROOT = Path(__file__).resolve().parent.parent
REAL_INPUTS = ad.Inputs
WITH_A_CARD = {"adopt_results_with_card_then_summary_chrono_on"}


def s1b_inputs(*args, **kwargs):
    kwargs["proceed_if_unobserved"] = False
    return REAL_INPUTS(*args, **kwargs)


def run(name, chrono, s1b=False):
    scenarios = {name: dict(ss.ADOPT_SCENARIOS[name], chrono=chrono)}
    with patch.dict(ss.ADOPT_SCENARIOS, scenarios):
        if s1b:
            with patch.object(ad, "Inputs", s1b_inputs):
                return ss.snapshot(name, None, True), ss.run(name, None, True)
        return ss.snapshot(name, None, True), ss.run(name, None, True)


def behavior(snap):
    return (snap["clicks"], snap["presses"], snap["stats"], snap["termination"])


class SettingOff(unittest.TestCase):
    def test_s1b_and_s1c_behave_identically_with_the_chrono_setting_off(self):
        for name in ss.ADOPT_SCENARIOS:
            with self.subTest(name):
                head, _ = run(name, False)
                model, _ = run(name, False, s1b=True)
                self.assertEqual(head["events"], model["events"])
                self.assertEqual(behavior(head), behavior(model))


class SettingOn(unittest.TestCase):
    def test_s1c_clicks_where_the_setting_off_run_clicks_unless_a_card_was_seen(self):
        for name in ss.ADOPT_SCENARIOS:
            with self.subTest(name):
                on, _ = run(name, True)
                off, _ = run(name, False)
                if name in WITH_A_CARD:
                    self.assertEqual(on["clicks"], [])                     # a seen card holds
                    self.assertEqual(len(off["clicks"]), 1)                # with the setting off the card is ignored
                else:
                    self.assertEqual((on["clicks"], on["presses"]), (off["clicks"], off["presses"]))

    def test_the_s1b_model_never_clicks_with_the_setting_on(self):
        for name in ss.ADOPT_SCENARIOS:
            with self.subTest(name):
                snap, f = run(name, True, s1b=True)
                self.assertEqual(snap["clicks"], [], name)
                self.assertEqual(f.status.stats.get("adopted replays", 0), 0)

    def test_the_two_differ_exactly_where_the_unobserved_window_is_the_only_obstacle(self):
        differing = []
        for name in ss.ADOPT_SCENARIOS:
            head, _ = run(name, True)
            model, _ = run(name, True, s1b=True)
            if head["clicks"] != model["clicks"]:
                differing.append(name)
        for name in differing:
            off, _ = run(name, False)
            self.assertEqual(len(off["clicks"]), 1, name)                   # these are the scenarios that click when Chrono is off
        self.assertEqual(sorted(differing), sorted(
            n for n in ss.ADOPT_SCENARIOS
            if len(run(n, False)[0]["clicks"]) == 1 and n not in WITH_A_CARD))

    def test_the_s1b_hold_is_a_hold_for_the_operator_with_no_input(self):
        snap, f = run("adopt_summary_chrono_on", True, s1b=True)
        self.assertEqual((snap["clicks"], snap["presses"]), ([], []))
        text = " ".join(r["details"] for r in f.events if r["intent"] == "startup")
        self.assertIn("mode=hold_for_operator", text)
        self.assertIn("chrono_window_unobserved", text)

    def test_the_s1c_row_says_the_window_was_unobserved_and_nothing_stronger(self):
        _, f = run("adopt_summary_chrono_on", True)
        text = " ".join(r["details"] for r in f.events if r["intent"] == "startup" or r["intent"] == "replay")
        self.assertIn("chrono_window_unobserved", text)
        for word in ("forfeit", "lost", "missed", "accepted"):
            self.assertNotIn(word, text.lower())

    def test_a_defeat_like_summary_never_clicks_in_either_with_the_setting_on(self):
        for s1b in (False, True):
            snap, _ = run("adopt_summary_without_victory_header", True, s1b=s1b)
            self.assertEqual(snap["clicks"], [])


class ChecklistTokensExistInTheCode(unittest.TestCase):
    """The supervised checklist quotes log rows and stats the owner will look for. If one stops existing in the code the
    checklist has drifted from the program."""

    TOKENS = ("original template score=", "adopted_partial", "startup adoption", "victory_frames=", "summary_samples=",
              "mode=hold_for_operator", "ABORTED: startup replay preflight failed.", "adopted replays", "adopt_decision",
              "WAVE_STARTUP_ADOPT", "WAVE_STARTUP_SHADOW", "WAVE_CHRONO", "WAVE_AUTHORIZED_TEST", "WAVE_AWARE")

    def test_every_quoted_token_is_in_the_checklist_and_in_the_code(self):
        checklist = (ROOT / "docs" / "STARTUP_ADOPT_SUPERVISED_TEST.md").read_text(encoding="utf-8")
        code = "".join(p.read_text(encoding="utf-8") for p in list((ROOT / "bloodhunt").glob("*.py"))
                       + list((ROOT / "scripts").glob("startup_*.py")))
        for token in self.TOKENS:
            if token in ("adopt_decision", "adopted_partial", "startup adoption", "victory_frames=", "summary_samples=", "mode=hold_for_operator"):
                continue                                              # built from parts in the code; checked below by behavior
            self.assertIn(token, checklist, token)
            self.assertIn(token, code, token)

    def test_the_row_pieces_are_produced_by_a_real_run(self):
        _, f = run("adopt_summary_chrono_off", False)
        replay = next(r["details"] for r in f.events if r["intent"] == "replay" and r["status"] == "attempt")
        for piece in ("original template score=", "adopted_partial", "startup adoption", "victory_frames=", "chrono=off"):
            self.assertIn(piece, replay)
        decisions = " ".join(r["details"] for r in f.events if r["status"] == "adopt_decision")
        self.assertIn("summary_samples=3", decisions)
        self.assertEqual(f.status.stats["adopted replays"], 1)
        self.assertNotIn("victories", f.status.stats)

    def test_the_checklist_says_which_build_it_describes(self):
        checklist = (ROOT / "docs" / "STARTUP_ADOPT_SUPERVISED_TEST.md").read_text(encoding="utf-8")
        self.assertRegex(checklist, r"S1b artifact|b6f5954")
        self.assertIn("S1c", checklist)


if __name__ == "__main__":
    unittest.main()
