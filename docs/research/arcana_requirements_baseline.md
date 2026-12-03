# Feature #6: Arcana Store requirements baseline (authoritative)

As of 2026-12-01 this is the single authoritative statement of Arcana Store mechanics and product requirements. Where another Feature #6 document disagrees, this one governs. Older statements are **marked as superseded, not deleted**, so the development record stays intact. Starting HEAD `aa42a03`. This baseline changes no code, data, test expectation or runtime behavior.

## 1. Confirmed game mechanics

Every row is **owner-confirmed**: it is the owner's statement of how the game works, not a measured detector result. The last column says whether the 28 supplied frames (two manual recordings) are consistent with it, which is a separate matter. "Not testable" means the frames neither support nor contradict it.

| #   | Mechanic                                                                                                                                                                                                                                                      | Frames                                                                                                                                                                          |
|-----|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| M1  | The interface is titled BLESSING SHOP; in play, the HUD entry reads ARCANA STORE with a G key label.                                                                                                                                                          | Consistent (title in all 17 store frames).                                                                                                                                      |
| M2  | A standard match offers five Arcana points: one at the start and one after each of the four waves before the boss. None after the boss.                                                                                                                       | Consistent for the five visits (phases 1/5 to 5/5); the boss rule is not testable. 2026-12-02 (clip ...344): the unspent balance read 4 at phase 4/5 and 5 at phase 5/5 (the count equals the phase number) and the next match started again with one point (1 at phase 1/5).                                                                                              |
| M3  | Every card costs exactly one point.                                                                                                                                                                                                                           | Consistent (price 1 on all 24 offer cards).                                                                                                                                     |
| M4  | Unspent points accumulate.                                                                                                                                                                                                                                    | Consistent (REMAINING 2 at 129 s). 2026-12-02 (clip ...344): REMAINING 4 and 5 in the shop, each agreeing with the HUD badge outside it; value 3 not observed.                                                                                                                                              |
| M5  | Each offer set has exactly three cards. Offers cannot be skipped, swapped or rerolled.                                                                                                                                                                        | Consistent (three cards; the on-screen hint).                                                                                                                                   |
| M6  | Accumulating points does not change the pending offer set.                                                                                                                                                                                                    | Consistent (same set and order at 27 to 29 s and 129 to 131 s). 2026-12-02 (clip ...344): the same three offers at four openings across the phase 4/5 to 5/5 change (5, 30, 40 and 54 s) with no selection; a different set at the next match's first opening.                                                                                                                 |
| M7  | The shop can be opened with zero points and then shows the next available set.                                                                                                                                                                                | Consistent (27 s and 29 s).                                                                                                                                                     |
| M8  | After a manual selection the shop closes automatically if the balance reaches zero; if points remain it shows the next three.                                                                                                                                 | Consistent (closing in all five visits; REMAINING 2 to 1 with a new set).                                                                                                       |
| M9  | Several manual selections in one visit or phase are legitimate.                                                                                                                                                                                               | Consistent (131 s to 133 s).                                                                                                                                                    |
| M10 | Duplicate bonuses stack cumulatively.                                                                                                                                                                                                                         | Not testable.                                                                                                                                                                   |
| M11 | Acquired Arcana bonuses reset at the start of each new match.                                                                                                                                                                                                 | Not testable for purchased bonuses (no purchase was recorded and no display exists, see M14). The unspent POINT balance does reset at a match boundary: badge 5 at 64 s of one match, 1 at 127 s of the next (clip ...344, 2026-12-02).                                                                                                                                                                   |
| M12 | A new match follows Match Found, then Loading, then Hero Selection, then Phase 1/5 preparation (owner-confirmed 2026-12-01; corrected: Loading precedes Hero Selection). The complete transition from a final summary through One More Round is not recorded. | Consistent for the recorded lobby START route in both recordings (Match Found, Loading, Hero Selection, Phase 1/5); the One More Round route is now recorded twice (a defeat and a victory, clips ...162 and ...344: summary, Match Found, map title, hero selection, preparation); Match Search was not identified as a separate screen in either. |
| M13 | The HUD counter labeled ACQUIRED counts equipment and loot drops. It is unrelated to Arcana.                                                                                                                                                                  | Consistent (loot notices appear and the count grows between visits).                                                                                                            |
| M14 | Whether the game offers any display of acquired Arcana is unknown. Such a display is not required.                                                                                                                                                            | Not testable.                                                                                                                                                                   |
| M15 | The Hero > Arcana overview (titled COMMON ARCANA) is reachable outside active Blood Hunt play. It is the only other Arcana-specific interface in the mode and is distinct from the in-match BLESSING SHOP.                                                    | Consistent (two overview screenshots, one interface at two scroll positions).                                                                                                   |
| M16 | The overview lists the 11 Common Arcana and was the original reference for the catalog.                                                                                                                                                                       | Consistent (all 11 names and effect numbers match the catalog; the wording matches the shop).                                                                                   |
| M17 | Common Arcana are universal across playable characters: there are no Thor-exclusive or character-specific Arcana cards. The catalog is universal; the provisional strategy ratings are character-specific.                                                    | Not testable (only Thor was played).                                                                                                                                            |

