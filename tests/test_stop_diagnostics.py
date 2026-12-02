"""BUG-003 option B and BUG-005: diagnostic text for the pause/resume stops and the closeout timeout.

Two things are proved here. (1) Equivalence: over 21 mocked-runtime scenarios the inputs, clicks, every action and sample
row, every counter and every timestamp are identical to the runtime BEFORE the change (golden file taken from that
runtime); only the text after the legacy stop phrase may differ. (2) Content: the new text carries the observations the
PM asked for (pause duration, pending state, resumed screen and state; observed screen, victory verification and marker
observations) and nothing else. Mocked integration testing on the development machine; not Windows acceptance.
"""
import ast
import json
import re
import unittest
from pathlib import Path
from unittest import mock

try:
    from tests import diag_scenarios as ds
except ImportError:
    import diag_scenarios as ds

from scripts import stop_diagnostics as sd

GOLDEN = json.loads((Path(__file__).parent / "golden_diag_equivalence.json").read_text(encoding="utf-8"))
ROOT = Path(__file__).resolve().parent.parent


def run(name, **override):
    kw = dict(ds.SCENARIOS[name])
    frames = kw.pop("frames")
    kw.update(override)
    return ds.RuntimeFixture(frames, trace=False, **kw).run()


def fields(text):
    inner = text.split(" [", 1)[1].rstrip("]")
    return dict(part.split("=", 1) for part in inner.split("; "))


def stop_row(f):
    return next(r["details"] for r in reversed(f.events) if r["status"] == "terminated")


class Equivalence(unittest.TestCase):
    def test_golden_covers_every_scenario_and_every_stop_family(self):
        self.assertEqual(set(GOLDEN), set(ds.SCENARIOS))
        self.assertGreaterEqual(len(GOLDEN), 21)
        stops = {g["termination"] for g in GOLDEN.values()}
        for phrase in (sd.LEGACY_PRE_PAUSE, sd.LEGACY_RESUME_NOT_VERIFIED, sd.LEGACY_CLOSEOUT_TIMEOUT,
                       "STOPPED: bounded SPACE advancement limit.", "ABORTED: operator stop."):
            self.assertIn(phrase, stops)

    def test_every_scenario_is_identical_to_the_pre_change_runtime(self):
        """Inputs, clicks, every row, counters, routine calls, pauses and timestamps: only text after the legacy phrase."""
        for name in ds.SCENARIOS:
            with self.subTest(scenario=name):
                self.assertEqual(ds.snapshot(name), GOLDEN[name])

    def test_the_timeout_is_still_exactly_ninety_seconds(self):
        f = run("closeout_recorded_signature")
        start = float(next(r for r in f.events if r["status"] == "input_disabled")["seconds"])
        stop = float(next(r for r in f.events if r["status"] == "terminated")["seconds"])
        self.assertGreaterEqual(stop - start, 90.0)
        self.assertLess(stop - start, 91.0)

    def test_a_failing_text_builder_leaves_the_decision_and_inputs_unchanged(self):
        """Fault injection: if the description cannot be built, the exact legacy phrase is used and nothing else moves."""
        for name in ("pause_owner_next_phase", "pause_resume_never_verifies", "closeout_recorded_signature"):
            with self.subTest(scenario=name):
                with mock.patch.object(sd, "pause_text", side_effect=RuntimeError("boom")), \
                        mock.patch.object(sd, "closeout_text", side_effect=RuntimeError("boom")):
                    snap = ds.snapshot(name)
                    self.assertEqual(snap, GOLDEN[name])
                    f = run(name)
                    self.assertEqual(f.termination(), GOLDEN[name]["termination"])      # exactly the legacy phrase


