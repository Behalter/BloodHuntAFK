"""Chrono scenario set and snapshot function for the D1/D2 equivalence test and the golden dump (not a test module).

The golden file (tests/golden_chrono_equivalence.json) was produced from the runtime BEFORE the D1/D2 change, so
comparing against it proves the diagnostics altered no input, click, counter, timing, sample row, outcome or
detector call. Only two things may differ, and the snapshot normalizes exactly those: text after the legacy
SPACE phrase, and the new one-per-match `chrono match_summary` rows.
"""
from types import SimpleNamespace as NS
from unittest.mock import patch

try:
    from tests.test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame
except ImportError:
    from test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame

from bloodhunt.wave_state import Phase
from scripts import chrono_detector as cd


def obs(card="absent", heading=None, claim=None, event="absent", lobby=False, popup=False, solo=False):
    scores = {}
    if heading is not None:
        scores["card"] = heading
    if claim is not None:
        scores["available"] = claim
    return NS(card=card, event=event, lobby=lobby, reward_popup=popup, scores=scores, solo_verified=solo)


def post(screen, markers=("victory_header",), o=None, skip=False, phase=Phase.POST_MATCH):
    f = frame(phase, screen=screen, markers=markers)
    f.chrono, f.skip = (o or obs()), skip
    return f


VB = post("victory_banner", markers=("victory_banner",), phase=Phase.UNKNOWN)
MVP = post("mvp", markers=("mvp",), phase=Phase.UNKNOWN)
UNK = post("unknown", markers=(), phase=Phase.UNKNOWN)
SUMM = post("final_summary", markers=("victory_header", "summary"))
SUMM_STORAGE = post("final_summary", markers=("victory_header", "summary", "storage"))
MATCH_FOUND = frame(Phase.UNKNOWN, screen="match_found")
CARD = obs("available", heading=.97, claim=.93)
NOTCONF = obs("not_confirmed", heading=.91, claim=.42)
BELOW = obs("absent", heading=.62)


def RES(o=None, skip=True):
    return post("results", o=o, skip=skip)


def PROG(o=None, skip=True):
    return post("progression", markers=("victory_header", "acquired"), o=o, skip=skip)


def lobby(**kw):
    f = frame(Phase.UNKNOWN, screen="unknown")
    f.chrono = obs(**kw)
    return f


LEAD = ARM + [ACTIVE] * 4 + [END] + [VB] * 2 + [MVP] * 4
FULL_CLAIM = ([RES(), PROG(), RES(), RES(CARD), RES(CARD), RES(CARD), SUMM, SUMM, SUMM, SUMM]
              + [lobby(lobby=True)] * 3 + [lobby(event="claim_candidate")] * 3
              + [lobby(event="empty", popup=True)] * 3 + [lobby(event="empty")] * 3
              + [lobby(lobby=True, solo=True)] * 3 + [MATCH_FOUND, MATCH_FOUND, MATCH_FOUND])

SCENARIOS = {
    "rc2_success_shape": dict(flow=[RES(), PROG(), RES(), RES(CARD), RES(CARD), RES(CARD), RES(CARD), RES(), RES(),
                                    SUMM, SUMM, SUMM, MATCH_FOUND]),
    "card_at_second_eligible_sample": dict(flow=[RES(), RES(CARD), RES(CARD), RES(CARD), RES(), RES(), SUMM, SUMM, SUMM, MATCH_FOUND]),
    "single_sighting_missed": dict(flow=[RES(), RES(CARD), RES(skip=False), RES(skip=False), RES(skip=False), SUMM, SUMM, SUMM, MATCH_FOUND]),
    "flicker_between_sightings": dict(flow=[RES(), RES(CARD), MVP, RES(CARD), MVP, RES(), SUMM, SUMM, SUMM, MATCH_FOUND]),
    "card_on_ineligible_screens": dict(flow=[RES(), RES(), post("mvp", ("victory_header", "mvp"), CARD, phase=Phase.UNKNOWN),
                                             post("mvp", ("victory_header", "mvp"), CARD, phase=Phase.UNKNOWN), SUMM, SUMM, SUMM, MATCH_FOUND]),
    "results_without_header": dict(flow=[RES(), RES(), post("results", ("acquired",), CARD), post("results", ("acquired",), CARD),
                                         SUMM, SUMM, SUMM, MATCH_FOUND]),
    "progress_only_card": dict(flow=[RES(), PROG(NOTCONF), RES(NOTCONF), RES(NOTCONF), RES(), SUMM, SUMM, SUMM, MATCH_FOUND]),
    "heading_below_threshold": dict(flow=[RES(), PROG(BELOW), RES(BELOW), RES(BELOW), RES(), SUMM, SUMM, SUMM, MATCH_FOUND]),
    "no_card": dict(flow=[RES(), PROG(), RES(), RES(), SUMM, SUMM, SUMM, MATCH_FOUND]),
    "no_eligible_screen": dict(flow=[SUMM, SUMM, SUMM, MATCH_FOUND]),
    "chrono_disabled": dict(flow=[RES(), PROG(), RES(), RES(), RES(), SUMM, SUMM, SUMM, MATCH_FOUND], chrono=False),
    "full_claim": dict(flow=FULL_CLAIM),
    "latched_flow_times_out": dict(flow=[RES(), RES(CARD), RES(CARD), RES(), SUMM, SUMM, SUMM] + [SUMM] * 70),
    "storage_defers_the_claim": dict(flow=[RES(), RES(CARD), RES(CARD), RES(), SUMM, SUMM_STORAGE, SUMM_STORAGE, SUMM_STORAGE,
                                           SUMM_STORAGE, MATCH_FOUND], storage=True),
    "space_limit": dict(flow=[RES()] * 40 + [SUMM, SUMM, SUMM]),
    # interrupted sessions
    "interrupted_mid_results_by_frames_ending": dict(flow=[RES(), PROG(), RES(CARD)]),
    "interrupted_before_any_results": dict(flow=[]),
    "interrupted_by_stop": dict(flow=[RES(), PROG(), RES(CARD), RES(CARD), RES(), RES()], stop_after=18),
    "interrupted_by_focus_loss": dict(flow=[RES(), PROG(), RES(CARD), RES(CARD), RES(), RES()], focus_after=18),
    "interrupted_by_pause_in_results": dict(flow=[RES(), PROG(), RES(CARD), RES(CARD), RES(), SUMM, SUMM, SUMM, MATCH_FOUND], pause_after=18),
    "interrupted_by_pause_in_chrono_flow": dict(flow=[RES(), PROG(), RES(CARD), RES(CARD), RES(), SUMM, SUMM, SUMM, MATCH_FOUND], pause_after=22),
    "interrupted_after_latch_before_replay": dict(flow=[RES(), RES(CARD), RES(CARD), RES(CARD)]),
    "interrupted_mid_claim": dict(flow=FULL_CLAIM[:18]),
}


class Counter:
    calls = 0


def run(name):
    kw = dict(SCENARIOS[name])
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
        return RuntimeFixture(LEAD + flow, chrono=chrono, replay=True, trace=False, **kw).run()


def snapshot(name):
    f = run(name)
    events = []
    for r in f.events:
        if r["intent"] == "chrono" and r["status"] == "match_summary":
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
