"""Feature #6: the Arcana runner. In `plan` mode (stage B1) it observes and logs only: it sends no key, no click and buys nothing.
In `act` mode (stages B2 to B4, setting `WAVE_ARCANA_BUY`, supervised, separate owner approval per stage) it also carries out the
buyer's decisions through two callbacks the runtime supplies, `press(key)` and `click(point)`, each of which refuses (returns False)
unless the runtime's own input guards pass; this module has no other way to send anything.

It feeds the frames the runtime has already classified through the card and badge readers and the buying core, and writes
`arcana_plan.csv`: in plan mode what the buyer WOULD open, WOULD click and WOULD close, next to what the owner does by hand; in act
mode the same events plus a `sent` row for every key or click it asked the runtime to send. Nothing reads the file. Like the
observer it is failure-isolated: the first exception disables it, closes its file and is reported once; the run carries on.

Rows: seconds, match, attribution, event, detail, slot, card, balance, badge. The match and its attribution come from the observer
(`scripts/arcana_observer.py`), so a plan is filed under the same match as the shop visit it belongs to.
"""
import csv
from pathlib import Path

from scripts import arcana_buyer as ab
from scripts import arcana_cards as ac
from scripts import arcana_observer as obs

FIELDS = ("seconds", "match", "attribution", "event", "detail", "slot", "card", "balance", "badge")
MAX_ROWS = 4000


def read_frame_for_plan(image, refs, shop, balance_wanted, digits):
    """(badge, balance, cards, highlight) of one 1920x1080 frame. Pure; patched by tests. Cards and the balance only with the shop open."""
    badge = ac.badge_present(image)
    if shop != "open":
        return badge, None, None, None
    balance = None
    if balance_wanted and digits:
        _, scores = obs.read_frame(image, digits)
        text, _, _ = obs.decide_balance(scores)
        balance = int(text) if text else None
    return badge, balance, ac.read_cards(image, refs), ac.highlighted(image)


class ArcanaPlanner:
    def __init__(self, path, *, observer=None, root=Path("."), reader=None, on_error=None, order=None, refs=None, digits=None,
                 max_rows=MAX_ROWS, mode=ab.PLAN, press=None, click=None, key="g"):
        self.path, self.observer, self.reader, self.on_error, self.max_rows = path, observer, reader, on_error, max_rows
        self.mode, self.press, self.click, self.key = mode, press, click, key
        self.order = ab.load_order(Path(root) / ab.ORDER_RELATIVE) if order is None else tuple(order)
        self.refs = ac.load_cards(Path(root) / ac.BUNDLE_RELATIVE) if refs is None else refs
        try:
            self.digits = obs.load_digits(Path(root) / obs.DIGITS_RELATIVE) if digits is None else digits
        except Exception:
            self.digits = None
        self.buyer = ab.Buyer(self.order, mode)
        self.disabled = False
        self.rows_written = 0
        self.events_seen = 0
        self.open_since = None
        self.paused = False
        self.would_clicks = 0
        self._file = self._writer = None

    @property
    def usable(self):
        """True when the plan can say anything: an order and the card references are present."""
        return bool(self.order) and bool(self.refs)

    @property
    def fast(self):
        """True while a visit is in progress: the runtime then samples faster (the buyer counts samples, not seconds)."""
        return self.mode == ab.ACT and self.buyer.state != ab.IDLE

    def feed(self, now, row, image, window_ok=True, rune_clear=True, focus_ok=True):
        self._safe(self._feed, now, row, image, window_ok, rune_clear, focus_ok)

    def note_pause(self, now):
        self.paused = True

    def finish(self, now, ended_by=""):
        self._safe(self._write, now, "session_summary", f"would_click={self.would_clicks};ended_by={ended_by}")

    def close(self):
        try:
            if self._file is not None:
                self._file.close()
        except Exception:
            pass
        self._file = self._writer = None

    # internals
    def _safe(self, fn, *args):
        if self.disabled:
            return
        try:
            fn(*args)
        except Exception as exc:
            self.disabled = True
            self.close()
            if self.on_error is not None:
                try:
                    self.on_error(f"arcana planner disabled: {type(exc).__name__}")
                except Exception:
                    pass

    def _write(self, now, event, detail="", slot="", card="", balance="", badge=""):
        if self.rows_written >= self.max_rows:
            return
        if self._writer is None:
            self._file = open(self.path, "x", newline="", encoding="utf-8")
            self._writer = csv.writer(self._file)
            self._writer.writerow(FIELDS)
        o = self.observer
        self._writer.writerow([f"{now:.3f}", getattr(o, "match", ""), getattr(o, "basis", ""), event, detail, slot, card, balance, badge])
        self._file.flush()
        self.rows_written += 1

    def _send(self, now, decision):
        """Carry out one `open`, `click` or `close` through the runtime's guarded callbacks; log what was asked and whether it went."""
        if decision.action == "click":
            point = ac.slot_point(decision.slot)
            sent = bool(self.click and self.click(point))
            self._write(now, "sent", f"click;{'ok' if sent else 'refused'};x={point[0]};y={point[1]}", slot=decision.slot, card=decision.card)
        elif decision.action in ("open", "close"):
            sent = bool(self.press and self.press(self.key))
            self._write(now, "sent", f"{decision.action};key={self.key};{'ok' if sent else 'refused'}")

    def _feed(self, now, row, image, window_ok=True, rune_clear=True, focus_ok=True):
        screen = row.screen
        shop = "open" if screen == "blessing_shop" else "closed" if screen in ("preparation", "combat") else "unknown"
        if shop == "open" and self.open_since is None:
            self.open_since = now
        if shop != "open":
            self.open_since = None
        wanted = shop == "open" and now - self.open_since >= obs.SETTLE_SECONDS
        badge, balance, cards, highlight = (self.reader or read_frame_for_plan)(image, self.refs, shop, wanted, self.digits)
        o = self.observer
        decision = self.buyer.step(ab.Obs(
            now=now, shop=shop, badge=badge, balance=balance, cards=cards, highlight=highlight,
            match=getattr(o, "match", None), attribution=getattr(o, "basis", ""), window_ok=window_ok, rune_clear=rune_clear,
            focus_ok=focus_ok, paused=self.paused))
        self.paused = False
        for at, event, detail in self.buyer.events[self.events_seen:]:
            self._write(at, event, detail, badge="" if badge is None else int(badge), balance="" if balance is None else balance)
        self.events_seen = len(self.buyer.events)
        if self.mode == ab.ACT and decision.action in ("open", "click", "close"):
            self._send(now, decision)
        if decision.action == "would_click":
            self.would_clicks += 1
            self._write(now, "plan", decision.detail, slot=decision.slot, card=decision.card,
                        balance="" if balance is None else balance, badge="" if badge is None else int(badge))
