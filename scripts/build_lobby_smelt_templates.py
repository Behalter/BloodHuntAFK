"""Build profiles/16x9/lobby_smelt_templates.npz from owner screenshots (BUG-008 lobby route gates).

Offline tool; not used at run time. Usage:
    python -m scripts.build_lobby_smelt_templates SCREENSHOT_DIR [OUT.npz]
Each source is found by the time stamp in its file name (Screenshot 2026-12-05 HHMMSS.png). Frames are resized to
1920x1080 first (the screenshots are 1919x1079). The crops are small interface elements: no player name, UID or
item data. The digit templates come from the rating box frames listed in DIGIT_SOURCES.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

from scripts import lobby_smelt as ls

GATE_SOURCES = {
    "hero_nav": "173208", "forge_nav": "173245", "scrap_tab": "173245", "filter_title": "174643",
    "select_label": "173245", "deselect_label": "174615", "smelt_label": "180840",
    "overview_nav": "173331", "play_now": "173331",
}
# 11250 fills the box, so its last digit is clipped by the box edge: only the first four digits are used.
DIGIT_SOURCES = {"173255": "1125", "174643": "6500", "181252": "3478", "181324": "4787", "181412": "4789"}
# the red heading number of the Gear Filter dialog (the applied rating), by frame and its text; no 9 is available
HEADING_SOURCES = {"202637": "6500", "173255": "11250", "181324": "3478"}


def find(folder, stamp):
    hits = sorted(Path(folder).glob(f"*{stamp}.png"))
    if len(hits) != 1:
        raise SystemExit(f"expected exactly one screenshot ending {stamp}.png in {folder}, found {len(hits)}")
    img = cv2.imread(str(hits[0]))
    if img is None:
        raise SystemExit(f"can't read {hits[0]}")
    return ls.canonical(img)


def main(folder, out):
    arrays = {}
    for name, stamp in GATE_SOURCES.items():
        x, y, w, h = ls.GATES[name][0]
        arrays["g_" + name] = find(folder, stamp)[y:y + h, x:x + w].copy()
    samples = {d: [] for d in ls.DIGITS}
    for stamp, text in DIGIT_SOURCES.items():
        crops = ls.glyph_samples(find(folder, stamp))
        if len(crops) < len(text):
            raise SystemExit(f"{stamp}: expected {len(text)} digits, segmented {len(crops)}")
        for d, g in zip(text, crops):
            samples[d].append(g)
    missing = [d for d, v in samples.items() if not v]
    if missing:
        raise SystemExit(f"no sample for digits {missing}")
    for d, v in samples.items():
        arrays["d_" + d] = np.mean(v, axis=0).round().astype(np.uint8)
    heads = {d: [] for d in ls.DIGITS}
    for stamp, text in HEADING_SOURCES.items():
        crops = ls.heading_samples(find(folder, stamp))
        if len(crops) != len(text):
            raise SystemExit(f"{stamp}: expected {len(text)} heading digits, segmented {len(crops)}")
        for d, g in zip(text, crops):
            heads[d].append(g)
    for d, v in heads.items():
        if v:
            arrays["h_" + d] = np.mean(v, axis=0).round().astype(np.uint8)
    np.savez_compressed(out, **arrays)
    print(f"wrote {out}: {len(GATE_SOURCES)} gate crops, digits {''.join(sorted(samples))}, "
          f"heading digits {''.join(sorted(d for d, v in heads.items() if v))}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "profiles/16x9/lobby_smelt_templates.npz")
