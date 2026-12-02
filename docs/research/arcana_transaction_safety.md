# Feature #6: transaction safety and accounting (design, defect record, persistence)

> **Superseded in part (2026-12-01).** Owner-confirmed mechanics and the first owner recordings change several statements below: there is no one-purchase-per-round or per-visit limit, every card costs 1, points are earned at match start and after the four waves before the boss, reopening the store is not an earning event, acquired bonuses reset each match, and the screen is titled BLESSING SHOP. See `docs/research/arcana_requirements_reconciliation.md`.

Written 2026-12-01 on the development machine. Offline and input-free: the model in `scripts/arcana_transactions.py` is not imported by the runtime and not connected to the purchase controller or to any purchase execution. Starting HEAD `db5a629`.

## 1. The defect and its identifier

The accounting weakness found in the previous milestone is recorded here as **BUG-006**. **BUG-003 cannot be used:** it is already issue #3 (pause/resume state reconciliation), and BUG-001 to BUG-005 are all in use in the issue tracker and the project record. Issues #1 to #7 exist; the next number is #8. The PM approved **BUG-006** on 2026-12-01 as the permanent designation: *BUG-006 - Unresolved Arcana transaction bypasses purchase limits*. It is a defect designation, not a GitHub issue number; no issue has been filed under it.

**Defect:** `scripts/arcana_controller.py` counts only CONFIRMED purchases against its per-round, per-visit and session limits. A click that ends unconfirmed (timeout, closure, ambiguous balance) may have succeeded but leaves the capacity looking unused, so after `operator_cleared()` and a store reopen a second click is allowed in the same round.

**Reproduction (preserved as a regression):** `tests/test_arcana_transactions.py`, class `LegacyControllerCharacterization`, test `test_defect_an_unconfirmed_click_does_not_use_up_the_round_limit`. It drives the existing controller with mocked ticks and sends nothing. It describes what the controller does today; if it starts failing, the controller was changed and this document must change with it. The same scenario against the new model is blocked (`SameScenarioIsBlocked`).

## 2. Actual source behavior versus intended requirement

| Situation                                                                                 | Actual behavior of `arcana_controller.py` (verified by reading the source and by test)                                                                                                                | Intended requirement for the model                                                                                                                                      |
|-------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| An unresolved transaction                                                                 | State `unconfirmed`; the operator-needed flag is set, the visit is ended and a failure count rises. Not counted in `by_opportunity`, `visit_purchases` or `session_purchases`; only `attempts` rises. | Stays explicitly `unresolved` and counts as used capacity until an operator states the outcome.                                                                         |
| An acknowledgement timeout                                                                | `unconfirmed`, not retried in that visit (the 3 s window is an offline-design value).                                                                                                                 | `unresolved`. Never `rejected`: a timeout is not proof of failure.                                                                                                      |
| An operator clear                                                                         | `operator_cleared()` sets the flag false and nothing else; it records no outcome.                                                                                                                     | A review lifts only the hold; it neither confirms nor rejects and frees nothing. A stated outcome with evidence resolves it; "unknown" is allowed and resolves nothing. |
| Store closure and reopening                                                               | A closed, stable store resets the visit counters; the operator flag persists. A click outstanding when the store closes is `unconfirmed`.                                                             | A new visit clears nothing that is unresolved.                                                                                                                          |
| Application restart                                                                       | Everything is in memory and is lost.                                                                                                                                                                  | Recovery keeps unresolved records and turns an in-flight click into `unresolved` (section 5).                                                                           |
| **[Superseded in part 2026-12-01: see the requirements baseline]** Missing round identity | The per-round limit is skipped when `opportunity` is None, and a confirmed purchase with None is not recorded per round. Only the per-visit rule applies, and it resets on each reopening.            | Never invented. The round limit is reported as not evaluable; unknown-round records count conservatively while unverified.                                              |
| Ambiguous acknowledgement                                                                 | Any non-exact balance change is `unconfirmed`; an unread balance waits for the timeout. An exact fall by the price is called `confirmed`.                                                             | An exact fall only corroborates. Confirmation needs decisive evidence (section 3).                                                                                      |

