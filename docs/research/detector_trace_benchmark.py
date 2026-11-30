"""Per-frame cost of the BUG-002 detector trace vs the work the runtime already does.

Offline and input-free: uses the shipped recognition bundle and synthetic 1920x1080
frames. Run from the repository root:  python docs/research/detector_trace_benchmark.py
The runtime ticks every 0.5 s; numbers are per frame, in microseconds.
"""
import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.analyze_video import detect, rune_detail, classify_rune          # noqa: E402
from scripts.detector_trace import DetectorTrace                              # noqa: E402
from scripts.lifecycle_timeline import combine                                # noqa: E402
from scripts.stun_recovery import AbilityDetector                             # noqa: E402
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle               # noqa: E402

N = 400


def timed(fn, n=N):
    samples = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t) * 1e6)
    samples.sort()
    return statistics.median(samples), samples[int(.95 * n) - 1], samples[-1]


def main():
    wave, post, _ = load_bundle(ROOT / BUNDLE_RELATIVE)
    rng = np.random.default_rng(1)
    frame = rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
    ability = AbilityDetector()
    d = detect(frame, wave)
    p = post.classify(frame)
    row = combine(0., d.phase.value, d.rune.value, p.screen, p.markers)
    ab = ability.classify(frame)

    results = {
        "existing: detect()": timed(lambda: detect(frame, wave)),
        "existing: post.classify()": timed(lambda: post.classify(frame)),
        "existing: ability.classify()": timed(lambda: ability.classify(frame)),
        "existing: classify_rune()": timed(lambda: classify_rune(frame, wave.f_glyph)),
        "trace: rune_detail()": timed(lambda: rune_detail(frame, wave.f_glyph)),
    }
    with tempfile.TemporaryDirectory() as directory:
        idle = DetectorTrace(Path(directory) / "idle.csv")
        results["trace: record() idle (probe + ring)"] = timed(
            lambda: idle.record(1., 1, d, p, row, ab, image=frame, f_glyph=wave.f_glyph))
        writing = DetectorTrace(Path(directory) / "active.csv", max_rows=10 ** 9, post_rows=10 ** 9)
        writing.note("stun_detected", 0.)
        results["trace: record() while writing"] = timed(
            lambda: writing.record(1., 1, d, p, row, ab, image=frame, f_glyph=wave.f_glyph))
        writing.close()
    print(f"{'step':<42}{'median us':>11}{'p95 us':>10}{'max us':>10}")
    for name, (median, p95, worst) in results.items():
        print(f"{name:<42}{median:>11.1f}{p95:>10.1f}{worst:>10.1f}")
    existing = sum(v[0] for k, v in results.items() if k in (
        "existing: detect()", "existing: post.classify()", "existing: ability.classify()"))
    for key in ("trace: record() idle (probe + ring)", "trace: record() while writing"):
        print(f"{key}: {results[key][0] / existing * 100:.2f}% of existing per-frame recognition "
              f"(median), {results[key][0] / 5e5 * 100:.3f}% of the 0.5 s tick")


if __name__ == "__main__":
    main()
