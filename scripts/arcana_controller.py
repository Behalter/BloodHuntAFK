"""Feature #6 (Arcana Store): the supervised purchase controller. PURE, offline, NOT wired into the runtime. Default OFF.

It never sends input. It decides, tick by tick, whether ONE purchase click would be allowed, and tracks its
acknowledgement. Its actions are symbolic (`click_offer` with a slot); a later, separately approved phase would turn
one into a click through the runtime's own guarded click path.

Two gates keep it a dry run until the real store has been seen:
  enabled      the owner turned the feature on (default False)
  ui_verified  the store's real UI, currency and purchase acknowledgement have been checked on the gaming PC
               (default False). While False the controller only PLANS: it records what it would have bought and
               returns no action.

With both on, a purchase needs ALL of these on the same observation (anything else holds, reason named):
  focus ok, not paused, the arbiter granted input (scripts.input_arbiter), the store open and stable, the wave phase
  `preparation`, no pending Rune action, a read currency and a read price, and a card the catalog identifies whose
  weighted score is worth buying and that the currency covers (scripts.arcana_ranking).

NOTE (2026-12-01, documentation only; no code below changed). This module predates the owner-confirmed mechanics in
docs/research/arcana_requirements_baseline.md: Arcana points come from the match start and four waves (five per standard
match, none after the boss), every card costs one point, points accumulate, and bonuses reset each match. The one-per-
visit and one-per-round limits below are therefore OBSOLETE as product rules (baseline D1, D3) and capacity here is
counted in confirmed transactions, not points, with no match scope (D2, D4, D8). The original BUG-006 defect ("Unresolved
Arcana transaction bypasses purchase limits": an unconfirmed click does not use up its limit) is STILL PRESENT here and
BUG-006 stays open. The isolated accounting model (docs/research/arcana_transaction_safety.md) is not connected to this module.

Single action, single acknowledgement, bounded, and sized for LONG sessions (a session spans many matches, so a flat
per-session cap of a few clicks would silently end valid farming):
  * one click outstanding at a time; nothing else is clicked until it is acknowledged or has timed out;
  * the proposed acknowledgement is the currency falling by exactly the price (UNVERIFIED: it must be confirmed on
    the real UI; the overview screenshots do not show a price or an acknowledgement); any other change is
    `unconfirmed`;
  * PER TRANSACTION: no retry. An unconfirmed click ends the visit and asks for the operator;
  * PER VISIT: at most `max_per_visit` purchases per store opening (default 1);
  * PER OPPORTUNITY (the runtime's identifier of one earning round, when it has one): at most
    `max_per_opportunity` purchases (default 1; an obsolete limit, see the NOTE above); without an identifier only the
    per-visit rule applies;
  * FAILURE BREAKER: `max_consecutive_failures` (default 3) unconfirmed purchases in a row stop the controller until
    the operator calls `breaker_reset()`; one confirmed purchase resets the count. Unlike a flat session cap this
    never stops a session that keeps working;
  * RUNAWAY CEILING: `session_ceiling` (default 1000 clicks) is a guard far beyond any plausible session, not an
    operative limit. The right operative numbers depend on the real UI and economics and still need evidence;
  * the store closing, focus loss or a pause with a click outstanding is `unconfirmed`, never assumed to have worked;
  * a new visit is a new store opening (the store seen closed and stable in between).
"""
from dataclasses import dataclass, field

from scripts import arcana_ranking as ranking

IDLE = "idle"
DISABLED = "disabled"
HOLD = "hold"
AWAIT_ACK = "await_ack"
CONFIRMED = "confirmed"
UNCONFIRMED = "unconfirmed"
LIMIT = "limit_reached"
VISIT_DONE = "visit_done"
OPPORTUNITY_DONE = "opportunity_done"
STATES = (IDLE, DISABLED, HOLD, AWAIT_ACK, CONFIRMED, UNCONFIRMED, LIMIT, VISIT_DONE, OPPORTUNITY_DONE)

ACK_TIMEOUT = 3.0          # seconds a click may wait for its acknowledgement (offline-design value)
MAX_PER_VISIT = 1
MAX_PER_OPPORTUNITY = 1
MAX_CONSECUTIVE_FAILURES = 3
SESSION_CEILING = 1000


@dataclass(frozen=True)
class Tick:
    store: str = "unknown"             # open | closed | unknown
    stable: bool = False
    phase: str = "unknown"
    currency: object = None
    offers: tuple = ()
    focus_ok: bool = True
    paused: bool = False
    lease_ok: bool = False             # scripts.input_arbiter granted ARCANA
    rune_idle: bool = False            # no pending Rune action and none due
    opportunity: object = None         # the runtime's identifier of the current earning round, if it has one


@dataclass(frozen=True)
class Step:
    state: str
    reason: str
    action: str = ""                   # "" or "click_offer"
    slot: object = None
    dry_run: bool = False
    planned: object = None             # the Choice a dry run would have acted on
    needs_operator: bool = False
    counters: dict = field(default_factory=dict)
    sends_input: bool = False


