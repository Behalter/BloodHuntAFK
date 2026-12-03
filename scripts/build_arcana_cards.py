"""Feature #6: build the shipped card-name reference bundle from the owner's recordings, and measure the reader on them. Sends nothing.

The reference bands are the name strips of the first settled frames of every shop visit (no animation yet; the cursor may be present),
labelled with the owner's offer sets (`tests/fixtures/arcana_owner_labels/recording_truth.json`). The recordings are private and stay
outside the repository; the bundle holds only grayscale name strips of the card titles (no account identifier is in that region).

`--evaluate` measures the reader leave-one-visit-out: every settled frame of a visit is read against references built from the OTHER
visits only, so a card whose every reference lies in the held-out visit is an UNKNOWN card for that read and the right answer is
"unread". It also measures the cross-recording case. Frames of a visit are near-duplicates, so visits and offer sets are counted next
to frames and frames are never read as independent samples.

Usage (repository root):
    python -m scripts.build_arcana_cards TRUTH.json RECORDINGS_DIR --output profiles/16x9/arcana_cards.npz [--evaluate]
"""
import argparse
import json
import os
from collections import defaultdict
from pathlib import Path

import numpy as np

from scripts import arcana_cards as cards

OPENING = (0.05, 0.30)         # seconds after the shop title appears: the first settled frames
PRE = 0.06                     # a selection's first frame t0 minus this: the animation has not started
FADE_END = 0.80                # the next set is fully drawn this long after t0


def settled_windows(visit):
    """[(start, end, offer set)] of times at which the offer set is fully drawn and the animation has not started."""
    out = []
    current, start = visit["set"], visit["open"][0] + OPENING[0]
    for sel in visit["selections"]:
        out.append((start, sel["t0"] - PRE, current))
        current, start = sel["after_set"], sel["t0"] + FADE_END
    if current:
        out.append((start, visit["open"][1], current))
    return [w for w in out if w[2] and w[1] > w[0]]


def decode(truth, recordings_dir):
    """{(rec, visit id): {"refs": [(t, set, bands)], "settled": [(t, set, bands)]}} from a sequential decode.

    `refs` are the first two frames (at least 0.1 s apart) of every fully drawn offer set of the visit: the opening set and the
    set shown after each selection that left the shop open."""
    import cv2
    result = {}
    for rec, info in truth["recordings"].items():
        wanted = []
        for visit in info["visits"]:
            if visit["set"] is None:
                continue
            result[(rec, visit["id"])] = {"refs": [], "settled": []}
            wanted.append(visit)
        cap = cv2.VideoCapture(os.path.join(recordings_dir, info["file"]))
        if not cap.isOpened():
            raise ValueError(f"cannot open {info['file']}")
        taken = defaultdict(list)
        while cap.grab():
            t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
            for visit in wanted:
                if not (visit["open"][0] <= t <= visit["open"][1] + 0.05):
                    continue
                windows = [(i, w) for i, w in enumerate(settled_windows(visit)) if w[0] <= t <= w[1]]
                if not windows:
                    continue
                index, window = windows[0]
                ok, frame = cap.retrieve()
                if not ok or frame.shape != (1080, 1920, 3):
                    continue
                bands = [cards.name_band(frame, s) for s in range(3)]
                entry = result[(rec, visit["id"])]
                entry["settled"].append((t, window[2], bands))
                mark = taken[(visit["id"], index)]
                if t <= window[0] + OPENING[1] - OPENING[0] and len(mark) < 2 and (not mark or t - mark[-1] >= 0.1):
                    mark.append(t)
                    entry["refs"].append((t, window[2], bands))
        cap.release()
    return result


def references_from(entries):
    refs = defaultdict(list)
    for entry in entries:
        for _, offer_set, bands in entry["refs"]:
            for slot, card in enumerate(offer_set):
                refs[card].append(bands[slot])
    return dict(refs)


def evaluate_reads(refs, entries):
    """Counts over every settled frame of `entries` against `refs`."""
    n = defaultdict(int)
    right_scores, right_margins = [], []
    for entry in entries:
        for _, truth_set, bands in entry["settled"]:
            for slot in range(3):
                truth = truth_set[slot]
                card, score, margin = cards.read_slot_from_band(bands[slot], refs)
                known = truth in refs
                n["reads"] += 1
                if not known:
                    n["unknown_card_reads"] += 1
                    n["unknown_card_wrongly_accepted" if card else "unknown_card_rejected"] += 1
                elif card is None:
                    n["known_unread"] += 1
                elif card == truth:
                    n["right"] += 1
                    right_scores.append(score)
                    right_margins.append(margin)
                else:
                    n["WRONG"] += 1
    n["lowest_right_score"] = min(right_scores) if right_scores else None
    n["lowest_right_margin"] = min(right_margins) if right_margins else None
    return dict(n)


def evaluate(data):
    visits = list(data)
    total = defaultdict(float)
    low_s, low_m = [], []
    per_visit = {}
    for key in visits:
        refs = references_from([data[k] for k in visits if k != key])
        r = evaluate_reads(refs, [data[key]])
        per_visit[key] = r
        for name in ("reads", "right", "WRONG", "known_unread", "unknown_card_reads", "unknown_card_wrongly_accepted", "unknown_card_rejected"):
            total[name] += r.get(name, 0)
        if r["lowest_right_score"] is not None:
            low_s.append(r["lowest_right_score"])
            low_m.append(r["lowest_right_margin"])
    print("Leave-one-visit-out, every settled frame (frames are near-duplicates; counts per visit follow):")
    for key, r in per_visit.items():
        print(f"  {key[0]}{key[1]}: {r}")
    print("TOTAL", {k: int(v) for k, v in total.items()}, "lowest right score", min(low_s), "lowest right margin", min(low_m))
    recs = sorted({k[0] for k in visits})
    for rec in recs:
        refs = references_from([data[k] for k in visits if k[0] == rec])
        others = [data[k] for k in visits if k[0] != rec]
        print(f"Cross-recording: references from {rec} only, read on the other recording:", evaluate_reads(refs, others))


def build(data, output):
    refs = references_from(data.values())
    arrays = {f"card_{card}": np.stack(bands) for card, bands in sorted(refs.items())}
    np.savez_compressed(output, schema=np.array(cards.SCHEMA), **arrays)
    print("references:", {c: len(b) for c, b in sorted(refs.items())})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("truth", type=Path)
    parser.add_argument("recordings", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    data = decode(json.loads(args.truth.read_text(encoding="utf-8")), str(args.recordings))
    print({f"{k[0]}{k[1]}": (len(v["refs"]), len(v["settled"])) for k, v in data.items()})
    if args.evaluate:
        evaluate(data)
    if args.output:
        build(data, args.output)


if __name__ == "__main__":
    main()
