"""Feature #6 (Arcana Store): the card catalog. PURE, offline, NOT wired into the runtime.

The bot only ever buys a card it can identify AND that the owner's catalog describes. A card that is not in the
catalog is UNKNOWN and is never bought. No real card is shipped here: the owner supplies the catalog (the Arcana
cards Thor can be offered, with what each does), because inventing card effects would be guessing.

Catalog file (JSON), schema 1:

    {"schema": 1, "hero": "thor",
     "cards": [{"id": "example_id", "names": ["Name as it reads in game", "Alternative reading"],
                "effects": {"damage": 4, "wave_clear": 2}, "cost": 3, "notes": "free text"}]}

`effects` rates what the card does on a 0 to 5 scale per category (a negative number states a drawback). The
categories are fixed (EFFECTS) so that a typo cannot silently become a zero weight. `cost` is optional: the price is
read from the screen at purchase time and the screen wins; a catalog cost is only a cross-check.

Names are matched exactly after normalization (lowercase, punctuation to spaces, collapsed). Two cards may not
share a name: an ambiguous name is rejected when the catalog loads, not guessed at purchase time.
"""
import json
import math
import re
from dataclasses import dataclass, field

EFFECTS = ("damage", "wave_clear", "boss_utility", "survivability", "utility", "economy")
MAX_EFFECT = 5.0
SCHEMA = 1


class CatalogError(ValueError):
    pass


def normalize_name(text):
    """Exact-match key for a card name: lowercase, anything but letters and digits becomes a space, collapsed."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(text).lower()).split())


@dataclass(frozen=True)
class Card:
    card_id: str
    names: tuple
    effects: dict = field(default_factory=dict)
    cost: object = None
    notes: str = ""


@dataclass(frozen=True)
class Catalog:
    hero: str
    cards: dict                      # card_id -> Card
    by_name: dict                    # normalized name -> card_id

    def identify(self, name):
        """Card id for a name read from the screen, or None (UNKNOWN). Never a guess."""
        return self.by_name.get(normalize_name(name))

    def get(self, card_id):
        return self.cards.get(card_id)


EMPTY = Catalog("", {}, {})


def build(data):
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise CatalogError(f"unsupported catalog schema (expected {SCHEMA})")
    cards_in = data.get("cards")
    if not isinstance(cards_in, list):
        raise CatalogError("`cards` must be a list")
    cards, by_name = {}, {}
    for entry in cards_in:
        if not isinstance(entry, dict):
            raise CatalogError("each card must be an object")
        card_id = entry.get("id")
        if not isinstance(card_id, str) or not card_id.strip() or card_id != card_id.strip():
            raise CatalogError(f"invalid card id: {card_id!r}")
        if card_id in cards:
            raise CatalogError(f"duplicate card id: {card_id}")
        names = entry.get("names")
        if not isinstance(names, list) or not names or not all(isinstance(n, str) and normalize_name(n) for n in names):
            raise CatalogError(f"{card_id}: `names` must be a non-empty list of readable names")
        effects = entry.get("effects", {})
        if not isinstance(effects, dict) or not effects:
            raise CatalogError(f"{card_id}: `effects` must be a non-empty object")
        for key, value in effects.items():
            if key not in EFFECTS:
                raise CatalogError(f"{card_id}: unknown effect {key!r} (allowed: {', '.join(EFFECTS)})")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
                    or abs(value) > MAX_EFFECT:
                raise CatalogError(f"{card_id}: effect {key} must be a number between -{MAX_EFFECT:g} and {MAX_EFFECT:g}")
        cost = entry.get("cost")
        if cost is not None and (isinstance(cost, bool) or not isinstance(cost, int) or cost < 0):
            raise CatalogError(f"{card_id}: cost must be a non-negative integer")
        for n in names:
            key = normalize_name(n)
            if key in by_name and by_name[key] != card_id:
                raise CatalogError(f"ambiguous name {n!r}: used by {by_name[key]} and {card_id}")
            by_name[key] = card_id
        cards[card_id] = Card(card_id, tuple(names), dict(effects), cost, str(entry.get("notes", "")))
    return Catalog(str(data.get("hero", "")), cards, by_name)


def load(path):
    with open(path, encoding="utf-8") as stream:
        try:
            return build(json.load(stream))
        except json.JSONDecodeError as exc:
            raise CatalogError(f"not valid JSON: {exc.msg}") from None
