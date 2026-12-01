"""Startup scenario set and snapshot for the Feature #7 Phase C equivalence test and golden dump (not a test module).

The golden file (tests/golden_startup_equivalence.json) was produced from the runtime BEFORE the shadow-mode change.
Comparing against it with the shadow setting off proves the startup and stop behavior did not change; comparing with
it on proves the observation changed no input, click, counter, sample row, outcome or ordinary detector call. The
only allowed differences are the new `startup` rows and extra Chrono classify calls, which are bounded separately.
"""
from unittest.mock import patch

try:
    from tests.chrono_scenarios import (CARD, LEAD, MATCH_FOUND, MVP, PROG, RES, SUMM, UNK, VB, lobby, obs, post)
    from tests.test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame
except ImportError:
    from chrono_scenarios import CARD, LEAD, MATCH_FOUND, MVP, PROG, RES, SUMM, UNK, VB, lobby, obs, post
    from test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame

from bloodhunt.wave_state import Phase
from scripts import chrono_detector as cd

CONFLICT = frame(Phase.COMBAT, screen="mvp", markers=("mvp",))      # phase says combat, screen says MVP
CLOSEOUT = [END] + [VB] * 2 + [MVP] * 4

SCENARIOS = {
    "start_in_preparation": dict(flow=ARM + [ACTIVE] * 3 + CLOSEOUT + [RES(), SUMM, SUMM, SUMM, MATCH_FOUND]),
    "start_in_combat": dict(flow=[ACTIVE] * 6),
    "start_in_combat_then_closeout": dict(flow=[ACTIVE] * 3 + CLOSEOUT + [RES(CARD), RES(CARD), SUMM, SUMM, SUMM]),
    "start_in_results_chrono_on": dict(flow=[RES(), PROG(), RES(CARD), RES(CARD), SUMM, SUMM, SUMM]),
    "start_in_results_chrono_off": dict(flow=[RES(), PROG(), RES(CARD), RES(CARD), SUMM, SUMM, SUMM], chrono=False),
    "start_at_final_summary_chrono_on": dict(flow=[SUMM] * 4),
    "start_at_final_summary_chrono_off": dict(flow=[SUMM] * 4, chrono=False),
    "start_in_lobby": dict(flow=[lobby(lobby=True, solo=True)] * 5 + ARM + [ACTIVE] * 3),
    "start_in_lobby_chrono_off": dict(flow=[lobby(lobby=True, solo=True)] * 5 + ARM + [ACTIVE] * 3, chrono=False),
    "start_on_event_page": dict(flow=[lobby(event="claim_candidate")] * 4),
    "start_in_unknown_then_arm": dict(flow=[UNK] * 4 + ARM + [ACTIVE] * 3),
    "start_in_unknown_forever_times_out": dict(flow=[UNK] * 250),
    "start_with_conflicting_evidence": dict(flow=[CONFLICT] * 4),
    "start_in_match_found": dict(flow=[MATCH_FOUND] * 4),
    "pause_during_startup": dict(flow=[UNK] * 4 + ARM + [ACTIVE] * 3, pause_after=2),
    "focus_loss_during_startup": dict(flow=[UNK] * 6, focus_after=3),
    "stop_during_startup": dict(flow=[UNK] * 8, stop_after=4),
}


# Scenarios added after the golden file was taken from the unmodified runtime: they are checked shadow ON versus
# shadow OFF (the OFF runs of every golden scenario already prove the runtime is unchanged).
EXTRA_SCENARIOS = {
    "results_window_undisturbed": dict(flow=[MVP] * 2 + [RES(CARD)] * 3 + [SUMM] * 3),
    "pause_inside_results_window": dict(flow=[MVP] * 2 + [RES(CARD)] * 3 + [SUMM] * 3, pause_after=3),
    "pause_before_the_window": dict(flow=[UNK] * 3 + [MVP] * 2 + [RES(CARD)] * 3 + [SUMM] * 3, pause_after=2),
}


# Pause and resume behavior. The golden file tests/golden_pause_equivalence.json was taken from the runtime
# BEFORE the pause-hook containment fix (c895ed0), so it also proves the fix changed nothing.
PAUSE_SCENARIOS = {
    "pause_after_arming": dict(flow=ARM + [ACTIVE] * 8, pause_after=6),
    "pause_with_pending_rune": dict(flow=ARM + [ACTIVE] * 8, pause_after=5),
    "pause_in_closeout": dict(flow=ARM + [ACTIVE] * 3 + CLOSEOUT + [RES(), PROG(), RES(CARD), RES(CARD), SUMM, SUMM, SUMM, MATCH_FOUND],
                              pause_after=11),
    "pause_during_chrono_flow": dict(flow=LEAD + [RES(), PROG(), RES(CARD), RES(CARD), RES(), SUMM, SUMM, SUMM, MATCH_FOUND],
                                     pause_after=22),
    "two_pauses": dict(flow=ARM + [ACTIVE] * 10, pause_after=[5, 9], pause_seconds=[1., 4.]),
    "long_pause": dict(flow=ARM + [ACTIVE] * 8, pause_after=6, pause_seconds=8.),
    "pause_during_startup_unknown": dict(flow=[UNK] * 4 + ARM + [ACTIVE] * 3, pause_after=2),
}


