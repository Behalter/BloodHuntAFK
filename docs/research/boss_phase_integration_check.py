"""BUG-002: run the PRODUCTION orchestrator (scripts/boss_phase_runtime.BossPhaseCue with the embedded
templates) on every sample of the two private recordings, and time it. Offline.

  python -I docs/research/boss_phase_integration_check.py . <K video> <C video> <K timeline.csv> <C timeline.csv>

The embedded templates were built from these same two clips, so the recognition counts here are
BIASED and are an integration sanity check only (does the real class, on real 1920x1080 frames, agree
with the experiment?). The independent accuracy figures are in boss_phase_guard_experiment.py.
"""
import csv
import statistics
import sys
import time
from pathlib import Path

import numpy as np

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from bloodhunt.wave_state import Phase, Rune                              # noqa: E402
from scripts.analyze_video import Detection, detect, rune_detail, sampled_frames   # noqa: E402
from scripts.boss_phase_runtime import BossPhaseCue                         # noqa: E402
from scripts.post_match_detector import ScreenObservation                   # noqa: E402
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle             # noqa: E402

VIDEO = {"K": Path(sys.argv[2]), "C": Path(sys.argv[3])}
ROWS = {"K": list(csv.DictReader(open(sys.argv[4], encoding="utf-8"))),
        "C": list(csv.DictReader(open(sys.argv[5], encoding="utf-8")))}
SEG = {"K": [(0.0, 12.75, "PREP"), (13.25, 53.25, "BOSS"), (54.0, 63.75, "ENDING"), (64.0, 1e9, "POST")],
       "C": [(0.0, 9.25, "NORMAL"), (10.0, 24.75, "PREP"), (25.5, 30.75, "BOSS"),
             (31.0, 40.75, "ENDING"), (41.0, 1e9, "POST")]}
wave, post, _ = load_bundle(root / BUNDLE_RELATIVE)
cue = BossPhaseCue()


def truth(clip, t):
    for lo, hi, label in SEG[clip]:
        if lo <= t <= hi:
            return label
    return None


counts, samples = {}, {}
for clip in "KC":
    for i, (t, frame) in enumerate(sampled_frames(VIDEO[clip], 2.0)):
        r = ROWS[clip][i]
        lab = truth(clip, t)
        d = Detection(Phase(r["phase"]), Rune.UNKNOWN, 0, 0, 0)
        screen = ScreenObservation(r["screen"], tuple(x for x in r["markers"].split(";") if x))
        out, info = cue.apply(d, screen, frame, wave.f_glyph)
        if lab is not None:
            c = counts.setdefault((clip, lab), [0, 0, 0])
            c[0] += 1
            c[1] += out.phase is Phase.COMBAT and d.phase is Phase.UNKNOWN
            c[2] += out.phase is not d.phase and lab not in ("BOSS", "NORMAL")
        samples.setdefault(clip, {})[i] = (frame, d, screen)

print("production orchestrator on real frames (templates built from these clips: BIASED, integration check only)")
for (clip, lab), (n, up, bad) in sorted(counts.items()):
    print(f"  clip {clip} {lab:<7} n={n:<4} upgraded unknown->combat: {up:<3} phase changed outside combat: {bad}")

# ---- timing of each path through the orchestrator ----
frame, d, screen = samples["K"][60]                      # a real boss frame
unknown = Detection(Phase.UNKNOWN, Rune.UNKNOWN, 0, 0, 0)
known = Detection(Phase.COMBAT, Rune.READY, 0, 0, 0)
blank = np.zeros((1080, 1920, 3), np.uint8)
quiet = ScreenObservation("unknown", ())
paths = (("baseline phase already known (returns at once)", known, quiet, frame),
         ("post-match screen present (returns at once)", unknown, ScreenObservation("results", ()), frame),
         ("unknown phase, no F icon (rune probe only)", unknown, quiet, blank),
         ("unknown phase, HUD up, Phase cue fails", unknown, quiet, samples["K"][110][0]),
         ("unknown phase, real boss frame (cue + panel + ring)", unknown, quiet, frame))
print("\ncost per frame through BossPhaseCue.apply (development machine; varies with load)")
for label, det, scr, img in paths:
    runs = []
    for _ in range(3):
        n, t0 = 300, time.perf_counter()
        for _ in range(n):
            cue.apply(det, scr, img, wave.f_glyph)
        runs.append((time.perf_counter() - t0) / n * 1e3)
    print(f"  {label:<55} {statistics.median(runs):7.3f} ms (min {min(runs):.3f}, max {max(runs):.3f})")
runs = []
for _ in range(3):
    t0 = time.perf_counter()
    for _ in range(300):
        detect(frame, wave)
    runs.append((time.perf_counter() - t0) / 300 * 1e3)
print(f"  {'existing detect() for scale':<55} {statistics.median(runs):7.3f} ms")