class PauseText(unittest.TestCase):
    def test_owner_log_resumed_in_the_next_phase(self):
        f = run("pause_owner_next_phase")
        d = fields(f.termination())
        self.assertTrue(f.termination().startswith(sd.LEGACY_PRE_PAUSE + " ["))
        self.assertEqual((d["origin"], d["pause"], d["pending"], d["expect"], d["before"]),
                         ("pause", "18.50s", "cancel@preparation", "cooldown|ready", "active"))
        self.assertEqual((d["now"], d["ability"], d["gate"]), ("combat/ready", "clear", "phase_differs"))

    def test_resumed_in_the_same_phase_with_the_rune_still_active(self):
        d = fields(run("pause_owner_same_active").termination())
        self.assertEqual((d["now"], d["gate"]), ("preparation/active", "rune_unexpected"))

    def test_a_pending_activation_after_a_short_pause(self):
        d = fields(run("pause_activation_unexpected").termination())
        self.assertAlmostEqual(float(d["pause"].rstrip("s")), 3.0, delta=0.15)     # measured at the runtime's 0.1 s poll
        self.assertEqual((d["pending"], d["gate"]), ("activate@combat", "phase_differs"))

    def test_the_unacknowledged_row_carries_the_same_description(self):
        f = run("pause_owner_next_phase")
        rows = [r["details"] for r in f.events if r["status"] == "unacknowledged"]
        self.assertEqual(rows, [f.termination()])

    def test_a_resume_that_never_verifies_says_the_rule_did_not_run(self):
        f = run("pause_resume_never_verifies")
        d = fields(f.termination())
        self.assertTrue(f.termination().startswith(sd.LEGACY_RESUME_NOT_VERIFIED + " ["))
        self.assertEqual((d["gate"], d["now"], d["ability"]), ("not_evaluated", "unknown/unknown", "unknown"))
        self.assertGreaterEqual(float(d["waited"].rstrip("s")), 30.0)
        self.assertEqual(d["pause"], "2.00s")

    def test_no_tap_pending_is_reported_as_none(self):
        text = sd.pause_text(sd.LEGACY_RESUME_NOT_VERIFIED, origin="pause", pause_seconds=None, waited=30.0, pending=None,
                             tap_age=None, resumed_screen="unknown", resumed_rune="unknown", ability_state=None,
                             gate_evaluated=False)
        d = fields(text)
        self.assertEqual((d["pause"], d["pending"], d["tap_age"], d["ability"], d["gate"]),
                         ("none", "none", "none", "none", "not_applicable"))

    def test_the_gate_restates_the_existing_rule(self):
        cases = [(("preparation", "cooldown", "preparation", ("cooldown", "ready")), "matches"),
                 (("preparation", "active", "preparation", ("cooldown", "ready")), "rune_unexpected"),
                 (("combat", "ready", "preparation", ("cooldown", "ready")), "phase_differs"),
                 (("preparation", "ready", None, ()), "not_applicable")]
        for (screen, rune, phase, expected), want in cases:
            self.assertEqual(sd.gate_reading(resumed_screen=screen, resumed_rune=rune, pending_phase=phase, expected=expected), want)

    def test_hud_recovery_text_is_untouched(self):
        # the HUD-origin recovery stop keeps its exact text (no new fields were added to it)
        source = (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")
        self.assertIn('outcome = "STOPPED: HUD recovery not verified within 30 seconds."', source)


class CloseoutText(unittest.TestCase):
    def fields_of(self, name):
        f = run(name)
        self.assertTrue(stop_row(f).startswith(sd.LEGACY_CLOSEOUT_TIMEOUT + " ["), name)
        return fields(stop_row(f))

    def test_recorded_signature_skip_visible_and_no_victory(self):
        d = self.fields_of("closeout_recorded_signature")
        self.assertEqual(d["closeout"], "90.00s")
        self.assertEqual((d["victory"], d["summary"]), ("not_verified/0", "not_verified/0"))
        self.assertEqual((d["skip_button"], d["replay_button"], d["space"]), ("seen/ever", "not_seen/never", "0"))
        self.assertEqual((d["screen"], d["markers"], d["chrono"]), ("unknown", "none", "not_latched"))

    def test_a_victory_without_a_summary(self):
        d = self.fields_of("closeout_victory_no_summary")
        self.assertTrue(d["victory"].startswith("verified/"))
        self.assertEqual(d["summary"], "not_verified/0")
        self.assertIn("victory_banner", d["screens"])
        self.assertIn("victory_header", d["markers_seen"])

    def test_a_verified_summary_whose_replay_button_is_not_recognized(self):
        d = self.fields_of("closeout_summary_no_button")
        self.assertTrue(d["victory"].startswith("verified/"))
        self.assertTrue(d["summary"].startswith("verified/"))
        self.assertEqual(d["replay_button"], "not_seen/never")
        self.assertEqual((d["screen"], d["markers"]), ("final_summary", "victory_header|summary"))

    def test_a_summary_without_the_victory_header_shows_the_missing_marker(self):
        d = self.fields_of("closeout_no_header_with_button")
        self.assertEqual(d["victory"], "not_verified/0")
        self.assertEqual(d["markers"], "summary")
        self.assertNotIn("victory_header", d["markers_seen"])
        self.assertEqual(d["replay_button"], "seen/ever")          # the button was there; the victory never verified

    def test_a_closeout_that_pauses_restarts_the_clock_but_names_the_time_since_the_restart(self):
        d = fields(sd.closeout_text(sd.LEGACY_CLOSEOUT_TIMEOUT, closeout_seconds=90.0, screen="x", reason="r", phase="p",
                                    markers=(), victory_verified=False, victory_streak=0, summary_verified=False,
                                    summary_streak=0, replay_last=False, replay_ever=False, skip_last=False,
                                    skip_ever=False, space_presses=0, screens=[], markers_seen=[], chrono_latched=False))
        self.assertEqual(d["closeout"], "90.00s")

    def test_other_closeout_stops_are_unchanged(self):
        for name, phrase in (("closeout_space_limit", "STOPPED: bounded SPACE advancement limit."),
                             ("closeout_gameplay_returns", "STOPPED: gameplay returned after Rune input was disabled."),
                             ("closeout_unexpected_next_match", "STOPPED: unexpected next-match screen before replay."),
                             ("closeout_storage_persists",
                              "STOPPED: storage warning after launch, repeat routine, or smelting disabled.")):
            with self.subTest(scenario=name):
                self.assertEqual(run(name).termination(), phrase)           # exact text, no suffix


class TextShape(unittest.TestCase):
    def test_no_field_text_contains_a_comma_so_the_csv_is_not_requoted(self):
        for name in ("pause_owner_next_phase", "pause_resume_never_verifies", "closeout_recorded_signature",
                     "closeout_no_header_with_button"):
            text = run(name).termination()
            self.assertNotIn(",", text.split(" [", 1)[1], name)

    def test_values_are_cleaned_of_delimiters_and_lists_are_capped(self):
        self.assertEqual(sd.clean("a,b;c[d]e\nf"), "a_b_c_d_e_f")
        self.assertEqual(sd.clean(None), "none")
        self.assertEqual(sd.clean("  "), "none")
        self.assertEqual(sd.listing([]), "none")
        self.assertEqual(sd.listing(["a", "b", "a"]), "a|b")
        many = sd.listing([f"m{i}" for i in range(12)])
        self.assertTrue(many.endswith("+4"))
        self.assertEqual(many.count("|"), sd.CAP - 1)

    def test_safe_text_falls_back_to_the_legacy_phrase(self):
        def boom(legacy, **kw):
            raise ValueError("x")
        self.assertEqual(sd.safe_text(boom, "LEGACY", a=1), "LEGACY")
        self.assertEqual(sd.safe_text(lambda legacy, **kw: legacy + " [ok]", "LEGACY"), "LEGACY [ok]")


class Isolation(unittest.TestCase):
    def test_the_module_imports_nothing(self):
        tree = ast.parse((ROOT / "scripts" / "stop_diagnostics.py").read_text(encoding="utf-8"))
        imported = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
        self.assertEqual(imported, [])

    def test_the_stop_decisions_and_limits_are_still_in_the_runtime_source(self):
        source = (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"tick - closeout_since >= 90:", source)), 1)
        self.assertEqual(len(re.findall(r"tick - recovery_since >= 30:", source)), 1)
        self.assertIn("elif pending_reconciled(row.screen, row.visible_rune, phase, expected):", source)

    def test_the_bug003_proposal_is_still_not_wired(self):
        source = (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")
        self.assertNotIn("pending_reconciliation", source)
        self.assertNotIn("classify_pending_after_pause", source)


if __name__ == "__main__":
    unittest.main()
