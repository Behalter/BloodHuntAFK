"""Feature #6 (Arcana Store): what a read-only recognizer can report today. PURE, offline, NOT wired into the runtime.

The store appears in the runtime as the `blessing_shop` screen: the post-match classifier recognizes the
"BLESSING SHOP" title (a 140x30 px marker, score 0.999 on the reference clip) and `combine()` labels the frame
`blessing_shop`. That is the ONLY store reading that exists. While it is open the Rune HUD is hidden (every
blessing_shop row has a visible Rune of `unknown`), which is why a pending Rune action aborts under it (RC3 finding A).

NOT recognized yet, and therefore reported as unread, never as zero or absent:
  * the currency the owner can spend;
  * the three offers (card art, name, price);
  * the purchase confirmation.
No recording or screenshot of the open store exists in the repository or in the two available recordings (neither
contains a store frame), so there is nothing to build or measure those readers on. Evidence list:
docs/research/arcana_store_audit.md.
"""
from dataclasses import dataclass, field

READERS_AVAILABLE = {"store_open": True, "currency": False, "offers": False, "purchase_ack": False}
UNREAD = None


@dataclass(frozen=True)
class StoreObservation:
    store: str = "unknown"          # "open" | "closed" | "unknown"
    currency: object = UNREAD       # int, or None when unread
    offers: tuple = ()              # scripts.arcana_ranking.Offer instances, or () when unread
    stable: bool = False            # the store state has been the same for the settling window
    phase: str = "unknown"          # the wave phase the runtime sees (preparation, combat, ...)
    unread: tuple = field(default_factory=tuple)


def store_state(row):
    """From a lifecycle_timeline row: `open` only on the blessing_shop label; `closed` only when the HUD is
    positively visible (a preparation or combat label); anything else, including a brief unknown, is `unknown`."""
    if row.screen == "blessing_shop":
        return "open"
    if row.screen in ("preparation", "combat"):
        return "closed"
    return "unknown"


def observe(row, stable=False):
    """The reading available today: the store state; everything else is explicitly unread."""
    phase = row.raw_phase if row.raw_phase in ("preparation", "combat") else "unknown"
    return StoreObservation(store_state(row), UNREAD, (), stable, phase, ("currency", "offers", "purchase_ack"))
