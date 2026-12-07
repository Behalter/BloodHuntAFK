"""Bounded, numbers-only detector trace for offline diagnosis (BUG-002).

Observation only. This module never decides anything: it receives values the
runtime has already computed, keeps the most recent frames in a fixed-size ring
buffer, and writes them to detector_trace.csv only around a trigger event. A
session with no trigger creates no file. No images are stored; every column is
a score, a coverage, a label or a flag, so the file stays small and private
(it is written beside samples.csv/actions.csv in the git-ignored debug folder).

Failure isolation: any error while recording or writing disables the trace for
the rest of the session and is reported once; it never propagates.
"""
import csv
from collections import deque
from math import isfinite
from pathlib import Path

from scripts.diag_retention import RecentRows

FIELDS = (
    "seconds", "match", "trigger",
    "label_screen", "label_rune", "raw_phase", "raw_rune_masked", "rune_probe",
    "cov_white", "cov_gold", "cov_red",
    "incoming", "combat", "phase_header", "boss_objective", "boss_bar_run",
    "ending", "victory",
    "route_banner", "route_header", "route_boss",
    "post_screen", "post_markers",
    "ab_state", "ab_label", "ab_disabled", "ab_normal",
    "recovery", "closeout", "pending",
    "boss_cue", "boss_panel", "boss_ring", "boss_applied",
)
_FLOATS = {"cov_white", "cov_gold", "cov_red", "incoming", "combat", "phase_header",
           "boss_objective", "ending", "victory", "ab_label", "ab_disabled", "ab_normal",
           "boss_cue", "boss_panel", "boss_ring"}

# Trigger statuses seen in the runtime's own action log.
NOTE_TRIGGERS = {"stun_detected", "hud_suspended"}
QUIET_TERMINATIONS = ("STOPPED: MAX_HOURS reached.", "ABORTED: operator stop.")

# Mirrors the decision thresholds in scripts/analyze_video.detect. Diagnostic
# only; tests/test_detector_trace.py proves replay_phase agrees with detect().
T_VICTORY, T_ENDING, T_INCOMING = .90, .90, .78
T_COMBAT, T_HEADER, T_BOSS, BOSS_BAR_MIN = .86, .88, .90, 180


def replay_phase(incoming, combat, header, boss_objective, bar_run, ending, victory, rune_known):
    """Recompute detect()'s phase name from logged scores (offline replay aid)."""
    if victory >= T_VICTORY:
        return "post_match"
    if ending >= T_ENDING:
        return "match_ending"
    if incoming >= T_INCOMING:
        return "preparation"
    if (combat >= T_COMBAT or (header >= T_HEADER and rune_known)
            or (boss_objective >= T_BOSS and bar_run >= BOSS_BAR_MIN)):
        return "combat"
    return "unknown"


def _fmt(name, value):
    if value is None:
        return ""
    if name == "seconds":
        return f"{value:.3f}"
    if name in _FLOATS:
        return f"{value:.4f}" if isfinite(value) else ""
    if isinstance(value, bool):
        return int(value)
    return value


