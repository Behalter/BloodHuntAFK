# Feature #6: Arcana Store requirements baseline (authoritative)

As of 2026-12-01 this is the single authoritative statement of Arcana Store mechanics and product requirements. Where another Feature #6 document disagrees, this one governs. Older statements are **marked as superseded, not deleted**, so the development record stays intact. Starting HEAD `aa42a03`. This baseline changes no code, data, test expectation or runtime behavior.

## 1. Confirmed game mechanics

Every row is **owner-confirmed**: it is the owner's statement of how the game works, not a measured detector result. The last column says whether the 28 supplied frames (two manual recordings) are consistent with it, which is a separate matter. "Not testable" means the frames neither support nor contradict it.

| #   | Mechanic                                                                                                                                                                                                   | Frames                                                                                        |
|-----|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|
| M1  | The interface is titled BLESSING SHOP; in play, the HUD entry reads ARCANA STORE with a G key label.                                                                                                       | Consistent (title in all 17 store frames).                                                    |
| M2  | A standard match offers five Arcana points: one at the start and one after each of the four waves before the boss. None after the boss.                                                                    | Consistent for the five visits (phases 1/5 to 5/5); the boss rule is not testable.            |
| M3  | Every card costs exactly one point.                                                                                                                                                                        | Consistent (price 1 on all 24 offer cards).                                                   |
| M4  | Unspent points accumulate.                                                                                                                                                                                 | Consistent (REMAINING 2 at 129 s).                                                            |
| M5  | Each offer set has exactly three cards. Offers cannot be skipped, swapped or rerolled.                                                                                                                     | Consistent (three cards; the on-screen hint).                                                 |
| M6  | Accumulating points does not change the pending offer set.                                                                                                                                                 | Consistent (same set and order at 27 to 29 s and 129 to 131 s).                               |
| M7  | The shop can be opened with zero points and then shows the next available set.                                                                                                                             | Consistent (27 s and 29 s).                                                                   |
| M8  | After a manual selection the shop closes automatically if the balance reaches zero; if points remain it shows the next three.                                                                              | Consistent (closing in all five visits; REMAINING 2 to 1 with a new set).                     |
| M9  | Several manual selections in one visit or phase are legitimate.                                                                                                                                            | Consistent (131 s to 133 s).                                                                  |
| M10 | Duplicate bonuses stack cumulatively.                                                                                                                                                                      | Not testable.                                                                                 |
| M11 | Acquired Arcana bonuses reset at the start of each new match.                                                                                                                                              | Not testable.                                                                                 |
| M12 | Choosing One More Round always leads through Match Search, Hero Selection, Loading and Phase 1/5 preparation.                                                                                              | Not testable (no such frames).                                                                |
| M13 | The HUD counter labeled ACQUIRED counts equipment and loot drops. It is unrelated to Arcana.                                                                                                               | Consistent (loot notices appear and the count grows between visits).                          |
| M14 | Whether the game offers any display of acquired Arcana is unknown. Such a display is not required.                                                                                                         | Not testable.                                                                                 |
| M15 | The Hero > Arcana overview (titled COMMON ARCANA) is reachable outside active Blood Hunt play. It is the only other Arcana-specific interface in the mode and is distinct from the in-match BLESSING SHOP. | Consistent (two overview screenshots, one interface at two scroll positions).                 |
| M16 | The overview lists the 11 Common Arcana and was the original reference for the catalog.                                                                                                                    | Consistent (all 11 names and effect numbers match the catalog; the wording matches the shop). |
| M17 | Common Arcana are universal across playable characters: there are no Thor-exclusive or character-specific Arcana cards. The catalog is universal; the provisional strategy ratings are character-specific. | Not testable (only Thor was played).                                                          |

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

| Superseded statement                                                                         | Where it appeared                                                                                                                   | Replaced by                |
|----------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|----------------------------|
| "1 Arcana is earned per round"                                                               | `arcana_store_audit.md` (7.1, 7.5), `arcana_recognition_requirements.md`, the catalog data and docstrings, the controller docstring | M2                         |
| One purchase per round (`max_per_opportunity` 1) and a round identity (`opportunity`)        | controller, transaction model, the audit's purchase-limit table                                                                     | Requirement 2; D1, D3      |
| One purchase per visit (`max_per_visit` 1)                                                   | controller, transaction model, the audit's purchase-limit table                                                                     | Requirement 2; D1          |
| Prices unknown or variable (`mechanics.price: null`)                                         | the catalog data and its loader rule, earlier requirement tables                                                                    | M3, requirement 6; D9      |
| A store reopening as a new earning opportunity                                               | the per-visit counter                                                                                                               | Requirement 4              |
| Persistent ownership across matches                                                          | the ledger, the transaction file                                                                                                    | M11, requirement 5; D4, D5 |
| A mandatory visible ownership history; the ACQUIRED counter as an ownership display          | the ledger docstring, the audit's open item 6, the guide's O5, my own earlier note                                                  | M13, M14, requirement 7    |
| Saving points to obtain a different set                                                      | the `min_score` hold behavior                                                                                                       | M5, M6, requirement 3      |
| "The selected card cannot be seen at all"                                                    | the reconciliation document, 3.2 item 3                                                                                             | Requirement 9              |
| "Thor Common Arcana" as the name and scope of the catalog; a hero field of thor in the facts | `thor_common_catalog.json`, `arcana_catalog.py`, the tests and several documents (see N1)                                           | M17                        |

