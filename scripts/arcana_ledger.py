"""Feature #6 (Arcana Store): owned stack counts. PURE, offline, NOT wired into the runtime.

Arcana cards repeat and their bonuses stack. The bot may use an owned count ONLY when that count is VERIFIED, and it
never infers an acquisition history it did not observe:

  * a count increases only through `record_verified(card_id, evidence)`, which needs a non-empty statement of what
    verified the acquisition (for example "owned-cards panel read at 14:02"). A click, a currency change or an
    acknowledgement of a click is NOT such evidence by itself: the purchase acknowledgement has not been observed;
  * the ledger starts with `history_complete=False`: whatever the player owned before the bot started is unknown, so
    every count is a LOWER BOUND (`at_least`). `exact()` returns a number only when the caller has declared the
    history complete (for example from a readable owned-cards list), otherwise None;
  * nothing here changes a ranking on its own: the shipped catalog states no per-stack improvement, so a count only
    adds notes unless the owner supplies a `duplicate_delta` for a card.

Game mechanics that govern this ledger (owner-confirmed, docs/research/arcana_requirements_baseline.md): acquired
Arcana bonuses RESET at the start of each match (M11), so a ledger stands for ONE match (`match`, or None when the
match is unknown) and counts never carry across a match boundary. The game's ACQUIRED counter is equipment and loot,
not Arcana (M13); no ownership display is required (M14). Because a ledger can always be rebuilt from the confirmed
records of its match (TransactionBook.rebuild_ledger), it is a derived view, not a second source of truth.

An acquisition is counted ONCE per source: `record_verified(..., source_id=...)` ignores a source id it has already
counted, so re-exporting or replaying the same transaction cannot inflate a count.
"""


class OwnedLedger:
    def __init__(self, history_complete=False, match=None):
        self.history_complete = bool(history_complete)
        self.match = match                      # the match this ledger stands for; None = UNKNOWN (never invented)
        self._counts = {}
        self._sources = set()
        self.evidence = []

    def record_verified(self, card_id, evidence, source_id=None):
        """Count one verified acquisition. Returns True when counted, False when `source_id` was already counted
        (a duplicate accounting entry is ignored, never added twice)."""
        if not isinstance(card_id, str) or not card_id:
            raise ValueError("a card id is required")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("an acquisition is recorded only with the evidence that verified it")
        if source_id is not None:
            if source_id in self._sources:
                return False
            self._sources.add(source_id)
        self._counts[card_id] = self._counts.get(card_id, 0) + 1
        self.evidence.append((card_id, evidence.strip()))
        return True

    def total(self):
        """The number of verified acquisitions across all cards (always equals the sum of the per-card counts)."""
        return sum(self._counts.values())

    def at_least(self, card_id):
        """The number of verified acquisitions of the card (a lower bound unless the history is complete)."""
        return self._counts.get(card_id, 0)

    def exact(self, card_id):
        """The exact owned count, or None when the history before tracking is unknown."""
        return self.at_least(card_id) if self.history_complete else None

    def snapshot(self):
        return dict(self._counts)
