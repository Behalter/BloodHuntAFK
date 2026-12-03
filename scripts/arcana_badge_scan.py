"""Feature #6 (defect D-A3-1): measure how long the HUD badge reads "present" on recordings. Offline, sends nothing.

The badge reader (`arcana_cards.badge_present`) counts red pixels in the HUD box beside ARCANA STORE. A real badge stays for seconds
(from the wave end, or the match start, until the point is spent). A red or orange combat effect crossing the box can fill it for a
fraction of a second (the recorded false shop opening of stage B2: about 0.2 s). This tool lists every run of consecutive samples
(10 Hz) in which the badge reads present while no shop is open, with its duration (up to the first sample that no longer reads present, so a one-sample flicker is about 0.1 s) and what ended it, so the persistence the buyer
requires can be chosen from data and checked against every recording.

Usage (repository root):
    python -m scripts.arcana_badge_scan RECORDING [RECORDING ...]
"""
import sys
from pathlib import Path

from scripts import arcana_cards as ac
from scripts.arcana_buyer_replay import NOT_GAMEPLAY, SAMPLE_PERIOD
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle


def scan(path, root=Path(".")):
    """[(start, duration, ended_by, label_share)] of the raw badge runs on one recording. ended_by is 'shop_open', 'badge_gone',
    'other_screen' or 'end'; label_share is the share of the run's samples with the ARCANA STORE label beside the badge (the
    buyer's `badge_visible` needs it)."""
    import cv2
    _, post, _ = load_bundle(root / BUNDLE_RELATIVE)
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open {path}")
    runs, start, last_t, last, labels = [], None, None, -1.0, []
    while cap.grab():
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if t - last < SAMPLE_PERIOD:
            continue
        ok, frame = cap.retrieve()
        if not ok or frame.shape != (1080, 1920, 3):
            continue
        last = t
        screen = post.classify(frame).screen
        if screen in NOT_GAMEPLAY and screen != "blessing_shop":
            if start is not None:                 # a loading or results screen: the run is not judged
                runs.append((start, t - start, "other_screen", sum(labels) / len(labels)))
                start, labels = None, []
            continue
        present = screen != "blessing_shop" and ac.badge_present(frame)
        if present and start is None:
            start = t
        if present:
            labels.append(ac.hud_label_present(frame))
        elif start is not None:
            runs.append((start, t - start, "shop_open" if screen == "blessing_shop" else "badge_gone", sum(labels) / len(labels)))
            start, labels = None, []
        last_t = t
    if start is not None:
        runs.append((start, last_t - start + SAMPLE_PERIOD, "end", sum(labels) / len(labels)))
    cap.release()
    return runs


def main():
    for path in sys.argv[1:]:
        print(Path(path).name)
        for start, duration, ended, label in scan(path):
            print(f"  {start:8.2f} s  {duration:5.2f} s  label {label:4.0%}  ended by {ended}")


if __name__ == "__main__":
    main()
