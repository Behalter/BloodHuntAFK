"""Feature #7 Phase B: what are the frames the startup classifier calls `unknown`?

Read-only; recordings are private and not in the repository; prints numbers only (optionally frame times, so the
owner can look at them).

  python -I docs/research/startup_unknown_characterization.py <repo root> <video> [<video> ...] [--times]

Each `unknown` sample (2 Hz) gets the FIRST matching cheap cue, in this order:
  black          mean grey level below 12 (a loading or transition frame)
  match_overlay  the match_found marker scores 0.30-0.85 (the MATCH FOUND! banner mid-animation or over a lobby)
  lobby_partial  at least two of the four Chrono lobby templates score 0.60 or more (a lobby the full test rejects)
  boss_guard     the guarded boss-phase path (default OFF in the runtime) would upgrade the frame to combat
  hud            the ability bar label scores 0.50 or more (an in-match HUD the phase detector did not accept)
  other          none of the above
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

repo = Path(sys.argv[1])
sys.path.insert(0, str(repo))
import cv2
import numpy as np
from scripts.analyze_video import detect, sampled_frames
from scripts.chrono_detector import ChronoDetector, normalize as chrono_normalize
from scripts.lifecycle_timeline import combine
from scripts.startup_classifier import classify_frame
from scripts.stun_recovery import AbilityDetector
from scripts.boss_phase_runtime import BossPhaseCue
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle

args = [a for a in sys.argv[2:] if not a.startswith("--")]
show_times = "--times" in sys.argv
wave, post, _ = load_bundle(repo / BUNDLE_RELATIVE)
chrono = ChronoDetector.load(repo / "profiles" / "16x9" / "chrono_templates.npz")
ability = AbilityDetector()
boss = BossPhaseCue()
LOBBY = ("lobby_event", "blood_hunt", "nightmare", "start")


def cue(frame, p_scores, d, p):
    if float(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean()) < 12:
        return "black"
    if .30 <= p_scores["match_found"] < .85:
        return "match_overlay"
    image = chrono_normalize(frame)
    from scripts.chrono_detector import REFERENCES, find
    hits = 0
    for name in LOBBY:
        _, (x, y, x2, y2), kind = REFERENCES[name]
        score, _ = find(image, chrono.templates[name], (x - 4, y - 4, x2 + 4, y2 + 4), kind)
        hits += score >= .60
    if hits >= 2:
        return "lobby_partial"
    info = boss.apply(d, p, frame, getattr(wave, "f_glyph", None))[1]
    if info and info["applied"]:
        return "boss_guard"
    if ability.classify(frame).label >= .50:
        return "hud"
    return "other"


for video in map(Path, args):
    cues, runs, times = Counter(), defaultdict(list), defaultdict(list)
    total = unknown = 0
    previous, run_start, last_t = None, None, None
    for t, frame in sampled_frames(video, 2.0):
        total += 1
        d = detect(frame, wave)
        p = post.classify(frame)
        row = combine(t, d.phase.value, d.rune.value, p.screen, p.markers)
        state = classify_frame(row, chrono.classify(frame) if row.screen == "unknown" else None).state
        if state == "unknown":
            unknown += 1
            c = cue(frame, post.scores(frame), d, p)
            cues[c] += 1
            times[c].append(t)
            if previous != c:
                if previous is not None:
                    runs[previous].append(last_t - run_start + .5)
                run_start = t
            previous, last_t = c, t
        elif previous is not None:
            runs[previous].append(last_t - run_start + .5)
            previous = None
    if previous is not None:
        runs[previous].append(last_t - run_start + .5)
    print(f"\n== {video.name[:14]}...: {total} samples, {unknown} unknown ({100 * unknown / max(1, total):.0f}%)")
    for c, n in cues.most_common():
        lengths = runs[c]
        print(f"  {c:<14} {n:4d} samples ({100 * n / max(1, unknown):3.0f}% of unknown); "
              f"{len(lengths)} runs, longest {max(lengths) if lengths else 0:.1f} s")
        if show_times:
            print("    times:", ", ".join(f"{t:.1f}" for t in times[c][:40]))
