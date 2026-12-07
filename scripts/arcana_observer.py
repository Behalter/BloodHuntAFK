"""Feature #6 (Arcana Store), v1.5 observation-only milestone: a passive observer of the BLESSING SHOP.

It looks at frames the runtime has ALREADY captured and classified and writes one bounded CSV (`arcana_trace.csv`) of what it saw.
It never sends a key or a click, never decides anything, and nothing in the runtime reads its output:

  * shop visits: when the shop opened and closed (the production `blessing_shop` classification, debounced over two samples),
    the visit number overall and inside the runtime's match, the screen before and after, and how long it stayed open;
  * the REMAINING balance digit, as scores against reference digits and, only when one digit is clearly best, as a reading (initial,
    uncalibrated limits; it is not read in the first moments after an opening, because a reopened shop shows a stale 0 first);
  * whether the offer picture changed a lot inside a visit (a plain picture difference, uncalibrated). That happens both when a card
    is chosen (its selection animation) and when a new set fades in, so it is corroboration of activity, never proof of a purchase
    and never proof of a new set;
  * match boundaries: a new match starts, as far as the observer can tell from the screens alone, at the first confirmed Match
    Found, map loading or hero selection that follows a confirmed results or summary screen. The runtime's own match number
    advances later (only when it is ready to press F), so a shop visit made while the next match is loading would carry the OLD
    number if that were used alone. Every row therefore says how its match number was reached (`attribution`):
      session_start  the first match of the session: the runtime's own number, nothing earlier to compare with;
      verified       the observer's screen evidence and the runtime's counter agree;
      screen_only    screen evidence says a new match has begun but the runtime counter has not caught up. Uncertain until it does:
                     the runtime catching up writes an `attribution_confirmed` row, and nothing is ever promoted silently;
      runtime_only   the runtime counter advanced without the observer seeing a boundary (a screen was missed): a fallback.
    The runtime's number is always written beside it (`runtime_match`). A gap of two or more between the counters is written once
    as `match_counter_mismatch`. The first sighting of each boundary screen per match is logged (`screen_first`).

It stores numbers and short labels only, never a picture. Every public method is failure-isolated: any error switches the
observer off for the rest of the session and the runtime carries on. The output is capped.

What it does NOT establish: it does not say which card was chosen, whether a purchase succeeded, or how many points were earned.
Those stay with the accepted accounting rules (an unresolved click counts as spent, an unknown stays unknown, corroboration is
never confirmation); this module feeds none of them. The geometry is for a 1920x1080 frame only.
"""
import argparse
import csv
import hashlib
import time
from pathlib import Path

import numpy as np

from scripts import arcana_offline_readers as rd
from scripts.diag_retention import RecentRows

DIGITS_RELATIVE = Path("profiles") / "16x9" / "arcana_templates.npz"
FIELDS = ("seconds", "match", "event", "visit", "visit_in_match", "detail",
          "balance", "bal_score", "bal_margin", "picture_change", "runtime_match", "attribution")
BOUNDARY_SCREENS = ("progression", "results", "final_summary", "match_found", "map_loading", "hero_selection",
                    "preparation")
POST_MATCH_SCREENS = ("progression", "results", "final_summary")      # a match is over
NEW_MATCH_SCREENS = ("match_found", "map_loading", "hero_selection")  # ... and the next one has begun
SESSION_START, VERIFIED, SCREEN_ONLY, RUNTIME_ONLY = "session_start", "verified", "screen_only", "runtime_only"
CONFIRM_SAMPLES = 2             # consecutive samples that open or close a visit, or confirm a boundary screen
SETTLE_SECONDS = 0.4            # a balance is not reported until the visit has been open this long (stale-zero window)
BALANCE_MIN_SCORE = 0.90        # INITIAL, uncalibrated: best digit score needed to report a reading
BALANCE_MIN_MARGIN = 0.15       # INITIAL, uncalibrated: lead over the runner-up needed to report a reading
PICTURE_CHANGED_ABOVE = 15.0    # INITIAL, uncalibrated: mean grey difference of the name strip that is called a big change
MAX_ROWS = 1500
MAX_SAMPLE_ROWS_PER_VISIT = 8


# ----------------------------------------------------------------------------------------------------- reference digits
def _digit_shape():
    x0, y0, x1, y1 = rd.BALANCE_CORE
    return y1 - y0, x1 - x0