## 1a. Terms and the per-match point budget (owner clarification, 2026-12-03)

A **complete match always awards exactly five Arcana points**: one at match start and one after each of the four pre-boss waves, none after the boss. This is a confirmed, deterministic game mechanic (M2), not an assumption and not a typical value. The owner's earlier wording the same day that a match might award fewer than five is **superseded**. The player may redeem fewer than five; the game does not award fewer in a complete match. (A match that ends early, for example by defeat before the fourth wave, has simply not reached the later awards.)

| Term | Meaning |
|---|---|
| Points awarded | Credited by the game on its fixed schedule: five in a complete match. Never by reopening the shop. |
| Points available | The balance shown in the shop: awarded minus redeemed so far. Unspent points accumulate (M4). |
| Points redeemed | Spent on cards. One point per card (M3). The player chooses how many, from 0 to the balance. |
| Cards purchased | One per redeemed point, so at most five in a complete match. |
| Shop visits | Each opening of the shop. Unlimited, and a visit earns nothing (requirement 4). |

Consequences: purchases per match never exceed five (a count above five for one match means the data is wrong, most likely the visits were attributed to the wrong match, as in D-A1-1); five redeemed points leave a balance of zero; the first point exists from the start of the match, so a visit during the preparation of a new match belongs to that new match.

## 1b. Store controls and spending policy (owner decisions, 2026-12-03)

**Store controls and timing (owner-confirmed; M18 to M20, additions to section 1, no earlier row changes).**

| # | Mechanic |
|---|---|
| M18 | G opens the Arcana Store and G also closes it manually when needed. Spending the last available point closes it automatically (an expected game behavior, not a failed observation). |
| M19 | Combat continues while the store is open: heroes can still take damage. |
| M20 | The preparation countdown continues while the store is open. Opening the store does not pause the game. |

This answers audit open item 5 (the opening control, whether it pauses the game, how to close it). Consequence for the design: a visit costs real match time and real exposure, so it is short and bounded, and the Rune keeps priority.

**Spending policy (owner-approved, all six).**

| Policy | Decision |
|---|---|
| Spend all five points during a complete match | Approved |
| Select the highest-ranked available card | Approved (order: `data/arcana/thor_preference_order.json`, section 0.39) |
| No deliberate saving for better offers | Approved |
| Allow duplicate cards | Approved |
| No minimum card quality requirement | Approved |
| Awakening Rune takes priority | Approved |

**Confirmation vocabulary (owner).** Confirmed transactions, corroborating evidence and unknown outcomes stay distinct. A missing observation is never read as a failed purchase. The proposed confirmation rule remains subject to engineering validation and is not independently established by the owner's approval.

**Testing authorization (owner).** The staged structure is approved: B1 observation and decision logging only, B2 one supervised purchase, B3 one complete match, B4 two consecutive matches. Each live stage needs the owner's separate approval; this is not blanket authorization for live input.

**Future enhancement (not in v1.5).** A GUI Arcana Preferences editor: reorder the cards, show each card's effect beside its name, save between sessions, restore the default ranking, possibly character-specific profiles. The universal catalog stays distinct from character-specific preference data.

## 2. Product requirements that follow

1. **Points bound purchases.** A purchase needs a balance of at least one. Nothing else in the game limits how many selections are made in a visit or a phase.
2. **No product limit of one per round or one per visit.** (Any such cap would be an engineering safeguard that must be justified separately; it is not a game rule.)
3. **No waiting for a better set.** Not spending leaves the same set on offer.
4. **Reopening the shop is not an earning event.** Points come only from the match start and the four waves.
5. **Bonuses are match-scoped.** Any ownership state, ledger count or transaction record that stands for a bonus ends at the match boundary (M12).
6. **The price is read only as a safety check.** The expected value is one; a different or unreadable price stops a purchase and is never assumed.
7. **No ownership history is required.** The loot counter is not an Arcana display and is not a requirement.
8. **Unresolved transactions remain unresolved.** A timeout is not proof of failure, an operator review is not an outcome, missing evidence is not verified absence.
9. **A balance change alone does not establish which card was selected**, and a changed set does not either. A selection highlight on the chosen card was seen in one frame; it is a candidate source, unvalidated.
10. **No live action** (store clicks, key presses, rerolls) may be taken without separate approval; nothing here authorizes one.

