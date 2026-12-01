"""Optional Chrono Rush event-state model (Feature #7, Workstream C). PURE, offline design; NOT wired into the runtime.

It does not change the existing Chrono boolean setting (`WAVE_CHRONO`) or any collection decision. It sketches how an
optional AUTO mode could let ordinary startup and replay proceed outside event periods without sacrificing a claimable
reward during an event. The state it reports is the machine's `chrono_event` input: `active`, `inactive` or `unknown`.

PRINCIPLES (each tested)
  * UNKNOWN IS NOT INACTIVE. Missing evidence never means "no event".
  * A MISSING EVENT ICON IS NOT EVIDENCE. On the recordings the icon scores 0.000 as a live-event lobby fades in and
    0.796 to 0.805 at its edges. Absence is only ever a corroborating signal, never a conclusion on its own.
  * FAST TO ACTIVE, SLOW TO INACTIVE. One strong sign that an event is live makes the state `active` at once and wipes
    all absence evidence; `inactive` needs several independent conditions together.
  * A LATCHED REWARD ALWAYS KEEPS COLLECTION PRIORITY, whatever the state (see `collecting`).

MODES of the proposed setting (the default keeps today's behavior):
  on    (default) the event is possibly active whenever Chrono collection is on: never `inactive`
  off   the user declares no event is running: `inactive` (a latched reward is still collected)
  auto  evidence based, below

AUTO: STRONG evidence that an event is live (any one): the event icon on a stable lobby, the event page, a reward card
on the results screens, a verified claim, a latched reward. It keeps the state `active` for `active_ttl` (default 3 h),
refreshed by every new sign. After the ttl without a sign the state is `unknown`, not `inactive`.
`inactive` needs ALL of:
  1. a configured schedule (the user's own statement of when events run, for example Friday to Sunday) that says it is
     OUTSIDE the event window, with a margin on both sides (default 6 h);
  2. corroborated absence in the lobby: at least `absence_count` stable-lobby observations without the icon, at least
     `absence_gap` apart, spanning at least `absence_span`, none of them followed by any strong sign, the latest one
     fresh (within `absence_fresh`);
  3. no strong sign inside the active ttl.
Without a schedule AUTO can never conclude `inactive` (it behaves like `on`). A schedule alone is never enough either.

PERSISTENCE (optional): a corroborated `inactive` may be exported and restored by the next session. It is valid until
`min(persist_for later, the next schedule window start)` (default 12 h; the simulation compares 12 h and 24 h), only while the schedule still says outside, and any strong sign
cancels it. This is what lets the FIRST decision of a weekday session be `inactive`; within a session that starts with
no evidence, AUTO correctly says `unknown` and the bot holds as it does today.

Times are naive local `datetime` values supplied by the caller; the module has no clock.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta

ACTIVE = "active"
INACTIVE = "inactive"
UNKNOWN = "unknown"
MODES = ("on", "off", "auto")

# evidence kinds
ICON_PRESENT = "icon_present"              # stable lobby with the event icon
EVENT_PAGE = "event_page"                  # the Chrono event page was recognized
REWARD_CARD = "reward_card"                # a reward card (claimable or not) on the results screens
CLAIM_VERIFIED = "claim_verified"
LATCHED = "latched"                        # the runtime's reward latch set
ICON_ABSENT = "icon_absent_in_lobby"       # a STABLE lobby without the icon: corroboration only
STRONG_ACTIVE = (ICON_PRESENT, EVENT_PAGE, REWARD_CARD, CLAIM_VERIFIED, LATCHED)

ACTIVE_TTL = timedelta(hours=3)
ABSENCE_COUNT = 5
ABSENCE_GAP = timedelta(minutes=1)
ABSENCE_SPAN = timedelta(minutes=10)
ABSENCE_FRESH = timedelta(minutes=30)
PERSIST_FOR = timedelta(hours=12)
SCHEDULE_MARGIN = timedelta(hours=6)


@dataclass(frozen=True)
class Schedule:
    """The user's statement of when events run. `days` are weekday numbers, Monday = 0 (Friday to Sunday = 4, 5, 6)."""
    days: tuple = (4, 5, 6)
    margin: timedelta = SCHEDULE_MARGIN

    def _windows_near(self, at):
        for offset in (-8, -7, -6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8):
            day = (at + timedelta(days=offset)).replace(hour=0, minute=0, second=0, microsecond=0)
            if day.weekday() in self.days:
                yield day - self.margin, day + timedelta(days=1) + self.margin

    def expected_active(self, at):
        """Inside an event window, margins included."""
        return any(start <= at < end for start, end in self._windows_near(at))

    def next_window_start(self, at):
        starts = sorted(start for start, _ in self._windows_near(at) if start > at)
        return starts[0] if starts else None


