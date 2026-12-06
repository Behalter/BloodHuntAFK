"""Lobby-origin storage handling for the Chrono claim sequence (BUG-008): the screen gates and the step list.

EXPERIMENTAL, default OFF (setting WAVE_CHRONO_LOBBY_SMELT). Nothing here sends input and nothing here is used
unless that setting is on. It supplies two things to the existing guarded storage-full routine:

  * compose(): the SAME routine steps as the results-screen routine, entered from the lobby: the profile's one
    lobby entry step (the lobby PREPARE) followed by the routine's own steps 2 to 13. The steps are not copied. The
    only differences are annotations: screens that must be positively recognised before or after a step. The blind
    "Confirm smelt" click is left out (see below). If any step the plan needs is missing or renamed, compose()
    returns None and the feature stays unavailable.
  * LobbyGates / GateVerifier: positive recognition of those screens, so that no destructive click rests on a fixed
    delay or an assumed layout. Anything not recognised stops the routine (no retry, no further click).

Gates (all at 1920x1080; the frame is resized to that if the screen is another 16:9 size, which can lower scores and
only ever makes the gates refuse): hero page, forge page, gear filter dialog, SELECT ALL / DESELECT ALL label, an
enabled SMELT button, the overview page, and a read-back of the rating typed in the filter box (digit glyphs; the text
cursor is ignored), and a read-back of the APPLIED rating in the reopened filter's heading (red digits).

Known limits, kept explicit:
  * No reference exists for the smelt confirmation dialog (Legendary gear) or for the ACQUIRED rewards overlay. The
    lobby routine therefore never clicks the confirm spot. If a dialog or overlay stands in the way, the next
    positively verified screen (the overview page) never appears and the routine stops. Legendary smelting from the
    lobby is unsupported until a frame is supplied.
  * Gates prove what is on screen, not that gear was actually destroyed (BUG-004 is outstanding).
  * The gate crops come from owner screenshots at 1920x1080 and are validated offline only.
"""
import time
from pathlib import Path

import cv2
import numpy as np

CANON = (1920, 1080)
BOX_ROI = (1148, 522, 58, 32)        # inside the SHOW RATING box; excludes its border
GLYPH = (10, 16)                     # normalised digit size (w, h)
TEXT_LEVEL = 170                     # box text is bright on a dark box
MIN_GLYPH_WIDTH = 4                  # narrower bright components are the text cursor
MAX_DIGITS = 4                       # a fifth digit is drawn clipped by the box edge and is not read
DIGIT_MIN_SCORE = 0.85
DIGIT_MIN_MARGIN = 0.05
HEAD_ROI = (570, 516, 150, 44)       # the red number in "SHOW RATING n OR BELOW" (the APPLIED rating) in the filter
APPLIED_RATING_CHECK = False         # off: the heading check (reopen the filter, read the heading) belongs to BUG-009
HEAD_MAX_DIGITS = 5                  # the heading is not clipped: the default 11250 reads in full
HEAD_HEIGHT = (14, 24)               # a digit's height in pixels; anything else red is not a digit
SMELT_LABEL_ROI = (1265, 846, 80, 38)
SMELT_DARK_LEVEL = 90
SMELT_DARK_FRACTION = 0.05           # enabled label is dark on bright yellow (0.11 measured); disabled has none

# name -> (roi on the 1920x1080 frame, minimum score, search margin in pixels)
GATES = {
    "hero_nav":     ((432, 24, 66, 28), 0.93, 12),
    "forge_nav":    ((545, 24, 52, 28), 0.93, 12),
    "scrap_tab":    ((410, 76, 50, 24), 0.93, 12),
    "filter_title": ((840, 172, 250, 62), 0.93, 12),
    "select_label":   ((160, 904, 150, 38), 0.90, 4),
    "deselect_label": ((160, 904, 150, 38), 0.90, 4),
    "smelt_label":  (SMELT_LABEL_ROI, 0.90, 6),
    "overview_nav": ((300, 22, 100, 34), 0.93, 12),
    "play_now":     ((1222, 946, 310, 48), 0.93, 12),
}
# a named screen is the conjunction of its parts
SCREENS = {
    "hero_page": ("hero_nav",),
    "forge_page": ("forge_nav", "scrap_tab"),
    "gear_filter": ("filter_title",),
    "select_all": ("forge_page", "select_label"),
    "deselect_all": ("forge_page", "deselect_label"),
    "overview_page": ("overview_nav", "play_now"),
}
DIGITS = "0123456789"

# the shared routine's steps by name, in order (results-origin step 1, "Prepare", is replaced by the lobby entry)
SHARED_ORDER = ("Forge tab", "Filter", "Rating box", "Type rating", "Confirm", "Select all", "Smelt",
                "Confirm smelt", "Dismiss rewards", "Overview tab", "Play now", "Start")
HERO_WITHIN = 10.0                   # ceiling for the lobby PREPARE to reach the hero page
STEP_WITHIN = 6.0                    # ceiling for each later expected screen


