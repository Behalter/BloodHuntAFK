"""Disposition of a pending Rune tap after an operator pause (BUG-003 proposal, revision 2).

PROPOSAL, NOT WIRED INTO THE RUNTIME. Nothing imports this module until a behavior change is
separately approved. It is a pure function: no capture, no input, no state.

Context: a Rune tap is sent, the operator pauses before the HUD confirms it, and the game moves
on while paused. On resume the runtime needs three fresh, stable gameplay observations
(ResumeGate) and then decides what to do with the old pending tap.

The runtime knows only the generic PHASE (preparation or combat), never the WAVE. After a long
enough pause the same phase name can belong to a different wave, so a matching observation is not
evidence about the tap. This revision therefore also uses how long the pause lasted:

  reconciled  - same phase, expected Rune state, and the pause was shorter than the shortest
                phase ever observed, so the observation cannot belong to a different phase
                instance. Today's rule, unchanged. (causation still unknown)
  obsolete    - the tap's own wave can no longer be identified: either the phase differs, or the
                pause was long enough that the same phase may be another wave. Its outcome is
                INDETERMINATE and stays so: retired, never counted as acknowledged and never as
                interrupted. Fresh stable HUD, a clear ability reading, a plain pause and the
                one-per-match limit are all required.
  unresolved  - anything else: protective stop, exactly as today.

Retiring sends no input and retries nothing.

---- MAINTENANCE BLOCK -------------------------------------------------------------------------
PHASE_MIN_SECONDS: the shortest observed duration of either gameplay phase. Evidence (private RC2
session samples, 2026-11-29, Nightmare 1 solo): preparation 14.5 to 15.0 s in all 10 phases seen;
combat 19.0 to 48.5 s (a boss-truncated 4 s combat excluded). A pause shorter than the shortest
phase can cross at most one phase boundary, so the same phase observed afterwards is the same
instance. 14.0 s sits just under the preparation minimum. Business owner: Content Design
(Peter Schutz). Revisit if game modes, difficulty or phase timing change; the value is not a
property of this code.
------------------------------------------------------------------------------------------------
"""
from dataclasses import dataclass

GAMEPLAY = ("preparation", "combat")
RUNES = ("ready", "active", "cooldown")
RETIRE_LIMIT_PER_MATCH = 1
PHASE_MIN_SECONDS = 14.0


@dataclass(frozen=True)
class Disposition:
    status: str            # "reconciled" | "obsolete" | "unresolved"
    reason: str


def classify_pending_after_pause(*, origin, pending_phase, expected, phase, rune, ability_state,
                                 retired_this_match, pause_seconds):
    """Decide the fate of a pending tap once the resume gate has passed.

    origin         - why recovery is running: only "pause" may retire a tap
    expected       - Rune states that would confirm delivery in the tap's own phase
    phase/rune     - the stable observation that satisfied the resume gate
    ability_state  - "clear", "blocked", "unknown" or None (stun detector reading)
    pause_seconds  - how long the operator pause lasted; None means unknown and counts as long
    """
    if phase not in GAMEPLAY or rune not in RUNES:
        return Disposition("unresolved", "unreliable_observation")
    if origin != "pause":
        # HUD-loss and stun recoveries: today's rule, unchanged.
        if phase == pending_phase:
            if rune in expected:
                return Disposition("reconciled", "same_phase_expected_state")
            return Disposition("unresolved", "same_phase_state_unexpected")
        return Disposition("unresolved", "origin_not_pause")
    long_pause = pause_seconds is None or pause_seconds >= PHASE_MIN_SECONDS
    if phase == pending_phase and not long_pause:
        if rune in expected:
            return Disposition("reconciled", "same_phase_expected_state")
        return Disposition("unresolved", "same_phase_state_unexpected")
    # The phase differs, or the pause was too long to know that the same phase is the same wave.
    if ability_state != "clear":
        return Disposition("unresolved", "ability_not_clear")
    if retired_this_match >= RETIRE_LIMIT_PER_MATCH:
        return Disposition("unresolved", "retirement_limit")
    reason = "wave_unidentifiable_after_long_pause" if phase == pending_phase else "phase_ended_during_pause"
    return Disposition("obsolete", reason)
