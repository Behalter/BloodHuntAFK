"""Disposition of a pending Rune tap after an operator pause (BUG-003 proposal).

PROPOSAL, NOT WIRED INTO THE RUNTIME. Nothing imports this module until a behavior
change is separately approved. It is a pure function: no capture, no input, no state.

Context: a Rune tap is sent, the operator pauses before the HUD confirms it, and the
game moves on while paused. On resume the runtime needs three fresh, stable gameplay
observations (ResumeGate) and then decides what to do with the old pending tap.

Today the answer is binary: reconciled if the phase equals the tap's phase and the Rune
is in the expected set, otherwise a protective stop. That conflates two different
situations, and this proposal separates them without inventing evidence:

  reconciled  - same phase, expected Rune state: observed state agrees with delivery
                (causation still unknown; this is today's rule, unchanged).
  obsolete    - the tap's own phase has ended: fresh stable HUD evidence is in a
                different gameplay phase, so the tap's context no longer applies.
                The tap's outcome is INDETERMINATE and stays so: it is retired, never
                counted as acknowledged and never counted as interrupted.
  unresolved  - anything else: protective stop, exactly as today.

Retiring sends no input, retries nothing, and is limited to one per match.
"""
from dataclasses import dataclass

GAMEPLAY = ("preparation", "combat")
RUNES = ("ready", "active", "cooldown")
RETIRE_LIMIT_PER_MATCH = 1


@dataclass(frozen=True)
class Disposition:
    status: str            # "reconciled" | "obsolete" | "unresolved"
    reason: str


def classify_pending_after_pause(*, origin, pending_phase, expected, phase, rune,
                                 ability_state, retired_this_match):
    """Decide the fate of a pending tap once the resume gate has passed.

    origin      - why recovery is running: only "pause" may retire a tap
    expected    - Rune states that would confirm delivery in the tap's own phase
    phase/rune  - the stable observation that satisfied the resume gate
    ability_state - "clear", "blocked", "unknown" or None (stun detector reading)
    """
    if phase not in GAMEPLAY or rune not in RUNES:
        return Disposition("unresolved", "unreliable_observation")
    if phase == pending_phase:
        if rune in expected:
            return Disposition("reconciled", "same_phase_expected_state")
        return Disposition("unresolved", "same_phase_state_unexpected")
    # The phase differs from the tap's phase.
    if origin != "pause":
        return Disposition("unresolved", "origin_not_pause")
    if ability_state != "clear":
        return Disposition("unresolved", "ability_not_clear")
    if retired_this_match >= RETIRE_LIMIT_PER_MATCH:
        return Disposition("unresolved", "retirement_limit")
    return Disposition("obsolete", "phase_ended_during_pause")
