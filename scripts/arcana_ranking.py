"""Feature #6 (Arcana Store): deterministic weighted card selection. PURE, offline, NOT wired into the runtime.

Given what a future read-only recognizer reports (up to three offers, each a card id or UNKNOWN, a price or unread,
and the available currency or unread), choose one card to buy or explain why not. It buys nothing and clicks nothing.

Weights are a POLICY PROPOSAL awaiting owner approval, in the order the owner stated for Thor: damage and wave-clear
speed first, then boss utility and survivability. They are data, not code: pass your own to `rank`.

    damage 5, wave_clear 5, boss_utility 3, survivability 2, utility 1, economy 1

Rules, all tested:
  * UNKNOWN is never bought: a card that is not in the catalog, or an offer that was not recognized, is excluded.
  * Unread currency or an unread price on the candidate is not "zero": it HOLDS (the purchase cannot be checked).
  * A card the currency cannot cover is not bought (`skip: insufficient_currency`), never retried by this module.
  * A card whose weighted score is not above `min_score` (default 0) is not bought: the store may not be worth it.
  * Fewer than three recognized offers is fine (unknown ones are simply excluded); NO recognized offer is a skip.
  * Deterministic: score, then damage, then wave clear, then the lower price, then the lower slot. The same offers in
    any order give the same chosen card; the explanation lists every offer's contributions.
"""
from dataclasses import dataclass, field

THOR_WEIGHTS = {"damage": 5.0, "wave_clear": 5.0, "boss_utility": 3.0, "survivability": 2.0, "utility": 1.0,
                "economy": 1.0}
DEFAULT_MIN_SCORE = 0.0
SLOTS = 3


@dataclass(frozen=True)
class Offer:
    slot: int                       # 0, 1 or 2, left to right
    card_id: object = None          # a catalog id, or None when the card was not recognized
    price: object = None            # an int, or None when unread
    name_read: str = ""             # the raw reading, for diagnostics


@dataclass(frozen=True)
class Ranked:
    slot: int
    card_id: object
    score: object                   # None for an unknown offer
    price: object
    contributions: tuple = ()       # ((effect, value, weight, product), ...)
    excluded: str = ""              # why it cannot be chosen ("" if it can)


@dataclass(frozen=True)
class Choice:
    action: str                     # "buy", "skip" or "hold"
    reason: str
    slot: object = None
    card_id: object = None
    score: object = None
    price: object = None
    ranking: tuple = ()
    sends_input: bool = False


def score_card(card, weights):
    parts = tuple((effect, value, weights.get(effect, 0.0), value * weights.get(effect, 0.0))
                  for effect, value in sorted(card.effects.items()))
    return sum(p[3] for p in parts), parts


def rank(offers, catalog, currency, weights=None, min_score=DEFAULT_MIN_SCORE):
    weights = THOR_WEIGHTS if weights is None else weights
    offers = tuple(offers)
    slots = [o.slot for o in offers]
    if len(set(slots)) != len(slots) or any(s not in range(SLOTS) for s in slots):
        return Choice("hold", "malformed_offers: slots must be distinct and within 0..2")
    ranked = []
    for o in sorted(offers, key=lambda o: o.slot):
        card = catalog.get(o.card_id) if o.card_id is not None else None
        if card is None:
            ranked.append(Ranked(o.slot, o.card_id, None, o.price, (),
                                 "unknown_card" if o.card_id is not None else "not_recognized"))
            continue
        total, parts = score_card(card, weights)
        ranked.append(Ranked(o.slot, o.card_id, total, o.price, parts, ""))
    ranking = tuple(ranked)
    candidates = [r for r in ranked if not r.excluded]
    if not candidates:
        return Choice("skip", "no_recognized_card: unknown cards are never bought", ranking=ranking)
    candidates.sort(key=lambda r: (-r.score, -_effect(catalog, r, "damage"), -_effect(catalog, r, "wave_clear"),
                                   r.price if r.price is not None else float("inf"), r.slot))
    best = candidates[0]
    if best.score <= min_score:
        return Choice("skip", f"best_score_not_above_{min_score:g}: not worth a purchase", best.slot, best.card_id,
                      best.score, best.price, ranking)
    if currency is None:
        return Choice("hold", "currency_unread: affordability cannot be checked", best.slot, best.card_id, best.score,
                      best.price, ranking)
    if best.price is None:
        return Choice("hold", "price_unread: affordability cannot be checked", best.slot, best.card_id, best.score,
                      best.price, ranking)
    if best.price > currency:
        return Choice("skip", f"insufficient_currency: price {best.price} exceeds {currency}", best.slot, best.card_id,
                      best.score, best.price, ranking)
    return Choice("buy", "highest_weighted_score", best.slot, best.card_id, best.score, best.price, ranking)


def _effect(catalog, ranked, name):
    card = catalog.get(ranked.card_id)
    return card.effects.get(name, 0.0) if card else 0.0
