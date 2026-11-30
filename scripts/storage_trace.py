"""Observation-only trace of the guarded storage-full routine (BUG-004, Phase 2).

Records, for every routine step, how much the screen changed since the previous step and
which screen the existing classifier sees, so the point where the real sequence stops
looking like a working one can be located after the fact. It never decides anything:

  * it sends no input and retries nothing, and the routine's steps, order, waits and
    guards are exactly as without it (tests/test_storage_trace.py proves this);
  * it makes no success/failure judgement and gates nothing;
  * it stores no images: only numbers (a mean absolute difference on a 64x36 grey
    thumbnail, a 4x4 grid of the same, step timing) and the classifier's screen label;
  * output is bounded (a few rows per routine run, 500 rows per session) and any error
    disables it for the rest of the session without touching the routine.

What it cannot do yet: tell whether a step reached the *right* screen. That needs
reference crops (notably the smelt rewards screen) that are not available, so it is not
visual verification. The `suspect_no_effect` column only flags a step that was expected to
change the screen but left it nearly unchanged; game animation can hide a no-effect
click, so the raw numbers are authoritative and the flag threshold is uncalibrated.
"""
import csv
import time

GRID = 4
THUMB = (64, 36)                       # width, height
NO_EFFECT_BELOW = 1.0                  # mean abs grey difference (0-255); UNCALIBRATED
PROBE_LEAD = 0.15                      # seconds before a step's wait ends at which to look

# Whether the profile's step is expected to visibly change the screen. None = may or may not
# (a typing step changes little; the smelt confirmation popup does not always appear, so its
# click can land on empty background; dismissing rewards depends on that popup).
EXPECTED_CHANGE = {
    "Prepare": True, "Forge tab": True, "Filter": True, "Rating box": None,
    "Type rating": None, "Confirm": True, "Select all": True, "Smelt": True,
    "Confirm smelt": None, "Dismiss rewards": None, "Overview tab": True,
    "Play now": True, "Start": True,
}

FIELDS = (("run", "step", "name", "kind", "wait", "t_probe", "change")
          + tuple(f"g{r}{c}" for r in range(GRID) for c in range(GRID))
          + ("classifier_screen", "expected_change", "suspect_no_effect", "note"))


def thumbnail(frame):
    import cv2
    import numpy as np
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.resize(gray, THUMB, interpolation=cv2.INTER_AREA).astype(np.float32)


def change_metrics(previous, current):
    """(overall mean abs difference, GRID*GRID block means) between two thumbnails."""
    import numpy as np
    diff = np.abs(current - previous)
    w, h = THUMB
    blocks = diff.reshape(GRID, h // GRID, GRID, w // GRID).mean(axis=(1, 3))
    return float(diff.mean()), [float(v) for v in blocks.ravel()]


def first_divergence(rows):
    """Name of the first step expected to change the screen that barely did, else None."""
    for row in rows:
        if row.get("suspect_no_effect") == 1:
            return row["name"]
    return None


class StorageObserver:
    def __init__(self, path, *, max_rows=500, classify=None, on_error=None, clock=time.monotonic):
        self.path, self.max_rows = path, max_rows
        self.classify, self.on_error, self.clock = classify, on_error, clock
        self.disabled = False
        self.rows_written = 0
        self.run = 0
        self.baseline = None
        self._previous = None
        self._t0 = 0.
        self._rows = []
        self._file = self._writer = None

    # All public methods are failure-isolated and return nothing.
    def arm(self, frame):
        """Baseline: the frame the runtime already had when it decided to run the routine."""
        self._safe(self._arm, frame)

    def begin(self, name, steps):
        self._safe(self._begin, name)

    def after_step(self, index, step, screen):
        self._safe(self._after_step, index, step, screen)

    def end(self, completed):
        self._safe(self._end, completed)

    def close(self):
        try:
            if self._file is not None:
                self._file.close()
        except Exception:
            pass
        self._file = self._writer = None

    # -- internals -------------------------------------------------------------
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
                    self.on_error(f"storage trace disabled: {type(exc).__name__}")
                except Exception:
                    pass

    def _arm(self, frame):
        self.baseline = thumbnail(frame)

    def _begin(self, name):
        self.run += 1
        self._t0 = self.clock()
        self._previous = self.baseline
        self.baseline = None
        self._rows = []

    def _after_step(self, index, step, screen):
        frame = screen.grab()
        current = thumbnail(frame)
        t = self.clock() - self._t0
        if self._previous is not None:
            change, grid = change_metrics(self._previous, current)
        else:
            change, grid = None, [None] * (GRID * GRID)
        self._previous = current
        label = None
        if self.classify is not None and step.get("wait", 0) >= 0.25:
            try:
                label = self.classify(frame)
            except Exception:
                label = None
        expected = EXPECTED_CHANGE.get(step["name"])
        suspect = (None if expected is not True or change is None
                   else int(change < NO_EFFECT_BELOW))
        kind = "click" if "click" in step else "type" if "type" in step else "key"
        row = {"run": self.run, "step": index, "name": step["name"], "kind": kind,
               "wait": step.get("wait"), "t_probe": t, "change": change,
               "classifier_screen": label,
               "expected_change": None if expected is None else int(expected),
               "suspect_no_effect": suspect, "note": ""}
        row.update({f"g{r}{c}": grid[r * GRID + c] for r in range(GRID) for c in range(GRID)})
        self._rows.append(row)
        self._write(row)

    def _end(self, completed):
        first = first_divergence(self._rows)
        self._write({"run": self.run, "step": "summary", "name": "", "kind": "",
                     "note": f"completed={bool(completed)};steps_probed={len(self._rows)};"
                             f"first_suspect_no_effect={first or ''}"})

    def _write(self, row):
        if self.rows_written >= self.max_rows:
            return
        if self._writer is None:
            self._file = open(self.path, "x", newline="", encoding="utf-8")
            self._writer = csv.writer(self._file)
            self._writer.writerow(FIELDS)
        self._writer.writerow([self._fmt(row.get(name)) for name in FIELDS])
        self._file.flush()
        self.rows_written += 1

    @staticmethod
    def _fmt(value):
        if value is None:
            return ""
        if isinstance(value, float):
            return f"{value:.3f}"
        return value
