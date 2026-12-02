# BUG-004 manual screenshot collection guide (smelting routine), reduced

For the owner, on the gaming PC. **Revised 2026-12-02** after the existing reference assets were searched for and not found (`docs/research/bug004_reference_asset_recovery.md`): the routine's step screenshots were never committed or shipped, so nothing needs to be looked up first and nothing is "already there". Only the screens that can show whether a smelt happened are kept. The earlier, longer list is replaced; its history is in the commit log.

**Take every screenshot by hand. Do not run the bot and do not use `routine run` or `routine check`.** Nothing here sends input. Send the files privately; they are never committed, and a full-screen shot can show your account name or ID.

> **Update 2026-12-02 (later).** The owner supplied a manual smelt (forge with items selected, the ACQUIRED overlay, the forge after, the Gear Filter) and confirmed that SMELT produced no popup. R4, R2, R3 and the no-popup variant of R1 are therefore **done; do not repeat them**. Assessment: `docs/research/bug004_manual_smelt_evidence.md`. What is still genuinely missing is in the section "Still missing" at the end of this guide.

## How to take them

1. Open the window's Setup tools and choose Snap screenshots (or run `BloodHuntAFK.py snap`). Press **F8** to save one screenshot and **F10** to quit. Files go to `profiles\16x9\shots\` as `shot_<time>.png`. Snap only saves; it sends no input. Keep the game borderless at 1920x1080 and the mouse off any button when you press F8.
2. **Rename** each file as in the first column and note the time you took it.
3. **R1 to R3 need a real smelt** (smelting is permanent). Use a rating that selects only gear you are happy to lose. If you would rather not smelt, take R4 to R6 only and say so.

## The checklist, in the order you will meet the screens

| File name                | What to capture                                                                                                                                                       | You are on it when                                                                                                                                                                  | Take it                        | Why it matters                                                                                         |
|--------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------|--------------------------------------------------------------------------------------------------------|
| R4_forge_selected        | The forge after **SELECT ALL**, with the **SMELT** button                                                                                                             | Every listed item is marked selected and SMELT is available                                                                                                                         | Before you click SMELT         | Shows the routine's selection state (it replaces the missing `06_selected.png`)                        |
| R1_after_smelt_A / B / C | What appears right after **SMELT**. **A:** the popup "Smelt Gear: currently contains Legendary quality gear" with CONFIRM. **B:** a different popup. **C:** no popup. | Take it about 1 s after the SMELT click, before clicking anything. Name it R1_after_smelt_A, _B or _C, and write the popup text if B. The author saw only A; C has never been seen. | Before you click CONFIRM       | Whether the confirmation always appears (the routine's CONFIRM click lands on empty background if not) |
| R2_rewards_acquired      | The **"Acquired" rewards screen** shown after the smelt is confirmed                                                                                                  | A list of items obtained. The routine closes it with SPACE.                                                                                                                         | Before you press SPACE         | The one screen that proves a smelt executed. It was never recorded before.                             |
| R3_forge_after_smelt     | The forge after SPACE closes the rewards                                                                                                                              | You are back on the forge and the smelted items are gone from the list. The routine's next click is the OVERVIEW tab.                                                               | Before you click OVERVIEW      | Whether the list changed after a smelt (replaces `08_forge_smelted.png`)                               |
| R5_forge_filter_empty    | The forge with the filter set to a rating that matches **no** gear (optional)                                                                                         | Open FILTER, put a very low rating (for example 1) in the SHOW RATING ... OR BELOW box, CONFIRM; the list is empty. Put your rating back afterwards.                                | After CONFIRM. No smelt needed | What "nothing eligible" looks like, which differs from a failed smelt                                  |
| R6_warning_banner        | The storage-full warning banner (optional)                                                                                                                            | The banner near the top of the screen reading that a player on your team has exceeded the Gear limit, if it appears again after you start a match                                   | Only if it happens             | Whether the warning returns after a smelt                                                              |

The order above is the order to take them in: R4, then R1, R2, R3 (one smelt), then R5, and R6 only if it occurs.

## How to tell similar screens apart

- **R4 versus R3:** both are the forge. In R4 the items are marked selected and SMELT is available; in R3 the smelted items are gone.
- **R1 versus R2:** R1 is a popup (or nothing) right after SMELT; R2 is the full rewards list that follows the confirmation.
- **R5 versus R4:** R5 shows an empty list; R4 shows a list with everything selected.

## What to send

The renamed PNG files, the time of each, and for R1 which variant it was (and the popup text if B). Do not crop, edit or post them anywhere public. The console text of the run where the gear stayed is welcome if you still have it, but not required.

## Still missing (reduced again, 2026-12-02) -- WITHDRAWN

> **No further smelting or screenshot collection is requested (PM, 2026-12-02).** The three optional items below are withdrawn and kept only as a record of what remains unknown; the owner does not need to do any of them.

All optional and for later; none blocks the current assessment. Each is one manual observation with snap (F8), taken only if you are willing.

| File name              | What to capture                                                                                                                                                         | Why it matters                                                                                              |
|------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|
| M1_popup_legendary     | The popup that appears after SMELT **if the selection includes Legendary gear** (the "currently contains Legendary quality gear" popup), before clicking CONFIRM        | Only the original author's description exists; shows what the routine's step 9 is meant to meet              |
| M2_acquired_persists   | A smelt where, after the ACQUIRED overlay appears, you take one screenshot at about 1 s, 3 s and 7 s **without pressing anything**                                      | Whether the overlay stays until SPACE, which the routine's timing (3 s, then a click, 4 s, then SPACE) depends on |
| M3_filtered_selection  | The forge after you set the same rating the bot uses in the Gear Filter and press SELECT ALL, with the selected count visible, before SMELT                             | The state the routine actually produces (this manual smelt used no known rating filter)                      |

Do not capture the account identifier on purpose; it appears at the bottom left of full-screen shots, so send them privately.
