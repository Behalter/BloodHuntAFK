# BUG-004: manual smelt evidence assessment

Written 2026-12-02 on the development machine, starting HEAD `9dfcca25cd15cef6cfdd69002c6e9bc5a892cb9d`. Offline visual assessment and documentation only. No change to the smelting routine, automated input, recognition or any candidate. The screenshots are private: they show the account identifier at the bottom left, which is **not recorded anywhere**, and none of them is committed. They were read from an isolated copy; the originals are untouched.

Labels used: **observed** (visible in a screenshot), **owner-confirmed** (the owner's statement, not visible in the screenshots), **inference** (reasoned from the above, not shown), **unknown**. The reproducible arithmetic and the production-classifier check are in `docs/research/bug004_smelt_evidence_check.py`.

## 1. What was supplied

Four screenshots (1919 x 1079) of one successful **manual** smelt on the gaming PC, 08:59 to 09:00 local on 2026-12-02, in the order the owner described. The owner states that **clicking SMELT did not produce a confirmation popup** (owner-confirmed).

| # | Screen                                | Observed                                                                                                                                                                                                                                                                                                                                               |
|---|---------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1 | Forge (SCRAP tab) with items selected | Filter control and a LOCKED/UNLOCKED dropdown above a gear list of Lv.24 items; **SELECTED: 765/871**; the button reads DESELECT ALL; the centre shows an arrow marked SMELT, a shard icon with **325920** under it and a flame icon with **0** under it; the yellow SMELT button is active. Top right: **168169280** and a second currency of 743423. |
| 2 | ACQUIRED overlay                      | A full-width banner titled ACQUIRED with one item, **URU SHARD, 325920**, and a bar reading SPACE CONTINUE. The forge is visible blurred behind it. There is no other popup or dialog.                                                                                                                                                                 |
| 3 | Forge after the smelt                 | **SELECTED: 0/106**; the button reads SELECT ALL; the list now holds Lv.60 items each with a lock mark; the centre shows **0** and **0**; the SMELT button is dimmed. Top right: **168495200** and the second currency still 743423.                                                                                                                   |
| 4 | Gear Filter dialog                    | Rarity check boxes NORMAL, ADVANCED, RARE, EPIC and LEGENDARY, all unticked; FILTER 60 OR BELOW; SHOW RATING 11250 OR BELOW with its number box; hero check boxes, all unticked; CONFIRM and RESTORE DEFAULTS.                                                                                                                                         |

## 2. Reconciliation (exact)

| Quantity                                                | Value                   | Check                                                               |
|---------------------------------------------------------|-------------------------|---------------------------------------------------------------------|
| Balance before (screenshot 1)                           | 168,169,280             | observed                                                            |
| Projected proceeds (screenshot 1, under the shard icon) | 325,920                 | observed                                                            |
| Acquired (screenshot 2)                                 | 325,920                 | observed; equals the projection                                     |
| Balance after (screenshot 3)                            | 168,495,200             | observed; 168,169,280 + 325,920 = 168,495,200 exactly               |
| Second currency before and after                        | 743,423 and 743,423     | observed; unchanged (the flame figure stayed 0)                     |
| Items before and after                                  | 871 total, 765 selected | observed; 871 - 765 = 106, which is the total shown after the smelt |

All quantities reconcile exactly. The item arithmetic says the 765 selected items left the list and the 106 unselected ones remain; it does not say which items were which.

## 3. The no-confirmation case

- **Owner-confirmed, not photographed.** The four screenshots go from the forge (1) to the ACQUIRED overlay (2); no screenshot was taken between the SMELT click and the overlay, so the absence of a popup rests on the owner's statement.
- It is **one manual smelt**. It does not say how often the popup appears, and it does not say what the routine's own timing produces.

## 4. Comparison with the original developer's documented Legendary case

The original author's notes (`CLAUDE.md`, the storage-full routine section) record:

| Original record                                                                                                                              | Reading against the new evidence                                                                                                                                           |
|----------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| The first version ticked NORMAL, ADVANCED, RARE and EPIC (never LEGENDARY) and "works" (2026-11-21); it had no popup step                    | Consistent with a smelt of non-Legendary gear needing no confirmation.                                                                                                     |
| The same day the author switched to the rating filter "to smelt bad Legendary gear too; that brings up the Legendary warning popup (step 9)" | The popup is, by the author's account, **caused by Legendary gear in the selection**, not by SMELT itself.                                                                 |
| "Its CONFIRM spot is empty background when the popup doesn't show. Not yet seen without the popup."                                          | The no-popup case has now been seen (owner-confirmed). The "empty background" part is **not supported**: with no popup the ACQUIRED overlay covers the screen (section 6). |
| The popup reads "Smelt Gear: currently contains Legendary quality gear" with a CONFIRM button                                                | Not seen in these screenshots; it remains documented only by the author.                                                                                                   |

**Update (2026-12-02, later): the owner confirms that no Legendary gear was included in this smelt.** So the no-popup result is owner-verified for a selection without Legendary gear. The colour reading of the screenshots that this section used to rest on is no longer needed. The Legendary popup itself remains **historically documented** by the original developer; the owner does not independently recall it and accepts it as the working requirement. See `docs/research/bug004_smelt_mechanics_baseline.md`.

## 5. What was not shown to be the same as the routine

- The Gear Filter dialog in screenshot 4 is at its defaults, and the author's notes say the filter does not remember settings between visits, so the screenshots do not show whether a rating filter was used for this smelt.
- The owner clicked by hand at human speed; nothing here reflects the routine's waits (3 s after SMELT, 4 s after the confirm click, SPACE 0.5 s later).

## 6. The ACQUIRED overlay: generic, not smelt-specific

- **What it is:** a generic reward overlay: a banner titled ACQUIRED, an item with its quantity, and SPACE CONTINUE. Taken alone it identifies no cause. The project's own post-match progression screen also carries an "acquired" marker (the marker box is at 1090, 270 to 1310, 305; the smelt overlay's title sits at roughly x 865 to 1060, y 365 to 415, a different place).
- **What the production classifier does with it (read-only check):** all four frames are labelled `unknown`; no marker passes (highest score 0.277, threshold 0.85); the post-match `acquired` marker scores 0.004 on the overlay and -0.001 on the forge frames; the wave detector reads phase `unknown`. So the project's recognition neither recognizes smelt screens nor mistakes this overlay for a post-match screen. One frame each; this is not a false-positive rate.
- **What is smelt-specific:** the combination, not the title: the forge visible behind it, the item URU SHARD with a quantity **equal to the projected proceeds shown on the forge before the click**, a balance that rises by exactly that amount, and a selection count that falls to the unselected remainder. Any one of these alone (especially the word ACQUIRED) is not smelt evidence.
- **Not shown:** whether the overlay stays until SPACE is pressed, how long it lasts unattended, and what a mouse click at the routine's CONFIRM spot does while it is up.

