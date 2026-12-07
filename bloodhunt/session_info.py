"""What the latest session left behind, for the Session tab (A13). Read-only; it decides nothing.

A session folder is `debug/wave_session_<date>_<time>_<ms>`. It holds actions.csv (always), and from A12 on a
timing_record.txt. Every piece is optional: an older session has no timing record, an abruptly ended one has no
`terminated` row, an empty folder has neither. Each gap is reported as what it is ("no end record") and nothing
is made up. Values shown are quoted from the files, not interpreted; a cause is never named.
"""
import csv
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

PREFIX = "wave_session_"
KNOWN = {"ABORTED: operator stop.": "stopped by the operator",
         "ABORTED: observation gap.": "ended by the observation-gap watchdog (no screen reading for over 2.5 s)"}


@dataclass
class SessionInfo:
    folder: str = ""
    started: str = ""                 # from the folder name
    last_change: str = ""             # newest file time in the folder
    has_actions: bool = False
    rows: int = 0
    last_seconds: float | None = None
    end_text: str = ""                # the `terminated` row's text, exactly
    end_note: str = ""                # plain wording for a known text
    timing: dict = field(default_factory=dict)       # parsed summary values, only those that parsed
    timing_raw: str = ""
    gaps: list = field(default_factory=list)         # gap record lines, as written
    retention: list = field(default_factory=list)    # retention statements, as written
    notes: list = field(default_factory=list)        # what is missing or incomplete

    @property
    def ended(self):
        return bool(self.end_text)


def find_latest(debug_dir):
    """The newest session folder (by name, which starts with its date) or None."""
    try:
        folders = [p for p in Path(debug_dir).iterdir() if p.is_dir() and p.name.startswith(PREFIX)]
    except OSError:
        return None
    return max(folders, key=lambda p: p.name) if folders else None


def _started(name):
    m = re.match(PREFIX + r"(\d{8})_(\d{6})", name)
    if not m:
        return ""
    try:
        return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return ""


def parse_timing(text):
    """The text of a timing_summary line (after the time stamp) -> {name: value} for what parses."""
    out = {}
    m = re.search(r"ticks=(\d+)", text)
    if m:
        out["ticks"] = int(m.group(1))
    m = re.search(r"intervals=(\d+)", text)
    if m:
        out["intervals"] = int(m.group(1))
    m = re.search(r"restarts=(\d+)", text)
    if m:
        out["restarts"] = int(m.group(1))
    m = re.search(r"mean=([\d.]+)s", text)
    if m:
        out["mean"] = float(m.group(1))
    m = re.search(r"histogram ([^;]*)", text)
    if m:
        buckets = re.findall(r"([<>]=?[\d.]+s):(\d+)", m.group(1))
        if buckets:
            out["histogram"] = [(label, int(n)) for label, n in buckets]
    m = re.search(r"longest ((?:[\d.]+s@\d+s(?:, )?)+)", text)
    if m:
        out["longest"] = [(float(a), int(b)) for a, b in re.findall(r"([\d.]+)s@(\d+)s", m.group(1))]
    return out


def read(folder):
    """-> SessionInfo for one session folder. Never raises."""
    folder = Path(folder)
    info = SessionInfo(folder=folder.name, started=_started(folder.name))
    try:
        info.last_change = datetime.fromtimestamp(max(
            (p.stat().st_mtime for p in folder.iterdir() if p.is_file()), default=folder.stat().st_mtime)
        ).strftime("%Y-%m-%d %H:%M:%S")
    except OSError:
        pass
    _read_actions(folder / "actions.csv", info)
    _read_timing(folder / "timing_record.txt", info)
    return info


def _read_actions(path, info):
    if not path.is_file():
        info.notes.append("No action log in this folder.")
        return
    info.has_actions = True
    try:
        with path.open(newline="", encoding="utf-8", errors="replace") as handle:
            for row in csv.DictReader(handle):
                info.rows += 1
                try:
                    info.last_seconds = float(row.get("seconds") or "")
                except ValueError:
                    pass
                if row.get("status") == "terminated":
                    info.end_text = (row.get("details") or "").strip()
    except (OSError, csv.Error) as exc:
        info.notes.append(f"The action log could not be read completely ({type(exc).__name__}).")
    if info.rows == 0:
        info.notes.append("The action log has no rows.")
    if not info.end_text:
        info.notes.append("No end record: the session is still running, or it ended abruptly "
                          "(the window was closed, the process was killed, or power was lost).")
    else:
        info.end_note = KNOWN.get(info.end_text, "")


def _read_timing(path, info):
    if not path.is_file():
        info.notes.append("No timing record: the session ran on a build before the A12 diagnostics, "
                          "or it ended before one was written.")
        return
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        info.notes.append(f"The timing record could not be read ({type(exc).__name__}).")
        return
    for line in lines:
        if line.startswith("gap_diagnostic"):
            info.gaps.append(line)
        elif line.startswith("timing_summary"):
            info.timing_raw = line.partition(": ")[2]
    if info.timing_raw:
        info.timing = parse_timing(info.timing_raw)
        info.retention = [p.strip() for p in info.timing_raw.split(";")
                          if p.strip().startswith(("detector_trace", "arcana_trace"))]
    else:
        info.notes.append("The timing record has no end-of-session summary: the session ended abruptly "
                          "or is still running.")


def summary_lines(info):
    """The Session tab's text for one session, as (heading, text) rows."""
    rows = [("Session", info.folder or "none"),
            ("Started", info.started or "unknown"),
            ("Last file change", info.last_change or "unknown")]
    if info.has_actions:
        rows.append(("Action log", f"{info.rows} rows" + (f", last at {info.last_seconds:.0f} s into the session"
                                                          if info.last_seconds is not None else "")))
    rows.append(("How it ended", (info.end_text + (f" ({info.end_note})" if info.end_note else ""))
                 if info.end_text else "not recorded"))
    t = info.timing
    if t:
        line = []
        if "ticks" in t:
            line.append(f"{t['ticks']} loop ticks")
        if "mean" in t:
            line.append(f"mean interval {t['mean']:.3f} s")
        if t.get("longest"):
            line.append("longest " + ", ".join(f"{a:.2f} s at {b} s" for a, b in t["longest"][:3]))
        rows.append(("Loop timing", "; ".join(line) or info.timing_raw))
    if info.gaps:
        rows.append(("Observation gaps", f"{len(info.gaps)} recorded; measured values only, no cause determined"))
    for statement in info.retention:
        rows.append(("Trace retention", statement))
    return rows
