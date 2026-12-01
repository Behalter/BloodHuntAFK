"""Feature #7 Phase D (offline proposal): a read-only, DIFFICULTY-AGNOSTIC Blood Hunt lobby detector that does not need
WAVE_CHRONO.

Not imported by the runtime. No capture or input. It reads only the six lobby templates from the shipped
`chrono_templates.npz` (the file ships in every build whether or not Chrono is enabled), so a startup that must
recognise the lobby never has to construct the full Chrono detector (reward card search, event page, popup).

The game must keep whatever Nightmare difficulty the user selected, and the core bot must work whether or not a
Chrono Rush event is running, so NOTHING HERE DEPENDS ON THE DIFFICULTY OR THE EVENT:

    lobby         blood_hunt and start both >= 0.80 (each within a 4 px margin): the Blood Hunt mode name is
                  showing and an idle Start control is present
    solo_verified lobby and team_solo >= 0.90 and autofill_off >= 0.95 (the party and matchmaking state)

Two shipped templates are calibrated on the Nov 28 recordings and are scored only as INFORMATION, after the
decision, and never required:

    event_icon         the Chrono Rush event icon (`lobby_event`) matched (>= 0.80). True is evidence that an event
                       is live. False is NOT evidence that it is not: on the recordings the icon scores 0.000 on
                       the frame where the lobby first fades in, and 0.796 to 0.805 at the edges of a lobby that
                       the event is live in. It is the least stable lobby template.
    calibrated_label   the difficulty label template, which literally reads "NIGHTMARE 1", matched (>= 0.80):

    calibrated_label   the "NIGHTMARE 1"-calibrated label matched (>= 0.80). False does NOT mean another
                       difficulty (a heavier digit or a different frame can also lower it), and True does not
                       prove one. The bot must not claim a particular difficulty was verified.

`ChronoDetector.lobby` additionally requires the icon and the label, so `matches_chrono()` reproduces its answer
exactly; the existing Chrono behavior is untouched.

What it does NOT verify (needs gaming-PC evidence, see docs/research/startup_screen_design.md): that the Start
control is actionable rather than searching or disabled (the template is the idle START button, a light button
with dark text), the lobby under an overlay (MATCH FOUND!, popups), another difficulty, and the 16:10 profile.

Three modes:
  exact  normalises the whole frame to 1280x720 like ChronoDetector (identical pixels); the reference answer
  crops  resizes only the lobby boxes (about 10x cheaper) but its scores differ from `exact` by up to 0.10
         (0.20 for team_solo) on the recordings, so it is never used to ACCEPT a lobby
  auto   (recommended) crops as a prefilter that rejects only when a lobby template scores below PREFILTER,
         then `exact` decides every frame that survives; most non-lobby frames cost the crop price only
"""
from dataclasses import dataclass

import cv2
import numpy as np

from scripts.chrono_detector import REFERENCES, find, mask, normalize

LOBBY_KEYS = ("blood_hunt", "start")                                   # all required for `lobby`; no difficulty, no event
EVENT_KEY = "lobby_event"                                              # informational only: the Chrono event icon
SOLO_KEYS = ("team_solo", "autofill_off")                             # both required for `solo_verified`
LABEL_KEY = "nightmare"                                               # informational only: reads "NIGHTMARE 1"
KEYS = LOBBY_KEYS + SOLO_KEYS + (EVENT_KEY, LABEL_KEY)
LOBBY_THRESHOLD = .80
SOLO_THRESHOLDS = {"team_solo": .90, "autofill_off": .95}
LABEL_THRESHOLD = .80                                                 # the threshold ChronoDetector applies to it
PREFILTER = .60                               # crop score below this cannot be a lobby (measured gap to exact <= 0.10)
MARGIN = 4                                    # same search margin as ChronoDetector.fixed()
SCALE_NUM, SCALE_DEN = 1280, 1920             # 16:9 frame -> the 1280x720 coordinates the boxes use