## 3. Safety-model decisions

States: `pending`, `corroborated`, `confirmed`, `rejected`, `unresolved`. Only `rejected` releases capacity.

| Decision                                                                                   | Rule                                                                                                                                                                                                                                                                                                                                                                                               |
|--------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Capacity                                                                                   | Pending, corroborated, confirmed and unresolved all count as used, in the per-round, per-visit and session accounting.                                                                                                                                                                                                                                                                             |
| Timeout and interruption                                                                   | A pending click becomes unresolved. Never rejected. A corroborated click stays corroborated.                                                                                                                                                                                                                                                                                                       |
| Currency                                                                                   | An exact fall by the price adds corroborating evidence only. Other changes make a pending click unresolved. An unchanged, unread or uninterpretable balance decides nothing. A currency change never reaches the owned ledger.                                                                                                                                                                     |
| Confirmation                                                                               | Only (a) a registered decisive indicator seen present, or (b) an operator statement that the purchase happened, with the evidence stated. The model registers no indicator by default because the real confirmation UI has not been observed. An absent indicator never rejects.                                                                                                                   |
| Rejection                                                                                  | Only an operator statement that the purchase did not happen, with the evidence stated.                                                                                                                                                                                                                                                                                                             |
| Operator review versus outcome                                                             | A review marks the record reviewed (lifts the hold on other rounds) but keeps it unresolved and counted. An outcome statement needs 1 to 200 characters of plain text.                                                                                                                                                                                                                             |
| **[Superseded in part 2026-12-01: see the requirements baseline]** Round identity          | `None` means unknown and is stored as None. The model never generates one. With an unknown round the round limit is reported `not_evaluable_unknown_round`, and any unresolved, corroborated or pending record blocks. With a known round, records of unknown round count against it, except a confirmed purchase of unknown round from an earlier visit, which is reported as a caveat (see 3.1). |
| **[Superseded in part 2026-12-01: see the requirements baseline]** Visit and streak limits | Per-visit and a trailing run of unverified transactions (default 3) block until a confirmed or rejected outcome ends the run.                                                                                                                                                                                                                                                                      |
| Unavailable records                                                                        | An absent, unreadable or corrupt record store blocks every purchase. Missing records are not a record of nothing.                                                                                                                                                                                                                                                                                  |
| The ledger                                                                                 | `export_verified` records only confirmed transactions that carry their proof, once each.                                                                                                                                                                                                                                                                                                           |

### 3.1 Interface-dependent blockers (reported, not guessed)
- **The decisive confirmation signal** is unknown, so no indicator is registered. Until the owner's purchase sequence (guide R4) shows one, only an operator statement can confirm, and the model cannot confirm anything automatically.
- **The real acknowledgement delay** is unknown. The model has no timer; the caller decides when to call `timeout`.
- **The round identity** is unknown. The caveat in the table is a design trade-off that the PM should approve or tighten: counting every confirmed unknown-round purchase against every later round would block all future rounds after a single such purchase, while not counting it can allow a second purchase in what was in fact the same round. Both outcomes are bounded by the per-visit rule, the balance and the unverified-streak breaker. With a real round identity the caveat disappears.

## 4. Mutation results

Across 39 mutations of the model's invariants, all are caught except one that is redundant by design.

| Survivor                                              | Why it is redundant                                                                               | Independent guard      | Evidence                                                                          |
|-------------------------------------------------------|---------------------------------------------------------------------------------------------------|------------------------|-----------------------------------------------------------------------------------|
| The ledger export also accepts `corroborated` records | A corroborated record carries no operator or indicator proof, and the proof requirement skips it. | The proof requirement. | The mutation alone passes; with the proof requirement also removed, 2 tests fail. |

First-run survivors that exposed missing tests, since fixed: unproven records reaching the ledger (test: a forced confirmed record without proof is not exported), and duplicate ids on load being masked by a counter check (test: counters fixed so only the id guard can fail).

## 5. Persistence and recovery design (offline only, isolated test data)

