"""Feature #6 (Arcana Store): OFFLINE checks that the labels of the owner frames agree with themselves and with simple pixel facts.
Not a recognizer, not a validation of one, and it sets no threshold. It reads image files only and is not imported by the runtime.

Three checks, all descriptive:
  1. name bands: the name text of every card labeled the same should look alike, and of cards labeled differently should not.
     This can expose a mislabeled card; it cannot show that a reader would work.
  2. loot notifications: a pixel measure of the lower-left notification area, printed beside the label tag so a disagreement shows.
  3. price color: the share of red pixels in the first price box, printed beside the labeled balance (red at balance 0).

Limits: the frames of one visit are near-duplicates, so the pair counts below overstate how much independent evidence there is;
the card instances are correlated, not independent samples.

Usage (from the repository root):  python -m scripts.arcana_label_consistency <labels.json> <images_root>
"""
import json
import os
import sys

import numpy as np

PRIVATE_PREFIX = "tests/fixtures/arcana_private/"
SLOT_LEFTS = (575, 840, 1105)
NAME_Y = (428, 468)
NAME_W = 220
TOAST_BOX = (388, 672, 572, 795)       # x0, y0, x1, y1
PRICE_BOX = (700, 690, 716, 718)


def name_band(frame, slot):
    import cv2
    x0 = SLOT_LEFTS[slot] + 10
    return cv2.cvtColor(frame[NAME_Y[0]:NAME_Y[1], x0:x0 + NAME_W], cv2.COLOR_BGR2GRAY)


def pair_score(a, b):
    """How well the middle of band `a` is found inside band `b` (normalized correlation, a small shift allowed)."""
    import cv2
    return float(cv2.matchTemplate(b, a[8:32, 30:190], cv2.TM_CCOEFF_NORMED).max())


def name_consistency(instances):
    """`instances` is a list of (frame_id, slot, card_id, band). Returns the summary and the extreme pairs."""
    same, diff = [], []
    for i in range(len(instances)):
        for j in range(i + 1, len(instances)):
            a, b = instances[i], instances[j]
            (same if a[2] == b[2] else diff).append((pair_score(a[3], b[3]), a, b))
    out = {"instances": len(instances), "same_pairs": len(same), "different_pairs": len(diff)}
    if same:
        out["same_min"] = min(s for s, _, _ in same)
        out["weakest_same"] = min(same, key=lambda t: t[0])
    if diff:
        out["different_max"] = max(s for s, _, _ in diff)
        out["strongest_different"] = max(diff, key=lambda t: t[0])
    return out


def toast_difference(frame, clean_reference):
    x0, y0, x1, y1 = TOAST_BOX
    return float(np.abs(frame[y0:y1, x0:x1].astype(np.float32) - clean_reference[y0:y1, x0:x1].astype(np.float32)).mean())


def red_price_share(frame):
    x0, y0, x1, y1 = PRICE_BOX
    box = frame[y0:y1, x0:x1].astype(np.int32)
    return float(((box[:, :, 2] - box[:, :, 0]) > 60).mean())


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    import cv2
    from scripts.analyze_video import normalize                 # the runtime's own step for near-16:9 frames
    manifest_path, root = argv
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    frames, missing = {}, []
    for raw in manifest["fixtures"]:
        rel = raw["file"]
        path = os.path.join(root, rel[len(PRIVATE_PREFIX):] if rel.startswith(PRIVATE_PREFIX) else rel)
        img = cv2.imread(path, cv2.IMREAD_COLOR) if os.path.isfile(path) else None
        try:
            img = normalize(img) if img is not None else None
        except ValueError:
            img = None
        if img is None:
            missing.append(raw["id"])
        else:
            frames[raw["id"]] = img
    store = [f for f in manifest["fixtures"] if f["screen"] == "arcana_store" and f["id"] in frames]
    instances = []
    for f in store:
        if f["kind"] == "ambiguous" and any(o["obstructed"] for o in f["offers"]):
            continue                                                  # the animation frame: not a clean name band
        for o in f["offers"]:
            if o["card"]:
                instances.append((f["id"], o["slot"], o["card"], name_band(frames[f["id"]], o["slot"])))
    result = name_consistency(instances)
    print(f"1. name bands: {result['instances']} card instances, {result['same_pairs']} same-label pairs, {result['different_pairs']} different-label pairs")
    if result["same_pairs"]:
        print(f"   same-label pairs: lowest score {result['same_min']:.3f}")
    if result["different_pairs"]:
        print(f"   different-label pairs: highest score {result['different_max']:.3f}")
    print("   (instances are correlated frames of a few offer sets; this is a label-consistency check, not recognition)")
    clean = next((frames[f["id"]] for f in store if "loot_toasts" not in f.get("tags", [])), None)
    print("2. loot notification area: pixel difference from a frame labeled without notifications")
    for f in store:
        if clean is not None:
            print(f"   {f['id']:26s} {toast_difference(frames[f['id']], clean):6.1f}  tagged={'loot_toasts' in f.get('tags', [])}")
    print("3. first price box: red share beside the labeled balance")
    for f in store:
        print(f"   {f['id']:26s} red share {red_price_share(frames[f['id']]):5.2f}  balance={f['currency']}")
    if missing:
        print(f"{len(missing)} frame(s) unreadable or not 16:9 and skipped: {', '.join(missing)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
