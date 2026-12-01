"""Feature #7 Phase D (offline proposal): a read-only Blood Hunt lobby detector that does not need WAVE_CHRONO.

Not imported by the runtime. No capture or input. It reads only the six lobby templates from the shipped
`chrono_templates.npz` (the file ships in every build whether or not Chrono is enabled), so a startup that must
recognise the lobby never has to construct the full Chrono detector (reward card search, event page, popup).

It uses the same templates, boxes, masks and thresholds as `ChronoDetector.classify`, so its answers are the same:

    lobby         lobby_event, blood_hunt, nightmare and start all >= 0.80 (each within a 4 px margin)
    solo_verified lobby and team_solo >= 0.90 and autofill_off >= 0.95

What it does NOT verify (needs gaming-PC evidence, see docs/research/startup_screen_design.md): that the difficulty
reads Nightmare 1 rather than another level, that the Start button is active rather than searching or disabled,
and the lobby with an overlay (MATCH FOUND!, popups) drawn over it.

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

LOBBY_KEYS = ("lobby_event", "blood_hunt", "nightmare", "start")      # all required for `lobby`
SOLO_KEYS = ("team_solo", "autofill_off")                             # both required for `solo_verified`
KEYS = LOBBY_KEYS + SOLO_KEYS
LOBBY_THRESHOLD = .80
SOLO_THRESHOLDS = {"team_solo": .90, "autofill_off": .95}
PREFILTER = .60                               # crop score below this cannot be a lobby (measured gap to exact <= 0.10)
MARGIN = 4                                    # same search margin as ChronoDetector.fixed()
SCALE_NUM, SCALE_DEN = 1280, 1920             # 16:9 frame -> the 1280x720 coordinates the boxes use


@dataclass(frozen=True)
class LobbyObservation:
    lobby: bool
    solo_verified: bool
    scores: dict                 # only the templates actually evaluated (the test stops at the first failure)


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
        return LobbyObservation(True, solo, scores)
