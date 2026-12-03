"""Feature #6 (Arcana Store): the runtime-grade card and badge readers. PURE, offline, NOT wired into the runtime yet. Sends nothing.

Three things are read from a 1920x1080 frame, each with a score and an explicit "not read" outcome (never a guess):
  * `badge_present`   the red card icon beside the ARCANA STORE label in the HUD. It is shown only while at least one Arcana
                      point is available and is absent at zero (read on both recordings: 0 red pixels when absent, 133 or more
                      when present), so the bot never opens an empty shop.
  * `read_cards`      the three card names in an open shop, by template correlation against the shipped reference bands
                      (`arcana_cards.npz`, built by `scripts/build_arcana_cards.py` from the owner's recordings).
  * `slot_point`      where a click on a slot would go (the centre of the card body). Unverified on the real game until stage B2.

A name is ACCEPTED only when its best score and its margin over the runner-up reach the gates below. The gates are derived from the
offline measurements (`docs/research/arcana_offline_recognition_assessment.md`: the lowest right score on settled frames with a hover
was 0.630 with a margin of 0.235) and are re-measured by `scripts/arcana_buyer_replay.py`; they are NOT the observer's thresholds and
change nothing in it. A name below the gates is "unread": the buyer holds, it does not pick the best of a bad read.
"""
import numpy as np

SLOT_LEFTS = (575, 840, 1105)          # left edge of the three card bodies (1920x1080)
CARD_WIDTH = 240
NAME_Y = (428, 468)
NAME_X_OFFSET, NAME_W = 10, 220
CLICK_Y = 580                          # inside the card body (rows 520 to 640)
BADGE_BOX = (185, 355, 226, 381)       # x0, y0, x1, y1
BADGE_MIN_PIXELS = 60                  # absent reads 0, present reads 133 or more
LABEL_BOX = (62, 362, 178, 380)        # the text of the ARCANA STORE label (white on a dark bar), left of the badge
LABEL_MIN_WHITE = 150                  # the label reads about 490 to 540 white pixels; a HUD-less red boss arena reads 0
NAME_MIN_SCORE = 0.60
NAME_MIN_MARGIN = 0.18
HIGHLIGHT_MIN = 225                    # a chosen card reaches 229 or more within a frame or two; the brightest hover seen was 217
BODY_Y = (520, 640)
BODY_X = (40, 200)
SCHEMA = 1
BUNDLE_RELATIVE = "profiles/16x9/arcana_cards.npz"


def _gray(frame):
    import cv2
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def badge_pixels(frame):
    x0, y0, x1, y1 = BADGE_BOX
    box = frame[y0:y1, x0:x1].astype(np.int16)
    return int(((box[:, :, 2] - box[:, :, 0] > 80) & (box[:, :, 2] > 170)).sum())


def badge_present(frame):
    return badge_pixels(frame) >= BADGE_MIN_PIXELS


def hud_label_present(frame):
    """The ARCANA STORE label is on screen: its text is white on a dark bar. Absent when the HUD is hidden (a cutscene) or the
    layout differs (the boss arena), where a red scene can fill the badge box for seconds (found on the B2 recording, D-A3-1)."""
    x0, y0, x1, y1 = LABEL_BOX
    return int((frame[y0:y1, x0:x1].min(axis=2) > 190).sum()) >= LABEL_MIN_WHITE


def badge_visible(frame):
    """The badge, accepted only with the label it belongs to beside it. This is what the planner and the buyer use."""
    return badge_present(frame) and hud_label_present(frame)


def name_band(frame, slot):
    x0 = SLOT_LEFTS[slot] + NAME_X_OFFSET
    return _gray(frame[NAME_Y[0]:NAME_Y[1], x0:x0 + NAME_W])


def slot_point(slot):
    return SLOT_LEFTS[slot] + CARD_WIDTH // 2, CLICK_Y


def name_scores(band, references):
    """{card id: best normalized correlation}; the middle of each reference band is searched for inside `band`."""
    import cv2
    out = {}
    for card, bands in references.items():
        best = -1.0
        for ref in bands:
            best = max(best, float(cv2.matchTemplate(band, ref[8:32, 30:190], cv2.TM_CCOEFF_NORMED).max()))
        out[card] = best
    return out


def best_and_margin(scores):
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    if not ranked:
        return None, -1.0, 0.0
    return ranked[0][0], ranked[0][1], (ranked[0][1] - ranked[1][1] if len(ranked) > 1 else ranked[0][1])


def read_slot_from_band(band, references):
    """(card id or None, score, margin). None means unread: below the gates, or no references."""
    best, score, margin = best_and_margin(name_scores(band, references))
    if best is None or score < NAME_MIN_SCORE or margin < NAME_MIN_MARGIN:
        return None, score, margin
    return best, score, margin


def read_slot(frame, slot, references):
    return read_slot_from_band(name_band(frame, slot), references)


def read_cards(frame, references):
    """Three (card id or None, score, margin) tuples, left to right."""
    return tuple(read_slot(frame, slot, references) for slot in range(3))


def slot_brightness(frame, slot):
    g = _gray(frame[BODY_Y[0]:BODY_Y[1], SLOT_LEFTS[slot] + BODY_X[0]:SLOT_LEFTS[slot] + BODY_X[1]])
    return float(np.median(g))


def highlighted(frame):
    """Three booleans: the card body is at or above the selection brightness. Evidence only: it lasts about half a second."""
    return tuple(slot_brightness(frame, slot) >= HIGHLIGHT_MIN for slot in range(3))


def load_cards(path):
    """{card id: [band, ...]} from the shipped bundle, or {} when it is missing or from another schema (readers then report unread)."""
    try:
        with np.load(path) as bundle:
            if int(bundle["schema"]) != SCHEMA:
                return {}
            return {key[len("card_"):]: [b for b in bundle[key]] for key in bundle.files if key.startswith("card_")}
    except (OSError, KeyError, ValueError):
        return {}
