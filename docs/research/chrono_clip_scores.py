"""BUG-001: run the shipped Chrono detector and post-match classifier over the post-match part of recordings.

Recordings are private and NOT in this repository. Usage (from the repository root):
  python -I docs/research/chrono_clip_scores.py . <video> <post-match start seconds> [<video> <start> ...]

Prints, at 4 Hz, each change of (screen, victory_header, card state), then the card's heading and message
scores frame by frame inside any card window, so the margins against the 0.80 and 0.70 thresholds are visible.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from scripts.analyze_video import sampled_frames                      # noqa: E402
from scripts.chrono_detector import ChronoDetector                     # noqa: E402
from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle       # noqa: E402

chrono = ChronoDetector.load(root / "profiles" / "16x9" / "chrono_templates.npz")
_wave, post, _hero = load_bundle(root / BUNDLE_RELATIVE)
args = sys.argv[2:]
for video, start in zip(args[0::2], args[1::2]):
    start = float(start)
    print(f"\n== {Path(video).name} post-match from t={start:.0f} s at 4 Hz")
    rows = []
    for t, frame in sampled_frames(Path(video), 4.0):
        if t < start:
            continue
        p = post.classify(frame)
        o = chrono.classify(frame)
        rows.append((t, p.screen, "victory_header" in p.markers, o.card, o.scores["card"], o.scores.get("available", -1.)))
    last = None
    for t, screen, header, card, heading, claim in rows:
        if (screen, header, card) != last:
            print(f"  t={t:6.2f} screen={screen:<14} victory_header={header!s:<5} card={card:<13} heading={heading:.2f}")
            last = (screen, header, card)
    cards = [r for r in rows if r[3] == "available"]
    print(f"  claimable-card samples: {len(cards)} of {len(rows)}")
    if cards:
        print(f"  card window {cards[0][0]:.2f}-{cards[-1][0]:.2f} s on screens {sorted({r[1] for r in cards})}; "
              f"heading min {min(r[4] for r in cards):.3f}, message min {min(r[5] for r in cards):.3f} "
              "(thresholds 0.80 and 0.70)")
