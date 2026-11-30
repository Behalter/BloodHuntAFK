"""BUG-002: apply the runtime detectors to a recording at 2 Hz (the runtime tick rate).

Recordings are private and are NOT in this repository. Writes a CSV of numbers only, never frames.
Usage (from anywhere):  python -I docs/research/bug002_video_timeline.py <repo root> <video> <out.csv>
"""
import csv, sys
from pathlib import Path

repo, video, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(repo))
from scripts.analyze_video import detect, sampled_frames, rune_detail
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle
from scripts.stun_recovery import AbilityDetector
from scripts.detector_trace import replay_phase

wave, post, _ = load_bundle(repo / BUNDLE_RELATIVE)
ab = AbilityDetector()
cols = ("t", "phase", "rune_masked", "probe", "cw", "cg", "cr", "incoming", "combat", "header",
        "boss_obj", "bar", "ending", "victory", "screen", "markers", "ab_state", "ab_label", "ab_dis", "ab_norm")
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(cols)
    n = 0
    for t, frame in sampled_frames(video, 2.0):
        d = detect(frame, wave)
        p = post.classify(frame)
        a = ab.classify(frame)
        probe, cov = rune_detail(frame, wave.f_glyph)
        cov = cov or (float("nan"),) * 3
        w.writerow([f"{t:.3f}", d.phase.value, d.rune.value, probe.value, *(f"{c:.3f}" for c in cov),
                    f"{d.incoming_score:.3f}", f"{d.combat_score:.3f}", f"{d.phase_header_score:.3f}",
                    f"{d.boss_objective_score:.3f}", d.boss_bar_run, f"{d.ending_score:.3f}", f"{d.victory_score:.3f}",
                    p.screen, ";".join(p.markers), a.state, f"{a.label:.3f}", f"{a.disabled:.3f}", f"{a.normal:.3f}"])
        n += 1
print("rows", n)
