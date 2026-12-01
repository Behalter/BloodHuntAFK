# Feature #6: recorded evidence findings and access limits (2026-12-01)

Observed visual behavior only. Nothing here implements, proposes or tests automated selection or confirmation logic, and no threshold follows from it. Starting HEAD `03da7bf`. All images and recordings are private and stay outside the repository.

## 1. Access limitation (specific)

**The two original manual store recordings are not on this machine.** Searching the owner's Downloads, Videos, Desktop, Documents and OneDrive folders found no video from 2026-12-01. What exists locally from them is the 28 extracted frames (two archives, exactly as supplied) and the two overview screenshots. The frames were taken 1 to 2.5 s apart, so **finer temporal spacing cannot be analyzed here**. If finer spacing is wanted, the specific need is the original recording files from whoever holds them (the PM extracted the frames); no new gameplay is requested.

Two older recordings do exist locally (named `clip_<epoch>.mp4`, dated 2026-11-28, in Downloads). They are a different pair of recordings: 1920x1080 at about 58 frames per second, 103.7 s and 90.3 s long, and neither contains a store frame. They are used only in section 5.

## 2. The selection highlight, from the 28 frames (1 to 2.5 s spacing)

| Observation                                                                                                                                                                                                                                             | Frames                                                                   |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|
| Fully developed highlight: the chosen card drawn white with a yellow border, the other two cards dimmed, the balance digit ghosted mid-change. The identity of the chosen card is readable: its name is partly legible through the white (First Blood). | visit 4, 125.0 s                                                         |
| Highlight just beginning: a yellow flare at the upper right corner of the card under the cursor; names, prices and balance still readable.                                                                                                              | visit 5, 155.5 s                                                         |
| Cursor on a card with only the ordinary hover brightening (no yellow border, no dimming of the other cards).                                                                                                                                            | visit 1, 34.5 s; visit 2, 65.0 s; visit 3, 92.5 s and every offers frame |
| Shop already closed (gameplay) 1.0 s after the last open frame, at all five visits (the visit 1 and 5 frames above, and the visit 4 frame).                                                                                                             | visits 1 to 5                                                            |

What the numbers allow, and no more:
- **Appearance and disappearance:** the highlight is present in the 125.0 s frame, has only begun in the 155.5 s frame, and is absent from every frame in which the shop is open without a click. By 1.0 s after the 155.5 s frame the shop is closed. So the highlight, the animation and the closing together fit inside about one second at visit 5; its own duration cannot be measured at this spacing.
- **Hover versus selection:** the card under the cursor is brighter than its neighbors in all 16 frames where the cursor sits on a card (median brightness of the card body 8 to 45 gray levels above the mean of the other cards, mean 24). The same two cards measured with and without the cursor on them (129 s and 131 s) differ by about 21 to 22 levels. The selected card in the 125.0 s frame is at 255 against 81 for the other two. The beginning of a selection (155.5 s) is the brightest hover-like value seen, 45 above the others, against a previous maximum of 37, so brightness alone does not separate a late hover from an early selection; the yellow flare does. These are measurements from a small sample, not a detector.
- **Whether the chosen identity is readable during the animation:** in the one fully developed frame, yes for the chosen card (partly) and only faintly for the two dimmed ones; in the early frame, all three.
- **Balance and set transitions:** the REMAINING digit is ghosted in the 125.0 s frame (mid-change). With points left, one set was replaced by the next between 131 s and 133 s (two cards carried over, shifted one slot to the right, one new card on the left); with none left the shop was closed 1.0 s after the last open frame at all five visits. Which card was taken in a visit cannot be told from a changed set alone.

## 3. Temporal limitations of what is available
The frames are 1 to 2.5 s apart. They bracket a selection but never show its start, so the click instant, the exact order of the highlight, the balance change and the closing, and the duration of any of them, are not observed. The highlight is a single transient seen in two frames. The recordings themselves contain every frame (about 58 per second in the older pair), which is what finer analysis would need.

## 4. What this does not establish
Nothing here shows that the highlight, the balance or the closing is a reliable purchase confirmation, or that a purchase succeeded; it does not choose a signal, and the transaction model still registers none.

## 5. Match lifecycle, from the older local recordings only
The two original store recordings are unavailable, so their lifecycle cannot be documented. The two older recordings were scanned with the production post-match classifier at one sample per second (labels only) and six frames of the first were viewed. Missing screens are not inferred.

| Clip (length)   | Labeled screens in order (label, start to end in s)                                                                                   | Seen by viewing, but not labeled by the classifier                                                                                                                                                                                                                            |
|-----------------|---------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| First (103.7 s) | victory_banner 44-45; mvp 48-56; results 57; progression 58-60; results 61-67; final_summary 68-71; match_found 93; map_loading 98-99 | a black screen (74 s); the Chrono Rush event page with a system line saying the team is queuing (82 s); the Play lobby with START and the Nightmare 1 difficulty (90 s); the MATCH FOUND overlay on the lobby (94.5 s); two loading screens, at 3% (96.5 s) and 99% (100.5 s) |
| Second (90.3 s) | victory_banner 68-69; mvp 71-80; progression 81; results 82-87; final_summary 88; match_found 90 (the end of the clip)                | not viewed                                                                                                                                                                                                                                                                    |

- **Visible in the first clip:** the post-match family through the final summary, a black interval, an event page, the lobby, MATCH FOUND and loading up to 99%.
- **Not visible in either clip:** Hero Selection (no `hero_selection` label, and none seen in the frames viewed), and the Phase 1/5 preparation (the first clip ends while loading; the second ends at MATCH FOUND).
- **Classifier gaps:** the loading screens at 96.5 s and 100.5 s are visibly loading screens but were labeled `unknown`; the labels are intermittent at one sample per second.
- **Route:** the first clip shows the summary, then an event page and the lobby, then MATCH FOUND. Whether One More Round was clicked is not visible, so this does not confirm or contradict the owner's statement that One More Round always leads through Match Search, Hero Selection, Loading and Phase 1/5.
- No match identifier was invented, and no complete match-to-match transition is present in either clip.