The catalog data (`mechanics.earn`, `price: null`) and the docstrings of the controller, ledger and transaction model are **left unchanged** by instruction; they are the stale items in D9.

## 4. BUG-006 technical backlog (D1 to D9 retained, nothing changed)

BUG-006 - Unresolved Arcana transaction bypasses purchase limits. The five-point economy (M2) and match-scoped bonuses (M11) are confirmed game mechanics, so the backlog is sorted by what kind of problem each item is.

| #   | Item                                                                                                                                          | Class                                                                                           |
|-----|-----------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------|
| D1  | Defaults of one purchase per visit and per round, and the reasons `visit_limit` and `round_limit`.                                            | Obsolete product requirement (whether any engineering safeguard replaces them is a PM decision) |
| D2  | Capacity counted in transactions, not points: no balance input, no price-equals-one check, an unresolved click does not debit a point.        | Unresolved accounting defect                                                                    |
| D3  | The round identity, the unknown-round caveat and the "not evaluable" round limit.                                                             | Obsolete product requirement                                                                    |
| D4  | No match scope in the model or its file; old records keep blocking a new match.                                                               | Unresolved accounting defect (the match boundary is now owner-confirmed, M12)                   |
| D5  | The owned ledger has no match scope and can carry counts across a boundary.                                                                   | Unresolved accounting defect                                                                    |
| D6  | No decisive confirmation indicator is registered; the selected card is the slot the bot clicked, not something observed.                      | Missing visual evidence and a missing decision                                                  |
| D7  | No ceiling per match; more than five transactions in one match would be an anomaly the model cannot flag.                                     | Unresolved accounting gap (a design addition derived from M2)                                   |
| D8  | The controller still carries the original BUG-006 defect (an unconfirmed click does not use up its limit) and the obsolete limits.            | Unresolved accounting defect and obsolete requirement                                           |
| D9  | Stale statements in the catalog data and in the controller, ledger and transaction docstrings (the Thor naming is recorded separately as N1). | Stale documentation (left unchanged by instruction)                                             |

The original defect is still real in the controller even though its one-per-round premise is gone: an unconfirmed click may have spent a point, and the code treats the capacity as unused.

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

## 6. Naming discrepancy N1 (recorded, not fixed)

The catalog describes cards that are **universal** (M17), but it is named after Thor. Nothing was renamed: this assignment is documentation only.

| Where                                                                                                                                                             | What it says                                                                                                                                              |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------|
| `data/arcana/thor_common_catalog.json` (file name)                                                                                                                | The universal catalog carries a character name.                                                                                                           |
| The same file, field `"hero": "thor"`, and `Catalog.hero` in `scripts/arcana_catalog.py`                                                                          | A hero field on data that does not depend on the hero.                                                                                                    |
| `scripts/arcana_catalog.py` (`DEFAULT_FACTS`, the module docstring) and `tests/test_arcana_catalog.py` (file-name literals and a test of the two data file names) | The file name is hard-coded in the loader and the tests.                                                                                                  |
| Documents: "Thor Common Arcana" in `arcana_recognition_requirements.md`, `arcana_store_audit.md`, `arcana_requirements_reconciliation.md` and `PROJECT_STATE.md`  | The scope is described wrongly (marked superseded where it appears).                                                                                      |
| `data/arcana/thor_strategy_provisional.json`, `rk.THOR_WEIGHTS`                                                                                                   | **Accurate by design**: the strategy ratings are character-specific. The one concern is that `THOR_WEIGHTS` is the default for any character in `rank()`. |

**Recommended future correction (a separate, approved change):** give the universal catalog a hero-neutral name (for example `common_catalog.json`); remove or neutralize the `hero` field and `Catalog.hero`; keep one strategy file per character with the character in its name and make the default weights an explicit per-character choice; update the loader constants, the tests and the documents in the same change; keep a short note that the old name existed.
