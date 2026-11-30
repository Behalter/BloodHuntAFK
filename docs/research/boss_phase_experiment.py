"""BUG-002 boss-phase recognition experiment: baseline vs the "Phase"-word cue, offline only.

Recordings are private and are NOT in this repository. Usage (from the repository root):
  python -I docs/research/bug002_video_timeline.py . <K video> <K timeline.csv>
  python -I docs/research/bug002_video_timeline.py . <C video> <C timeline.csv>
  python -I docs/research/boss_phase_experiment.py . <K video> <C video> <K timeline.csv> <C timeline.csv>

K = the Kingpin boss recording (with stuns). C = the comparison recording (a normal wave, then a
Capwolf boss with no stun). Templates are always built from ONE clip and evaluated on the OTHER,
so no number below is from a template calibrated on its own test frames. Limitations are in
docs/research/boss_phase_experiment.md.
"""
import csv
import sys
import time
from pathlib import Path

import numpy as np

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from scripts import boss_phase_candidate as bp                      # noqa: E402
from scripts.analyze_video import sampled_frames                     # noqa: E402
from scripts.detector_trace import replay_phase                      # noqa: E402

VIDEO = {"K": Path(sys.argv[2]), "C": Path(sys.argv[3])}
ROWS = {"K": list(csv.DictReader(open(sys.argv[4], encoding="utf-8"))),
        "C": list(csv.DictReader(open(sys.argv[5], encoding="utf-8")))}

# Ground truth by clip time, from visual inspection plus the unambiguous banners (documented in the
# findings). Samples within a boundary gap are excluded from the scores and listed separately.
SEG = {"K": [(0.0, 12.75, "PREP"), (13.25, 53.25, "COMBAT"), (54.0, 63.75, "ENDING"), (64.0, 1e9, "POST")],
       "C": [(0.0, 9.25, "COMBAT"), (10.0, 24.75, "PREP"), (25.5, 30.75, "COMBAT"),
             (31.0, 40.75, "ENDING"), (41.0, 1e9, "POST")]}
TEMPLATE_TIMES = {"K": [5.0, 14.0, 26.5, 30.0, 40.0], "C": [2.0, 8.0, 12.0, 21.0, 26.0]}

T, REGION = {}, {}
for tag in "KC":
    ts, regs = [], []
    for t, frame in sampled_frames(VIDEO[tag], 2.0):
        ts.append(t)
        regs.append(bp._region(frame).copy())
    T[tag], REGION[tag] = np.array(ts), regs
    assert len(ts) == len(ROWS[tag]), "timeline CSV does not match the video"


def truth(clip, t):
    for lo, hi, label in SEG[clip]:
        if lo <= t <= hi:
            return label
    return None


def baseline(r):
    return replay_phase(float(r["incoming"]), float(r["combat"]), float(r["header"]), float(r["boss_obj"]),
                        int(r["bar"]), float(r["ending"]), float(r["victory"]), r["probe"] != "unknown")


def subtype(clip, i, label):
    if label != "COMBAT":
        return label
    if clip == "K":
        return "COMBAT_boss_stunned" if ROWS["K"][i]["ab_state"] == "blocked" else "COMBAT_boss_clear"
    return "COMBAT_normal" if T["C"][i] < 10 else "COMBAT_boss_clear"


def gate(clip, outputs, lo, hi):
    best = run = hits = 0
    prev = None
    for i, r in enumerate(ROWS[clip]):
        if not lo <= T[clip][i] <= hi:
            continue
        ok = outputs[i] in ("preparation", "combat") and r["probe"] != "unknown" and r["ab_state"] == "clear"
        key = (outputs[i], r["probe"])
        run = (run + 1 if key == prev else 1) if ok else 0
        prev = key if ok else None
        best = max(best, run)
        hits += run == 3
    return best, hits


for tclip, eclip in (("C", "K"), ("K", "C")):
    idx = [int(np.argmin(abs(T[tclip] - t))) for t in TEMPLATE_TIMES[tclip]]
    templates = bp.build_template_from_regions([REGION[tclip][i] for i in idx])
    rows = ROWS[eclip]
    cue = np.array([bp.score_region(REGION[eclip][i], templates) for i in range(len(rows))])
    base = [baseline(r) for r in rows]
    cand = [bp.apply_candidate(base[i], cue[i], rows[i]["probe"] != "unknown") for i in range(len(rows))]
    print(f"\n=== template from {tclip}, evaluated on {eclip} (INDEPENDENT) ===")
    cells = {}
    for i in range(len(rows)):
        lab = truth(eclip, T[eclip][i])
        if lab is None:
            continue
        st = subtype(eclip, i, lab)
        for name, out in (("baseline", base[i]), ("candidate", cand[i])):
            c = cells.setdefault((name, st), [0, 0])
            c[0] += 1
            c[1] += out == "combat"
    for st in sorted({s for _, s in cells}):
        b, c = cells[("baseline", st)], cells[("candidate", st)]
        print(f"  {st:<22} n={b[0]:<4} baseline combat {b[1]:>3} ({100 * b[1] / b[0]:3.0f}%) | "
              f"candidate combat {c[1]:>3} ({100 * c[1] / c[0]:3.0f}%)")
    outside = [i for i in range(len(rows)) if truth(eclip, T[eclip][i]) not in (None, "COMBAT")]
    print(f"  frames outside true combat: {len(outside)} | phase changed by candidate: "
          f"{sum(cand[i] != base[i] for i in outside)} | false 'combat': {sum(cand[i] == 'combat' for i in outside)}")
    prep = [float(rows[i]['incoming']) for i in outside if truth(eclip, T[eclip][i]) == 'PREP']
    ending = [float(rows[i]['ending']) for i in outside if truth(eclip, T[eclip][i]) == 'ENDING']
    nonhud = [cue[i] for i in outside if truth(eclip, T[eclip][i]) == 'POST']
    hud = [cue[i] for i in range(len(rows)) if truth(eclip, T[eclip][i]) in ('COMBAT', 'PREP', 'ENDING')]
    print(f"  precedence margins: min incoming in PREP {min(prep):.3f} (needs .78); min ending in ENDING {min(ending):.3f} (needs .90)")
    print(f"  cue: non-HUD max {max(nonhud):.3f} | HUD-present min {min(hud):.3f} | threshold {bp.THRESHOLD}")
    if eclip == "K":
        win = [i for i in range(len(rows)) if 13.25 <= T[eclip][i] <= 53.25]
        rec = lambda out: sum(out[i] in ("combat", "preparation") for i in win)
        print(f"  boss window: phase recognised baseline {rec(base)}/{len(win)}, candidate {rec(cand)}/{len(win)}")
        print(f"  recovery-gate analogue (longest run, satisfactions): baseline {gate('K', base, 13.25, 53.25)}, "
              f"candidate {gate('K', cand, 13.25, 53.25)}")

regions = REGION["K"][60]
templates = bp.build_template_from_regions([REGION["C"][i] for i in
                                            [int(np.argmin(abs(T["C"] - t))) for t in TEMPLATE_TIMES["C"]]])
t0 = time.perf_counter()
for _ in range(1500):
    bp.score_region(regions, templates)
print(f"\ncue cost: {(time.perf_counter() - t0) / 1500 * 1e3:.3f} ms/frame")
