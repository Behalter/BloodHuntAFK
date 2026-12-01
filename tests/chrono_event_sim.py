"""Deterministic two-week simulation of the optional Chrono event-state model (helper, not a test module).

Ground truth: an event runs Friday and Saturday and Sunday of both weeks; in the first week the event is EXTENDED to
Monday 10:00 (the schedule does not know). With `unannounced=True` there is also an event the schedule never
announced, on Tuesday 2026-12-15 from 06:00 to 23:00 (the schedule is wrong). Two sessions a day, alternating:
  A  starts at a final summary (no lobby evidence); a match ends every 6 minutes and shows a reward card while the
     event is live
  B  starts in the lobby; one observation every 2 minutes for 16 minutes; the FIRST one is the fade-in frame, whose
     icon scores 0.000 even in a live event; later ones show the icon exactly when the event is live
Two decisions per session: D1 at the start (after the first observation of a B session), D2 20 minutes later. A
decision is the machine's `collecting` rule with the Chrono setting on and no reward latched. Measured against the
truth:
  missed   collecting was False while the event was live (a claimable reward could have been bypassed)
  holds    collecting was True while no event was live (an unnecessary operator hold outside an event period)
"""
from datetime import datetime, timedelta

from scripts import chrono_event_state as ces

START = datetime(2026, 12, 7)                      # a Monday
DAYS = 14
SESSION_HOURS = (9, 19)


def event_live(at, unannounced=False):
    day = at.replace(hour=0, minute=0, second=0, microsecond=0)
    if day.weekday() in (4, 5, 6):
        return True
    if datetime(2026, 12, 14) <= at < datetime(2026, 12, 14, 10):                 # the unannounced extension
        return True
    return unannounced and datetime(2026, 12, 15, 6) <= at < datetime(2026, 12, 15, 23)


def sessions():
    i = 0
    for d in range(DAYS):
        for h in SESSION_HOURS:
            yield START + timedelta(days=d, hours=h), ("A" if i % 2 == 0 else "B")
            i += 1


def evidence(kind, t0, unannounced=False):
    out = []
    if kind == "A":
        for k in range(0, 61, 6):
            at = t0 + timedelta(minutes=k)
            if event_live(at, unannounced):
                out.append((at, ces.REWARD_CARD))
    else:
        for k in range(0, 17, 2):
            at = t0 + timedelta(minutes=k)
            fade_in = k == 0
            out.append((at, ces.ICON_PRESENT if event_live(at, unannounced) and not fade_in else ces.ICON_ABSENT))
    return out


def policy_factory(name, persist_for=None):
    schedule = ces.Schedule()
    return {
        "on": lambda: ces.EventModel("on"),
        "off": lambda: ces.EventModel("off"),
        "auto_no_schedule": lambda: ces.EventModel("auto"),
        "auto_schedule": lambda: ces.EventModel("auto", schedule),
    }.get(name, lambda: ces.EventModel("auto", schedule))


def simulate(name, persist_for=None, unannounced=False):
    """-> dict(total, missed, holds, idle_allowed, live_decisions, idle_decisions)"""
    blob = None
    total = missed = holds = live_n = idle_n = 0
    for t0, kind in sessions():
        model = policy_factory(name)()
        if persist_for is not None and blob is not None:
            model.restore(blob, t0)
        events = evidence(kind, t0, unannounced)
        times = (t0 + timedelta(minutes=0, seconds=0), t0 + timedelta(minutes=20))
        for n_dec, at in enumerate(times):
            for when, ev in events:
                if when <= at and (n_dec == 0 or when > times[0]):
                    model.observe(when, ev)
            state = model.state(at).state
            collecting = ces.EventModel.collecting(state, True, False)
            live = event_live(at, unannounced)
            total += 1
            live_n += live
            idle_n += not live
            if not collecting and live:
                missed += 1
            if collecting and not live:
                holds += 1
            if n_dec == 1 and persist_for is not None:
                exported = model.export(at, persist_for)
                if exported:
                    blob = exported
    return {"total": total, "missed": missed, "holds": holds, "live_decisions": live_n, "idle_decisions": idle_n,
            "idle_allowed": idle_n - holds}


POLICIES = (("on", None), ("off", None), ("auto_no_schedule", None), ("auto_schedule", None),
            ("auto_schedule_persist_12h", timedelta(hours=12)), ("auto_schedule_persist_24h", timedelta(hours=24)))


def table(unannounced=False):
    rows = []
    for name, persist in POLICIES:
        base = "auto_schedule" if "persist" in name else name
        rows.append((name, simulate(base, persist, unannounced)))
    return rows
