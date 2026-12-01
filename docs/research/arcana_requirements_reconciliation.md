# Feature #6: owner evidence review and requirements reconciliation (2026-12-01)

> **Authoritative requirements: `docs/research/arcana_requirements_baseline.md`.** This document is the review that led to it; where they differ, the baseline governs.

Written on the development machine from two owner-supplied sets of frames taken from manual gameplay recordings. The images and recordings are **private**: they were read from the owner's Downloads folder, extracted to a temporary folder outside the repository, and are not committed. Their frames show the owner's account identifier and player name; neither appears here. Starting HEAD `c627a6c`. No source, test, data or runtime file was changed by this review; this is documentation and offline analysis only.

## 1. The evidence

| Set                                     | Contents                                                                                                               | How it was inspected                                                               |
|-----------------------------------------|------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------|
| `Arcana_Store_Video_Frames.zip`         | 20 frames of 1920x1080, five store visits, four frames each (before, offers, transition, after), at 1 to 2.5 s spacing | 15 of the 20 viewed individually; all 20 compared by the title-region check in 3.3 |
| `Arcana_Additional_Manual_Evidence.zip` | 8 frames of 1920x1080 (23, 27, 29, 129, 131, 133, 135, 137 s of the second recording)                                  | all 8 viewed individually                                                          |

The five frames of the first set that were not viewed one by one (visit 2 before and transition, visit 3 before and transition, visit 4 transition) were checked only by file name and by the title-region comparison. Nothing below depends on them.

## 2. Owner-confirmed mechanics versus independent observations

The first column is what the owner has stated. The second is what the frames show or do not show. They are kept apart on purpose: a stated rule that the frames neither support nor contradict is still a stated rule, not an observation.

| Topic                                     | Owner-confirmed                                                       | Independently observed in the frames                                                                                                                                                                                             |
|-------------------------------------------|-----------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Interface name                            | The interface is titled BLESSING SHOP.                                | Confirmed: the title "BLESSING SHOP" is at the same place in all 17 shop frames. The in-world button reads "ARCANA STORE" with a "G" key label, so the two names belong to the same feature.                                     |
| Starting points                           | A match starts with 1 point.                                          | Consistent: visit 1 (phase 1/5) shows REMAINING 1.                                                                                                                                                                               |
| Points per wave                           | +1 after each of the four waves before the boss, none after the boss. | Consistent with phases 1/5 to 5/5: each of the five visits shows REMAINING 1 after the previous point was spent. The boss-kill rule is not testable from these frames.                                                           |
| Cost                                      | Every card costs exactly 1.                                           | Consistent: the price reads "1" on all 24 offer cards in the 8 distinct offer sets viewed.                                                                                                                                       |
| Three offers, no skip, swap or reroll     | Exactly three; cannot be skipped, swapped or rerolled.                | Three cards in every set; the on-screen hint reads "Select one of the current three to refresh the next set."                                                                                                                    |
| Accumulating points keeps the pending set | The pending set does not change as points accumulate.                 | **Confirmed.** The set Boss Hunter, Deep Freeze, Iron Body, in the same slot order, is on screen at 27 s and 29 s (REMAINING 0) and again at 129 s and 131 s (REMAINING 2).                                                      |
| Zero-balance behavior                     | The shop opens at zero and shows the next set.                        | Confirmed: 27 s and 29 s show a new set (different from the 23 s set) with REMAINING 0, and every price digit drawn in red.                                                                                                      |
| After a selection                         | Closes automatically at zero; shows the next three if points remain.  | Closure at zero is consistent with all five visits: an open-shop frame, then a gameplay frame 1 to 2.5 s later with the points badge gone. Points remaining: 131 s shows REMAINING 2 and 133 s shows REMAINING 1 with a new set. |
| Multiple selections in one phase          | Legitimate.                                                           | Consistent: REMAINING went from 2 to 1 inside one open shop, with a new set, and the shop later closed at 137 s with no badge.                                                                                                   |
| Duplicates stack; bonuses reset per match | Stated.                                                               | Neither testable from these frames.                                                                                                                                                                                              |
| Acquired-card history display             | Availability unknown, not required.                                   | Not an Arcana element: the HUD ACQUIRED counter counts equipment and loot drops (owner-confirmed 2026-12-01). Nothing in the frames shows an Arcana ownership history.                                                           |

