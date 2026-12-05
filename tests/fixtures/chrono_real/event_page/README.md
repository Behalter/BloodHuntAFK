# Real-pixel Chrono event-page fixtures (BUG-007, offline)

Two small crops per frame (the event title, and the amount/button panel) of real 1920x1080 frames, used by
`tests/test_chrono_event_page_fixtures.py`. `manifest.json` gives each crop's place; the test pastes both onto a black
1920x1080 canvas at that place, shifted 0 to 2 px each way (the nine sub-pixel phases). `a7_event_golden.json` is the
verdict of the unmodified A6/A7 detector for every fixture at every phase.

| Name | Amount | Source |
|---|---|---|
| `ev_x800_live_1`, `ev_x800_live_2` | x800 | the bot's own grab (Phase D stop frame; a `snap`); the two are the same screen |
| `ev_x800_rec` | x800 | screen recording frame |
| `ev_x800_shot` | x800 | owner screenshot (screenshot tool, 1919x1079, not a native grab) |
| `ev_x1300_rec`, `ev_x100_rec` | x1300, x100 | screen recording, session 1 |
| `ev_x0_popup_rec` | x0 | screen recording, after a claim, reward pop-up shown |
| `ev_x0_idle_shot` | x0 | owner screenshot (1919x1079), idle page, CLAIM text dimmed (observation only) |

## Privacy review (2026-12-05)

The crops cover only the event title (x 114..684, y 141..252) and the amount panel (x 120..1011, y 645..885); nothing
at or below y = 1000, so the in-game UID strip at the bottom left is not included. The review sheet was inspected by the
developer for the UID, account name, friends or chat text and hero level: none appears. What they show: the event name,
"CAN CLAIM CHRONO TOKENS" with the amount, the CLAIM and GET XP buttons, one mouse cursor, and in one crop an edge of the
reward pop-up. The owner approved committing the crops (2026-12-05). Full frames, recordings and the review sheet stay in
the private evidence folders. Do not add a fixture without repeating this review. Never add a full frame.