## 7. Click spots against the current interface (visual, approximate)

By eye on the screenshots (1919 x 1079, scale 0.9995), these routine click spots fall inside the visible control: FORGE tab (571, 38), OVERVIEW tab (350, 38), FILTER (197, 172), SMELT (1305, 864), SELECT ALL (231, 922), Gear Filter CONFIRM (794, 882) and the SHOW RATING number box (1177, 537). Not testable here: PREPARE, the smelt-confirm spot (794, 829), PLAY NOW and START. This is a geometry reading, not a recognition result.

## 8. Historical assumptions

| Assumption                                                                                                                                  | Status                                                                                                                                                    |
|---------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------|
| A confirmation popup appears whenever SMELT is clicked (the routine's unconditional step 9; the framing of earlier requests and checklists) | **Disproved as an unconditional rule** by the owner-confirmed no-popup smelt. The author's own notes already tie it to Legendary gear.                    |
| "The no-popup case has not been seen" (author's note)                                                                                       | **Superseded**: seen once (owner-confirmed).                                                                                                              |
| The CONFIRM click lands on empty background when there is no popup                                                                          | **Not supported.** Without a popup the ACQUIRED overlay is on screen when the click would land; its effect is unknown.                                    |
| A rewards (ACQUIRED) screen follows a successful smelt                                                                                      | **Observed** in this manual smelt.                                                                                                                        |
| The step-10 rewards screenshot exists (`07_acquired.png`)                                                                                   | Already disproved (it was never created); a real ACQUIRED screenshot now exists privately.                                                                |
| Success needs the rewards screen and next-match evidence (the unwired verdict model)                                                        | **Unchanged.** The new evidence adds possible independent signals (the projected proceeds, the balance change, the selection count); none is implemented. |
| The routine's click spots still match the interface                                                                                         | **Partly supported** (section 7).                                                                                                                         |
| Why the RC2 run left the gear in place                                                                                                      | **Not explained.** Nothing here concerns that run.                                                                                                        |

## 9. Remaining uncertainties

1. ~~Whether the selection contained Legendary gear.~~ Answered: it did not (owner-confirmed). Whether the popup appears for Legendary gear is historically documented only.
2. How often the popup appears in the routine's own runs, and what it looks like (only the author's description exists).
3. What the routine's timing produces in the no-popup case: how long the ACQUIRED overlay persists, and what the routine's CONFIRM-spot click and later SPACE do.
4. Whether a rating filter was used for this smelt.
5. What happened in the RC2 run during the 27.7 s of the routine, which was not sampled. **The historical RC2 failure is not explained.**

## 10. BUG-004 disposition

**Open.** Established: a manual smelt of this kind completes without a confirmation popup, shows an ACQUIRED overlay with the shards, and reconciles exactly in currency and item count. Not established: the cause of the RC2 outcome, the popup's conditions beyond the author's account, and the routine's behavior in the no-popup case. Nothing in the routine, the recognition or any candidate was changed.