## 3. Independent findings

### 3.1 The PM's observations, re-checked
All four reported observations were reproduced, with no discrepancy: about 23 s, REMAINING 1; about 27 to 29 s, REMAINING 0 with a new set; about 129 to 131 s, REMAINING 2 with the same pending set; about 133 to 135 s, REMAINING 1 with the next set. The unchanged pending set is Boss Hunter, Deep Freeze, Iron Body, in that order.

### 3.2 Additional observations not in the PM summary
1. **A points badge exists outside the shop.** In gameplay frames the in-world label reads "ARCANA STORE", then a card icon with a number in parentheses when points are available, then the key label. The badge shows (1) in the before-frames of visits 1, 4 and 5 (the before-frames of visits 2 and 3 were not viewed) and is absent in the after-frame of all five visits and at 137 s. It is a second source for the balance, outside the shop. It is only visible when the HUD is not covered.
2. **Prices change color with affordability.** The price digit is black when affordable and red at REMAINING 0 (27 s, 29 s).
3. **The slot order is not stable between sets.** From 131 s to 133 s the set changed from Boss Hunter, Deep Freeze, Iron Body to Swift Evasion, Boss Hunter, Deep Freeze: two cards carried over and moved one slot to the right, and a new card appears on the left. Which card was selected cannot be told from these frames (Iron Body is the only card that left, but a selected card can be offered again). The slot index is therefore not an identity, and a purchase confirmation cannot name the card from a set change.
4. **The "ACQUIRED" HUD panel is not an Arcana element.** It counts equipment and loot drops (owner-confirmed 2026-12-01; this replaces the earlier note that it was unexplained). It is removed from the Arcana requirements.
5. **Obstructions are common.** Dialogue text overlaps the hint line in several frames (the hint is unreadable at 27 s, 133 s and visit 1), the mouse cursor (sometimes doubled) covers card text (it hides part of the Final Prey description at 23 s), and loot notifications sit at the lower left. The game also draws a frame rate and ping overlay at the right.
6. **A phase counter is shown** at the upper left ("Phase (n/5)") and a wave timer at the top. They were visible in the shop frames of all five visits and absent at 23 s, so they are not always present.
7. **No owned or duplicate marker** was seen on any card. Because the frames cannot show which cards were owned, this does not prove that none exists.

### 3.3 The existing title marker, described (not calibrated)
The existing store reader looks at a fixed crop (890, 200, 1030, 230), the title. Using one shop frame as the reference, the crop of every other frame was compared with normalized template matching: the 17 shop frames scored 0.999 to 1.000 and the 11 non-shop frames scored from -0.026 to 0.014. This only shows that, in these 28 frames from one machine at one resolution, the title region is identical across shop frames and different in gameplay frames. It is not calibration and no threshold follows from it: the reference is a frame from the same session, there is no other resolution, background or overlay variety beyond what these frames contain, and the production template (taken from a different private recording) was not compared.

### 3.4 Cards visibly represented

| Card            | Seen in                           | Name on screen | Description matches the catalog                 |
|-----------------|-----------------------------------|----------------|-------------------------------------------------|
| Lethal Strike   | visit 2 offers (one frame viewed) | yes            | yes                                             |
| Deep Freeze     | 27, 29, 129, 131, 133, 135 s      | yes            | yes                                             |
| Chain Lightning | visits 1, 4, 5                    | yes            | yes                                             |
| Close Quarters  | visits 2, 3, 5                    | yes            | yes                                             |
| First Blood     | visit 4, 23 s                     | yes            | yes                                             |
| Boss Hunter     | visits 1, 4, 27 to 135 s          | yes            | yes                                             |
| Final Prey      | 23 s only                         | yes            | yes, with a few characters hidden by the cursor |
| Iron Body       | visits 1, 3, 27 to 131 s          | yes            | yes                                             |
| Indomitable     | visits 3, 5                       | yes            | yes                                             |
| Ironclad        | visit 2, 23 s                     | yes            | yes                                             |
| Swift Evasion   | 133, 135 s (one set)              | yes            | yes                                             |

