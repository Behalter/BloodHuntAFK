"""BUG-001: post-match timing in session logs: when the latch-eligible screens appeared, when SPACE was pressed,
and when (if ever) the reward was latched. Private data not included.

  python -I docs/research/chrono_session_timing.py <session folder> [<session folder> ...]

Eligible = the screens that feed the reward latch (progression or results, victory_header marker, phase not
preparation or combat). SPACE and chrono rows come from actions.csv.
"""
import csv
import sys
from pathlib import Path

for folder in map(Path, sys.argv[1:]):
    samples = list(csv.DictReader((folder / "samples.csv").open(newline="", encoding="utf-8")))
    actions = list(csv.DictReader((folder / "actions.csv").open(newline="", encoding="utf-8")))
    for r in samples + actions:
        r["t"] = float(r["seconds"])
    eligible = [r["t"] for r in samples if r["screen"] in ("progression", "results")
                and "victory_header" in r["markers"].split(";") and r["raw_phase"] not in ("preparation", "combat")]
    print(f"\n== {folder.name}: {len(samples)} samples, {len(eligible)} latch-eligible")
    flows, current = [], []
    for t in eligible:
        if current and t - current[-1] > 2.0:
            flows.append(current)
            current = []
        current.append(t)
    if current:
        flows.append(current)
    for flow in flows:
        spaces = [r["t"] for r in actions if r["intent"] == "space" and r["status"] == "attempt"
                  and flow[0] - 0.5 <= r["t"] <= flow[-1] + 4]
        chrono = [(r["t"], r["status"]) for r in actions if r["intent"] == "chrono"
                  and flow[0] - 0.5 <= r["t"] <= flow[-1] + 6]
        print(f"  eligible window {flow[0]:.1f}-{flow[-1]:.1f} s ({flow[-1] - flow[0] + 0.5:.1f} s, {len(flow)} samples)"
              f" | SPACE at {[round(s, 3) for s in spaces]} ({[round(s - flow[0], 2) for s in spaces]} s after the window opened)"
              f" | chrono {chrono or 'none'}")