def load_digits(path):
    """{digit: [core crop]} from the optional reference file, or None when it does not exist. A bad file raises."""
    path = Path(path)
    if not path.is_file():
        return None
    with np.load(path, allow_pickle=False) as data:
        names = set(data.files)
        digits = {n[len("digit_"):]: data[n] for n in names if n.startswith("digit_")}
        if names - {"schema"} != {"digit_" + d for d in digits} or "schema" not in names:
            raise ValueError("Unexpected Arcana reference entries")
        version = data["schema"]
        if version.shape != () or version.dtype != np.uint8 or int(version) != 1:
            raise ValueError("Unsupported Arcana reference schema")
        out = {}
        for digit, crop in digits.items():
            if len(digit) != 1 or not digit.isdigit():
                raise ValueError("Bad digit key")
            if crop.shape != _digit_shape() or crop.dtype != np.uint8 or float(crop.std()) < 8:
                raise ValueError(f"Invalid reference digit {digit}")
            out[digit] = [crop.copy()]
    return out or None


def export_digits(entries, output):
    """Offline: write the reference file from (digit, recording, container seconds) entries. Never overwrites."""
    import cv2
    if Path(output).exists():
        raise ValueError("Output already exists; will not overwrite")
    arrays = {"schema": np.array(1, dtype=np.uint8)}
    for digit, recording, seconds in entries:
        if "digit_" + digit in arrays:
            raise ValueError(f"Digit {digit} given twice")
        cap = cv2.VideoCapture(str(recording))
        try:
            if not cap.isOpened() or not cap.set(cv2.CAP_PROP_POS_MSEC, seconds * 1000):
                raise ValueError("Cannot read the reference recording")
            ok, frame = cap.read()
        finally:
            cap.release()
        if not ok or frame.shape != (1080, 1920, 3):
            raise ValueError("Cannot read a 1920x1080 reference frame")
        arrays["digit_" + digit] = rd.balance_crop(frame)
    with open(output, "xb") as stream:
        np.savez_compressed(stream, **arrays)
    load_digits(output)                              # validates what was written
    return arrays


# ----------------------------------------------------------------------------------------------------- reading a frame
def read_frame(image, digits):
    """(name strip, digit scores or None) of one captured 1920x1080 frame. Pure; patched by tests."""
    strip = rd.name_strip(image)
    scores = rd.balance_scores(image, digits) if digits else None
    return strip, scores


def decide_balance(scores):
    """(digit text or '', best score, margin). Reports a digit only when it is clearly best; otherwise '' (unread, never 0)."""
    if not scores:
        return "", None, None
    best, score, margin = rd.best_and_margin(scores)
    if score >= BALANCE_MIN_SCORE and margin >= BALANCE_MIN_MARGIN:
        return str(best), score, margin
    return "", score, margin


