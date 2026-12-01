"""Feature #7 Phase D: parity and cost of the standalone lobby detector against ChronoDetector on recordings.

Read-only. Recordings are private and NOT in this repository; prints numbers only.

  python -I docs/research/lobby_detector_parity.py <repo root> <video> [<video> ...]

The standalone detector is DIFFICULTY-AGNOSTIC (the 'NIGHTMARE 1' label is information only); `matches_chrono()`
adds the label back so it can be compared with ChronoDetector exactly.

Per video: samples (2 Hz), how many the Chrono detector calls lobby and solo, how many the agnostic detector calls
lobby and solo, mismatches of `matches_chrono()` in exact mode and in auto mode (crop prefilter, then exact),
frames where the agnostic verdict differs from Chrono's, median and maximum milliseconds per frame, and the
lowest score of each lobby template on accepted frames (how close real lobbies sit to the 0.80 threshold; the
label's margin shows how fragile a label-dependent test is).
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
    total = lobby_frames = solo_frames = mismatch_exact = mismatch_auto = agnostic_lobby = agnostic_solo = differs = 0
    t_chrono, t_exact, t_auto, lowest, label = [], [], [], {k: [] for k in LOBBY_KEYS}, []
    for _, frame in sampled_frames(Path(video), 2.0):
        total += 1
        c = timed(chrono.classify, frame, t_chrono)
        e = timed(lambda f: lobby.classify(f, "exact"), frame, t_exact)
        a = timed(lambda f: lobby.classify(f, "auto"), frame, t_auto)
        lobby_frames += c.lobby
        solo_frames += c.solo_verified
        mismatch_exact += e.matches_chrono() != (c.lobby, c.solo_verified)
        mismatch_auto += a.matches_chrono() != (c.lobby, c.solo_verified)
        agnostic_lobby += e.lobby
        agnostic_solo += e.solo_verified
        differs += (e.lobby, e.solo_verified) != (c.lobby, c.solo_verified)
        if e.lobby:
            for k in LOBBY_KEYS:
                lowest[k].append(e.scores[k])
            label.append(e.scores["nightmare"])
    med = statistics.median
    print(f"{Path(video).name[:14]}...: {total} samples; chrono lobby {lobby_frames} solo {solo_frames}; "
          f"agnostic lobby {agnostic_lobby} solo {agnostic_solo}; verdict differs from chrono on {differs}; "
          f"matches_chrono mismatches exact {mismatch_exact}, auto {mismatch_auto}")
    print(f"  ms median/max: chrono full {med(t_chrono):.2f}/{max(t_chrono):.1f}  lobby exact {med(t_exact):.2f}/{max(t_exact):.1f}"
          f"  lobby auto {med(t_auto):.2f}/{max(t_auto):.1f}")
    for k, values in lowest.items():
        if values:
            print(f"  {k}: min {min(values):.3f}, median {med(values):.3f} on {len(values)} agnostic-lobby frames")
    if label:
        print(f"  difficulty label ('NIGHTMARE 1' calibrated, information only): min {min(label):.3f}, median {med(label):.3f}")
