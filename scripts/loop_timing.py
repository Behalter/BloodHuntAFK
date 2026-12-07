"""Observation-only timing of the wave loop (A12 diagnostics).

This module decides nothing. The runtime hands it times it has already read; it keeps a few counters and a short
text for the log. It never touches a device, a setting or a decision, and any error switches it off for the rest of
the session (reported once by the caller) without propagating.

What it records is MEASURED only: the interval between two loop ticks, how long the previous iteration's own work
took, how long its final wait took against what was asked. It does not name a cause. A gap record says where the
time went, as far as the runtime could see; "unaccounted" is time the runtime did not measure (for example inside a
capture call or outside the process), and the record says so.

The watchdog itself (more than 2.5 s between ticks) stays in `wave_runtime.py` untouched.
"""
from bisect import bisect_left

# Upper edges (seconds) of the interval histogram; the last bucket is "above the final edge".
EDGES = (0.55, 0.75, 1.0, 1.5, 2.0, 2.5)
TOP = 5


class LoopTiming:
    def __init__(self, top=TOP):
        self.disabled = False
        self.top_n = top
        self.ticks = 0                      # ticks seen
        self.intervals = 0                  # tick-to-tick intervals counted (not after a restart of the clock)
        self.restarts = 0                   # ticks that followed a restart of the observation clock
        self.longest = []                   # (interval, session seconds), largest first, at most `top`
        self.histogram = [0] * (len(EDGES) + 1)
        self.total = 0.
        self._prev_tick = None
        self._work_done = None              # when the previous iteration finished its own work
        self._wait = None                   # (requested, actual) of the previous iteration's final wait

    # -- feeding (all failure-isolated; return None) ---------------------------------------------------------
    def tick(self, tick, last, session_seconds=0.):
        """At the top of an iteration, with the runtime's `last` (None right after a restart of the clock)."""
        self._safe(self._tick, tick, last, session_seconds)

    def work_done(self, when):
        """Just before the iteration's final wait."""
        self._safe(self._set, "_work_done", when)

    def waited(self, requested, started, finished):
        """Around the iteration's final wait."""
        self._safe(self._set, "_wait", (requested, finished - started))

    # -- text for the log -------------------------------------------------------------------------------------
    def gap_text(self, tick, last):
        """One line for the actions log when the watchdog ends the session. Never raises."""
        try:
            if self.disabled or last is None:
                return "timing record unavailable"
            gap = tick - last
            parts = [f"measured gap {gap:.2f}s between ticks"]
            busy = (self._work_done - self._prev_tick) if (self._work_done is not None
                                                          and self._prev_tick is not None
                                                          and self._work_done >= self._prev_tick) else None
            if busy is not None:
                parts.append(f"previous iteration work {busy:.2f}s")
            else:
                parts.append("previous iteration work not measured (it left by another path)")
            if self._wait is not None and busy is not None:
                req, act = self._wait
                parts.append(f"its final wait asked {req:.2f}s, took {act:.2f}s")
                parts.append(f"unaccounted {max(0., gap - busy - act):.2f}s")
            parts.append(f"ticks {self.ticks}, longest earlier interval {self.longest[0][0]:.2f}s"
                         if self.longest else f"ticks {self.ticks}")
            parts.append("measured values only; the cause is not determined by this record")
            return "; ".join(parts)
        except Exception:
            self.disabled = True
            return "timing record unavailable"

    def summary_text(self):
        """One line at the end of the session. Never raises."""
        try:
            if self.disabled:
                return "loop timing: unavailable"
            if not self.intervals:
                return f"loop timing: ticks={self.ticks}; intervals=0; restarts={self.restarts}"
            labels = [f"<={e}s:{n}" for e, n in zip(EDGES, self.histogram)] + [f">{EDGES[-1]}s:{self.histogram[-1]}"]
            top = ", ".join(f"{v:.2f}s@{t:.0f}s" for v, t in self.longest)
            return (f"loop timing: ticks={self.ticks}; intervals={self.intervals}; restarts={self.restarts}; "
                    f"mean={self.total / self.intervals:.3f}s; histogram {' '.join(labels)}; "
                    f"longest {top}; measured over intervals not following a clock restart")
        except Exception:
            self.disabled = True
            return "loop timing: unavailable"

    # -- internals ---------------------------------------------------------------------------------------------
    def _safe(self, fn, *args):
        if self.disabled:
            return
        try:
            fn(*args)
        except Exception:
            self.disabled = True

    def _set(self, name, value):
        setattr(self, name, value)

    def _tick(self, tick, last, session_seconds):
        self.ticks += 1
        if self._prev_tick is not None:
            if last is None:
                self.restarts += 1
            else:
                interval = tick - self._prev_tick
                self.intervals += 1
                self.total += interval
                self.histogram[bisect_left(EDGES, interval)] += 1
                self.longest.append((interval, session_seconds))
                self.longest.sort(reverse=True)
                del self.longest[self.top_n:]
        self._prev_tick = tick
        self._work_done = None
        self._wait = None
