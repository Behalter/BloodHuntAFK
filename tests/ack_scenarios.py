"""Scenario set and snapshot function shared by the P0 equivalence test and the golden dump.

Not a test module. The golden file (tests/golden_ack_equivalence.json) was produced from the runtime BEFORE
the P0 diagnostics change, so comparing against it proves the change altered no decision, input, counter or
timing; only the text after the legacy abort phrase may differ.
"""
try:
    from tests.test_stun_runtime_integration import (
        ACTIVE, ARM, BLOCK, END, READY, UNK, TRACE_SCENARIOS, RuntimeFixture, frame, prep)
except ImportError:
    from test_stun_runtime_integration import (
        ACTIVE, ARM, BLOCK, END, READY, UNK, TRACE_SCENARIOS, RuntimeFixture, frame, prep)

from bloodhunt.wave_state import Phase, Rune

PA, PC, PR = prep(Rune.ACTIVE), prep(Rune.COOLDOWN), prep(Rune.READY)
SHOP = frame(Phase.UNKNOWN, screen="blessing_shop")
CANCEL_BASE = ARM + [ACTIVE] * 3 + [PA] * 3            # cancel tap at frame 9
COMBAT_COOLDOWN = frame(Phase.COMBAT, Rune.COOLDOWN)
SUMMARY = frame(Phase.POST_MATCH, screen="final_summary", markers=("victory_header", "summary"))
MATCH_FOUND = frame(Phase.UNKNOWN, screen="match_found")

SCENARIOS = {name: dict(kw) for name, kw in TRACE_SCENARIOS.items()}
SCENARIOS.update({
    # pending acknowledgement ending in each way
    "ack_overlay_after_one": dict(frames=CANCEL_BASE + [PA] * 2 + [PC] + [SHOP] * 3),
    "ack_overlay_before_any": dict(frames=CANCEL_BASE + [PA] + [SHOP] * 3),
    "ack_overlay_after_ack": dict(frames=CANCEL_BASE + [PC] * 2 + [SHOP] * 3),
    "ack_overlay_nothing_pending": dict(frames=ARM + [ACTIVE] * 4 + [SHOP] * 3 + [ACTIVE] * 3),
    "ack_overlay_activation": dict(frames=ARM + [READY] + [SHOP] * 3),
    "ack_deadline": dict(frames=CANCEL_BASE + [PA] * 12),
    "ack_phase_change": dict(frames=CANCEL_BASE + [READY] * 4),
    "ack_contradictory": dict(frames=ARM + [READY] + [COMBAT_COOLDOWN] * 4),
    "ack_normal_activate": dict(frames=ARM + [ACTIVE] * 6),
    "ack_normal_cancel": dict(frames=CANCEL_BASE + [PC] * 4),
    "ack_streak_reset": dict(frames=CANCEL_BASE + [PC, PA, PC] + [PC] * 2),
    "ack_unknown_hud_pending": dict(frames=ARM + [READY] + [UNK] * 10),
    # pause interplay
    "ack_pause_short": dict(frames=ARM + [ACTIVE] * 10, pause_after=5),
    "ack_pause_phase_changed": dict(frames=ARM + [READY] + [PR] * 10, pause_after=5),
    "ack_pause_long_same_phase": dict(frames=ARM + [ACTIVE] * 10, pause_after=5, pause_seconds=40.),
    # stun and closeout
    "ack_stun_pending": dict(frames=ARM + [BLOCK] + [READY] * 3 + [ACTIVE] * 3),
    "ack_closeout_replay": dict(frames=CANCEL_BASE + [PC] * 4 + [END, END, SUMMARY, SUMMARY, SUMMARY, MATCH_FOUND],
                                replay=True),
    "ack_storage": dict(frames=ARM + [ACTIVE] * 6 + [END, SUMMARY, SUMMARY, frame(
        Phase.POST_MATCH, screen="final_summary", markers=("victory_header", "summary", "storage"))] * 1
                        + [frame(Phase.POST_MATCH, screen="final_summary",
                                 markers=("victory_header", "summary", "storage"))] * 3, storage=True),
})


def snapshot(name):
    kw = dict(SCENARIOS[name])
    frames = kw.pop("frames")
    f = RuntimeFixture(frames, trace=False, **kw).run()
    prefix = lambda text: text.split(" [")[0]          # only the text after the legacy phrase may differ
    return {
        "presses": [list(p) for p in f.presses],
        "clicks": [[i, list(pt)] for i, pt in f.clicks],
        "events": [[r["seconds"], r["intent"], r["status"],
                    prefix(r["details"]) if r["status"] in ("unacknowledged", "terminated") else r["details"]]
                   for r in f.events],
        "samples": [[r["match"], r["seconds"], r["screen"], r["visible_rune"], r["reason"]] for r in f.samples],
        "stats": dict(f.status.stats),
        "termination": prefix(f.termination()),
    }
