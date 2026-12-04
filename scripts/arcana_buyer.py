"""Feature #6 (Arcana Store): the buying decision core. PURE, offline, NOT wired into the runtime. It sends NOTHING.

It turns one observation per sample into one symbolic decision: `open` (press G), `click` (a slot), `close` (press G), `hold`
(with the reason) or `idle`. A later, separately approved stage turns a decision into input through the runtime's guarded input
path; this module never touches a device. Its default mode is `plan`: it only says what it WOULD do (`would_open`, `would_click`,
`would_close`) and follows what the owner does by hand, which is stage B1. `act` mode (stages B2 to B4) needs a separate approval.

Policy (owner-approved 2026-12-03, `docs/research/arcana_requirements_baseline.md` section 1b):
  * spend every point, always on the best card of the three offered, by the owner's order (`data/arcana/thor_preference_order.json`);
  * no saving, no minimum quality, duplicates allowed; the Awakening Rune comes first (a visit never starts with the Rune busy).

Safety rules, each tested:
  * a purchase needs a verified match, at most FIVE purchases per match (a possible purchase counts: see below), and points available
    (the in-shop balance when it was read, else the HUD badge once it has read present without a gap for `badge_hold` seconds: the
    badge is shown only while a point is available, and a short red effect over the HUD box must not pass for it);
  * all three names must be read and accepted on two consecutive samples before a click; one unread slot HOLDS the visit, the best of
    a partial read is never taken (the unread card might be the best);
  * G is a toggle: one G per attempt, a second G only after the screen has read as no-shop for `retry_gap` seconds, at most
    `max_open_attempts` per visit window; an unanswered G is UNKNOWN, not a failure;
  * a visit has a time budget; over it, or on any anomaly, the buyer asks to close the shop (one G) before anything else;
  * a click is never repeated for the same set until the shop has shown a consequence; and ANY click whose outcome is not clearly a
    non-purchase counts as a possible purchase;
  * the shop closing after the last point is the normal end of a visit, never a failure; a missing observation is never a failure.

Outcomes of a click are `confirmed`, `corroborated` or `unknown`, never `failed`: the confirmation rule is a PROPOSAL, not an
independently validated indicator (PM 2026-12-03), and no observation here can prove that nothing was bought.
  confirmed     the highlight on the clicked slot AND a persistent consequence (the shop closed after a balance of 1, or the shop open
                with the balance one lower)
  corroborated  exactly one of those two
  unknown       neither, or a contradiction (the shop closed with points remaining)
An unknown outcome stops buying for the rest of that match; three in a row stop it for the session.

The runtime must call `step` at least about 10 times a second during a visit (the observer samples at about 2 Hz): the counts below
are in samples, the times in seconds.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

IDLE, OPENING, READING, CLICKED, CLOSING = "idle", "opening", "reading", "clicked", "closing"
PLAN, ACT = "plan", "act"
CONFIRMED, CORROBORATED, UNKNOWN = "confirmed", "corroborated", "unknown"
POINTS_PER_MATCH = 5
ORDER_RELATIVE = "data/arcana/thor_preference_order.json"
VERIFIED_ATTRIBUTIONS = ("verified", "session_start", "screen_only", "runtime_only")


def load_order(path):
    """The ordered list of card ids, best first, or () when the file is missing or malformed (the buyer then never picks)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        order = data["order"]
    except (OSError, ValueError, KeyError, TypeError):
        return ()
    if (not isinstance(order, list) or not order or not all(isinstance(c, str) for c in order)
            or len(set(order)) != len(order)):
        return ()
    return tuple(order)


@dataclass(frozen=True)
class Config:
    open_timeout: float = 1.5
    read_timeout: float = 2.5
    ack_timeout: float = 2.5
    close_timeout: float = 1.5
    visit_budget: float = 6.0
    retry_gap: float = 1.0
    max_open_attempts: int = 2
    stable_samples: int = 2
    max_unknown_in_a_row: int = 3
    balance_wait: float = 1.2        # the bot's own visit waits this long for the in-shop balance before the first click (D-A3-1)
    badge_hold: float = 1.0          # the badge must read present this long, without a gap, before it counts as a point (D-A3-1)
    autoclose_wait: float = 2.5      # after a click the game closes the store by itself when the last point is spent (1.1 to 1.6 s on video); a G sent before then reopens it (D-A5-1)
    points_per_match: int = POINTS_PER_MATCH


