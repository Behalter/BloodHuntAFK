# Feature #6: transaction safety and accounting (design, defect record, persistence)

> **Superseded in part (2026-12-01).** Owner-confirmed mechanics and the first owner recordings change several statements below: there is no one-purchase-per-round or per-visit limit, every card costs 1, points are earned at match start and after the four waves before the boss, reopening the store is not an earning event, acquired bonuses reset each match, and the screen is titled BLESSING SHOP. See `docs/research/arcana_requirements_reconciliation.md`.

Written 2026-12-01 on the development machine. Offline and input-free: the model in `scripts/arcana_transactions.py` is not imported by the runtime and not connected to the purchase controller or to any purchase execution. Starting HEAD `db5a629`.

## 1. The defect and its identifier

The accounting weakness found in the previous milestone is recorded here as **BUG-006**. **BUG-003 cannot be used:** it is already issue #3 (pause/resume state reconciliation), and BUG-001 to BUG-005 are all in use in the issue tracker and the project record. Issues #1 to #7 exist; the next number is #8. The PM approved **BUG-006** on 2026-12-01 as the permanent designation: *BUG-006 - Unresolved Arcana transaction bypasses purchase limits*. It is a defect designation, not a GitHub issue number; no issue has been filed under it.

**Defect:** `scripts/arcana_controller.py` counts only CONFIRMED purchases against its per-round, per-visit and session limits. A click that ends unconfirmed (timeout, closure, ambiguous balance) may have succeeded but leaves the capacity looking unused, so after `operator_cleared()` and a store reopen a second click is allowed in the same round.

**Reproduction (preserved as a regression):** `tests/test_arcana_transactions.py`, class `LegacyControllerCharacterization`, test `test_defect_an_unconfirmed_click_does_not_use_up_the_round_limit`. It drives the existing controller with mocked ticks and sends nothing. It describes what the controller does today; if it starts failing, the controller was changed and this document must change with it. The same scenario against the new model is blocked (`SameScenarioIsBlocked`).

## 2. Actual source behavior versus intended requirement

| Situation                   | Actual behavior of `arcana_controller.py` (verified by reading the source and by test)                                                                                                                | Intended requirement for the model                                                                                                                                      |
|-----------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| An unresolved transaction   | State `unconfirmed`; the operator-needed flag is set, the visit is ended and a failure count rises. Not counted in `by_opportunity`, `visit_purchases` or `session_purchases`; only `attempts` rises. | Stays explicitly `unresolved` and counts as used capacity until an operator states the outcome.                                                                         |
| An acknowledgement timeout  | `unconfirmed`, not retried in that visit (the 3 s window is an offline-design value).                                                                                                                 | `unresolved`. Never `rejected`: a timeout is not proof of failure.                                                                                                      |
| An operator clear           | `operator_cleared()` sets the flag false and nothing else; it records no outcome.                                                                                                                     | A review lifts only the hold; it neither confirms nor rejects and frees nothing. A stated outcome with evidence resolves it; "unknown" is allowed and resolves nothing. |
| Store closure and reopening | A closed, stable store resets the visit counters; the operator flag persists. A click outstanding when the store closes is `unconfirmed`.                                                             | A new visit clears nothing that is unresolved.                                                                                                                          |
| Application restart         | Everything is in memory and is lost.                                                                                                                                                                  | Recovery keeps unresolved records and turns an in-flight click into `unresolved` (section 5).                                                                           |
| Missing round identity      | The per-round limit is skipped when `opportunity` is None, and a confirmed purchase with None is not recorded per round. Only the per-visit rule applies, and it resets on each reopening.            | Never invented. The round limit is reported as not evaluable; unknown-round records count conservatively while unverified.                                              |
| Ambiguous acknowledgement   | Any non-exact balance change is `unconfirmed`; an unread balance waits for the timeout. An exact fall by the price is called `confirmed`.                                                             | An exact fall only corroborates. Confirmation needs decisive evidence (section 3).                                                                                      |

## 3. Safety-model decisions

States: `pending`, `corroborated`, `confirmed`, `rejected`, `unresolved`. Only `rejected` releases capacity.

| Decision                       | Rule                                                                                                                                                                                                                                                                                                                                                                                               |
|--------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Capacity                       | Pending, corroborated, confirmed and unresolved all count as used, in the per-round, per-visit and session accounting.                                                                                                                                                                                                                                                                             |
| Timeout and interruption       | A pending click becomes unresolved. Never rejected. A corroborated click stays corroborated.                                                                                                                                                                                                                                                                                                       |
| Currency                       | An exact fall by the price adds corroborating evidence only. Other changes make a pending click unresolved. An unchanged, unread or uninterpretable balance decides nothing. A currency change never reaches the owned ledger.                                                                                                                                                                     |
| Confirmation                   | Only (a) a registered decisive indicator seen present, or (b) an operator statement that the purchase happened, with the evidence stated. The model registers no indicator by default because the real confirmation UI has not been observed. An absent indicator never rejects.                                                                                                                   |
| Rejection                      | Only an operator statement that the purchase did not happen, with the evidence stated.                                                                                                                                                                                                                                                                                                             |
| Operator review versus outcome | A review marks the record reviewed (lifts the hold on other rounds) but keeps it unresolved and counted. An outcome statement needs 1 to 200 characters of plain text.                                                                                                                                                                                                                             |
| Round identity                 | `None` means unknown and is stored as None. The model never generates one. With an unknown round the round limit is reported `not_evaluable_unknown_round`, and any unresolved, corroborated or pending record blocks. With a known round, records of unknown round count against it, except a confirmed purchase of unknown round from an earlier visit, which is reported as a caveat (see 3.1). |
| Visit and streak limits        | Per-visit and a trailing run of unverified transactions (default 3) block until a confirmed or rejected outcome ends the run.                                                                                                                                                                                                                                                                      |
| Unavailable records            | An absent, unreadable or corrupt record store blocks every purchase. Missing records are not a record of nothing.                                                                                                                                                                                                                                                                                  |
| The ledger                     | `export_verified` records only confirmed transactions that carry their proof, once each.                                                                                                                                                                                                                                                                                                           |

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
The docstrings of `scripts/arcana_transactions.py` and `tests/test_arcana_transactions.py` still say "provisional id BUG-006, unfiled". They were left unchanged so that this closeout changes no source file; update them with the next code change.

## 8. Reassessment after the owner-confirmed mechanics (2026-12-01)

The one-purchase-per-round and one-purchase-per-visit limits used in this document are no longer product requirements, and the unknown-round disposition in 7.2 no longer decides eligibility. The distinctions among unresolved, confirmed and rejected transactions, the rule that only a rejected one releases capacity, and the persistence and recovery design remain valid in principle but need re-scoping (capacity counted in points, a match scope for the file and the ledger). BUG-006 stays open and nothing was changed. Details: `docs/research/arcana_requirements_reconciliation.md`, section 5.
