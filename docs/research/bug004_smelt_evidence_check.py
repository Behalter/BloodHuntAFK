"""Offline, read-only check of the owner's four manual-smelt screenshots (BUG-004). Run from the repository root:

    python docs/research/bug004_smelt_evidence_check.py <folder holding the four PNG screenshots, in time order by name>

It prints (1) the frame sizes, (2) what the PRODUCTION screen classifier and the wave detector say about each frame (read-only:
the classifier is only called, never changed, and no threshold is touched), (3) the arithmetic of the owner-confirmed numbers. It writes nothing and sends no input. The screenshots are private
(they show the account identifier at the bottom left); they are never committed and nothing printed here contains it.

The numbers in OWNER were read from the screenshots and confirmed by the owner; they are inputs, not recognition results.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.analyze_video import detect, normalize          # noqa: E402
from scripts.wave_templates import load_bundle                  # noqa: E402

BUNDLE = Path(__file__).resolve().parents[2] / "profiles" / "16x9" / "wave_templates.npz"
NAMES = ("1_forge_selected", "2_acquired_overlay", "3_forge_after", "4_gear_filter")

OWNER = dict(start_balance=168_169_280, projected=325_920, acquired=325_920, end_balance=168_495_200,
             selected_before=765, total_before=871, selected_after=0, total_after=106)

def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    files = sorted(Path(argv[1]).glob("*.png"))
    if len(files) != len(NAMES):
        print(f"expected {len(NAMES)} screenshots, found {len(files)}")
        return 1
    wave, post, _hero = load_bundle(BUNDLE)
    frames = []
    print("== frames (time order)")
    for name, path in zip(NAMES, files):
        raw = cv2.imread(str(path))
        frame = normalize(raw)
        frames.append(frame)
        obs = post.classify(frame)
        scores = post.scores(frame)
        det = detect(frame, wave)
        print(f"{name}: size {raw.shape[1]}x{raw.shape[0]} -> {frame.shape[1]}x{frame.shape[0]}")
        print(f"   production screen label: {obs.screen}; markers hit: {list(obs.markers) or 'none'}")
        print("   marker scores:", {k: round(float(v), 3) for k, v in scores.items()}, "(production threshold 0.85)")
        print(f"   wave detector: phase {det.phase.value}, Rune {det.rune.value}")
    print("\n== owner-confirmed arithmetic")
    o = OWNER
    print("start + projected =", o["start_balance"] + o["projected"], "| end balance", o["end_balance"],
          "| match:", o["start_balance"] + o["projected"] == o["end_balance"])
    print("acquired == projected:", o["acquired"] == o["projected"],
          "| acquired == end - start:", o["acquired"] == o["end_balance"] - o["start_balance"])
    print("items: total before - selected =", o["total_before"] - o["selected_before"], "| total after", o["total_after"],
          "| match:", o["total_before"] - o["selected_before"] == o["total_after"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
