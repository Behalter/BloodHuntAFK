# Feature #6 (v1.5): remaining functional scope and plan (developer ownership, 2026-12-03)

Written by the developer after the PM closed the A2 observation milestone (section 0.37). It reopens no research and proposes no further observation-only candidate. Nothing here is implemented, and nothing authorizes a live action: the live input steps need the owner's explicit approval (baseline requirement 10), asked for in section 6.

## 1. What v1.5 has to do

Spend the Arcana points automatically during Blood Hunt, so the owner no longer opens the shop by hand. A complete match awards exactly five points (one at the start, one after each of the four pre-boss waves). Every card costs one point, offers cannot be rerolled or skipped, points left at the match end are lost, and the shop closes by itself when the last point is spent (baseline section 1 and 1a).

## 2. What is already settled (not reopened)

- The game mechanics M1 to M17, the five-point budget and the terms (baseline).
- Recognition of the shop title, the three card names, the price and the balance digit, measured offline on recordings: names read right on every settled frame and on every opening frame (lowest right score 0.750, margin 0.282); they misread only during the first 0.21 s of a selection animation (`docs/research/arcana_offline_recognition_assessment.md`).
- The accounting model (`scripts/arcana_transactions.py`, five-point ceiling, match scope, price check), validated offline and not connected to anything.
- The selection animation and its timing: highlight, then the shop closes 0.52 s later (balance reaches zero) or the next set is drawn by 0.8 s (`docs/research/arcana_recorded_evidence_findings.md`).
- Match attribution of shop visits: live-verified by A2. The observer already follows the screens and labels how sure it is, so the buyer can use the same match number.
- The input arbiter already puts Arcana lowest in priority, below the Rune and the post-match flow.

## 3. What is still missing (the remaining scope)

| # | Piece | State |
|---|---|---|
| F1 | A runtime card reader: shipped reference images for the 11 names, slot geometry, a settled-frame rule | Offline readers exist but are research code; nothing is shipped, nothing has run live |
| F2 | The buying policy | The old controller's one-per-visit and one-per-round limits are obsolete (baseline D1, D3) and it still has the BUG-006 defect (D8) |
| F3 | Opening the shop and closing it again | The key and the close behaviour are not owner-confirmed (audit open item 5) |
| F4 | The click itself, with guards | Only symbolic; no real click path to a card |
| F5 | Purchase confirmation | No indicator is registered (D6, PM decision pending) |
| F6 | Sequencing with the Rune | Finding A of RC3: a shop opened near a wave end collides with the wave-end cancel F tap |
| F7 | Connecting accounting, observer and runtime | Isolated modules, not wired |
| F8 | Live behaviour on the real game | Never run: no click in the shop has ever come from the bot |

## 4. Decisions I am taking (the owner or PM may overrule any of them)

1. **Spend every point, on the best card of the three offered.** Points are worth nothing after the match, no offered card is harmful, offers cannot be rerolled and waiting does not improve the set (M5, M6, requirement 3). So there is no minimum score and no holding. The old `min_score` hold goes away. Ties go to the card listed first.
2. **A plain ordered list decides, not a weighted model.** One list of the 11 cards, the owner-approved Thor order in `data/arcana/thor_preference_order.json` (section 6, O1). The weighted ratings stay for the existing tests only.
3. **When to buy: the schedule the game gives us.** One visit during the first preparation of a match, and one after each of the first four waves, each opened only when the balance badge outside the shop shows at least 1 (the badge is already visible and read by the A2 digit reader before each opening, so the bot never opens an empty shop). After the boss nothing is bought.
4. **The visit is short and bounded.** Open, read the three names on the first stable frames (the opening frame is already fully drawn, with no fade), click once, confirm, and repeat while the balance is at least 1. A visit has a hard time limit (section 6a) and ends with the shop closed or with an anomaly logged.
5. **Never read during the animation.** A read is accepted only from two consecutive settled samples that agree, with the score and the margin at or above the lowest values the offline assessment found for right reads (0.750 and 0.282 for names; the digit rules the observer already uses). Anything below that holds the visit. This is not a change to the observer's thresholds; it is a new reader with its own, derived from the same measurements and re-checked in the first live stage.
6. **Confirmation (my proposal for D6, for the PM to register or reject).** A purchase is confirmed when the highlight appears on the chosen slot (brightness at or above the first-frame value of every recorded selection, above every hover value seen) within 0.6 s of the click, and then either the shop is gone within 0.8 s with a prior balance of 1, or a new set is drawn by 1.0 s with the balance one lower. An unconfirmed click is never repeated: the visit ends, buying stops for the rest of the match, and the event is written to the trace. Three unconfirmed purchases in a row stop buying for the session.
7. **The five-point ceiling per match is a hard stop.** A sixth purchase in one match cannot be issued, and a counter anomaly (like the one D-A1-1 showed) stops buying instead of guessing. Unknown remains distinct from zero: a balance that is not read is never treated as available.
8. **The Rune comes first.** A visit starts only when no Rune action is pending, there are at least a few seconds after the wave-end cancel was acknowledged (RC3 finding A) and enough time before the next activation. If the window is too short the visit is skipped and the point carries over to the next window, which costs nothing because points accumulate (M4).
9. **One candidate, a test ladder, no extra observation build.** The code ships in a single candidate (A3 is the working name) behind its own default-off setting, `WAVE_ARCANA_BUY`, which needs `WAVE_ARCANA_OBSERVE` on. The first live stage (B1) runs it in plan-only mode (it reads and writes what it would buy, sends nothing). That is part of the actuation candidate's ladder, not a separate diagnostic candidate: the card reader has never run live, and the first real click must not be the first time it is wrong.
10. **A1, A2, S2 and RC3 stay unchanged**, and the Rune, the Chrono flow, the closeout and the smelt routine keep their behaviour and priority.

