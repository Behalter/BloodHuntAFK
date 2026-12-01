# Feature #6: recorded evidence findings (from the original recordings)

Observed visual behavior only. Nothing here implements, proposes or tests automated selection or confirmation logic, and no threshold follows from it. Starting HEAD `379c8d3`. The recordings, frames and review images are private: they were read from the owner's Downloads folder, all derived images were written outside the repository, and nothing from them is committed. **Every time below is container time (the recording's own timestamp).** Observed means seen in the frames; inferred means a conclusion drawn from what was seen, and each is labeled.

## 1. Sources and method

| Recording                        | Length  | Frame size | Nominal rate | Covers                                                                                                           |
|----------------------------------|---------|------------|--------------|------------------------------------------------------------------------------------------------------------------|
| `clip_1,796,146,419,260.mp4` (A) | 200.2 s | 1920x1080  | 59.8 fps     | the start of a match (lobby, MATCH FOUND, loading, hero selection) through five shop visits to the final summary |
| `clip_1,796,147,926,024.mp4` (B) | 256.1 s | 1920x1080  | 59.5 fps     | loading and hero selection through five shop openings to the final summary                                       |

- **Both are variable frame rate.** A frame index divided by the nominal rate is not the time: in B it was off by up to about 0.9 s. My first full-rate pass used seek positions and was off by about 0.3 s; all numbers here come from a sequential decode using the container timestamp of each frame (typical frame spacing 16.7 ms).
- Each shop-open interval was decoded frame by frame. Per frame, the existing production title marker (unchanged) gave open or closed, and simple measures were taken of the median brightness of each card body, yellow pixels, and the change of the name strip. These are reading aids, not detectors, and no threshold was set. Labeled contact sheets of the key moments were then read by eye (card panels, card names at full resolution, the balance line).
- These recordings and the owner's earlier 28 frames are the same footage: the earlier frame times match.

## 2. The shop visits

| Visit | Shop title present (s) | Open for | Selections | Notes                                                                               |
|-------|------------------------|----------|------------|-------------------------------------------------------------------------------------|
| A1    | 32.912 to 35.115       | 2.20 s   | 1          | closed by the selection                                                             |
| A2    | 63.055 to 65.719       | 2.66 s   | 1          | closed by the selection                                                             |
| A3    | 91.100 to 93.112       | 2.01 s   | 1          | closed by the selection                                                             |
| A4    | 122.267 to 125.297     | 3.03 s   | 1          | closed by the selection                                                             |
| A5    | 151.013 to 156.042     | 5.03 s   | 1          | closed by the selection                                                             |
| B1    | 22.828 to 24.761       | 1.93 s   | 1          | closed by the selection                                                             |
| B2    | 26.414 to 32.077       | 5.66 s   | 0          | opened with a balance of zero; closed with no animation                             |
| B3    | 128.480 to 135.942     | 7.46 s   | 2          | the shop stayed open after the first selection                                      |
| B4    | 208.068 to 212.731     | 4.66 s   | 2          | the shop stayed open after the first selection                                      |
| B5    | about 215.4 to 216.914 | 1.5 s    | 0          | short reopening, closed with no animation; the start is at the first frame examined |

Ten selections in all (five in A, five in B).

## 3. The selection animation, frame by frame

T0 is the first frame at which the chosen card's median brightness reaches 245. All ten selections follow the same sequence with almost identical timing.

| Offset from T0              | Observed (read from the contact sheets of B3 at 131.6 s and B1 at 24.2 s, and the measures of all ten)                                                         |
|-----------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| -0.60 to -0.05 s            | The cursor is on the card; the card is slightly lighter than its neighbors; no border.                                                                         |
| one or two frames before T0 | The chosen card's brightness has jumped to 229 to 237 (and, once, 244 in the frame just before T0).                                                            |
| 0.00 s                      | The chosen card is nearly white with a thin yellow border; the others unchanged.                                                                               |
| +0.03 to +0.10 s            | A bright yellow border with lightning-like streaks around the chosen card, at its first white peak (255 for about 0.1 s); the others unchanged.                |
| +0.15 s                     | The other two cards fade (their median brightness falls below 120 at +0.149 to +0.168 s).                                                                      |
| +0.20 to +0.30 s            | The chosen card reaches a second white peak (about 0.2 s after the first) and is drawn as a plain white card; the others are ghosted.                          |
| +0.33 to +0.40 s            | Only a lightning streak where the card was; ghost outlines.                                                                                                    |
| +0.47 to +0.50 s            | All three card areas are dark (all medians at 36 to 38).                                                                                                       |
| +0.52 to +0.54 s            | **If the balance is now zero:** the shop is replaced by gameplay in one frame (the title is lost).                                                             |
| +0.53 to +0.80 s            | **If points remain:** the next three cards fade in as ghosts with white shard patterns (first visible at +0.53, next set back at +0.60, fully drawn by +0.80). |

