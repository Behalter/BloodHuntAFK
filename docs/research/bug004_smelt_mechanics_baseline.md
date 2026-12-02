# BUG-004 smelting mechanics baseline and outcome-model assessment

Written 2026-12-02 on the development machine, starting HEAD `d013c8f8b454920b5d945ab23063e1f32bf4534e`. Offline, non-actuating work: two pure models and their synthetic tests. Nothing here sends input, recognizes a screen, navigates, handles a confirmation, or is connected to the runtime, and no protective stop was changed. No private screenshot or account identifier is committed. BUG-004 stays open until its production behavior is resolved and accepted.

## 1. How each statement is labeled

| Label                       | Meaning                                                                                                                                                                                       |
|-----------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Owner-verified**          | Seen by the owner in a manual smelt (screenshots) or stated by the owner as their own observation. One smelt only.                                                                            |
| **Historically documented** | Written down by the original developer (`CLAUDE.md`, storage-full routine section, 2026-11-21). The owner does **not** independently recall it and **accepts it as the working requirement**. |
| **Assumed**                 | Needed by the models, seen at most once, or reasoned. Each is a parameter or flag in the model, not a hidden constant.                                                                        |
| **Unknown**                 | Not shown by any evidence.                                                                                                                                                                    |

## 2. Mechanics baseline

