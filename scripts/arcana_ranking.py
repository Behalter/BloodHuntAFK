"""Feature #6 (Arcana Store): deterministic weighted card selection. PURE, offline, NOT wired into the runtime.

Given what a future read-only recognizer reports (up to three offers, each a card id or UNKNOWN, a price or unread,
and the available currency or unread), choose one card to buy or explain why not. It buys nothing and clicks nothing.

Weights are a POLICY PROPOSAL awaiting owner approval, in the order the owner stated for Thor: damage and wave-clear
speed first, then boss utility and survivability. They are data, not code: pass your own to `rank`.

    damage 5, wave_clear 5, boss_utility 3, survivability 2, utility 1, economy 1

POLICY: buy the BEST AFFORDABLE POSITIVE-VALUE recognized card. Going down the ranking from the best card:
  * a card whose weighted score is not above `min_score` (default 0) is not worth a purchase, and neither is any
    card below it: stop with `skip` (no positive-value option);
  * a card whose price is unread, ambiguous or invalid CANNOT be skipped over: whether a better card is affordable
    is unknown, so HOLD (reading again may resolve it). A lower-ranked card with an unreadable price does not matter
    once a better affordable card has been found;
  * a card the currency cannot cover is passed over (recorded in `passed_over`) and the next-best is considered;
  * the first affordable positive-value card is bought.
If nothing is affordable the result is `skip: no_affordable_positive_value_option`. Saving currency for a better
card is a different strategy that needs the game's real Arcana economy; it is NOT implemented here.

THE OFFER SET (owner-confirmed): every selection shows EXACTLY THREE random offers, the set cannot be rerolled or
changed, and cards can repeat. So the ranking only ever compares the three it is shown (never the whole pool),
there is no reroll action, and a reading with fewer or more than three offers is incomplete: it HOLDS.
Within one set the same card may appear twice (not excluded; each slot is ranked on its own).

STACKS. Bonuses stack cumulatively. An owned count (scripts.arcana_ledger) is used only when VERIFIED, and the
shipped catalog states no per-stack improvement, so by default a repeat scores exactly like the first copy. A card
whose duplicates are known to improve something the game does not quantify (Chain Lightning: trigger chance; Deep
Freeze: explosion damage) is flagged in `stack_notes`; the improvement is NOT scored unless the owner supplies a
`duplicate_delta` for it. Cards without a rating are UNRATED and are never bought.

Rules, all tested:
  * UNKNOWN is never bought: a card that is not in the catalog, or an offer that was not recognized, is excluded
    (and never blocks the purchase of a recognized card).
  * Unread or invalid currency is not "zero": it HOLDS (the purchase cannot be checked).
  * Fewer than three recognized offers is fine; NO recognized offer is a skip.
  * Deterministic: score, then damage, then wave clear, then the lower price, then the lower slot, for the order in
    which cards are considered. The same offers in any order give the same chosen card; the result lists every
    offer's contributions.
"""
from dataclasses import dataclass, field

THOR_WEIGHTS = {"damage": 5.0, "wave_clear": 5.0, "boss_utility": 3.0, "survivability": 2.0, "utility": 1.0,
                "economy": 1.0}
DEFAULT_MIN_SCORE = 0.0
SLOTS = 3
EXPECTED_OFFERS = 3


@dataclass(frozen=True)
class Offer:
    slot: int                       # 0, 1 or 2, left to right
    card_id: object = None          # a catalog id, or None when the card was not recognized
    price: object = None            # a non-negative int, or None when unread
    price_ambiguous: bool = False   # the reader got conflicting readings: treated like unread
    name_read: str = ""             # the raw reading, for diagnostics


@dataclass(frozen=True)
class Ranked:
    slot: int
    card_id: object
    score: object                   # None for an unknown offer
    price: object
    contributions: tuple = ()       # ((effect, value, weight, product), ...)
    excluded: str = ""              # why it cannot be chosen ("" if it can)
    stack_notes: tuple = ()         # unquantified duplicate effects the game states (not scored)
    owned_at_least: int = 0         # verified owned copies (a lower bound); 0 when unknown


@dataclass(frozen=True)
class Choice:
    action: str                     # "buy", "skip" or "hold"
    reason: str
    slot: object = None
    card_id: object = None
    score: object = None
    price: object = None
    ranking: tuple = ()
    passed_over: tuple = ()          # ((slot, card_id, price), ...) better cards the currency could not cover
    sends_input: bool = False


