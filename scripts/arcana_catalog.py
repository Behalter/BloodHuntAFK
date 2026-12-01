"""Feature #6 (Arcana Store): the card catalog. PURE, offline, NOT wired into the runtime.

The bot only ever buys a card it can identify AND that the catalog describes. A card that is not in the catalog is
UNKNOWN and is never bought.

FACTS AND STRATEGY ARE SEPARATE, on purpose.
  * FACTS (schema 2, data/arcana/common_catalog.json, formerly thor_common_catalog.json): what the game itself says about
    each card, as observed by the owner. The Common Arcana are UNIVERSAL across playable characters, so a facts file
    names no character: the name, the on-screen text, the numbers in it, the condition it applies under, and what
    DUPLICATES do. Nothing in a facts file is a judgement, a weight or a score.
  * STRATEGY (data/arcana/thor_strategy_provisional.json): CHARACTER-SPECIFIC ordinal 0 to 5 ratings per effect
    category, which feed the weighted ranking. They are PROVISIONAL, editable, and not measured; they are applied on top of the facts and
    can be replaced without touching them. A card without a rating is UNRATED and is never bought.
  * Schema 1 (ratings embedded in one file) is kept for fixtures and tests.

WHAT THIS CATALOG CONTAINS ABOUT COST AND POINTS: every card costs the same, recorded once as `mechanics.card_cost`
(owner-confirmed: one point). A card entry never carries its own price, cost, currency or balance, and a facts file
that does is rejected. The older `mechanics.price` key is rejected too: it is `mechanics.card_cost` now. The match
economy (one point at the start, one after each of the four waves before the boss, none after it, five in all) is
recorded in `mechanics` and must add up. The catalog still holds no balance and no purchase acknowledgement.

DUPLICATES. The game says some cards gain strength when taken again (Chain Lightning: the trigger chance; Deep
Freeze: the explosion damage) but not by how much. Those are recorded as `duplicates` entries with `amount: null`
(unquantified). A number may be supplied only together with an `amount_source` that says where the game states it.
Nothing here guesses a per-stack improvement.

Names are matched exactly after normalization (lowercase, punctuation to spaces, collapsed). Two cards may not
share a name: an ambiguous name is rejected when the catalog loads, not guessed at purchase time.
"""
import json
import math
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

EFFECTS = ("damage", "wave_clear", "boss_utility", "survivability", "utility", "economy")
MAX_EFFECT = 5.0
SCHEMA_RATINGS = 1                 # schema 1: ratings embedded (fixtures)
SCHEMA_FACTS = 2                   # schema 2: facts only
SCHEMA_STRATEGY = 1
DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "arcana"
DEFAULT_FACTS = DATA_DIR / "common_catalog.json"
DEFAULT_STRATEGY = DATA_DIR / "thor_strategy_provisional.json"
FORBIDDEN_FACT_KEYS = ("price", "cost", "currency", "balance")


class CatalogError(ValueError):
    pass