@dataclass(frozen=True)
class Obs:
    now: float
    shop: str = "unknown"            # "open" | "closed" | "unknown" (this sample, not debounced)
    badge: object = None             # True / False / None: a point is available in the HUD (the badge is NOT shown while the shop is open)
    balance: object = None           # in-shop REMAINING value, or None when unread (never zero by default)
    cards: object = None             # three (card id or None, score, margin) tuples, or None when not read
    highlight: object = None         # None, or per slot booleans: the chosen-card highlight (evidence only)
    match: object = None             # the observer's match number, None when unknown
    attribution: str = ""            # verified | session_start | screen_only | runtime_only
    window_ok: bool = False          # the runtime says a visit may start now (wave calm, Rune clear)
    rune_clear: bool = False         # no Rune action pending
    focus_ok: bool = False
    paused: bool = False


@dataclass(frozen=True)
class Decision:
    action: str                      # idle | hold | open | click | close | would_open | would_click
    reason: str = ""
    slot: object = None
    card: object = None
    detail: str = ""


def classify(balance_before, highlight, closed, set_changed, balance_after):
    """(outcome, evidence tuple) for one click. Pure. Never returns a failure: only confirmed, corroborated or unknown."""
    evidence = []
    if highlight:
        evidence.append("highlight")
    consequence = False
    if closed and balance_before == 1:
        consequence = True
        evidence.append("closed_after_balance_1")
    elif (not closed and balance_before is not None and balance_after is not None
          and balance_after == balance_before - 1):
        consequence = True                      # the shop stayed open with one point fewer (the set may repeat: seen once)
        evidence.append("balance_lowered_set_changed" if set_changed else "balance_lowered")
    elif not closed and set_changed and (balance_before is None or balance_after is None):
        consequence = True                      # the balance could not be read (balance 3 has no reference): a new set is the evidence
        evidence.append("set_changed_balance_unread")
    elif closed and balance_before is not None and balance_before > 1:
        evidence.append("closed_with_points_remaining")      # a contradiction: nothing is concluded from it
        return UNKNOWN, tuple(evidence)
    if highlight and consequence:
        return CONFIRMED, tuple(evidence)
    if highlight or consequence:
        return CORROBORATED, tuple(evidence)
    return UNKNOWN, tuple(evidence)