@dataclass(frozen=True)
class LobbyObservation:
    lobby: bool                  # difficulty-agnostic
    solo_verified: bool          # difficulty-agnostic
    scores: dict                 # only the templates actually evaluated (the test stops at the first failure)
    calibrated_label: bool = False    # the "NIGHTMARE 1"-calibrated label matched; information only
    event_icon: bool = False          # the Chrono event icon matched; information only (absence proves nothing)

    def matches_chrono(self):
        """(lobby, solo_verified) as ChronoDetector would report them: it also requires the calibrated label."""
        both = self.event_icon and self.calibrated_label
        return (self.lobby and both, self.solo_verified and both)


class LobbyDetector:
    def __init__(self, templates):
        if set(templates) != set(KEYS):
            raise ValueError("Incomplete lobby references")
        self.templates = {}
        for name in KEYS:
            _, (x, y, x2, y2), kind = REFERENCES[name]
            a = templates[name]
            if (a.dtype != np.uint8 or a.shape != (y2 - y, x2 - x) or float(a.std()) < 8
                    or (kind != "gray" and not np.all((a == 0) | (a == 255)))):
                raise ValueError(f"Invalid lobby template: {name}")
            self.templates[name] = a.copy()

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as data:
            missing = [k for k in KEYS if k not in data.files]
            if missing:
                raise ValueError(f"Chrono bundle lacks lobby templates: {missing}")
            return cls({k: data[k] for k in KEYS})

    def _box(self, name):
        _, (x, y, x2, y2), kind = REFERENCES[name]
        return (x - MARGIN, y - MARGIN, x2 + MARGIN, y2 + MARGIN), kind

    def _score_exact(self, image, name):
        box, kind = self._box(name)
        return find(image, self.templates[name], box, kind)[0]

    def _score_crop(self, frame, name):
        (x, y, x2, y2), kind = self._box(name)
        h, w = frame.shape[:2]
        fx, fy = w / SCALE_NUM, h / (SCALE_NUM * 9 / 16)
        gx0, gy0, gx1, gy1 = int(x * fx), int(y * fy), int(round(x2 * fx)), int(round(y2 * fy))
        patch = cv2.resize(frame[gy0:gy1, gx0:gx1], (x2 - x, y2 - y), interpolation=cv2.INTER_AREA)
        view = mask(patch, kind)
        template = self.templates[name]
        if any(a < b for a, b in zip(view.shape, template.shape)):
            return -1.
        return float(cv2.matchTemplate(view, template, cv2.TM_CCOEFF_NORMED).max())

    def classify(self, frame, mode="auto"):
        if mode not in ("exact", "crops", "auto"):
            raise ValueError("mode must be exact, crops or auto")
        if mode == "auto":
            if frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8:
                raise ValueError("Expected uint8 BGR game frame")
            for name in LOBBY_KEYS:
                guess = self._score_crop(frame, name)
                if guess < PREFILTER:
                    return LobbyObservation(False, False, {name: guess})
            mode = "exact"
        if mode == "exact":
            image = normalize(frame)
            score = lambda name: self._score_exact(image, name)
        else:
            if frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8:
                raise ValueError("Expected uint8 BGR game frame")
            if abs(frame.shape[1] / frame.shape[0] - 16 / 9) > .02:
                raise ValueError("Expected approximately 16:9 game frame")
            score = lambda name: self._score_crop(frame, name)
        scores = {}
        for name in LOBBY_KEYS:
            scores[name] = score(name)
            if scores[name] < LOBBY_THRESHOLD:
                return LobbyObservation(False, False, scores)
        solo = True
        for name in SOLO_KEYS:
            scores[name] = score(name)
            solo = solo and scores[name] >= SOLO_THRESHOLDS[name]
            if not solo:
                break
        scores[EVENT_KEY] = score(EVENT_KEY)                          # information only, after the decision
        scores[LABEL_KEY] = score(LABEL_KEY)
        return LobbyObservation(True, solo, scores, scores[LABEL_KEY] >= LABEL_THRESHOLD,
                                scores[EVENT_KEY] >= LOBBY_THRESHOLD)
