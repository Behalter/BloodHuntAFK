"""Feature #6 (Arcana Store): the conservative transaction-accounting model. PURE bookkeeping, offline, input-free,
NOT wired into the runtime and NOT connected to purchase execution. Nothing here clicks, presses or reads a screen.

It answers one question safely: "may another purchase be attempted now?" It replaces the accounting weakness found in
scripts/arcana_controller.py (provisional id BUG-006, unfiled): the controller counted only CONFIRMED purchases against
its limits, so an unconfirmed click that may have succeeded left the capacity looking unused. The controller itself is
unchanged; this model is the reviewed design that a later, separately approved phase would use.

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

SCHEMA = 1
PENDING, CORROBORATED, CONFIRMED, REJECTED, UNRESOLVED = "pending", "corroborated", "confirmed", "rejected", "unresolved"
STATES = (PENDING, CORROBORATED, CONFIRMED, REJECTED, UNRESOLVED)
RELEASES_CAPACITY = (REJECTED,)
OUTCOMES = ("purchased", "not_purchased", "unknown")
STATEMENT_MAX = 200
MAX_TRANSACTIONS = 5000               # a file larger than this is treated as corrupt, never trimmed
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

    def __init__(self, allowed, reasons, round_limit, caveats=()):
        self.allowed, self.reasons, self.round_limit, self.caveats = allowed, tuple(reasons), round_limit, tuple(caveats)

    def __repr__(self):
        return f"Decision(allowed={self.allowed}, reasons={self.reasons}, round_limit={self.round_limit}, caveats={self.caveats})"


class TransactionBook:
    def __init__(self, max_per_visit=1, max_per_opportunity=1, max_unverified_streak=3, session_ceiling=1000,
                 decisive_indicators=()):
        self.max_per_visit, self.max_per_opportunity = max_per_visit, max_per_opportunity
        self.max_unverified_streak, self.session_ceiling = max_unverified_streak, session_ceiling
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

    def _live(self):
        return [r for r in self.records if r["state"] not in RELEASES_CAPACITY]

    def _trailing_unverified(self):
        n = 0
        for record in reversed(self.records):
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
        if any(r["state"] == PENDING for r in self.records):
            reasons.append("transaction_outstanding")
        if any(r["state"] == UNRESOLVED and not r["reviewed"] for r in self.records):
            reasons.append("unresolved_transaction_not_reviewed")
        if self._trailing_unverified() >= self.max_unverified_streak:
            reasons.append("unverified_streak")
        live = self._live()
        if sum(1 for r in live if r["visit"] == self.visit) >= self.max_per_visit:
            reasons.append("visit_limit")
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
        return Decision(not reasons, reasons, round_limit, caveats)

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
                  "currency_before": currency_before, "visit": self.visit, "opportunity": opportunity,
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
        record["reviewed"] = True
        self._note(record, f"operator_{outcome}", text)
        if outcome == "purchased":
            record["state"], record["reason"] = CONFIRMED, "operator statement: purchased"
        elif outcome == "not_purchased":
            record["state"], record["reason"] = REJECTED, "operator statement: not purchased"
        elif record["state"] in (PENDING, CORROBORATED):
            record["state"], record["reason"] = UNRESOLVED, "operator could not tell"
        return record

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
        sent = []
        for record in self.records:
            if record["state"] == CONFIRMED and not record["exported"]:
                proof = [e for e in record["evidence"] if e["kind"].startswith(("operator_purchased", "indicator_present"))]
                if not proof:
                    continue
                ledger.record_verified(record["card_id"], f"{proof[-1]['kind']}: {proof[-1]['detail']}")
                record["exported"] = True
                sent.append(record["id"])
        return sent

    # ---------------------------------------------------------------------------------------------------------
    # persistence (offline design, isolated test data only)
    # ---------------------------------------------------------------------------------------------------------
    def _body(self):
        return {"schema": SCHEMA, "visit": self.visit, "next_id": self.next_id, "records": self.records}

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
        if not isinstance(body, dict) or body.get("schema") != SCHEMA:
            raise ValueError("unsupported schema")
        records, seen = body.get("records"), set()
        if not isinstance(records, list) or len(records) > MAX_TRANSACTIONS:
            raise ValueError("records")
        for r in records:
            if not isinstance(r, dict) or r.get("state") not in STATES or not isinstance(r.get("id"), str) or r["id"] in seen:
                raise ValueError("record")
            seen.add(r["id"])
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
        if not isinstance(body.get("visit"), int) or not isinstance(body.get("next_id"), int) or body["next_id"] < len(records) + 1:
            raise ValueError("counters")
        self.records, self.visit, self.next_id = records, body["visit"], body["next_id"]
        for record in self.records:                      # a restart turns an in-flight click into an unknown outcome
            if record["state"] == PENDING:
                record["state"], record["reason"], record["reviewed"] = UNRESOLVED, "interrupted by a restart", False
                self._note(record, "restart", "the application restarted with this click outstanding; outcome unknown")
                self.recovered.append(record["id"])
