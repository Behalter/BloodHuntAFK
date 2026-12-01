"""Feature #6 (Arcana Store): an OFFLINE, non-actuating comparison of the PRODUCTION store-title marker with labeled owner frames.

What it does: loads the production `post_shop` template (profiles/16x9/wave_templates.npz, built from an earlier reference
recording, not from any frame being assessed), scores the title region of each labeled frame, and reports how the existing
classifier labels it at its EXISTING production setting. It reads image files, sends nothing, and is not imported by the
runtime.

What it does not do: it sets no threshold (the 0.85 it reports is the constructor default already used in production), it
does not tune anything, and its counts are descriptive. A small set of frames from one machine, one resolution and one
session cannot show general recognition accuracy.

Never assess a template against the frame it was cut from: that is self-reference, not validation. The production
template comes from a different recording, which this module cannot prove from the bundle itself and states plainly.

Usage (from the repository root):  python -m scripts.arcana_title_assessment <labels.json> <images_root>
  `<images_root>` stands in for tests/fixtures/arcana_private/ (the owner's private images; never committed).
"""
import json
import os
import sys
from dataclasses import dataclass

import numpy as np

from scripts.post_match_detector import MARKERS, PostMatchDetector

PRIVATE_PREFIX = "tests/fixtures/arcana_private/"
BUNDLE = os.path.join("profiles", "16x9", "wave_templates.npz")
STORE_LABEL = "blessing_shop"


@dataclass(frozen=True)
class Row:
    frame_id: str
    expected_store: bool
    shop_score: float
    label: str
    hits: tuple


def load_production_detector(root="."):
    """The production detector exactly as the runtime builds it: the bundled templates and the default threshold."""
    data = np.load(os.path.join(root, BUNDLE))
    return PostMatchDetector({name: data["post_" + name] for name in MARKERS})


def assess(frames, detector):
    """`frames` is an iterable of (frame_id, expected_store, bgr_frame). Returns one Row per frame."""
    rows = []
    for frame_id, expected_store, frame in frames:
        scores = detector.scores(frame)
        observation = detector.classify(frame)
        rows.append(Row(frame_id, bool(expected_store), scores["shop"], observation.screen, tuple(observation.markers)))
    return rows


def summarize(rows, threshold):
    store = [r for r in rows if r.expected_store]
    other = [r for r in rows if not r.expected_store]
    lines = [f"production setting reported, not chosen here: threshold {threshold}"]
    if store:
        hit = sum(1 for r in store if r.label == STORE_LABEL)
        lines.append(f"store frames: {len(store)}; labeled {STORE_LABEL}: {hit}; title score min {min(r.shop_score for r in store):.3f}"
                     f" max {max(r.shop_score for r in store):.3f}")
    if other:
        wrong = sum(1 for r in other if r.label == STORE_LABEL)
        lines.append(f"non-store frames: {len(other)}; labeled {STORE_LABEL}: {wrong}; title score min {min(r.shop_score for r in other):.3f}"
                     f" max {max(r.shop_score for r in other):.3f}")
    lines.append("DESCRIPTIVE ONLY: a small set from one machine, one resolution and one session; this is not general recognition "
                 "accuracy, it covers at most one related interface and no other look-alike screen, and it sets no threshold")
    return "\n".join(lines)


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    import cv2                                                  # imported here so the module imports without it
    from scripts.analyze_video import normalize                 # the runtime's own step: any 16:9 frame is resized to 1920x1080
    manifest_path, images_root = argv
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    detector = load_production_detector(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    frames, missing, resized = [], [], {}
    for raw in manifest["fixtures"]:
        rel = raw["file"]
        path = os.path.join(images_root, rel[len(PRIVATE_PREFIX):] if rel.startswith(PRIVATE_PREFIX) else rel)
        original = cv2.imread(path, cv2.IMREAD_COLOR) if os.path.isfile(path) else None
        image = None
        if original is not None:
            try:
                image = normalize(original)
            except ValueError:                                  # not 16:9: the runtime would refuse it too
                image = None
        if image is None:
            missing.append(raw["id"])
            continue
        if original.shape != image.shape:
            resized[raw["id"]] = f"{original.shape[1]}x{original.shape[0]}"
        frames.append((raw["id"], raw["screen"] == "arcana_store", image))
    rows = assess(frames, detector)
    for r in rows:
        extra = f"  (resized from {resized[r.frame_id]} by the runtime step)" if r.frame_id in resized else ""
        print(f"{r.frame_id:28s} store={str(r.expected_store):5s} shop_score={r.shop_score:7.3f} label={r.label:14s} hits={','.join(r.hits) or '-'}{extra}")
    print(summarize(rows, detector.threshold))
    if missing:
        print(f"{len(missing)} frame(s) unreadable or not 16:9 and skipped: {', '.join(missing)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
