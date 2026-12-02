"""What the committed labels-only recording truth (tests/fixtures/arcana_owner_labels/recording_truth.json) can and cannot
say about the three Feature #6 evidence dependencies: purchase confirmation, match boundary, points earned.

These are statements about OWNER-LABELED data (one labeler, two private manual recordings), not detector results and not
bot behavior. Every number is derived from the labels; nothing is read from an image, nothing sends input, and nothing
here registers an indicator, selects an action or touches the runtime. The tests pin the findings recorded in
docs/research/arcana_transaction_safety.md section 10 so a change to the labels cannot silently change them."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRUTH = json.loads((ROOT / "tests" / "fixtures" / "arcana_owner_labels" / "recording_truth.json").read_text(encoding="utf-8"))
RECORDINGS = TRUTH["recordings"]


def visits(rec):
    return RECORDINGS[rec]["visits"]


def selections():
    for rec in RECORDINGS:
        for v in visits(rec):
            for s in v["selections"]:
                yield rec, v, s


class PointsEarned(unittest.TestCase):
    """Earned points are never displayed; only the remaining balance is. Earned can be derived, as a statement that holds
    only when every spend since the match start was seen."""

    def test_each_recording_opens_with_balances_that_total_the_confirmed_five_per_match(self):
        for rec in RECORDINGS:
            with self.subTest(rec):
                total = sum(v["balance"] or 0 for v in visits(rec))
                self.assertEqual(total, 5)               # M2: five points in a standard match (owner-confirmed)

    def test_the_balance_is_spent_by_the_selections_that_follow_it(self):
        for rec in RECORDINGS:
            for v in visits(rec):
                with self.subTest(v["id"]):
                    self.assertEqual(len(v["selections"]), v["balance"] or 0)    # one selection per point, none left over

    def test_no_label_records_a_points_earned_value(self):
        self.assertNotIn("earned", json.dumps(TRUTH).lower().replace("unearned", ""))     # earned is derived, never labeled


class PurchaseConfirmation(unittest.TestCase):
    def test_every_selection_names_the_slot_that_was_highlighted(self):
        count = 0
        for rec, v, s in selections():
            count += 1
            self.assertIn(s["position"], (0, 1, 2), v["id"])
            self.assertIsInstance(s["t0"], float)
        self.assertEqual(count, 10)                        # ten labeled selections: the whole sample

    def test_the_shop_closes_about_half_a_second_after_the_final_selection_of_a_visit(self):
        latencies = []
        for rec, v, s in selections():
            if s["after_set"] is None:
                latencies.append(round(v["open"][1] - s["t0"], 3))
        self.assertEqual(len(latencies), 8)
        self.assertTrue(all(0.49 <= x <= 0.53 for x in latencies), latencies)

    def test_the_highlight_is_too_brief_for_a_half_second_sampler_but_its_consequences_persist(self):
        # The labeled highlight-to-close interval is about half a second; the runtime samples about every half second
        # (docs/research: median cadence 0.500 s), so a single sample can miss the highlight. The consequences (shop
        # closed, set replaced, balance lowered) last longer than a sample interval.
        latencies = [v["open"][1] - s["t0"] for rec, v, s in selections() if s["after_set"] is None]
        self.assertLessEqual(max(latencies), 0.53)

    def test_the_set_change_after_a_selection_is_not_one_stable_rule_so_it_does_not_name_the_card(self):
        first_picks = [(v, s) for rec, v, s in selections() if s["after_set"] is not None]
        self.assertEqual(len(first_picks), 2)
        replaced_in_place = shifted = 0
        for v, s in first_picks:
            before, after, k = v["set"], s["after_set"], s["position"]
            if all(after[i] == before[i] for i in range(3) if i != k) and after[k] != before[k]:
                replaced_in_place += 1
            if after[1:] == before[:2]:
                shifted += 1
        self.assertEqual((replaced_in_place, shifted), (1, 1))      # one of each: two different patterns in two samples

    def test_there_is_no_labeled_failed_or_refused_selection(self):
        # Every selection in the labels succeeded (it ends in a set change or a closed shop). The absence of any negative
        # case is why a purchase indicator cannot be shown to DISCRIMINATE success from failure from these labels.
        for rec, v, s in selections():
            self.assertTrue(s["after_set"] is None or len(s["after_set"]) == 3)
        self.assertFalse(any("fail" in json.dumps(v).lower() or "refus" in json.dumps(v).lower() for rec in RECORDINGS for v in visits(rec)))


class MatchBoundary(unittest.TestCase):
    def test_the_labeled_recordings_contain_no_match_boundary(self):
        # Each recording is one stretch of one match (phase 1/5 to the boss in A; a single run in B). The labels carry no
        # entry for Match Found, Loading, Hero Selection or a new match, so the boundary needs other data.
        text = json.dumps(TRUTH).lower()
        for word in ("match_found", "map_loading", "hero_selection", "new_match", "boundary"):
            self.assertNotIn(word, text)

    def test_recording_a_opens_five_visits_in_one_match_in_increasing_time(self):
        opens = [v["open"][0] for v in visits("A")]
        self.assertEqual(opens, sorted(opens))
        self.assertEqual(len(opens), 5)


if __name__ == "__main__":
    unittest.main()
