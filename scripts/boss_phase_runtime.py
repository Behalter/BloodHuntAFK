"""Runtime wrapper for the guarded boss-phase recognition path (BUG-002). EXPERIMENTAL, default OFF.

Used only when the setting WAVE_BOSS_PHASE is on. It never decides anything except to upgrade ONE
specific result: a frame the standard detector left with an UNKNOWN phase becomes COMBAT, and only when
ALL of these hold:

  * the post-match classifier sees nothing (no screen label and no markers), so this can never create
    the conflicting-evidence stop that a results screen with a combat phase would;
  * the F icon is classifiable (the Rune state comes from the existing F-icon reading, unchanged);
  * the "Phase" word cue reaches the existing 0.88 header threshold;
  * independent boss-panel evidence agrees: the panel outline (which excludes the portrait-ring zone)
    AND the portrait ring itself.

Every other result is returned untouched, so preparation, ending, victory, post-match and ordinary
combat recognition are exactly as before. There is no ability input and no change to the Rune, stun,
pause/resume, focus-loss or closeout logic. Scores are computed lazily and short-circuit: the cheap
Phase cue first, the boss-panel cues only if it passes, and each cue stops at the first embedded
template that reaches its threshold. Any error disables the path for the rest of the session and is
reported once; it never propagates.
"""
from dataclasses import replace

import numpy as np

from bloodhunt.wave_state import Phase, Rune
from scripts import boss_phase_candidate as cue_module
from scripts import boss_phase_guard as guard_module
from scripts import boss_phase_templates
from scripts.analyze_video import rune_detail


def _as_list(value):
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _best(scores, threshold):
    """Best score over lazily evaluated templates, stopping at the first one that reaches `threshold`."""
    best = None
    for compute in scores:
        value = compute()
        best = value if best is None else max(best, value)
        if best >= threshold:
            break
    return best


class BossPhaseCue:
    def __init__(self, on_error=None, text_templates=None, panel_template=None):
        self.texts = _as_list(text_templates if text_templates is not None else boss_phase_templates.text_templates())
        self.panels = _as_list(panel_template if panel_template is not None else boss_phase_templates.panel_templates())
        self.on_error = on_error
        self.disabled = False
        self.upgrades = 0

    def apply(self, detection, screen, image, f_glyph):
        """-> (detection, info). `info` is None when the path did not look at the frame, otherwise a dict
        of the scores it computed (None for any it skipped) and whether it upgraded the phase."""
        if self.disabled or detection.phase is not Phase.UNKNOWN:
            return detection, None
        try:
            if screen.screen != "unknown" or screen.markers:
                return detection, None
            if not isinstance(image, np.ndarray) or f_glyph is None:
                return detection, None
            rune, _ = rune_detail(image, f_glyph)
            info = {"cue": None, "panel": None, "ring": None, "applied": 0}
            if rune is Rune.UNKNOWN:
                return detection, info
            region = cue_module._region(image)
            info["cue"] = _best([lambda t=t: cue_module.score_region(region, t) for t in self.texts],
                                cue_module.THRESHOLD)
            if info["cue"] < cue_module.THRESHOLD:
                return detection, info
            band = guard_module.band(image)
            info["panel"] = _best([lambda t=t: guard_module.panel_score(band, t) for t in self.panels],
                                  guard_module.PANEL_THRESHOLD)
            if info["panel"] < guard_module.PANEL_THRESHOLD:
                return detection, info
            info["ring"] = guard_module.ring_score(band)
            if info["ring"] < guard_module.RING_THRESHOLD:
                return detection, info
            info["applied"] = 1
            self.upgrades += 1
            return replace(detection, phase=Phase.COMBAT, rune=rune), info
        except Exception as exc:
            self.disabled = True
            if self.on_error is not None:
                try:
                    self.on_error(f"boss-phase recognition disabled: {type(exc).__name__}")
                except Exception:
                    pass
            return detection, None
