"""Pure accounting and recovery interpretation, independent of capture/input.

Only call resolve_pending after positive blocked evidence during the pending
window and three fresh, positively clear gameplay observations. Interrupted
attempts are never counted as acknowledgements. This helper does not send
inputs or decide whether a game window is eligible for input.
"""
from dataclasses import dataclass
from scripts.stun_recovery import pending_disposition


@dataclass(frozen=True)
class Resolution:
    status: str
    retry_intent: str | None = None


def resolve_pending(phase, rune, pending, budget, confirmed_phase, *, paused=False):
    intent, previous_phase, before, expected, _, _ = pending
    disposition = pending_disposition(phase, rune, previous_phase, before, expected)
    if disposition == "reconciled":
        return Resolution("reconciled")
    # Pausing removes the continuous-observation basis for a retry. Keep
    # the original conservative pause rule rather than settling this tap.
    if paused:
        return Resolution("unresolved")
    if (disposition == "retry_candidate" and phase == confirmed_phase
            and budget.claim(intent, phase)):
        return Resolution("interrupted", intent)
    return Resolution("interrupted")


def accounted(attempts, acknowledged, interrupted, *, terminal=False, require_attempt=False):
    """Require all attempts accounted for; preserve the one final exception.

    This is an accounting check only. Victory and final summary must still
    be independently recognized; it does not authorize navigation.
    """
    if min(attempts, acknowledged, interrupted) < 0 or (require_attempt and attempts == 0):
        return False
    outstanding = attempts - acknowledged - interrupted
    return outstanding == 0 or (terminal and outstanding == 1)


def deferred_matches(intent, phase, rune, confirmed_phase):
    """An unissued proposal can survive a block only with fresh matching HUD."""
    expected = {"activate": ("combat", "ready"),
                "long_wave_activate": ("combat", "ready"),
                "cancel": ("preparation", "active")}.get(intent)
    return expected == (phase, rune) and phase == confirmed_phase