Minimum state to keep unresolved transactions safe across a restart: the list of transaction records and two counters. Nothing else is needed, and no time values are kept because a restart makes them meaningless.

| Field     | Content                                                                                                                                                                                                                           |
|-----------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| File body | `schema`, `visit`, `next_id`, `records`                                                                                                                                                                                           |
| Record    | `id`, `slot` (0 to 2), `card_id`, `price` and `currency_before` (whole numbers or null), `visit`, `opportunity` (a caller value or null), `state`, `reason`, `reviewed`, `exported`, `evidence` (a list of kind and short detail) |
| Integrity | A SHA-256 of the canonical body is stored beside it; a mismatch, a bad schema, any malformed record, duplicate ids or inconsistent counters make the file **corrupt**.                                                            |
| Write     | Temp file in the same folder, flush and fsync, then atomic replace. A failed write removes the temp file and leaves the old file.                                                                                                 |

Recovery behavior:
- **Valid file:** records, counters and the visit number are restored. Each `pending` record becomes `unresolved`, **unreviewed**, with a `restart` evidence entry, so the operator must look before anything else is bought. Ids continue without reuse.
- **Absent file:** the book is unavailable and blocks purchases. A missing file cannot be told apart from a first run, so the operator declares a fresh start with a statement.
- **Unreadable or corrupt file:** the book is unavailable and blocks purchases. It is never treated as empty. The file is left untouched and `save` refuses to overwrite it; the operator sets the file aside by hand before declaring a fresh start.
- **Failure handling:** loading never raises for a bad file; the caller reads the status (`ok`, `absent`, `unavailable`, `corrupt`).
- **Privacy:** the file holds card ids, whole-number prices and balances, small counters and operator statements (plain text up to 200 characters). It holds no UID, name, path, address, screenshot or timestamp. Statements are free text, so the operator should not write identifying details in them; a test checks that the fixed field set is the only structure.
- **Residual risks:** a restart between the click and the first save loses the click; the design mitigates this only if the (future) caller saves **before** it sends the click. Whole-file tampering that also fixes the checksum is not defended against; this is a safety aid, not a security feature. A clock, a file lock for two processes and a backup copy were not designed.
- **Not done:** no live runtime persistence was added, no existing user file was read or migrated, and the tests use temporary folders only.

## 6. What did not change

The controller, the ranking, the ledger, the recognizer and the fixture framework are unchanged. The runtime does not import any Arcana module (a test asserts it). No input is sent, no screen is read and the game was not launched.

## 7. Milestone status and architectural dispositions (closeout, 2026-12-01)

### 7.1 Status

| Item                    | Record                                                                                                                                                                          |
|-------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| PM disposition          | The offline transaction-safety model is accepted.                                                                                                                               |
| Validated source        | `97808788ca33fe0570ee19569cb3865fe21ae2da`                                                                                                                                      |
| Local tests             | 1,025 passing (Windows development machine, offline, mocked and isolated).                                                                                                      |
| CI                      | Run `46696849018` on that commit: successful.                                                                                                                                   |
| Mutations               | 38 of 39 caught. The one survivor (the ledger export also accepting corroborated records) is redundant because the proof requirement still blocks it; see section 4.            |
| BUG-006                 | **Open.** The legacy controller (`scripts/arcana_controller.py`) is unchanged and still has the defect.                                                                         |
| The isolated correction | `scripts/arcana_transactions.py` is validated offline and is NOT connected to the controller, the runtime or any purchase execution. It corrects nothing in the running system. |
| The legacy controller   | Unchanged. Its defect is preserved by a characterization test that must keep passing until the controller is deliberately replaced under a separate approval.                   |

### 7.2 Dispositions