| Selection | T0 (s)  | Chosen position and card (observed) | Others below 120 | Panel dark | Title lost    | Next set visible   |
|-----------|---------|-------------------------------------|------------------|------------|---------------|--------------------|
| A1        | 34.593  | right, Chain Lightning              | +0.167 s         | +0.485 s   | +0.536 s      | none (shop closed) |
| A2        | 65.218  | left, Lethal Strike                 | +0.166 s         | +0.483 s   | +0.519 s      | none               |
| A3        | 92.612  | right, Close Quarters               | +0.152 s         | +0.484 s   | +0.520 s      | none               |
| A4        | 124.781 | left, First Blood                   | +0.167 s         | +0.483 s   | +0.536 s      | none               |
| A5        | 155.525 | right, Chain Lightning              | +0.168 s         | +0.484 s   | +0.536 s      | none               |
| B1        | 24.244  | left, First Blood                   | +0.167 s         | +0.467 s   | +0.535 s      | none               |
| B3 first  | 131.593 | left, Boss Hunter                   | +0.149 s         | +0.483 s   | (stayed open) | +0.600 s           |
| B3 second | 135.426 | middle, Boss Hunter                 | +0.150 s         | +0.467 s   | +0.535 s      | none               |
| B4 first  | 209.580 | middle, First Blood                 | +0.151 s         | +0.500 s   | (stayed open) | +0.600 s           |
| B4 second | 212.214 | middle, Chain Lightning             | +0.150 s         | +0.466 s   | +0.536 s      | none               |

The chosen position is observed from the brightness series and the highlight; the card name is read from the offer set shown immediately before. In the eight closing selections the shop was replaced by gameplay 0.519 to 0.536 s after T0; in the two that continued, the next set was fully back 0.60 s after T0.

## 4. Hover versus selection