class DetectorTrace:
    def __init__(self, path, *, pre_rows=60, post_rows=240, max_rows=2000,
                 unknown_run=4, calm_rows=20, on_error=None, recent_rows=1500):
        if min(pre_rows, post_rows, max_rows, unknown_run, calm_rows) < 1:
            raise ValueError("trace bounds must be positive")
        self.path = path
        # A12: rows after the cap go to a fixed-size recent ring (detector_trace_recent.csv) instead of being dropped.
        self.recent = RecentRows(Path(path).with_name(Path(path).stem + "_recent.csv"), FIELDS, recent_rows,
                                 on_error=on_error) if recent_rows else None
        self.post_rows, self.max_rows = post_rows, max_rows
        self.unknown_run, self.calm_rows = unknown_run, calm_rows
        self.on_error = on_error
        self.ring = deque(maxlen=pre_rows)   # (sequence, row tuple)
        self.sequence = 0
        self.written_to = 0                  # highest sequence already written
        self.rows_written = 0
        self.active_until = 0
        self.calm = 0
        self.unknown = 0
        self.seen_known = False
        self.disabled = False
        self._file = self._writer = None
        self._pending_trigger = ""

    # -- public, never raises -------------------------------------------------
    def note(self, status, seconds, details=""):
        """Called with each action-log status; starts a capture window if relevant."""
        try:
            if self.disabled:
                return
            if status in NOTE_TRIGGERS or (
                    status == "terminated" and not details.startswith(QUIET_TERMINATIONS)):
                self._start(status)
        except Exception as exc:
            self._fail(exc)

    def record(self, seconds, match, d, p, row, ability, image=None, f_glyph=None,
               recovery="", closeout=False, pending="", boss=None):
        try:
            if self.disabled:
                return
            probe, cov = self._probe(image, f_glyph)
            row_values = {
                "seconds": seconds, "match": match, "trigger": "",
                "label_screen": row.screen, "label_rune": row.visible_rune,
                "raw_phase": d.phase.value, "raw_rune_masked": d.rune.value, "rune_probe": probe,
                "cov_white": cov[0], "cov_gold": cov[1], "cov_red": cov[2],
                "incoming": d.incoming_score, "combat": d.combat_score,
                "phase_header": d.phase_header_score, "boss_objective": d.boss_objective_score,
                "boss_bar_run": d.boss_bar_run, "ending": d.ending_score, "victory": d.victory_score,
                "route_banner": d.combat_score >= T_COMBAT,
                "route_header": d.phase_header_score >= T_HEADER and probe not in (None, "unknown"),
                "route_boss": d.boss_objective_score >= T_BOSS and d.boss_bar_run >= BOSS_BAR_MIN,
                "post_screen": p.screen, "post_markers": ";".join(p.markers) if p.markers else "",
                "ab_state": ability.state if ability else None,
                "ab_label": ability.label if ability else None,
                "ab_disabled": ability.disabled if ability else None,
                "ab_normal": ability.normal if ability else None,
                "recovery": recovery or "", "closeout": closeout, "pending": pending or "",
                "boss_cue": boss["cue"] if boss else None, "boss_panel": boss["panel"] if boss else None,
                "boss_ring": boss["ring"] if boss else None, "boss_applied": boss["applied"] if boss else None,
            }
            self.sequence += 1
            self.ring.append((self.sequence, row_values))
            if row.screen in {"preparation", "combat"}:
                self.seen_known = True
            self.unknown = self.unknown + 1 if row.screen == "unknown" else 0
            if self.unknown == self.unknown_run and self.seen_known:
                self.seen_known = False   # one trigger per unknown stretch
                self._start("unknown_run")
            if self.active_until:
                calm = row.screen != "unknown" and not (ability and ability.state == "blocked")
                self.calm = self.calm + 1 if calm else 0
                if self.calm >= self.calm_rows or self.sequence > self.active_until:
                    self.active_until = 0
                self._write_pending()
                if not self.active_until and self.recent is not None:
                    self.recent.flush()
        except Exception as exc:
            self._fail(exc)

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

    # -- internals ------------------------------------------------------------
    @staticmethod
    def _probe(image, f_glyph):
        if image is None or f_glyph is None:
            return None, (None, None, None)
        import numpy as np
        if not isinstance(image, np.ndarray):
            return None, (None, None, None)
        from scripts.analyze_video import rune_detail
        rune, coverage = rune_detail(image, f_glyph)
        return rune.value, coverage or (None, None, None)

    def _start(self, reason):
        self._pending_trigger = reason
        self.active_until = self.sequence + self.post_rows
        self.calm = 0
        self._write_pending()

    def _write_pending(self):
        rows = [(n, r) for n, r in self.ring if n > self.written_to]
        if not rows:
            return
        for index, (n, values) in enumerate(rows):
            if self.rows_written >= self.max_rows and self.recent is None:
                break                   # no recent ring: the original behaviour, rows past the cap are dropped
            if self._pending_trigger and index == len(rows) - 1:
                # Tag the most recent frame: the pre-roll before it is context.
                values = dict(values, trigger=self._pending_trigger)
                self._pending_trigger = ""
            formatted = [_fmt(name, values[name]) for name in FIELDS]
            if self.rows_written < self.max_rows:
                if self._writer is None:
                    self._file = open(self.path, "x", newline="", encoding="utf-8")
                    self._writer = csv.writer(self._file)
                    self._writer.writerow(FIELDS)
                self._writer.writerow(formatted)
                self.rows_written += 1
            else:
                self.recent.add(formatted)
            self.written_to = n
        if self._file is not None:
            self._file.flush()

    def _fail(self, exc):
        self.disabled = True
        self.close()
        if self.on_error is not None:
            try:
                self.on_error(f"detector trace disabled: {type(exc).__name__}")
            except Exception:
                pass
