"""Wave-aware runtime for the original BloodHuntAFK GUI and run command.

Derived from the successful supervised two-match build. Retains its visual
gates and per-match action limits; session duration uses existing MAX_HOURS.
The original timed runtime is untouched. Explicit authorization required.
"""
import csv
from dataclasses import asdict, replace
import time
from math import isfinite


ARCANA_AFTER_F = 5.0          # seconds after any Rune tap before an Arcana visit may start (the wave-end cancel; RC3 finding A)
# HUD states in which the Rune controller can propose a tap on its own (activate and long_wave_activate: combat/ready; the
# wave-end cancel: preparation/active). A shop opened by the bot there lands on the controller's tap, and the unchanged
# controller ends the session on any overlay while a tap is pending (D-A4-2).
RUNE_TAP_STATES = (("combat", "ready"), ("preparation", "active"))


def visit_window_open(screen, rune, since_f):
    """May an Arcana visit start now? Only on a settled Rune HUD state from which the Rune controller will not tap next, and
    only `ARCANA_AFTER_F` seconds after the last Rune tap (None: no tap yet). Pure; the runtime passes it the current row."""
    return (screen in ("preparation", "combat") and rune in ("ready", "cooldown", "active")
            and (screen, rune) not in RUNE_TAP_STATES
            and (since_f is None or since_f >= ARCANA_AFTER_F))


LOBBY_SMELT_SESSION_CAP = 1       # lobby-origin storage routines per session (BUG-008, owner decision)


