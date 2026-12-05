"""Routines: a fixed sequence of clicks, key presses and typing from the profile (the storage-full smelt),
and drawing the steps on their screenshots so the click spots can be checked by eye."""
import re
import sys
import time

import cv2
import numpy as np

from . import inputs, winapi
from . import settings as cfg
from .common import DEBUG, imread, imwrite, log

MAGENTA, BLACK, WHITE = (255, 0, 255), (0, 0, 0), (255, 255, 255)
PROBE_LEAD = 0.15   # observation only: seconds before a step's wait ends at which the observer may look
SETTING_IN_TEXT = re.compile(r"\{([A-Z][A-Z0-9_]*)\}")   # {SMELT_RATING} in a "type" step


def typed(text):
    """What a "type" step types: its text with each {SETTING} replaced by that setting's value, so the
    storage-full routine's "{SMELT_RATING}" types the rating from settings.py. ValueError if a setting
    doesn't exist or the result can't be typed one key per character."""
    def value(m):
        if not hasattr(cfg, m.group(1)):
            raise ValueError(f"there's no setting {m.group(1)}")
        v = getattr(cfg, m.group(1))
        return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)

    out = SETTING_IN_TEXT.sub(value, text)
    bad = sorted({ch for ch in out if not inputs.key_for(ch)})
    if not out or bad:
        raise ValueError(f"can't type {out!r}" + (f": no single key for {bad}" if bad else ""))
    return out


def describe_type(text):
    """A "type" step for people: 5600 (SMELT_RATING), or the text as it is."""
    try:
        out = typed(text)
    except ValueError:
        return text
    names = SETTING_IN_TEXT.findall(text)
    return f"{out} ({', '.join(names)})" if names else out


def check_typing(name, steps):
    """Exit with what's wrong if a "type" step of this routine can't be typed (settings can change between
    runs, so this is checked before a run, not when the profile is read)."""
    for s in steps:
        if "type" in s:
            try:
                typed(s["type"])
            except ValueError as e:
                sys.exit(f"The {name} routine can't run: step {s['name']!r}: {e}")


def wait_for_game(keys):
    """Return once the game is the front window, after FOCUS_SETTLE if it had to be waited for.
    Same rules as the main loop: never steals focus, except after IDLE_BEFORE_REFOCUS of you not
    touching mouse/keyboard. False if F10 was pressed meanwhile."""
    waited, last_refocus = False, None
    while not keys.quit:
        if winapi.game_in_front():
            if not waited:
                return True
            log(f"routine: the game is back in front - waiting {cfg.FOCUS_SETTLE:g}s before the next step")
            keys.sleep(cfg.FOCUS_SETTLE)
            waited = False                 # look again: it could have lost focus during the wait
            continue
        if not waited:
            log("routine: the game isn't the front window - waiting for it before the next step")
            waited = True
        now = time.monotonic()
        if (last_refocus is None or now - last_refocus >= cfg.REFOCUS_EVERY) \
                and winapi.user_idle_seconds() >= cfg.IDLE_BEFORE_REFOCUS:
            last_refocus = now
            if winapi.ensure_focus():
                log(f"routine: no mouse/keyboard input for {cfg.IDLE_BEFORE_REFOCUS}s - brought the game back")
                continue
        keys.sleep(0.5)
    return False


def run(name, steps, screen, keys):
    """Do every step in order. A routine is a sequence, so a step is never skipped: before each one it
    waits for the game to be in front. True when finished, False if F10 was pressed."""
    check_typing(name, steps)              # before the first step, not halfway through
    log(f"routine {name}: {len(steps)} steps")
    for i, step in enumerate(steps, 1):
        if not wait_for_game(keys):
            return False
        if "click" in step:
            x, y = screen.to_screen(step["click"])
            inputs.click(x, y)
            log(f"  {i}/{len(steps)} {step['name']}: clicked {x},{y}")
        elif "type" in step:
            text = typed(step["type"])
            inputs.type_text(text, cfg.TYPE_GAP)
            log(f"  {i}/{len(steps)} {step['name']}: typed {text}")
        else:
            inputs.press(step["key"])
            log(f"  {i}/{len(steps)} {step['name']}: pressed {step['key']}")
        keys.sleep(step["wait"])
        if keys.quit:
            return False
    log(f"routine {name} done")
    return True


def run_guarded(name, steps, screen, guard, observer=None, verifier=None):
    """Run the guarded sequence, optionally with an observation-only recorder.

    observer (scripts.storage_trace.StorageObserver or None) only watches: it is told when the
    routine begins and ends and is asked to look at the screen inside each step's existing wait.
    It cannot send input, change a step, a wait or a guard, or alter the result; any error in it
    switches it off for the rest of the run. With observer=None this is exactly _run_guarded.

    verifier (scripts.lobby_smelt.GateVerifier or None) is used only by steps that carry "before" / "after" screen
    names (the lobby-origin plan): the named screens must be positively recognised before the step's action, or
    within "within" seconds after its wait, otherwise the routine stops. A step with those keys and no verifier
    stops the routine. Steps without the keys (every profile routine) behave exactly as before.
    """
    state = {"observer": observer}

    def observe(method, *args):
        current = state["observer"]
        if current is None:
            return
        try:
            getattr(current, method)(*args)
        except Exception:
            state["observer"] = None

    observe("begin", name, steps)
    result = False
    try:
        result = _run_guarded(name, steps, screen, guard, observe if observer is not None else None, verifier)
    finally:
        observe("end", result)
    return result