All 11 cards appear and no card outside the catalog was seen. The weakest identities are the single-sighting cards: Lethal Strike (one set), Final Prey (one frame, partly covered) and Swift Evasion (one set). No identity is unverified by name, but a single sighting does not show that the art is always the same.

## 4. Requirements reconciliation

### 4.1 Corrected product requirements
1. The store's points, not a round counter, bound purchases: every card costs 1, a purchase needs a balance of at least 1, and unspent points accumulate.
2. Several selections in one phase are legitimate; a purchase limit of one per round or one per visit is not a product requirement.
3. A set cannot be skipped, swapped or rerolled and does not change as points accumulate. There is no way to wait for a better set: not spending keeps the same set. The only decisions are which of the three to take and when.
4. Reopening the store is not an earning event. Points come from the start of a match and from the four waves before the boss.
5. Acquired bonuses reset each match: no ownership state may carry over a match boundary.
6. The price is read as a safety check only (an expected 1); a price other than 1, or an unread price, must stop a purchase, never be assumed.
7. The ledger, if used, is per match. A visible ownership history is not required.
8. The identity of a purchased card is not established by the balance or by a change of set: the set change does not say which slot was taken.

### 4.2 Assumptions in the existing Feature #6 material that are now obsolete, unsupported or too restrictive

| Assumption                                                                                         | Where it appears                                                                                                                                | Status                                                                                                                                                        |
|----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|
| One purchase per round (`max_per_opportunity` 1)                                                   | `arcana_controller.py` docstring and defaults; `arcana_store_audit.md` section 7.5 (the "per earning round" row); the transaction model default | **Obsolete as a product limit.** The real limit is the balance.                                                                                               |
| One purchase per visit (`max_per_visit` 1)                                                         | controller, transaction model, audit section 7.5                                                                                                | **Too restrictive.** Several selections per open shop are normal.                                                                                             |
| "1 Arcana per round" (`mechanics.earn`)                                                            | `data/arcana/thor_common_catalog.json`, `arcana_catalog.py` docstring, the controller docstring, earlier requirement tables                     | **Obsolete.** One at match start and one after each of the four waves before the boss.                                                                        |
| Variable card pricing; "price: null" and the unknown price                                         | catalog `mechanics.price`, `arcana_catalog.py` docstring, requirement tables                                                                    | **Obsolete as a mechanic** (all cost 1); keep reading the price as a check. The catalog's "no price in the facts" rule is still harmless.                     |
| A store reopening as a new earning opportunity / round proxy                                       | the per-visit counter in the controller and the model                                                                                           | **Unsupported and wrong.**                                                                                                                                    |
| Persistent ownership across matches                                                                | `arcana_ledger.py` ("history_complete", lower bound across the session), the model's file, which survives a restart without a match scope       | **Obsolete.** Bonuses reset each match; the ledger and the transaction file need a match scope.                                                               |
| A mandatory visible ownership history ("owned-cards panel" as the verified source of stack counts) | `arcana_ledger.py` docstring, audit open item 6, the guide's O5                                                                                 | **Not required.** Owner: availability unknown and not mandatory. The ACQUIRED panel counts loot and is unrelated to Arcana.                                   |
| Saving points as a way to get a different set                                                      | not stated outright, but implied by the hold-for-a-better-set behavior of `min_score` in the ranking and controller                             | **Obsolete.** The pending set is unchanged while points accumulate; a "hold" only delays.                                                                     |
| "Three random offers"                                                                              | catalog mechanics note                                                                                                                          | **Unverified.** One transition (131 to 133 s) carried two of three cards over with changed positions; one transition is not enough to say how sets are drawn. |