def normalize_name(text):
    """Exact-match key for a card name: lowercase, anything but letters and digits becomes a space, collapsed."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(text).lower()).split())


@dataclass(frozen=True)
class DuplicateEffect:
    effect: str                      # what a duplicate improves, as the game words it
    change: str                      # "increases"
    amount: object = None            # None = the game does not state it
    amount_source: str = ""          # required when `amount` is a number


@dataclass(frozen=True)
class Facts:
    text: str                        # the on-screen effect text as recorded
    values: dict = field(default_factory=dict)       # the numbers in the text, with units in the key
    condition: str = ""
    duplicates: tuple = ()           # DuplicateEffect entries
    notes: str = ""


@dataclass(frozen=True)
class Card:
    card_id: str
    names: tuple
    effects: dict = field(default_factory=dict)      # STRATEGIC ratings; empty = unrated
    cost: object = None              # never taken from the overview; the screen price wins
    notes: str = ""
    facts: object = None             # Facts, schema 2 only
    duplicate_delta: dict = field(default_factory=dict)   # optional rating change per owned copy; empty = none stated
    rating_status: str = ""          # "provisional" for the shipped strategy


@dataclass(frozen=True)
class Catalog:
    hero: str
    cards: dict                      # card_id -> Card
    by_name: dict                    # normalized name -> card_id
    mechanics: dict = field(default_factory=dict)
    source: str = ""

    def identify(self, name):
        """Card id for a name read from the screen, or None (UNKNOWN). Never a guess."""
        return self.by_name.get(normalize_name(name))

    def get(self, card_id):
        return self.cards.get(card_id)


EMPTY = Catalog("", {}, {})


def _number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _check_ratings(card_id, ratings, label="effects"):
    if not isinstance(ratings, dict) or not ratings:
        raise CatalogError(f"{card_id}: `{label}` must be a non-empty object")
    for key, value in ratings.items():
        if key not in EFFECTS:
            raise CatalogError(f"{card_id}: unknown effect {key!r} (allowed: {', '.join(EFFECTS)})")
        if not _number(value) or abs(value) > MAX_EFFECT:
            raise CatalogError(f"{card_id}: effect {key} must be a number between -{MAX_EFFECT:g} and {MAX_EFFECT:g}")


def _names(card_id, names, by_name):
    if not isinstance(names, list) or not names or not all(isinstance(n, str) and normalize_name(n) for n in names):
        raise CatalogError(f"{card_id}: `names` must be a non-empty list of readable names")
    for n in names:
        key = normalize_name(n)
        if key in by_name and by_name[key] != card_id:
            raise CatalogError(f"ambiguous name {n!r}: used by {by_name[key]} and {card_id}")
        by_name[key] = card_id


def _card_id(entry, cards):
    card_id = entry.get("id")
    if not isinstance(card_id, str) or not card_id.strip() or card_id != card_id.strip():
        raise CatalogError(f"invalid card id: {card_id!r}")
    if card_id in cards:
        raise CatalogError(f"duplicate card id: {card_id}")
    return card_id


def build(data):
    """Schema 1: ratings embedded (fixtures and tests)."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA_RATINGS:
        raise CatalogError(f"unsupported catalog schema (expected {SCHEMA_RATINGS}; facts files are schema {SCHEMA_FACTS})")
    cards_in = data.get("cards")
    if not isinstance(cards_in, list):
        raise CatalogError("`cards` must be a list")
    cards, by_name = {}, {}
    for entry in cards_in:
        if not isinstance(entry, dict):
            raise CatalogError("each card must be an object")
        card_id = _card_id(entry, cards)
        _check_ratings(card_id, entry.get("effects", {}))
        cost = entry.get("cost")
        if cost is not None and (isinstance(cost, bool) or not isinstance(cost, int) or cost < 0):
            raise CatalogError(f"{card_id}: cost must be a non-negative integer")
        _names(card_id, entry.get("names"), by_name)
        cards[card_id] = Card(card_id, tuple(entry["names"]), dict(entry["effects"]), cost, str(entry.get("notes", "")))
    return Catalog(str(data.get("hero", "")), cards, by_name)


def _facts(card_id, raw):
    if not isinstance(raw, dict):
        raise CatalogError(f"{card_id}: `facts` must be an object")
    for key in raw:
        if key.lower() in FORBIDDEN_FACT_KEYS:
            raise CatalogError(f"{card_id}: `{key}` does not belong on a card (every card costs `mechanics.card_cost`)")
    text = raw.get("text")
    if not isinstance(text, str) or not text.strip():
        raise CatalogError(f"{card_id}: `text` must be the recorded on-screen text")
    values = raw.get("values", {})
    if not isinstance(values, dict) or not values:
        raise CatalogError(f"{card_id}: `values` must name the numbers in the text")
    for key, value in values.items():
        if not _number(value) or value < 0:
            raise CatalogError(f"{card_id}: value {key} must be a non-negative number")
        if key.lower() in FORBIDDEN_FACT_KEYS or any(k in key.lower() for k in FORBIDDEN_FACT_KEYS):
            raise CatalogError(f"{card_id}: `{key}` does not belong on a card (every card costs `mechanics.card_cost`)")
    dups = []
    for d in raw.get("duplicates", []):
        if not isinstance(d, dict) or not isinstance(d.get("effect"), str) or d.get("change") != "increases":
            raise CatalogError(f"{card_id}: a duplicate entry needs an `effect` and `change`: \"increases\"")
        amount = d.get("amount")
        source = d.get("amount_source", "")
        if amount is not None and (not _number(amount) or not isinstance(source, str) or not source.strip()):
            raise CatalogError(f"{card_id}: a numeric duplicate amount needs an `amount_source` saying where the game states it")
        dups.append(DuplicateEffect(d["effect"], "increases", amount, source))
    return Facts(text.strip(), dict(values), str(raw.get("condition", "")), tuple(dups), str(raw.get("notes", "")))


