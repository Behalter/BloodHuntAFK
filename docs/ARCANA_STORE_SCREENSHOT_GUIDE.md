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
