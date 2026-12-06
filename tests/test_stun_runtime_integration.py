"""Run the real wave runtime on synthetic observations and fake devices.

No live capture, input, game process, network, or wall-clock sleep.
"""
import csv
from collections import defaultdict
from contextlib import ExitStack
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

import bloodhunt
from bloodhunt import wave_runtime
from bloodhunt.wave_state import Phase, Rune
from scripts import analyze_video, defeat_marker, wave_templates, stun_recovery
from scripts.analyze_video import Detection
from scripts.post_match_detector import ScreenObservation
from scripts.stun_recovery import classify_scores

CLEAR = classify_scores(.2, .2, .99)
BLOCKED = classify_scores(.2, .95, .2)
UNKNOWN = classify_scores(.2, .2, .2)


def frame(phase, rune=Rune.UNKNOWN, ability=CLEAR, screen="unknown", markers=()):
    return NS(d=Detection(phase, rune, 0, 0, 0), ability=ability,
              p=ScreenObservation(screen, markers))


def prep(rune=Rune.READY, ability=CLEAR):
    return frame(Phase.PREPARATION, rune, ability)


def combat(rune=Rune.READY, ability=CLEAR):
    return frame(Phase.COMBAT, rune, ability)


ARM = [prep(), prep(), combat(), combat()]
BLOCK = combat(Rune.COOLDOWN, BLOCKED)
READY = combat()
ACTIVE = combat(Rune.ACTIVE)
COOLDOWN = combat(Rune.COOLDOWN)
END = frame(Phase.MATCH_ENDING)


class Clock:
    now = 0.
    def monotonic(self):
        return self.now
    def sleep(self, seconds):
        self.now += seconds


