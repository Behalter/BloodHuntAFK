"""Feature #7 Phase D: parity and cost of the standalone lobby detector against ChronoDetector on recordings.

Read-only. Recordings are private and NOT in this repository; prints numbers only.

  python -I docs/research/lobby_detector_parity.py <repo root> <video> [<video> ...]

Per video: samples (2 Hz), how many the Chrono detector calls lobby and solo, mismatches of the standalone detector
in exact mode and in auto mode (crop prefilter, then exact), median and maximum milliseconds per frame for the full
Chrono classify and for both lobby modes, and the lowest lobby-template score seen on a frame the Chrono detector
accepts (how close real lobbies sit to the 0.80 threshold).
"""
import statistics
import sys
import time
from pathlib import Path

repo = Path(sys.argv[1])
sys.path.insert(0, str(repo))
from scripts.analyze_video import sampled_frames
from scripts.chrono_detector import ChronoDetector
from scripts.lobby_detector import LOBBY_KEYS, LobbyDetector

path = repo / "profiles" / "16x9" / "chrono_templates.npz"
chrono, lobby = ChronoDetector.load(path), LobbyDetector.load(path)


def timed(fn, frame, sink):
    start = time.perf_counter()
    result = fn(frame)
    sink.append((time.perf_counter() - start) * 1000)
    return result


for video in sys.argv[2:]:
    total = lobby_frames = solo_frames = mismatch_exact = mismatch_auto = 0
    t_chrono, t_exact, t_auto, lowest = [], [], [], []
    for _, frame in sampled_frames(Path(video), 2.0):
        total += 1
        c = timed(chrono.classify, frame, t_chrono)
        e = timed(lambda f: lobby.classify(f, "exact"), frame, t_exact)
        a = timed(lambda f: lobby.classify(f, "auto"), frame, t_auto)
        lobby_frames += c.lobby
        solo_frames += c.solo_verified
        mismatch_exact += (e.lobby, e.solo_verified) != (c.lobby, c.solo_verified)
        mismatch_auto += (a.lobby, a.solo_verified) != (c.lobby, c.solo_verified)
        if c.lobby:
            lowest.append(min(e.scores[n] for n in LOBBY_KEYS))
    med = statistics.median
    print(f"{Path(video).name[:14]}...: {total} samples, lobby {lobby_frames}, solo {solo_frames}; "
          f"mismatches exact {mismatch_exact}, auto {mismatch_auto}")
    print(f"  ms median/max: chrono full {med(t_chrono):.2f}/{max(t_chrono):.1f}  lobby exact {med(t_exact):.2f}/{max(t_exact):.1f}"
          f"  lobby auto {med(t_auto):.2f}/{max(t_auto):.1f}")
    if lowest:
        print(f"  lowest lobby-template score on accepted frames: min {min(lowest):.3f}, median {med(lowest):.3f}")
