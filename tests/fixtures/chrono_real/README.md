# Real-pixel Chrono card fixtures (Phase A, offline)

Small crops (about 300 by 220 px) of real 1920x1080 game frames, used by `tests/test_chrono_real_card_fixtures.py`.
Each crop is pasted back onto a black 1920x1080 canvas at its original place (`x0`, `y0` in `manifest.json`), so the
unchanged detector sees the same pixels in its search windows as it did on the full frame. For card fixtures the heading
and message scores of the crop equal those of the full frame (checked by a test).

| Name | Kind | Layout | Source |
|---|---|---|---|
| `live_B_1`..`3` | claimable | B (card at x=627 of 1280) | the bot's own screen grab (`snap`), session 2 layout, manual match |
| `rec_B_1`..`3` | claimable | B | screen recording, session 2 |
| `rec_A_1`, `rec_A_2` | claimable | A (card at x=768 of 1280) | screen recording, session 1 |
| `prog_A_1`, `prog_A_2` | progress only (`GAIN N MORE XP TO CLAIM`) | A | screen recording, session 1 |
| `neg_B_*`, `neg_A_2` | negative (no card) | B, A | live grab or recording: progression, MVP, results after the card, final summary, lobby, event page |

Layout A is the card position before the owner's Battlepass spending (session 1), layout B after it (session 2).

## Privacy review (2026-12-04)

The crop box covers only the Chrono card column (the event logo, the progress line, the claim message) or the same
screen area on other screens. The review sheet was inspected by the developer for: the in-game UID, the account name,
friends or chat text, and the hero level. None appears. What the crops do show: the event progress counts (for example
`637 / 2000`), the reward amount, the claim or `GAIN N MORE XP` text, MVP and lobby art. One crop that showed a
`Lv.` level text was dropped. The owner viewed the review sheet and confirmed the crops before they were committed (2026-12-04). The full frames, the recordings and
the review sheet stay in the private evidence folders, outside Git.

Do not add a fixture without repeating this review. Never add a full frame.
