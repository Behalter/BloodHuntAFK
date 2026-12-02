"""Feature #6 (Arcana Store): the conservative transaction-accounting model. PURE bookkeeping, offline, input-free,
NOT wired into the runtime and NOT connected to purchase execution. Nothing here clicks, presses or reads a screen.

It keeps honest books of decided clicks, and answers one question conservatively: "may another purchase be attempted
now?" It isolates the accounting weakness behind BUG-006 (approved designation: "Unresolved Arcana transaction bypasses
purchase limits"; a defect designation, not a GitHub issue number): scripts/arcana_controller.py counted only CONFIRMED
purchases against its limits, so an unconfirmed click that may have spent a point left the capacity looking unused. The
controller itself is UNCHANGED and still has that defect (BUG-006 stays open); this model is not connected to it.

Game mechanics this model follows (owner-confirmed, docs/research/arcana_requirements_baseline.md): a standard match
offers five Arcana points (one at the start, one after each of four waves, none after the boss), every card costs one
point, points accumulate, and acquired bonuses RESET at the start of each match (M2, M3, M4, M11). Records are therefore
MATCH-SCOPED. The model does not detect a match boundary: the caller declares one (`new_match`, with a stated basis) and
a match is "unknown" (None) until it does. The older one-purchase-per-visit and one-purchase-per-round limits are NOT
game rules; they remain only as the conservative, configurable safeguards `max_per_visit` and `max_per_opportunity`
(baseline D1, D3: whether any safeguard replaces them is a PM decision), and the round identity stays caller-supplied
or unknown. A per-match ceiling (`max_per_match`, default 5, from M2) is an anomaly guard on possibly-spent points.

States of a transaction (the click has been decided; whether it bought anything is the question):
  pending       the click was made and no evidence has arrived yet
  corroborated  the balance fell by exactly the price. That is a CORROBORATING signal only; it is not confirmation
  confirmed     decisive evidence: a registered confirmation indicator seen present, or an operator statement that
                the purchase happened (with the evidence stated)
  rejected      an operator statement that the purchase did not happen (with the evidence stated)
  unresolved    the outcome is unknown: timeout, interruption, store closed, ambiguous or conflicting evidence, a
                restart, or no evidence at all

Invariants (each has tests and mutation checks):
  1. Only `rejected` releases capacity. Pending, corroborated, confirmed and unresolved ALL count as used.
  2. A timeout is not proof of failure: it makes a pending transaction `unresolved`, never `rejected`.
  3. An operator REVIEW (acknowledging the hold) is not an outcome: the transaction stays `unresolved` and keeps
     counting. Only an operator statement of the outcome, with stated evidence, resolves it, and "unknown" is an
     allowed answer that resolves nothing.
  4. A round identity is never invented. `opportunity=None` means UNKNOWN and is stored as None; the round limit is then
     reported as `not_evaluable_unknown_round`, never as zero used.
  5. Missing evidence is not verified absence: an unreadable balance, an unread price, an absent indicator or an
     unavailable record store never counts as "nothing happened". An unavailable store blocks every purchase.
  6. A currency change alone never confirms and never reaches the owned ledger.
  7. A restart never turns an in-flight transaction into unused capacity: pending becomes `unresolved` on recovery.
  8. A match boundary preserves every record. An older match's unresolved transactions stay unresolved and visible
     (`historical_unresolved`) and can still be resolved by the operator, but they do not block the new match and never
     reach its ownership counts. A click still outstanding when a match ends becomes `unresolved`, never `rejected`.
  9. Capacity is counted conservatively, ownership exactly: a record of UNKNOWN match counts against capacity (it might
     belong to the current match) but never counts toward an ownership total (its match is unknown).
 10. An accounting entry is made once: a transaction reaches the ledger at most once, a ledger ignores a repeated source
     id, ids are never reused, and a terminal outcome (confirmed or rejected) is never silently reversed.
 11. Ownership and points are reported as bounds with unknown stated explicitly (`status` fields, None), never as a
     guessed exact figure. The caller declares the points earned; the model never infers it.

What this model cannot know (interface-dependent, reported as blocked, not guessed): what the store shows after a
purchase (so no confirmation indicator is registered by default and `decisive_indicators` is empty), the real
acknowledgement delay (the caller decides when to call `timeout`), and the round identity (supplied by the caller or
unknown). See docs/research/arcana_transaction_safety.md.

Persistence here is an OFFLINE design exercised with isolated test data (`save`, `load`). It is not used by the runtime
and it never touches an existing user file.
"""
import hashlib
import json
import os
import re
import tempfile

