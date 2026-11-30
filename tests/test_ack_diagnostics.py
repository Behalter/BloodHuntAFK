"""P0 (RC3 finding A): diagnostic-only improvement to Rune-acknowledgement aborts.

Proves that no decision, input, counter or timing changed (golden snapshot taken from the runtime BEFORE the
change), that each abort cause is now named with its context, and that the new text is compatible with
consumers that match the legacy phrase. Mocked integration testing; not Windows acceptance.
"""
import csv
import io
import json
import unittest
from pathlib import Path

try:
    from tests import ack_scenarios as sc
except ImportError:
    import ack_scenarios as sc

from scripts import ack_diagnostics as ad

GOLDEN = json.loads((Path(__file__).parent / "golden_ack_equivalence.json").read_text(encoding="utf-8"))


def run(name):
    kw = dict(sc.SCENARIOS[name])
    return sc.RuntimeFixture(kw.pop("frames"), trace=False, **kw).run()


def fields(text):
    """Parse the bracketed key=value suffix into a dict."""
    inner = text.split(" [", 1)[1].rstrip("]")
    return dict(part.split("=", 1) for part in inner.split("; "))


class EquivalenceTests(unittest.TestCase):
    def test_golden_covers_the_scenarios_and_every_abort_family(self):
        self.assertEqual(set(GOLDEN), set(sc.SCENARIOS))
        self.assertGreaterEqual(len(GOLDEN), 26)
        terminations = {g["termination"] for g in GOLDEN.values()}
        for needed in (ad.LEGACY_ABORT, ad.LEGACY_CONTRADICTORY):
            self.assertIn(needed, terminations)

    def test_every_scenario_is_identical_to_the_pre_change_runtime(self):
        """Inputs, clicks, every action/sample row, counters and timings: only text after the legacy phrase may differ."""
        for name in sc.SCENARIOS:
            with self.subTest(scenario=name):
                self.assertEqual(sc.snapshot(name), GOLDEN[name])

    def test_the_decision_is_unchanged_for_every_cause_combination(self):
        for expired in (False, True):
            for overlay in (False, True):
                for changed in (False, True):
                    causes = ad.abort_causes(expired=expired, overlay=overlay, phase_changed=changed)
                    self.assertEqual(bool(causes), expired or overlay or changed)


class CauseTextTests(unittest.TestCase):
    def test_the_reported_rc3_timeline_is_fully_described(self):
        f = run("ack_overlay_after_one")
        text = f.termination()
        self.assertTrue(text.startswith(ad.LEGACY_ABORT + " ["))
        d = fields(text)
        self.assertEqual((d["cause"], d["intent"], d["streak"]), ("overlay", "cancel", "1/2"))
        self.assertEqual((d["now"], d["prev"], d["before"], d["expect"], d["phase"]),
                         ("blessing_shop/unknown", "preparation/cooldown", "active", "cooldown|ready", "preparation"))
        self.assertGreater(float(d["age"].rstrip("s")), 0)

    def test_the_unacknowledged_row_carries_the_same_description(self):
        f = run("ack_overlay_after_one")
        row = [r for r in f.events if r["status"] == "unacknowledged"][-1]
        self.assertEqual(row["details"], f.termination())

    def test_each_cause_is_distinct(self):
        expected = {"ack_overlay_after_one": "overlay", "ack_overlay_before_any": "overlay",
                    "ack_deadline": "deadline", "ack_phase_change": "phase_change"}
        for name, cause in expected.items():
            with self.subTest(scenario=name):
                self.assertEqual(fields(run(name).termination())["cause"], cause)

    def test_streak_zero_when_the_overlay_comes_first(self):
        self.assertEqual(fields(run("ack_overlay_before_any").termination())["streak"], "0/2")

    def test_contradictory_state_is_described_without_a_cause_field(self):
        text = run("ack_contradictory").termination()
        self.assertTrue(text.startswith(ad.LEGACY_CONTRADICTORY + " ["))
        d = fields(text)
        self.assertNotIn("cause", d)
        self.assertEqual((d["intent"], d["before"], d["now"]), ("activate", "ready", "combat/cooldown"))

    def test_an_activation_aborted_by_the_overlay_names_the_activation(self):
        d = fields(run("ack_overlay_activation").termination())
        self.assertEqual((d["cause"], d["intent"], d["phase"], d["expect"]), ("overlay", "activate", "combat", "active"))

    def test_no_new_text_when_nothing_aborts(self):
        for name in ("ack_normal_activate", "ack_normal_cancel", "ack_overlay_after_ack", "ack_overlay_nothing_pending"):
            with self.subTest(scenario=name):
                self.assertNotIn(" [", run(name).termination())


