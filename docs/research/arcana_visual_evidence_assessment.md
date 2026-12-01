# Feature #6: offline visual evidence assessment of the owner frames (2026-12-01)

Written on the development machine. The 28 frames come from two manual gameplay recordings and are **private**: they stay outside the repository, and their frames show the owner's account identifier and player name, which are not recorded anywhere in the repository. What is committed is a **labels-only** manifest (`tests/fixtures/arcana_owner_labels/owner_frames_labels.json`) and an offline tool. Starting HEAD `4bbe6ac`. No transaction, controller, runtime, Rune, Chrono or startup code was changed.

## 1. Owner-confirmed mechanics, recorded as stated (not measured)

These are the owner's statements. They are not detector results, and the frames neither prove nor disprove the ones they cannot test.

| Statement                                                                                                                                                                                                                                            | Confirmed on                 |
|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------|
| A standard match offers five Arcana points in total: one at the start and one after each of the four waves before the boss.                                                                                                                          | 2026-12-01 (earlier)         |
| Every card costs one point; unspent points accumulate; each offer set has three cards; offers cannot be skipped, swapped or rerolled.                                                                                                                | 2026-12-01 (earlier)         |
| Several manual selections in one visit or phase are legitimate; duplicates stack; the shop closes automatically when the balance reaches zero.                                                                                                       | 2026-12-01 (earlier)         |
| The HUD counter labeled ACQUIRED counts **equipment and loot drops**. It is unrelated to Arcana.                                                                                                                                                     | 2026-12-01 (this assignment) |
| **[Superseded 2026-12-01: the owner confirmed Match Found, Loading, Hero Selection, Phase 1/5; see M12 of the requirements baseline]** Choosing One More Round always leads through Match Search, Hero Selection, Loading and Phase 1/5 preparation. | 2026-12-01 (this assignment) |
| Acquired Arcana bonuses reset with each new match.                                                                                                                                                                                                   | 2026-12-01 (this assignment) |

**The ACQUIRED counter is removed from the Arcana recognition requirements.** The earlier remark that it was an unexplained possible ownership display is withdrawn; its readings (x0 to x32) and the loot notifications at the lower left of many frames belong to loot, not to the store.

Consequence for match scope: the owner-confirmed route to a new match passes through screens the runtime already labels (`match_found`, `hero_selection`, `map_loading`), so a match boundary can in principle be defined from them. Whether each screen is visible long enough for the half-second sampler, and what a restart in the middle of a match looks like, are not established here.

## 2. How the frames were labeled

One labeler (the assistant) viewed all 28 frames (and, later, the two overview screenshots of section 12) individually and recorded what is visible, using the framework in `scripts/arcana_fixtures.py`: 17 store frames and 13 negatives (11 gameplay frames and the two overview screenshots), of which two store frames are labeled ambiguous. Every label passes the framework's own consistency checks (a test enforces this). Unreadable values are labeled as unreadable (null), never as zero or absent. **There was no second labeler**, so no agreement figure exists, and a labeling error would not have been caught by comparison.

## 3. Labeled evidence

