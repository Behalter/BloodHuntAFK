"""Scenario set and snapshot function shared by the pause/closeout diagnostics equivalence test and the golden dump.

Not a test module. tests/golden_diag_equivalence.json was produced from the runtime BEFORE the BUG-003 and BUG-005
diagnostic text was added, so comparing against it proves the change altered no decision, input, counter or timing:
only the text after the legacy stop phrase (and the same text echoed in the `unacknowledged` row) may differ.
"""
try:
    from tests.test_stun_runtime_integration import (
        ACTIVE, ARM, END, READY, UNK, RuntimeFixture, combat, frame, prep)
    from tests.ack_scenarios import CANCEL_BASE, PA, PC, PR, SUMMARY, MATCH_FOUND
except ImportError:
    from test_stun_runtime_integration import ACTIVE, ARM, END, READY, UNK, RuntimeFixture, combat, frame, prep
    from ack_scenarios import CANCEL_BASE, PA, PC, PR, SUMMARY, MATCH_FOUND

from bloodhunt.wave_state import Phase, Rune

VICTORY = frame(Phase.POST_MATCH, screen="victory_banner", markers=("victory_header",))
NO_HEADER = frame(Phase.POST_MATCH, screen="final_summary", markers=("summary",))
WARNING = frame(Phase.POST_MATCH, screen="final_summary", markers=("victory_header", "summary", "storage"))
OWNER_PAUSE = 18.5                                          # the owner's RC2 stage-4B pause (107.38 - 88.88)
CLOSEOUT = ARM + [ACTIVE] * 3 + [END, END]


def skipping(count, screen="unknown", markers=()):
    """`count` frames on which the fixture reports the skip control as found."""
    out = []
    for _ in range(count):
        f = frame(Phase.UNKNOWN if screen == "unknown" else Phase.POST_MATCH, screen=screen, markers=markers)
        f.skip = True
        out.append(f)
    return out


SCENARIOS = {
    # BUG-003: pause and resume
    "pause_owner_next_phase": dict(frames=CANCEL_BASE + [combat(Rune.READY)] * 8, pause_after=10, pause_seconds=OWNER_PAUSE),
    "pause_owner_same_active": dict(frames=CANCEL_BASE + [PA] * 8, pause_after=10, pause_seconds=OWNER_PAUSE),
    "pause_owner_same_cooldown": dict(frames=CANCEL_BASE + [PC] * 8, pause_after=10, pause_seconds=OWNER_PAUSE),
    "pause_short_next_phase": dict(frames=CANCEL_BASE + [combat(Rune.READY)] * 8, pause_after=10, pause_seconds=5.),
    "pause_activation_unexpected": dict(frames=ARM + [READY] + [PR] * 10, pause_after=5, pause_seconds=3.),
    "pause_nothing_pending": dict(frames=ARM + [ACTIVE] * 10, pause_after=7, pause_seconds=20.),
    "pause_resume_never_verifies": dict(frames=ARM + [ACTIVE] * 3 + [UNK] * 70, pause_after=5, pause_seconds=2.),
    "pause_two_cycles": dict(frames=CANCEL_BASE + [PC] * 16, pause_after=[10, 16], pause_seconds=[2., 4.]),
    "pause_with_stun_pending": dict(frames=ARM + [READY] + [PA] * 6, pause_after=5, pause_seconds=2.),
    # BUG-005: closeout
    "closeout_recorded_signature": dict(frames=CLOSEOUT + skipping(185)),
    "closeout_victory_no_summary": dict(frames=CLOSEOUT + [VICTORY, VICTORY] + [frame(Phase.UNKNOWN) for _ in range(185)]),
    "closeout_summary_no_button": dict(frames=CLOSEOUT + [VICTORY, VICTORY] + [SUMMARY] * 185),
    "closeout_no_header_with_button": dict(frames=CLOSEOUT + [NO_HEADER] * 185, replay=True),
    "closeout_replay": dict(frames=CLOSEOUT + [VICTORY, VICTORY] + [SUMMARY] * 5, replay=True),
    "closeout_space_limit": dict(frames=CLOSEOUT + [VICTORY, VICTORY] + skipping(185)),
    "closeout_before_timeout": dict(frames=CLOSEOUT + skipping(170)),
    "closeout_gameplay_returns": dict(frames=CLOSEOUT + skipping(5) + [combat(), combat()]),
    "closeout_unexpected_next_match": dict(frames=CLOSEOUT + [MATCH_FOUND] * 3),
    "closeout_storage_then_next": dict(frames=CLOSEOUT + [VICTORY, VICTORY, SUMMARY, SUMMARY] + [WARNING] * 2 + [MATCH_FOUND] * 3,
                                       storage=True),
    "closeout_storage_persists": dict(frames=CLOSEOUT + [VICTORY, VICTORY, SUMMARY, SUMMARY] + [WARNING] * 3, storage=True),
    "closeout_pause_inside": dict(frames=CLOSEOUT + skipping(20), pause_after=14, pause_seconds=6.),
}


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
        "routines": [list(c) for c in f.routine_calls],
        "pauses": [[round(a, 3), round(b, 3)] for a, b in f.pause_log],
    }