def run(profile, refit, keys, status, start_delay):
    from bloodhunt import settings
    from bloodhunt.common import DEBUG, HERE, stamp, log as app_log
    from types import SimpleNamespace

    if not getattr(settings, "WAVE_AUTHORIZED_TEST", False):
        raise SystemExit("Wave-aware mode requires WAVE_AUTHORIZED_TEST in an authorized environment.")
    args = SimpleNamespace(output=DEBUG / ("wave_session_" + stamp()))
    def fail(message):
        raise SystemExit(message)
    if not isfinite(settings.MAX_HOURS) or settings.MAX_HOURS < 0:
        fail("MAX_HOURS must be finite and nonnegative.")
    if not isfinite(settings.HEAL_EVERY) or not isfinite(settings.HEAL_DELAY_POST_F):
        fail("Healing settings must be finite.")
    if settings.HEAL_EVERY < 0 or settings.HEAL_DELAY_POST_F < 0:
        fail("Healing settings must be nonnegative.")
    from bloodhunt import inputs, vision, winapi, routines
    import cv2
    import numpy as np
    from bloodhunt.wave_state import Phase, Rune
    from scripts.analyze_video import detect, normalize
    from scripts.wave_templates import BUNDLE_RELATIVE, load_bundle, hero_crop
    from scripts.lifecycle_timeline import TimelineRow, combine
    from scripts.shadow_monitor import ShadowMonitor
    from scripts.wave_action_preview import WaveActionPreview
    from scripts.pause_recovery import ResumeGate, pending_reconciled
    from scripts.stun_recovery import AbilityDetector, RecoveryRetryBudget, observe_recovery
    from scripts.stun_runtime_policy import accounted, deferred_matches, resolve_pending
    from scripts.detector_trace import DetectorTrace
    from scripts.ack_diagnostics import (LEGACY_ABORT, LEGACY_CONTRADICTORY, LEGACY_NEW_PROPOSAL,
                                         abort_causes, describe as describe_abort)
    from scripts.storage_trace import StorageObserver
    from scripts.chrono_diagnostics import ChronoMatchDiagnostics
    from scripts.stop_diagnostics import (LEGACY_CLOSEOUT_TIMEOUT, LEGACY_PRE_PAUSE, LEGACY_RESUME_NOT_VERIFIED,
                                          closeout_text, pause_text, safe_text)

    if settings.PAUSE_KEY in {0x46, 0x20} or settings.QUIT_KEY in {0x46, 0x20} or settings.PAUSE_KEY == settings.QUIT_KEY:
        fail("Pause and Stop must be distinct from F and Space.")
    if not settings.GAME_TITLE or not settings.GAME_CLASS:
        fail("Explicit game title and class are required.")
    if settings.ABILITY_KEY.lower() != "f":
        fail("This test requires the calibrated F binding.")
    bundle = HERE / BUNDLE_RELATIVE
    if not bundle.is_file():
        fail(f"Missing recognition bundle: {bundle}. Run scripts.wave_templates once or install the packaged bundle.")
    try:
        wave, post, hero_refs = load_bundle(bundle)
    except Exception as exc:
        fail(f"Invalid recognition bundle: {bundle}: {exc}")
    app_log(f"Loaded 19 recognition templates from {bundle}")
    defeat_marker = defeat_adjust = None
    if getattr(settings, "WAVE_DEFEAT", False):
        from scripts.defeat_marker import adjust as defeat_adjust, load_optional as load_defeat
        try:
            defeat_marker = load_defeat(bundle)
        except Exception as exc:
            fail(f"Invalid defeat header in the recognition bundle: {bundle}: {exc}")
        if defeat_marker is None:
            fail(f"WAVE_DEFEAT is on but the recognition bundle has no defeat header: {bundle}")
        app_log("EXPERIMENTAL defeat handling is ON (WAVE_DEFEAT); supervised testing only.")
    from scripts.chrono_detector import ChronoDetector
    from scripts.chrono_flow import ChronoFlow, RewardLatch
    chrono = None
    if getattr(settings, "WAVE_CHRONO", False):
        if 0x1B in {settings.PAUSE_KEY, settings.QUIT_KEY}:
            fail("Chrono Rush requires Escape distinct from pause and stop.")
        chrono_bundle = HERE / "profiles" / "16x9" / "chrono_templates.npz"
        try:
            chrono = ChronoDetector.load(chrono_bundle)
        except Exception as exc:
            fail(f"Invalid or missing Chrono Rush bundle: {chrono_bundle}: {exc}")
        app_log(f"Chrono Rush collection enabled; loaded {chrono_bundle}")
    monitor = ShadowMonitor(None, detector=lambda d, _: d)
    preview = WaveActionPreview()
    ability_detector = AbilityDetector()
    retry_budget = RecoveryRetryBudget()
    deferred_intent = None

    def hero_score(image, name):
        value = float(cv2.matchTemplate(hero_crop(image, name), hero_refs[name],
                                        cv2.TM_CCOEFF_NORMED)[0, 0])
        return value if np.isfinite(value) else -1.
    # Use the original selected profile and its scaled templates.
    base_profile = profile
    profile = None
    nav_templates = {}
    stop_templates = []

    args.output.mkdir(parents=True, exist_ok=False)

    def stop_requested():
        keys.poll()
        return keys.quit

    def wait(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if stop_requested():
                return False
            if keys.paused:
                return True  # return to the loop; never dispatch while paused
            time.sleep(min(0.05, max(0, end - time.monotonic())))
        return not stop_requested()

    status.started = time.monotonic()
    status.next_f = None
    def time_limit():
        return bool(settings.MAX_HOURS and
                    time.monotonic() - status.started >= settings.MAX_HOURS * 3600)
    app_log("Wave-aware mode: manual first match; automatic replay; original MAX_HOURS applies.")
    app_log(f"Shop choices remain manual. Guarded smelting: {bool(settings.RUN_ROUTINES)}; auto-refocus disabled.")
    app_log("F8 pauses input; resume waits for game focus and fresh recognition. Unpaused focus loss stops.")
    app_log(f"Wave reports: {args.output}")
    if start_delay and not wait(start_delay):
        status.state = "stopped"
        return
    status.state = "waiting for game foreground"
    while not stop_requested() and not time_limit():
        if not keys.paused and winapi.game_in_front():
            hwnd = winapi.user32.GetForegroundWindow()
            if hwnd and winapi.is_game(hwnd):
                break
        time.sleep(0.1)
    else:
        status.state = "stopped"
        return

    # Diagnostics only: never change focus or capture another application's window.
    last_focus_failure = None

    def foreground():
        nonlocal last_focus_failure
        current = winapi.user32.GetForegroundWindow()
        if current == hwnd and winapi.is_game(hwnd):
            return True
        observed_at = time.monotonic()
        details = f"expected_hwnd={hwnd}; observed_hwnd={current}"
        try:
            import ctypes
            from ctypes import wintypes
            from ntpath import basename
            pid = wintypes.DWORD()
            get_pid = winapi.user32.GetWindowThreadProcessId
            get_pid.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            get_pid.restype = wintypes.DWORD
            if current:
                get_pid(current, ctypes.byref(pid))
            _, cls = winapi.window_info(current)
            details += f"; class={cls!r}; pid={pid.value}"
            # Do not log window titles or full executable paths.
            kernel = ctypes.windll.kernel32
            open_process = kernel.OpenProcess
            open_process.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            open_process.restype = wintypes.HANDLE
            query = kernel.QueryFullProcessImageNameW
            query.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                              ctypes.POINTER(wintypes.DWORD)]
            query.restype = wintypes.BOOL
            close = kernel.CloseHandle
            close.argtypes = [wintypes.HANDLE]
            close.restype = wintypes.BOOL
            handle = open_process(0x1000, False, pid.value) if pid.value else None
            if handle:
                try:
                    buf = ctypes.create_unicode_buffer(32768)
                    size = wintypes.DWORD(len(buf))
                    if query(handle, 0, buf, ctypes.byref(size)):
                        details += f"; exe={basename(buf.value)!r}"
                finally:
                    close(handle)
            details += f"; same_handle={current == hwnd}"
        except Exception as exc:
            details += f"; diagnostic_error={type(exc).__name__}"
        last_focus_failure = (observed_at, details)
        return False

    screen = vision.Screen()
    start = time.monotonic()
    arm_since = start
    status.profile = str(base_profile)
    armed = False
    prep_streak = 0
    pending = None
    pending_tapped_at = pending_prev = None   # diagnostics only: tap time and previous observation
    pause_started_at = last_pause_seconds = None   # diagnostics only: describes a pause/resume stop, decides nothing
    closeout_seen = {"screens": [], "markers": [], "replay_last": False, "replay_ever": False,
                     "skip_last": False, "skip_ever": False}     # diagnostics only: describes a closeout timeout
    last = None
    uncertain_since = None
    closeout_since = None
    closeout_previous = None
    summary_streak = 0
    victory_streak = 0
    victory_observed = False
    defeat_streak = 0
    defeat_observed = False       # Feature #7: a positive DEFEAT header seen twice (WAVE_DEFEAT); never a victory
    attempts = acknowledged = interrupted = 0
    confirmed_cancels = 0
    terminal_interruption = False
    last_nav_report = -100.
    total_attempts = total_acknowledged = total_interrupted = 0
    match = 1
    completed = 0
    waiting_next = False
    next_since = None
    replay_seen = False
    hero_verified = False
    hero_attempted = False
    hero_streak = 0
    cancel_streak = 0
    nav_candidate = None
    nav_streak = 0
    skip_count = 0
    next_nav_at = 0.
    cooldown_since = None
    last_heal = None
    recovery = None
    recovery_since = None
    recovery_origin = None
    smelt_used = False
    storage_streak = 0
    replay_clicks = 0
    last_replay_at = None
    summary_verified = False
    launch_intent = "replay"
    chrono_latch = RewardLatch()
    chrono_flow = None
    # BUG-008, experimental, default OFF (WAVE_CHRONO_LOBBY_SMELT): the lobby-origin storage plan. Built once, the
    # first time a Chrono flow is created; with the setting off nothing here is ever evaluated.
    lobby_state = {"checked": False, "plan": None, "gates": None, "done": 0}

    def lobby_smelt_plan():
        """The verified lobby-origin step list, or None. The reason is logged once; the protective stop applies."""
        if not (getattr(settings, "WAVE_CHRONO_LOBBY_SMELT", False) and settings.RUN_ROUTINES
                and chrono is not None):
            return None
        if lobby_state["checked"]:
            return lobby_state["plan"]
        lobby_state["checked"] = True
        reason = None
        try:
            from scripts import lobby_smelt
            gates = lobby_smelt.LobbyGates.load(HERE / "profiles" / "16x9" / "lobby_smelt_templates.npz")
            shared = profile.routines.get("storage_full") if profile is not None else None
            if gates is None:
                reason = "the lobby screen images (lobby_smelt_templates.npz) are missing or invalid"
            elif not shared or not getattr(profile, "lobby_entry", None):
                reason = "the profile has no storage_full routine or no lobby entry step"
            elif profile.name != "16x9":
                reason = "only the 16x9 profile has lobby screen images"
            else:
                plan = lobby_smelt.compose(profile.lobby_entry, shared, routines.typed("{SMELT_RATING}"))
                if plan is None:
                    reason = ("the routine steps don't match the verified plan, or SMELT_RATING can't be "
                              "read back (digits only, at most four)")
                else:
                    lobby_state["plan"], lobby_state["gates"] = plan, gates
        except Exception as exc:                                    # never let an optional path break the loop
            reason = f"{type(exc).__name__}: {exc}"
        if lobby_state["plan"] is None:
            app_log(f"WAVE_CHRONO_LOBBY_SMELT is on but unavailable: {reason}. The protective stop is unchanged.")
        else:
            app_log("EXPERIMENTAL lobby smelting after a Chrono claim is ON (WAVE_CHRONO_LOBBY_SMELT); "
                    "supervised testing only. At most one per session; any unrecognised screen stops the run.")
        return lobby_state["plan"]
    chrono_diag = ChronoMatchDiagnostics(match) if chrono is not None else None   # D1/D2: observation only
    outcome = "STOPPED: MAX_HOURS reached."
    trace = storage_observer = boss_cue = startup_shadow = startup_adopter = arcana_observer = arcana_planner = None
    try:                                                            # A12 diagnostics: observation only, never a decision
        from scripts.loop_timing import LoopTiming
        timing = LoopTiming()
    except Exception as exc:
        timing = None
        app_log(f"loop timing unavailable: {type(exc).__name__}")
    arcana_actions_pending = False
    last_f_at = None
    try:
        with (args.output / "samples.csv").open("x", newline="", encoding="utf-8") as sf, \
             (args.output / "actions.csv").open("x", newline="", encoding="utf-8") as af:
            sw = csv.DictWriter(sf, fieldnames=("match", *TimelineRow.__dataclass_fields__))
            aw = csv.writer(af)
            sw.writeheader()
            aw.writerow(("seconds", "match", "intent", "status", "details"))
            sf.flush()
            af.flush()
            # EXPERIMENTAL, default OFF: guarded boss-phase recognition (BUG-002). Created only when the
            # setting is on; with it off nothing below runs and behavior is the verified runtime's.
            if getattr(settings, "WAVE_BOSS_PHASE", False):
                from scripts.boss_phase_runtime import BossPhaseCue    # imported only when enabled
                boss_cue = BossPhaseCue(on_error=app_log)
                app_log("EXPERIMENTAL boss-phase recognition is ON (WAVE_BOSS_PHASE); supervised testing only.")
            # EXPERIMENTAL, default OFF: observation-only startup assessment (Feature #7 phase C). It logs what
            # a screen-aware startup would conclude and never sends input or changes a decision.
            if getattr(settings, "WAVE_STARTUP_SHADOW", False):
                from scripts.startup_shadow import StartupShadow, black_cue
                startup_shadow = StartupShadow(chrono is not None)
                app_log("EXPERIMENTAL startup shadow assessment is ON (WAVE_STARTUP_SHADOW); observation only.")
            # EXPERIMENTAL, default OFF: guarded startup adoption (Feature #7), the first input-capable transition.
            # Only a final summary with a verified victory, an active One More Round button and no Chrono reward
            # that could be bypassed ever leads to one click; see scripts/startup_adopter.py.
            if getattr(settings, "WAVE_STARTUP_ADOPT", False):
                from scripts.startup_adopter import StartupAdopter
                startup_adopter = StartupAdopter(
                    chrono is not None, defeat=defeat_marker is not None,
                    advance=bool(getattr(settings, "WAVE_STARTUP_ADVANCE", False)),
                    hero=bool(getattr(settings, "WAVE_STARTUP_HERO", False)))
                app_log("EXPERIMENTAL startup adoption is ON (WAVE_STARTUP_ADOPT); supervised testing only.")
                if startup_adopter.advance:
                    app_log("EXPERIMENTAL startup screen advance is ON (WAVE_STARTUP_ADVANCE); supervised testing only.")
                if startup_adopter.hero:
                    app_log("EXPERIMENTAL startup hero hand-over is ON (WAVE_STARTUP_HERO); supervised testing only.")
            # EXPERIMENTAL, default OFF: observation-only Arcana Store observer (Feature #6). It watches frames the loop has
            # already classified and writes arcana_trace.csv; it never sends input and nothing reads its output.
            def arcana_key_ok():
                """The store key must be a known key that is none of the bot's own (Rune, heal, pause, quit, space)."""
                name = str(getattr(settings, "ARCANA_KEY", "")).lower()
                taken = {str(settings.ABILITY_KEY).lower(), str(getattr(settings, "HEAL_KEY", "x")).lower()}
                return (winapi.NAME_VKS.get(name) not in (None, 0x20, settings.PAUSE_KEY, settings.QUIT_KEY)
                        and name not in taken)

            if getattr(settings, "WAVE_ARCANA_OBSERVE", False):
                from scripts.arcana_observer import ArcanaObserver, DIGITS_RELATIVE, load_digits    # only when enabled
                try:
                    arcana_digits = load_digits(HERE / DIGITS_RELATIVE)
                except Exception as exc:
                    arcana_digits = None
                    app_log(f"Arcana reference digits unusable ({type(exc).__name__}); the balance will be unread.")
                arcana_observer = ArcanaObserver(args.output / "arcana_trace.csv", digits=arcana_digits, on_error=app_log)
                app_log("EXPERIMENTAL Arcana observation is ON (WAVE_ARCANA_OBSERVE); observation only: no clicks, no keys, no purchases."
                        + ("" if arcana_digits else " No reference digits found: the balance is not read."))
                # EXPERIMENTAL, default OFF (Feature #6, stage B1): plan only. Says which card it WOULD buy from shops the owner
                # opens by hand; no key, no click, no purchase, and nothing reads arcana_plan.csv.
                if getattr(settings, "WAVE_ARCANA_PLAN", False) or getattr(settings, "WAVE_ARCANA_BUY", False):
                    from scripts.arcana_planner import ArcanaPlanner      # only when enabled
                    arcana_planner = ArcanaPlanner(args.output / "arcana_plan.csv", observer=arcana_observer, root=HERE,
                                                   on_error=app_log)
                    if getattr(settings, "WAVE_ARCANA_BUY", False):
                        if arcana_planner.usable and arcana_key_ok():
                            # EXPERIMENTAL, default OFF, owner approval per stage (Feature #6, stages B2 to B4): act mode. The
                            # planner can only send through the two guarded callbacks defined with the other input helpers below.
                            arcana_planner.mode = arcana_planner.buyer.mode = "act"
                            arcana_planner.key = str(settings.ARCANA_KEY).lower()
                            arcana_actions_pending = True
                            app_log("EXPERIMENTAL Arcana BUYING is ON (WAVE_ARCANA_BUY): the bot will press "
                                    f"{str(settings.ARCANA_KEY).upper()} to open and close the Arcana Store and click cards, spending "
                                    "every point by the owner's order. Supervised testing only; F10 stops it.")
                        else:
                            app_log("WAVE_ARCANA_BUY is ON but the card references, the card order or the store key are unusable; "
                                    "buying is off (plan only).")
                    else:
                        app_log("EXPERIMENTAL Arcana planning is ON (WAVE_ARCANA_PLAN); plan only: it logs what it WOULD buy; "
                                "no clicks, no keys, no purchases." + ("" if arcana_planner.usable else
                                                                      " No card references or order found: nothing will be planned."))
            elif getattr(settings, "WAVE_ARCANA_PLAN", False) or getattr(settings, "WAVE_ARCANA_BUY", False):
                app_log("WAVE_ARCANA_PLAN and WAVE_ARCANA_BUY need WAVE_ARCANA_OBSERVE; they are off.")
            # Observation-only diagnostics (BUG-002); no effect on decisions.
            if getattr(settings, "WAVE_TRACE", True):
                trace = DetectorTrace(args.output / "detector_trace.csv", on_error=app_log)
                storage_observer = StorageObserver(
                    args.output / "storage_trace.csv", on_error=app_log,
                    classify=lambda grabbed: post.classify(normalize(grabbed)).screen)

            def log(intent, status, details):
                now = time.monotonic() - start
                aw.writerow((f"{now:.3f}", match, intent, status, details))
                af.flush()
                app_log(f"{now:7.2f}s M{match} {status:<14} {intent} {details}")
                if trace is not None:
                    trace.note(status, now, details)

            def startup_finish(ended_by, reason=""):
                """Feature #7 shadow: one startup summary row; observation only."""
                if startup_shadow is None:
                    return
                try:
                    done = startup_shadow.summary(ended_by, reason)
                    if done is not None:
                        log("startup", done[0], done[1])
                except Exception as exc:
                    app_log(f"startup shadow summary failed: {type(exc).__name__}")

            def chrono_summarize(ended_by, reason=""):
                """D1: exactly one per-match Chrono summary row; observation only."""
                if chrono_diag is None or chrono_diag.emitted:
                    return
                chrono_diag.emitted = True
                log("chrono", "match_summary", chrono_diag.summary(ended_by, reason))

            def diagnostic_note(kind, seconds, text):
                """A12: one line to bot.log and to timing_record.txt in the session folder. Deliberately NOT an actions.csv row,
                so the action log (what the runtime decided and did) is unchanged. Failure-isolated; never alters a decision."""
                try:
                    line = f"{kind} [{args.output.name}] {seconds:.2f}s: {text}"
                    app_log(line)
                    with open(args.output / "timing_record.txt", "a", encoding="utf-8") as handle:
                        handle.write(line + chr(10))
                except Exception:
                    pass

            def retention_text():
                """A12: what the bounded traces kept and dropped; observation only, never raises."""
                parts = []
                for label, owner in (("detector_trace", trace), ("arcana_trace", arcana_observer)):
                    try:
                        if owner is not None:
                            parts.append(f"{label} {owner.retention_text()}")
                    except Exception:
                        pass
                return ("; " + "; ".join(parts)) if parts else ""

            while not time_limit():
                tick = time.monotonic()
                now = tick - start
                if stop_requested():
                    outcome = "ABORTED: operator stop."
                    break
                if keys.paused:
                    if chrono_flow is not None:
                        outcome = "STOPPED: Chrono Rush sequence interrupted by pause; inspect current screen."
                        break
                    chrono_latch.streak = 0
                    log("", "paused", "operator pause; no input")
                    pause_started_at = time.monotonic()
                    while not stop_requested() and not time_limit():
                        status.state = "paused" if keys.paused else "resume: waiting for game focus"
                        if not keys.paused and foreground():
                            break
                        time.sleep(0.1)
                    else:
                        if keys.quit:
                            outcome = "ABORTED: operator stop."
                        break
                    resumed = time.monotonic()
                    last_pause_seconds = resumed - pause_started_at if pause_started_at is not None else None
                    # Discard pre-pause observation streaks, not action history.
                    last = None
                    prep_streak = hero_streak = cancel_streak = 0
                    summary_streak = victory_streak = defeat_streak = nav_streak = storage_streak = 0
                    nav_candidate = closeout_previous = None
                    uncertain_since = cooldown_since = last_heal = None
                    arm_since = resumed
                    if waiting_next:
                        next_since = resumed
                    if closeout_since is not None:
                        closeout_since = resumed
                    next_nav_at = max(next_nav_at, resumed)
                    monitor = ShadowMonitor(None, detector=lambda d, _: d)
                    preview = WaveActionPreview()
                    recovery = ResumeGate() if armed and not waiting_next and closeout_since is None else None
                    recovery_since = resumed if recovery is not None else None
                    was_stun = recovery_origin in {"stun", "pause_stun"}
                    recovery_origin = ("pause_stun" if was_stun else "pause") if recovery is not None else None
                    deferred_intent = None
                    if pending is not None:
                        # The old acknowledgement clock is no longer meaningful.
                        pending = (*pending[:4], resumed + 30, 0)
                    if startup_adopter is not None:
                        try:
                            startup_adopter.note_pause(resumed - start)
                        except Exception as exc:
                            app_log(f"startup adoption disabled: {type(exc).__name__}")
                            startup_adopter = None
                    if arcana_observer is not None:
                        arcana_observer.note_pause(now)
                    if arcana_planner is not None:
                        arcana_planner.note_pause(now)
                    if startup_shadow is not None:
                        try:
                            startup_shadow.note_pause()       # observation only: discard its settling window too
                        except Exception as exc:
                            # Like every other shadow operation: report the type once, switch the observer off,
                            # and let the normal resume sequence continue untouched.
                            app_log(f"startup shadow disabled: {type(exc).__name__}")
                            startup_shadow = None
                    log("", "resume", "fresh recognition; action counters and ending latch preserved")
                    continue
                if not foreground():
                    outcome = "ABORTED: focus loss."
                    break
                if not armed and not waiting_next and tick - arm_since > 120:
                    outcome = "ABORTED: no stable preparation/ready state within 120 seconds."
                    break
                if last is not None and tick - last > 2.5:
                    outcome = "ABORTED: observation gap."
                    if timing is not None:
                        diagnostic_note("gap_diagnostic", now, timing.gap_text(tick, last))   # measured values only
                    break
                if timing is not None:
                    timing.tick(tick, last, now)
                last = tick
                area = winapi.game_area()
                screen.refresh()
                w, h = screen.size
                captured_area = (screen.mon["left"], screen.mon["top"], w, h)
                if (not area or winapi._game_hwnd != hwnd or tuple(area) != captured_area
                        or w <= 0 or h <= 0 or w * 9 != h * 16):
                    outcome = "ABORTED: invalid game capture geometry."
                    break
                frame = screen.grab()
                if stop_requested():
                    outcome = "ABORTED: operator stop."
                    break
                if keys.paused:
                    continue  # discard captured frame and enter pause recovery
                if (not foreground() or winapi.game_area() != area
                        or winapi._game_hwnd != hwnd):
                    outcome = "ABORTED: focus or geometry changed during capture."
                    break
                if profile is None or profile.screen != (w, h):
                    profile = refit((w, h))
                    status.profile = str(profile)
                    templates = profile.templates()
                    stop_templates = [t for t in templates if t.kind == "stop"]
                    nav_templates = {t.name.lower(): t for t in templates
                                     if t.name.lower() in {"click_skip", "click_one_more_round",
                                                           "routine_storage_full"}}
                    if set(nav_templates) != {"click_skip", "click_one_more_round", "routine_storage_full"}:
                        outcome = "ABORTED: required original profile templates missing."
                        break
                    if not all(t.locked for t in nav_templates.values()):
                        outcome = "ABORTED: original templates must be position locked."
                        break
                if vision.best(vision.shrink(frame), stop_templates):
                    outcome = "STOPPED: original profile stop template recognized."
                    break
                image = normalize(frame)
                d = detect(image, wave)
                p = post.classify(image)
                if defeat_marker is not None:
                    p = defeat_adjust(p, defeat_marker.hit(image))   # a positively seen DEFEAT banner labels the screen
                boss_info = None
                if boss_cue is not None:
                    d, boss_info = boss_cue.apply(d, p, image, getattr(wave, "f_glyph", None))
                    if boss_info is not None and boss_info["applied"]:
                        status.stats["boss phase upgrades"] += 1
                        if boss_cue.upgrades == 1:
                            log("", "boss_phase", "experimental cue recognised combat where the standard detector "
                                "saw none (first time this session); scores are in detector_trace.csv")
                row = combine(now, d.phase.value, d.rune.value, p.screen, p.markers)
                sw.writerow({"match": match, **asdict(row)})
                sf.flush()
                if startup_shadow is not None and not armed and not waiting_next:
                    try:
                        # The Chrono detector runs only on unknown frames (to tell a lobby or event page from
                        # nothing); every other value was already computed for this tick.
                        shadow_chrono = (chrono.classify(frame)
                                         if chrono is not None and startup_shadow.wants_chrono(row.screen) else None)
                        shadow_cue = black_cue(frame) if row.screen == "unknown" else None
                        for shadow_status, shadow_details in startup_shadow.feed(now, row, shadow_chrono, shadow_cue):
                            log("startup", shadow_status, shadow_details)
                    except Exception as exc:
                        app_log(f"startup shadow disabled: {type(exc).__name__}")
                        startup_shadow = None
                if arcana_observer is not None:
                    arcana_observer.feed(now, match, row, image)      # observation only; isolated, never raises
                status.state = f"wave mode: match {match} / {row.screen} / Rune {row.visible_rune}"

                def safe_input():
                    return (foreground() and not stop_requested() and not keys.paused
                            and not time_limit() and winapi.game_area() == area and winapi._game_hwnd == hwnd
                            and time.monotonic() - tick <= 0.75)

                def arcana_press(name):
                    """The only key path of the Arcana runner: guarded like every other key (focus, stop, pause, tick age) and
                    refused while the key is physically held."""
                    vk = winapi.NAME_VKS.get(name)
                    if vk is None or not safe_input() or winapi.user32.GetAsyncKeyState(vk) & 0x8000:
                        return False
                    inputs.press(name)
                    status.stats["Arcana key presses"] += 1
                    log("arcana", "attempt", f"{name} tap; not acknowledged by this line")
                    return True

                def arcana_click(point):
                    """The only click path of the Arcana runner: the same guards as every click, then the mouse goes back to the
                    middle of the game, where the game itself leaves it."""
                    if point is None or not (0 <= point[0] < w and 0 <= point[1] < h):
                        return False
                    if not safe_input() or winapi.mouse_down():
                        return False
                    inputs.click(*screen.to_screen(point), park=screen.to_screen((w // 2, h // 2)))
                    status.stats["Arcana clicks"] += 1
                    log("arcana", "attempt", f"click at {point[0]},{point[1]}; not acknowledged by this line")
                    return True

                if arcana_planner is not None:
                    if arcana_actions_pending:                        # BUY only: bind the guarded callbacks once
                        arcana_actions_pending = False
                        arcana_planner.press, arcana_planner.click = arcana_press, arcana_click
                    # a visit may start only when the HUD shows a settled Rune state, no Rune tap is awaiting its
                    # acknowledgement, the last tap (a wave-end cancel) is a few seconds old (RC3 finding A) and the HUD is not in
                    # a state from which the Rune controller is about to tap (D-A4-2)
                    arcana_window = visit_window_open(row.screen, row.visible_rune,
                                                        None if last_f_at is None else time.monotonic() - last_f_at)
                    arcana_planner.feed(now, row, image, window_ok=arcana_window, rune_clear=pending is None,
                                        focus_ok=safe_input())

                def has_outcome(markers):
                    """A positive victory or defeat header. `defeat_header` exists only with WAVE_DEFEAT on."""
                    return "victory_header" in markers or "defeat_header" in markers

                def count_outcome():
                    """A completed match: a victory counts as before; a defeat is counted separately, never as a victory."""
                    nonlocal completed
                    if defeat_observed and not victory_observed:
                        status.stats["defeats"] += 1
                    else:
                        completed += 1
                        status.stats["victories"] += 1

                def click_local(point):
                    if point is None or not (0 <= point[0] < w and 0 <= point[1] < h):
                        return False
                    if not safe_input() or winapi.mouse_down():
                        return False
                    inputs.click(*screen.to_screen(point))
                    return True

                def guarded_smelt(origin="results"):
                    # The storage warning is checked by the caller on fresh
                    # frames. The original sequence is not screen-verified
                    # step by step; stop on any interruption. The lobby
                    # origin (BUG-008, experimental) runs the same routine
                    # through a verified plan: see scripts/lobby_smelt.py.
                    if not settings.RUN_ROUTINES or smelt_used:
                        return False
                    verifier = None
                    if origin == "lobby":
                        steps = lobby_smelt_plan()
                        if steps is not None:
                            from scripts import lobby_smelt
                            verifier = lobby_smelt.GateVerifier(lobby_state["gates"], screen,
                                                                routines.typed("{SMELT_RATING}"))
                    else:
                        steps = profile.routines.get("storage_full")
                    if not steps or not safe_input():
                        return False
                    status.state = "running guarded storage-full routine"
                    log("storage_full", "attempt",
                        ("lobby origin, screens verified; " if verifier else "original profile sequence; ")
                        + "rating=" + str(settings.SMELT_RATING))
                    def guard():
                        return (not stop_requested() and not keys.paused
                                and not time_limit() and foreground()
                                and winapi.game_area() == area and winapi._game_hwnd == hwnd)
                    if storage_observer is not None:
                        storage_observer.arm(frame)      # observation only; no decision uses it
                    extra = {"verifier": verifier} if verifier is not None else {}
                    if not routines.run_guarded("storage_full", steps, screen, guard,
                                                observer=storage_observer, **extra):
                        return False
                    status.stats["storage_full routines"] += 1
                    log("storage_full", "sequence_done", "waiting for next-match recognition")
                    return True

                # A claim sequence owns menu input exclusively. Never fall
                # through to replay, SPACE, smelting, or Rune input mid-sequence.
                if chrono_flow is not None:
                    if row.screen in {"preparation", "combat", "blessing_shop"}:
                        outcome = "STOPPED: gameplay returned during Chrono Rush sequence."
                        break
                    obs = chrono.classify(frame)
                    small = vision.shrink(frame)
                    storage_hit = vision.best(small, [nav_templates["routine_storage_full"]])
                    summary = (row.screen == "final_summary" and victory_observed
                               and "victory_header" in p.markers and "summary" in p.markers
                               and bool(vision.best(small, [nav_templates["click_one_more_round"]],
                                                    skip_dimmed=True)))
                    # If the warning appears before leaving the verified summary,
                    # preserve the original smelt path. The reward stays unclaimed.
                    if storage_hit and chrono_flow.stage == "summary":
                        log("chrono", "deferred", "storage warning before departure; original smelt path")
                        chrono_diag.note_deferred(now)
                        chrono_flow = None
                        chrono_latch = RewardLatch()
                        # Fall through to the existing closeout storage handling.
                    else:
                        was_verified = chrono_flow.claim_verified
                        intent = chrono_flow.observe(
                            tick, obs, summary=summary,
                            next_match=row.screen in {"match_found", "map_loading", "hero_selection"},
                            storage_warning=bool(storage_hit), solo_verified=obs.solo_verified)
                        status.state = f"Chrono Rush: {chrono_flow.stage}"
                        if chrono_flow.stage == "storage_handoff":
                            # Verified claim, then the storage warning in two samples (WAVE_CHRONO_LOBBY_SMELT).
                            log("chrono", "storage_handoff", "claim verified; storage warning in two samples; "
                                "lobby smelt, once")
                            chrono_summarize("storage_handoff")
                            if smelt_used or lobby_state["done"] >= LOBBY_SMELT_SESSION_CAP:
                                handoff_stop = ("STOPPED: Chrono Rush storage warning; lobby smelting was already "
                                            "used this session.")
                            elif not guarded_smelt("lobby"):
                                handoff_stop = ("STOPPED: Chrono Rush lobby smelting stopped at a safety check or an "
                                            "interruption; inspect the Hero or Forge screen.")
                            else:
                                handoff_stop = None
                            if handoff_stop is not None:
                                outcome = handoff_stop
                                try:
                                    ok, encoded = cv2.imencode(".png", screen.grab())
                                    if ok:
                                        (args.output / "chrono_stop.png").write_bytes(encoded.tobytes())
                                except Exception:
                                    pass
                                break
                            smelt_used = True
                            lobby_state["done"] += 1
                            chrono_flow = None
                            launch_intent = "storage_full"
                            waiting_next = True
                            next_since = time.monotonic()
                            replay_seen = hero_verified = hero_attempted = False
                            hero_streak = cancel_streak = prep_streak = storage_streak = 0
                            last_replay_at = None
                            last = None            # the routine took about 20 s: the observation gap restarts, as after the results routine
                            if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                                outcome = "ABORTED: operator stop."
                                break
                            continue
                        if chrono_flow.error:
                            outcome = f"STOPPED: Chrono Rush {chrono_flow.error}."
                            try:
                                ok, encoded = cv2.imencode(".png", frame)
                                if ok:
                                    (args.output / "chrono_stop.png").write_bytes(encoded.tobytes())
                            except Exception:
                                pass
                            break
                        if chrono_flow.claim_verified and not was_verified:
                            status.stats["chrono claims"] += 1
                            chrono_diag.note_claim_verified(now)
                            log("claim_tokens", "acknowledged", "reward confirmation and zero balance observed")
                        if intent:
                            log(intent, "attempt", f"Chrono Rush; stage={chrono_flow.stage}")
                            if intent in {"leave_summary", "leave_chrono"}:
                                if (not safe_input()
                                        or winapi.user32.GetAsyncKeyState(0x1B) & 0x8000):
                                    outcome = "STOPPED: Chrono Rush Escape preflight failed."
                                    break
                                inputs.press("esc")
                            else:
                                point = {"open_chrono": (1100, 214),
                                         "claim_tokens": (220, 571),
                                         "start_match": (1125, 596)}[intent]
                                if not click_local((round(point[0] * w / 1280),
                                                    round(point[1] * h / 720))):
                                    outcome = "STOPPED: Chrono Rush click preflight failed."
                                    break
                                status.stats["click_chrono"] += 1
                            if intent == "leave_summary":
                                completed += 1
                                status.stats["victories"] += 1
                                log("", "match_complete", "verified victory; Chrono Rush detour")
                        if chrono_flow.stage == "done":
                            chrono_summarize("chrono_flow_done")
                            log("chrono_start", "acknowledged", row.screen)
                            chrono_flow = None
                            launch_intent = "chrono_start"
                            waiting_next = True
                            next_since = tick
                            replay_seen = True
                            hero_verified = hero_attempted = False
                            hero_streak = cancel_streak = prep_streak = 0
                            last_replay_at = None
                            # Existing next-match recognition handles this frame.
                        else:
                            if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                                outcome = "ABORTED: operator stop."
                                break
                            continue

                # Only after a verified replay or storage routine. No F
                # until the next match is positively recognized.
                if waiting_next:
                    if tick - next_since >= 120:
                        outcome = "STOPPED: replay/hero/preparation not confirmed within 120 seconds."
                        break
                    if row.screen in {"match_found", "map_loading", "hero_selection"}:
                        if not replay_seen:
                            log(launch_intent, "acknowledged", row.screen)
                        replay_seen = True
                    small = vision.shrink(frame)
                    storage_hit = vision.best(small, [nav_templates["routine_storage_full"]])
                    storage_streak = storage_streak + 1 if storage_hit else 0
                    if storage_hit:
                        if replay_seen or smelt_used or not settings.RUN_ROUTINES:
                            outcome = "STOPPED: storage warning after launch, repeat routine, or smelting disabled."
                            break
                        if storage_streak >= 2:
                            if not guarded_smelt():
                                outcome = "STOPPED: smelting interrupted or unavailable; inspect gear screen."
                                break
                            smelt_used = True
                            launch_intent = "storage_full"
                            last = None
                            next_since = time.monotonic()
                            storage_streak = 0
                        if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                            outcome = "ABORTED: operator stop."
                            break
                        continue
                    # Backup retries retain the original configured interval
                    # and count, but a stuck replay alone cannot prove full
                    # storage. Do not start destructive menu actions on it.
                    if (not replay_seen and not smelt_used and settings.RUN_ROUTINES
                            and settings.BACKUP_ROUTINE_AFTER > 0
                            and row.screen == "final_summary"
                            and has_outcome(p.markers) and "summary" in p.markers
                            and last_replay_at is not None
                            and tick - last_replay_at >= settings.REPEAT_CLICK_AFTER):
                        retry = vision.best(small, [nav_templates["click_one_more_round"]], skip_dimmed=True)
                        if retry:
                            if replay_clicks >= settings.BACKUP_ROUTINE_AFTER:
                                outcome = "STOPPED: replay retry threshold reached without positive storage warning."
                                break
                            t, score, pos = retry
                            if not click_local(vision.click_point(t, pos, profile.click_at)):
                                if keys.paused and not keys.quit:
                                    continue
                                outcome = "ABORTED: replay retry preflight failed."
                                break
                            replay_clicks += 1
                            last_replay_at = time.monotonic()
                            status.stats["click_one_more_round"] += 1
                            log("replay", "retry", f"try {replay_clicks}; score={score:.3f}")
                            continue
                    if row.screen == "hero_selection":
                        thor = hero_score(image, "thor") >= 0.90
                        confirm = hero_score(image, "confirm") >= 0.90
                        cancel = hero_score(image, "cancel") >= 0.90
                        hero_streak = hero_streak + 1 if thor and confirm and not cancel else 0
                        cancel_streak = cancel_streak + 1 if thor and cancel and not confirm else 0
                        if hero_streak >= 2 and not hero_attempted:
                            # The tight crop was measured at 1920x1080; click its centre.
                            point = (round(1685 * w / 1920), round(729 * h / 1080))
                            log("confirm_thor", "attempt", "Thor + Nightmare 1 + CONFIRM")
                            if not click_local(point):
                                if keys.paused and not keys.quit:
                                    continue
                                outcome = "ABORTED: hero confirmation preflight failed."
                                break
                            hero_attempted = True
                            status.stats["click_confirm_thor"] += 1
                        if cancel_streak >= 2 and hero_attempted and not hero_verified:
                            hero_verified = True
                            log("confirm_thor", "acknowledged", "Thor + CANCEL observed")
                    else:
                        hero_streak = cancel_streak = 0
                    prep_streak = prep_streak + 1 if (
                        replay_seen and hero_verified and row.screen == "preparation"
                        and row.visible_rune == "ready") else 0
                    if prep_streak >= 2:
                        chrono_summarize("next_match")
                        match += 1
                        chrono_diag = ChronoMatchDiagnostics(match) if chrono is not None else None
                        waiting_next = False
                        armed = True
                        monitor = ShadowMonitor(None, detector=lambda d, _: d)
                        preview = WaveActionPreview()
                        pending = None
                        uncertain_since = closeout_since = closeout_previous = None
                        closeout_seen = {"screens": [], "markers": [], "replay_last": False, "replay_ever": False,
                                         "skip_last": False, "skip_ever": False}
                        summary_streak = victory_streak = defeat_streak = 0
                        victory_observed = defeat_observed = False
                        attempts = acknowledged = interrupted = skip_count = nav_streak = 0
                        retry_budget = RecoveryRetryBudget()
                        deferred_intent = None
                        confirmed_cancels = 0
                        smelt_used = summary_verified = False
                        chrono_latch = RewardLatch()
                        chrono_flow = None
                        storage_streak = replay_clicks = 0
                        last_replay_at = None
                        launch_intent = "replay"
                        terminal_interruption = False
                        last_nav_report = -100.
                        nav_candidate = None
                        next_nav_at = 0.
                        cooldown_since = last_heal = None
                        status.stats["matches"] += 1
                        log("", "armed", "fresh Rune controller")
                    else:
                        if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                            outcome = "ABORTED: operator stop."
                            break
                        continue

                if not armed:
                    if startup_adopter is not None and not waiting_next:
                        adopt = None
                        try:
                            # Read-only: the reward-card detector runs on card screens so a claimable card that was
                            # SEEN blocks the replay (S1c). It sends no input and runs only with the Chrono setting on.
                            adopt_chrono = (chrono.classify(frame)
                                            if chrono is not None and row.screen in ("progression", "results") else None)
                            adopt = startup_adopter.step(
                                now, row, lambda: vision.best(vision.shrink(frame), [nav_templates["click_one_more_round"]],
                                                              skip_dimmed=True), chrono_obs=adopt_chrono,
                                skip_provider=lambda: vision.best(vision.shrink(frame), [nav_templates["click_skip"]],
                                                                  skip_dimmed=True),
                                hero_provider=lambda: (hero_score(image, "thor") >= 0.90, hero_score(image, "confirm") >= 0.90,
                                                       hero_score(image, "cancel") >= 0.90))
                            for adopt_status, adopt_details in adopt.rows:
                                log("startup", adopt_status, adopt_details)
                        except Exception as exc:
                            app_log(f"startup adoption disabled: {type(exc).__name__}")
                            startup_adopter = adopt = None
                        if adopt is not None and adopt.action == "guarded_replay":
                            t, score, pos = adopt.replay_hit
                            point = vision.click_point(t, pos, profile.click_at)
                            if not click_local(point):
                                if keys.paused and not keys.quit:
                                    continue
                                outcome = "ABORTED: startup replay preflight failed."
                                break
                            startup_adopter.note_click(now)
                            # An adopted replay is not a match and not a victory: its Rune history is unknown.
                            # A replay adopted from a defeat is counted on its own line.
                            status.stats["adopted defeat replays" if startup_adopter.outcome == "defeat"
                                         else "adopted replays"] += 1
                            log("replay", "attempt", f"original template score={score:.3f} " + startup_adopter.replay_text())
                            status.stats["click_one_more_round"] += 1
                            replay_clicks = 1
                            last_replay_at = time.monotonic()
                            launch_intent = "replay"
                            waiting_next = True
                            next_since = time.monotonic()
                            replay_seen = hero_verified = hero_attempted = False
                            hero_streak = cancel_streak = prep_streak = 0
                            startup_finish("adopted_replay")
                            continue
                        if adopt is not None and adopt.action == "advance_space":
                            # The same bounded SPACE rule as the closeout below: the original template on screen on two
                            # consecutive samples, 3 s apart, at most five presses, no key held.
                            if not safe_input() or winapi.user32.GetAsyncKeyState(0x20) & 0x8000:
                                if keys.paused and not keys.quit:
                                    continue
                                outcome = "ABORTED: startup SPACE preflight failed."
                                break
                            log("space", "attempt", f"startup advance; original SPACE template score={adopt.skip_hit[1]:.3f}")
                            inputs.press("space")
                            status.stats["click_skip"] += 1
                            status.stats["adopted advances"] += 1
                            startup_adopter.note_space(now)
                        if adopt is not None and adopt.action == "hero_handoff":
                            # No click here: the next-match wait below performs its own single guarded Confirm for Thor,
                            # waits for the acknowledgement and for preparation, exactly as after a replay.
                            startup_adopter.note_handoff()
                            status.stats["adopted hero hand-overs"] += 1
                            log("startup", "hero_handoff", "verified Thor and an active Confirm; the next-match wait takes over")
                            launch_intent = "startup_hero"
                            waiting_next = True
                            next_since = time.monotonic()
                            replay_seen = True
                            hero_verified = hero_attempted = False
                            hero_streak = cancel_streak = prep_streak = 0
                            last_replay_at = None
                            startup_finish("hero_handoff")
                            continue
                    prep_streak = prep_streak + 1 if (
                        row.screen == "preparation" and row.visible_rune == "ready") else 0
                    if prep_streak >= 2:
                        armed = True
                        status.stats["matches"] += 1
                        log("", "armed", "stable preparation and ready; first match")
                        startup_finish("armed")
                    else:
                        if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                            outcome = "ABORTED: operator stop."
                            break
                        continue

                # Closeout permanently disables Rune input for this match.
                # Menu input still requires independently confirmed victory.
                valid = row.screen in {"preparation", "combat"} and row.visible_rune != "unknown"
                ability = (ability_detector.classify(frame) if closeout_since is None
                           and row.screen in {"preparation", "combat", "unknown"}
                           and row.reason in {"wave_observed", "no_positive_classification"} else None)
                if trace is not None:
                    trace.record(now, match, d, p, row, ability, image=image,
                                 f_glyph=getattr(wave, "f_glyph", None),
                                 recovery=recovery_origin, closeout=closeout_since is not None,
                                 pending=pending[0] if pending is not None else "", boss=boss_info)
                terminal_candidate = (
                    pending is not None and pending[0] == "activate"
                    and pending[1] == "combat" and confirmed_cancels == 4
                    and attempts == acknowledged + interrupted + 1
                )
                if closeout_since is None:
                    reason = None
                    if (d.phase in (Phase.MATCH_ENDING, Phase.POST_MATCH)
                            or p.screen in {"victory_banner", "mvp", "progression", "results", "final_summary"}):
                        reason = "match ending/results evidence"
                    elif row.reason in {"classifier_disagreement", "unresolved_screen_markers"}:
                        outcome = "ABORTED: conflicting or unresolved screen evidence."
                        break
                    elif row.screen not in {"preparation", "combat", "unknown", "blessing_shop"}:
                        outcome = "ABORTED: unexpected lifecycle screen."
                        break
                    elif ability is not None and ability.state == "blocked":
                        if recovery_origin not in {"stun", "pause_stun"}:
                            if pending is not None and time.monotonic() > pending[4]:
                                outcome = "ABORTED: acknowledgement expired before blocked HUD evidence."
                                break
                            origin = "pause_stun" if recovery_origin == "pause" else "stun"
                            deferred_intent = (preview.take_pending_intent()
                                               if pending is None and origin == "stun" else None)
                            recovery = ResumeGate()
                            recovery_since = tick
                            recovery_origin = origin
                            cooldown_since = last_heal = None
                            log("", "stun_detected", f"label={ability.label:.3f}; disabled={ability.disabled:.3f}; normal={ability.normal:.3f}")
                            log("", "stun_recovery_pending", "waiting for three positively clear, consistent HUD observations")
                        elif recovery.candidate is not None:
                            log("", "stun_redetected", "clear observation streak reset")
                        uncertain_since = None
                    elif recovery_origin in {"stun", "pause_stun"}:
                        uncertain_since = None
                    elif row.screen == "blessing_shop" or valid:
                        uncertain_since = None
                    elif uncertain_since is None:
                        uncertain_since = tick
                    elif recovery is None and tick - uncertain_since >= 3:
                        if pending is not None:
                            # Do not retry an unresolved tap. Preserve the
                            # existing terminal-interruption/closeout rules.
                            reason = "HUD uncertain with Rune acknowledgement pending"
                        else:
                            # Missing HUD alone is not proof of match ending.
                            # Retain the advisor's phase and one-shot history.
                            recovery = ResumeGate()
                            recovery_since = uncertain_since
                            recovery_origin = "hud"
                            cooldown_since = last_heal = None
                            log("", "hud_suspended", "HUD uncertain for three seconds; waiting for fresh gameplay or ending evidence")
                    # A fast boss kill can remove the HUD before the final
                    # activation is acknowledged. Timeout may precede the
                    # three-second uncertainty timer; latch off F now, not
                    # terminate observation. Never grant a fake acknowledgement.
                    if (reason is None and terminal_candidate
                            and recovery_origin not in {"stun", "pause_stun"}
                            and time.monotonic() > pending[4]
                            and row.screen == "unknown"
                            and row.reason == "no_positive_classification"):
                        reason = "final activation timeout with HUD absent"
                    if reason is not None:
                        closeout_since = tick
                        recovery = recovery_since = recovery_origin = None
                        deferred_intent = None
                        log("", "input_disabled", reason + "; Rune input latched off")
                        if pending is not None:
                            terminal_interruption = terminal_candidate
                            log(pending[0], "unacknowledged",
                                "possible terminal interruption; victory required"
                                if terminal_interruption else
                                "input disabled before acknowledgement")
                            pending = None

                if closeout_since is not None:
                    if row.screen != closeout_previous:
                        log("", "closeout", f"{row.screen}; phase={row.raw_phase}; markers={row.markers}; {row.reason}")
                        closeout_previous = row.screen
                    try:                                   # diagnostics only; can never change a decision
                        if row.screen not in closeout_seen["screens"]:
                            closeout_seen["screens"].append(row.screen)
                        for marker in p.markers:
                            if marker not in closeout_seen["markers"]:
                                closeout_seen["markers"].append(marker)
                    except Exception:
                        pass
                    if row.screen in {"preparation", "combat", "blessing_shop"}:
                        outcome = "STOPPED: gameplay returned after Rune input was disabled."
                        break
                    victory_frame = (row.screen == "victory_banner" or
                                     (row.screen in {"progression", "results", "final_summary"}
                                      and "victory_header" in p.markers))
                    victory_streak = victory_streak + 1 if victory_frame else 0
                    if victory_streak >= 2 and not victory_observed:
                        victory_observed = True
                        log("", "victory_seen", "two consecutive positive victory observations")
                    defeat_frame = (defeat_marker is not None
                                    and row.screen in {"progression", "results", "final_summary"}
                                    and "defeat_header" in p.markers and "victory_header" not in p.markers)
                    defeat_streak = defeat_streak + 1 if defeat_frame else 0
                    if defeat_streak >= 2 and not defeat_observed and not victory_observed:
                        defeat_observed = True
                        log("", "defeat_seen", "two consecutive positive defeat observations")
                    outcome_observed = victory_observed or defeat_observed
                    if chrono is not None:
                        chrono_obs = None
                        eligible_card = False
                    if chrono is not None and not chrono_latch.available:
                        eligible_card = (row.screen in {"progression", "results"}
                                         and "victory_header" in p.markers
                                         and d.phase not in {Phase.PREPARATION, Phase.COMBAT})
                        chrono_obs = chrono.classify(frame) if eligible_card else None
                        card = chrono_obs.card if chrono_obs is not None else "absent"
                        if chrono_latch.observe(card, eligible_card):
                            log("chrono", "available", "two positive reward-card observations")
                            chrono_diag.note_latched(now)
                    if chrono is not None:
                        chrono_diag.tick(now, eligible_card, chrono_obs, chrono_latch.streak, chrono_latch.available)
                    summary_frame = (row.screen == "final_summary"
                                     and has_outcome(p.markers)
                                     and "summary" in p.markers)
                    summary_streak = summary_streak + 1 if summary_frame else 0
                    if summary_streak >= 2 and outcome_observed:
                        summary_verified = True
                    if row.screen in {"match_found", "map_loading", "hero_selection"}:
                        outcome = "STOPPED: unexpected next-match screen before replay."
                        break
                    if tick - closeout_since >= 90:
                        # Description only (scripts/stop_diagnostics.py): the 90 s limit and the stop are unchanged.
                        outcome = safe_text(closeout_text,
                            LEGACY_CLOSEOUT_TIMEOUT, closeout_seconds=tick - closeout_since, screen=row.screen,
                            reason=row.reason, phase=row.raw_phase, markers=p.markers,
                            victory_verified=victory_observed, victory_streak=victory_streak,
                            summary_verified=summary_verified, summary_streak=summary_streak,
                            replay_last=closeout_seen["replay_last"], replay_ever=closeout_seen["replay_ever"],
                            skip_last=closeout_seen["skip_last"], skip_ever=closeout_seen["skip_ever"],
                            space_presses=skip_count, screens=closeout_seen["screens"],
                            markers_seen=closeout_seen["markers"],
                            chrono_latched=bool(chrono is not None and chrono_latch.available))
                        break

                    small = vision.shrink(frame)
                    storage_hit = vision.best(small, [nav_templates["routine_storage_full"]])
                    storage_streak = storage_streak + 1 if storage_hit else 0
                    if storage_hit:
                        if not settings.RUN_ROUTINES or smelt_used:
                            outcome = "STOPPED: storage full; smelting disabled or already attempted."
                            break
                        if (not summary_verified or (interrupted > 0 and acknowledged == 0)
                                or not accounted(attempts, acknowledged, interrupted, terminal=terminal_interruption)):
                            outcome = "STOPPED: storage warning without verified match closeout."
                            break
                        if storage_streak >= 2:
                            if chrono_latch.available:
                                log("chrono", "deferred", "storage warning; original smelt path")
                                chrono_diag.note_deferred(now)
                            if not guarded_smelt():
                                outcome = "STOPPED: smelting interrupted or unavailable; inspect gear screen."
                                break
                            smelt_used = True
                            count_outcome()
                            log("", "match_complete",
                                ("defeat" if defeat_observed and not victory_observed else "victory")
                                + " and final summary confirmed before storage routine")
                            launch_intent = "storage_full"
                            waiting_next = True
                            next_since = time.monotonic()
                            replay_seen = hero_verified = hero_attempted = False
                            hero_streak = cancel_streak = prep_streak = storage_streak = 0
                            last = None
                        if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                            outcome = "ABORTED: operator stop."
                            break
                        continue
                    replay_hit = vision.best(small, [nav_templates["click_one_more_round"]],
                                             skip_dimmed=True)
                    skip_hit = vision.best(small, [nav_templates["click_skip"]],
                                           skip_dimmed=True)
                    closeout_seen["replay_last"], closeout_seen["skip_last"] = bool(replay_hit), bool(skip_hit)
                    closeout_seen["replay_ever"] = closeout_seen["replay_ever"] or bool(replay_hit)
                    closeout_seen["skip_ever"] = closeout_seen["skip_ever"] or bool(skip_hit)
                    if tick - last_nav_report >= 5:
                        scores = []
                        for name in ("click_skip", "click_one_more_round"):
                            t = nav_templates[name]
                            score, _, contrast = vision.find(small, t)
                            scores.append(f"{name}={score:.3f}/{vision.threshold(t):.3f}, contrast={contrast:.2f}")
                        log("", "nav_evidence", f"victory={victory_observed}; "
                            + (f"defeat={defeat_observed}; " if defeat_marker is not None else "") + "; ".join(scores))
                        last_nav_report = tick
                    # Replay requires BOTH the independent summary classifier and
                    # the original active yellow button.
                    if summary_streak >= 2 and outcome_observed and replay_hit:
                        all_accounted = acknowledged > 0 and accounted(attempts, acknowledged, interrupted, require_attempt=True)
                        final_interrupted = terminal_interruption and attempts == acknowledged + interrupted + 1
                        if defeat_observed and not victory_observed:
                            # A death can interrupt the Rune controller anywhere, so the acknowledgement accounting that
                            # protects a victory is reported here and does not gate the replay after a defeat.
                            if not (all_accounted or final_interrupted):
                                log("", "defeat_accounting", f"attempts={attempts}; acknowledged={acknowledged}; "
                                    f"interrupted={interrupted}; not gating the replay after a defeat")
                        elif not (all_accounted or final_interrupted):
                            outcome = "STOPPED: victory observed but nonterminal Rune attempt unacknowledged."
                            break
                        if chrono is not None and chrono_latch.available:
                            chrono_flow = ChronoFlow(tick, storage_handoff=lobby_smelt_plan() is not None)
                            log("chrono", "begin", "verified summary; exclusive collection sequence")
                            chrono_diag.note_begin(now)
                            if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                                outcome = "ABORTED: operator stop."
                                break
                            continue
                        t, score, pos = replay_hit
                        point = vision.click_point(t, pos, profile.click_at)
                        if not click_local(point):
                            if keys.paused and not keys.quit:
                                continue
                            outcome = "ABORTED: replay preflight failed."
                            break
                        count_outcome()
                        kind = "defeat" if defeat_observed and not victory_observed else "victory"
                        log("", "match_complete",
                            f"{kind} and final summary confirmed; final Rune unacknowledged"
                            if final_interrupted else f"{kind} and final summary confirmed")
                        chrono_summarize("replay")
                        log("replay", "attempt", f"original template score={score:.3f}")
                        status.stats["click_one_more_round"] += 1
                        replay_clicks = 1
                        last_replay_at = time.monotonic()
                        launch_intent = "replay"
                        waiting_next = True
                        next_since = time.monotonic()
                        replay_seen = hero_verified = hero_attempted = False
                        hero_streak = cancel_streak = prep_streak = 0
                        continue

                    # SPACE is the original skip template, not a blind timer.
                    # Unknown frames may be an MVP animation; require prior
                    # positive victory, no conflicting evidence, no final button,
                    # and never use SPACE on a known gameplay/hero screen.
                    eligible = (outcome_observed and not replay_hit and skip_hit
                                and row.screen in {"victory_banner", "mvp", "progression", "results", "unknown"}
                                and row.reason not in {"classifier_disagreement", "unresolved_screen_markers"}
                                and d.phase not in {Phase.PREPARATION, Phase.COMBAT})
                    candidate = "space" if eligible else None
                    nav_streak = nav_streak + 1 if candidate and candidate == nav_candidate else int(bool(candidate))
                    nav_candidate = candidate
                    if nav_streak >= 2 and tick >= next_nav_at:
                        if skip_count >= 5:
                            outcome = "STOPPED: bounded SPACE advancement limit."
                            break
                        if not safe_input() or winapi.user32.GetAsyncKeyState(0x20) & 0x8000:
                            if keys.paused and not keys.quit:
                                continue
                            outcome = "ABORTED: SPACE preflight failed."
                            break
                        if chrono_diag is not None:
                            chrono_diag.note_space(now)
                        log("space", "attempt", f"original SPACE template score={skip_hit[1]:.3f}"
                            + (" " + chrono_diag.space_text() if chrono_diag is not None else " [chrono=off]"))
                        if not safe_input():
                            if keys.paused and not keys.quit:
                                continue
                            outcome = "ABORTED: focus/stop changed before SPACE."
                            break
                        inputs.press("space")
                        status.stats["click_skip"] += 1
                        skip_count += 1
                        nav_streak = 0
                        next_nav_at = time.monotonic() + 3.

                    if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                        outcome = "ABORTED: operator stop."
                        break
                    continue

                # Recover from current visible state, even within the same wave.
                # A pending tap is never repeated merely because it was paused.
                recovered_intent = None
                if recovery is not None:
                    if tick - recovery_since >= 30:
                        if recovery_origin == "hud":
                            # Save only the already captured and classified game
                            # frame, not a new screenshot of the desktop.
                            try:
                                ok, encoded = cv2.imencode(".png", frame)
                                if ok:
                                    snapshot = args.output / "hud_timeout.png"
                                    snapshot.write_bytes(encoded.tobytes())
                                    log("", "hud_diagnostic", f"saved {snapshot.name}")
                                else:
                                    log("", "hud_diagnostic", "PNG encoding failed")
                            except Exception as exc:
                                log("", "hud_diagnostic", f"snapshot failed: {type(exc).__name__}")
                        if recovery_origin == "hud":
                            outcome = "STOPPED: HUD recovery not verified within 30 seconds."
                        else:
                            # Description only (scripts/stop_diagnostics.py): the stop itself is unchanged.
                            outcome = safe_text(pause_text,
                                LEGACY_RESUME_NOT_VERIFIED, origin=recovery_origin, pause_seconds=last_pause_seconds,
                                waited=tick - recovery_since,
                                pending=None if pending is None else (pending[0], pending[1], pending[2], pending[3]),
                                tap_age=(time.monotonic() - pending_tapped_at if pending_tapped_at is not None else None),
                                resumed_screen=row.screen, resumed_rune=row.visible_rune,
                                ability_state=ability.state if ability is not None else None, gate_evaluated=False)
                        break
                    stun_recovery = recovery_origin in {"stun", "pause_stun"}
                    if not observe_recovery(recovery, ability, row.screen, row.visible_rune, stun_recovery):
                        if recovery_origin != "pause":
                            # Keep the continuous observation clock and clear
                            # raw streaks without generating any new proposals.
                            masked = replace(d, phase=Phase.UNKNOWN, rune=Rune.UNKNOWN)
                            preview.observe(monitor.feed(now, masked))
                            status.state = ("stun recovery: waiting for clear, stable HUD" if stun_recovery
                                            else "HUD recovery: waiting for stable phase and Rune")
                        else:
                            status.state = "resume: verifying current phase and Rune"
                        if not wait(max(0, 0.5 - (time.monotonic() - tick))):
                            outcome = "ABORTED: operator stop."
                            break
                        continue
                    if pending is not None:
                        intent, phase, before, expected, deadline, streak = pending
                        reconciled = False
                        if recovery_origin == "stun":
                            resolution = resolve_pending(row.screen, row.visible_rune, pending,
                                                         retry_budget, monitor.advisor.confirmed_phase.value)
                            if resolution.status == "interrupted":
                                interrupted += 1
                                total_interrupted += 1
                                recovered_intent = resolution.retry_intent
                                log(intent, "interrupted", f"blocked HUD then {row.screen}/{row.visible_rune}; no acknowledgement")
                            elif resolution.status == "reconciled":
                                reconciled = True
                            else:
                                outcome = "STOPPED: unresolved stun recovery."
                                break
                        elif pending_reconciled(row.screen, row.visible_rune, phase, expected):
                            reconciled = True
                        else:
                            # Description only (scripts/stop_diagnostics.py): the stop itself is unchanged.
                            outcome = safe_text(pause_text,
                                LEGACY_PRE_PAUSE, origin=recovery_origin, pause_seconds=last_pause_seconds,
                                waited=tick - recovery_since, pending=(intent, phase, before, expected),
                                tap_age=(time.monotonic() - pending_tapped_at if pending_tapped_at is not None else None),
                                resumed_screen=row.screen, resumed_rune=row.visible_rune,
                                ability_state=ability.state if ability is not None else None)
                            break
                        if reconciled:
                            acknowledged += 1
                            total_acknowledged += 1
                            status.stats["Rune acknowledgements"] += 1
                            if intent == "cancel":
                                confirmed_cancels += 1
                            log(intent, "reconciled", "three fresh expected HUD observations after recovery; delivery causation unknown")
                        pending = None
                    elif recovery_origin == "stun" and deferred_matches(
                            deferred_intent, row.screen, row.visible_rune, monitor.advisor.confirmed_phase.value):
                        recovered_intent = deferred_intent
                    event = ("stun_recovered" if stun_recovery else
                             "hud_recovered" if recovery_origin == "hud" else "recovered")
                    log("", event, f"{row.screen}/{row.visible_rune}; "
                        + ("prior phase/action history preserved" if recovery_origin in {"hud", "stun"} else "fresh advisor"))
                    recovery = recovery_since = recovery_origin = None
                    uncertain_since = None
                    deferred_intent = None

                # Mask overlays and uncertain frames before the existing advisor.
                masked = d if valid else replace(d, phase=Phase.UNKNOWN, rune=Rune.UNKNOWN)
                sample = monitor.feed(now, masked)
                proposals = preview.observe(sample)
                retry_budget.observe_phase(sample.confirmed_phase.value)
                if recovered_intent is not None:
                    if proposals:
                        outcome = "ABORTED: recovery intent overlaps a new proposal."
                        break
                    proposals = preview.recovered_proposal(sample, recovered_intent)
                    if not proposals:
                        log(recovered_intent, "recovery_deferred", "current confirmed HUD no longer matches")

                if pending is not None:
                    intent, phase, before, expected, deadline, streak = pending
                    ack_now = (row.screen, row.visible_rune)

                    def ack_text(legacy, causes=()):
                        # Description only; it decides nothing (scripts/ack_diagnostics.py).
                        age = time.monotonic() - pending_tapped_at if pending_tapped_at is not None else 0.
                        return describe_abort(legacy, intent=intent, streak=streak, age=age, now_obs=ack_now,
                                              prev_obs=pending_prev, before=before, expected=expected,
                                              phase=phase, causes=causes)
                    causes = abort_causes(expired=time.monotonic() > deadline,
                                          overlay=row.screen == "blessing_shop",
                                          phase_changed=bool(valid and row.screen != phase))
                    if causes:
                        outcome = ack_text(LEGACY_ABORT, causes)
                        break
                    if valid and row.visible_rune in expected:
                        streak += 1
                    elif valid and row.visible_rune != before:
                        outcome = ack_text(LEGACY_CONTRADICTORY)
                        break
                    else:
                        streak = 0
                    if proposals:
                        outcome = ack_text(LEGACY_NEW_PROPOSAL)
                        break
                    if streak >= 2:
                        acknowledged += 1
                        total_acknowledged += 1
                        status.stats["Rune acknowledgements"] += 1
                        if intent == "cancel":
                            confirmed_cancels += 1
                        log(intent, "acknowledged", "two subsequent expected HUD observations")
                        pending = None
                    else:
                        pending = (intent, phase, before, expected, deadline, streak)
                        pending_prev = ack_now
                elif proposals:
                    if len(proposals) != 1 or not valid or attempts >= 12:
                        outcome = "ABORTED: ambiguous proposal or action limit."
                        break
                    proposal = proposals[0]
                    spec = {
                        "activate": ("combat", "ready", {"active"}),
                        "long_wave_activate": ("combat", "ready", {"active"}),
                        "cancel": ("preparation", "active", {"cooldown", "ready"}),
                    }.get(proposal.intent)
                    if (spec is None or (row.screen, row.visible_rune) != spec[:2]
                            or sample.confirmed_phase.value != spec[0]):
                        outcome = "ABORTED: proposal does not match current HUD."
                        break
                    if (not safe_input()
                            or winapi.user32.GetAsyncKeyState(0x46) & 0x8000):
                        if keys.paused and not keys.quit:
                            continue
                        outcome = "ABORTED: input preflight failed."
                        break
                    if not safe_input():
                        if keys.paused and not keys.quit:
                            continue
                        outcome = "ABORTED: stop or focus loss before dispatch."
                        break
                    inputs.press("f")
                    last_f_at = time.monotonic()
                    attempts += 1
                    total_attempts += 1
                    log(proposal.intent, "attempt", "one F tap; delivery not yet acknowledged")
                    status.stats["F presses"] += 1
                    pending = (proposal.intent, spec[0], spec[1], spec[2],
                               time.monotonic() + 3, 0)
                    pending_tapped_at, pending_prev = time.monotonic(), None

                # Optional healing, off by default. Only on observed combat
                # cooldown, never during preparation, pending F, or overlays.
                heal_eligible = (valid and row.screen == "combat"
                                 and row.visible_rune == "cooldown"
                                 and sample.confirmed_phase is Phase.COMBAT
                                 and pending is None and not proposals)
                if not heal_eligible:
                    cooldown_since = last_heal = None
                elif cooldown_since is None:
                    cooldown_since = tick
                elif (getattr(settings, "WAVE_HEAL", False)
                      and settings.HEAL_EVERY > 0
                      and tick - cooldown_since >= settings.HEAL_DELAY_POST_F
                      and (last_heal is None or tick - last_heal >= settings.HEAL_EVERY)):
                    vk = winapi.NAME_VKS.get(settings.HEAL_KEY.lower())
                    if (vk is None or vk in {0x46, 0x20, settings.PAUSE_KEY, settings.QUIT_KEY}
                            or not safe_input() or winapi.user32.GetAsyncKeyState(vk) & 0x8000):
                        if keys.paused and not keys.quit:
                            continue
                        outcome = "ABORTED: healing preflight failed."
                        break
                    inputs.press(settings.HEAL_KEY)
                    status.stats["X presses"] += 1
                    last_heal = time.monotonic()
                    log("heal", "attempt", "observed combat cooldown; not HUD acknowledged")

                wait_asked = max(0, (0.12 if arcana_planner is not None and arcana_planner.fast else 0.5)
                                 - (time.monotonic() - tick))
                wait_from = time.monotonic()
                if timing is not None:
                    timing.work_done(wait_from)
                if not wait(wait_asked):
                    outcome = "ABORTED: operator stop."
                    break
                if timing is not None:
                    timing.waited(wait_asked, wait_from, time.monotonic())

            if pending is not None:
                log(pending[0], "unacknowledged", outcome)
            if last_focus_failure is not None:
                observed_at, details = last_focus_failure
                age = time.monotonic() - observed_at
                if age <= 5:
                    log("", "focus_diagnostic", f"{details}; observation_age={age:.2f}s")
            startup_finish("session_end", outcome)
            chrono_summarize("session_end", outcome)
            if arcana_observer is not None:
                arcana_observer.finish(time.monotonic() - start, outcome)
            if arcana_planner is not None:
                arcana_planner.finish(time.monotonic() - start, outcome)
            if timing is not None:
                diagnostic_note("timing_summary", time.monotonic() - start, timing.summary_text() + retention_text())
            log("", "terminated", outcome)
    except KeyboardInterrupt:
        outcome = "ABORTED: Ctrl+C."
    except Exception as exc:
        outcome = f"ABORTED: {type(exc).__name__}: {exc}"
        raise
    finally:
        if trace is not None:
            trace.close()
        if storage_observer is not None:
            storage_observer.close()
        if arcana_observer is not None:
            arcana_observer.close()
        if arcana_planner is not None:
            arcana_planner.close()
        screen.sct.close()
        status.state, status.next_f = "stopped", None
        app_log(outcome)
        app_log(f"Matches completed: {completed}; Rune attempts: {total_attempts}; acknowledged: {total_acknowledged}; interrupted: {total_interrupted}; reports: {args.output}")