from scripts.arcana_ledger import OwnedLedger

SCHEMA = 2
SUPPORTED_SCHEMAS = (1, 2)            # schema 1 (no match scope) is migrated with every match UNKNOWN, never guessed
PENDING, CORROBORATED, CONFIRMED, REJECTED, UNRESOLVED = "pending", "corroborated", "confirmed", "rejected", "unresolved"
STATES = (PENDING, CORROBORATED, CONFIRMED, REJECTED, UNRESOLVED)
RELEASES_CAPACITY = (REJECTED,)
OUTCOMES = ("purchased", "not_purchased", "unknown")
STATEMENT_MAX = 200
MAX_TRANSACTIONS = 5000               # a file larger than this is treated as corrupt, never trimmed
MATCH_ID_MAX = 64
CARD_COST = 1                         # owner-confirmed (M3): every card costs one point
POINTS_PER_STANDARD_MATCH = 5         # owner-confirmed (M2): 1 at the start + 1 after each of 4 waves, none after the boss
_ID = re.compile(r"^t([0-9]+)$")
_PROOF_KINDS = ("operator_purchased", "indicator_present")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

LOAD_OK, LOAD_ABSENT, LOAD_UNAVAILABLE, LOAD_CORRUPT = "ok", "absent", "unavailable", "corrupt"


class TransactionError(ValueError):
    pass


def _statement(text):
    if not isinstance(text, str) or not text.strip():
        raise TransactionError("a statement of the evidence is required")
    text = text.strip()
    if len(text) > STATEMENT_MAX or _CONTROL.search(text):
        raise TransactionError(f"a statement is plain text of at most {STATEMENT_MAX} characters")
    return text


class Decision:
    """The answer to `check`: allowed or not, every reason, whether the round limit could be evaluated, and caveats."""

    def __init__(self, allowed, reasons, round_limit, caveats=(), match_scope="unknown"):
        self.allowed, self.reasons, self.round_limit, self.caveats = allowed, tuple(reasons), round_limit, tuple(caveats)
        self.match_scope = match_scope            # "declared" or "unknown": whether the match ceiling could be evaluated

    def __repr__(self):
        return (f"Decision(allowed={self.allowed}, reasons={self.reasons}, round_limit={self.round_limit}, "
                f"caveats={self.caveats}, match_scope={self.match_scope})")


