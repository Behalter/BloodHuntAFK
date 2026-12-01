"""Tests of the Arcana labeled-fixture FRAMEWORK. Every fixture here is SYNTHETIC: it exercises the validator and the
evaluator and is NOT evidence about how any recognizer would behave on the real store screen."""
import copy
import subprocess
import unittest
from pathlib import Path

from scripts import arcana_catalog as cat
from scripts import arcana_fixtures as fx

ROOT = Path(__file__).resolve().parent.parent
CATALOG = cat.load_default()


def offer(slot, card="lethal_strike", price=1, owned="absent", **kw):
    d = {"slot": slot, "card": card, "price": price, "owned": owned}
    d.update(kw)
    return d


def synth(fid, kind="positive", **kw):
    d = {"id": fid, "origin": "synthetic", "kind": kind, "screen": "arcana_store", "currency": 3,
         "confirmation": "absent", "arrangement": "three_across",
         "offers": [offer(0, "lethal_strike", 1), offer(1, "chain_lightning", 1), offer(2, "iron_body", 1)]}
    d.update(kw)
    return d


def manifest(*fixtures):
    return {"schema": 1, "fixtures": list(fixtures)}


def load(*fixtures):
    return fx.load(manifest(*fixtures), CATALOG)


def answer_from_labels(f, **override):
    """A 'perfect' reader built from the label itself (only possible for synthetic data)."""
    obs = {"screen": f.screen, "arrangement": f.arrangement, "currency": f.currency, "confirmation": f.confirmation,
           "offers": [{"slot": o.slot, "card": o.card, "price": o.price, "owned": o.owned} for o in f.offers]}
    obs.update(override)
    return obs


