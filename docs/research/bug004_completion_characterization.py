"""Input-free characterization of the RC2 run_guarded function.
Source excerpt copied from bloodhunt/routines.py, commit 2303bcb0.
All actions are in-memory callbacks; no OS/game imports or devices.
"""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock


def run_guarded(name, steps, screen, guard):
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

    def wait_checked(seconds):
        end = time.monotonic() + seconds
        while True:
            if not guard():
                return False
            remaining = end - time.monotonic()
            if remaining <= 0:
                return True
            time.sleep(min(0.05, remaining))

    log(f"guarded routine {name}: {len(steps)} steps")
    for i, step in enumerate(steps, 1):
        if not guard():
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
        if not wait_checked(step["wait"]):
            return False
    log(f"guarded routine {name} done")
    return True


class CompletionCharacterization(unittest.TestCase):
    def setUp(self):
        global check_typing, log, winapi, inputs, time, typed, cfg
        check_typing = Mock()
        log = Mock()
        winapi = NS(mouse_down=lambda: False)
        inputs = NS(click=Mock(), press=Mock(), key_for=lambda ch: ch)
        clock = NS(now=0.)
        def sleep(seconds):
            clock.now += seconds
        time = NS(monotonic=lambda: clock.now, sleep=sleep)
        typed = lambda s: s
        cfg = NS(TYPE_GAP=.01)
        self.screen = NS(size=(100,100), to_screen=lambda p:p)
        self.steps = [dict(name='example operation',click=(10,10),wait=.1),
                      dict(name='example confirmation',key='space',wait=.1)]

    def test_no_effect_callbacks_still_report_completion(self):
        # Simulated UI state never changes. Device callbacks do nothing.
        state = {'operation_completed': False}
        self.assertTrue(run_guarded('example',self.steps,self.screen,lambda: True))
        self.assertFalse(state['operation_completed'])
        log.assert_called_with('guarded routine example done')
        inputs.click.assert_called_once()
        inputs.press.assert_called_once()

    def test_guard_failure_stops_remaining_steps(self):
        self.assertFalse(run_guarded('example',self.steps,self.screen,
                                     lambda: inputs.click.call_count == 0))
        inputs.click.assert_called_once()
        inputs.press.assert_not_called()

    def test_invalid_geometry_stops_before_callbacks(self):
        self.steps[1] = dict(name='invalid',click=(100,100),wait=0.)
        self.assertFalse(run_guarded('example',self.steps,self.screen,lambda:True))
        inputs.click.assert_not_called()
        inputs.press.assert_not_called()

if __name__=='__main__':
    unittest.main(verbosity=2)