class Buyer:
    def __init__(self, order, mode=PLAN, config=None):
        self.order = tuple(order)
        self.mode = mode
        self.cfg = config or Config()
        self.state = IDLE
        self.events = []             # (now, event, detail): the trace the runtime would write
        self.match = None
        self.purchases = 0           # possible purchases (clicks) in this match, whatever their outcome
        self.match_stopped = False
        self.outcomes = []           # (match, slot, card, outcome, evidence)
        self.unknown_in_a_row = 0
        self.session_stopped = False
        self.open_run = 0
        self.closed_since = None
        self.read_run = 0
        self.read_key = None
        self.badge_before = None         # the badge as last seen with the shop closed: True only once it has persisted `badge_hold`
        self.last_open_at = None         # when the last G was requested (a second G waits `retry_gap` after it as well)
        self.last_click_at = None        # when the bot last clicked a card: the shop may be closing by itself, so no closing G yet (D-A5-1)
        self.badge_since = None          # when the current unbroken run of 'badge present' (shop closed) began
        self.ignoring = False            # a visit we ended while the shop stayed open (the owner's): left alone until it closes
        self._reset_visit()

    # ----------------------------------------------------------------------------- bookkeeping
    def _reset_visit(self):
        self.visit_start = None
        self.attempts = 0
        self.state_since = None
        self.click = None
        self.opened_by_us = False
        self.ack_closed_run = 0
        self.ack_lowered_run = 0
        self.plan_open_logged = False
        self.balance_wait_logged = False
        self.points_assumed = False      # a click left the shop open, so at least one point remains (the game closes it at zero)

    def _log(self, now, event, detail=""):
        self.events.append((now, event, detail))

    def _go(self, now, state):
        self.state, self.state_since = state, now

    def _on_match(self, o):
        if o.match != self.match:
            self._log(o.now, "buyer_match", f"from={self.match};to={o.match}")
            self.match = o.match
            self.purchases = 0
            self.match_stopped = False

    def _track(self, o):
        """Debounce the shop state; count consecutive samples that read the same three accepted names."""
        if o.shop == "open":
            self.open_run += 1
            self.closed_since = None
        else:
            self.open_run = 0
            if o.shop == "closed":
                self._track_badge(o)
                self.ignoring = False
                if self.closed_since is None:
                    self.closed_since = o.now
            else:
                self.closed_since = None
        cards = o.cards
        if o.shop == "open" and cards and len(cards) == 3 and all(c and c[0] for c in cards):
            key = tuple(c[0] for c in cards)
            self.read_run = self.read_run + 1 if key == self.read_key else 1
            self.read_key = key
        else:
            self.read_run, self.read_key = 0, None

    def _track_badge(self, o):
        """A real badge stays for seconds; a red or orange combat effect crossing the HUD box can read present for a fraction of a second
        (the false opening of stage B2). So a present badge counts as a point (True) only after an unbroken `badge_hold`; before that it is
        unknown (None, never "no point" and never "a point"); absent is False. An unread badge (None) changes nothing but is unknown."""
        if o.badge is True:
            if self.badge_since is None:
                self.badge_since = o.now
            held = o.now - self.badge_since >= self.cfg.badge_hold
            self.badge_before = True if held else None
        else:
            self.badge_since = None                  # absent, or unread: the run is broken
            self.badge_before = None if o.badge is None else False

    @property
    def shop_open(self):
        return self.open_run >= self.cfg.stable_samples

    @property
    def shop_closed(self):
        return self.closed_since is not None

    # ----------------------------------------------------------------------------- policy
    def choose(self, cards):
        """(slot, card) of the best offered card by the owner's order, the lower slot on a tie; None when a card is not in the order."""
        ranks = []
        for slot, c in enumerate(cards):
            if c[0] not in self.order:
                return None
            ranks.append((self.order.index(c[0]), slot, c[0]))
        _, slot, card = min(ranks)
        return slot, card

    def points_available(self, o):
        """True / False / None (unknown). The in-shop balance wins when it was read; unknown is never zero. The badge is only
        meaningful with the shop closed, so inside the shop its last closed value (or the shop's own rule) stands in."""
        if o.balance is not None:
            return o.balance >= 1
        if o.shop != "open":
            return self.badge_before                 # the persisted badge, never the raw sample (D-A3-1)
        return True if self.points_assumed else self.badge_before

    # ----------------------------------------------------------------------------- the step
    def step(self, o):
        self._on_match(o)
        self._track(o)
        return self._decide(o)

    def _end_visit(self, o, why):
        self._log(o.now, "visit_end", why)
        self._reset_visit()
        self._go(o.now, IDLE)
        self.ignoring = self.shop_open

    def _closing_by_itself(self, o):
        """True while the shop may still be closing on its own after our last click. A G pressed then toggles it open again
        (stage B3 on A5: the fifth purchase, the match ceiling, a G 0.1 s before the game closed the store)."""
        return (self.opened_by_us and self.last_click_at is not None
                and o.now - self.last_click_at < self.cfg.autoclose_wait)

    def _start_close(self, o, why):
        """Ask for the shop to be closed (one G in act mode) when it is still open and ours; otherwise just end the visit."""
        if not self.shop_open or not self.opened_by_us:
            self._end_visit(o, why)
            return Decision("idle", why)
        self._log(o.now, "close_requested", why)
        self._go(o.now, CLOSING)
        return Decision("close", why)                       # only ever reached for a visit we opened, which only `act` mode does

    def _decide(self, o):
        cfg = self.cfg
        if self.session_stopped:
            return Decision("hold", "session_stopped")
        if o.paused or not o.focus_ok:
            if self.state != IDLE:
                self._log(o.now, "visit_interrupted", "paused" if o.paused else "focus")
                if self.state == CLICKED and not self.click.get("planned"):
                    self._record_outcome(o, UNKNOWN, ("interrupted",))      # the outcome can no longer be observed
                self._end_visit(o, "interrupted")
            return Decision("hold", "paused" if o.paused else "no_focus")
        if self.state == IDLE:
            return self._idle(o)
        if self.visit_start is not None and o.now - self.visit_start > cfg.visit_budget and self.state != CLOSING:
            self._log(o.now, "visit_budget", f"over {cfg.visit_budget}s")
            if self.state == CLICKED and not self.click.get("planned"):
                self._record_outcome(o, UNKNOWN, ("budget",))
                self._unknown_consequences(o)
            return self._start_close(o, "visit_budget")
        return {OPENING: self._opening, READING: self._reading, CLICKED: self._clicked, CLOSING: self._closing}[self.state](o)

    # -------------------------------------------------------------------------- states
    def _idle(self, o):
        cfg = self.cfg
        if self.shop_open and self.ignoring:
            return Decision("hold", "ignoring_visit")
        if self.shop_open:                       # opened by someone else (the owner): never ours to click
            self.opened_by_us = False
            self.visit_start = o.now
            self._log(o.now, "visit_seen", "opened_by_owner")
            self._go(o.now, READING)
            return Decision("hold", "visit_started_by_owner")
        if o.match is None or o.attribution not in VERIFIED_ATTRIBUTIONS:
            return Decision("hold", "match_unknown")
        if self.match_stopped:
            return Decision("hold", "stopped_for_this_match")
        if self.purchases >= cfg.points_per_match:
            return Decision("hold", "match_ceiling")
        points = self.points_available(o)
        if points is not True:
            self.plan_open_logged = False
            return Decision("idle", "no_points" if points is False else "points_unknown")
        if not (o.window_ok and o.rune_clear):
            return Decision("hold", "window_closed" if not o.window_ok else "rune_busy")
        if self.mode == PLAN:                    # stage B1: say it once per window, send and expect nothing
            if self.plan_open_logged:
                return Decision("hold", "plan_mode")
            self.plan_open_logged = True
            self._log(o.now, "would_open", "points_available")
            return Decision("would_open", "points_available")
        if not self.shop_closed:
            return Decision("hold", "shop_state_unknown")
        if self.attempts >= cfg.max_open_attempts:
            return Decision("hold", "open_attempts_used")
        if self.attempts and (o.now - self.closed_since < cfg.retry_gap or o.now - self.last_open_at < cfg.retry_gap):
            return Decision("hold", "retry_gap")
        self.attempts += 1
        self.last_open_at = o.now
        self.visit_start = o.now
        self.opened_by_us = True
        self._log(o.now, "open_requested", f"attempt={self.attempts}")
        self._go(o.now, OPENING)
        return Decision("open", "points_available")

    def _opening(self, o):
        if self.shop_open:
            self._log(o.now, "shop_open_seen")
            self._go(o.now, READING)
            return Decision("hold", "reading")
        if o.now - self.state_since > self.cfg.open_timeout:
            self._log(o.now, "open_unanswered", f"attempt={self.attempts}")        # unknown, not a failure
            self._go(o.now, IDLE)
            return Decision("hold", "open_unanswered")
        return Decision("hold", "waiting_for_shop")

    def _reading(self, o):
        cfg = self.cfg
        if not self.shop_open:
            if self.shop_closed:
                self._end_visit(o, "shop_closed_before_click")
                return Decision("idle", "shop_closed")
            return Decision("hold", "shop_state_unknown")
        if self.purchases >= cfg.points_per_match and self.opened_by_us:
            if self._closing_by_itself(o):
                return Decision("hold", "waiting_for_auto_close")
            return self._start_close(o, "match_ceiling")
        points = self.points_available(o)
        if points is False:
            if self._closing_by_itself(o):
                return Decision("hold", "waiting_for_auto_close")
            return self._start_close(o, "no_points")
        if self.read_run < cfg.stable_samples:
            if o.now - self.state_since > cfg.read_timeout:
                self._log(o.now, "cards_unread", f"key={self.read_key}")
                return self._start_close(o, "cards_unread")
            return Decision("hold", "reading_cards")
        if points is None:
            return Decision("hold", "points_unknown")
        if self.opened_by_us and o.balance is None and not self.points_assumed:      # opened_by_us only happens in act mode
            # The balance needs about a second to settle. A click before it is read would rest on the badge alone, and a zero read
            # afterwards (the B2 false opening) would already be too late: wait for it, and go on without it only when it never reads.
            if o.now - self.state_since < cfg.balance_wait:
                return Decision("hold", "waiting_for_balance")
            if not self.balance_wait_logged:
                self.balance_wait_logged = True
                self._log(o.now, "balance_unread", f"after={cfg.balance_wait}s; going on the persisted badge")
        choice = self.choose(o.cards)
        if choice is None:
            self._log(o.now, "card_not_in_order", ",".join(self.read_key))
            return self._start_close(o, "card_not_in_order")
        slot, card = choice
        detail = f"set={','.join(self.read_key)};balance={o.balance}"
        planned = self.mode == PLAN or not self.opened_by_us
        self.click = {"slot": slot, "card": card, "balance": o.balance, "set": self.read_key, "t": o.now, "planned": planned}
        self.ack_closed_run = self.ack_lowered_run = 0
        self._go(o.now, CLICKED)
        if planned:
            self._log(o.now, "would_click", f"slot={slot};card={card};{detail}")
            return Decision("would_click", "best_ranked_offer", slot, card, detail)
        self.purchases += 1
        self._log(o.now, "click_requested", f"slot={slot};card={card};{detail}")
        return Decision("click", "best_ranked_offer", slot, card, detail)

    def _clicked(self, o):
        cfg, click = self.cfg, self.click
        waited = o.now - click["t"]
        self.ack_closed_run = self.ack_closed_run + 1 if o.shop == "closed" else (0 if o.shop == "open" else self.ack_closed_run)
        lowered = (o.shop == "open" and click["balance"] is not None and o.balance is not None
                   and o.balance == click["balance"] - 1 and waited >= 0.6)
        self.ack_lowered_run = self.ack_lowered_run + 1 if lowered else 0
        set_changed = bool(self.read_key) and self.read_key != click["set"] and self.read_run >= cfg.stable_samples and waited >= 0.6
        if o.highlight and o.highlight[click["slot"]]:
            click["highlight"] = True
        closed = self.ack_closed_run >= cfg.stable_samples
        timed_out = waited > cfg.ack_timeout and not click["planned"]       # a plan waits for the owner as long as the visit lasts
        if not (closed or set_changed or self.ack_lowered_run >= cfg.stable_samples or timed_out):
            return Decision("hold", "waiting_for_consequence")
        if click["planned"]:
            self._log(o.now, "plan_followed", f"slot={click['slot']};after={'closed' if closed else 'set_changed' if set_changed else 'later'}")
            if closed or not self.shop_open:
                self._end_visit(o, "plan_visit_ended")
                return Decision("idle", "plan_visit_ended")
            self._go(o.now, READING)               # the owner buys again: read the next set
            self.click = None
            self.points_assumed = True
            self.read_run, self.read_key = 0, None
            return Decision("hold", "plan_next_set")
        balance_after = o.balance if o.shop == "open" else None
        outcome, evidence = classify(click["balance"], click.get("highlight", False), closed, set_changed, balance_after)
        self._record_outcome(o, outcome, evidence)
        if outcome == UNKNOWN:
            self._unknown_consequences(o)
            return self._start_close(o, "unknown_outcome")
        if closed:
            self._end_visit(o, "shop_closed_after_click")
            return Decision("idle", "visit_done")
        self.last_click_at = click["t"]
        self.click = None
        self.points_assumed = True
        self.read_run, self.read_key = 0, None
        self._go(o.now, READING)
        return Decision("hold", "next_set")

    def _unknown_consequences(self, o):
        self.match_stopped = True
        self._log(o.now, "buyer_stop_match", "unknown_outcome")
        if self.unknown_in_a_row >= self.cfg.max_unknown_in_a_row:
            self.session_stopped = True
            self._log(o.now, "buyer_stop_session", f"{self.unknown_in_a_row} unknown outcomes in a row")

    def _record_outcome(self, o, outcome, evidence):
        c = self.click
        self.outcomes.append((self.match, c["slot"], c["card"], outcome, tuple(evidence)))
        self._log(o.now, "click_outcome", f"{outcome};{'+'.join(evidence) or 'no_evidence'};slot={c['slot']};card={c['card']}")
        self.unknown_in_a_row = self.unknown_in_a_row + 1 if outcome == UNKNOWN else 0

    def _closing(self, o):
        if self.shop_closed:
            self._end_visit(o, "closed_by_us")
            return Decision("idle", "closed")
        if o.now - self.state_since > self.cfg.close_timeout:
            self.session_stopped = True                    # a shop we cannot close is not ours to keep touching
            self._log(o.now, "close_unanswered")
            self._log(o.now, "buyer_stop_session", "close_unanswered")
            return Decision("hold", "close_unanswered")
        return Decision("hold", "waiting_for_close")