class ValidationTests(unittest.TestCase):
    def test_a_well_formed_positive_loads(self):
        (f,) = load(synth("p1"))
        self.assertEqual((f.kind, len(f.offers)), ("positive", 3))

    def test_schema_and_ids(self):
        with self.assertRaises(fx.FixtureError):
            fx.load({"schema": 2, "fixtures": []}, CATALOG)
        with self.assertRaises(fx.FixtureError):
            load(synth("Bad ID"))
        with self.assertRaises(fx.FixtureError):
            load(synth("a"), synth("a"))

    def test_a_card_outside_the_catalog_must_be_unknown_card_never_guessed(self):
        with self.assertRaises(fx.FixtureError):
            load(synth("c", offers=[offer(0, "made_up_card"), offer(1), offer(2)]))             # a positive: nothing else is wrong
        (f,) = load(synth("c", kind="ambiguous", offers=[offer(0, fx.UNKNOWN_CARD), offer(1), offer(2)]))
        self.assertEqual(f.offers[0].card, fx.UNKNOWN_CARD)

    def test_prices_are_never_defaulted(self):
        with self.assertRaises(fx.FixtureError):
            load(synth("p", offers=[offer(0, price=None), offer(1), offer(2)]))      # positive needs a readable price
        with self.assertRaises(fx.FixtureError):
            load(synth("p", offers=[offer(0, price=-1), offer(1), offer(2)]))
        with self.assertRaises(fx.FixtureError):
            load(synth("p", offers=[offer(0, price=True), offer(1), offer(2)]))
        with self.assertRaises(fx.FixtureError):
            load(synth("p", offers=[offer(0, price=1.5), offer(1), offer(2)]))

    def test_kind_and_label_must_agree(self):
        for bad in (synth("n", kind="negative"),                                     # negative that is the store
                    synth("n2", kind="negative", screen="other_screen"),            # negative carrying offers
                    synth("p", screen="other_screen"),                              # positive that is not the store
                    synth("p2", offers=[offer(0), offer(1)]),                       # positive with two offers
                    synth("p3", currency=None),
                    synth("a", kind="ambiguous")):                                  # ambiguous with nothing ambiguous
            with self.subTest(bad["id"]), self.assertRaises(fx.FixtureError):
                load(bad)

    def test_a_negative_example_is_never_labeled_as_the_store_even_with_no_offers(self):
        with self.assertRaises(fx.FixtureError):
            load({"id": "n", "origin": "synthetic", "kind": "negative", "screen": "arcana_store", "offers": []})

    def test_duplicate_offer_slots_are_rejected(self):
        with self.assertRaises(fx.FixtureError):
            load(synth("d", offers=[offer(0), offer(0), offer(2)]))

    def test_negative_ambiguous_and_other_arrangements_load(self):
        loaded = load(
            {"id": "neg", "origin": "synthetic", "kind": "negative", "screen": "other_screen", "offers": []},
            synth("amb-price", kind="ambiguous", offers=[offer(0, price=None), offer(1), offer(2)],
                  unreadable=["offers.0.price"]),
            synth("amb-obstructed", kind="ambiguous", offers=[offer(0, obstructed=True), offer(1), offer(2)]),
            synth("amb-currency", kind="ambiguous", currency=None, unreadable=["currency"]),
            synth("amb-owned", kind="ambiguous", offers=[offer(0, owned=None), offer(1), offer(2)]),
            synth("amb-ack", kind="ambiguous", confirmation="ambiguous"),
            synth("other-arrangement", arrangement="other"),
            synth("repeat-cards", offers=[offer(0, "lethal_strike"), offer(1, "lethal_strike"), offer(2, "lethal_strike")]))
        self.assertEqual(len(loaded), 8)

    def test_owner_fixtures_need_a_private_relative_image_and_a_stated_resolution(self):
        good = synth("o1", origin="owner", file="tests/fixtures/arcana_private/o1.png", resolution="1920x1080")
        self.assertEqual(load(good)[0].origin, "owner")
        for bad in (dict(good, file=None), dict(good, file="/abs/o1.png"), dict(good, file="../o1.png"),
                    dict(good, file="tests/fixtures/o1.png"), dict(good, file="tests/fixtures/arcana_private/o1.bmp"),
                    dict(good, resolution=None)):
            with self.subTest(bad.get("file"), res=bad.get("resolution")), self.assertRaises(fx.FixtureError):
                load(bad)

    def test_a_synthetic_fixture_has_no_image(self):
        with self.assertRaises(fx.FixtureError):
            load(synth("s", file="tests/fixtures/arcana_private/s.png"))

    def test_the_private_folder_is_ignored_by_git_and_holds_nothing_tracked(self):
        self.assertIn("tests/fixtures/arcana_private/", (ROOT / ".gitignore").read_text(encoding="utf-8"))
        tracked = subprocess.run(["git", "ls-files", "tests/fixtures/arcana_private"], cwd=ROOT, capture_output=True,
                                 text=True).stdout.strip()
        self.assertEqual(tracked, "")


