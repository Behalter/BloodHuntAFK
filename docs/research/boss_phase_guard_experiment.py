"""BUG-002: guarded boss-phase cue evaluation (offline). Reproduces every number in
docs/research/boss_phase_guard.md from the two private recordings and their timeline CSVs.

  python -I docs/research/boss_phase_guard_experiment.py . <K video> <C video> <K timeline.csv> <C timeline.csv>

K = Kingpin boss clip (with stuns). C = comparison clip (normal wave, Capwolf boss, no stun). Templates
(Phase word, boss panel) are built from one clip and evaluated on the other. Preparation and ending
banners are actively faded in the real frames to test weak or missing banner evidence.
"""
import csv
import sys
import time
from pathlib import Path

import cv2
import numpy as np

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from scripts import boss_phase_candidate as bp                        # noqa: E402
from scripts import boss_phase_guard as bg                            # noqa: E402
from scripts.analyze_video import (detect, INCOMING_SEARCH, MATCH_ENDING_SEARCH,   # noqa: E402
                                   rune_detail, sampled_frames)
from scripts.detector_trace import replay_phase                       # noqa: E402
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle       # noqa: E402

VIDEO = {"K": Path(sys.argv[2]), "C": Path(sys.argv[3])}
ROWS = {"K": list(csv.DictReader(open(sys.argv[4], encoding="utf-8"))),
        "C": list(csv.DictReader(open(sys.argv[5], encoding="utf-8")))}
SEG = {"K": [(0.0, 12.75, "PREP"), (13.25, 53.25, "BOSS"), (54.0, 63.75, "ENDING"), (64.0, 1e9, "POST")],
       "C": [(0.0, 9.25, "NORMAL"), (10.0, 24.75, "PREP"), (25.5, 30.75, "BOSS"),
             (31.0, 40.75, "ENDING"), (41.0, 1e9, "POST")]}
TEMPLATE_TIMES = {"K": [5.0, 14.0, 26.5, 30.0, 40.0], "C": [2.0, 8.0, 12.0, 21.0, 26.0]}
FADES = (1.0, 0.5, 0.25, 0.0)          # 1.0 = untouched banner, 0.0 = banner text removed
wave, _post, _hero = load_bundle(root / BUNDLE_RELATIVE)


def truth(clip, t):
    for lo, hi, label in SEG[clip]:
        if lo <= t <= hi:
            return label
    return None


def fade(frame, rect, alpha):
    x0, y0, x1, y1 = rect
    out = frame.copy()
    region = out[y0:y1, x0:x1]
    out[y0:y1, x0:x1] = cv2.addWeighted(region, alpha, cv2.GaussianBlur(region, (0, 0), 14), 1 - alpha, 0)
    return out


T, REGION, BAND, FADED, PROBE = {}, {}, {}, {}, {}
for tag in "KC":
    ts, regs, bands, faded, probes = [], [], [], {}, []
    for idx, (t, frame) in enumerate(sampled_frames(VIDEO[tag], 2.0)):
        ts.append(t)
        regs.append(bp._region(frame).copy())
        bands.append(bg.band(frame).copy())
        probes.append(rune_detail(frame, wave.f_glyph)[0].value)
        lab = truth(tag, t)
        if lab in ("PREP", "ENDING"):
            rect = INCOMING_SEARCH if lab == "PREP" else MATCH_ENDING_SEARCH
            for a in FADES:
                d = detect(fade(frame, rect, a) if a < 1 else frame, wave)
                faded[(idx, a)] = (d.phase.value, d.incoming_score if lab == "PREP" else d.ending_score)
    T[tag], REGION[tag], BAND[tag], FADED[tag], PROBE[tag] = np.array(ts), regs, bands, faded, probes
    assert len(ts) == len(ROWS[tag]), "timeline CSV does not match the video"


def baseline(r):
    return replay_phase(float(r["incoming"]), float(r["combat"]), float(r["header"]), float(r["boss_obj"]),
                        int(r["bar"]), float(r["ending"]), float(r["victory"]), r["probe"] != "unknown")


