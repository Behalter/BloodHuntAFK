"""Feature #7 dry run: apply the startup classifier to a recording at 2 Hz (the runtime tick rate).

Read-only. Recordings are private and are NOT in this repository; the output is numbers and state names only.

  python -I docs/research/startup_dry_run.py <repo root> <video> [<video> ...]

Prints, per video: the state segments (the screen-state inventory actually observed), counts of unknown and
conflict samples, and a "start anywhere" simulation: a fresh observer started at every 2 s offset, reporting what
it first settled on and how long that took.
"""
import sys
from collections import Counter
from pathlib import Path

repo = Path(sys.argv[1])
sys.path.insert(0, str(repo))
from scripts.analyze_video import detect, sampled_frames
from scripts.chrono_detector import ChronoDetector
from scripts.lifecycle_timeline import combine
from scripts.startup_classifier import StartupObserver, classify_frame, propose
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle

wave, post, _ = load_bundle(repo / BUNDLE_RELATIVE)
chrono = ChronoDetector.load(repo / "profiles" / "16x9" / "chrono_templates.npz")


def samples(video):
    for t, frame in sampled_frames(video, 2.0):
        d = detect(frame, wave)
        p = post.classify(frame)
        yield t, combine(t, d.phase.value, d.rune.value, p.screen, p.markers), chrono.classify(frame)


for video in map(Path, sys.argv[2:]):
    data = list(samples(video))
    states = [classify_frame(row, obs) for _, row, obs in data]
    print(f"\n== {video.name[:12]}... {len(data)} samples, {data[-1][0]:.1f} s")
    print("state counts:", dict(Counter(s.state for s in states).most_common()))
    print("conflicts:", dict(Counter(c for s in states for c in s.conflicts)))
    segs, start = [], 0
    for i in range(1, len(states) + 1):
        if i == len(states) or states[i].state != states[start].state:
            segs.append((states[start].state, data[start][0], data[i - 1][0], i - start))
            start = i
    print("segments (state, first s, last s, samples) with at least 2 samples or not unknown:")
    for s in segs:
        if s[3] >= 2 or s[0] != "unknown":
            print(f"  {s[0]:<15} {s[1]:7.1f} - {s[2]:7.1f}  n={s[3]}")
    first, delays, never = Counter(), [], 0
    for i in range(len(data)):
        obs_ = StartupObserver()
        settled = None
        for t, row, o in data[i:i + 12]:                      # up to 6 s of startup observation
            a = obs_.feed(t, row, o)
            if a.stable:
                settled = (a.state, t - data[i][0])
                break
        if settled is None:
            never += 1
        else:
            first[settled[0]] += 1
            delays.append(settled[1])
    print("start anywhere: first stable state:", dict(first.most_common()))
    print(f"  not settled within 6 s: {never}/{len(data)}; settle delay s: "
          f"mean {sum(delays) / max(1, len(delays)):.2f}, max {max(delays) if delays else 0:.1f}")