@dataclass(frozen=True)
class Report:
    state: str
    reason: str


def evidence_from_lobby(observation):
    """From the standalone lobby detector's observation on a STABLE lobby: the icon seen, or its absence."""
    if not getattr(observation, "lobby", False):
        return None
    return ICON_PRESENT if getattr(observation, "event_icon", False) else ICON_ABSENT


def evidence_from_chrono(observation):
    """From the Chrono detector's observation: the event page or a reward card are strong signs."""
    if getattr(observation, "event", "absent") != "absent" or getattr(observation, "reward_popup", False):
        return EVENT_PAGE
    if getattr(observation, "card", "absent") in ("available", "not_confirmed"):
        return REWARD_CARD
    return None


class EventModel:
    def __init__(self, mode="on", schedule=None, active_ttl=ACTIVE_TTL, absence_count=ABSENCE_COUNT,
                 absence_gap=ABSENCE_GAP, absence_span=ABSENCE_SPAN, absence_fresh=ABSENCE_FRESH):
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        self.mode, self.schedule = mode, schedule
        self.active_ttl, self.absence_count = active_ttl, absence_count
        self.absence_gap, self.absence_span, self.absence_fresh = absence_gap, absence_span, absence_fresh
        self.last_active = None
        self.absence = []                  # datetimes of counted absence observations
        self.persisted_until = None

    def observe(self, at, kind):
        if kind in STRONG_ACTIVE:
            self.last_active = at
            self.absence = []
            self.persisted_until = None    # any sign that an event is live cancels a restored `inactive`
        elif kind == ICON_ABSENT:
            if not self.absence or at - self.absence[-1] >= self.absence_gap:
                self.absence.append(at)
                del self.absence[:-50]
        else:
            raise ValueError(f"unknown evidence kind: {kind!r}")

    def _corroborated(self, at):
        if len(self.absence) < self.absence_count:
            return False
        if self.absence[-1] - self.absence[0] < self.absence_span:
            return False
        return at - self.absence[-1] <= self.absence_fresh

    def state(self, at):
        if self.mode == "off":
            return Report(INACTIVE, "declared by the user")
        recent = self.last_active is not None and at - self.last_active <= self.active_ttl
        if recent:
            return Report(ACTIVE, "a sign that an event is live within the ttl")
        if self.mode == "on":
            return Report(UNKNOWN, "mode on: never inactive")
        # auto
        if self.schedule is None:
            return Report(UNKNOWN, "auto without a schedule can never conclude inactive")
        if self.schedule.expected_active(at):
            return Report(UNKNOWN, "the schedule expects an event now")
        if self._corroborated(at):
            return Report(INACTIVE, "outside the schedule and corroborated absence in the lobby")
        if self.persisted_until is not None and at < self.persisted_until:
            return Report(INACTIVE, "restored from the last session, still valid and outside the schedule")
        return Report(UNKNOWN, "no corroborated evidence")

    @staticmethod
    def collecting(state, enabled, latch_available):
        """The machine's rule: the Chrono setting is on AND (a reward is latched OR the event is not inactive)."""
        return bool(enabled and (latch_available or state != INACTIVE))

    def export(self, at, persist_for=PERSIST_FOR):
        """What the next session may restore: only a corroborated `inactive`, with its expiry. `persist_for` is the
        one lever that trades startup convenience against risk: a restored `inactive` lets the FIRST decision of a
        session skip the operator hold, so a wrong schedule could cost a reward in that window (docs: section 3)."""
        if self.mode != "auto" or self.schedule is None or self.state(at).state != INACTIVE:
            return None
        until = at + persist_for
        start = self.schedule.next_window_start(at)
        if start is not None:
            until = min(until, start)
        return {"inactive_until": until.isoformat()}

    def restore(self, data, at):
        """Restore only when everything still holds: auto mode, a schedule that still says outside, not expired."""
        if self.mode != "auto" or self.schedule is None or not data:
            return False
        try:
            until = datetime.fromisoformat(data["inactive_until"])
        except (KeyError, TypeError, ValueError):
            return False
        if at >= until or self.schedule.expected_active(at):
            return False
        self.persisted_until = until
        return True