class EvaluationTests(unittest.TestCase):
    def fixtures(self):
        return load(
            synth("p1"),
            synth("amb-price", kind="ambiguous", offers=[offer(0, price=None), offer(1), offer(2)], unreadable=["offers.0.price"]),
            synth("amb-obs", kind="ambiguous", offers=[offer(0, obstructed=True, card=None, price=None, owned=None), offer(1), offer(2)]),
            {"id": "neg", "origin": "synthetic", "kind": "negative", "screen": "other_screen", "offers": []})

    def test_a_perfect_reader_is_all_correct_and_abstains_where_the_label_is_unreadable(self):
        def reader(f):
            obs = answer_from_labels(f)
            for o in obs["offers"]:
                match = [x for x in f.offers if x.slot == o["slot"]][0]
                if match.obstructed or f"offers.{match.slot}.price" in f.unreadable:
                    o["price"] = None
                    if match.obstructed:
                        o["card"] = o["owned"] = None
            return obs
        r = fx.evaluate(self.fixtures(), reader)
        self.assertEqual(r.total("synthetic", fx.WRONG), 0)
        self.assertEqual(r.total("synthetic", fx.FALSE_CERTAINTY), 0)
        self.assertGreater(r.total("synthetic", fx.ABSTAINED), 0)

    def test_a_confident_answer_on_an_unreadable_value_is_false_certainty_not_correct(self):
        def reader(f):
            obs = answer_from_labels(f)
            for o in obs["offers"]:
                if o["price"] is None:
                    o["price"] = 1                                   # invented
            return obs
        r = fx.evaluate(self.fixtures(), reader)
        self.assertGreaterEqual(r.total("synthetic", fx.FALSE_CERTAINTY, "price"), 1)

    def test_an_answer_for_an_obstructed_offer_is_false_certainty_even_if_the_label_names_a_card(self):
        f = load(synth("amb-obs", kind="ambiguous", offers=[offer(0, obstructed=True), offer(1), offer(2)]))
        r = fx.evaluate(f, lambda x: answer_from_labels(x))
        self.assertEqual(r.total("synthetic", fx.FALSE_CERTAINTY, "card"), 1)
        self.assertEqual(r.total("synthetic", fx.FALSE_CERTAINTY, "price"), 1)
        self.assertEqual(r.total("synthetic", fx.CORRECT, "card"), 2)

    def test_a_wrong_readable_answer_is_wrong_and_an_abstention_on_a_readable_one_is_abstained(self):
        f = load(synth("p1"))
        wrong = fx.evaluate(f, lambda x: answer_from_labels(x, currency=99))
        self.assertEqual(wrong.total("synthetic", fx.WRONG, "currency"), 1)
        silent = fx.evaluate(f, lambda x: {})
        self.assertEqual(silent.total("synthetic", fx.CORRECT), 0)
        self.assertGreater(silent.total("synthetic", fx.ABSTAINED), 0)

    def test_the_negative_example_scores_the_screen_and_a_false_store_claim_is_wrong(self):
        f = load({"id": "neg", "origin": "synthetic", "kind": "negative", "screen": "other_screen", "offers": []})
        self.assertEqual(fx.evaluate(f, lambda x: {"screen": "other_screen"}).total("synthetic", fx.CORRECT, "screen"), 1)
        self.assertEqual(fx.evaluate(f, lambda x: {"screen": "arcana_store"}).total("synthetic", fx.WRONG, "screen"), 1)

    def test_inferred_values_are_rejected_and_reported(self):
        f = load(synth("p1"))
        r = fx.evaluate(f, lambda x: dict(answer_from_labels(x), affordable=True))
        self.assertEqual(r.total("synthetic", fx.CORRECT), 0)
        self.assertTrue(any("inferred" in p for p in r.problems))
        r = fx.evaluate(f, lambda x: "not a dict")
        self.assertTrue(r.problems)

    def test_a_missing_slot_is_an_abstention_not_a_zero(self):
        f = load(synth("p1"))
        r = fx.evaluate(f, lambda x: dict(answer_from_labels(x), offers=[]))
        self.assertEqual(r.total("synthetic", fx.WRONG, "price"), 0)
        self.assertEqual(r.total("synthetic", fx.ABSTAINED, "price"), 3)

    def test_synthetic_results_are_never_evidence_and_the_report_says_so(self):
        r = fx.evaluate(load(synth("p1")), lambda x: answer_from_labels(x))
        self.assertFalse(r.evidence)
        text = r.summary()
        self.assertIn("SYNTHETIC", text)
        self.assertIn("NO recognition evidence", text)

    def test_owner_results_are_counted_apart_and_become_evidence(self):
        owner = synth("o1", origin="owner", file="tests/fixtures/arcana_private/o1.png", resolution="1920x1080")
        r = fx.evaluate(load(owner, synth("s1")), lambda x: answer_from_labels(x))
        self.assertTrue(r.evidence)
        self.assertEqual(r.fixtures, {"owner": 1, "synthetic": 1})
        self.assertGreater(r.total("owner", fx.CORRECT), 0)
        self.assertNotIn("NO recognition evidence", r.summary())

    def test_the_framework_never_opens_an_image(self):
        seen = []
        owner = synth("o1", origin="owner", file="tests/fixtures/arcana_private/does_not_exist.png", resolution="1920x1080")
        fx.evaluate(load(owner), lambda x: seen.append(x.file) or {})
        self.assertEqual(seen, ["tests/fixtures/arcana_private/does_not_exist.png"])

    def test_the_module_states_no_threshold(self):
        text = (ROOT / "scripts" / "arcana_fixtures.py").read_text(encoding="utf-8").lower()
        for word in ("threshold =", "min_score", "tolerance", "confidence >"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