1. **Unknown round identity remains unknown.** It is stored as `None` and is never replaced.
2. **The round-limit guarantee remains not evaluable** without reliable round evidence. The model reports it as such and does not claim a per-round limit.
3. **A confirmed transaction with an unknown round is not evidence of later eligibility.** **The model as implemented does not yet follow this disposition.** In `check`, a confirmed purchase of unknown round from an earlier visit is reported as a caveat and is *not* counted against a later known round, which lets that later round proceed. The wording in section 3 (the round identity row) and in 3.1, item 3 describes that implemented behavior and is superseded by this disposition. A code change is required (for example, counting such a record against any later round until an operator statement or a real round identity resolves it, accepting that this blocks later rounds). It was **not** made, because this closeout is documentation only. Until it is made, treat the implemented behavior as non-conforming.
4. **Persistence limitations remain as documented in section 5:** a click lost between the click and the first save; tampering that also fixes the checksum is not defended against; no file lock for two processes; no backup copy; no clock.
5. **A declared fresh start is not a verified resolution.** `declare_fresh_start` asserts only that there is no earlier record to load. It resolves no transaction and is not evidence that any lost or set-aside transaction was purchased, rejected or harmless; whatever the old file held is unknown, not cleared. A transaction is resolved only by `operator_resolve` with a stated outcome and evidence. Limitation: the fresh-start statement is kept in memory only and is not written to the file, so after a restart the fact that a fresh start was declared is not recorded.

### 7.3 Stale labels
The docstrings of `scripts/arcana_transactions.py` and `tests/test_arcana_transactions.py` said "provisional id BUG-006, unfiled". They were corrected in the accounting reconciliation (section 9).

## 8. Reassessment after the owner-confirmed mechanics (2026-12-01)

The one-purchase-per-round and one-purchase-per-visit limits used in this document are no longer product requirements, and the unknown-round disposition in 7.2 no longer decides eligibility. The distinctions among unresolved, confirmed and rejected transactions, the rule that only a rejected one releases capacity, and the persistence and recovery design remain valid in principle but need re-scoping (capacity counted in points, a match scope for the file and the ledger). BUG-006 stays open and nothing was changed. Details: `docs/research/arcana_requirements_reconciliation.md`, section 5.

## 9. Isolated accounting reconciliation (2026-12-01)

Scope: the isolated models only (`scripts/arcana_transactions.py`, `scripts/arcana_ledger.py`) were reconciled with the authoritative baseline (`docs/research/arcana_requirements_baseline.md`). Nothing is connected to the controller or the runtime, and nothing here decides, allows or sends a purchase. BUG-006 stays **open**.

### 9.1 Verified accounting behavior versus assumptions about the game

| Kind                      | Statement                                                                                                                                                                                                         |
|---------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Verified (synthetic test) | What the model does with the records it is given: match scope, outcome separation, once-only accounting, bounds, persistence validation. Each rule has tests and mutation checks.                                 |
| Owner-confirmed mechanic  | Five points per standard match, every card costs one, points accumulate, bonuses reset each match (M2, M3, M4, M11). The constants `POINTS_PER_STANDARD_MATCH` and `CARD_COST` encode them.                       |
| Assumption (caller input) | When a match starts (`new_match` is a declaration with a stated basis, not detection), how many points were earned (`points_earned`, declared, never inferred), and the round identity (caller value or unknown). |
| Unknown (interface)       | What the store shows after a purchase. No decisive indicator is registered by default, so a purchase is confirmed only by a registered indicator or an operator statement. An ambiguous reading never confirms.   |

### 9.2 Accounting model changes