| #   | Mechanic                                                                                                                                                         | Label                                                                                                 |
|-----|------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------|
| S1  | Clicking SMELT on a selection **without Legendary gear** produced **no confirmation popup**.                                                                     | **Owner-verified** (the owner confirms no Legendary gear was included)                                |
| S2  | The smelt then showed an ACQUIRED overlay: one item (URU SHARD), a quantity, and SPACE CONTINUE, over the blurred forge.                                         | **Owner-verified** (screenshot)                                                                       |
| S3  | The quantity acquired equals the projected proceeds shown on the forge before the click (325,920 = 325,920).                                                     | **Owner-verified** (one smelt, exact)                                                                 |
| S4  | The currency balance rose by exactly the quantity acquired (168,169,280 to 168,495,200).                                                                         | **Owner-verified** (one smelt, exact)                                                                 |
| S5  | The item count fell by the number selected: 871 listed, 765 selected, 106 listed afterwards; the selection count then read 0/106.                                | **Owner-verified** (one smelt, exact)                                                                 |
| S6  | The ACQUIRED overlay is a generic reward overlay; its title alone identifies no cause.                                                                           | **Owner-verified** (observed) and reasoned                                                            |
| S7  | A confirmation popup ("currently contains Legendary quality gear", with CONFIRM) appears when the selection **includes Legendary gear**.                         | **Historically documented**; accepted by the owner as the working requirement; **not owner-verified** |
| S8  | Smelting is permanent; locked gear is protected from it; the Gear Filter does not remember its settings between visits.                                          | **Historically documented**                                                                           |
| S9  | The storage-full banner appears briefly after One More Round, and its return after the routine means smelting freed nothing (the author's design rule).          | **Historically documented**                                                                           |
| S10 | The reward item is always URU SHARD for any gear.                                                                                                                | **Assumed** (one smelt; the model takes it as a parameter)                                            |
| S11 | The same list view is shown before and after, so listed items after = listed before - selected.                                                                  | **Assumed** (true once; the model needs `same_view`)                                                  |
| S12 | How long the ACQUIRED overlay stays unattended; what a click at the routine's old CONFIRM spot does while it is up; the routine's own flow in the no-popup case. | **Unknown**                                                                                           |
| S13 | Why the RC2 run left the gear in place.                                                                                                                          | **Unknown. Not explained.**                                                                           |

The distinction to keep: S1 to S6 are the owner's own observations; **S7 is the original developer's assertion**, working but unverified by the owner.

## 3. The existing model against the evidence (`scripts/storage_postcondition.py`)

A screen-ordering model: success needs the rewards screen, the storage warning positively absent after launch, a next-match screen, and ordered times. It was reviewed against S1 to S6.

| Finding                                                                                                                                                                         | Action                                                                                                                                  |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| **Defect:** `smelt_confirm_popup` was a required stage. A caller reporting the popup positively absent got `failed: required_screen_absent` for a good smelt, contradicting S1. | Fixed: the popup is an optional stage (`OPTIONAL_STAGES`); its absence is not a failure. Tests added; the other stages remain required. |
| **Overstatement:** the docstring said the rewards screen "proves a smelt executed". The overlay is generic (S6).                                                                | Docstring corrected; the screen is a necessary signal only.                                                                             |
| **Gap:** it represents screens and the warning, but not quantities. It cannot say a smelt reconciled, or that counts or currency disagree.                                      | Added the separate quantitative model below.                                                                                            |
| `input_completed` already carries no weight and the 162-case oracle still passes.                                                                                               | Unchanged.                                                                                                                              |

## 4. The new model (`scripts/smelt_outcome.py`)

Pure (imports only `dataclasses`), unwired, 36 synthetic tests (including 3 for the optional-popup rule of the screen-ordering model). It judges two layers: the **operation** (did a smelt execute and do the numbers agree) and the **overall** result (the operation and the storage-full warning). `attempted`, `sequence_completed` and a bare `reward_overlay_seen` carry no weight, ever. Success requires every cross-check to agree and the warning positively absent with a next-match screen seen.

| Required representation (PM list)   | Operation status                                     | Overall                                         | Pinned by test                                                                                           |
|-------------------------------------|------------------------------------------------------|-------------------------------------------------|----------------------------------------------------------------------------------------------------------|
| Attempted, outcome unknown          | `attempted_outcome_unknown`                          | unverified                                      | attempts and completion never change a verdict                                                           |
| Success supported by reconciliation | `smelted_reconciled`                                 | success (with a confirmed absent warning)       | the owner-confirmed manual numbers; the exhaustive oracle (exactly 1 of 324 combinations)                |
| Inconsistent inventory count        | `inventory_inconsistent`                             | inconsistent                                    | remainder wrong either way; selection larger than the list                                               |
| Inconsistent currency balance       | `currency_inconsistent`                              | inconsistent                                    | balance change or projection differs from the reward                                                     |
| Missing observations                | `smelted_partially_supported` or `rewards_ambiguous` | unverified                                      | removing any required field prevents success; a missing value is never read as agreement or disagreement |
| No eligible equipment               | `no_eligible_equipment`                              | unverified                                      | nothing selected or listed; a zero reward is not a smelt                                                 |
| Ambiguous rewards evidence          | `rewards_ambiguous`                                  | unverified                                      | generic overlay alone; a reward read but not cross-checked; an unexpected item                           |
| A returning storage-full warning    | any                                                  | failed (inconsistent numbers stay inconsistent) | with and without a reconciled smelt; with nothing eligible                                               |
| Contradictory observations          | `contradictory`                                      | inconsistent                                    | a reward that lowered the balance; a reward with nothing selected                                        |
| Corrupt values                      | `invalid_observation`                                | inconsistent                                    | negative, boolean, fractional or text values for every numeric field                                     |

Mutation check: 33 mutations of the two models (each cross-check, each contradiction, the storage states, the weight of attempts, the popup rule) were all caught; two survived at first (an empty list alone, and a zero reward that agrees with a zero projection) and now have tests.

## 5. Verified versus assumed behavior of the models

- **Verified (offline, synthetic):** what the models do with the records they are given: the statuses above, the independence of the model from input, recognition and navigation (the model imports only `dataclasses`; nothing else imports it; no input or recognition vocabulary), and the rule that a generic ACQUIRED title or a completed sequence is never sufficient.
- **Assumed:** that the game facts behind the records hold beyond the one smelt (S10, S11, and that the projection equals the proceeds); that the records can be filled from the screen. **No reader exists** for the reward item or quantity, the projection, the balance or the item counts, and none was built.

## 6. Remaining BUG-004 limitations

- The historical RC2 failure is **not explained** (S13). The models do not change that.
- Nothing is connected to the runtime, the routine or the protective stops. The routine's behavior, including its unconditional CONFIRM click, is unchanged.
- The popup's Legendary condition (S7) is the original developer's account; the owner has not seen the popup.
- Unknown: the overlay's persistence and the effect of the routine's click and SPACE in the no-popup case (S12).
- One manual smelt is the whole evidence base for the quantities.
- Gating production behavior on any of this needs its own approved change, readers for the inputs and a decision on the routine.
