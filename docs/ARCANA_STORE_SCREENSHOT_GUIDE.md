# Arcana Store: screenshot collection guide for the owner

The bot's developers cannot build or test the store readers without real frames of the store. This guide says what to capture. You play and capture the screenshots yourself with the tools you already use (for example the Windows Snipping Tool or the in-game screenshot key). **Nothing here needs any development tool to start or control the game, and nothing should be done by the bot.**

## Before you start
- Capture the **whole game window** at your normal resolution and say what it is (for example 1920x1080, windowed or full screen). Do not resize or edit the image.
- The screenshots show your UID and name. **Do not commit or post them.** Save them in `tests/fixtures/arcana_private/` on your machine (the folder is git-ignored) or send them privately as the PM directs.
- For each screenshot, write one short note of what you can see: the three card names, each price, your balance, and whether anything looks owned, hidden or covered. Write "can't read" rather than guessing. Do not fill in a number you are unsure of.

## Required screenshots

| #   | What to capture                                                                                                                                               | Why it is needed                                                  |
|-----|---------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------|
| R1  | The store the moment it opens, showing all three offers, three different times (three different sets of offers)                                               | Layout, slot positions, name and price rendering, balance display |
| R2  | A set of offers that includes a card you already own                                                                                                          | Whether and how the store marks an owned card                     |
| R3  | A set of offers with a repeated card (the same card twice), if it happens                                                                                     | Repeats in one selection                                          |
| R4  | One purchase you make yourself, as a sequence: just before you click, immediately after, about 1 second later, about 3 seconds later                          | The purchase confirmation and what changes on screen              |
| R5  | The store when your balance is lower than at least one price                                                                                                  | How an unaffordable offer looks                                   |
| R6  | The screen just before the store opens and just after it closes                                                                                               | Transitions and the closed state                                  |
| R7  | Screens that look similar but are **not** the Arcana store: the Arcana overview page (Hero > Arcana), any other shop, the preparation screen, a combat screen | Negative examples                                                 |

## Optional screenshots

| #   | What to capture                                                     | Why it helps                                     |
|-----|---------------------------------------------------------------------|--------------------------------------------------|
| O1  | A card that is not one of the 11 you reported, if you ever see one  | The catalog may be incomplete                    |
| O2  | The store partly covered by a popup, an animation or a notification | Obstructed-screen examples                       |
| O3  | The store at a second resolution or window size, if you use one     | Whether readers must handle more than one layout |
| O4  | The store with a balance of zero                                    | The empty-balance display                        |
| O5  | The screen that shows what you currently own, if the game has one   | A possible source for verified owned counts      |

## Please also tell us (in words, no screenshot needed)
- Does a card always cost something? Is the price ever zero or hidden?
- What do you see right after buying: does the offer disappear, change, or does the store close?
- Does a defeat, a surrender or a skipped round still earn the Arcana?

## What cannot be settled from screenshots alone
- Whether one Arcana is earned in every round (that needs a count across rounds you play).
- How long the game takes to show a purchase result (the 3-second timeout used offline is a placeholder).
- Any recognition threshold. Thresholds will be derived from your frames in a later step; none exists today.

Once frames arrive they are labeled with the fixture format in `scripts/arcana_fixtures.py` (positive, negative and ambiguous examples). Nothing is purchased, clicked or pressed by the bot during any of this.

# Calibration readiness handoff (what the developers have, what is missing, and how your evidence maps to it)

This section reuses the guide above; it is not a second guide. Feature #6 implementation is stopped until your evidence arrives.

## What exists today
- A reader that notices a "BLESSING SHOP" title. It is **not** shown to be the Arcana store.
- The 11-card catalog, the ranking, an owned-card ledger and a purchase controller that only plans (a dry run). None of them reads the screen.
- A framework for labeling your screenshots and scoring any future reader (no thresholds in it).
- An offline transaction-accounting model (BUG-006 correction). It is not connected to anything.

## What is not built
Readers for the currency, the three offers (card and price), any owned marking and the purchase confirmation. No recognition threshold exists, and none will be set before your frames are in.

## Which screenshot answers which uncertainty

| Uncertainty                                            | Screenshots that address it                                     |
|--------------------------------------------------------|-----------------------------------------------------------------|
| Is the "BLESSING SHOP" title the Arcana store?         | R1 (the whole open store), R7 (other shops and similar screens) |
| Where the three offers, names, prices and balance sit  | R1                                                              |
| How a card name and price render, and the digits' font | R1 (three different sets)                                       |
| Whether and how an owned card is marked                | R2                                                              |
| Repeated cards in one set                              | R3                                                              |
| What the screen does when a purchase happens           | R4 (before, immediately after, about 1 s, about 3 s)            |
| How an unaffordable offer looks                        | R5                                                              |
| The screens around opening and closing                 | R6                                                              |
| False positives (look-alike screens)                   | R7                                                              |
| A card outside the 11                                  | O1                                                              |
| Covered or partly hidden store                         | O2                                                              |
| A second resolution                                    | O3                                                              |
| The empty-balance display                              | O4                                                              |
| A possible source of verified owned counts             | O5                                                              |

