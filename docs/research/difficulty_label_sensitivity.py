"""Feature #7: how much of two existing templates is the Nightmare difficulty digit, and how far does the match
score fall if only that digit changes? A SIMULATION on the shipped templates, not evidence from other difficulties.

  python -I docs/research/difficulty_label_sensitivity.py <repo root>

The shipped `chrono_templates.npz` template `nightmare` (lobby difficulty label) and `wave_templates.npz` template
`post_hero_mode` (the hero-selection marker) both end in the digit of "NIGHTMARE 1". The script finds the last
glyph (the digit) in each template, then scores the template against copies in which ONLY that glyph is altered:
blanked, replaced by a brighter wider block (a stand-in for a heavier digit), and with its contrast inverted. Scores
are normalized cross correlation, as the detectors use. Real digits will differ; this brackets the effect.
Real frames at other difficulties (gaming-PC evidence) are the only proof.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

repo = Path(sys.argv[1])
chrono = np.load(repo / "profiles" / "16x9" / "chrono_templates.npz")
wave = np.load(repo / "profiles" / "16x9" / "wave_templates.npz")
TARGETS = {
    "lobby difficulty label (chrono 'nightmare')": (chrono["nightmare"], .80),
    "hero-selection marker (post 'hero_mode')": (wave["post_hero_mode"], .85),
}


def last_glyph(a):
    """Columns of the last contiguous ink run (the digit): column contrast above a fraction of the maximum."""
    contrast = a.astype(float).std(axis=0)
    ink = contrast > .45 * contrast.max()
    end = len(ink) - 1
    while end > 0 and not ink[end]:
        end -= 1
    start = end
    while start > 0 and ink[start - 1]:
        start -= 1
    return start, end + 1


def score(a, b):
    return float(cv2.matchTemplate(a, b, cv2.TM_CCOEFF_NORMED)[0, 0])


for name, (tpl, threshold) in TARGETS.items():
    tpl = np.asarray(tpl, np.uint8)
    h, w = tpl.shape
    s, e = last_glyph(tpl)
    background = int(np.median(tpl))
    print(f"\n{name}: template {w}x{h}px, threshold {threshold}; last glyph = columns {s}..{e} "
          f"({e - s} px, {100 * (e - s) / w:.1f}% of the width)")
    variants = {}
    blank = tpl.copy(); blank[:, s:e] = background
    variants["digit blanked"] = blank
    wide = tpl.copy(); wide[:, s:min(w, e + (e - s))] = int(tpl.max() * .85)
    variants["digit replaced by a wider bright block"] = wide
    inv = tpl.copy(); inv[:, s:e] = (255 - tpl[:, s:e].astype(int)).clip(0, 255).astype(np.uint8)
    variants["digit contrast inverted"] = inv
    shifted = tpl.copy(); shifted[:, s:e] = np.roll(tpl[:, s:e], 3, axis=1)
    variants["digit shifted 3 px (a different shape of similar weight)"] = shifted
    print(f"  unchanged: {score(tpl, tpl):.3f}")
    for label, altered in variants.items():
        v = score(tpl, altered)
        print(f"  {label}: {v:.3f}  ({'above' if v >= threshold else 'BELOW'} the {threshold} threshold)")
