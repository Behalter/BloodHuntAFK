"""Offline replay of recorded gameplay through the Arcana observer (Feature #6, observation only). Sends nothing.

Reads each recording sequentially (variable-frame-rate clips must not be seeked by time), samples it at about 2 Hz like the live
runtime, classifies each sample with the production post-match markers and feeds the observer exactly as the runtime does, except
that the wave phase is not available offline and there is no runtime match counter: the observer numbers matches from the
screens alone (rows say `screen_only`, never `verified`).
It writes one `arcana_trace_<clip>.csv` per recording into the output folder (keep it outside Git) and prints a summary.

Usage:  python -m scripts.arcana_observer_replay --output-dir DIR recording.mp4 [recording.mp4 ...]
"""
import argparse
import csv
from pathlib import Path

import cv2

from scripts.arcana_observer import ArcanaObserver, DIGITS_RELATIVE, load_digits
from scripts.lifecycle_timeline import combine
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle

SAMPLE_HZ = 2.0


def replay(recording, output_dir, root=Path("."), digits=None):
    _, post, _ = load_bundle(root / BUNDLE_RELATIVE)
    digits = digits if digits is not None else load_digits(root / DIGITS_RELATIVE)
    output = Path(output_dir) / f"arcana_trace_{Path(recording).stem}.csv"
    observer = ArcanaObserver(output, digits=digits, on_error=lambda text: print("  " + text))
    cap = cv2.VideoCapture(str(recording))
    if not cap.isOpened():
        raise ValueError(f"Cannot open {recording}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    step = max(1, int(round(fps / SAMPLE_HZ)))
    index = last = 0
    while True:
        if not cap.grab():
            break
        if index % step == 0:
            ok, frame = cap.retrieve()
            if ok and frame.shape == (1080, 1920, 3):
                seen = post.classify(frame)
                row = combine(index / fps, "unknown", "unknown", seen.screen, seen.markers)
                observer.feed(index / fps, None, row, frame)
                last = index / fps
        index += 1
    cap.release()
    observer.finish(last, "replay_end")
    observer.close()
    return output, observer


def visits(path):
    with open(path, newline="", encoding="utf-8") as stream:
        return [r for r in csv.DictReader(stream) if r["event"] == "visit_close"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("recordings", nargs="+", type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for recording in args.recordings:
        output, observer = replay(recording, args.output_dir)
        print(f"{recording.name}: {observer.visits} visits -> {output}")
        for v in visits(output):
            print(f"  t={float(v['seconds']):7.1f}  {v['detail']}")


if __name__ == "__main__":
    main()
