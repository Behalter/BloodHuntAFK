"""Feature #7: a positive DEFEAT header marker. Recognition only; no capture, no input.

The post-match classifier (`post_match_detector`) recognises the post-match screens only through the VICTORY header.
A real defeat (recorded 2026-12-02) shows a static `DEFEAT` banner in the same top-left spot, and the classifier
read those screens as `unknown` (a summary marker, no victory header) or a conflict. This module adds the missing
positive evidence:

  * `DefeatMarker` matches one reference crop of the DEFEAT banner, the same crop box the victory header uses;
  * `adjust` turns an `unknown` post-match observation into the progression, results or final-summary label ONLY
    when the defeat banner is positively seen, no victory header is seen and no other screen marker competes.
    Anything else is returned unchanged, so a defeat is never inferred from the absence of a victory.

The reference crop is stored as the OPTIONAL key `post_defeat_header` of the existing wave bundle
(`profiles/16x9/wave_templates.npz`). A bundle without it (RC3, S1, S1b) still loads, and defeat handling is then
unavailable. Measured on the owner's defeat recording: the banner scored at least 0.993 on every defeat screen, and
at most 0.289 on 260 other frames of three recordings (a margin the 0.85 threshold sits far inside).
"""
import argparse
import hashlib
from pathlib import Path

import cv2
import numpy as np

from scripts.post_match_detector import MARKERS, ScreenObservation

DEFEAT_KEY = "post_defeat_header"
DEFEAT_BOX = MARKERS["victory_header"][1]      # (x0, y0, x1, y1) at 1920x1080: the banner sits where the victory one does
THRESHOLD = 0.85
_GROUPS = {"victory_banner", "mvp", "match_found", "map_title", "hero_mode", "shop"}


def _shape():
    x0, y0, x1, y1 = DEFEAT_BOX
    return y1 - y0, x1 - x0


def crop(frame):
    if frame.shape != (1080, 1920, 3) or frame.dtype != np.uint8:
        raise ValueError("Expected a 1920x1080 uint8 BGR frame")
    x0, y0, x1, y1 = DEFEAT_BOX
    return cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)


class DefeatMarker:
    def __init__(self, template, threshold=THRESHOLD):
        if not 0 < threshold <= 1:
            raise ValueError("threshold must be in (0, 1]")
        if template.shape != _shape() or template.dtype != np.uint8 or float(template.std()) < 8:
            raise ValueError("Invalid defeat header template")
        self.template = template.copy()
        self.threshold = threshold

    def score(self, frame):
        value = float(cv2.matchTemplate(crop(frame), self.template, cv2.TM_CCOEFF_NORMED)[0, 0])
        return value if np.isfinite(value) else -1.

    def hit(self, frame):
        return self.score(frame) >= self.threshold


def load_optional(path):
    """The marker stored in a wave bundle, or None when the bundle has no defeat key."""
    with np.load(path, allow_pickle=False) as data:
        if DEFEAT_KEY not in data.files:
            return None
        return DefeatMarker(data[DEFEAT_KEY])


def adjust(observation, defeat_hit):
    """Label a defeat screen from positive defeat evidence. Never changes a screen the classifier already named."""
    if not defeat_hit:
        return observation
    hits = set(observation.markers)
    if "victory_header" in hits:
        return observation                      # both banners at once is conflicting evidence: leave it unresolved
    marked = tuple(sorted(hits | {"defeat_header"}))
    if observation.screen != "unknown" or hits & _GROUPS:
        return ScreenObservation(observation.screen, marked)
    if {"acquired", "summary"} <= hits:
        screen = "unknown"
    elif "acquired" in hits:
        screen = "progression"
    elif "summary" in hits:
        screen = "final_summary"
    else:
        screen = "results"
    return ScreenObservation(screen, marked)


def add_to_bundle(bundle, recording, seconds, output):
    """Offline export: copy `bundle` to `output` with the defeat reference taken from `recording` at `seconds`."""
    if Path(output).exists():
        raise ValueError("Output already exists; will not overwrite")
    cap = cv2.VideoCapture(str(recording))
    try:
        if not cap.isOpened() or not cap.set(cv2.CAP_PROP_POS_MSEC, seconds * 1000):
            raise ValueError("Cannot read the defeat reference recording")
        ok, frame = cap.read()
    finally:
        cap.release()
    if not ok:
        raise ValueError("Cannot read the defeat reference frame")
    template = crop(frame)
    DefeatMarker(template)                      # validates shape and contrast
    with np.load(bundle, allow_pickle=False) as data:
        if DEFEAT_KEY in data.files:
            raise ValueError("Bundle already has a defeat header")
        arrays = {name: data[name] for name in data.files}
    arrays[DEFEAT_KEY] = template
    with open(output, "xb") as stream:
        np.savez_compressed(stream, **arrays)
    return template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--recording", type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    add_to_bundle(args.bundle, args.recording, args.seconds, args.output)
    print(f"Bundle: {args.output.resolve()}")
    print(f"SHA-256: {hashlib.sha256(args.output.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
