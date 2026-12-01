"""Input arbiter: which input-capable controller may act now. PURE, offline, NOT wired into the runtime.

Several controllers can send input: the Chrono claim flow, the pending Rune action, the match closeout, the smelting
routine, startup navigation (Feature #7) and Arcana Store purchases (Feature #6). They must never act at once and a
lower-priority one must never start while a higher-priority one is in progress. Priority, highest first:

    chrono_flow   the runtime's ChronoFlow owns input exclusively while it exists (a reward is being collected)
    rune_pending  a Rune key press is waiting for its acknowledgement; the Rune is the core of the bot
    closeout      the post-match flow (latch feed, SPACE, replay)
    smelt         the guarded storage routine
    startup_nav   Feature #7 navigation
    arcana        Feature #6 purchases (lowest: a purchase can always wait)

Two rules, both tested:
  1. LEASE: one owner at a time. A granted lease lasts `ttl` seconds unless released earlier; nobody else is granted
     input until it ends. A lease is never preempted (an interrupted click sequence is worse than a short wait), so
     the longest any controller can wait is the holder's ttl.
  2. CONDITIONS: an owner is denied while any HIGHER-priority owner is active (its object exists, its action is
     pending), whether or not that owner holds a lease. Lower-priority activity never blocks a higher-priority
     owner, except through the lease.
"""
from dataclasses import dataclass

CHRONO_FLOW = "chrono_flow"
RUNE_PENDING = "rune_pending"
CLOSEOUT = "closeout"
SMELT = "smelt"
STARTUP_NAV = "startup_nav"
ARCANA = "arcana"
PRIORITY = (CHRONO_FLOW, RUNE_PENDING, CLOSEOUT, SMELT, STARTUP_NAV, ARCANA)       # highest first


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    reason: str


class InputArbiter:
    def __init__(self):
        self.lease = None                  # (owner, expires_at)

    @staticmethod
    def rank(owner):
        if owner not in PRIORITY:
            raise ValueError(f"unknown input owner: {owner!r}")
        return PRIORITY.index(owner)

    def holder(self, now):
        if self.lease is not None and now >= self.lease[1]:
            self.lease = None              # an expired lease is gone: a controller can never hold input forever
        return None if self.lease is None else self.lease[0]

    def request(self, owner, now, ttl, active=()):
        """May `owner` act now? `active` names the owners whose activity is currently in progress (conditions)."""
        rank = self.rank(owner)
        if ttl <= 0 or ttl != ttl or ttl == float("inf"):
            raise ValueError("a lease needs a finite positive ttl")
        held_by = self.holder(now)
        if held_by is not None and held_by != owner:
            return Verdict(False, f"held_by:{held_by}")
        blockers = [o for o in active if o != owner and self.rank(o) < rank]
        if blockers:
            return Verdict(False, f"higher_priority_active:{min(blockers, key=self.rank)}")
        self.lease = (owner, now + ttl)
        return Verdict(True, "granted")

    def release(self, owner):
        """Only the holder can release. Returns True if a lease was released."""
        if self.lease is not None and self.lease[0] == owner:
            self.lease = None
            return True
        return False