## Questions only you can answer by observation (not by screenshot)
- Is the price ever zero or hidden?
- Right after buying, does the offer disappear or change, or does the store close?
- Does a defeat, a surrender or a skipped round still earn the Arcana?
- Over a run of rounds you count yourself, how many Arcana did you earn, and in how many rounds?
- Roughly how long after the click does the result appear?
- Is there anything on screen that identifies the round (a round or wave counter)?
- Can the store be opened more than once in the same round?

## How to provide the evidence privately
1. Save the screenshots **unedited** on your own machine in `tests/fixtures/arcana_private/` (git-ignored; nothing there can be committed). If you have no copy of the repository, keep them in a private folder of your own.
2. Beside each image write a short note: the three card names, each price, the balance, and anything covered, hidden or unreadable (write "can't read", not a guess). Give the resolution and whether the game was windowed or full screen.
3. Your screenshots show your UID and name. Do not post them in an issue, a pull request or a chat that others can read. Send them only through the private channel the PM names. If you are unsure, send nothing and ask.
4. Write your answers to the questions above in plain words, with the number of rounds you based any count on.

## What stays blocked even after the first screenshots arrive
- **The purchase confirmation signal** if no purchase sequence (R4) was captured, or if it shows nothing beyond the balance. A balance change alone is never enough.
- **The acknowledgement delay**, because screenshots carry no timing unless you also note the times.
- **The round identity** and the **one-Arcana-per-round rule**. Screenshots cannot establish them; they need your counted observations or a visible round marker.
- **Any recognition threshold.** Thresholds need enough varied frames, including the false positives and covered cases, and a separate PM-approved calibration step.
- **Using the store readers on the gaming PC** (the `ui_verified` gate) needs its own supervised run and approval.
- **BUG-006 in the live controller**: the corrected model stays disconnected until a separate approval, and the unknown-round disposition (7.2 of `docs/research/arcana_transaction_safety.md`) needs a code change first.

# Evidence coverage after the first owner recordings (2026-12-01)

The owner's two manual recordings (28 frames) answered most of this guide. Full analysis: `docs/research/arcana_requirements_reconciliation.md`, section 6. Do not send new screenshots for anything marked Satisfied.

| #   | Status         | Note                                                                                                                        |
|-----|----------------|-----------------------------------------------------------------------------------------------------------------------------|
| R1  | Satisfied      | Eight offer sets seen.                                                                                                      |
| R2  | Not applicable | An ownership marker is not required.                                                                                        |
| R3  | Optional       | No repeated card in one set seen.                                                                                           |
| R4  | Partly         | Both purchase cases bracketed at 1 to 2 s; one frame catches the selection highlight; the click instant is not captured.    |
| R5  | Satisfied      | REMAINING 0 with red prices.                                                                                                |
| R6  | Partly         | Closed state before and after shown; the opening itself is not.                                                             |
| R7  | Partly         | Gameplay negatives and the Arcana overview (two scroll positions of one interface) supplied; other shops and menus are not. |
| O1  | Optional       | No card outside the 11 seen.                                                                                                |
| O2  | Satisfied      | Dialogue, cursor and loot notifications over the shop.                                                                      |
| O3  | Optional       | Only if you play at a resolution other than 1920x1080.                                                                      |
| O4  | Satisfied      | Zero balance seen.                                                                                                          |
| O5  | Optional       | Not required.                                                                                                               |

## Only two things are still worth sending or telling us
1. **[Superseded 2026-12-01: the owner confirmed Match Found, Loading, Hero Selection, Phase 1/5; see M12 of the requirements baseline]** **Nothing further in words for the counter:** the ACQUIRED counter counts equipment and loot and is unrelated to Arcana (confirmed by the owner). The match-boundary question is partly answered: a new match always follows One More Round through Match Search, Hero Selection, Loading and Phase 1/5 preparation.
2. **Optional frames:** the Arcana overview page and any other shop or menu that might look similar (to measure false positives), and, only if you want a purchase confirmation decided from the screen, one purchase captured with frames about a quarter of a second apart.

## Updated after the labeling and the production-template comparison (2026-12-01)
All 28 frames are labeled (`tests/fixtures/arcana_owner_labels/`), and the production title marker was compared with them offline (17 of 17 store frames recognized, 0 of 11 gameplay frames, descriptive only). Details and limits: `docs/research/arcana_visual_evidence_assessment.md`. Nothing is blocked on you for the title marker or the card names. Optional frames still worth having: look-alike screens, more sightings of Lethal Strike, Final Prey and Swift Evasion, and a selection at finer time spacing.

The two Arcana overview screenshots were added as negatives (0 of 2 labeled as the shop; title scores 0.378 and -0.239 at the production setting). They are two scroll positions of one interface, not two examples. Details: `docs/research/arcana_visual_evidence_assessment.md`, section 12.
