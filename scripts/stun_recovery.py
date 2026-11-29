"""Offline-calibrated ability HUD observations and recovery decisions.

No capture, Windows calls, input, or reward logic. Reference masks are from
1280x720 normalization of the Nov 28 Kingpin recording (label reference,
27.75s disabled Q and 28.50s normal Q keycap). They are compiled Python
constants so source/frozen validation can exercise the same data.
"""
from dataclasses import dataclass
from math import isfinite
import cv2
import numpy as np

_PACKED = {
    'label': ((32, 105),
        '00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000ff00000000000000000000e000ffe0000000000000000000f800fff00000000000000000007c007ffc3c00000000000000003e003ffe1e00000000000000001f001f1f0f00000000000000000f800f8f87800000000000000007c007c7c3e00000000000000001e003f007fcf9f3ff0ffe0ff07ff000fc03fe7cf9ffc7ff0ffc3ff8003f01ff3e7cfff3ffc7ff3ffc000fc0ff9f3e7ff9ffe7cf9ffe0003f01e0f9f3e7cf9f3e7cf9f0000fc0f07cf9f3e7cf9f3e7cf80003f0783e7cf9f3e7cf9f3e7c0000fc3c1f3e7cf9f3e7ff9f3e003c3e1e0f9f3e7cf9f3ffcf9f001f1f0f07cf9f3e7cf8ffc7cf800f0f8783e7cf9f3e7cf003e7c007ffc3e1f3e7cf9f3e7c01f3e003ffe1fcfff3e7cf9f3ff8fff001fff0fe3ff9f3e7cf8ffc3ff8007ff03f1ffcf9f3e7c7fe1ffc001e200783142830a1c00603140000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'),
    'slash': ((31, 31),
        '00000000000000000000000000ff800007ffc0003fffe000fe0fe003f003e00f8007e01e000fe078003fc0e000f383c003c787001f070e007c0e1c01f01c3807c038701f0070e07c01e1e1f003c3c7c00787df000f0ffc003c0ff800f81fc003f00fc01f801ffdff000ffffc000fffe00007ff000007fc0000'),
    'key': ((15, 14),
        '00007ff3ff8f7e30f8dbe76f1dbc76f1dbcf2e3c38f9e3f7000000'),
}

def _mask(image, kind):
    if kind == "label":
        _, s, v = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2HSV))
        hit = (s < 85) & (v > 180)
    elif kind == "slash":
        b, g, r = cv2.split(image.astype(np.float32))
        hit = (r > 100) & (r > g * 1.3) & (r > b * 1.15)
    else:
        low, high = image.min(axis=2), image.max(axis=2)
        hit = (low > 155) & (high - low < 70)
    return hit.astype(np.uint8) * 255


_BOXES = {"label": (120, 100, 1000, 650),
          "slash": (1175, 634, 1223, 681),
          "key": (1185, 682, 1210, 708)}


@dataclass(frozen=True)
class AbilityObservation:
    state: str
    label: float
    disabled: float
    normal: float


def classify_scores(label, disabled, normal):
    """A missing label is not positive recovery evidence."""
    if any(not isfinite(s) or not -1 <= s <= 1 for s in (label, disabled, normal)):
        state = "unknown"
    elif disabled >= .80 or label >= .70:
        state = "blocked"
    elif normal >= .85:
        state = "clear"
    else:
        state = "unknown"
    return AbilityObservation(state, label, disabled, normal)


class AbilityDetector:
    def __init__(self):
        self.templates = {}
        for name, (shape, data) in _PACKED.items():
            size = shape[0] * shape[1]
            packed = bytes.fromhex(data)
            if len(packed) != (size + 7) // 8:
                raise ValueError(f"Invalid packed ability reference: {name}")
            a = np.unpackbits(np.frombuffer(packed, dtype=np.uint8), count=size).reshape(shape) * 255
            if not .08 < np.count_nonzero(a) / a.size < .85:
                raise ValueError(f"Invalid ability reference: {name}")
            self.templates[name] = a
        if set(self.templates) != set(_BOXES):
            raise ValueError("Incomplete ability references")

    def classify(self, frame):
        if frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8:
            raise ValueError("Expected uint8 BGR game frame")
        h, w = frame.shape[:2]
        if h <= 0 or abs(w / h - 16 / 9) > .01:
            raise ValueError("Expected 16:9 game frame")
        image = cv2.resize(frame, (1280, 720), interpolation=cv2.INTER_AREA) if (w, h) != (1280, 720) else frame
        scores = {}
        for name, (x, y, x2, y2) in _BOXES.items():
            patch = _mask(image[y:y2, x:x2], name)
            response = cv2.matchTemplate(patch, self.templates[name], cv2.TM_CCOEFF_NORMED)
            value = float(cv2.minMaxLoc(response)[1])
            scores[name] = min(1., max(-1., value)) if isfinite(value) else float("nan")
        return classify_scores(scores["label"], scores["slash"], scores["key"])


def observe_recovery(gate, ability, phase, rune, require_clear):
    """Use the existing three-observation ResumeGate; reset on ambiguity."""
    if require_clear and (ability is None or ability.state != "clear"):
        return gate.observe("unknown", "unknown")
    return gate.observe(phase, rune)


def pending_disposition(phase, rune, pending_phase, before, expected):
    """Only called after stable positive recovery. No input or causation claim."""
    if phase == pending_phase and rune in expected:
        return "reconciled"
    if phase == pending_phase and rune == before:
        return "retry_candidate"
    return "interrupted"


class RecoveryRetryBudget:
    """At most one explicit recovery rearm per intent and confirmed phase epoch."""
    def __init__(self):
        self.phase = None
        self.used = set()

    def observe_phase(self, phase):
        if phase in {"preparation", "combat"} and phase != self.phase:
            self.phase = phase
            self.used.clear()

    def claim(self, intent, phase):
        if phase != self.phase or intent in self.used:
            return False
        if {"activate": "combat", "long_wave_activate": "combat", "cancel": "preparation"}.get(intent) != phase:
            return False
        self.used.add(intent)
        return True