def klass(clip, i, lab):
    if lab != "BOSS":
        return lab
    if clip == "K":
        return "BOSS Kingpin stunned" if ROWS["K"][i]["ab_state"] == "blocked" else "BOSS Kingpin clear"
    return "BOSS Capwolf"


def near(ts, times):
    return [int(np.argmin(abs(ts - t))) for t in times]


VARIANTS = ("baseline", "text only", "guard: existing bar", "guard: panel", "guard: ring", "guard: panel+ring",
            "guard: panel or ring", "PRODUCTION rule")


def decide(variant, base, cue, panel, ring, bar, known, quiet=True):
    if variant == "baseline":
        return base
    if variant == "PRODUCTION rule":        # panel AND ring, and the post-match classifier sees nothing
        return bg.apply_guarded(base, cue, known, panel, ring, "both") if quiet else base
    if variant == "text only":
        return bp.apply_candidate(base, cue, known)
    if variant == "guard: existing bar":     # the existing orange-bar evidence, for comparison
        return "combat" if (base == "unknown" and known and cue >= bp.THRESHOLD and bar >= 180) else base
    mode = {"guard: panel": "panel", "guard: ring": "ring", "guard: panel+ring": "both",
            "guard: panel or ring": "either"}[variant]
    return bg.apply_guarded(base, cue, known, panel, ring, mode)