### 2.1 How the three kinds of statement are labeled in these documents
- **Owner-confirmed:** section 1. Stated by the owner.
- **Observed in the frames:** read from the 28 labeled frames, with their limits (`docs/research/arcana_visual_evidence_assessment.md`).
- **Unverified:** everything else, including how sets are drawn (one transition carried two of three cards over; one transition is not enough to say), whether other cards exist, and any behavior at other resolutions.

## 3. Superseded decisions (the older text is kept and marked)

| Superseded statement                                                                         | Where it appeared                                                                                                                   | Replaced by                                                                           |
|----------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------|
| "1 Arcana is earned per round"                                                               | `arcana_store_audit.md` (7.1, 7.5), `arcana_recognition_requirements.md`, the catalog data and docstrings, the controller docstring | M2; corrected in the catalog data 2026-12-01 (the controller docstring still says it) |
| One purchase per round (`max_per_opportunity` 1) and a round identity (`opportunity`)        | controller, transaction model, the audit's purchase-limit table                                                                     | Requirement 2; D1, D3                                                                 |
| One purchase per visit (`max_per_visit` 1)                                                   | controller, transaction model, the audit's purchase-limit table                                                                     | Requirement 2; D1                                                                     |
| Prices unknown or variable (`mechanics.price: null`)                                         | the catalog data and its loader rule, earlier requirement tables                                                                    | M3, requirement 6; corrected in the catalog 2026-12-01 (`mechanics.card_cost`)        |
| A store reopening as a new earning opportunity                                               | the per-visit counter                                                                                                               | Requirement 4                                                                         |
| Persistent ownership across matches                                                          | the ledger, the transaction file                                                                                                    | M11, requirement 5; D4, D5                                                            |
| A mandatory visible ownership history; the ACQUIRED counter as an ownership display          | the ledger docstring, the audit's open item 6, the guide's O5, my own earlier note                                                  | M13, M14, requirement 7                                                               |
| Saving points to obtain a different set                                                      | the `min_score` hold behavior                                                                                                       | M5, M6, requirement 3                                                                 |
| "The selected card cannot be seen at all"                                                    | the reconciliation document, 3.2 item 3                                                                                             | Requirement 9                                                                         |
| M12 as first written: "Match Search, Hero Selection, Loading"                                | this baseline (M12), the reconciliation document, the visual-evidence assessment                                                    | M12 as corrected 2026-12-01: Match Found, Loading, Hero Selection, Phase 1/5          |
| "Thor Common Arcana" as the name and scope of the catalog; a hero field of thor in the facts | `thor_common_catalog.json`, `arcana_catalog.py`, the tests and several documents                                                    | M17; corrected 2026-12-01 (N1 resolved)                                               |

The catalog data (`mechanics.earn`, `price: null`) and the docstrings of the controller, ledger and transaction model are **left unchanged** by instruction; they are the stale items in D9.

## 4. BUG-006 technical backlog (D1 to D9 retained, nothing changed)

BUG-006 - Unresolved Arcana transaction bypasses purchase limits. The five-point economy (M2) and match-scoped bonuses (M11) are confirmed game mechanics, so the backlog is sorted by what kind of problem each item is.

| #   | Item                                                                                                                                                                      | Class                                                                                           |
|-----|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------|
| D1  | Defaults of one purchase per visit and per round, and the reasons `visit_limit` and `round_limit`.                                                                        | Obsolete product requirement (whether any engineering safeguard replaces them is a PM decision) |
| D2  | Capacity counted in transactions, not points: no balance input, no price-equals-one check, an unresolved click does not debit a point.                                    | Unresolved accounting defect                                                                    |
| D3  | The round identity, the unknown-round caveat and the "not evaluable" round limit.                                                                                         | Obsolete product requirement                                                                    |
| D4  | No match scope in the model or its file; old records keep blocking a new match.                                                                                           | Unresolved accounting defect (the match boundary is now owner-confirmed, M12)                   |
| D5  | The owned ledger has no match scope and can carry counts across a boundary.                                                                                               | Unresolved accounting defect                                                                    |
| D6  | No decisive confirmation indicator is registered; the selected card is the slot the bot clicked, not something observed.                                                  | Missing visual evidence and a missing decision                                                  |
| D7  | No ceiling per match; more than five transactions in one match would be an anomaly the model cannot flag.                                                                 | Unresolved accounting gap (a design addition derived from M2)                                   |
| D8  | The controller still carries the original BUG-006 defect (an unconfirmed click does not use up its limit) and the obsolete limits.                                        | Unresolved accounting defect and obsolete requirement                                           |
| D9  | Stale statements: the catalog data was corrected 2026-12-01 (N1); the docstrings of the controller, ledger and transaction model remain stale (unchanged by instruction). | Stale documentation, partly corrected                                                           |