def _run_guarded(name, steps, screen, guard, observe=None, verifier=None):
    """Reuse the original profile sequence without refocus or blind resume.

    guard() checks operator stop/pause, exact window and capture geometry,
    and the session limit. Interruption aborts the sequence, including during
    waits or rating typing. The original timed-mode run() is unchanged.
    A single click/key tap already in progress is allowed to finish.
    """
    check_typing(name, steps)
    w, h = screen.size
    # Validate all click coordinates before the first action.
    if any("click" in s and not (0 <= s["click"][0] < w and 0 <= s["click"][1] < h)
           for s in steps):
        log(f"routine {name}: invalid click coordinates")
        return False

    def wait_checked(seconds, probe=None):
        end = time.monotonic() + seconds
        while True:
            if not guard():
                return False
            remaining = end - time.monotonic()
            if remaining <= 0:
                return True
            if probe is not None and remaining <= PROBE_LEAD:
                # Observation only: looks inside the existing wait. `end` is absolute, so the
                # time it takes comes out of this wait and the next step is not delayed.
                look, probe = probe, None
                look()
                continue
            time.sleep(min(0.05, remaining))

    log(f"guarded routine {name}: {len(steps)} steps")
    def expect(i, step, names, within):
        """Screens a lobby-plan step needs recognised; False (after logging why) if they are not."""
        if verifier is None:
            log(f"  {i}/{len(steps)} {step['name']}: needs screen verification but none is available; stopping")
            return False
        from scripts import lobby_smelt
        if lobby_smelt.wait_for(verifier, names, within, guard, clock=time):
            return True
        log(f"  {i}/{len(steps)} {step['name']}: expected screen not confirmed ({verifier.reason or 'stopped'}); "
            "stopping without further clicks")
        return False

    for i, step in enumerate(steps, 1):
        if not guard():
            return False
        if step.get("before") and not expect(i, step, step["before"], 1.5):
            return False
        if "click" in step:
            if winapi.mouse_down():
                return False
            x, y = screen.to_screen(step["click"])
            inputs.click(x, y)
            log(f"  {i}/{len(steps)} {step['name']}: clicked {x},{y}")
        elif "type" in step:
            text = typed(step["type"])
            for j, ch in enumerate(text):
                if not wait_checked(cfg.TYPE_GAP if j else 0):
                    return False
                inputs.press(inputs.key_for(ch))
            log(f"  {i}/{len(steps)} {step['name']}: typed {text}")
        else:
            inputs.press(step["key"])
            log(f"  {i}/{len(steps)} {step['name']}: pressed {step['key']}")
        probe = None
        if observe is not None:
            looked = []

            def probe(i=i, step=step, looked=looked):
                looked.append(True)
                observe("after_step", i, step, screen)
        if not wait_checked(step["wait"], probe):
            return False
        if probe is not None and not looked:
            probe()                    # a wait too short to look inside (e.g. the final START)
        if step.get("after") and not expect(i, step, step["after"], float(step.get("within", 5.0))):
            return False
    log(f"guarded routine {name} done")
    return True


def _text(img, text, org, scale=0.8, color=MAGENTA):
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, BLACK, 5, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2, cv2.LINE_AA)


def draw(profile, name):
    """Draw each step on the screenshot it was measured on -> list of saved debug images."""
    steps = profile.routines[name]
    by_shot = {}
    for i, s in enumerate(steps, 1):
        by_shot.setdefault(s["shot"], []).append((i, s))
    saved = []
    for shot, items in by_shot.items():
        img = imread(profile.routine_dir(name) / shot) if shot else None
        if img is None:
            w, h = profile.screen
            img = np.full((h, w, 3), 40, np.uint8)
            _text(img, f"(no screenshot: {shot or 'none given'})", (40, 120), 1.0, WHITE)
        keyed = 0
        for i, s in items:
            label = f"{i}. {s['name']}, then {s['wait']:g}s"
            if "click" in s:
                x, y = s["click"]
                cv2.drawMarker(img, (x, y), BLACK, cv2.MARKER_CROSS, 40, 6)
                cv2.drawMarker(img, (x, y), MAGENTA, cv2.MARKER_CROSS, 40, 3)
                right = x < img.shape[1] - 420
                _text(img, label, (x + 16 if right else x - 16 - 12 * len(label), y - 14))
            else:                          # key presses and typing have no spot: listed top left
                what = f"type {describe_type(s['type'])}" if "type" in s else f"press {s['key'].upper()}"
                _text(img, f"{label}  ({what})", (40, 70 + 45 * keyed), 1.2)
                keyed += 1
        out = DEBUG / f"routine_{name}_{items[0][0]:02d}.png"
        imwrite(out, img)
        saved.append(out)
    return saved