class TransactionBook:
    def __init__(self, max_per_visit=1, max_per_opportunity=1, max_unverified_streak=3, session_ceiling=1000,
                 decisive_indicators=(), max_per_match=POINTS_PER_STANDARD_MATCH):
        self.max_per_visit, self.max_per_opportunity = max_per_visit, max_per_opportunity
        self.max_unverified_streak, self.session_ceiling = max_unverified_streak, session_ceiling
        self.max_per_match = max_per_match                         # anomaly guard on possibly-spent points per declared match
        self.match = None                                          # the current match id; None = UNKNOWN
        self.matches = []                                          # declared matches in order: {"id", "basis"}
        self.decisive_indicators = tuple(decisive_indicators)      # EMPTY until the real confirmation UI is observed
        self.records = []                                          # list of dicts, see begin()
        self.visit = 0
        self.next_id = 1
        self.available = True                                      # False: the record store could not be trusted
        self.unavailable_reason = ""
        self.recovered = []                                        # ids turned unresolved by a restart
        self.fresh_statement = ""                                  # the operator's statement when a fresh start was declared (in memory only)

    # ---------------------------------------------------------------------------------------------------------
    # lookups
    # ---------------------------------------------------------------------------------------------------------
    def get(self, tid):
        for record in self.records:
            if record["id"] == tid:
                return record
        raise TransactionError(f"no transaction {tid!r}")

    def _in_scope(self, record):
        """Capacity scope (conservative): the current match's records, plus records of UNKNOWN match when the current
        match is the first one declared (they might belong to it). With no declared match every record counts."""
        if self.match is None or record["match"] == self.match:
            return True
        return record["match"] is None and bool(self.matches) and self.matches[0]["id"] == self.match

    def _scoped(self):
        return [r for r in self.records if self._in_scope(r)]

    def _live(self):
        return [r for r in self._scoped() if r["state"] not in RELEASES_CAPACITY]

    def historical_unresolved(self):
        """Ids of unresolved (or corroborated) records OUTSIDE the current scope: preserved, visible, not blocking."""
        return [r["id"] for r in self.records if not self._in_scope(r) and r["state"] in (UNRESOLVED, CORROBORATED, PENDING)]

    def _trailing_unverified(self):
        n = 0
        for record in reversed(self._scoped()):
            if record["state"] in (CONFIRMED, REJECTED):
                break
            n += 1
        return n

    # ---------------------------------------------------------------------------------------------------------
    # may another purchase be attempted?
    # ---------------------------------------------------------------------------------------------------------
    def check(self, opportunity=None):
        reasons, caveats = [], []
        if not self.available:
            reasons.append(f"records_unavailable: {self.unavailable_reason}")
        if len(self.records) >= self.session_ceiling:
            reasons.append("session_ceiling")
        scoped = self._scoped()
        if any(r["state"] == PENDING for r in scoped):
            reasons.append("transaction_outstanding")
        if any(r["state"] == UNRESOLVED and not r["reviewed"] for r in scoped):
            reasons.append("unresolved_transaction_not_reviewed")
        if self._trailing_unverified() >= self.max_unverified_streak:
            reasons.append("unverified_streak")
        live = self._live()
        if sum(1 for r in live if r["visit"] == self.visit) >= self.max_per_visit:
            reasons.append("visit_limit")
        if self.match is None:
            scope = "unknown"
            caveats.append("match_unknown_points_ceiling_not_evaluable")
        else:
            scope = "declared"
            if self.max_per_match is not None and len(live) >= self.max_per_match:
                reasons.append("match_ceiling")
        if opportunity is None:
            round_limit = "not_evaluable_unknown_round"
            if any(r["state"] in (UNRESOLVED, CORROBORATED, PENDING) for r in live):
                reasons.append("unresolved_exists_and_round_is_unknown")
        else:
            round_limit = "evaluated"
            counted = []
            for r in live:
                if r["opportunity"] == opportunity:
                    counted.append(r)
                elif r["opportunity"] is None:
                    if r["state"] != CONFIRMED or r["visit"] == self.visit:
                        counted.append(r)            # it might be this round: counted conservatively
                    else:
                        caveats.append(f"confirmed_purchase_{r['id']}_has_unknown_round_and_is_not_counted")
            if len(counted) >= self.max_per_opportunity:
                reasons.append("round_limit")
        return Decision(not reasons, reasons, round_limit, caveats, scope)

    # ---------------------------------------------------------------------------------------------------------
    # transactions
    # ---------------------------------------------------------------------------------------------------------
    def begin(self, slot, card_id, price, currency_before, opportunity=None):
        """Record a decided click. Refused when `check` does not allow it: the limits cannot be bypassed from here.
        `price` and `currency_before` are what was READ (None = unread); `opportunity` is the caller's round identity
        or None (unknown) and is never replaced."""
        if not isinstance(card_id, str) or not card_id:
            raise TransactionError("a purchase names the identified card")
        if slot not in (0, 1, 2):
            raise TransactionError("slot must be 0, 1 or 2")
        for what, value in (("price", price), ("currency_before", currency_before)):
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                raise TransactionError(f"{what}: a non-negative whole number or None")
        decision = self.check(opportunity)
        if not decision.allowed:
            raise TransactionError("purchase not allowed: " + ", ".join(decision.reasons))
        record = {"id": f"t{self.next_id}", "slot": slot, "card_id": card_id, "price": price,
                  "currency_before": currency_before, "visit": self.visit, "opportunity": opportunity, "match": self.match,
                  "state": PENDING, "reason": "click made; no evidence yet", "reviewed": False, "exported": False,
                  "evidence": []}
        self.next_id += 1
        self.records.append(record)
        return record

    def _note(self, record, kind, detail):
        record["evidence"].append({"kind": str(kind), "detail": str(detail)[:STATEMENT_MAX]})

    def observe_currency(self, tid, currency):
        """A later balance reading (None = unread). Corroborates at most; never confirms."""
        record = self.get(tid)
        if record["state"] in (CONFIRMED, REJECTED):
            return record
        before, price = record["currency_before"], record["price"]
        if currency is None:
            self._note(record, "currency_unread", "no balance reading; not evidence either way")
        elif before is None or price is None:
            self._note(record, "currency_uninterpretable", "the balance or price was unread at click time")
        elif currency == before:
            self._note(record, "currency_unchanged", "no change seen; not proof that nothing was bought")
        elif before - currency == price:
            self._note(record, "currency_fell_by_price", "corroborating only")
            if record["state"] in (PENDING, UNRESOLVED):
                record["state"], record["reason"] = CORROBORATED, "balance fell by the price; no decisive evidence"
        else:
            self._note(record, "currency_changed_unexpectedly", f"{before} to {currency}, price {price}")
            if record["state"] == PENDING:
                record["state"], record["reason"] = UNRESOLVED, "balance changed in a way the price does not explain"
        return record

    def timeout(self, tid):
        """The caller's acknowledgement window passed. Not proof of failure."""
        record = self.get(tid)
        if record["state"] == PENDING:
            self._note(record, "timeout", "no evidence in the window; not proof of failure")
            record["state"], record["reason"] = UNRESOLVED, "timed out without evidence"
        return record

    def interrupted(self, tid, why):
        """Focus loss, pause, store closed or similar with the click outstanding."""
        record = self.get(tid)
        if record["state"] == PENDING:
            self._note(record, "interrupted", why)
            record["state"], record["reason"] = UNRESOLVED, f"interrupted: {why}"
        return record

    def record_indicator(self, tid, indicator, present, source):
        """A confirmation indicator seen (or not) on screen. Only an indicator REGISTERED at construction can count, and
        none is registered by default because the real confirmation UI has not been observed. An absent indicator never
        rejects: it may simply be late."""
        if indicator not in self.decisive_indicators:
            raise TransactionError(f"{indicator!r} is not a registered decisive indicator: the interface is not established")
        record = self.get(tid)
        if record["state"] in (CONFIRMED, REJECTED):
            return record
        if present:
            self._note(record, f"indicator_present:{indicator}", source)
            record["state"], record["reason"] = CONFIRMED, f"indicator {indicator} seen"
        else:
            self._note(record, f"indicator_absent:{indicator}", f"{source}; absence is not proof of failure")
            if record["state"] == PENDING:
                record["state"], record["reason"] = UNRESOLVED, "expected indicator not seen"
        return record

    # ---------------------------------------------------------------------------------------------------------
    # the operator
    # ---------------------------------------------------------------------------------------------------------
    def operator_review(self, tid):
        """The operator has LOOKED. This lifts the 'not reviewed' hold only; it decides nothing and frees nothing."""
        record = self.get(tid)
        record["reviewed"] = True
        self._note(record, "operator_review", "acknowledged; no outcome stated")
        return record

    def operator_resolve(self, tid, outcome, statement):
        """The operator states the outcome and the evidence. 'unknown' is allowed and resolves nothing."""
        if outcome not in OUTCOMES:
            raise TransactionError(f"outcome must be one of {OUTCOMES}")
        text = _statement(statement)
        record = self.get(tid)
        if (record["state"] == CONFIRMED and outcome == "not_purchased") or (record["state"] == REJECTED and outcome == "purchased"):
            raise TransactionError(f"{tid} is already {record['state']}: a contradicting statement is not applied silently")
        record["reviewed"] = True
        self._note(record, f"operator_{outcome}", text)
        if outcome == "purchased":
            record["state"], record["reason"] = CONFIRMED, "operator statement: purchased"
        elif outcome == "not_purchased":
            record["state"], record["reason"] = REJECTED, "operator statement: not purchased"
        elif record["state"] in (PENDING, CORROBORATED):
            record["state"], record["reason"] = UNRESOLVED, "operator could not tell"
        return record

    def new_match(self, match_id, basis):
        """The CALLER declares that a new match began (the model detects nothing). Every record is preserved. A click
        still outstanding becomes `unresolved`, never `rejected`. The visit counter restarts. The older match's
        unresolved records stay visible (`historical_unresolved`) and resolvable but no longer block, and never count
        toward the new match's ownership. A match id is never reused: that would silently re-open an old scope."""
        if not isinstance(match_id, str) or not match_id or len(match_id) > MATCH_ID_MAX or _CONTROL.search(match_id):
            raise TransactionError(f"a match id is plain text of 1 to {MATCH_ID_MAX} characters")
        text = _statement(basis)
        if any(m["id"] == match_id for m in self.matches):
            raise TransactionError(f"match {match_id!r} was already declared; a match id is not reused")
        converted = []
        for record in self._scoped():
            if record["state"] == PENDING:
                record["state"], record["reason"] = UNRESOLVED, "the match ended with this click outstanding"
                self._note(record, "match_ended", "outcome unknown; not proof of failure")
                converted.append(record["id"])
        self.matches.append({"id": match_id, "basis": text})
        self.match, self.visit = match_id, 0
        return converted

    def new_visit(self):
        """The store was seen closed and stable. Nothing unresolved is cleared by a new opening."""
        self.visit += 1

    def declare_fresh_start(self, statement):
        """The operator states that there is no earlier record (first run, or the old record was reviewed and set
        aside). Required to leave the unavailable state; the reason is kept in the evidence of the book."""
        self.fresh_statement = _statement(statement)
        self.available, self.unavailable_reason = True, ""

    # ---------------------------------------------------------------------------------------------------------
    # the owned ledger: confirmed only
    # ---------------------------------------------------------------------------------------------------------
    def export_verified(self, ledger):
        """Record each CONFIRMED, not yet exported transaction into an OwnedLedger with the evidence that confirmed it.
        Corroborated, unresolved, pending and rejected transactions never reach the ledger."""
        if ledger.match != self.match:
            raise TransactionError("the ledger and the book stand for different matches (or one is unknown): not exported")
        sent = []
        for record in self.records:
            if record["match"] != self.match:            # ownership needs the EXACT match: unknown or older never counts
                continue
            if record["state"] == CONFIRMED and not record["exported"]:
                proof = [e for e in record["evidence"] if e["kind"].startswith(_PROOF_KINDS)]
                if not proof:
                    continue
                counted = ledger.record_verified(record["card_id"], f"{proof[-1]['kind']}: {proof[-1]['detail']}",
                                                 source_id=self._source_id(record))
                record["exported"] = True
                if counted:
                    sent.append(record["id"])
        return sent

    def _source_id(self, record):
        return f"{record['match'] if record['match'] is not None else 'unknown-match'}:{record['id']}"

    def rebuild_ledger(self, history_complete=False):
        """A fresh ledger for the CURRENT match built only from its confirmed, proven records. A ledger lives in memory,
        so after a restart this restores it from the persisted book without double counting (a repeat call gives the
        same totals). Records of other or unknown matches never enter it."""
        ledger = OwnedLedger(history_complete=history_complete, match=self.match)
        for record in self.records:
            if record["match"] == self.match and record["state"] == CONFIRMED:
                proof = [e for e in record["evidence"] if e["kind"].startswith(_PROOF_KINDS)]
                if proof:
                    ledger.record_verified(record["card_id"], f"{proof[-1]['kind']}: {proof[-1]['detail']}",
                                           source_id=self._source_id(record))
                    record["exported"] = True
        return ledger

    # ---------------------------------------------------------------------------------------------------------
    # reports: bounds, with unknown stated explicitly (nothing here decides or allows anything)
    # ---------------------------------------------------------------------------------------------------------
    def points_summary(self, points_earned=None):
        """Points for the current scope. `points_earned` is DECLARED by the caller (None = unknown): the model never
        infers it from time, waves or the balance. A click's cost is its read price, or the confirmed card cost when the
        price was unread (and then listed under `price_unread`). Confirmed spends are certain; every other non-rejected
        click MAY have spent a point, so remaining points are a range, not a number."""
        if points_earned is not None and (isinstance(points_earned, bool) or not isinstance(points_earned, int) or points_earned < 0):
            raise TransactionError("points_earned: a non-negative whole number or None")
        scoped = self._scoped()
        counts = {state: 0 for state in STATES}
        confirmed = possible = 0
        price_unread, price_unexpected = [], []
        for r in scoped:
            counts[r["state"]] += 1
            cost = CARD_COST if r["price"] is None else r["price"]
            if r["price"] is None:
                price_unread.append(r["id"])
            elif r["price"] != CARD_COST:
                price_unexpected.append(r["id"])
            if r["state"] == CONFIRMED:
                confirmed += cost
            elif r["state"] != REJECTED:
                possible += cost
        if points_earned is None:
            remaining_low = remaining_high = None
            status = "unknown_points_earned"
        else:
            remaining_low, remaining_high = points_earned - confirmed - possible, points_earned - confirmed
            status = "over_committed" if remaining_high < 0 else "evaluated"
        live = len(self._live())
        return {"match": self.match, "match_scope": "declared" if self.match is not None else "unknown",
                "counts": counts, "confirmed_points": confirmed, "possibly_spent_points": possible,
                "points_earned": points_earned, "remaining_low": remaining_low, "remaining_high": remaining_high,
                "status": status, "price_unread": price_unread, "price_unexpected": price_unexpected,
                "over_match_ceiling": bool(self.match is not None and self.max_per_match is not None and live > self.max_per_match)}

    def owned_summary(self):
        """Ownership for the current match: `confirmed` is a LOWER bound (the model cannot see what the player owned
        before it started or acquisitions it did not record); `upper` adds clicks that may have succeeded. Records of an
        unknown or older match are excluded and counted separately, never merged in."""
        confirmed, possible = {}, {}
        excluded_unknown = excluded_older = 0
        for r in self.records:
            if r["match"] != self.match:
                if r["state"] == CONFIRMED:
                    if r["match"] is None:
                        excluded_unknown += 1
                    else:
                        excluded_older += 1
                continue
            if r["state"] == CONFIRMED:
                confirmed[r["card_id"]] = confirmed.get(r["card_id"], 0) + 1
            elif r["state"] != REJECTED:
                possible[r["card_id"]] = possible.get(r["card_id"], 0) + 1
        upper = dict(confirmed)
        for card, n in possible.items():
            upper[card] = upper.get(card, 0) + n
        return {"match": self.match, "confirmed": confirmed, "upper": upper, "exact": None,
                "confirmed_total": sum(confirmed.values()), "upper_total": sum(upper.values()),
                "confirmed_other_match_excluded": excluded_older, "confirmed_unknown_match_excluded": excluded_unknown}

    def reconcile(self, ledger):
        """Differences between a ledger and the confirmed records of the current match: an empty list means consistent."""
        if ledger.match != self.match:
            return ["ledger_match_differs"]
        problems = []
        expected = self.owned_summary()["confirmed"]
        actual = ledger.snapshot()
        for card in sorted(set(expected) | set(actual)):
            if actual.get(card, 0) != expected.get(card, 0):
                problems.append(f"{card}: ledger {actual.get(card, 0)} but {expected.get(card, 0)} confirmed")
        if ledger.total() != sum(actual.values()):
            problems.append("ledger_total_differs_from_card_counts")
        return problems

    # ---------------------------------------------------------------------------------------------------------
    # persistence (offline design, isolated test data only)
    # ---------------------------------------------------------------------------------------------------------
    def _body(self):
        return {"schema": SCHEMA, "visit": self.visit, "next_id": self.next_id, "match": self.match,
                "matches": self.matches, "records": self.records}

    @staticmethod
    def _digest(body):
        return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()

    def dumps(self):
        body = self._body()
        return json.dumps({"body": body, "sha256": self._digest(body)}, sort_keys=True, indent=1)

    def save(self, path):
        """Atomic write (temp file in the same folder, then replace). Refused when the store was unavailable: a corrupt
        file is never overwritten by an empty book."""
        if not self.available:
            raise TransactionError("records unavailable: refusing to overwrite the existing file")
        folder = os.path.dirname(os.path.abspath(path))
        fd, tmp = tempfile.mkstemp(prefix=".arcana_tx_", suffix=".tmp", dir=folder)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(self.dumps())
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, path)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    @classmethod
    def load(cls, path, **params):
        """Returns (book, status). Never raises for a bad file: an absent, unreadable or corrupt record store yields an
        UNAVAILABLE book that blocks every purchase, because missing records are not a record of nothing."""
        book = cls(**params)
        if not os.path.exists(path):
            return book._unavailable("no record file found: first run or lost file; the operator must declare which"), LOAD_ABSENT
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError) as exc:
            return book._unavailable(f"record file unreadable ({type(exc).__name__})"), LOAD_UNAVAILABLE
        try:
            wrapper = json.loads(text)
            body = wrapper["body"]
            if wrapper["sha256"] != cls._digest(body):
                raise ValueError("checksum mismatch")
            book._restore(body)
        except (ValueError, KeyError, TypeError) as exc:
            fresh = cls(**params)
            return fresh._unavailable(f"record file corrupt ({type(exc).__name__}: {str(exc)[:60]})"), LOAD_CORRUPT
        return book, LOAD_OK

    def _unavailable(self, reason):
        self.available, self.unavailable_reason = False, reason
        return self

    def _restore(self, body):
        """Validate EVERYTHING before touching the book: one bad field makes the whole file corrupt (never partly loaded,
        never trimmed). Schema 1 files (no match scope) are migrated with every match UNKNOWN."""
        if not isinstance(body, dict) or body.get("schema") not in SUPPORTED_SCHEMAS:
            raise ValueError("unsupported schema")
        scoped = body["schema"] >= 2
        records, seen = body.get("records"), set()
        if not isinstance(records, list) or len(records) > MAX_TRANSACTIONS:
            raise ValueError("records")
        matches, match = [], None
        if scoped:
            matches, match = body.get("matches"), body.get("match")
            if not isinstance(matches, list) or len(matches) > MAX_TRANSACTIONS:
                raise ValueError("matches")
            ids = []
            for m in matches:
                if (not isinstance(m, dict) or set(m) != {"id", "basis"} or not self._match_text(m["id"], MATCH_ID_MAX)
                        or not self._match_text(m["basis"], STATEMENT_MAX)):
                    raise ValueError("match entry")
                ids.append(m["id"])
            if len(set(ids)) != len(ids):
                raise ValueError("duplicate match")
            if match != (ids[-1] if ids else None):
                raise ValueError("current match")
        highest = 0
        for r in records:
            if not isinstance(r, dict) or r.get("state") not in STATES or not isinstance(r.get("id"), str) or r["id"] in seen:
                raise ValueError("record")
            seen.add(r["id"])
            found = _ID.match(r["id"])
            if not found:
                raise ValueError("record id")
            highest = max(highest, int(found.group(1)))
            if not scoped:
                r["match"] = None                         # migrated: the match was never recorded, so it stays unknown
            elif "match" not in r or (r["match"] is not None and r["match"] not in [m["id"] for m in matches]):
                raise ValueError("record match")
            if r.get("slot") not in (0, 1, 2) or not isinstance(r.get("card_id"), str) or not r["card_id"]:
                raise ValueError("record fields")
            for key in ("price", "currency_before"):
                v = r.get(key)
                if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0):
                    raise ValueError(key)
            if not isinstance(r.get("visit"), int) or isinstance(r["visit"], bool) or r["visit"] < 0:
                raise ValueError("visit")
            if not isinstance(r.get("reviewed"), bool) or not isinstance(r.get("exported"), bool):
                raise ValueError("flags")
            if not isinstance(r.get("evidence"), list) or not all(
                    isinstance(e, dict) and isinstance(e.get("kind"), str) and isinstance(e.get("detail"), str)
                    for e in r["evidence"]):
                raise ValueError("evidence")
            if not isinstance(r.get("reason"), str):
                raise ValueError("reason")
            opp = r.get("opportunity")
            if opp is not None and (isinstance(opp, bool) or not isinstance(opp, (str, int))):
                raise ValueError("opportunity")
            kinds = [e["kind"] for e in r["evidence"]]
            if r["state"] == CONFIRMED and not any(k.startswith(_PROOF_KINDS) for k in kinds):
                raise ValueError("confirmed without proof")      # a confirmed record must carry what confirmed it
            if r["state"] == REJECTED and "operator_not_purchased" not in kinds:
                raise ValueError("rejected without a statement")  # only an operator statement releases capacity
            if r["state"] == CORROBORATED and "currency_fell_by_price" not in kinds:
                raise ValueError("corroborated without its signal")
            if r["exported"] and r["state"] != CONFIRMED:
                raise ValueError("exported but not confirmed")
        if not isinstance(body.get("visit"), int) or isinstance(body["visit"], bool) or body["visit"] < 0:
            raise ValueError("visit counter")
        if not isinstance(body.get("next_id"), int) or isinstance(body["next_id"], bool) or body["next_id"] <= highest:
            raise ValueError("counters")                          # a counter at or below an existing id would reuse it
        self.records, self.visit, self.next_id = records, body["visit"], body["next_id"]
        self.matches, self.match = matches, match
        for record in self.records:                      # a restart turns an in-flight click into an unknown outcome
            if record["state"] == PENDING:
                record["state"], record["reason"], record["reviewed"] = UNRESOLVED, "interrupted by a restart", False
                self._note(record, "restart", "the application restarted with this click outstanding; outcome unknown")
                self.recovered.append(record["id"])

    @staticmethod
    def _match_text(value, limit):
        return isinstance(value, str) and bool(value.strip()) and len(value) <= limit and not _CONTROL.search(value)
