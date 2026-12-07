"""Bounded retention for the capped diagnostic traces (A12). Observation only: it decides nothing.

The detector trace and the Arcana trace each keep their first N rows in the file they always wrote (the initial
context and the earliest incidents; unchanged). Once that cap is reached, later rows used to be dropped, so a long
session had no trace for its last hours. Now those later rows go into a second, fixed-size ring that is written to
`<name>_recent.csv` (same columns, same units) at the end of each incident window and when the session closes.

The recent file is replaced as a whole through a temporary file, so a reader never sees a half-written file, and the
first file is never touched after its cap. Disk use is bounded: head cap + recent cap rows, whatever the session length.

Failure isolation: a failure here switches only the recent ring off and is reported once through `on_error`; it
never reaches the caller's decisions and never stops the head file.
"""
import csv
import os
from collections import deque


class RecentRows:
    def __init__(self, path, header, maxlen, on_error=None):
        self.path, self.header, self.maxlen, self.on_error = path, tuple(header), maxlen, on_error
        self.rows = deque(maxlen=maxlen)
        self.added = 0                      # rows ever offered after the cap
        self.dirty = False
        self.disabled = False
        self.flushes = 0

    @property
    def dropped(self):
        """Rows that were offered and have since been pushed out of the ring."""
        return max(0, self.added - len(self.rows))

    def add(self, row):
        if self.disabled:
            return
        try:
            self.rows.append(list(row))
            self.added += 1
            self.dirty = True
        except Exception as exc:
            self._fail(exc)

    def flush(self):
        if self.disabled or not self.dirty:
            return
        try:
            tmp = f"{self.path}.tmp"
            with open(tmp, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(self.header)
                writer.writerows(self.rows)
            os.replace(tmp, self.path)
            self.dirty = False
            self.flushes += 1
        except Exception as exc:
            self._fail(exc)

    def text(self):
        """Short statement for the session summary."""
        if self.disabled:
            return "recent rows unavailable"
        if not self.added:
            return "cap not reached"
        return (f"cap reached; recent file holds {len(self.rows)} rows, {self.dropped} older rows dropped "
                f"after the cap")

    def _fail(self, exc):
        self.disabled = True
        self.rows.clear()
        if self.on_error is not None:
            try:
                self.on_error(f"recent diagnostic rows disabled: {type(exc).__name__}")
            except Exception:
                pass
