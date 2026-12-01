"""Feature #6 (Arcana Store): OFFLINE prototype readers for the BLESSING SHOP screen. PURE image functions, input-free, NOT wired into
the runtime or the purchase controller, and they set no threshold: every reader returns SCORES and leaves any decision to the caller.

They exist so that the feasibility and the limits of reading the shop can be measured against recorded evidence
(scripts/arcana_recognition_assessment.py). They are not a recognizer that anything may rely on.

Geometry is for a 1920x1080 frame (the runtime's own normalization makes near-16:9 frames that size). Positions, crops and the
three-card layout were read from the owner's recordings; they are not assumed to hold at other resolutions.

  * title      the production `post_shop` marker, reused unchanged (scripts.post_match_detector).
  * names      normalized template correlation of each card's name band against reference bands per card id.
  * balance    normalized template correlation of the REMAINING digit against reference digit crops.
  * price      the ink and red share of the price box of each card (the digit has only ever been 1 in the evidence).
  * state      per-card brightness, yellow pixels and the name-band change: reading aids for telling a settled screen from an
               animation. They are measurements, not a gate.
"""
import numpy as np

SLOT_LEFTS = (575, 840, 1105)          # left edge of the three card bodies
NAME_Y = (428, 468)
NAME_X_OFFSET, NAME_W = 10, 220
BALANCE_SEARCH = (1006, 800, 1046, 844)        # x0, y0, x1, y1 around the REMAINING digit
BALANCE_CORE = (1012, 806, 1040, 838)
PRICE_BOX = (125, 690, 141, 718)               # x offset from the card's left edge, y0, x1 offset, y1
BODY_Y = (520, 640)
BODY_X = (40, 200)
FLARE_REGION = (560, 290, 1360, 740)           # x0, y0, x1, y1


def _gray(frame):
    import cv2
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def name_band(frame, slot):
    x0 = SLOT_LEFTS[slot] + NAME_X_OFFSET
    return _gray(frame[NAME_Y[0]:NAME_Y[1], x0:x0 + NAME_W])


def name_scores(band, references):
    """`references` maps card id -> list of reference bands. Returns {card id: best normalized correlation}. The middle of each
    reference band is searched for inside `band`, so a small shift is tolerated."""
    import cv2
    out = {}
    for card, bands in references.items():
        best = -1.0
        for ref in bands:
            best = max(best, float(cv2.matchTemplate(band, ref[8:32, 30:190], cv2.TM_CCOEFF_NORMED).max()))
        out[card] = best
    return out


def best_and_margin(scores):
    """The best key, its score and the margin over the runner-up (a plain description of the scores; no decision)."""
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    if not ranked:
        return None, -1.0, 0.0
    margin = ranked[0][1] - ranked[1][1] if len(ranked) > 1 else ranked[0][1]
    return ranked[0][0], ranked[0][1], margin


def balance_crop(frame):
    x0, y0, x1, y1 = BALANCE_CORE
    return _gray(frame[y0:y1, x0:x1])


def balance_search(frame):
    x0, y0, x1, y1 = BALANCE_SEARCH
    return _gray(frame[y0:y1, x0:x1])


def balance_scores_from_window(window, digit_references):
    """`digit_references` maps a digit (as a string) -> list of core crops. Each core crop is searched for inside the search window."""
    import cv2
    out = {}
    for digit, crops in digit_references.items():
        out[digit] = max(float(cv2.matchTemplate(window, c, cv2.TM_CCOEFF_NORMED).max()) for c in crops)
    return out


def balance_scores(frame, digit_references):
    return balance_scores_from_window(balance_search(frame), digit_references)


def price_state(frame, slot):
    """(ink, red share) of the price box of a card: `ink` is the share of dark pixels, `red` the share of red-dominant pixels."""
    x0, y0, x1, y1 = PRICE_BOX
    left = SLOT_LEFTS[slot]
    box = frame[y0:y1, left + x0:left + x1].astype(np.int32)
    dark = float((box.max(axis=2) < 110).mean())
    red = float(((box[:, :, 2] - box[:, :, 0]) > 60).mean())
    return dark, red


def body_medians(frame):
    g = _gray(frame[BODY_Y[0]:BODY_Y[1], SLOT_LEFTS[0]:SLOT_LEFTS[2] + 240])
    return [float(np.median(g[:, SLOT_LEFTS[s] - SLOT_LEFTS[0] + BODY_X[0]:SLOT_LEFTS[s] - SLOT_LEFTS[0] + BODY_X[1]])) for s in range(3)]


def yellow_pixels(frame):
    x0, y0, x1, y1 = FLARE_REGION
    reg = frame[y0:y1, x0:x1].astype(np.int16)
    return int(((reg[:, :, 2] > 220) & (reg[:, :, 1] > 190) & (reg[:, :, 0] < 110)).sum())


def name_strip(frame):
    return _gray(frame[NAME_Y[0] - 3:NAME_Y[1] + 2, SLOT_LEFTS[0]:SLOT_LEFTS[2] + 240 - 10]).astype(np.float32)
