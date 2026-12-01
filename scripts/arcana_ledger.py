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
"""


class OwnedLedger:
    def __init__(self, history_complete=False):
        self.history_complete = bool(history_complete)
        self._counts = {}
        self.evidence = []

    def record_verified(self, card_id, evidence):
        if not isinstance(card_id, str) or not card_id:
            raise ValueError("a card id is required")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("an acquisition is recorded only with the evidence that verified it")
        self._counts[card_id] = self._counts.get(card_id, 0) + 1
        self.evidence.append((card_id, evidence.strip()))

    def at_least(self, card_id):
        """The number of verified acquisitions of the card (a lower bound unless the history is complete)."""
        return self._counts.get(card_id, 0)

    def exact(self, card_id):
        """The exact owned count, or None when the history before tracking is unknown."""
        return self.at_least(card_id) if self.history_complete else None

    def snapshot(self):
        return dict(self._counts)
