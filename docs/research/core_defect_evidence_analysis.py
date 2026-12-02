"""Reproduces the aggregate numbers in docs/research/core_defect_original_evidence_findings.md from the owner's original
RC2 session folders (BUG-003, BUG-004, BUG-005). Offline and read-only: it opens `actions.csv` and `samples.csv` only,
writes nothing, and prints counts, times and screen labels. The session folders are private and are not in the repository.

Usage:  python docs/research/core_defect_evidence_analysis.py <folder holding the seven wave_session_* folders>
"""
import collections
import csv
import sys
from pathlib import Path

OVERNIGHT = "wave_session_20261129_021445_245"      # BUG-005: match 22 closeout timeout
STAGE_4B = "wave_session_20261129_004834_344"       # BUG-003: pre-pause tap unresolved
THIRD_RC2 = "wave_session_20261129_013446_374"      # BUG-004: storage routine and warning stop
CANCEL_EXPECTED = {"cooldown", "ready"}             # bloodhunt/wave_runtime.py: cancel in preparation


def load(root, name, file):
    with open(Path(root) / name / file, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def runs(rows, keys):
    out = []
    for r in rows:
        key = tuple(r[k] for k in keys)
        t = float(r["seconds"])
        if out and out[-1][0] == key:
            out[-1][2], out[-1][3] = t, out[-1][3] + 1
        else:
            out.append([key, t, t, 1])
    return out


def section(title):
    print("\n" + "=" * 8, title)


def inventory(root):
    section("inventory (every session folder)")
    for folder in sorted(p.name for p in Path(root).iterdir() if p.is_dir() and p.name.startswith("wave_session_")):
        a = load(root, folder, "actions.csv")
        s = load(root, folder, "samples.csv")
        end = [r for r in a if r["status"] == "terminated"]
        print(folder, "actions", len(a), "samples", len(s), "|", end[-1]["seconds"] if end else None,
              end[-1]["details"][:70] if end else None)


def overnight(root):
    a = load(root, OVERNIGHT, "actions.csv")
    s = load(root, OVERNIGHT, "samples.csv")
    section("BUG-005: closeout of every match in the overnight session")
    by = collections.defaultdict(list)
    for r in a:
        by[int(r["match"])].append(r)
    print("match | armed to input_disabled | victory_seen after | match_complete after | closeout screens")
    for m in sorted(by):
        g = lambda st: [float(r["seconds"]) for r in by[m] if r["status"] == st]
        arm, dis, vs, mc = g("armed"), g("input_disabled"), g("victory_seen"), g("match_complete")
        screens = []
        for r in by[m]:
            if r["status"] == "closeout":
                label = r["details"].split(";")[0]
                if not screens or screens[-1] != label:
                    screens.append(label)
        print(m, round(dis[0] - arm[0], 1) if dis and arm else None, round(vs[0] - dis[0], 1) if vs and dis else None,
              round(mc[0] - dis[0], 1) if mc and dis else None, ">".join(screens))
    earlier = [r for r in s if int(r["match"]) <= 21]
    last = [r for r in s if int(r["match"]) == 22]
    post = [r for r in earlier if r["raw_screen"] in ("results", "progression", "final_summary")]
    acquired = [r for r in earlier if "acquired" in r["markers"]]
    section("BUG-005: marker statistics, matches 1-21 against match 22")
    print("samples", len(earlier), "vs", len(last))
    print("results/progression/final_summary samples with victory_header:", sum("victory_header" in r["markers"] for r in post), "of", len(post))
    print("acquired-marker samples with victory_header:", sum("victory_header" in r["markers"] for r in acquired), "of", len(acquired))
    print("reasons, matches 1-21:", dict(collections.Counter(r["reason"] for r in earlier)))
    print("reasons, match 22:", dict(collections.Counter(r["reason"] for r in last)))
    for m in (1, 21):
        n = sum(1 for r in earlier if int(r["match"]) == m and r["raw_phase"] == "match_ending")
        print("match_ending samples, match", m, ":", n)
    longest = {}
    for m in range(1, 23):
        best = cur = 0
        for r in s:
            if int(r["match"]) != m:
                continue
            cur = cur + 1 if r["raw_phase"] == "combat" else 0
            best = max(best, cur)
        longest[m] = best * 0.5
    print("longest continuous combat (s):", longest)
    section("BUG-005: match 22 from the last Rune action to the stop (runs of identical observations)")
    for key, t0, t1, n in runs([r for r in last if float(r["seconds"]) >= 5680],
                               ("raw_phase", "raw_rune", "raw_screen", "markers", "reason")):
        print(f"{t0:8.1f}-{t1:8.1f} n={n:4d} {key}")
    print("match 22 actions after the last Rune action:",
          [(r["seconds"], r["status"], r["details"][:60]) for r in a if r["match"] == "22" and r["status"] not in ("nav_evidence",)][-8:])
    print("SPACE presses in a normal closeout (first match):",
          [(r["seconds"], r["details"][:45]) for r in a if r["match"] == "1" and r["intent"] == "space"])


def stage_4b(root):
    a = load(root, STAGE_4B, "actions.csv")
    s = load(root, STAGE_4B, "samples.csv")
    section("BUG-003: stage-4B session, actions")
    for r in a:
        print(r["seconds"], r["intent"], r["status"], r["details"][:80])
    section("BUG-003: stage-4B samples from 70 s to 109 s")
    window = [r for r in s if 70 <= float(r["seconds"]) <= 109]
    for key, t0, t1, n in runs(window, ("raw_phase", "raw_rune", "screen", "visible_rune", "reason")):
        print(f"{t0:8.3f}-{t1:8.3f} n={n:3d} {key}")
    times = [float(r["seconds"]) for r in window]
    print("largest gap between samples:", max(round(b - x, 2) for x, b in zip(times, times[1:])))
    after = [r for r in s if 107.37 <= float(r["seconds"]) <= 108.45]
    phases = {(r["screen"], r["visible_rune"]) for r in after}
    print("resumed observations (screen, Rune):", phases, "| expected for the cancel:", sorted(CANCEL_EXPECTED), "in preparation")
    print("Rune condition met:", all(v in CANCEL_EXPECTED for _, v in phases), "| phase condition met:", all(sc == "preparation" for sc, _ in phases))


def third(root):
    a = load(root, THIRD_RC2, "actions.csv")
    s = load(root, THIRD_RC2, "samples.csv")
    section("BUG-004: third RC2 session")
    rune = [r for r in a if r["intent"] in ("activate", "cancel", "long_wave_activate")]
    print("Rune attempts:", sum(r["status"] == "attempt" for r in rune), "acknowledged:", sum(r["status"] == "acknowledged" for r in rune),
          "unacknowledged:", sum(r["status"] == "unacknowledged" for r in rune))
    for r in a:
        if float(r["seconds"]) >= 299 or r["intent"] in ("storage_full", "replay", "space"):
            print(r["seconds"], r["intent"], r["status"], r["details"][:90])
    window = [r for r in s if float(r["seconds"]) >= 303]
    for key, t0, t1, n in runs(window, ("raw_phase", "raw_screen", "markers", "reason")):
        print(f"{t0:8.3f}-{t1:8.3f} n={n:3d} {key}")
    times = [float(r["seconds"]) for r in s if float(r["seconds"]) >= 300]
    print("sample gaps over 1 s after 300 s:", [(round(b - x, 2), x) for x, b in zip(times, times[1:]) if b - x > 1.0])


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    root = argv[1]
    inventory(root)
    overnight(root)
    stage_4b(root)
    third(root)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