| Area                  | Change                                                                                                                                                                                                                                                      |
|-----------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Match scope           | Every record carries `match` (None means unknown). `new_match(id, basis)` is declared by the caller, keeps every record, turns an outstanding click into `unresolved` (never `rejected`), restarts the visit counter and refuses a reused id.               |
| Capacity versus scope | Blocking rules (outstanding, unreviewed, streak, visit, ceiling) look at the current match. Records of an unknown match count conservatively, but only in the first declared match. Older matches' unresolved records no longer block (D4).                 |
| Preservation          | No record is dropped at a boundary. `historical_unresolved()` lists older unresolved records; they stay resolvable by the operator and never reach the current ownership.                                                                                   |
| Points                | `points_summary(points_earned)` reports confirmed points, possibly spent points, a remaining range (or unknown), an over-commitment status, unread and unexpected prices. A per-match ceiling (`max_per_match`, default 5) blocks only in a declared match. |
| Ownership             | `owned_summary()` gives a confirmed lower bound and an upper bound, never an exact value. `rebuild_ledger()` restores a ledger from the persisted book. `reconcile(ledger)` reports drift.                                                                  |
| Duplicates            | The ledger ignores a repeated `source_id`; export uses `match:id`; a lost `exported` flag cannot double count; ids are never reused; a contradicting statement on a confirmed or rejected record is refused, not applied.                                   |
| Ledger                | `OwnedLedger(match=...)` stands for one match; `total()` added; docstring states match-scoped counts and that the ACQUIRED counter is loot, not Arcana.                                                                                                     |
| Persistence           | Schema 2 adds `match` and `matches`. Schema 1 files load with every match unknown. Loading validates everything first; one bad field makes the whole file corrupt (see 9.3).                                                                                |
| Stale text            | Docstrings of the transaction model, the ledger and the controller no longer say Arcana is earned per round or that BUG-006 is "unfiled". The controller change is a docstring only (its code is unchanged, checked by comparing the syntax trees).         |

### 9.3 Persisted records now rejected as corrupt (all with a valid checksum)

A record whose `match` key is missing in a schema 2 file or names an undeclared match; a current match that is not the last declared one; duplicate, malformed or empty match entries; a confirmed record without its proof; a rejected record without an operator statement; a corroborated record without its signal; an `exported` flag on a record that is not confirmed; a malformed id; a `next_id` at or below an existing id (it would reuse one); a negative or non-integer counter. A corrupt file is never partly loaded, never trimmed and never overwritten by an empty book.

### 9.4 D1 to D9 dispositions

| #  | Isolated accounting model                                                                                                                                                                                                                                                                         | Existing controller                                                       | Status                                                |
|----|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|-------------------------------------------------------|
| D1 | Defaults of one per visit and per round kept as configurable conservative safeguards, documented as not game rules. Not removed: whether a safeguard replaces them is a PM decision.                                                                                                              | Unchanged; the limits are labeled obsolete in its docstring.              | Documented, PM decision open                          |
| D2 | Addressed in the model as accounting: points counted per match, an unresolved click counts as possibly spent, price read or the confirmed cost, ceiling anomaly guard. No balance-based eligibility was added (out of scope; a balance read after a click cannot tell a spend from a missed one). | Unchanged: capacity still counts confirmed transactions, not points.      | Addressed in the model; unresolved in the controller  |
| D3 | Unchanged: the round identity stays caller-supplied or unknown and the round limit stays not evaluable.                                                                                                                                                                                           | Unchanged.                                                                | Obsolete requirement, retained and labeled            |
| D4 | Addressed: match scope in records and file, declared boundary, older unresolved records preserved without blocking. Boundary detection is not implemented.                                                                                                                                        | Unresolved: no match scope.                                               | Addressed in the model; unresolved in the controller  |
| D5 | Addressed: ledger scoped to one match, exact-match export, once-only entries, rebuild and reconcile. The ledger itself is not persisted (it is rebuilt from the book).                                                                                                                            | Unresolved: it accepts any ledger and the ledger has no scope of its own. | Addressed in the model; unresolved in the controller  |
| D6 | Not addressed: no decisive indicator is registered. The model refuses to infer one.                                                                                                                                                                                                               | Unchanged: the selected card is the slot clicked.                         | Open: missing visual evidence and a decision          |
| D7 | Addressed as an anomaly guard (`max_per_match`, default 5 from M2), evaluable only in a declared match; an over-ceiling file still loads and blocks.                                                                                                                                              | Unresolved: no per-match ceiling.                                         | Addressed in the model; unresolved in the controller  |
| D8 | Not applicable to the model.                                                                                                                                                                                                                                                                      | Unresolved: the original defect and the obsolete limits remain.           | Open. BUG-006 stays open                              |
| D9 | Addressed in the docstrings of the model, the ledger and the controller, and in the labels of this document (7.3). Older research documents stay marked superseded in the baseline.                                                                                                               | Docstring corrected only.                                                 | Addressed for code; older documents remain as history |

