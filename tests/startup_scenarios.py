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


class Counter:
    calls = 0


def run(name, shadow=None):
    kw = dict({**SCENARIOS, **EXTRA_SCENARIOS, **PAUSE_SCENARIOS}[name])
    flow = kw.pop("flow")
    chrono = kw.pop("chrono", True)
    Counter.calls = 0

    def classify(image):
        Counter.calls += 1
        return getattr(image, "chrono", obs())

    class StandIn:
        pass

    StandIn.classify = staticmethod(classify)
    with patch.object(cd.ChronoDetector, "load", classmethod(lambda cls, path: StandIn())):
        return RuntimeFixture(flow, chrono=chrono, replay=True, trace=False, startup_shadow=shadow, **kw).run()


def snapshot(name, shadow=None):
    f = run(name, shadow)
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