def canonical(frame):
    if frame is None:
        return None
    if frame.shape[1] != CANON[0] or frame.shape[0] != CANON[1]:
        frame = cv2.resize(frame, CANON, interpolation=cv2.INTER_AREA)
    return frame


def _glyph(gray_crop):
    return cv2.resize(gray_crop, GLYPH, interpolation=cv2.INTER_AREA).astype(np.float32)


def _ncc(a, b):
    a = a - a.mean()
    b = b - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-6 else 0.0


def segment(frame):
    """The digit images in the rating box, left to right (text cursor and specks dropped)."""
    x, y, w, h = BOX_ROI
    gray = cv2.cvtColor(frame[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY)
    bw = (gray > TEXT_LEVEL).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    parts = [tuple(int(v) for v in stats[i]) for i in range(1, n)
             if stats[i][2] >= MIN_GLYPH_WIDTH and stats[i][3] >= 10]
    parts.sort(key=lambda s: s[0])
    return [_glyph(gray[t:t + hh, l:l + ww]) for l, t, ww, hh, _ in parts]


def segment_heading(frame):
    """The red digit images of the filter heading, left to right."""
    x, y, w, h = HEAD_ROI
    roi = frame[y:y + h, x:x + w].astype(int)
    b, g, r = roi[..., 0], roi[..., 1], roi[..., 2]
    mask = ((r > 150) & (g < 110) & (b < 110) & (r - g > 80)).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    parts = [tuple(int(v) for v in stats[i]) for i in range(1, n)
             if stats[i][2] >= MIN_GLYPH_WIDTH and HEAD_HEIGHT[0] <= stats[i][3] <= HEAD_HEIGHT[1]]
    parts.sort(key=lambda t: t[0])
    return [_glyph(mask[t:t + hh, l:l + ww] * 255) for l, t, ww, hh, _ in parts]


def heading_samples(frame):
    """Normalised digit images of a filter-heading frame, for building the heading digit templates."""
    return segment_heading(canonical(frame))


def glyph_samples(frame):
    """Normalised digit images of a box frame, for building the digit templates."""
    return segment(canonical(frame))


class LobbyGates:
    """Recognition of the lobby-route screens from the crops bundle."""
    def __init__(self, templates, glyphs, heading_glyphs=None):
        self.templates = templates      # name -> BGR crop
        self.glyphs = glyphs            # digit char -> normalised float image
        self.heading_glyphs = heading_glyphs or {}   # the same for the red heading digits (may lack some digits)

    @classmethod
    def load(cls, path):
        """The gates from the bundle at path, or None if it is missing, unreadable or incomplete."""
        try:
            data = np.load(Path(path), allow_pickle=False)
            templates = {n: data["g_" + n] for n in GATES}
            glyphs = {d: data["d_" + d].astype(np.float32) for d in DIGITS}
        except (OSError, ValueError, KeyError):
            return None
        heading = {d: data["h_" + d].astype(np.float32) for d in DIGITS if "h_" + d in data.files}
        for n, t in templates.items():
            if t.ndim != 3 or t.shape[2] != 3 or t.std() < 1.0:
                return None
        return cls(templates, glyphs, heading)

    def score(self, name, frame):
        (x, y, w, h), _, margin = GATES[name]
        x0, y0 = max(0, x - margin), max(0, y - margin)
        x1, y1 = min(CANON[0], x + w + margin), min(CANON[1], y + h + margin)
        window = frame[y0:y1, x0:x1]
        t = self.templates[name]
        if window.shape[0] < t.shape[0] or window.shape[1] < t.shape[1]:
            return 0.0
        return float(cv2.matchTemplate(window, t, cv2.TM_CCOEFF_NORMED).max())

    def part(self, name, frame):
        return self.score(name, frame) >= GATES[name][1]

    def smelt_enabled(self, frame):
        x, y, w, h = SMELT_LABEL_ROI
        gray = cv2.cvtColor(frame[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY)
        return self.part("smelt_label", frame) and float((gray < SMELT_DARK_LEVEL).mean()) >= SMELT_DARK_FRACTION

    def screen(self, name, frame):
        """True if the named screen is recognised on the (canonical) frame."""
        if name == "smelt_enabled":
            return self.smelt_enabled(frame)
        if name == "rating_box":
            raise ValueError("rating_box needs the expected rating; use read_rating")
        return all(self.screen(p, frame) if p in SCREENS else self.part(p, frame) for p in SCREENS[name])

    @staticmethod
    def _read(crops, glyphs, limit):
        if not crops or len(crops) > limit or len(glyphs) < 2:
            return None
        out = []
        for g in crops:
            scores = sorted(((_ncc(g, ref), d) for d, ref in glyphs.items()), reverse=True)
            best, runner = scores[0], scores[1]
            if best[0] < DIGIT_MIN_SCORE or best[0] - runner[0] < DIGIT_MIN_MARGIN:
                return None
            out.append(best[1])
        return "".join(out)

    def read_rating(self, frame):
        """The number in the rating box as a string, or None if any digit is not clearly recognised."""
        return self._read(segment(frame), self.glyphs, MAX_DIGITS)

    def read_heading(self, frame):
        """The APPLIED rating from the filter heading, or None. A digit with no heading template (9, as of the
        owner's frames) is never recognised, so such a rating is refused rather than guessed."""
        return self._read(segment_heading(frame), self.heading_glyphs, HEAD_MAX_DIGITS)

    def heading_digits(self):
        return set(self.heading_glyphs)


class GateVerifier:
    """What routines.run_guarded asks to confirm a screen: a fresh capture, then the named screens must all hold.
    `reason` explains the last failure for the log and the stop text."""
    def __init__(self, gates, screen, rating):
        self.gates = gates
        self.screen = screen
        self.rating = str(rating)
        self.reason = ""

    def check(self, names):
        try:
            frame = canonical(self.screen.grab())
        except Exception as exc:                      # a failed capture is a failed gate, never a pass
            self.reason = f"capture failed: {type(exc).__name__}"
            return False
        if frame is None:
            self.reason = "no frame"
            return False
        for name in names:
            if name == "rating_box":
                read = self.gates.read_rating(frame)
                if read != self.rating:
                    self.reason = f"rating box reads {read!r}, expected {self.rating!r}"
                    return False
                continue
            if name == "applied_rating":
                read = self.gates.read_heading(frame)
                if read != self.rating:
                    self.reason = f"filter heading (applied rating) reads {read!r}, expected {self.rating!r}"
                    return False
                continue
            if not self.gates.screen(name, frame):
                self.reason = f"{name} not recognised"
                return False
        self.reason = ""
        return True


def compose(entry, shared, rating_text, heading_digits=None, applied_check=APPLIED_RATING_CHECK):
    """The lobby-origin step list, or None if the plan can't be built safely.

    entry: the profile's lobby entry steps (exactly one click). shared: the profile's storage_full steps. The
    result is entry + the shared steps after the first, in order, with expected-screen annotations ("before" /
    "after" screen names, "within" seconds) and without the blind confirm click (its wait is added to SMELT's).
    The step dicts are copies; the profile is not modified.

    Applied-rating check (applied_check, off by default: BUG-009 owns it; the lobby route reuses the results
    routine's steps as they are, with the typed value read back from the box before CONFIRM): when on, after the
    first CONFIRM the plan reopens the filter (the same click as "Filter"), requires the heading to read the
    expected rating (the box text alone does not prove it was applied), and confirms again (the same value) before
    SELECT ALL. heading_digits, if given, is the set of digits the heading reader knows; with the check on, a
    rating using any other digit makes the plan unavailable. With the check off neither is used."""
    if not entry or len(entry) != 1 or "click" not in entry[0]:
        return None
    by_name = {}
    for s in shared[1:]:
        by_name.setdefault(s.get("name"), s)
    if tuple(s.get("name") for s in shared[1:]) != SHARED_ORDER:
        return None
    if not str(rating_text).isdigit() or len(str(rating_text)) > MAX_DIGITS:
        return None
    if applied_check and heading_digits is not None and not set(str(rating_text)) <= set(heading_digits):
        return None
    steps = [dict(entry[0], after=("hero_page",), within=HERO_WITHIN)]
    for name in SHARED_ORDER:
        s = dict(by_name[name])
        if name == "Confirm smelt":
            continue                                   # no dialog reference exists: never click that spot blind
        if name == "Forge tab":
            s.update(after=("forge_page",), within=STEP_WITHIN)
        elif name == "Filter":
            s.update(after=("gear_filter",), within=STEP_WITHIN)
        elif name == "Type rating":
            s.update(after=("rating_box",), within=3.0)
        elif name == "Confirm":
            s.update(after=("forge_page",), within=STEP_WITHIN)
            if applied_check:
                steps.append(s)
                steps.append(dict(by_name["Filter"], name="Reopen filter", after=("gear_filter", "applied_rating"),
                                  within=STEP_WITHIN))
                s = dict(by_name["Confirm"], name="Confirm applied", after=("forge_page",), within=STEP_WITHIN)
        elif name == "Select all":
            s.update(before=("select_all",), after=("deselect_all",), within=STEP_WITHIN)
        elif name == "Smelt":
            s.update(before=("forge_page", "deselect_all", "smelt_enabled"))
            s["wait"] = float(s["wait"]) + float(by_name["Confirm smelt"]["wait"])
        elif name == "Overview tab":
            s.update(after=("overview_page",), within=STEP_WITHIN + 4)
        elif name == "Play now":
            s.update(before=("overview_page",))
        steps.append(s)
    return steps


def wait_for(verifier, names, within, guard, poll=0.25, clock=time):
    """Poll until the named screens are recognised, up to `within` seconds; False if not, or the guard fails.
    `clock` supplies monotonic() and sleep() (the routine runner passes its own, so tests can fake time)."""
    end = clock.monotonic() + within
    while True:
        if not guard():
            return False
        if verifier.check(names):
            return True
        if clock.monotonic() >= end:
            return False
        clock.sleep(poll)