# ----------------------------------------------------------------------------------------------------- the observer
class ArcanaObserver:
    def __init__(self, path, *, digits=None, reader=None, on_error=None, max_rows=MAX_ROWS, recent_rows=MAX_ROWS):
        self.path, self.digits, self.reader = path, digits, reader
        self.on_error, self.max_rows = on_error, max_rows
        # A12: rows after the cap go to a fixed-size recent ring (arcana_trace_recent.csv) instead of being dropped.
        self.recent = RecentRows(Path(path).with_name(Path(path).stem + "_recent.csv"), FIELDS, recent_rows,
                                 on_error=on_error) if recent_rows else None
        self.disabled = False
        self.rows_written = 0
        self.visits = 0                       # visits opened this session
        self.visits_by_match = {}
        self.match = None                     # the match number rows are filed under
        self.runtime_match = None             # the runtime's own counter, last seen (None: no runtime, e.g. offline replay)
        self.basis = SESSION_START            # how `match` was reached (see the module doc)
        self.basis_by_match = {}
        self.unconfirmed = []                 # visit_in_match numbers filed under screen evidence only
        self.post_match_seen = False          # a results or summary screen was confirmed since the last new match
        self.match_started = True             # the current match has really begun (its preparation was seen, or the session began in it)
        self.mismatch_written = False
        self.in_shop = False
        self.open_streak = self.close_streak = 0
        self.open_candidate = self.close_candidate = None
        self.screen_before = ""
        self.visit_started = None
        self.visit_samples = self.visit_rows = 0
        self.first_strip = None
        self.max_change = 0.
        self.changed_seen = False
        self.balance_seen = []
        self.streaks = {}
        self.seen = set()
        self._file = self._writer = None

    # public API: all failure-isolated, none returns anything
    def feed(self, now, match, row, image):
        self._safe(self._feed, now, match, row, image)

    def note_pause(self, now):
        self._safe(self._pause, now)

    def finish(self, now, ended_by=""):
        self._safe(self._finish, now, ended_by)

    def close(self):
        try:
            if self._file is not None:
                self._file.close()
        except Exception:
            pass
        self._file = self._writer = None
        try:
            if self.recent is not None:
                self.recent.flush()
        except Exception:
            pass

    def retention_text(self):
        """For the session summary: what the head file and the recent ring hold. Never raises."""
        recent = self.recent.text() if self.recent is not None else "no recent ring"
        return f"{self.rows_written} of {self.max_rows} head rows; {recent}"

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
                    self.on_error(f"arcana observer disabled: {type(exc).__name__}")
                except Exception:
                    pass

    def _write(self, now, event, detail="", **extra):
        if self.rows_written >= self.max_rows and self.recent is None:
            return
        values = {"seconds": now, "match": self.match, "event": event, "visit": self.visits or "",
                  "visit_in_match": self.visits_by_match.get(self.match, 0) or "", "detail": detail,
                  "runtime_match": self.runtime_match, "attribution": self.basis}
        values.update(extra)
        formatted = [self._fmt(values.get(name)) for name in FIELDS]
        if self.rows_written >= self.max_rows:
            self.recent.add(formatted)                  # past the cap: the recent ring, written at the end of each visit
            if event == "visit_close":
                self.recent.flush()
            return
        if self._writer is None:
            self._file = open(self.path, "x", newline="", encoding="utf-8")
            self._writer = csv.writer(self._file)
            self._writer.writerow(FIELDS)
        self._writer.writerow(formatted)
        self._file.flush()
        self.rows_written += 1

    @staticmethod
    def _fmt(value):
        if value is None:
            return ""
        if isinstance(value, float):
            return f"{value:.3f}"
        return value

    def _feed(self, now, match, row, image):
        if self.match is None:
            self.match = 1 if match is None else match
            self.runtime_match = match
            self.basis_by_match[self.match] = self.basis
        self._boundaries(now, row)
        if match is not None and match != self.runtime_match:
            self._runtime_moved(now, match)
        if row.screen == "blessing_shop":
            self.close_streak, self.close_candidate = 0, None
            if not self.in_shop:
                if self.open_streak == 0:
                    self.open_candidate = now
                self.open_streak += 1
                if self.open_streak >= CONFIRM_SAMPLES:
                    self._open_visit(self.open_candidate)
                    self._sample(now, image)
            else:
                self._sample(now, image)
            return
        self.open_streak, self.open_candidate = 0, None
        if self.in_shop:
            if self.close_streak == 0:
                self.close_candidate = now
            self.close_streak += 1
            if self.close_streak >= CONFIRM_SAMPLES:
                self._close_visit(self.close_candidate, f"next_screen={row.screen}")
                self.screen_before = row.screen
        else:
            self.screen_before = row.screen

    def _boundaries(self, now, row):
        label = row.screen if row.screen in BOUNDARY_SCREENS else None
        for name in list(self.streaks):
            if name != label:
                self.streaks[name] = 0
        if label is None:
            return
        self.streaks[label] = self.streaks.get(label, 0) + 1
        confirmed = self.streaks[label] >= CONFIRM_SAMPLES
        if confirmed and label == "preparation":
            self.match_started = True
        # results can still be visible behind the Match Found pop-up: only a match that has really begun can end
        if confirmed and label in POST_MATCH_SCREENS and self.match_started:
            self.post_match_seen = True
        if confirmed and label in NEW_MATCH_SCREENS and self.post_match_seen:
            self._new_match(now, f"screen:{label}")
        if confirmed and label not in self.seen:
            self.seen.add(label)
            self._write(now, "screen_first", label)

    def _switch_match(self, now, number, source, basis):
        if self.in_shop:
            self._close_visit(now, "match_changed")
        self._write(now, "match_change", f"from={self.match};to={number};visits_in_previous="
                    f"{self.visits_by_match.get(self.match, 0)};source={source}")
        self.match = number
        self.basis = basis
        self.basis_by_match[number] = basis
        self.unconfirmed = []
        self.seen = set()
        self._check_gap(now)

    def _new_match(self, now, source):
        self.post_match_seen = False
        self.match_started = False
        self._switch_match(now, self.match + 1, source, SCREEN_ONLY)       # the runtime's counter has not agreed yet

    def _runtime_moved(self, now, value):
        previous, self.runtime_match = self.runtime_match, value
        if previous is not None and value > previous:
            self.post_match_seen = False                   # the runtime has already counted this match start: do not count it twice
            if value - previous >= 2 and not self.mismatch_written:
                self.mismatch_written = True
                self._write(now, "match_counter_mismatch", f"runtime_jumped_from={previous};to={value}")
        if value == self.match:
            if self.basis == SCREEN_ONLY:                  # the counters now agree: the earlier visits are confirmed
                self.basis = self.basis_by_match[value] = VERIFIED
                self._write(now, "attribution_confirmed",
                            f"match={value};visits_in_match={','.join(map(str, self.unconfirmed)) or 'none'}")
                self.unconfirmed = []
        elif value > self.match:                           # the runtime moved and no boundary was seen: a fallback
            self._switch_match(now, value, "runtime", RUNTIME_ONLY)
            self.match_started = True                      # the runtime only counts a match once it is in preparation
        self._check_gap(now)

    def _check_gap(self, now):
        if (self.runtime_match is not None and abs(self.match - self.runtime_match) >= 2
                and not self.mismatch_written):
            self.mismatch_written = True
            self._write(now, "match_counter_mismatch", f"observer={self.match};runtime={self.runtime_match}")

    def _open_visit(self, started):
        self.visits += 1
        self.visits_by_match[self.match] = self.visits_by_match.get(self.match, 0) + 1
        if self.basis == SCREEN_ONLY:
            self.unconfirmed.append(self.visits_by_match[self.match])
        self.in_shop = True
        self.visit_started = started
        self.visit_samples = self.visit_rows = 0
        self.first_strip = None
        self.max_change = 0.
        self.changed_seen = False
        self.balance_seen = []
        self._write(started, "visit_open", f"screen_before={self.screen_before or 'none'}")

    def _sample(self, now, image):
        strip, scores = (self.reader or read_frame)(image, self.digits)
        self.visit_samples += 1
        if self.first_strip is None:
            self.first_strip = strip
        change = float(np.abs(np.asarray(strip, dtype=np.float32) - self.first_strip).mean())
        self.max_change = max(self.max_change, change)
        age = now - self.visit_started
        reading, score, margin = decide_balance(scores)
        settled = age >= SETTLE_SECONDS
        if not settled:
            reading = ""
        newly_changed = change > PICTURE_CHANGED_ABOVE and not self.changed_seen
        if newly_changed:
            self.changed_seen = True
        new_reading = bool(reading) and (not self.balance_seen or self.balance_seen[-1] != reading)
        if reading and new_reading:
            self.balance_seen.append(reading)
        if self.visit_rows < MAX_SAMPLE_ROWS_PER_VISIT and (self.visit_samples <= 3 or new_reading or newly_changed):
            self.visit_rows += 1
            note = ("unsettled" if not settled else "") + (";" if not settled and newly_changed else "") \
                + ("picture_changed" if newly_changed else "")
            self._write(now, "visit_sample", note, balance=reading, bal_score=score, bal_margin=margin,
                        picture_change=change)

    def _close_visit(self, ended_at, why):
        duration = max(0., ended_at - self.visit_started)
        self._write(ended_at, "visit_close",
                    f"{why};duration={duration:.2f};samples={self.visit_samples};"
                    f"balances={'>'.join(self.balance_seen) or 'unread'};picture_changed={int(self.changed_seen)}",
                    picture_change=self.max_change)
        self.in_shop = False
        self.open_streak = self.close_streak = 0
        self.open_candidate = self.close_candidate = None

    def _pause(self, now):
        if self.in_shop:
            self._close_visit(now, "paused")
        self.open_streak = self.close_streak = 0
        self.open_candidate = self.close_candidate = None
        self.streaks = {}

    def _finish(self, now, ended_by):
        if self.in_shop:
            self._close_visit(now, "session_end")
        per = ",".join(f"{m}:{n}" for m, n in sorted(self.visits_by_match.items(), key=lambda kv: str(kv[0])))
        basis = ",".join(f"{m}:{b}" for m, b in sorted(self.basis_by_match.items(), key=lambda kv: str(kv[0])))
        self._write(now, "session_summary",
                    f"visits={self.visits};per_match={per or 'none'};attribution={basis or 'none'};"
                    f"digits={'loaded' if self.digits else 'none'};ended_by={ended_by}")


# ----------------------------------------------------------------------------------------------------- offline CLI
def main():
    parser = argparse.ArgumentParser(description="Export the reference balance digits for the Arcana observer (offline).")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--digit", action="append", nargs=3, metavar=("DIGIT", "RECORDING", "SECONDS"), required=True,
                        help="a digit, the recording that shows it steadily, and a container time in seconds")
    args = parser.parse_args()
    export_digits([(d, Path(r), float(s)) for d, r, s in args.digit], args.output)
    print(f"Reference file: {args.output.resolve()}")
    print(f"SHA-256: {hashlib.sha256(args.output.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