| Measure                                                                                                                                               | Observed                                                                                                                  |
|-------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------|
| Highest brightness of the brightest card over every hover-only frame (1,500 frames in the ten open intervals, before each interval's first selection) | 217                                                                                                                       |
| The same card with and without the cursor (earlier frames, 129 s and 131 s of B)                                                                      | about +21 to +22 gray levels                                                                                              |
| The first frame of a selection (one frame before T0)                                                                                                  | 229 to 237, above every hover value                                                                                       |
| The frame at T0                                                                                                                                       | 245 to 253 and a yellow border                                                                                            |
| Border and effects on neighbors                                                                                                                       | hover: none; selection: a yellow border and lightning on the chosen card, and the other two cards fade from about +0.15 s |

So hover and selection are visibly different at full frame rate: a hover only lightens the card; a selection reaches near white within one to two frames, draws a yellow border, and fades the other cards. At the one-second spacing of the earlier frames a late hover and an early selection could not be told apart by brightness; at full rate the first frame of a selection already exceeds every hover value seen. These are measurements on one machine and ten selections, not a detector.

## 5. Card-name readability during the transitions

Read from the full-resolution name strips of B3 (first selection, Boss Hunter chosen) and the panel sheets of B1:
- **Before and at T0:** all three names clearly readable. The cursor partly overlaps the chosen card's name (it did so in the B3 selection).
- **Chosen card, T0 to +0.20 s:** readable through the border and lightning; at about +0.27 s the card is plain white and its name is gone.
- **The other two cards:** lighten from +0.07 s, are faint but legible at +0.15 to +0.20 s, and are gone by +0.27 s.
- **During +0.33 to +0.50 s:** no names are readable.
- **The next set (B3):** names faintly legible at +0.53 to +0.60 s, readable with white shard patterns over them at +0.67 s, fully clear by +0.80 s.

## 6. Balance, offer-set and shop-closure behavior

- **Balance digit (read in two selections, B3 first: 2 to 1, and B1: 1 to 0):** it does not change at T0. It crossfades about +0.15 to +0.30 s after T0 (ghosted at +0.17 to +0.20 s, clear again by +0.30 to +0.33 s), while the animation is still running and before the cards disappear.
- **Offer-set change, with points left (B3 first, B4 first):** the old set is gone by about +0.47 s and the new set is fully drawn about +0.80 s. In B3 the old set was Boss Hunter, Deep Freeze, Iron Body and Boss Hunter was chosen; the next set was Swift Evasion, Boss Hunter, Deep Freeze, so the chosen card reappeared and the card that left was Iron Body, which was not chosen. In B4 the old set was Deep Freeze, First Blood, Indomitable, First Blood was chosen, and the next set was Deep Freeze, Chain Lightning, Indomitable: only the chosen slot changed. In both continuing selections two of the three cards were kept, but in different arrangements; two cases do not determine how sets are drawn.
- **Shop closure when the balance reaches zero:** gameplay appears in one frame 0.519 to 0.536 s after T0, with no next set shown (eight selections).
- **Opening:** from gameplay to a fully drawn shop in one frame (B1, 22.811 to 22.828 s); the cursor appears a frame later. No fade.
- **Closing with no selection:** also one frame (B2, 32.077 to 32.110 s, a manual close at zero balance); no animation.
- **At zero balance:** the opening frame already shows the price digits in red (B2).

## 7. Corrections to the earlier frame-based findings
- The specific access limitation reported earlier is resolved: the original recordings were supplied and used.
- The earlier statement that the chosen card could not be told from a changed set stands for the set alone, but the chosen card **is** observable in the highlight, and in B3 it was Boss Hunter, which reappeared in the next set. The earlier hedge, that a chosen card can be offered again, was right.
- The earlier timing bounds (the shop closed within about a second of the last open frame) are replaced by the frame-accurate figures above.
- All earlier index-based or seek-based times are superseded by container times.

## 8. Match lifecycle in the two recordings

| Screen (observed)                                                        | A (s)                                   | B (s)                                                |
|--------------------------------------------------------------------------|-----------------------------------------|------------------------------------------------------|
| Lobby with START visible                                                 | 0.31                                    | not in the clip                                      |
| MATCH FOUND overlay on the lobby                                         | about 1.5 to 4.5                        | not in the clip                                      |
| Loading screen (BLOOD-NIGHT NEW YORK, progress indicator rising to 100%) | about 6.0 to 12.2                       | 0.0 to about 3.1 (the end of it)                     |
| Hero selection (countdown from 18 or 19 s, a CONFIRM then CANCEL button) | about 12.7 to 30.6                      | 3.59 to 21.97                                        |
| Hero shown without interface                                             | about 30.9                              | not seen (21.9 still shows CANCEL; gameplay at 22.4) |
| Gameplay, Phase 1/5 preparation (wave countdown, the points badge)       | from 31.5                               | from 22.4                                            |
| First shop opening                                                       | 32.912                                  | 22.828                                               |
| Boss phase, then VICTORY                                                 | boss fight at 176; VICTORY 180.5 to 184 | KO at 236.5; VICTORY 238.2 to 240                    |
| MVP cinematic                                                            | about 184.6 to 192.2                    | about 241.7 to 250                                   |
| Results and progression screens (including the screen of items acquired) | 192.76 to 196.34                        | 250.47 to 253.53                                     |
| Final summary with PREPARE and ONE MORE ROUND buttons                    | 196.84 to the end (199.88+)             | 254.05 to the end (255.58+)                          |

- **Complete in the recordings:** the start of a match from the lobby (A) or from the end of loading (B), through Phase 1/5 preparation and five shop visits, to the final summary, including the boss and victory.
- **Not captured:** Match Search (in A the lobby already shows START and MATCH FOUND follows within about a second); the click on ONE MORE ROUND or any other button (both recordings end on the final summary with the buttons visible); and therefore **any transition from one match to the next**. The gap of about 21 minutes between the end of the first file and the start of the second (from the files' own times) is not recorded.
- **Order observed:** Match Found, then Loading, then Hero Selection, then Phase 1/5 preparation. The owner has since confirmed this order (Loading precedes Hero Selection) and M12 of the requirements baseline is corrected. The recordings show the lobby START route; the One More Round route, the complete transition from a final summary, is not recorded.
- No match identifier was invented. The points badge and the phase counter are visible in the gameplay frames at the start of each match, but no identifier was derived from them.

## 9. Observations that remain uncertain
1. **The click instant.** The cursor does not visibly change at a click. T0 is the first frame at or above 245; the frame before it (229 to 237) may be the first response, and the delay between the click and that frame is not observed.
2. **When the purchase counts.** The balance digit changes about 0.2 s after T0, so the balance read at T0 is still the old one; the exact moment of the purchase cannot be fixed from the picture.
3. **How sets are drawn.** Two continuing transitions kept two of three cards in different arrangements; nothing more can be said from two cases.
4. **Other inputs.** Only mouse selection was recorded; keyboard selection, other shops and other characters were not.
5. **Variation.** Ten selections on one machine and one character agree to within about 0.02 s, which says nothing about slower systems or heavier scenes.
6. **The One More Round route** and Match Search: not recorded in either file.
7. **Balance digit detail** was read in two selections only; the other eight were measured by brightness, not read.

## 10. Older recordings (kept for the record)
Two older local recordings (`clip_<epoch>.mp4`, 2026-11-28, 103.7 s and 90.3 s) were scanned earlier. They contain no shop frame and no complete match-to-match transition. One shows, after a final summary, a black interval, the Chrono Rush event page, the Play lobby, MATCH FOUND and loading up to 99%, with no hero selection and no Phase 1/5 preparation. They remain a different pair of recordings and add nothing to the sections above.
