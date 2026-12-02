"""BUG-002: boss-phase recognition in the private session files, per match. Offline, read-only: it opens `samples.csv` and
`actions.csv` only, writes nothing, and prints counts and run lengths (no timestamps, images or identifiers).

    python docs/research/bug002_boss_window_evidence.py <session folder> [<session folder> ...]

The boss window of a match is the stretch after the fifth preparation phase and before the match-ending banner (or the end of the
file when the match never ended). For each window it prints the number of 0.5 s samples, the share the standard detector left
`unknown`, and the longest run of identical recognized gameplay observations (phase and Rune). The stun-recovery gate needs three in
a row, so a longest run under 3 means the gate could not have passed. The ability (stun) reading is not in these files.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path


def load(folder, name):
    with open(Path(folder) / name, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def windows(folder):
    by = defaultdict(list)
    for row in load(folder, "samples.csv"):
        by[int(row["match"])].append(row)
    stuns = defaultdict(int)
    for row in load(folder, "actions.csv"):
        if row["status"] == "stun_detected":
            stuns[int(row["match"])] += 1
    out = []
    for match, rows in sorted(by.items()):
        preps, current = [], None
        for r in rows:
            t = float(r["seconds"])
            if r["raw_phase"] == "preparation":
                if current and t - current[1] <= 3.1:
                    current[1] = t
                else:
                    current = [t, t]
                    preps.append(current)
        if len(preps) < 5:
            out.append((match, None, stuns[match]))
            continue
        start = preps[4][1]
        ending = [float(r["seconds"]) for r in rows if r["raw_phase"] == "match_ending"]
        stop = ending[0] if ending else float(rows[-1]["seconds"])
        window = [r for r in rows if start < float(r["seconds"]) < stop]
        if not window:
            out.append((match, (0, 0.0, 0, bool(ending)), stuns[match]))
            continue
        unknown = sum(1 for r in window if r["raw_phase"] == "unknown")
        best = run = 0
        previous = None
        for r in window:
            key = (r["raw_phase"], r["raw_rune"])
            if r["raw_phase"] in ("combat", "preparation") and r["raw_rune"] != "unknown":
                run = run + 1 if key == previous else 1
                previous = key
            else:
                run, previous = 0, None
            best = max(best, run)
        out.append((match, (len(window), round(unknown / len(window), 2), best, bool(ending)), stuns[match]))
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    for folder in argv[1:]:
        rows = windows(folder)
        complete = [(m, w, s) for m, w, s in rows if w is not None and w[0] > 0]
        print("==", Path(folder).name, "| matches with a boss window:", len(complete), "| stuns logged:", sum(s for *_, s in rows))
        for match, w, stun in complete:
            print(f"  match {match:2d}: samples {w[0]:3d}  unknown {w[1]:.2f}  longest identical recognized run {w[2]:2d}  "
                  f"ended {'yes' if w[3] else 'no '}  stuns {stun}")
        long = [w for _, w, _ in complete if w[0] >= 12]
        print(f"  windows of 12 or more samples: {len(long)}; of those, a run of 3 or more: {sum(1 for w in long if w[2] >= 3)}")
        print(f"  windows with a run of 3 or more at all: {sum(1 for _, w, _ in complete if w[2] >= 3)} of {len(complete)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
