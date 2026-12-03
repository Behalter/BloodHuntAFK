# Feature #6: review of the additional gaming-PC recordings (offline, 2026-12-02)

Scope: offline evidence collection and documentation only. The recordings stay in `C:\Users\succe\Videos` and are private; nothing was copied into Git, edited or moved, and no frame or clip is committed. Only file names, measured timings and short hashes are recorded here. The four recordings already analysed in detail (`clip_1,796,146,419,260`, `...147,926,024`, `...241,800,162`, `...243,692,344`) are not re-analysed.

## 1. Method and caveats

* Every Blood Hunt clip was read sequentially and sampled at 2 Hz, and the production post-match markers (including the BLESSING SHOP title, threshold 0.85) were scored on each sample. The eight `Screen Recordings` files were rescaled to 1920x1080 for the same scoring, plus one mid-clip frame each for a visual check.
* **Times are frame index divided by the container's nominal frame rate.** The Blood Hunt clips are variable frame rate: in `clip_1,795,706,443,940` a seek by milliseconds lands on a different screen (hero selection) from the frame at the same index time (the shop). All times below are index times; use sequential reads, not seeks.
* A shop shorter than about 0.5 s would not be sampled. The title marker is the only automatic shop test; a shop with the title hidden would not be found.

## 2. Inventory (29 media files; 4 known, 17 reviewed here, 8 screen recordings)

| Group | Files | Finding |
|---|---|---|
| Known and excluded | the four clips named above | Not re-analysed |
| **Shop footage (new to the Arcana record)** | `clip_1,795,706,443,940.mp4` (293.5 s), `clip_1,795,724,137,367.mp4` (123.7 s) | Genuine BLESSING SHOP frames (section 3) |
| Post-match only, no shop | `clip_1,795,641,798,652` (hero selection, then victory), `...877,093,791`, `...882,416,823`, `...892,821,100`, `...932,816,432`, `...933,582,081` | Victory summaries; two show Match Found after a summary (section 4); no shop title in any sample |
| No tracked screen at all | `clip_1,795,764,705,922`, `...765,961,330`, `...766,625,387`, `...804,565,067`, `...804,613,521`, `...804,900,297`, `...804,974,007`, `clip_1,796,092,641,553`, `...092,661,425` | None of the markers (shop, Match Found, hero selection, map title, victory header) appears in 2 Hz sampling; not Arcana footage as far as the markers can say. Not reviewed frame by frame |
| Unrelated footage | the eight `Screen Recordings` files (2026-06-05, -11, -12) | Different dates and sizes (1918x1078 down to 1226x662); mid-clip frames show other Marvel Rivals modes and desktop tools, not Blood Hunt. Maximum shop score 0.51 (below the 0.85 threshold). Excluded |
| Duplicates | `C:\!Transfer\clip_1,796,146,419,260.mp4` and `...147,926,024.mp4` | SHA-256 equal to the originals in Videos |

Resolution and layout: **every Blood Hunt clip is 1920x1080**; no other resolution or shop layout exists in the collection.

## 3. The two clips with shop footage

Short SHA-256 prefixes: `clip_1,795,706,443,940.mp4` `ce9546ad8191f93b`; `clip_1,795,724,137,367.mp4` `8bb6177ffdf6c1c1`.

**`clip_1,795,706,443,940.mp4` (a complete match).** Index-time sequence: Match Found 5 to 7 s, map title 14 to 16 s, hero selection 29 to 40 s, shop visits at about 42 to 45, 99 to 102, 154 to 158, 197 to 201 and 239 to 243 s (five visits, the standard five), victory header 283 to 293 s, final summary 291 to 293 s. The shop is open about 2.5 to 4 s each time.
* The three offered cards show price 1 in every visit; the REMAINING balance reads **1** where legible (visits 1 and 2); in visits 3 to 5 the chat subtitle covers the label and it was **not read**.
* Within each open period the shop picture is static (the change against the first frame stays flat to within about 2 grey levels once open), so no second offer set appears while it is open. The cursor rests on a card in most visits. Whether a card was clicked is **not determined** by this review; each visit ends with the shop leaving the screen, which would be consistent with spending the single point, but that is the earlier hypothesis (M8), not new proof.
* Left-edge tabs ("ALCHEMY AMULET", "ETERNAL EMBER" and similar) are gear loot notices (mechanic M13), not an Arcana display.

**`clip_1,795,724,137,367.mp4`.** Shop at about 7 to 9.5 s (balance 1) and at 85 to 86 s (balance 1, the first point of the next match). Sequence in between: victory header 39 to 52 s, summary 45 to 48 s, Match Found 50 s, map title 55 s, hero selection 60 to 78 s, then the shop at 85 s. This is the same boundary path as the two recent clips (summary, One More Round, Match Found, map title, hero selection, first point), a third and independent recording of it.

## 4. Assessment against the requested categories

| Category | New evidence? |
|---|---|
| Multiple selections in one visit | **No.** Every visit in both clips has balance 1 and one stable offer set |
| Previously unobserved balances | **No.** Only 1 is read; 4 and 5 remain evidenced only by the known clip `...243,692,344` and balance 3 is still unobserved |
| Complete acquisition histories | **Potentially, not yet.** `...706,443,940` is a whole match with all five visits, which is what a complete-history check needs, but the individual selections have not been labelled frame by frame, and the game shows no acquired-Arcana display (M14) |
| Purchased-bonus reset | **No.** No purchased bonus is displayed in any clip |
| Independently observable match boundaries | **Yes, partly.** `...706,443,940` gives one full match start to end (Match Found to final summary) with five visits; `...724,137,367` gives a third summary-to-first-point boundary; `...877,093,791` (summary 68 to 71 s, Match Found 93 s, map title 98 s) and `...882,416,823` (summary 88 s, Match Found 90 s) give two shorter summary-to-Match-Found transitions. These support the documented sequence but do not verify the runtime's match counter, which needs a session log |
| Different resolutions or layouts | **No** |

## 5. Remaining gaps (unchanged by this collection)

A refused or failed selection; purchased-bonus reset and any acquired-Arcana display; balance 3; the runtime match counter against independent boundaries over a session; other resolutions. Per-selection labelling of `...706,443,940` is the one offline task that could still add evidence and is not started.

## 6. Documentation discrepancy found

`scripts/arcana_recognition.py` (module docstring) and an earlier audit state that no recording or screenshot of the open store exists. That was true of the recordings then available; it is now known to be wrong for `...706,443,940` and `...724,137,367`. The two clips are the wave-detection calibration recordings (the BLESSING SHOP marker was cut from the second one), which is why they were not searched for Arcana. The docstring is not edited here (documentation-only scope).