"""Feature #6 (Arcana Store): READ-ONLY data-contract check across the isolated ranking, transaction book and ledger.
PURE, offline, NOT wired into the runtime. It selects no action, buys nothing, reads no screen and sends no input.

It answers one question: do the pieces of data these isolated modules exchange agree with each other? It REPORTS
disagreements and never reconciles, repairs, completes or hides them: nothing here changes a book, a ledger or a choice
(the tests compare the serialized book and the ledger snapshot before and after).

Three kinds of statement are kept apart, because the project has not observed several facts it would need:
  * OBSERVED  - what a reader or the screen supplied (a price, a currency reading, an indicator registered as
                decisive). No decisive indicator is registered anywhere today, so NO confirmation is observed.
  * DECLARED  - what a caller or the operator STATED and the model cannot verify: an operator's "purchased"
                statement, the match boundary (`new_match`), the points earned, a ledger's `history_complete`.
  * UNKNOWN   - stated explicitly, never filled in: an unknown match, unknown points earned, an unread price.

Findings have a `severity`:
  contradiction - two records of the same data disagree (the check never decides which one is right);
  anomaly       - a value is unexpected under an owner-confirmed rule but disagrees with nothing (for example a price
                  other than the one-point cost, M3);
  unknown       - a fact the contracts need is unknown, reported so it cannot be mistaken for "fine".
`Report.consistent` is True only when there is no contradiction; it says nothing about the game.
"""
from dataclasses import dataclass, field

from scripts import arcana_transactions as tx

CONTRADICTION, ANOMALY, UNKNOWN = "contradiction", "anomaly", "unknown"
_CURRENCY_AGAINST = {"currency_unchanged", "currency_changed_unexpectedly"}


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    subject: str            # a record id, a card id or a field name
    detail: str


@dataclass(frozen=True)
class Report:
    findings: tuple
    provenance: dict = field(default_factory=dict)

    @property
    def consistent(self):
        return not any(f.severity == CONTRADICTION for f in self.findings)

    def codes(self, severity=None):
        return [f.code for f in self.findings if severity in (None, f.severity)]


def _proof(record):
    return [e for e in record["evidence"] if e["kind"].startswith(tx._PROOF_KINDS)]


def provenance(book, points_earned=None):
    """How each fact the contracts depend on is known. Counts only; nothing is inferred."""
    operator = indicator = 0
    for r in book.records:
        if r["state"] != tx.CONFIRMED:
            continue
        kinds = [e["kind"] for e in _proof(r)]
        if any(k.startswith("indicator_present") for k in kinds):
            indicator += 1
        elif kinds:
            operator += 1
    contradicted = sum(1 for r in book.records if r["state"] == tx.CONFIRMED
                       and {e["kind"] for e in r["evidence"]} & _CURRENCY_AGAINST)
    return {
        "confirmations_contradicted_by_currency": contradicted,
        "confirmations_operator_declared": operator,
        "confirmations_indicator_observed": indicator,
        "decisive_indicators_registered": list(book.decisive_indicators),
        "match": "declared" if book.match is not None else "unknown",
        "points_earned": "declared" if points_earned is not None else "unknown",
    }