class CompatibilityTests(unittest.TestCase):
    ALL = (ad.LEGACY_ABORT, ad.LEGACY_CONTRADICTORY, ad.LEGACY_NEW_PROPOSAL)

    def test_legacy_phrases_are_unchanged_byte_for_byte(self):
        self.assertEqual(ad.LEGACY_ABORT, "ABORTED: acknowledgement timeout or phase/overlay change.")
        self.assertEqual(ad.LEGACY_CONTRADICTORY, "ABORTED: contradictory Rune acknowledgement.")
        self.assertEqual(ad.LEGACY_NEW_PROPOSAL, "ABORTED: new proposal while acknowledgement pending.")

    def test_prefix_and_substring_consumers_still_match(self):
        text = run("ack_overlay_after_one").termination()
        self.assertTrue(text.startswith("ABORTED: acknowledgement timeout"))
        self.assertIn("phase/overlay change", text)
        self.assertTrue(text.startswith("ABORTED:"))

    def test_csv_schema_and_quoting_are_unchanged(self):
        f = run("ack_overlay_after_one")
        self.assertNotIn(",", f.termination())                       # no re-quoting of the details column
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(("seconds", "match", "intent", "status", "details"))
        writer.writerow(("1.000", 1, "cancel", "unacknowledged", f.termination()))
        rows = list(csv.reader(io.StringIO(buffer.getvalue())))
        self.assertEqual(len(rows[1]), 5)                            # still five columns
        self.assertEqual(rows[1][4], f.termination())

    def test_message_stays_single_line_and_ascii(self):
        text = run("ack_overlay_after_one").termination()
        self.assertTrue(text.isascii())
        self.assertNotIn("\n", text)


class HelperTests(unittest.TestCase):
    def test_causes_are_ordered_and_combinable(self):
        self.assertEqual(ad.abort_causes(expired=True, overlay=True, phase_changed=True),
                         ["deadline", "overlay", "phase_change"])
        self.assertEqual(ad.abort_causes(expired=False, overlay=True, phase_changed=False), ["overlay"])
        self.assertEqual(ad.abort_causes(expired=False, overlay=False, phase_changed=False), [])

    def test_describe_formats_every_field(self):
        text = ad.describe(ad.LEGACY_ABORT, intent="cancel", streak=1, age=1.7321, now_obs=("blessing_shop", "unknown"),
                           prev_obs=("preparation", "cooldown"), before="active", expected={"ready", "cooldown"},
                           phase="preparation", causes=["deadline", "overlay"])
        self.assertEqual(text, ad.LEGACY_ABORT + " [cause=deadline+overlay; intent=cancel; streak=1/2; age=1.73s; "
                         "now=blessing_shop/unknown; prev=preparation/cooldown; before=active; "
                         "expect=cooldown|ready; phase=preparation]")

    def test_first_observation_has_no_previous(self):
        text = ad.describe(ad.LEGACY_ABORT, intent="activate", streak=0, age=0., now_obs=("blessing_shop", "unknown"),
                           prev_obs=None, before="ready", expected={"active"}, phase="combat", causes=["overlay"])
        self.assertIn("prev=none", text)


class StillAProtectiveAbortTests(unittest.TestCase):
    """P1 is NOT implemented: an overlay with an unresolved acknowledgement must still abort, never continue."""

    def test_overlay_with_a_pending_tap_still_aborts_and_never_acknowledges(self):
        for name in ("ack_overlay_after_one", "ack_overlay_before_any", "ack_overlay_activation"):
            with self.subTest(scenario=name):
                f = run(name)
                self.assertTrue(f.termination().startswith(ad.LEGACY_ABORT))
                self.assertEqual(f.count("acknowledged"),
                                 sum(1 for e in GOLDEN[name]["events"] if e[2] == "acknowledged"))
                self.assertEqual(f.count("acknowledged", "cancel"), 0 if name != "ack_overlay_after_ack" else 1)
                self.assertEqual(len(f.presses), len(GOLDEN[name]["presses"]))        # no new input


if __name__ == "__main__":
    unittest.main()