class ArcanaController:
    def __init__(self, catalog, enabled=False, ui_verified=False, weights=None, min_score=ranking.DEFAULT_MIN_SCORE,
                 max_per_visit=MAX_PER_VISIT, max_per_opportunity=MAX_PER_OPPORTUNITY,
                 max_consecutive_failures=MAX_CONSECUTIVE_FAILURES, session_ceiling=SESSION_CEILING,
                 ack_timeout=ACK_TIMEOUT, ledger=None):
        self.catalog, self.enabled, self.ui_verified = catalog, bool(enabled), bool(ui_verified)
        self.weights, self.min_score = weights, min_score
        self.max_per_visit, self.ack_timeout = max_per_visit, ack_timeout
        self.max_per_opportunity = max_per_opportunity
        self.max_consecutive_failures, self.session_ceiling = max_consecutive_failures, session_ceiling
        self.ledger = ledger                 # scripts.arcana_ledger.OwnedLedger or None (counts only when verified)
        self.failures = 0                    # consecutive unconfirmed purchases
        self.by_opportunity = {}             # opportunity -> purchases confirmed in it
        self.outstanding_opportunity = None
        self.attempts = 0
        self.session_purchases = 0
        self.visit_purchases = 0
        self.outstanding = None        # (slot, price, currency_before, sent_at)
        self.needs_operator = False
        self.visit_over = False
        self.planned = []

    def breaker_reset(self):
        """The operator reviewed the failures and lets the controller continue."""
        self.failures = 0

    def operator_cleared(self):
        """The operator looked at the store after an unconfirmed purchase and let the controller continue."""
        self.needs_operator = False

    def _step(self, state, reason, **kw):
        counters = {"attempts": self.attempts, "session_purchases": self.session_purchases,
                    "visit_purchases": self.visit_purchases, "consecutive_failures": self.failures}
        return Step(state, reason, counters=counters, needs_operator=self.needs_operator, **kw)

    def _unconfirmed(self, reason):
        self.outstanding = None
        self.needs_operator = True
        self.visit_over = True
        self.failures += 1
        return self._step(UNCONFIRMED, reason)

    def step(self, now, tick):
        if not self.enabled:
            return self._step(DISABLED, "feature_off")
        # an outstanding click is judged first: it can end in confirmation or doubt, never in a second click
        if self.outstanding is not None:
            slot, price, before, sent = self.outstanding
            if not tick.focus_ok or tick.paused:
                return self._unconfirmed("interrupted_by_focus_loss_or_pause: purchase not confirmed")
            if tick.store != "open" and tick.stable:
                return self._unconfirmed("store_closed_before_acknowledgement: purchase not confirmed")
            if tick.currency is not None and tick.currency != before:
                if before - tick.currency == price:
                    self.outstanding = None
                    self.visit_purchases += 1
                    self.session_purchases += 1
                    self.failures = 0
                    if self.outstanding_opportunity is not None:
                        self.by_opportunity[self.outstanding_opportunity] = self.by_opportunity.get(self.outstanding_opportunity, 0) + 1
                    self.visit_over = self.visit_purchases >= self.max_per_visit
                    return self._step(CONFIRMED, f"currency fell by the price ({price})")
                return self._unconfirmed(f"currency_changed_unexpectedly: {before} to {tick.currency}, price {price}")
            if now - sent >= self.ack_timeout:
                return self._unconfirmed("acknowledgement_timeout: purchase not confirmed, not retried")
            return self._step(AWAIT_ACK, "waiting for the acknowledgement; no second click")
        if tick.store != "open":
            if tick.stable and tick.store == "closed":
                # the store seen closed and stable ends the visit; the next opening is a new visit
                self.visit_purchases, self.visit_over = 0, False         # `needs_operator` is NOT cleared by a new visit
            return self._step(IDLE, f"store_{tick.store}")
        if self.attempts >= self.session_ceiling:
            return self._step(LIMIT, f"session_runaway_ceiling ({self.session_ceiling} clicks)")
        if self.failures >= self.max_consecutive_failures:
            return self._step(LIMIT, f"failure_breaker: {self.failures} unconfirmed purchases in a row; the operator must reset it")
        if self.visit_over:
            return self._step(VISIT_DONE, "visit_limit_or_unconfirmed: nothing more this opening")
        if self.needs_operator:
            return self._step(HOLD, "operator_needed_after_an_unconfirmed_purchase")
        if tick.opportunity is not None and self.by_opportunity.get(tick.opportunity, 0) >= self.max_per_opportunity:
            return self._step(OPPORTUNITY_DONE, "this earning round already has its purchase")
        gates = (("focus_lost", tick.focus_ok), ("paused", not tick.paused), ("store_not_stable", tick.stable),
                 ("phase_is_not_preparation", tick.phase == "preparation"), ("rune_action_pending", tick.rune_idle),
                 ("input_not_granted", tick.lease_ok))
        failed = [name for name, ok in gates if not ok]
        if failed:
            return self._step(HOLD, failed[0])
        choice = ranking.rank(tick.offers, self.catalog, tick.currency, self.weights, self.min_score, self.ledger)
        if choice.action != "buy":
            return self._step(HOLD if choice.action == "hold" else IDLE, choice.reason, planned=choice)
        if not self.ui_verified:
            self.planned.append(choice)
            return self._step(IDLE, "dry_run: the store UI is not verified, nothing is clicked", dry_run=True, planned=choice)
        self.attempts += 1
        self.outstanding = (choice.slot, choice.price, tick.currency, now)
        self.outstanding_opportunity = tick.opportunity
        return self._step(AWAIT_ACK, "one click, one acknowledgement", action="click_offer", slot=choice.slot,
                          planned=choice)