The original defect is still real in the controller even though its one-per-round premise is gone: an unconfirmed click may have spent a point, and the code treats the capacity as unused.

**Update 2026-12-01:** the isolated accounting model was reconciled with this baseline. D2, D4, D5 and D7 are addressed inside the isolated model only, D1 and D3 stay as labeled safeguards, D6 and D8 remain open, and D9 is addressed for the code docstrings. The disposition table is `docs/research/arcana_transaction_safety.md`, section 9.4. The table above is kept unchanged as the record of the original backlog.

## 5. Evidence disposition

**Can be established by ordinary manual gameplay recordings** (no special setup, no tooling that touches the game):
- More sightings of Lethal Strike, Final Prey and Swift Evasion, and of every card in other slots.
- Balance values 3 to 5, by not spending for a few waves.
- Other look-alike screens (other shops and menus) met during normal navigation, to measure false positives. The Arcana overview is now supplied (two scroll positions of one interface).
- How often a set repeats a card, and how sets are drawn, by accumulating many sets.
- Another resolution or aspect ratio, only if the owner plays at one.

**Can be obtained from the recordings that already exist, without any new gameplay** (a request to whoever holds the recordings, not to the owner): frames at fine time spacing around the two or three selections they contain, and the One More Round to Phase 1/5 sequence (M12). The 28 supplied frames were taken about one to two seconds apart; the recordings themselves contain every frame.

**Cannot be established with the available sample:**
- General recognition accuracy, or any threshold. The sample is 28 correlated frames from two recordings, one machine and one resolution.
- The false-positive rate (one related interface, in two correlated screenshots, and nothing else).
- Robustness to occlusion beyond what the frames show (the cursor overlapped part of a name in two frames and never a price digit).
- Whether the selection highlight is a reliable, long enough signal to read a purchase from.
- Behavior across a restart or a match boundary.
- Anything that needs a live action.

**No further owner recording is requested.** Every question above is either answerable from the existing recordings or only worth asking once a specific reader is being built.

## 6. N1 (resolved 2026-12-01): the catalog is universal and no longer named after Thor

The catalog describes cards that are universal across characters (M17). It was named `data/arcana/thor_common_catalog.json` and carried `"hero": "thor"`; both were wrong and are corrected. **Previous name: `thor_common_catalog.json`** (older documents keep that name and are marked where they are superseded).

| Changed                                 | Now                                                                                                                                                                                                         |
|-----------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| File name                               | `data/arcana/common_catalog.json` (renamed with `git mv`, so history follows).                                                                                                                              |
| The `hero` field                        | Removed. The loader now rejects a hero in a facts catalog, and `Catalog.hero` is empty for it.                                                                                                              |
| `mechanics.earn` ("1 Arcana per round") | Removed. The match economy is recorded as numbers that must add up: start 1, after each of 4 waves 1, after the boss 0, standard match 5.                                                                   |
| `mechanics.price: null`                 | Replaced by `mechanics.card_cost: 1` (owner-confirmed fixed cost). The old key is rejected; a card entry still may not carry a price, cost, currency or balance.                                            |
| Other mechanics                         | Recorded explicitly: shop title, three offers, no reroll, no skip or swap, repeats, cumulative stacking, unspent points accumulate, the pending set is unchanged by accumulation, bonuses reset each match. |
| `source` text                           | Describes the origin (two owner screenshots), the confirmation on the shop frames, the universal scope and the previous name.                                                                               |
| Loader and tests                        | `DEFAULT_FACTS`, the module docstring and the catalog tests were updated together; new tests cover the universal scope, the fixed cost, the economy sum and the rejected legacy keys.                       |

**Unchanged on purpose:** all 11 card entries (identities, texts, values, conditions and the two duplicate entries with `amount: null` are identical to before), the provisional strategy file `thor_strategy_provisional.json` and its ratings (character-specific by design), `THOR_WEIGHTS`, the ranking, the controller, the ledger and the transaction model.

**Still open about naming:** `THOR_WEIGHTS` is the default weight set in `rank()` for any character, and the strategy file name carries the character (accurate). Making the default weights an explicit per-character choice is a separate change.

## 7. Catalog data model after the correction
- `data/arcana/common_catalog.json` (schema 2, kind `facts`): universal. `mechanics` plus the 11 cards; no character, no ratings, no per-card cost.
- `data/arcana/thor_strategy_provisional.json` (schema 1, kind `strategy`): character-specific provisional ratings, applied on top of the facts by `apply_strategy`.
- `scripts/arcana_catalog.load_default()` composes them; passing no strategy path gives unrated facts.