## 5. BUG-006 reassessment (the defect stays open; nothing was changed)

BUG-006 - Unresolved Arcana transaction bypasses purchase limits.

**Still valid, and kept:** a click whose outcome is unknown must stay explicitly unresolved and must not free capacity; a timeout is not proof of failure; an operator review is not an outcome; missing evidence is not verified absence; an unavailable or corrupt record store blocks purchases; a restart turns an in-flight click into an unresolved one; a currency change alone never establishes confirmed ownership (now reinforced: the set change does not say which card was taken); only one click may be outstanding.

**Conflicts with the confirmed mechanics:**
1. The per-round limit and the unknown-round handling were built on a one-per-round rule that no longer holds. With it gone, the disposition about an unknown-round confirmed purchase (7.2 of the transaction document) no longer decides eligibility; eligibility is the balance and the outstanding click.
2. The per-visit default of 1 blocks legitimate consecutive selections.
3. The model counts a click as using one unit of capacity. The right unit is a **point**: an unresolved click should be treated as possibly having spent one point until the outcome is known, so the usable balance is the last read balance minus the unresolved clicks. That is a change of the capacity rule; it was not made.
4. The file has no match scope, so a record from an earlier match could block a later one (conservative but wrong) and a ledger carried across matches would overstate owned stacks.

**What the new evidence adds:** a balance reading exists both in the shop (REMAINING) and outside it (the badge), and the shop closes at zero. These are candidate corroborating signals. None identifies the purchased card, so none is decisive for ownership. No indicator was registered in the model; that choice needs PM direction.

**Resulting status:** BUG-006 remains open and the legacy controller still has the defect. Re-scoping the model from rounds to points is a recommended code change, not part of this assignment.

## 6. Evidence coverage of the original R1 to R7 and O1 to O5

Status key: **Satisfied** (the existing evidence answers it), **Partly** (answered at the stated resolution only), **Not applicable** (the requirement no longer applies), **Optional**, **Outstanding**. "Satisfied" means the observation can be read from the frames; it does not mean a reader has been built or that any frame shows recognition accuracy.

| #   | Requirement                                                    | Status                          | Basis                                                                                                                                                                                                        |
|-----|----------------------------------------------------------------|---------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| R1  | Store as it opens, three different offer sets                  | Satisfied                       | Eight distinct sets over the two recordings, with layout, names, prices, balance display and hint text.                                                                                                      |
| R2  | A set including an already-owned card                          | Not applicable as a requirement | An ownership marker is not required. No marker was seen, but ownership was not known for any frame, so its absence is not proven.                                                                            |
| R3  | A set with a repeated card                                     | Optional                        | No set contained the same card twice; duplicates across purchases are stated to stack.                                                                                                                       |
| R4  | A purchase sequence (before, just after, about 1 s, about 3 s) | Partly                          | Both cases are bracketed at 1 to 2 s spacing: closing at zero (all five visits) and continuing with points left (131 to 133 s). The click instant and the order of changes within a second are not captured. |
| R5  | Balance lower than a price                                     | Satisfied                       | 27 s and 29 s: REMAINING 0 with red prices.                                                                                                                                                                  |
| R6  | The screens around opening and closing                         | Partly                          | The closed state before and after is shown (with the badge present before and absent after). The opening itself is not captured at sub-second resolution.                                                    |
| R7  | Look-alike non-store screens                                   | Partly                          | Eleven gameplay frames are negatives for the title region. The Arcana overview page, other shops and other menus were not supplied.                                                                          |
| O1  | A card outside the 11                                          | Optional                        | None seen; absence is not proven.                                                                                                                                                                            |
| O2  | The store partly covered                                       | Satisfied                       | Dialogue over the hint, cursor over card text, loot notifications.                                                                                                                                           |
| O3  | A second resolution                                            | Optional                        | All 28 frames are 1920x1080; needed only if the owner plays at another resolution.                                                                                                                           |
| O4  | Zero balance                                                   | Satisfied                       | 27 s and 29 s.                                                                                                                                                                                               |
| O5  | A screen showing owned Arcana                                  | Optional                        | Not supplied; not required. The ACQUIRED panel counts loot, not Arcana.                                                                                                                                      |