## 5. Plan

The offline work is B0. The live stages use the owner's names, B1 to B4, and each needs the owner's separate approval (not blanket authorization).

| Stage | Content | Owner approval |
|---|---|---|
| B0 offline, now | F1 reader and shipped references, F2 policy, F7 wiring of the policy, the accounting model and the observer, the Rune-window rule (F6), the G open and close handling, and a replay of the 21 recordings through the whole decision chain with a fake click that records where it would click. Ends with the packaged candidate behind `WAVE_ARCANA_BUY` (working name A3; off by default; the A2 build checks) | none needed to build; packaging needs the PM's separate approval |
| B1 observation and decision logging | A normal session, the owner buying by hand; the bot sends no input and logs what it would have bought next to the owner's real choice; compared offline | needed |
| B2 one supervised purchase | One real G open and one real click, owner at the keyboard, F10 ready, stop after the first purchase | needed |
| B3 one complete match | All five points, the owner watching | needed |
| B4 two consecutive matches | Second-match attribution and the five-point ceiling, as in A2 | needed |
| Close-out | Register entry, project state, development log, the PM's review | |

Each stage ends with a report and the PM's verdict before the next one.

## 6. Owner decisions

- **O1, the card order: decided (owner, 2026-12-03).** Lethal Strike, First Blood, Chain Lightning, Boss Hunter, Close Quarters, Deep Freeze, Iron Body, Indomitable, Ironclad, Swift Evasion, Final Prey. It supersedes the provisional ratings and is stored in `data/arcana/thor_preference_order.json`, apart from the universal catalog.
- **O2, how the shop opens and closes: decided (owner, 2026-12-03).** G opens and closes it; the last point spent closes it; combat and the preparation countdown continue while it is open, and heroes can take damage (baseline M18 to M20).
- **O3, live input: decided as a ladder, not as a blanket (owner, 2026-12-03).** The stages B1 to B4 are approved as a structure; each live stage needs a separate approval.
- **The six spending preferences are approved** (baseline section 1b): spend all five points, take the highest-ranked card, no saving, duplicates allowed, no minimum quality, the Rune first.

No owner decision is waiting. The PM decision still needed is D6: register or reject the confirmation rule in item 6 of section 4 (the owner's approval does not establish it).

## 6a. Engineering decisions that follow from M18 to M20 (developer's, section 4 item 4 and 8 refined)

1. **G is a toggle, so it is never repeated blindly.** One G per open attempt. The title must be seen within 1.5 s; if not, the attempt counts as unknown, not as a failure, and no second G is sent until the screen has been read as no-shop for a full second. At most two attempts per window; then the visit is skipped and the point carries over.
2. **A visit has a time budget** (6 s from the open, against 2 to 7.5 s for the manual visits in the recordings; the target is under 3 s). Over the budget the bot closes the shop with one G and logs it.
3. **The bot closes the shop itself whenever it is still open and it is not buying** (an anomaly, an unreadable card, the budget): one G, then the closed state must be seen. Closing happens before any Rune action, since an open shop collides with the Rune tap (RC3 finding A).
4. **Exposure:** because combat continues and heroes can take damage, a visit is never started with a Rune action pending, never mid-wave when a wave-end calm is available, and is skipped (the point carried over) if the Rune controller is not in a stable state.
5. **Automatic closing is expected.** A shop that disappears after the last point is the normal end of a visit and is never read as a failure. A missing observation is never read as a failed purchase.
6. **The preparation countdown runs during the first visit,** so the first visit of a match starts early in preparation and the Rune's first activation keeps its time.

## 7. Risks I am watching

- The camera: a mouse move to a card, and whatever the cursor does after the shop closes, may turn the view. Found at B2; if it does, the bot returns the cursor to where it was.
- Focus and the shop overlay: the existing focus rules apply; any loss of focus ends the visit.
- Resolution: 1920x1080 only (the slot coordinates come from the recordings).
- A card seen but not in the reference set (a new card from a game update) holds the visit and logs it; nothing is guessed.
- Everything the observer cannot corroborate, a single-sample visit for example, stays labelled as such.

## 8. Future enhancement (registered, not in v1.5 scope)

An Arcana Preferences editor in the application's GUI: reorder the cards, show each card's effect beside its name, keep the choice between sessions, and restore the default ranking. Character-specific preference sets should be possible later. Design constraint recorded now: the universal card catalog (`common_catalog.json`, facts only) stays separate from character-specific preference data (`thor_preference_order.json` and its successors). v1.5 does not include it; until then the order is changed by editing the data file.

## 9. Status of B0 (2026-12-03)

Built offline (section 0.41 of the register): the card reader and its bundle (F1), the buying core with the owner's order and the guards of sections 4 and 6a (F2, F4 as a symbolic decision only), the plan-only planner wired behind `WAVE_ARCANA_PLAN` (F7 for stage B1), and the replay harness. Not built: the real click path and the G key press (F3, F4 in the runtime), the Rune-window computation (F6), act-mode wiring and the faster sampling during a visit, which belong to the candidate for B2 and need the PM's approval to package. Correction recorded here: the HUD badge is shown only while a point is available and is hidden while the shop is open, and the A2 observer never read it; the buyer uses it only with the shop closed.

## 10. Status after the act path (2026-12-03)

The act path (F3, F4 in the runtime, F6) is built behind `WAVE_ARCANA_BUY`, offline and unpackaged (section 0.42). What remains is the candidate (A3: build, workflow, manifest, README; needs the PM's approval to package) and the live stages, each on the owner's separate approval and none during the Chrono Rush event window without the owner's word. The plan-only stage B1 is the first stage of the same candidate, not a separate build.