# Startup ADOPTION (the first input-capable transition: a guarded One More Round click at a final summary). The
# golden tests/golden_adopt_equivalence.json was taken from the runtime BEFORE the adoption wiring, so with the
# setting off (or unset) these runs must still match it. `chrono` is the Chrono setting; `replay=False` means the
# One More Round button is not active; DEFEAT_LIKE is a summary without the victory header.
DEFEAT_LIKE = post("final_summary", markers=("summary",))
ADOPT_SCENARIOS = {
    "adopt_summary_chrono_off": dict(flow=[SUMM] * 6 + [MATCH_FOUND] * 3, chrono=False),
    "adopt_summary_chrono_on": dict(flow=[SUMM] * 6 + [MATCH_FOUND] * 3),
    "adopt_results_then_summary_chrono_off": dict(flow=[MVP] * 2 + [RES()] * 3 + [SUMM] * 4 + [MATCH_FOUND] * 3, chrono=False),
    "adopt_results_with_card_then_summary_chrono_on": dict(flow=[MVP] * 2 + [RES(CARD)] * 3 + [SUMM] * 4 + [MATCH_FOUND] * 3),
    "adopt_summary_without_active_button": dict(flow=[SUMM] * 6, chrono=False, replay=False),
    "adopt_summary_without_victory_header": dict(flow=[DEFEAT_LIKE] * 6, chrono=False),
    "adopt_summary_flicker": dict(flow=[SUMM, UNK, SUMM, UNK, SUMM, UNK, SUMM, UNK, SUMM, UNK], chrono=False),
    "adopt_pause_on_the_summary": dict(flow=[SUMM] * 8 + [MATCH_FOUND] * 3, chrono=False, pause_after=2),
    "adopt_focus_loss_on_the_summary": dict(flow=[SUMM] * 8, chrono=False, focus_after=2),
    "adopt_stop_on_the_summary": dict(flow=[SUMM] * 8, chrono=False, stop_after=2),
    "adopt_focus_loss_after_the_first_stable_sample": dict(flow=[SUMM] * 8, chrono=False, focus_after=3),
    "adopt_stop_after_the_first_stable_sample": dict(flow=[SUMM] * 8, chrono=False, stop_after=3),
    "adopt_start_in_preparation": dict(flow=ARM + [ACTIVE] * 4, chrono=False),
    "adopt_start_in_combat": dict(flow=[ACTIVE] * 8, chrono=False),
    "adopt_start_in_unknown": dict(flow=[UNK] * 8, chrono=False),
    "adopt_lobby_start": dict(flow=[lobby(lobby=True, solo=True)] * 8),
    "adopt_summary_then_second_summary_storage_free": dict(flow=[SUMM] * 4 + [MATCH_FOUND] * 2 + [SUMM] * 6, chrono=False),
    # S1b: the final summary must be stable as ITS OWN state (three consecutive samples over at least one second),
    # not merely as part of the post-match family. These scenarios were added with the correction; their golden is the
    # pre-correction runtime with adoption off.
    "adopt_progression_results_summary": dict(flow=[PROG()] * 2 + [RES()] * 2 + [SUMM] * 5 + [MATCH_FOUND] * 2, chrono=False),
    "adopt_summary_alternating_with_results": dict(flow=[SUMM, RES(), SUMM, RES(), SUMM, RES(), SUMM, SUMM, SUMM, SUMM] + [MATCH_FOUND] * 2, chrono=False),
    "adopt_summary_with_an_unknown_gap": dict(flow=[SUMM, SUMM, UNK, SUMM, SUMM, SUMM, SUMM] + [MATCH_FOUND] * 2, chrono=False),
    "adopt_two_summary_samples_between_results": dict(flow=[SUMM] * 2 + [RES()] + [SUMM] * 2 + [RES()] * 2, chrono=False),
    "adopt_pause_inside_the_summary_run": dict(flow=[PROG(), RES()] + [SUMM] * 8 + [MATCH_FOUND] * 2, chrono=False, pause_after=4),
    "adopt_a_long_summary": dict(flow=[SUMM] * 20, chrono=False),
}


class Counter:
    calls = 0


def run(name, shadow=None, adopt=None, mouse_down=False):
    kw = dict({**SCENARIOS, **EXTRA_SCENARIOS, **PAUSE_SCENARIOS, **ADOPT_SCENARIOS}[name])
    flow = kw.pop("flow")
    chrono = kw.pop("chrono", True)
    replay = kw.pop("replay", True)
    Counter.calls = 0

    def classify(image):
        Counter.calls += 1
        return getattr(image, "chrono", obs())

    class StandIn:
        pass

    StandIn.classify = staticmethod(classify)
    with patch.object(cd.ChronoDetector, "load", classmethod(lambda cls, path: StandIn())):
        return RuntimeFixture(flow, chrono=chrono, replay=replay, trace=False, startup_shadow=shadow,
                              startup_adopt=adopt, mouse_down=mouse_down, **kw).run()


def snapshot(name, shadow=None, adopt=None):
    f = run(name, shadow, adopt)
    events = []
    for r in f.events:
        if r["intent"] == "startup":
            continue                                           # new rows: the only addition allowed
        details = r["details"].split(" [")[0] if r["intent"] == "space" else r["details"]
        events.append([r["seconds"], r["match"], r["intent"], r["status"], details])
    return {
        "presses": [list(p) for p in f.presses],
        "clicks": [[i, list(pt)] for i, pt in f.clicks],
        "events": events,
        "samples": [[r["match"], r["seconds"], r["screen"], r["visible_rune"], r["reason"]] for r in f.samples],
        "stats": dict(f.status.stats),
        "termination": f.termination(),
        "classify_calls": Counter.calls,
    }


def snapshot_pause(name, shadow=None):
    """snapshot() plus the clock times at which each pause started and ended (the runtime's timers)."""
    f = run(name, shadow)
    snap = snapshot(name, shadow)
    snap["pause_log"] = [list(p) for p in f.pause_log]
    return snap