### 9.5 Remaining BUG-006 limitations

- The controller still counts only confirmed purchases against its limits, so an unconfirmed click leaves its capacity looking unused. The characterization tests that pin this behavior still pass and must keep passing until the controller is deliberately replaced under a separate approval.
- The isolated model trusts the match boundary the caller declares. A wrongly declared boundary releases the older match's capacity; nothing detects a boundary automatically, and nothing here was approved to.
- The decisive confirmation signal is unknown, so in practice a purchase is confirmed only by an operator statement.
- Points earned are declared, not observed; the remaining-points range is only as good as that declaration.
- The ledger is in memory and rebuilt from the book; the book remains subject to the persistence limits in section 5 (a click lost before the first save, tampering that fixes the checksum, no file lock, no backup).
- Schema 1 records stay of unknown match for good.

## 10. Evidence for the three remaining dependencies (2026-12-02)

Offline, non-actuating. Sources: the committed labels-only truth (`tests/fixtures/arcana_owner_labels/recording_truth.json`, two private manual recordings, one labeler), the runtime's own session `samples.csv` files on the gaming PC (numbers only, nothing committed), and the Arcana documents. Findings are pinned by `tests/test_arcana_recording_truth_dependencies.py`. Nothing here registers an indicator or changes a model.

**Purchase confirmation (D6): partly resolvable, not decidable from this evidence.**
- Observed in all ten labeled selections (eight final, two intermediate): a highlight on the chosen slot, then a closed shop (final selections) or a replaced set with the balance lowered by exactly the price. For the eight final selections the shop closes 0.50 to 0.52 s after the highlight starts.
- The highlight lasts about half a second and the runtime samples about every half second, so a sampler can miss it; the consequences (shop closed, set replaced, balance lowered) persist and are the candidates.
- A set change does not name the bought card: the two intermediate selections differ (one card replaced in place, one set shifted a slot with the chosen card carried over), so only the slot the bot clicked identifies the card.
- **Missing evidence:** no failed or refused selection exists in the labels, so no candidate can be shown to separate success from failure; the labels come from one labeler and a full-rate review, not a detector. **Decision needed from the PM:** whether to register "shop closed or set replaced, with the balance lowered by the price, after a click on slot k" as a decisive indicator on the positive evidence alone. It is not registered, and every confirmation remains an operator statement.