| Frame                   | Screen   | Slot 1        | Slot 2         | Slot 3          | Balance    | Label     | Noted on the frame                                                                                                                                                                                                  |
|-------------------------|----------|---------------|----------------|-----------------|------------|-----------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| a-v01-before-032-5s     | gameplay | -             | -              | -               | -          | negative  | gameplay, points badge (1) beside the store label, phase 1/5                                                                                                                                                        |
| a-v01-offers-033-5s     | store    | Boss Hunter   | Iron Body      | Chain Lightning | 1          | positive  | cursor over card 2 text; dialogue line overlaps the hint text                                                                                                                                                       |
| a-v01-transition-034-5s | store    | Boss Hunter   | Iron Body      | Chain Lightning | 1          | positive  | cursor on card 3, no highlight yet; dialogue line overlaps the hint text                                                                                                                                            |
| a-v01-after-035-5s      | gameplay | -             | -              | -               | -          | negative  | gameplay, no points badge                                                                                                                                                                                           |
| a-v02-before-062-5s     | gameplay | -             | -              | -               | -          | negative  | gameplay, points badge (1), phase 2/5, loot notifications                                                                                                                                                           |
| a-v02-offers-063-5s     | store    | Lethal Strike | Ironclad       | Close Quarters  | 1          | positive  | cursor over card 2 text; loot notifications at the left                                                                                                                                                             |
| a-v02-transition-065-0s | store    | Lethal Strike | Ironclad       | Close Quarters  | 1          | positive  | cursor at the left edge of card 1, no highlight yet                                                                                                                                                                 |
| a-v02-after-066-0s      | gameplay | -             | -              | -               | -          | negative  | gameplay, no points badge                                                                                                                                                                                           |
| a-v03-before-090-5s     | gameplay | -             | -              | -               | -          | negative  | gameplay, points badge (1), phase 3/5                                                                                                                                                                               |
| a-v03-offers-091-5s     | store    | Indomitable   | Iron Body      | Close Quarters  | 1          | positive  | cursor over card 2 text; dialogue line overlaps the hint text; loot notifications                                                                                                                                   |
| a-v03-transition-092-5s | store    | Indomitable   | Iron Body      | Close Quarters  | 1          | positive  | cursor on card 3 text, no highlight yet; dialogue line overlaps the hint text                                                                                                                                       |
| a-v03-after-093-5s      | gameplay | -             | -              | -               | -          | negative  | gameplay, no points badge                                                                                                                                                                                           |
| a-v04-before-122-0s     | gameplay | -             | -              | -               | -          | negative  | gameplay, points badge (1), phase 4/5                                                                                                                                                                               |
| a-v04-offers-123-5s     | store    | First Blood   | Boss Hunter    | Chain Lightning | 1          | positive  | doubled cursor between cards 1 and 2; loot notifications                                                                                                                                                            |
| a-v04-transition-125-0s | store    | First Blood   | unreadable     | unreadable      | unreadable | ambiguous | selection animation: card 1 drawn white with a yellow border (it is the chosen card), cards 2 and 3 dimmed; the balance digit is ghosted mid-change; prices washed out; names of cards 2 and 3 only faintly legible |
| a-v04-after-126-0s      | gameplay | -             | -              | -               | -          | negative  | gameplay, no points badge                                                                                                                                                                                           |
| a-v05-before-150-5s     | gameplay | -             | -              | -               | -          | negative  | gameplay, points badge (1), phase 5/5 (boss next)                                                                                                                                                                   |
| a-v05-offers-153-0s     | store    | Indomitable   | Close Quarters | Chain Lightning | 1          | positive  | cursor over card 3 text; dialogue line overlaps the hint text; loot notifications                                                                                                                                   |
| a-v05-transition-155-5s | store    | Indomitable   | Close Quarters | Chain Lightning | 1          | ambiguous | a yellow flare begins at the upper right corner of card 3 under the cursor (start of a highlight); dialogue line overlaps the hint text                                                                             |
| a-v05-after-156-5s      | gameplay | -             | -              | -               | -          | negative  | gameplay, no points badge                                                                                                                                                                                           |
| b-s023                  | store    | First Blood   | Final Prey     | Ironclad        | 1          | positive  | cursor over card 2 text hides a few characters of its description; no phase panel at the upper left                                                                                                                 |
| b-s027                  | store    | Boss Hunter   | Deep Freeze    | Iron Body       | 0          | positive  | balance 0: every price digit drawn in red; dialogue line overlaps the hint text; cursor over card 2 text                                                                                                            |
| b-s029                  | store    | Boss Hunter   | Deep Freeze    | Iron Body       | 0          | positive  | balance 0: price digits red; same set and order as at 27 s                                                                                                                                                          |
| b-s129                  | store    | Boss Hunter   | Deep Freeze    | Iron Body       | 2          | positive  | same set and slot order as at 27 s; price digits black; cursor over card 2 text; loot notifications                                                                                                                 |
| b-s131                  | store    | Boss Hunter   | Deep Freeze    | Iron Body       | 2          | positive  | doubled cursor overlaps part of the card 1 name; loot notifications                                                                                                                                                 |
| b-s133                  | store    | Swift Evasion | Boss Hunter    | Deep Freeze     | 1          | positive  | next set: two cards carried over, shifted one slot right; dialogue line overlaps the hint text; cursor overlaps part of the card 1 name                                                                             |
| b-s135                  | store    | Swift Evasion | Boss Hunter    | Deep Freeze     | 1          | positive  | same set as at 133 s; cursor between cards 2 and 3                                                                                                                                                                  |
| b-s137                  | gameplay | -             | -              | -               | -          | negative  | gameplay, no points badge, shop closed                                                                                                                                                                              |

