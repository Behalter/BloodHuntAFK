"""Complete per-frame cost of the BUG-002 detector trace vs the work the runtime already does.

Offline and input-free: uses the shipped recognition bundle and synthetic 1920x1080
frames. Run from the repository root:  python docs/research/detector_trace_benchmark.py

The trace's cost has three separable parts, reported separately because they behave
differently in the field:
  1. F-icon probe  - rune_detail(): an extra colour classification of the F icon, run
                     on EVERY frame the trace records, whether or not any file is written.
  2. Row build + ring append - run on every recorded frame.
  3. CSV writing   - only while a capture window is open (rare).
Part 1 is the cost that was previously easy to overlook; this script measures it
explicitly and also measures the complete per-tick recognition work with and without
the trace, interleaved so drift and cache effects hit both equally.

Not measured: screen capture, normalize(), vision.best template matching, input,
disk latency on the gaming PC. Timings vary with machine load, so the script repeats
the measurement in rounds and reports the spread; trust ratios, not absolutes.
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

N, ROUNDS = 200, 5


def median_us(fn, n=N):
    samples = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t) * 1e6)
    return statistics.median(samples)


def one_round(wave, post, ability, frame, d, p, row, ab, directory):
    r = {}
    r["detect()"] = median_us(lambda: detect(frame, wave))
    r["post.classify()"] = median_us(lambda: post.classify(frame))
    r["ability.classify()"] = median_us(lambda: ability.classify(frame))
    r["classify_rune() [existing decision]"] = median_us(lambda: classify_rune(frame, wave.f_glyph))
    r["1. rune_detail() F-icon probe"] = median_us(lambda: rune_detail(frame, wave.f_glyph))
    idle = DetectorTrace(Path(directory) / "idle.csv")
    r["1+2. record() idle (probe + row + ring)"] = median_us(
        lambda: idle.record(1., 1, d, p, row, ab, image=frame, f_glyph=wave.f_glyph))
    writing = DetectorTrace(Path(directory) / f"w{time.perf_counter_ns()}.csv",
                            max_rows=10 ** 9, post_rows=10 ** 9)
    writing.note("stun_detected", 0.)
    r["1+2+3. record() while writing"] = median_us(
        lambda: writing.record(1., 1, d, p, row, ab, image=frame, f_glyph=wave.f_glyph))
    writing.close()
    # Complete tick of recognition work, without vs with the trace (interleaved).
    trace = DetectorTrace(Path(directory) / "never.csv")      # never triggers: no file
    base, traced = [], []
    for _ in range(N // 2):
        t0 = time.perf_counter()
        detect(frame, wave); post.classify(frame); ability.classify(frame)
        t1 = time.perf_counter()
        dd = detect(frame, wave); pp = post.classify(frame); aa = ability.classify(frame)
        trace.record(1., 1, dd, pp, row, aa, image=frame, f_glyph=wave.f_glyph)
        t2 = time.perf_counter()
        base.append((t1 - t0) * 1e6)
        traced.append((t2 - t1) * 1e6)
    r["TICK recognition without trace"] = statistics.median(base)
    r["TICK recognition with trace"] = statistics.median(traced)
    return r


def main():
    wave, post, _ = load_bundle(ROOT / BUNDLE_RELATIVE)
    frame = np.random.default_rng(1).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
    ability = AbilityDetector()
    d = detect(frame, wave)
    p = post.classify(frame)
    row = combine(0., d.phase.value, d.rune.value, p.screen, p.markers)
    ab = ability.classify(frame)
    with tempfile.TemporaryDirectory() as directory:
        rounds = [one_round(wave, post, ability, frame, d, p, row, ab, directory) for _ in range(ROUNDS)]
    print(f"{ROUNDS} rounds x {N} frames; microseconds per frame (median of each round's median)")
    print(f"{'step':<44}{'median':>10}{'min':>10}{'max':>10}")
    for name in rounds[0]:
        values = [r[name] for r in rounds]
        print(f"{name:<44}{statistics.median(values):>10.1f}{min(values):>10.1f}{max(values):>10.1f}")
    med = lambda k: statistics.median(r[k] for r in rounds)
    tick = med("TICK recognition without trace")
    print()
    print(f"complete trace cost per frame (idle, i.e. nearly every frame): {med('1+2. record() idle (probe + row + ring)'):.1f} us "
          f"= {med('1+2. record() idle (probe + row + ring)') / tick * 100:.2f}% of the {tick / 1000:.1f} ms recognition work "
          f"and {med('1+2. record() idle (probe + row + ring)') / 5e5 * 100:.3f}% of the 0.5 s tick")
    print(f"  of which F-icon probe: {med('1. rune_detail() F-icon probe'):.1f} us; "
          f"CSV writing (open window only) adds ~{med('1+2+3. record() while writing') - med('1+2. record() idle (probe + row + ring)'):.1f} us (can be negative: noise)")
    print(f"interleaved full-tick difference with vs without trace: "
          f"{med('TICK recognition with trace') - tick:+.1f} us (median of rounds; noise floor is hundreds of us here)")


if __name__ == "__main__":
    main()