def score_card(card, weights, owned=0):
    """Weighted score of one copy. `owned` verified copies add the owner-supplied per-copy `duplicate_delta`, if any
    (none is shipped: the game does not state a per-stack improvement)."""
    effects = dict(card.effects)
    for effect, delta in card.duplicate_delta.items():
        effects[effect] = effects.get(effect, 0.0) + delta * owned
    parts = tuple((effect, value, weights.get(effect, 0.0), value * weights.get(effect, 0.0))
                  for effect, value in sorted(effects.items()))
    return sum(p[3] for p in parts), parts


def stack_notes(card, owned):
    if card.facts is None or not card.facts.duplicates:
        return ()
    return tuple(f"duplicates {d.effect} {d.change} ({'by ' + str(d.amount) if d.amount is not None else 'amount not stated by the game'}"
                 f"{'; not scored' if not card.duplicate_delta else ''}){'; owned at least %d' % owned if owned else ''}"
                 for d in card.facts.duplicates)


def rank(offers, catalog, currency, weights=None, min_score=DEFAULT_MIN_SCORE, ledger=None):
    weights = THOR_WEIGHTS if weights is None else weights
    offers = tuple(offers)
    if len(offers) != EXPECTED_OFFERS:
        return Choice("hold", f"incomplete_offer_set: exactly {EXPECTED_OFFERS} offers are shown, {len(offers)} were read")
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
        owned = ledger.at_least(o.card_id) if ledger is not None else 0
        if not card.effects:
            ranked.append(Ranked(o.slot, o.card_id, None, o.price, (), "unrated_card", stack_notes(card, owned), owned))
            continue
        total, parts = score_card(card, weights, owned)
        ranked.append(Ranked(o.slot, o.card_id, total, o.price, parts, "", stack_notes(card, owned), owned))
    ranking = tuple(ranked)
    candidates = [r for r in ranked if not r.excluded]
    if not candidates:
        return Choice("skip", "no_recognized_card: unknown cards are never bought", ranking=ranking)
    flags = {o.slot: o.price_ambiguous for o in offers}
    candidates.sort(key=lambda r: (-r.score, -_effect(catalog, r, "damage"), -_effect(catalog, r, "wave_clear"),
                                   r.price if _price_ok(r.price) else float("inf"), r.slot))
    if candidates[0].score <= min_score:
        best = candidates[0]
        return Choice("skip", f"no_positive_value_option: best score is not above {min_score:g}", best.slot,
                      best.card_id, best.score, best.price, ranking)
    if not _currency_ok(currency):
        best = candidates[0]
        reason = "currency_unread" if currency is None else "currency_invalid"
        return Choice("hold", f"{reason}: affordability cannot be checked", best.slot, best.card_id, best.score,
                      best.price, ranking)
    passed = []
    for r in candidates:
        if r.score <= min_score:
            break                                    # this card and every one below it are not worth buying
        if flags.get(r.slot) or not _price_ok(r.price):
            reason = "price_ambiguous" if flags.get(r.slot) else ("price_unread" if r.price is None else "price_invalid")
            return Choice("hold", f"{reason}: slot {r.slot} may be affordable, so a lower-ranked card cannot be chosen",
                          r.slot, r.card_id, r.score, r.price, ranking, tuple(passed))
        if r.price > currency:
            passed.append((r.slot, r.card_id, r.price))
            continue
        why = "highest_weighted_score" if not passed else (
            f"best_affordable: passed over {len(passed)} better card(s) the currency ({currency}) cannot cover")
        return Choice("buy", why, r.slot, r.card_id, r.score, r.price, ranking, tuple(passed))
    if passed:
        best = candidates[0]
        return Choice("skip", f"no_affordable_positive_value_option: every positive-value card costs more than {currency}",
                      best.slot, best.card_id, best.score, best.price, ranking, tuple(passed))
    best = candidates[0]
    return Choice("skip", f"no_positive_value_option: best score is not above {min_score:g}", best.slot, best.card_id,
                  best.score, best.price, ranking)


def _price_ok(price):
    return isinstance(price, int) and not isinstance(price, bool) and price >= 0


def _currency_ok(currency):
    return isinstance(currency, int) and not isinstance(currency, bool) and currency >= 0


def _effect(catalog, ranked, name):
    card = catalog.get(ranked.card_id)
    return card.effects.get(name, 0.0) if card else 0.0