for tclip, eclip in (("C", "K"), ("K", "C")):
    text_t = bp.build_template_from_regions([REGION[tclip][i] for i in near(T[tclip], TEMPLATE_TIMES[tclip])])
    boss_idx = [i for i in range(len(T[tclip])) if truth(tclip, T[tclip][i]) == "BOSS"]
    panel_t = bg.build_panel_template([BAND[tclip][i] for i in boss_idx[::max(1, len(boss_idx) // 8)][:8]])
    rows = ROWS[eclip]
    cue = [bp.score_region(REGION[eclip][i], text_t) for i in range(len(rows))]
    panel = [bg.panel_score(BAND[eclip][i], panel_t) for i in range(len(rows))]
    ring = [bg.ring_score(BAND[eclip][i]) for i in range(len(rows))]
    base = [baseline(r) for r in rows]
    known = [r["probe"] != "unknown" for r in rows]
    bar = [float(r["bar"]) for r in rows]
    print(f"\n=== templates from {tclip}, evaluated on {eclip} (INDEPENDENT) ===")
    cells = {}
    for i in range(len(rows)):
        lab = truth(eclip, T[eclip][i])
        if lab is None:
            continue
        k = klass(eclip, i, lab)
        for v in VARIANTS:
            quiet = rows[i]["screen"] == "unknown" and not rows[i]["markers"]
            out = decide(v, base[i], cue[i], panel[i], ring[i], bar[i], known[i], quiet)
            c = cells.setdefault((k, v), [0, 0])
            c[0] += 1
            c[1] += out == "combat"
    classes = sorted({k for k, _ in cells})
    print("%-22s %4s | %s" % ("class", "n", " | ".join(f"{v[:16]:<16}" for v in VARIANTS)))
    for k in classes:
        n = cells[(k, VARIANTS[0])][0]
        print("%-22s %4d | %s" % (k, n, " | ".join(
            f"{cells[(k, v)][1]:>3} ({100 * cells[(k, v)][1] / n:3.0f}%)".ljust(16) for v in VARIANTS)))
    print("guard scores by class (min / median / max):  panel template | ring contrast")
    for k in classes:
        idx = [i for i in range(len(rows)) if (truth(eclip, T[eclip][i]) is not None
                                               and klass(eclip, i, truth(eclip, T[eclip][i])) == k)]
        p, r_ = np.array([panel[i] for i in idx]), np.array([ring[i] for i in idx])
        print(f"   {k:<22} {p.min():6.2f} / {np.median(p):5.2f} / {p.max():5.2f}   |  {r_.min():7.1f} / {np.median(r_):6.1f} / {r_.max():6.1f}")

    # --- weak or missing banner: fade the real banner and re-run detect() ---
    print("preparation/ending with the banner faded (real frames, real detect()): frames labelled combat")
    for a in FADES:
        for lab in ("PREP", "ENDING"):
            idx = [i for i in range(len(rows)) if truth(eclip, T[eclip][i]) == lab]
            if not idx:
                continue
            counts = {v: 0 for v in ("baseline", "text only", "guard: panel", "guard: ring", "guard: panel+ring")}
            inc = []
            for i in idx:
                ph, score = FADED[eclip][(i, a)]
                inc.append(score)
                for v in counts:
                    if v == "baseline":
                        out = ph
                    elif v == "text only":
                        out = bp.apply_candidate(ph, cue[i], known[i])
                    else:
                        mode = {"guard: panel": "panel", "guard: ring": "ring", "guard: panel+ring": "both"}[v]
                        out = bg.apply_guarded(ph, cue[i], known[i], panel[i], ring[i], mode)
                    counts[v] += out == "combat"
            print(f"   {lab:<6} fade {a:4.2f} (banner score min {min(inc):.2f}): n={len(idx):<3} " +
                  "  ".join(f"{v}={c}" for v, c in counts.items()))

    # --- transitions and the effect of the guard ---
    print("boundary (excluded) samples:")
    for i in range(len(rows)):
        t = T[eclip][i]
        if truth(eclip, t) is None and t < 60:
            print(f"   t={t:5.1f} baseline {base[i]:<12} text-only {bp.apply_candidate(base[i], cue[i], known[i]):<9} "
                  f"guarded {bg.apply_guarded(base[i], cue[i], known[i], panel[i], ring[i]):<9} panel {panel[i]:.2f} "
                  f"ring {ring[i]:6.1f}")
    lost = [(T[eclip][i], klass(eclip, i, "BOSS")) for i in range(len(rows))
            if truth(eclip, T[eclip][i]) == "BOSS"
            and bp.apply_candidate(base[i], cue[i], known[i]) == "combat"
            and bg.apply_guarded(base[i], cue[i], known[i], panel[i], ring[i]) != "combat"]
    print("boss frames text-only recognises but the panel guard rejects (new failures):",
          [f"{t:.1f}s" for t, _ in lost] or "none")
    n_changed = sum(1 for i in range(len(rows)) if truth(eclip, T[eclip][i]) not in (None, "BOSS", "NORMAL")
                    and bg.apply_guarded(base[i], cue[i], known[i], panel[i], ring[i]) != base[i])
    print("frames outside combat whose phase the guarded candidate changed:", n_changed)
    if eclip == "K":
        win = [i for i in range(len(rows)) if 13.25 <= T[eclip][i] <= 53.25]
        rec = lambda f: sum(f(i) in ("combat", "preparation") for i in win)
        print(f"boss window recognised: baseline {rec(lambda i: base[i])}/{len(win)}, text-only "
              f"{rec(lambda i: bp.apply_candidate(base[i], cue[i], known[i]))}/{len(win)}, guarded "
              f"{rec(lambda i: bg.apply_guarded(base[i], cue[i], known[i], panel[i], ring[i]))}/{len(win)}")

# --- cost ---
text_t = bp.build_template_from_regions([REGION["C"][i] for i in near(T["C"], TEMPLATE_TIMES["C"])])
boss_idx = [i for i in range(len(T["C"])) if truth("C", T["C"][i]) == "BOSS"]
panel_t = bg.build_panel_template([BAND["C"][i] for i in boss_idx[::max(1, len(boss_idx) // 8)][:8]])
region, band_img = REGION["K"][60], BAND["K"][60]
frame = np.zeros((1080, 1920, 3), np.uint8)
for label, fn in (("Phase cue", lambda: bp.score_region(region, text_t)),
                  ("panel template", lambda: bg.panel_score(band_img, panel_t)),
                  ("portrait ring", lambda: bg.ring_score(band_img)),
                  ("existing detect()", lambda: detect(frame, wave))):
    n = 600
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    print(f"cost {label:<18} {(time.perf_counter() - t0) / n * 1e3:.3f} ms/frame")
