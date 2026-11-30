"""Combat-specific guard for the boss-phase "Phase" cue (BUG-002).

The "Phase" word is shown during preparation as well as combat, so on its own it only says the
gameplay HUD is up. This module supplies independent evidence that a BOSS FIGHT is under way,
without relying on the preparation banner: the boss panel at the top centre of the screen.

In boss combat the top centre shows an ornate boss panel (a winged frame holding a health and
shield bar, the boss portrait in a white ring with a countdown, the boss name and an HP line). In
preparation it shows the "<boss> INCOMING" banner and a countdown and no panel. The panel frame and
the portrait ring look the same for every boss; only the bar fill colours change as the boss takes
damage (orange/blue, then green/purple, ...), which is why a fill-colour bar detector does not work.

Two cues, both colour-independent:
  panel  - an edge template of the panel frame, built from boss-combat frames
  ring   - the contrast of the white portrait ring (needs no template)

NOT WIRED INTO THE RUNTIME unless the feature setting WAVE_BOSS_PHASE is on (see
bloodhunt/wave_runtime.py); the thresholds are new features' own, chosen from the measured gap
between boss frames and every other frame class, and no existing global threshold is changed.
"""
import cv2
import numpy as np

BAND = (520, 60, 1400, 200)          # x0, y0, x1, y1 of the top-centre band at 1920x1080
PANEL = (40, 25, 840, 105)           # the panel frame region inside the band
PANEL_PAD = 6
RING_CENTER = (440, 53)              # inside the band: screen (960, 113)
RING_EXCLUDE = 34                    # the panel outline ignores this radius around the ring, so the
                                     # panel and ring cues rest on disjoint evidence
PANEL_THRESHOLD = 0.15               # independent splits: boss frames scored >= 0.27, every other frame <= 0.06
                                     # (a new cue's own threshold, set mid-gap; no existing threshold changes)
RING_THRESHOLD = 50.0                # boss frames scored >= 93; every other frame <= 29


def band(frame):
    if frame.ndim != 3 or frame.shape[2] != 3 or frame.shape[:2] != (1080, 1920):
        raise ValueError("Expected a 1920x1080 BGR frame")
    x0, y0, x1, y1 = BAND
    return frame[y0:y1, x0:x1]


def panel_edges(band_img):
    """Edge map of the band with the portrait-ring zone removed (that evidence belongs to ring_score)."""
    gray = cv2.GaussianBlur(cv2.cvtColor(band_img, cv2.COLOR_BGR2GRAY), (3, 3), 0)
    edges = cv2.Canny(gray, 60, 150)
    cv2.circle(edges, RING_CENTER, RING_EXCLUDE, 0, -1)
    return edges


def build_panel_template(bands, fraction=0.8):
    """Consensus edge template of the panel frame from boss-combat bands (edges present in at
    least `fraction` of them). Raises if it is not a plausible frame outline."""
    if not bands:
        raise ValueError("Need at least one frame")
    x0, y0, x1, y1 = PANEL
    stack = np.stack([panel_edges(b) > 0 for b in bands])
    template = ((stack.mean(axis=0) >= fraction)[y0:y1, x0:x1]).astype(np.uint8) * 255
    density = np.count_nonzero(template) / template.size
    if not .005 < density < .30:
        raise ValueError(f"Implausible panel template (edge density {density:.3f})")
    return template


def panel_score(band_img, template):
    x0, y0, x1, y1 = PANEL
    region = panel_edges(band_img)[y0 - PANEL_PAD:y1 + PANEL_PAD, x0 - PANEL_PAD:x1 + PANEL_PAD]
    result = cv2.matchTemplate(region, template, cv2.TM_CCOEFF_NORMED)
    return float(np.nan_to_num(result.max(), nan=0.0))


def ring_score(band_img):
    """Peak contrast of the white portrait ring over its surroundings (grey levels)."""
    gray = cv2.cvtColor(band_img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    cx, cy = RING_CENTER
    angles = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    profile = {}
    for r in range(14, 30):
        xs = np.clip((cx + r * np.cos(angles)).astype(int), 0, band_img.shape[1] - 1)
        ys = np.clip((cy + r * np.sin(angles)).astype(int), 0, band_img.shape[0] - 1)
        profile[r] = float(np.median(gray[ys, xs]))
    return max(profile[r] - 0.5 * (profile[r - 5] + profile[r + 5]) for r in range(19, 24))


def guard_present(panel, ring, mode="panel"):
    """Is a boss panel on screen? `mode`: panel, ring, both (AND) or either (OR)."""
    p = panel is not None and panel >= PANEL_THRESHOLD
    r = ring is not None and ring >= RING_THRESHOLD
    if mode == "panel":
        return p
    if mode == "ring":
        return r
    if mode == "both":
        return p and r
    if mode == "either":
        return p or r
    raise ValueError("mode must be panel, ring, both or either")


def apply_guarded(baseline_phase, cue_score, rune_known, panel, ring=None, mode="panel",
                  cue_threshold=0.88):
    """Upgrade only an UNKNOWN phase, and only when the Phase cue AND independent boss-panel
    evidence agree and the F icon is classifiable. Everything else, including preparation,
    ending and post-match, is returned untouched. No ability input."""
    if (baseline_phase == "unknown" and rune_known and cue_score >= cue_threshold
            and guard_present(panel, ring, mode)):
        return "combat"
    return baseline_phase