def check_book(book, catalog=None):
    out = []
    seen, highest = set(), 0
    declared = {m["id"] for m in book.matches}
    for r in book.records:
        rid = r.get("id", "?")
        found = tx._ID.match(rid) if isinstance(rid, str) else None
        if rid in seen:
            out.append(Finding("BK_DUPLICATE_ID", CONTRADICTION, rid, "two records share an id"))
        seen.add(rid)
        if not found:
            out.append(Finding("BK_ID_FORMAT", CONTRADICTION, str(rid), "an id is t followed by a number"))
        else:
            highest = max(highest, int(found.group(1)))
        if r["state"] not in tx.STATES:
            out.append(Finding("BK_STATE_UNKNOWN", CONTRADICTION, rid, f"state {r['state']!r} is not one of {tx.STATES}"))
        if r["state"] == tx.CONFIRMED and not _proof(r):
            out.append(Finding("BK_CONFIRMED_WITHOUT_PROOF", CONTRADICTION, rid, "confirmed with no operator or indicator evidence"))
        kinds = {e["kind"] for e in r["evidence"]}
        if {"operator_purchased", "operator_not_purchased"} <= kinds:
            out.append(Finding("BK_CONTRADICTORY_STATEMENTS", CONTRADICTION, rid, "the operator both confirmed and denied this purchase"))
        if r["state"] == tx.CONFIRMED and kinds & _CURRENCY_AGAINST:
            out.append(Finding("BK_CONFIRMED_AGAINST_CURRENCY", CONTRADICTION, rid,
                               "confirmed, yet a balance reading disagrees (" + ", ".join(sorted(kinds & _CURRENCY_AGAINST))
                               + "); a reading may be late, so neither record is called wrong"))
        if r["state"] == tx.REJECTED and not any(e["kind"] == "operator_not_purchased" for e in r["evidence"]):
            out.append(Finding("BK_REJECTED_WITHOUT_STATEMENT", CONTRADICTION, rid, "only an operator statement may reject"))
        for e in r["evidence"]:
            if e["kind"].startswith("indicator_present:") and e["kind"].split(":", 1)[1] not in book.decisive_indicators:
                out.append(Finding("BK_INDICATOR_NOT_REGISTERED", CONTRADICTION, rid,
                                   f"evidence {e['kind']!r} claims an observation no registered decisive indicator supports"))
        if r["match"] is not None and r["match"] not in declared:
            out.append(Finding("BK_MATCH_UNDECLARED", CONTRADICTION, rid, f"match {r['match']!r} was never declared"))
        if r["exported"] and r["state"] != tx.CONFIRMED:
            out.append(Finding("BK_EXPORTED_NOT_CONFIRMED", CONTRADICTION, rid, f"marked exported while {r['state']}"))
        if catalog is not None and catalog.get(r["card_id"]) is None:
            out.append(Finding("BK_CARD_NOT_IN_CATALOG", CONTRADICTION, rid, f"card {r['card_id']!r} is not in the catalog"))
        if r["price"] is None:
            out.append(Finding("BK_PRICE_UNREAD", UNKNOWN, rid, "the price was not read; the cost is only assumed"))
        elif r["price"] != tx.CARD_COST:
            out.append(Finding("BK_PRICE_UNEXPECTED", ANOMALY, rid, f"price {r['price']} differs from the one-point cost"))
        if r["currency_before"] is not None and r["currency_before"] > tx.POINTS_PER_STANDARD_MATCH:
            out.append(Finding("BK_BALANCE_ABOVE_STANDARD", ANOMALY, rid,
                               f"balance read {r['currency_before']}, above the five points of a standard match (M2); other match types are unobserved"))
        if r["price"] is not None and r["currency_before"] is not None and r["currency_before"] < r["price"]:
            out.append(Finding("BK_CLICK_UNAFFORDABLE", CONTRADICTION, rid,
                               f"currency read {r['currency_before']} is below the price {r['price']}"))
    out += _currency_sequence(book)
    if book.records and book.next_id <= highest:
        out.append(Finding("BK_NEXT_ID_LOW", CONTRADICTION, "next_id", f"next id {book.next_id} would reuse t{highest}"))
    if book.matches and book.match != book.matches[-1]["id"]:
        out.append(Finding("BK_CURRENT_MATCH_NOT_LAST", CONTRADICTION, "match", "the current match is not the last declared one"))
    if book.match is None:
        out.append(Finding("BK_MATCH_UNKNOWN", UNKNOWN, "match", "no match declared: per-match capacity is not evaluable"))
    if not book.decisive_indicators:
        out.append(Finding("BK_NO_DECISIVE_INDICATOR", UNKNOWN, "decisive_indicators",
                           "none registered: no purchase can be confirmed by observation, only by an operator statement"))
    live = [r for r in book._scoped() if r["state"] not in tx.RELEASES_CAPACITY]
    for visit in sorted({r["visit"] for r in live}):
        n = sum(1 for r in live if r["visit"] == visit)
        if n > book.max_per_visit:
            out.append(Finding("BK_VISIT_OVER_LIMIT", CONTRADICTION, f"visit {visit}", f"{n} live records, limit {book.max_per_visit}"))
    if book.match is not None and book.max_per_match is not None and len(live) > book.max_per_match:
        out.append(Finding("BK_MATCH_OVER_CEILING", CONTRADICTION, book.match, f"{len(live)} live records, ceiling {book.max_per_match}"))
    return out


def _currency_sequence(book):
    """Within one visit the balance can only fall. For consecutive clicks of the same match and visit, the later reading
    must lie in the range the earlier click allows: exactly (reading - price) after a confirmed click, the reading itself
    after a rejected one, anything from (reading - price) to the reading while its outcome is unknown. A reading outside
    that range is two records of the same balance disagreeing; the check does not say which one is wrong."""
    out = []
    last = {}
    for r in book.records:
        key = (r["match"], r["visit"])
        prev = last.get(key)
        if prev is not None and None not in (prev["currency_before"], prev["price"], r["currency_before"]):
            high = prev["currency_before"]
            low = high - prev["price"]
            if prev["state"] == tx.CONFIRMED:
                high = low
            elif prev["state"] == tx.REJECTED:
                low = high
            if not low <= r["currency_before"] <= high:
                out.append(Finding("BK_CURRENCY_SEQUENCE", CONTRADICTION, r["id"],
                                   f"read {r['currency_before']} after {prev['id']} ({prev['state']}), which allows {low} to {high}"))
        last[key] = r
    return out