class RuntimeFixture:
    def __init__(self, frames, *, focus_after=None, pause_after=None, stop_after=None,
                 replay=False, trace=None, storage=False, pause_seconds=1., boss=None, chrono=False,
                 startup_shadow=None, startup_adopt=None, mouse_down=False,
                 defeat=None, startup_advance=None, startup_hero=None, space_held=False, arcana=None, arcana_reader=None,
                 arcana_plan=None, arcana_buy=None, arcana_key=None, held_keys=(), lobby=None,
                 routine_seconds=0., stall=None):
        # routine_seconds: fake seconds a guarded storage routine takes (the real one takes about 20 s).
        # stall: {frame index: fake seconds} the clock jumps after that capture (a stalled loop, not a routine).
        self.routine_seconds = routine_seconds
        self.stall = dict(stall or {})
        # lobby: None = WAVE_CHRONO_LOBBY_SMELT unset (default off). A dict turns it on with the real 16x9 routine
        # and lobby entry; keys: gates (False = the screen images are missing), routine_ok (what run_guarded returns).
        self.lobby = lobby
        self.verifiers = []
        self.routine_steps = []
        self.trace = trace  # None = leave WAVE_TRACE unset (runtime default)
        self.boss = boss    # None = leave WAVE_BOSS_PHASE unset (runtime default: off)
        self.startup_shadow = startup_shadow   # None = leave WAVE_STARTUP_SHADOW unset (runtime default: off)
        self.app_logs = []                     # lines the runtime writes through common.log
        self.mouse_down = mouse_down           # True: a mouse button is held, so every click preflight fails
        self.defeat = defeat                   # None = leave WAVE_DEFEAT unset (runtime default: off); frames carry `defeat`
        self.startup_advance = startup_advance  # None = leave WAVE_STARTUP_ADVANCE unset
        self.startup_hero = startup_hero       # None = leave WAVE_STARTUP_HERO unset; frames carry `hero` score dicts
        self.space_held = space_held           # True: the SPACE key reads as held, so the SPACE preflight fails
        self.startup_adopt = startup_adopt     # None = leave WAVE_STARTUP_ADOPT unset (runtime default: off)
        self.arcana = arcana                   # None = leave WAVE_ARCANA_OBSERVE unset (runtime default: off)
        self.arcana_reader = arcana_reader     # None = frames carry `strip` (a number) and `bal` (digit scores)
        self.held_keys = set(held_keys)        # virtual-key codes that read as physically held
        self.click_kwargs = []
        self.arcana_buy = arcana_buy           # None = leave WAVE_ARCANA_BUY unset (runtime default: off)
        self.arcana_key = arcana_key           # None = leave ARCANA_KEY at its default
        self.arcana_plan = arcana_plan         # None = leave WAVE_ARCANA_PLAN unset (runtime default: off); frames carry `badge`, `cards`
        self.chrono = chrono   # True: WAVE_CHRONO on; frames carry a `chrono` observation (default: no card)
        self.storage = storage          # True: summary frames marked "storage" show the warning
        self.routine_calls = []         # (observer is not None) per guarded routine call
        self.observers = []
        self.frames = frames
        self.clock = Clock()
        self.index = 0
        self.last_capture = -1.
        self.focus_after = focus_after
        # pause_after: one frame index, or a list of them (one pause cycle each);
        # pause_seconds: how long each pause lasts (a number, or one per cycle). Default 1 s.
        points = [] if pause_after is None else (
            list(pause_after) if isinstance(pause_after, (list, tuple)) else [pause_after])
        lengths = pause_seconds if isinstance(pause_seconds, (list, tuple)) else [pause_seconds] * len(points)
        self.pauses = list(zip(points, lengths))
        self.stop_after = stop_after
        self.pause_log = []             # (clock when paused, clock when resumed) per cycle
        self.pause_until = None
        self.keys = NS(paused=False, quit=False, poll=self.poll)
        self.status = NS(stats=defaultdict(int))
        self.presses = []
        self.clicks = []
        self.replay = replay

    def elapsed_frame(self):
        return self.clock.now - self.last_capture >= .49

    def poll(self):
        if self.keys.paused:
            if self.clock.now >= self.pause_until:
                self.keys.paused = False
            return
        if self.elapsed_frame():
            if self.index >= len(self.frames) or (
                    self.stop_after is not None and self.index >= self.stop_after):
                self.keys.quit = True
            elif self.pauses and self.index >= self.pauses[0][0]:
                _, seconds = self.pauses.pop(0)
                self.keys.paused = True
                self.pause_until = self.clock.now + seconds
                self.pause_log.append((self.clock.now, self.pause_until))

    def foreground(self):
        if self.focus_after is not None and self.index >= self.focus_after and self.elapsed_frame():
            return 2
        return 1

    def grab(self):
        if self.index >= len(self.frames):
            raise AssertionError("unexpected additional capture")
        value = self.frames[self.index]
        self.index += 1
        self.last_capture = self.clock.now
        self.clock.now += self.stall.get(self.index - 1, 0.)
        return value

    def run(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root = Path(directory)
            bundle = root / wave_templates.BUNDLE_RELATIVE
            bundle.parent.mkdir(parents=True)
            bundle.touch()
            common = NS(DEBUG=root, HERE=root, stamp=lambda: "test", log=self.app_logs.append)
            settings = NS(WAVE_AUTHORIZED_TEST=True, MAX_HOURS=1.,
                          HEAL_EVERY=0., HEAL_DELAY_POST_F=0., PAUSE_KEY=0x77,
                          QUIT_KEY=0x79, GAME_TITLE="synthetic", GAME_CLASS="synthetic",
                          ABILITY_KEY="f", WAVE_CHRONO=False, RUN_ROUTINES=False,
                          WAVE_HEAL=False, BACKUP_ROUTINE_AFTER=3, REPEAT_CLICK_AFTER=5)
            settings.RUN_ROUTINES = bool(self.storage)
            if self.lobby is not None:
                settings.WAVE_CHRONO_LOBBY_SMELT = True
            settings.SMELT_RATING = 6700
            settings.ARCANA_KEY = "g"
            if self.trace is not None:
                settings.WAVE_TRACE = self.trace
            if self.boss is not None:
                settings.WAVE_BOSS_PHASE = self.boss
            if self.startup_shadow is not None:
                settings.WAVE_STARTUP_SHADOW = self.startup_shadow
            if self.startup_adopt is not None:
                settings.WAVE_STARTUP_ADOPT = self.startup_adopt
            if self.defeat is not None:
                settings.WAVE_DEFEAT = self.defeat
            if self.arcana is not None:
                settings.WAVE_ARCANA_OBSERVE = self.arcana
            if self.arcana_plan is not None:
                settings.WAVE_ARCANA_PLAN = self.arcana_plan
            if self.arcana_buy is not None:
                settings.WAVE_ARCANA_BUY = self.arcana_buy
            if self.arcana_key is not None:
                settings.ARCANA_KEY = self.arcana_key
            if self.startup_advance is not None:
                settings.WAVE_STARTUP_ADVANCE = self.startup_advance
            if self.startup_hero is not None:
                settings.WAVE_STARTUP_HERO = self.startup_hero
            if self.chrono:
                settings.WAVE_CHRONO = True
                (root / 'profiles' / '16x9').mkdir(parents=True, exist_ok=True)
                (root / 'profiles' / '16x9' / 'chrono_templates.npz').touch()
            templates = [NS(name=name, kind="click", locked=True) for name in
                         ("click_skip", "click_one_more_round", "routine_storage_full")]
            profile = NS(screen=(1920, 1080), templates=lambda: templates, click_at={},
                         routines={"storage_full": [{"name": "Prepare", "click": [1, 1], "wait": 0}]})
            if self.lobby is not None:
                from bloodhunt.profiles import Profile
                real = Profile("16x9")
                profile = NS(name="16x9", screen=(1920, 1080), templates=lambda: templates, click_at={},
                             routines={"storage_full": real.routines["storage_full"]},
                             lobby_entry=real.lobby_entry)
            device = NS(size=(1920, 1080), mon={"left":0,"top":0},
                        refresh=lambda: None, grab=self.grab,
                        to_screen=lambda pt: pt, sct=NS(close=lambda: None))
            def best(image, refs, **kwargs):
                if self.storage and "storage" in image.p.markers:
                    for t in refs:
                        if t.name == "routine_storage_full":
                            return t, .99, (100, 100)
                if getattr(image, 'skip', False) and any(t.name == 'click_skip' for t in refs):
                    return next(t for t in refs if t.name == 'click_skip'), .99, (100, 100)
                if self.replay and (image.p.screen == "final_summary" or getattr(image, "button", False)):
                    for t in refs:
                        if t.name == "click_one_more_round":
                            return t, .99, (100, 100)
                return None
            vision = NS(Screen=lambda: device, shrink=lambda x:x, best=best,
                        find=lambda *a:(.1,None,0.), threshold=lambda _: .8,
                        click_point=lambda *a:(100,100))
            winapi = NS(user32=NS(GetForegroundWindow=self.foreground,
                                  GetAsyncKeyState=lambda key: 0x8000 if ((self.space_held and key == 0x20) or key in self.held_keys) else 0),
                        NAME_VKS={"f": 0x46, "x": 0x58, "g": 0x47, "space": 0x20}, _game_hwnd=1, game_in_front=lambda:True,
                        is_game=lambda h:h==1,
                        game_area=lambda:(0,0,1920,1080), mouse_down=lambda:self.mouse_down)
            inputs = NS(press=lambda key:self.presses.append((self.index,key)),
                        click=lambda *pt, **kw:(self.clicks.append((self.index,pt)), self.click_kwargs.append(kw)))
            def run_guarded(name, steps, screen, guard, observer=None, verifier=None):
                self.routine_calls.append((name, observer is not None))
                self.observers.append(observer)
                self.verifiers.append(verifier)
                self.routine_steps.append(steps)
                self.clock.now += self.routine_seconds
                if observer is not None:
                    observer.begin(name, steps)
                    observer.end(True)
                return True if self.lobby is None else self.lobby.get("routine_ok", True)
            for name, value in {"settings":settings, "inputs":inputs, "vision":vision,
                                "winapi":winapi, "routines":NS(run_guarded=run_guarded,
                                                               typed=lambda text: str(settings.SMELT_RATING))}.items():
                stack.enter_context(patch.object(bloodhunt, name, value, create=True))
            stack.enter_context(patch.dict(sys.modules, {"bloodhunt.common":common}))
            if self.lobby is not None:
                from scripts import lobby_smelt
                stack.enter_context(patch.object(
                    lobby_smelt.LobbyGates, "load",
                    classmethod(lambda cls, path: NS() if self.lobby.get("gates", True) else None)))
            stack.enter_context(patch.object(wave_runtime, "time", self.clock))
            stack.enter_context(patch.object(analyze_video, "normalize", lambda x:x))
            stack.enter_context(patch.object(analyze_video, "detect", lambda x,_:x.d))
            stack.enter_context(patch.object(wave_templates, "load_bundle",
                                             lambda _: (None, NS(classify=lambda x:x.p), {})))
            stack.enter_context(patch.object(stun_recovery, "AbilityDetector",
                                             lambda:NS(classify=lambda x:x.ability)))
            if self.arcana:
                import importlib
                import numpy as np
                # the runtime imports the module while sys.modules is patched, so ask sys.modules, not the package attribute
                arcana_observer = importlib.import_module("scripts.arcana_observer")
                stack.enter_context(patch.object(arcana_observer, "read_frame", self.arcana_reader or (
                    lambda image, digits: (np.full((44, 60), float(getattr(image, "strip", 0.)), np.float32),
                                           getattr(image, "bal", None)))))
            if self.arcana_plan or self.arcana_buy:
                import importlib
                planner = importlib.import_module("scripts.arcana_planner")
                from scripts import arcana_buyer as arcana_buyer_module
                stack.enter_context(patch.object(planner.ab, "load_order", lambda _path: ("lethal_strike", "first_blood", "iron_body", "ironclad")))
                stack.enter_context(patch.object(planner.ac, "load_cards", lambda _path: {"x": []}))
                stack.enter_context(patch.object(planner, "read_frame_for_plan", lambda image, refs, shop, wanted, digits: (
                    getattr(image, "badge", None), getattr(image, "balance", None) if shop == "open" else None,
                    getattr(image, "cards", None) if shop == "open" else None, None)))
            if self.defeat:
                # the real `adjust` labels the screen; only the pixel match is replaced by the frame's `defeat` flag
                stack.enter_context(patch.object(defeat_marker, "load_optional", lambda _path: NS(
                    hit=lambda image: bool(getattr(image, "defeat", False)))))
            if self.startup_hero is not None:
                # hero scores come from the frame's `hero` dict: the crop is replaced by (frame, name)
                import cv2
                import numpy as np
                stack.enter_context(patch.object(wave_templates, "hero_crop", lambda image, name: (image, name)))
                stack.enter_context(patch.object(
                    cv2, "matchTemplate", lambda crop, ref, method: np.array(
                        [[getattr(crop[0], "hero", {}).get(crop[1], 0.)]], dtype=np.float32)))
                stack.enter_context(patch.object(wave_templates, "load_bundle", lambda _: (
                    None, NS(classify=lambda x: x.p), {"thor": 0, "confirm": 0, "cancel": 0})))
            wave_runtime.run(profile, lambda _:profile, self.keys, self.status, 0)
            with (root/"wave_session_test"/"actions.csv").open(newline="", encoding="utf-8") as stream:
                self.events = list(csv.DictReader(stream))
            with (root/"wave_session_test"/"samples.csv").open(newline="", encoding="utf-8") as stream:
                self.samples = list(csv.DictReader(stream))
            arcana_path = root/"wave_session_test"/"arcana_trace.csv"
            self.arcana_rows = None
            if arcana_path.exists():
                with arcana_path.open(newline="", encoding="utf-8") as stream:
                    self.arcana_rows = list(csv.DictReader(stream))
            plan_path = root/"wave_session_test"/"arcana_plan.csv"
            self.plan_rows = None
            if plan_path.exists():
                with plan_path.open(newline="", encoding="utf-8") as stream:
                    self.plan_rows = list(csv.DictReader(stream))
            trace_path = root/"wave_session_test"/"detector_trace.csv"
            self.trace_rows = None
            if trace_path.exists():
                with trace_path.open(newline="", encoding="utf-8") as stream:
                    self.trace_rows = list(csv.DictReader(stream))
        return self

    def count(self, status, intent=None):
        return sum(r["status"]==status and (intent is None or r["intent"]==intent)
                   for r in self.events)

    def termination(self):
        return next(r["details"] for r in reversed(self.events) if r["status"]=="terminated")


class StunRuntimeIntegrationTests(unittest.TestCase):
    def test_normal_activation_unchanged(self):
        f = RuntimeFixture(ARM+[ACTIVE]*4).run()
        self.assertEqual(f.presses, [(4,"f")])
        self.assertEqual(f.count("acknowledged","activate"), 1)
        self.assertEqual(f.count("stun_detected"), 0)

    def test_stun_before_activation(self):
        f = RuntimeFixture([prep(),prep(),BLOCK,BLOCK]+[READY]*4+[ACTIVE]*3).run()
        self.assertEqual(f.presses, [(8,"f")])
        self.assertEqual(f.count("acknowledged","activate"), 1)

    def test_pending_activation_recovered_ready(self):
        f = RuntimeFixture(ARM+[BLOCK]+[READY]*3+[ACTIVE]*3).run()
        self.assertEqual(f.presses, [(4,"f"),(8,"f")])
        self.assertEqual(f.count("interrupted","activate"), 1)
        self.assertEqual(f.count("acknowledged","activate"), 1)

    def test_pending_activation_recovered_active(self):
        f = RuntimeFixture(ARM+[BLOCK]+[ACTIVE]*5).run()
        self.assertEqual(f.presses, [(4,"f")])
        self.assertEqual(f.count("reconciled","activate"), 1)
        self.assertEqual(f.count("interrupted"), 0)

    def test_pending_activation_recovered_cooldown(self):
        f = RuntimeFixture(ARM+[BLOCK]+[COOLDOWN]*4+[READY]*3).run()
        self.assertEqual(f.presses, [(4,"f")])
        self.assertEqual(f.count("interrupted","activate"), 1)
        self.assertEqual(f.count("reconciled"), 0)

    def test_stun_while_active(self):
        f = RuntimeFixture(ARM+[ACTIVE]*2+[BLOCK]+[ACTIVE]*4).run()
        self.assertEqual(f.presses, [(4,"f")])
        self.assertEqual(f.count("acknowledged","activate"), 1)
        self.assertEqual(f.count("stun_recovered"), 1)

    def test_unknown_and_repeated_stun_reset_streak(self):
        f = RuntimeFixture(ARM+[BLOCK,READY,combat(Rune.READY,UNKNOWN),READY,
                                BLOCK]+[READY]*3+[ACTIVE]*3).run()
        self.assertEqual(f.presses, [(4,"f"),(12,"f")])
        self.assertEqual(f.count("stun_redetected"), 1)

    def test_second_interruption_does_not_repeat_same_intent(self):
        f = RuntimeFixture(ARM+[BLOCK]+[READY]*3+[BLOCK]+[READY]*5).run()
        self.assertEqual(f.presses, [(4,"f"),(8,"f")])
        self.assertEqual(f.count("interrupted","activate"), 2)

    def test_phase_change_does_not_reissue_prior_activation(self):
        f = RuntimeFixture(ARM+[BLOCK]+[prep()]*4+[READY]*3+[ACTIVE]*3).run()
        self.assertEqual(f.presses, [(4,"f"),(11,"f")])
        self.assertEqual(f.count("interrupted","activate"), 1)

    def test_ending_wins_over_recovery(self):
        f = RuntimeFixture(ARM+[BLOCK,END,END]).run()
        self.assertEqual(f.presses, [(4,"f")])
        self.assertEqual(f.count("input_disabled"), 1)
        self.assertEqual(f.count("stun_recovered"), 0)

    def test_focus_loss_during_recovery(self):
        f = RuntimeFixture(ARM+[BLOCK]+[READY]*4, focus_after=5).run()
        self.assertEqual(f.presses, [(4,"f")])
        self.assertIn("focus loss", f.termination())
        self.assertEqual(f.count("stun_recovered"), 0)

    def test_emergency_stop_during_recovery(self):
        f = RuntimeFixture(ARM+[BLOCK]+[READY]*4, stop_after=5).run()
        self.assertEqual(f.presses, [(4,"f")])
        self.assertIn("operator stop", f.termination())
        self.assertEqual(f.count("stun_recovered"), 0)

    def test_pause_during_recovery_never_reissues_unresolved_tap(self):
        f = RuntimeFixture(ARM+[BLOCK]+[READY]*4, pause_after=5).run()
        self.assertEqual(f.presses, [(4,"f")])
        self.assertIn("pre-pause Rune tap unresolved", f.termination())
        self.assertEqual(f.count("interrupted"), 0)

    def test_replay_requires_verified_summary_and_accounted_actions(self):
        summary = frame(Phase.POST_MATCH, screen="final_summary",
                        markers=("victory_header","summary"))
        f = RuntimeFixture(ARM+[BLOCK]+[READY]*3+[ACTIVE]*2+[END,summary,summary,frame(Phase.UNKNOWN, screen="match_found")],
                           replay=True).run()
        self.assertEqual(f.presses, [(4,"f"),(8,"f")])
        self.assertEqual(f.count("interrupted"), 1)
        self.assertEqual(f.count("acknowledged", "activate"), 1)
        self.assertEqual(f.count("acknowledged", "replay"), 1)
        self.assertEqual(f.count("acknowledged"), 2)
        self.assertEqual(f.count("match_complete"), 1)
        self.assertEqual(len(f.clicks), 1)


UNK = frame(Phase.UNKNOWN, ability=UNKNOWN)
TRACE_SCENARIOS = {
    "clean": dict(frames=ARM+[ACTIVE]*4),
    "stun_recovered": dict(frames=ARM+[BLOCK]+[READY]*3+[ACTIVE]*3),
    "stun_active_unknown_mix": dict(frames=ARM+[BLOCK,READY,combat(Rune.READY,UNKNOWN),READY,BLOCK]+[READY]*3+[ACTIVE]*3),
    "hud_gone": dict(frames=ARM+[ACTIVE]*2+[UNK]*10+[ACTIVE]*3),
    "ending": dict(frames=ARM+[BLOCK,END,END]),
    "focus_loss": dict(frames=ARM+[BLOCK]+[READY]*4, focus_after=5),
    "emergency_stop": dict(frames=ARM+[BLOCK]+[READY]*4, stop_after=5),
    "pause": dict(frames=ARM+[BLOCK]+[READY]*4, pause_after=5),
}


class TraceDoesNotChangeDecisionsTests(unittest.TestCase):
    """A1: enabling the detector trace must not change any runtime decision or output."""

    def test_every_scenario_identical_with_trace_on_and_off(self):
        for name, kwargs in TRACE_SCENARIOS.items():
            with self.subTest(scenario=name):
                off = RuntimeFixture(**kwargs, trace=False).run()
                on = RuntimeFixture(**kwargs, trace=True).run()
                self.assertEqual(on.presses, off.presses)
                self.assertEqual(on.clicks, off.clicks)
                self.assertEqual(on.events, off.events)      # actions.csv, every column
                self.assertEqual(on.samples, off.samples)    # samples.csv, every column
                self.assertEqual(dict(on.status.stats), dict(off.status.stats))
                self.assertIsNone(off.trace_rows)

    def test_default_setting_behaves_as_enabled(self):
        a = RuntimeFixture(**TRACE_SCENARIOS["stun_recovered"]).run()
        b = RuntimeFixture(**TRACE_SCENARIOS["stun_recovered"], trace=True).run()
        self.assertEqual(a.events, b.events)
        self.assertEqual(a.trace_rows, b.trace_rows)

    def test_clean_session_creates_no_trace_file(self):
        self.assertIsNone(RuntimeFixture(**TRACE_SCENARIOS["clean"], trace=True).run().trace_rows)

    def test_stun_session_traces_stun_with_score_columns(self):
        f = RuntimeFixture(**TRACE_SCENARIOS["stun_recovered"], trace=True).run()
        self.assertIsNotNone(f.trace_rows)
        tagged = [r for r in f.trace_rows if r["trigger"]]
        self.assertEqual([r["trigger"] for r in tagged][0], "stun_detected")
        blocked = [r for r in f.trace_rows if r["ab_state"] == "blocked"]
        self.assertTrue(blocked)
        self.assertEqual(blocked[0]["ab_disabled"], "0.9500")
        # recovery state is the state when the frame was observed: the blocked frame
        # itself precedes the stun decision, later frames carry it.
        self.assertEqual(blocked[0]["recovery"], "")
        self.assertIn("stun", {r["recovery"] for r in f.trace_rows})

    def test_hud_loss_is_traced_before_any_stun_signal(self):
        f = RuntimeFixture(**TRACE_SCENARIOS["hud_gone"], trace=True).run()
        self.assertEqual(f.count("stun_detected"), 0)
        first = next(r for r in f.trace_rows if r["trigger"])
        self.assertEqual(first["trigger"], "unknown_run")
        self.assertEqual(first["label_screen"], "unknown")
        self.assertEqual(first["ab_state"], "unknown")

    def test_trace_rows_are_bounded_per_session(self):
        f = RuntimeFixture(frames=ARM+[UNK]*400, trace=True).run()
        self.assertLessEqual(len(f.trace_rows), 2000)
        self.assertGreater(len(f.trace_rows), 1)


STORAGE_PLAIN = frame(Phase.POST_MATCH, screen="final_summary", markers=("victory_header", "summary"))
STORAGE_WARN = frame(Phase.POST_MATCH, screen="final_summary", markers=("victory_header", "summary", "storage"))
STORAGE_FRAMES = (ARM + [ACTIVE] * 6 + [END, STORAGE_PLAIN, STORAGE_PLAIN, STORAGE_WARN, STORAGE_WARN,
                                        STORAGE_WARN, frame(Phase.UNKNOWN, screen="match_found")] * 1)


class StorageObserverWiringTests(unittest.TestCase):
    """BUG-004 Phase 2: the storage observer is wired in without changing any decision."""

    def test_routine_runs_and_observer_passed_only_when_tracing(self):
        on = RuntimeFixture(STORAGE_FRAMES, storage=True, trace=True).run()
        off = RuntimeFixture(STORAGE_FRAMES, storage=True, trace=False).run()
        self.assertEqual(on.routine_calls, [("storage_full", True)])
        self.assertEqual(off.routine_calls, [("storage_full", False)])

    def test_every_decision_and_output_identical_with_observer_on_and_off(self):
        on = RuntimeFixture(STORAGE_FRAMES, storage=True, trace=True).run()
        off = RuntimeFixture(STORAGE_FRAMES, storage=True, trace=False).run()
        self.assertEqual(on.presses, off.presses)
        self.assertEqual(on.clicks, off.clicks)
        self.assertEqual(on.events, off.events)
        self.assertEqual(on.samples, off.samples)
        self.assertEqual(dict(on.status.stats), dict(off.status.stats))
        self.assertEqual(on.termination(), off.termination())
        self.assertEqual(on.count("sequence_done"), 1)

    def test_protective_stop_after_routine_is_unchanged(self):
        f = RuntimeFixture(STORAGE_FRAMES, storage=True, trace=True).run()
        self.assertIn("storage warning after launch", f.termination())

    def test_observer_failure_inside_the_runtime_is_contained(self):
        """The fixture's frames are not images, so the real observer's arm() fails for real."""
        on = RuntimeFixture(STORAGE_FRAMES, storage=True, trace=True).run()
        off = RuntimeFixture(STORAGE_FRAMES, storage=True, trace=False).run()
        self.assertTrue(on.observers[0].disabled)
        self.assertEqual(on.events, off.events)
        self.assertEqual(on.presses, off.presses)


if __name__ == "__main__":
    unittest.main()
