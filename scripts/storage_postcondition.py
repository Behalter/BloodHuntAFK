"""Postcondition model for the guarded storage-full (smelt) routine (BUG-004).

DESIGN ARTIFACT, NOT WIRED INTO THE RUNTIME. Nothing imports this module; it
defines, and tests/test_storage_postcondition.py pins down, what counts as
evidence that smelting actually happened, so a later, separately reviewed change
can gate on it. It sends no input, retries nothing, and decides nothing at run time.

The gap it addresses: routines.run_guarded returns True when every click and key
in the sequence was *sent*. That says nothing about whether the game did what was
intended (see docs/research/bug004_completion_characterization.py). Completion of
input commands is therefore given NO weight here (`input_completed` never changes
a verdict). Success requires observed outcomes:

  1. the smelt rewards ("Acquired") screen was seen after the smelt click. CORRECTED 2026-12-02: the ACQUIRED overlay is a
     GENERIC screen and, by itself, proves nothing; it is only a necessary signal here. Whether a smelt really executed is
     judged by scripts/smelt_outcome.py (reward item and quantity cross-checked against the projection, the currency balance
     and the item counts). Also corrected: there is NO confirmation popup in general (the original author tied it to Legendary
     gear in the selection; the owner's manual smelt without Legendary gear had none), so the popup is an OPTIONAL stage;
  2. after the routine launched the next match, the storage-full warning did NOT
     reappear, which proves enough space was freed;
  3. a next-match screen (match found / map loading / hero selection) was seen,
     so absence of the warning is positive evidence rather than a missed frame.

Verdicts are conservative: anything short of all of that is not success.
  success    -> all required evidence present and consistently ordered
  failed     -> positively contradicted (warning back, or a required step screen
                positively absent); `reason` says which, `failed_stage` where
  unverified -> nothing contradicts it but required evidence is missing
Every non-success verdict means "stop, do not retry": retries of a destructive
sequence under uncertainty need their own review.
"""
from dataclasses import dataclass, field

# Step-level screens, in routine order. Their values are diagnostic: they say where
# a failure happened. True = positively seen, False = screen positively identified as
# something else, None/missing = not assessable (no template, occluded, not looked).
STAGES = ("forge_open", "filter_applied", "smelt_confirm_popup",
          "rewards_acquired", "forge_list_cleared", "play_screen")
# Stages whose positive ABSENCE is not a failure. The confirmation popup appears only when the selection includes Legendary
# gear (historically documented by the original author; the owner's manual smelt of non-Legendary gear showed none).
OPTIONAL_STAGES = ("smelt_confirm_popup",)


@dataclass(frozen=True)
class Evidence:
    stages: dict = field(default_factory=dict)
    storage_warning_after_launch: object = None   # True / False / None (not assessable)
    next_match_seen: object = None                # True / False / None
    t_confirm: object = None                      # when the smelt confirmation was clicked
    t_acquired: object = None                     # when the rewards screen was first seen
    t_launch: object = None                       # when START was clicked
    input_completed: bool = False                 # run_guarded returned True; carries no weight


@dataclass(frozen=True)
class Verdict:
    status: str
    reason: str
    failed_stage: object = None


def _ordered(e):
    times = (e.t_confirm, e.t_acquired, e.t_launch)
    return None not in times and times[0] <= times[1] <= times[2]


def evaluate(e):
    seen = lambda stage: e.stages.get(stage)
    absent = [s for s in STAGES if seen(s) is False and s not in OPTIONAL_STAGES]

    if e.storage_warning_after_launch is True:
        if seen("rewards_acquired") is True:
            return Verdict("failed", "smelted_but_storage_still_full", absent[0] if absent else None)
        return Verdict("failed", "smelt_not_confirmed_and_storage_still_full",
                       absent[0] if absent else "rewards_acquired")
    if absent:
        return Verdict("failed", "required_screen_absent", absent[0])

    missing = []
    if seen("rewards_acquired") is not True:
        missing.append("rewards_acquired")
    if e.storage_warning_after_launch is not False:
        missing.append("storage_warning_check")
    if e.next_match_seen is not True:
        missing.append("next_match_seen")
    if not _ordered(e):
        missing.append("ordered_timestamps")
    if missing:
        reason = ("input_completed_is_not_outcome" if not any(
            (e.stages, e.storage_warning_after_launch is not None, e.next_match_seen is not None))
            else "missing_evidence:" + ",".join(missing))
        return Verdict("unverified", reason)
    return Verdict("success", "outcome_observed")