def check_points(book, points_earned=None):
    out = []
    if book.match is None and points_earned is not None:
        out.append(Finding("PT_SCOPE_UNKNOWN", UNKNOWN, "match", "points were declared for an unknown match: the remaining range has no match to belong to"))
    if any(r["state"] not in tx.STATES for r in book.records):
        # points are not evaluated over a record the book cannot classify (BK_STATE_UNKNOWN already reports it)
        return [Finding("PT_NOT_EVALUABLE", UNKNOWN, "points_earned", "a record has an unrecognized state; no point count is given")]
    if points_earned is not None and book.match is not None:
        # Earned points are never displayed. A balance read in the shop plus the points already confirmed spent in the same
        # match is a LOWER bound on what was earned, so a declared total below it contradicts the reading (for example a
        # balance left over from before a match boundary). Only CONFIRMED spends count: an unresolved click is uncertain.
        spent = 0
        for r in book.records:
            if r["match"] != book.match:
                continue
            if r["currency_before"] is not None and r["currency_before"] + spent > points_earned:
                out.append(Finding("PT_BALANCE_ABOVE_DECLARED", CONTRADICTION, r["id"],
                                   f"balance read {r['currency_before']} plus {spent} confirmed spent exceeds the {points_earned} points declared for {book.match}"))
            if r["state"] == tx.CONFIRMED:
                spent += tx.CARD_COST if r["price"] is None else r["price"]
    summary = book.points_summary(points_earned)
    total = sum(summary["counts"].values())
    if total != len(book._scoped()):
        out.append(Finding("PT_COUNTS_DIFFER_FROM_SCOPE", CONTRADICTION, "counts", f"{total} counted, {len(book._scoped())} in scope"))
    if summary["status"] == "unknown_points_earned":
        out.append(Finding("PT_EARNED_UNKNOWN", UNKNOWN, "points_earned", "not declared: the remaining points are not a number"))
    elif summary["status"] == "over_committed":
        out.append(Finding("PT_OVER_COMMITTED", CONTRADICTION, "points_earned",
                           f"declared {points_earned} points but {summary['confirmed_points']} are confirmed spent"))
    elif summary["remaining_low"] < 0:
        out.append(Finding("PT_POSSIBLY_OVER_COMMITTED", ANOMALY, "points_earned",
                           f"clicks that may have succeeded would exceed the {points_earned} declared points"))
    return out


def check_ledger(book, ledger):
    out = []
    if ledger.match != book.match:
        out.append(Finding("LG_MATCH_DIFFERS", CONTRADICTION, "match", f"ledger {ledger.match!r}, book {book.match!r}"))
        return out                    # counts of different scopes are not comparable; nothing is reconciled across them
    for line in book.reconcile(ledger):
        out.append(Finding("LG_RECONCILE", CONTRADICTION, line.split(":", 1)[0], line))
    if len(ledger.evidence) != ledger.total():
        out.append(Finding("LG_EVIDENCE_COUNT", CONTRADICTION, "evidence", f"{len(ledger.evidence)} evidence entries, total {ledger.total()}"))
    if ledger.history_complete:
        owned = book.owned_summary()
        unsure = owned["upper_total"] - owned["confirmed_total"]
        if unsure or owned["confirmed_unknown_match_excluded"]:
            out.append(Finding("LG_EXACT_NOT_SUPPORTED", CONTRADICTION, "history_complete",
                               f"declared complete, but the book holds {unsure} clicks that may have bought a card and "
                               f"{owned['confirmed_unknown_match_excluded']} confirmed records of an unknown match left out: an exact count is not supported"))
        out.append(Finding("LG_HISTORY_DECLARED_COMPLETE", UNKNOWN, "history_complete",
                           "declared by the caller, not observed: exact counts rest on that declaration"))
    return out


def check_choice(choice, record, catalog=None, currency=None):
    """Compare a ranking `Choice` with the book record made for it. The check never decides whether to buy."""
    out = []
    rid = record["id"]
    if choice.action != "buy":
        out.append(Finding("CH_RECORD_WITHOUT_BUY", CONTRADICTION, rid, f"the ranking said {choice.action!r}, but a click was recorded"))
        return out
    if choice.slot != record["slot"]:
        out.append(Finding("CH_SLOT_DIFFERS", CONTRADICTION, rid, f"ranked slot {choice.slot}, recorded slot {record['slot']}"))
    if choice.card_id != record["card_id"]:
        out.append(Finding("CH_CARD_DIFFERS", CONTRADICTION, rid, f"ranked {choice.card_id!r}, recorded {record['card_id']!r}"))
    if choice.price != record["price"]:
        out.append(Finding("CH_PRICE_DIFFERS", CONTRADICTION, rid, f"ranked price {choice.price!r}, recorded {record['price']!r}"))
    if currency is not None and currency != record["currency_before"]:
        out.append(Finding("CH_CURRENCY_DIFFERS", CONTRADICTION, rid, f"ranked on {currency!r}, recorded {record['currency_before']!r}"))
    if catalog is not None and catalog.get(choice.card_id) is None:
        out.append(Finding("CH_CARD_NOT_IN_CATALOG", CONTRADICTION, rid, f"{choice.card_id!r} is not in the catalog"))
    return out


def check_all(book, ledger=None, catalog=None, points_earned=None, choices=()):
    """`choices` is a sequence of (Choice, record id, currency or None). Returns a Report; changes nothing."""
    findings = list(check_book(book, catalog)) + list(check_points(book, points_earned))
    if ledger is not None:
        findings += check_ledger(book, ledger)
    for choice, tid, currency in choices:
        findings += check_choice(choice, book.get(tid), catalog, currency)
    return Report(tuple(findings), provenance(book, points_earned))