def build_facts(data):
    """Schema 2: observed facts only. Every card is UNRATED until a strategy is applied."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA_FACTS or data.get("kind") != "facts":
        raise CatalogError(f"not a facts catalog (expected schema {SCHEMA_FACTS}, kind \"facts\")")
    mech = data.get("mechanics", {})
    if not isinstance(mech, dict):
        raise CatalogError("`mechanics` must be an object")
    if "hero" in data:
        raise CatalogError("a facts catalog is universal across characters and names no hero (hero-specific data is a strategy)")
    if "price" in mech:
        raise CatalogError("`mechanics.price` was renamed `mechanics.card_cost`")
    if "card_cost" in mech and (isinstance(mech["card_cost"], bool) or not isinstance(mech["card_cost"], int) or mech["card_cost"] < 1):
        raise CatalogError("`mechanics.card_cost` must be a positive whole number")
    economy = ("points_at_match_start", "points_after_each_wave_before_boss", "waves_before_boss", "points_after_boss",
               "points_per_standard_match")
    if all(k in mech for k in economy):
        values = [mech[k] for k in economy]
        if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in values):
            raise CatalogError("the match economy values must be non-negative whole numbers")
        if values[0] + values[1] * values[2] + values[3] != values[4]:
            raise CatalogError("`mechanics.points_per_standard_match` must equal the start points plus the wave points plus the boss points")
    cards_in = data.get("cards")
    if not isinstance(cards_in, list):
        raise CatalogError("`cards` must be a list")
    cards, by_name = {}, {}
    for entry in cards_in:
        if not isinstance(entry, dict):
            raise CatalogError("each card must be an object")
        for key in entry:
            if key.lower() in FORBIDDEN_FACT_KEYS or key in ("effects", "ratings", "weight", "score"):
                raise CatalogError(f"{entry.get('id')}: `{key}` does not belong in a facts file (ratings live in the strategy)")
        card_id = _card_id(entry, cards)
        _names(card_id, entry.get("names"), by_name)
        cards[card_id] = Card(card_id, tuple(entry["names"]), {}, None, "", _facts(card_id, entry.get("facts")))
    return Catalog("", cards, by_name, dict(mech), str(data.get("source", "")))     # universal: no hero


def apply_strategy(catalog, data):
    """Attach provisional ratings to a facts catalog. Returns a new catalog; facts are never modified."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA_STRATEGY or data.get("kind") != "strategy":
        raise CatalogError(f"not a strategy file (expected schema {SCHEMA_STRATEGY}, kind \"strategy\")")
    status = data.get("status")
    if not isinstance(status, str) or not status:
        raise CatalogError("a strategy must state its status (for example \"provisional\")")
    ratings = data.get("ratings")
    deltas = data.get("duplicate_delta", {})
    if not isinstance(ratings, dict) or not isinstance(deltas, dict):
        raise CatalogError("`ratings` and `duplicate_delta` must be objects")
    for table, label in ((ratings, "ratings"), (deltas, "duplicate_delta")):
        for card_id, values in table.items():
            if card_id not in catalog.cards:
                raise CatalogError(f"strategy {label} name an unknown card: {card_id!r}")
            _check_ratings(card_id, values, label)
    cards = {}
    for card_id, card in catalog.cards.items():
        cards[card_id] = replace(card, effects=dict(ratings.get(card_id, {})),
                                 duplicate_delta=dict(deltas.get(card_id, {})),
                                 rating_status=status if card_id in ratings else "")
    return replace(catalog, cards=cards)


def _read(path):
    with open(path, encoding="utf-8") as stream:
        try:
            return json.load(stream)
        except json.JSONDecodeError as exc:
            raise CatalogError(f"not valid JSON: {exc.msg}") from None


def load(path):
    """Schema 1 file."""
    return build(_read(path))


def load_facts(path=DEFAULT_FACTS):
    return build_facts(_read(path))


def load_default(facts_path=DEFAULT_FACTS, strategy_path=DEFAULT_STRATEGY):
    """The shipped owner-observed facts with the shipped PROVISIONAL strategy applied (strategy_path=None: unrated)."""
    catalog = load_facts(facts_path)
    return catalog if strategy_path is None else apply_strategy(catalog, _read(strategy_path))