**Match boundary: sufficient to specify, not independently verified.**
- The labeled Arcana recordings contain no boundary. The runtime's session files do: in 29 sessions on this machine, all 300 increments of the runtime's match counter coincide with a cluster of `match_found`, `map_loading` and `hero_selection` samples; there are 327 clusters, and the 27 without a nearby increment are 22 first-match launches (a first match has no earlier increment), 3 at the very end of a session (stopped while loading) and 2 splits of one boundary by a gap longer than 20 s.
- Limits: the counter and the screens come from the same runtime, so the agreement is not an independent ground truth; the real match outcomes (for example the unknown 22nd match of the overnight session) are not labeled.
- So a boundary can be declared from those screens (the model's `new_match(id, basis)`), and a bot started mid-match has an unknown match, which the model already represents.

**Points earned: observed versus declared is now clear.**
- The game shows only the unspent balance (the in-shop REMAINING value and a badge beside the store label before each opening). Earned points are never displayed.
- Earned can be derived as the opening balance plus the confirmed spend since the match start; in both recordings the balances total exactly five (recording A: 1+1+1+1+1; recording B: 1+0+2+2), matching the owner-confirmed five per standard match. The derivation is exact only if every spend since the start was seen; from a mid-match start it is a lower bound.
- **Missing:** no balance reader exists (the labels cover balances 0 to 2 only), and other match types are unobserved.

**Remaining engineering blockers (none implemented):** a persistent-state confirmation reader (shop closed or set replaced) and a balance reader, neither built; a PM decision on registering an indicator; negative-case evidence that needs the owner to attempt a refused selection, not requested.

### 10.1 Third recording, `clip_1,796,241,800,162.mp4` (2026-12-02): what is new

Offline, non-actuating: frames of the five shop openings were read at 10 Hz by eye (full resolution, one labeler); no reader, indicator or model was changed, and the footage stays private (the `recording_truth.json` labels and their tests are unchanged). The recording is one full match (a defeat summary, One More Round, then a victory), played by hand.

**Not present, so these dependencies stay open:**
- **Refused or unsuccessful selection: none.** Five selections, five successes (highlight on the chosen slot, balance 1 to 0 with the ghosted digit about 0.2 s later, shop closed 0.5 to 0.6 s after the highlight starts). With the ten earlier labeled selections that is fifteen successes and still no negative case.
- **Balance above two: none.** Every opening shows REMAINING 1 (the owner spent each point as it arrived); the badge before each opening also reads 1.

**Present and new (a partial closure):**
- **A complete match boundary was seen directly**, independent of the runtime's counter: defeat final summary with One More Round (8.0 to 11.0 s), Match Found (12.5 s), the map title (18.0 to 20.0 s), hero selection (about 24.0 to 43.0 s), then preparation with its countdown (00:14 at 44.0 s) and the Arcana store badge already showing 1. The production classifier reads the same stretch as `match_found`, `map_loading` and `hero_selection` with unclassified samples in the gaps. This fills the gap that M12 listed (the transition from a final summary through One More Round "is not recorded"), and shows the first point (M2) is available from the start of preparation. It is **one** boundary, from a defeat, observed by one labeler: it does not verify the runtime's match counter over a session, and M11 (bonuses reset) is still not observable.
- **Five openings in one match at phases 1/5 to 5/5, each with three offers at price 1**, closing automatically at zero (M2, M3, M5, M8): consistent, no contradiction.

**One unexplained observation, not a contradiction of a stated mechanic:** the offers at phase 2/5 and phase 3/5 were the identical ordered set (Final Prey, Chain Lightning, Swift Evasion) although a selection (Chain Lightning) was made between them. Every earlier consecutive pair in the labeled recordings differed after a selection. A coincidence cannot be excluded and no model assumes that a set changes, so nothing here needs a change; it is recorded so it is not assumed to be impossible.

**Dependencies that can now be closed:** none of the three evidence dependencies (negative case, balances above two, an independently verified boundary over a session). The M12 recorded-transition gap is closed for one boundary.

### 10.2 Fourth recording, `clip_1,796,243,692,344.mp4` (2026-12-02): balances above two and the match boundary

Offline, non-actuating: every shop opening and a series of HUD frames were read at full resolution by one labeler (the production classifier gave the screen segments); the footage is private (137.71 s, 1920x1080, SHA-256 `2c5ed52c...8d44`) and no reader, model or test was changed. The recording starts in phase 4/5 of one match and holds a victory and the start of the next match.

| Seconds | Phase | REMAINING in the shop | HUD badge outside the shop | Selection |
|---|---|---|---|---|
| 4.8 to 6.5 | 4/5 | 4 | 4 (0.5, 3.0 and 6.6 s) | none |
| 29.5 to 31.5 | 4/5 | 4 | not read | none |
| 39.6 to 42.8 | 5/5 | 5 | 5 (45 to 64 s) | none; closed without a highlight at about 42.9 s |
| 53.8 to 55.0 | 5/5 | 5 | 5 (53.6 and 56.0 s) | none |
| 128.7 to about 131.5 | next match, 1/5 | 1 | 1 (127.0 s, and 132.5 to 137.0 s) | none |

All five openings showed three offers at price 1. The first four showed the same three cards (Iron Body, First Blood, Indomitable); the next match's opening showed a different set (Chain Lightning, Swift Evasion, Ironclad). Correction to a first reading: the shop at phase 5/5 closed at about 42.9 s, not 44 s.

**Verified facts:**
- **Balances 4 and 5 are displayed**, in the shop and by the HUD badge, and agree with each other. Balance 3 was not seen (the recording begins at phase 4/5). The count equals the phase number while nothing is spent (4 at phase 4/5, 5 at phase 5/5), as the five-point rule predicts.
- **Closing the shop without a selection leaves the balance and the pending offers unchanged** (5 before and after; the same set returns at the next opening).
- **The unspent point balance resets at a match boundary:** 5 was displayed at 64 s (the HUD is absent from 68 s to the victory), and the first reading in the next match, at 127.0 s in phase 1/5, was 1, with a different offer set. Unspent points did not carry over, and the new match granted exactly one at its start.
- **The full boundary was observed by eye** (victory banner 70.5 s, MVP 74.5 to 84 s, progression, results, final summary 91.5 to 93.5 s, Match Found 94.5 s, map title 101 to 102.5 s, hero selection 107.5 to 125.5 s, phase 1/5 HUD by 127.0 s), a second independently observed boundary after the defeat one in section 10.1.
- **The digit shown in the first frame after an opening was the previous visit's last value** (a faint 4 under the 5 at 39.6 s), consistent with the earlier "stale zero" after a zero-balance close. A future balance reader would need to ignore the first moments after an opening; none is built.

**Not established, so these stay open:**
- **Purchased-bonus reset (M11) is not observed:** no card was selected in either match and the game shows no acquired-Arcana display (M14), so there was nothing to reset. The point-balance reset above is a different thing and does not support it.
- **Refused or unsuccessful selection:** none; no selection was attempted.
- **Balance 3,** and any balance above 5 (not expected under M2).
- **The runtime match counter** is still not checked against independent boundaries over a session (two single boundaries now observed).

**Gaps that can now be closed:** balances above two (4 and 5, with 3 unobserved); the unspent-point reset at a boundary; the recorded One More Round route (defeat and victory). Everything else above remains.

### 10.3 Offline accounting milestone closed (2026-12-02)

PM decisions: balances 4 and 5 and the unspent-point reset are directly evidenced; balance 3 is no longer a research requirement; purchased-bonus reset stays unverified; purchase confirmation stays corroborating only.

**Probed against the isolated models (book, ledger, ranking, contract check), synthetic fixtures only.** Already accommodated, no change: balances 4 and 5 as readings and as the five-point match total; unspent points and an unresolved click from one match not entering the next match's points or ownership, while staying visible as history; a history that starts mid-match (a first reading of 4) not being called inconsistent; unresolved and corroborated clicks never counted as confirmed or owned; an unknown match staying unknown. **Two real gaps, closed in the contract check** (it only reports; 7 new tests, 55 in the file): a balance read in a match that exceeds the declared points (earned is at least the balance read plus the points already confirmed spent), which is exactly what a balance left over from before a boundary looks like, now reported as `PT_BALANCE_ABOVE_DECLARED`; and a balance above the standard five, reported as the anomaly `BK_BALANCE_ABOVE_STANDARD`. Only confirmed spends enter the lower bound, so an unresolved click never forces a contradiction. 55 mutations of the checker in all (30 + 16 + 9) were killed; two earlier test fixtures were corrected because they reused a balance that contradicted the points they declared.

**Dependencies that cannot be resolved within the offline model:**
1. A decisive purchase-confirmation indicator: none is registered (PM: corroborating only); validating one needs a refused or failed selection, which no recording holds, and a reader that sees persistent state.
2. Purchased-bonus reset (M11): no purchase and no acquired-Arcana display (M14) in any recording.
3. A refused or unsuccessful selection: not attempted in any recording.
4. Match boundaries: the model trusts the boundary its caller declares; the runtime counter has not been verified against independent boundaries over a session (two single boundaries are observed).
5. Earned points: never displayed; the model only bounds them from below, and the balance reader that would supply the readings is not built.
6. Recognition: balance, shop-closed and set-replaced readers (and ignoring the first moments after an opening) do not exist.
7. The real acknowledgement delay (the caller decides when to time out) and the round identity (unknown, a PM trade-off already recorded).
8. Anything that connects the models to the legacy controller or to a purchase (BUG-006's controller defect), which needs production approval.
