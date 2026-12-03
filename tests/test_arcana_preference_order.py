"""Feature #6: the owner-approved Thor preference order is a complete ranking of the universal catalog, kept apart from it."""
import json
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "arcana"
OWNER_ORDER = ["lethal_strike", "first_blood", "chain_lightning", "boss_hunter", "close_quarters", "deep_freeze",
               "iron_body", "indomitable", "ironclad", "swift_evasion", "final_prey"]


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class PreferenceOrderTests(unittest.TestCase):
    def test_the_order_is_the_one_the_owner_approved(self):
        self.assertEqual(load("thor_preference_order.json")["order"], OWNER_ORDER)

    def test_it_ranks_every_catalog_card_exactly_once(self):
        ids = [card["id"] for card in load("common_catalog.json")["cards"]]
        order = load("thor_preference_order.json")["order"]
        self.assertEqual(len(order), len(set(order)))
        self.assertEqual(sorted(order), sorted(ids))

    def test_the_catalog_stays_free_of_preference_data(self):
        text = (DATA / "common_catalog.json").read_text(encoding="utf-8").lower()
        for word in ("preference", "rank", "rating", "thor"):
            self.assertNotIn(f'"{word}', text)

    def test_the_order_file_is_character_specific_and_marked_approved(self):
        data = load("thor_preference_order.json")
        self.assertEqual((data["kind"], data["character"], data["status"]), ("preference_order", "thor", "owner_approved"))


if __name__ == "__main__":
    unittest.main()
