"""Offline prototype: a boss-independent "Phase" word cue for gameplay-HUD presence (BUG-002).

PROTOTYPE, NOT WIRED INTO THE RUNTIME. Nothing imports this module; it exists so the
experiment is reproducible and testable. See docs/research/boss_phase_experiment.md.

Why: the objective line at the top left reads "Phase (n/5): <objective>" on every gameplay
screen. The existing header route matches a 58x20 crop dominated by the icon to the left of
the word, and the boss-objective route matches boss-specific pixels, so boss phases (a boss
portrait instead of the wave icon, a boss name in the objective) score poorly. The word
"Phase" itself is identical everywhere, so this cue looks only at that word.

What it is NOT: a phase classifier. The word is shown during preparation, combat and the match
ending alike, so the cue only says "the gameplay HUD is on screen". Telling preparation, ending
and victory apart stays with the existing, earlier checks (incoming banner, ending banner,
victory); `apply_candidate` therefore only ever upgrades an UNKNOWN phase to combat, requires a
classifiable F icon, and never overrides any other result. It says nothing about ability
availability (that stays with the F-icon and stun detectors).

The 0.88 threshold is the existing header threshold, deliberately not lowered.
"""
import cv2
import numpy as np

from scripts.analyze_video import light_text

BOX = (64, 73, 114, 90)        # x0, y0, x1, y1 of the word "Phase" at 1920x1080
PAD = 5                        # search tolerance in pixels
MARGIN = 8                     # extra context so the local-contrast blur is exact at the edges
THRESHOLD = 0.88               # the existing header threshold; never lowered
LUMA_MIN, CONTRAST_MIN, BLUR = 175, 35, 15


def _region(frame):
    """Search region plus margin, from a 1920x1080 BGR frame."""
    if frame.ndim != 3 or frame.shape[2] != 3 or frame.shape[:2] != (1080, 1920):
        raise ValueError("Expected a 1920x1080 BGR frame")
    x0, y0, x1, y1 = BOX
    m = PAD + MARGIN
    return frame[y0 - m:y1 + m, x0 - m:x1 + m]


def contrast_mask(region):
    """Bright pixels that are also clearly brighter than their surroundings: robust to bright or
    colourful backgrounds that make a plain brightness threshold count background as text."""
    gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY).astype(np.float32)
    local = cv2.blur(gray, (BLUR, BLUR))
    return np.where((gray > LUMA_MIN) & (gray - local > CONTRAST_MIN), 255, 0).astype(np.uint8)


MASKS = {"light": light_text, "contrast": contrast_mask}


def _search(mask):
    return mask[MARGIN:-MARGIN, MARGIN:-MARGIN]


def build_template(frames, fraction=0.8):
    """Consensus template from clean 1920x1080 gameplay frames; see build_template_from_regions."""
    return build_template_from_regions([_region(f) for f in frames], fraction)


def build_template_from_regions(regions, fraction=0.8):
    """Consensus template per mask from clean gameplay regions (pixels on in at least `fraction`
    of them). Returns {mask name: uint8 template}. Raises if a template is not a plausible glyph
    (8-85% foreground, the same sanity rule the existing templates use)."""
    if not regions:
        raise ValueError("Need at least one frame")
    x0, y0, x1, y1 = BOX
    out = {}
    for name, fn in MASKS.items():
        stack = np.stack([fn(r) > 0 for r in regions])
        keep = (stack.mean(axis=0) >= fraction)[PAD + MARGIN:PAD + MARGIN + (y1 - y0),
                                                PAD + MARGIN:PAD + MARGIN + (x1 - x0)]
        template = keep.astype(np.uint8) * 255
        density = np.count_nonzero(template) / template.size
        if not .08 < density < .85:
            raise ValueError(f"Implausible {name} template (foreground {density:.2f})")
        out[name] = template
    return out


def score_region(region, templates):
    """Best normalized correlation over both masks for a margin region (see _region)."""
    best = 0.
    for name, fn in MASKS.items():
        result = cv2.matchTemplate(_search(fn(region)), templates[name], cv2.TM_CCOEFF_NORMED)
        best = max(best, float(np.nan_to_num(result.max(), nan=0.0)))
    return best


def score(frame, templates):
    return score_region(_region(frame), templates)


def apply_candidate(baseline_phase, cue_score, rune_known, threshold=THRESHOLD):
    """Upgrade only an unknown phase, only with a classifiable F icon and a cue at threshold.
    Every other baseline result, including preparation, ending and post-match, is returned
    untouched, so the existing precedence between phases is preserved by construction."""
    if baseline_phase == "unknown" and rune_known and cue_score >= threshold:
        return "combat"
    return baseline_phase
