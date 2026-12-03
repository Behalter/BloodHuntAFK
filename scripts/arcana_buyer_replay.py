"""Feature #6: offline replay of the owner's recordings through the whole decision chain, in PLAN mode. Sends nothing.

Each recording is decoded sequentially (variable frame rate: container timestamps, never seeking), sampled at 10 Hz, and every sample
goes through the production title marker, the badge reader, the card reader, the balance reader of the observer and the buyer in
`plan` mode exactly as the runtime would feed them. The buyer therefore reports `would_open`, `would_click(slot, card)` and
`plan_followed`; no click is ever made (there is no click path in this module) and no act-mode decision is possible from a recording,
because the recording cannot answer a G or a click. The act-mode behaviour is covered by the scripted tests in
`tests/test_arcana_buyer.py` and is first exercised on the real game at stage B2.

The planned choice is compared with the oracle: the best card of the owner's TRUTH set by the owner's order (the owner bought by hand,
so their own choice is reported next to it for information only and is not expected to agree).

Usage (repository root):
    python -m scripts.arcana_buyer_replay TRUTH.json RECORDINGS_DIR
"""
import argparse
import json
import os
from pathlib import Path

from scripts import arcana_buyer as ab
from scripts import arcana_cards as ac
from scripts import arcana_observer as obs
from scripts.build_arcana_cards import settled_windows
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle

SAMPLE_PERIOD = 0.1
# a frame the production classifier gives none of these screens is gameplay (the live runtime also sees the Rune HUD)
NOT_GAMEPLAY = ("match_found", "map_loading", "hero_selection", "results", "progression", "final_summary", "victory_banner", "mvp",
                "loading", "unknown_overlay")


def truth_set_at(visit, t):
    for start, end, offer_set in settled_windows(visit):
        if start <= t <= end:
            return offer_set
    return None


def replay(path, root=Path(".")):
    """Per-sample Obs list and the buyer's events for one recording."""
    import cv2
    _, post, _ = load_bundle(root / BUNDLE_RELATIVE)
    digits = obs.load_digits(root / obs.DIGITS_RELATIVE)
    refs = ac.load_cards(root / ac.BUNDLE_RELATIVE)
    order = ab.load_order(root / ab.ORDER_RELATIVE)
    buyer = ab.Buyer(order, ab.PLAN)
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open {path}")
    last, open_since, planned, badge_log = -1.0, None, [], []
    while cap.grab():
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if t - last < SAMPLE_PERIOD:
            continue
        ok, frame = cap.retrieve()
        if not ok or frame.shape != (1080, 1920, 3):
            continue
        last = t
        screen = post.classify(frame).screen
        shop = "open" if screen == "blessing_shop" else "unknown" if screen in NOT_GAMEPLAY else "closed"
        if shop == "open" and open_since is None:
            open_since = t
        if shop != "open":
            open_since = None
        balance = None
        if shop == "open" and t - open_since >= obs.SETTLE_SECONDS:
            strip, scores = obs.read_frame(frame, digits)
            text, _, _ = obs.decide_balance(scores)
            balance = int(text) if text else None
        badge = ac.badge_visible(frame)
        badge_log.append((t, shop, badge))
        o = ab.Obs(now=t, shop=shop, badge=badge, balance=balance, cards=ac.read_cards(frame, refs) if shop == "open" else None,
                   highlight=ac.highlighted(frame) if shop == "open" else None, match=1, attribution="verified",
                   window_ok=True, rune_clear=True, focus_ok=True)
        d = buyer.step(o)
        if d.action == "would_click":
            planned.append((t, d.slot, d.card, d.detail))
    cap.release()
    return buyer, planned, badge_log


def compare(visits, planned, order):
    """Rows (visit id, planned slot and card, oracle slot and card, owner's slot) for each planned click inside a visit."""
    rows = []
    for visit in visits:
        lo, hi = visit["open"][0], visit["open"][1] + 0.05
        for t, slot, card, detail in planned:
            if not lo <= t <= hi:
                continue
            truth = truth_set_at(visit, t)
            if truth is None:
                rows.append((visit["id"], t, slot, card, None, None, None))
                continue
            oracle = min((order.index(c), s, c) for s, c in enumerate(truth))
            owner = [s["position"] for s in visit["selections"] if s["t0"] >= t]
            rows.append((visit["id"], t, slot, card, oracle[1], oracle[2], owner[0] if owner else None))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("truth", type=Path)
    parser.add_argument("recordings", type=Path)
    args = parser.parse_args()
    truth = json.loads(args.truth.read_text(encoding="utf-8"))
    order = ab.load_order(ab.ORDER_RELATIVE)
    agree = wrong = unlabeled = 0
    for rec, info in truth["recordings"].items():
        buyer, planned, badge_log = replay(os.path.join(args.recordings, info["file"]))
        visits = [v for v in info["visits"] if v["set"] is not None]
        print(f"Recording {rec} ({info['file']}): {len(planned)} planned clicks, events: "
              f"{sorted({e[1] for e in buyer.events})}")
        for vid, t, slot, card, o_slot, o_card, owner in compare(visits, planned, order):
            tag = "UNLABELED" if o_slot is None else "agrees" if (slot, card) == (o_slot, o_card) else "DIFFERS"
            agree += tag == "agrees"
            wrong += tag == "DIFFERS"
            unlabeled += tag == "UNLABELED"
            print(f"  {vid} t={t:8.2f} planned slot {slot} {card:16s} oracle {o_slot} {o_card}  owner took slot {owner}  {tag}")
        for visit in visits:
            before = [b for tt, s, b in badge_log if visit["open"][0] - 3.0 <= tt < visit["open"][0] and s == "closed"]
            print(f"  {visit['id']}: badge seen in the 3 s before opening: {any(before)} ({sum(before)} of {len(before)} samples)")
    print(f"TOTAL planned clicks: agree {agree}, differ {wrong}, unlabeled moment {unlabeled}")


if __name__ == "__main__":
    main()