### 6.1 What can be established confidently from the recordings
The title and its position; the three-card layout and slot positions at 1920x1080; card names and description text for all 11 cards; the price "1" on every card; the REMAINING balance and its position; the red price at zero; the hint text; the points badge outside the shop; the closing at zero; the unchanged pending set; and the consecutive-set change with points left. What cannot: how often any reader would be right, which card was selected in a purchase, the exact timing of a result after the click, any behavior at other resolutions, and anything about owned or duplicate markers.

### 6.2 Is more owner evidence genuinely necessary?
Little. The PM's two follow-ups would settle the rest: (a) [answered 2026-12-01: the ACQUIRED counter counts loot, unrelated to Arcana]; (b) whether the owner knows what identifies a match or a wave beyond the visible phase counter; (c) one short purchase captured at finer time spacing, only if a purchase confirmation is to be decided from the screen rather than by the owner's statement; (d) look-alike screens (the overview page and any other shop), which are low risk because the title region is distinctive here but are the only way to measure false positives; (e) a second resolution only if the owner uses one. Everything else is covered.

## 7. Remaining blockers
- The purchase-confirmation signal for the selected card is not established (3.2 item 3).
- The match boundary: the owner-confirmed route to a new match passes through labeled screens, but a mid-match restart and the sampling of those screens are not established.
- No recognition threshold exists and none is justified by these frames; a calibration plan needs PM approval.
- The corrected capacity rule (points, not rounds) and the match-scoped ledger and file are design changes that need PM direction before any code.
- The controller is unchanged and BUG-006 is open; nothing may be connected to live input.

## 8. Recommended next milestone
Re-scope the isolated transaction model from rounds to points and give the ledger and the file a match scope, offline, behind PM approval of the rules in 4.1 (the controller stays untouched). In parallel, once the owner answers the two questions in 6.2, label these frames in the fixture framework and write offline readers for the store title, the REMAINING value and the card names, scored only against those labels and without any live use.

## 9. Corrections after the final owner clarifications (2026-12-01)

1. **ACQUIRED:** the owner confirmed it counts equipment and loot drops. Every statement above that treated it as unexplained or as a possible ownership display is withdrawn, and it is no longer an Arcana requirement.
2. **Selected-card identity (3.2, item 3, and 4.1, item 8):** a changed set still does not say which card was taken, and a balance change alone still does not establish identity. One frame (visit 4, about 125 s) does show the chosen card drawn white with a yellow border while the other two are dimmed, and another (visit 5, about 155 s) shows a yellow flare beginning on the card under the cursor. That highlight is a candidate visual source for the selected card. It is one transient seen in two frames at 1 s spacing; its duration and reliability are unknown and it is not validated.
3. **The title comparison in 3.3 used one of the evidence frames as its reference** and was never independent. It is superseded by the comparison with the production template in `docs/research/arcana_visual_evidence_assessment.md`.
4. **[Superseded 2026-12-01: the owner confirmed Match Found, Loading, Hero Selection, Phase 1/5; see M12 of the requirements baseline]** **New owner-confirmed mechanics:** a new match always follows One More Round through Match Search, Hero Selection, Loading and Phase 1/5 preparation; Arcana bonuses reset each match. See the assessment document, section 1.
5. **The Arcana overview** (two screenshots, one interface at two scroll positions) is now supplied and the owner confirmed it is the only other Arcana-specific interface; R7 is therefore covered for Arcana-specific screens (one interface), not for other menus or shops. The catalog is universal across characters, so "Thor Common Arcana" in this document and elsewhere is a naming error (see N1 in the requirements baseline).