### 3.1 What is visible, stated plainly
- **Title:** the words BLESSING SHOP, centered near the top of the panel, in all 17 store frames.
- **Balance:** a line reading REMAINING and a number (0, 1 or 2) below the cards, readable in 16 of the 17 store frames; in the animation frame the digit is ghosted.
- **Card names and prices:** all three card names and the price "1" next to a card icon on every card in 16 of the 17 store frames. In the animation frame only one name is clearly readable.
- **Price color:** the digit is black when the balance is 1 or 2 and red when the balance is 0.
- **Other readable items (not requirements):** a hint line ("Select one of the current three to refresh the next set."), the card descriptions, a star row on each card, and a points badge on the in-world store label.

### 3.2 Interference seen in the 17 store frames
- The mouse cursor (sometimes doubled by motion) is visible in all 17 store frames; it sits over a card description in 11 and overlapped part of a card name in two (131 s and 133 s), where the name stayed readable to the labeler; it never covered a price digit. *(Corrected: an earlier draft said 15, a count taken from the notes' wording.)*
- Dialogue text overlapping the hint line: 8 frames (the hint is unreadable there).
- Loot notifications at the lower left: 9 frames, never over a card. *(Corrected: an earlier draft said 6; a pixel check of the area agrees with the 9 tagged frames.)*
- A frame-rate and ping overlay at the right of every frame, and a darkened, blurred backdrop.
- A selection animation (card drawn white with a yellow border, the other two dimmed, the balance digit ghosted) in one frame; a yellow flare starting on one card in another.
- The phase panel at the upper left is absent in one store frame.

### 3.3 Unreadable is not the same as absent

| Observation                                 | Meaning                                                                                                           |
|---------------------------------------------|-------------------------------------------------------------------------------------------------------------------|
| Hint line covered by dialogue               | Present but unreadable. It is not absent.                                                                         |
| Description partly hidden by the cursor     | Partly unreadable; the name and price beside it are readable.                                                     |
| Balance digit during the animation          | Unreadable (ghosted). It is not zero.                                                                             |
| Prices and owned state during the animation | Unreadable. They are not absent.                                                                                  |
| Owned or duplicate marker on a card         | No marker visible in any frame. That is "none visible", not "not owned": ownership was never known for any frame. |
| Points badge after a purchase               | Absent in every after-frame; the information is genuinely not shown.                                              |
| Phase panel in one frame                    | Absent from that frame only.                                                                                      |

## 4. The three cards with limited examples

Only three cards were seen in exactly one offer set. The identity of each is read from its name and description on the frames, which match the catalog; the sample is too small to say that the artwork is always the same.

| Card          | Frames                                              | Examples (distinct sets) |
|---------------|-----------------------------------------------------|--------------------------|
| Lethal Strike | visit 2 offers and transition                       | 1                        |
| Final Prey    | 23 s only; the cursor hides part of its description | 1                        |
| Swift Evasion | 133 s and 135 s                                     | 1                        |

Every other card appears in at least two distinct sets.

## 5. Offline assessment of the production title marker

The tool `scripts/arcana_title_assessment.py` (offline, reads images only, not imported by the runtime) scores the title region with the **production** `post_shop` template from `profiles/16x9/wave_templates.npz` and reports how the existing classifier labels each frame at its existing setting. The template is built from an earlier reference recording named in the detector's documentation, not from either evidence set; that cannot be proven from the bundle itself. **My earlier title comparison in the reconciliation document used one of these frames as its own reference; it is superseded by this one and was never independent evidence.**

| Result at the production setting (threshold 0.85, the constructor default, reported and not chosen here) | Count           |
|----------------------------------------------------------------------------------------------------------|-----------------|
| Store frames scored 0.999 on the title and labeled `blessing_shop`                                       | 17 of 17        |
| Gameplay frames labeled `blessing_shop`                                                                  | 0 of 11         |
| Title score range, store frames                                                                          | 0.999 to 0.999  |
| Title score range, gameplay frames                                                                       | -0.026 to 0.014 |
| Other markers firing on any frame                                                                        | none            |

The animation frame and the frames with the cursor, dialogue and notifications are included in the 17 and still scored 0.999, because none of them touches the title region.

### 5.1 What this does and does not show
It shows that, on these 28 frames, the production title marker agrees with the labels on every frame and does not fire on gameplay (and, section 12, not on the Arcana overview either). It does **not** show general recognition accuracy and it does not justify any threshold: 28 frames from one machine, one session and one resolution (1920x1080) were assessed, the gameplay frames are all from the same level and camera, the only related interface is the Arcana overview (two correlated screenshots; other shops and menus are absent), and the same labeler produced the labels. It also says nothing about card, price or balance recognition, for which no reader exists.

## 6. Adequacy of the evidence for visual recognition testing

| Use                                                   | Adequate?         | Reason                                                                                                                              |
|-------------------------------------------------------|-------------------|-------------------------------------------------------------------------------------------------------------------------------------|
| Confirming the title position and appearance          | Yes, at 1920x1080 | Consistent in all 17 store frames.                                                                                                  |
| Seeding labeled fixtures and exercising the framework | Yes               | The manifest loads and the framework scores readers against it.                                                                     |
| Showing the layout, readability and the price of 1    | Yes               | Same in every set.                                                                                                                  |
| Testing a card-name reader                            | Partly            | All 11 names appear, but three cards have one example set, and there is one labeler and no variety of background beyond this level. |
| Testing a balance reader                              | Partly            | Values 0, 1 and 2 only; no 3 to 5; one frame with a ghosted digit.                                                                  |
| Testing a price reader                                | Weak              | The price is always 1; a reader could pass without reading.                                                                         |
| Judging occlusion robustness                          | Weak              | The cursor overlapped part of a name in two frames and never covered a price digit; nothing else covered a name or price.           |
| Measuring false positives                             | Barely            | One related interface (the overview: two correlated screenshots; the title crop scored 0.378 on one of them); nothing else.         |
| Judging purchase confirmation                         | No                | One animation frame and one flare frame; timing and reliability unknown.                                                            |
| Other resolutions                                     | No                | None supplied.                                                                                                                      |
| Setting any threshold                                 | No                | Not justified by this collection.                                                                                                   |

## 7. Transaction model: final product requirements and remaining discrepancies

Final requirements (owner-confirmed): five points per standard match; every card costs one; unspent points accumulate; several manual selections per visit or phase are legitimate; ownership bonuses are match-scoped; loot counts are unrelated to Arcana; unresolved transactions stay unresolved; a balance change alone does not establish which card was selected.

The model in `scripts/arcana_transactions.py` and the controller were **not changed**. Remaining discrepancies:

| #   | Discrepancy                                                                                                                                                                                                                                                                                                 | Where                     |
|-----|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------|
| D1  | Defaults of one purchase per visit and one per round (`max_per_visit`, `max_per_opportunity`) and the reasons `visit_limit` and `round_limit`: multiple selections are legitimate and the real bound is the balance.                                                                                        | model, controller         |
| D2  | Capacity is counted in transactions, not points. `check` and `begin` take no balance and do not require the price to be 1; an unresolved click does not debit a point from the usable balance.                                                                                                              | model                     |
| D3  | The round identity (`opportunity`), the unknown-round caveat and the "not evaluable" round limit rest on a one-purchase-per-round rule that no longer holds.                                                                                                                                                | model, controller         |
| D4  | No match scope. The model has no way to start a new match, so unresolved or confirmed records from an earlier match keep blocking (the streak and the not-reviewed hold), and the file has no match field.                                                                                                  | model                     |
| D5  | The owned ledger has no match scope; `export_verified` can carry counts across a match boundary.                                                                                                                                                                                                            | model, `arcana_ledger.py` |
| D6  | No decisive indicator is registered. Candidate observations now exist (the balance falling, a new set, the points badge going away, the selection highlight on the chosen card) but none is validated and none has been chosen; the selected card is whatever slot the bot clicked, not something observed. | model                     |
| D7  | No ceiling per match. A standard match offers five points, so more than five transactions in one match would be an anomaly the model cannot flag.                                                                                                                                                           | model                     |
| D8  | The controller still carries the original BUG-006 defect and the obsolete round and visit limits, and its docstring says "once per round".                                                                                                                                                                  | controller                |
| D9  | Stale statements: `mechanics.earn` ("1 Arcana per round") and `price: null` in the catalog data, and the ledger docstring's "owned-cards panel".                                                                                                                                                            | data, docstrings          |

BUG-006 stays open.

## 8. Is more owner evidence genuinely necessary?
Not for the title marker or the card names at 1920x1080. Only if the project wants to go further:
1. **Other look-alike screens** (any other shop or menu; the Arcana overview is now supplied) to measure false positives. Low risk, but the only way to measure it.
2. **More sightings of Lethal Strike, Final Prey and Swift Evasion**, ideally in different slots. These would arrive for free in further recordings.
3. **A selection captured at finer time spacing** (about a quarter of a second), only if the selected card or a confirmation is to be read from the screen. One frame shows the highlight; its duration and reliability are unknown.
4. **Balance values 3, 4 and 5** (a longer accumulation), only if a balance reader is built.
5. **A second resolution or aspect ratio**, only if the owner plays at one; the post-match detector accepts 1920x1080 only.

## 9. Reproducing the title assessment (offline)
From the repository root, with the private images in a folder of your own: `python -m scripts.arcana_title_assessment tests/fixtures/arcana_owner_labels/owner_frames_labels.json <images_root>`, where `<images_root>` contains `Arcana_Store_Video_Frames` and `Arcana_Additional_Manual_Evidence`. It prints one line per frame and the descriptive summary, and it skips and reports any missing frame.

## 10. Evidence-quality review (2026-12-01)

### 10.1 Internal consistency
- Every label passes the framework's validation, and the frames of one visit agree with each other on cards and balance (a test enforces both).
- The structured tags (cursor, cursor over name or description, dialogue over the hint, loot notices, selection animation) are a fixed vocabulary set by the labeler and are not computed from the notes. Counts: cursor 17, over a description 11, over a name 2, dialogue over the hint 8, loot notices 9.
- Two pixel facts were checked against the labels with `scripts/arcana_label_consistency.py`: the loot-notice area differs strongly from a clean frame in exactly the 9 tagged frames and in none of the other 8, and the first price box is red in exactly the two balance-0 frames. Both agree 17 of 17.
- Name bands: 48 card instances compared (116 same-label pairs, 1,012 different-label pairs). The lowest same-label score was 0.885 and the highest different-label score 0.573, so no card looks mislabeled. This checks the labels against each other; it is not a recognition result and implies no threshold.

### 10.2 Labeling corrections
- The cursor and loot-notice counts in 3.2 were wrong (15 and 6, taken from the wording of the notes) and are now 17 and 9.
- The meaning of `owned: absent` was ambiguous. It now says, in the manifest and here, that **no owned marker is visible**, not that the card is not owned (ownership was unknown in every frame).
- No card identity, balance or price label was changed.

### 10.3 Unreadable versus absent, re-audited
No change. The two ambiguous frames differ: in the visit 4 animation frame the balance, prices, owned state and two card names are unreadable (labeled null); in the visit 5 frame everything is readable and it is "ambiguous" only because the starting flare makes the confirmation indicator unclear.

### 10.4 Single-example cards
Lethal Strike, Final Prey and Swift Evasion each appear in one offer set only, in two near-identical frames at most. The name-band check can only compare each with frames of its own set, so it adds nothing for them. They remain the weakest identities.

### 10.5 Reference material versus validation material

| Item                                                            | Role                         | Independent of the evidence?                                                             |
|-----------------------------------------------------------------|------------------------------|------------------------------------------------------------------------------------------|
| Production `post_shop` template                                 | Reference for the assessment | Yes, per the detector's documentation (an earlier recording); the bundle cannot prove it |
| The earlier title comparison inside the reconciliation document | None                         | No: one evidence frame was its own reference. Superseded.                                |
| The labels                                                      | Ground truth for the frames  | They come from the same frames, by one labeler; they are not a second opinion            |
| The name-band, notice and price-color checks                    | Label consistency            | Self-consistency of the labels, not validation of anything                               |
| Any threshold                                                   | None exists                  | Nothing was tuned on the evidence                                                        |

### 10.6 Correlated frames
The 28 frames are not 28 observations. They form ten clusters of near-duplicate frames (five visits of the first recording and five clusters of the second); the two overview screenshots add an eleventh (one interface at two scroll positions). Nine clusters show the store and carry eight distinct offer sets; the gameplay frames are one level and camera in six clusters. The "17 of 17" in section 5 is therefore at most about nine independent store openings from two recordings, one machine and one session, and the 48 card instances in 10.1 are correlated copies of a few sets. Adjacent frames are not treated as separate encounters anywhere in these documents.

## 12. Supplemental evidence: the two Arcana overview screenshots (2026-12-01)

### 12.1 What they are
Two screenshots of the Hero > Arcana overview, titled COMMON ARCANA, with the tabs GEAR, TRAITS, REALM and ARCANA at the top and eleven cards in a grid of six and five. They were the original reference for the 11-card catalog. They are **private** and not committed (the same account text strip appears at the bottom left); the originals' names carry only a capture date and time and were renamed locally. The owner confirmed that the overview is reachable outside active play, is the only other Arcana-specific interface in the mode, and is distinct from the in-match BLESSING SHOP.

**Original dimensions: 1919x1079 and 1918x1079**, one and two pixels short of 1920x1080 (screenshots, not recording frames). The production classifier refuses any other shape, so the runtime's own step (`normalize`, which resizes a 16:9 frame to 1920x1080 with area interpolation) was applied first, exactly as the runtime does.

### 12.2 Two scroll positions, not two examples
The shots show the same interface about 90 pixels apart: the top 150 rows are nearly identical (mean absolute difference 0.99) and the card area differs (46.09). They count as **one cluster and one interface example**, not two. The second shot appears to be the end of the list (the scroll bar thumb is at the bottom and no further card appears).

### 12.3 Production classification, reported as measured

| Image              | Original size | Title (shop) score | Label at the production setting (0.85) | Markers over 0.85 | Highest other marker |
|--------------------|---------------|--------------------|----------------------------------------|-------------------|----------------------|
| Overview, scroll 1 | 1919x1079     | 0.378              | unknown                                | none              | match_found 0.467    |
| Overview, scroll 2 | 1918x1079     | -0.239             | unknown                                | none              | map_title 0.255      |

Both images are labeled `unknown`, not `blessing_shop`, at the existing production setting, which was not modified. The first image scores 0.378 on the title crop, far above the gameplay frames (at most 0.014) and far below the store frames (0.999) and below 0.85 by 0.47. That is one related interface in one cluster: it shows the title crop is not zero on a neighboring Arcana screen, and says nothing about any other screen or about general accuracy. The crop (890, 200, 1030, 230) falls on the header band and the gap above the cards on this screen.

### 12.4 As a catalog reference
All 11 cards appear exactly once with their names. The effect numbers match the catalog for every card (Lethal Strike 10%; Deep Freeze 3% and 0.5 s; Chain Lightning 20%; Close Quarters 20%; First Blood 30%; Boss Hunter 20%; Final Prey 30% Ultimate charge; Iron Body 15%; Indomitable 5%; Ironclad 5%; Swift Evasion 2%). The catalog's texts are paraphrases of the game's wording. The wording on the overview is the same as in the shop for every card. Every card carries the same one-star row. The header carries three filter icons (red, blue, and a purple star); no card among the 11 belongs to the purple one and its meaning is unknown, which is an open observation only: whether other rarities or categories exist, and whether the shop could offer them, is not established.

### 12.5 Limits
One interface, two correlated screenshots, one machine, one session; the capture is 1 to 2 pixels off the reference size; no other menu or shop; the 0.378 is a single value. The production setting and the runtime were not changed, and no threshold follows.
