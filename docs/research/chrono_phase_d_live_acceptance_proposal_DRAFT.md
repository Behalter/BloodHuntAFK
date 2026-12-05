# Chrono Rush Phase D: live acceptance proposal for A7 (DRAFT v2, 2026-12-04; PM amendments 1 and 2 applied)

**Draft for owner review. It authorizes nothing: no live run, no merge, tag or publication. A6 stays the designated v1.5 internal candidate until a later acceptance decision.** Written by the developer from existing evidence; no new research, no hosted CI.

## 1. What is and is not yet shown

| Class | Status |
|---|---|
| OFFLINE (done) | 72 of 72 real-pixel fixtures recognised; frozen A6 golden results hold; 0 of 12,555 non-card frames accepted; 21 of 21 recorded claimable cards latched; progress-only never (register 0.77 to 0.80). |
| INSTALLED SELF-CHECK (done) | A7 files match the manifest; settings default off; reference bundles identical to A6; elevated `wave-check` 5 of 5 (0.82 and the install report). **This shows the build is intact and loads. It does not validate the corrected recognition on the real game.** |
| LIVE (not done) | Whether A7, running the real bot against the real game, recognises, latches and claims the cards that A6 missed in session 2 (live heading 0.789 against 0.80). |

## 2. Question Phase D answers

With A7 and the same flow as session 2, **is every claimable card that is on screen long enough for the latch recognised, latched and claimed, and is nothing else latched?** Reward availability (recording), recognition (session rows) and collection (token balance) stay three separate columns.

## 3. Proposed session

- **Build:** A7, `C:\!Games\BloodHuntAFK-A7\BloodHuntAFK`. A6 is not run and not changed.
- **Settings to check in A7's own `settings.py` (read the file, not memory):** on: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_CHRONO`. Off: every other `WAVE_*` setting (buying, Feature 7, `WAVE_DEFEAT`, `WAVE_HEAL`, boss phase). **Two shipped defaults differ from the A6 you ran:** `SMELT_RATING` is 5600 in A7 (6500 in your A6) and `MAX_HOURS` is 12 (0 in A6). Smelting is permanent, so the rating is **your decision**; I will not change it.
- **Length:** about 20 consecutive matches, the same scale as session 2 (about 90 minutes), enough for roughly 10 to 15 claimable cards at session 2's rate. Fewer than 8 claimable cards makes the result inconclusive, not a pass.
- **Procedure:** as `docs/CHRONO_EVIDENCE_PROCEDURE.md` sections 4 and 8: 1920x1080, Thor, solo, borderless, whole session recorded; battlepass and event-page screenshots before and after; start the bot from the lobby, then start match 1 yourself; no keyboard or mouse during the post-match flow; one note per match; a card the bot misses is evidence, do not claim it until the session ends; F10 to stop.
- **Unclaimed 800 tokens:** unchanged policy unless you decide otherwise; the before and after screenshots keep the balance chain checkable.
- **Window:** the event runs to about early Monday 2026-12-07 by the on-screen timer.

## 4. Acceptance criteria (set now, before any run)

Counted from the **recording**, not the logs. A card is *eligible* if it is claimable and stays visible for at least two consecutive eligible post-match samples (the latch needs two); cards removed by the second SPACE before that are a separate, already known limit (the SPACE window, out of scope), listed but not counted as detector misses.

**Pass (all required):**
1. Every eligible claimable card is latched and claimed (0 misses), balance rises as expected.
2. 0 latches on a progress-only card or any non-card screen (0 false claims).
3. No Chrono-caused stop condition (no key other than F, X, SPACE; no unexpected click; no `ABORTED` caused by the Chrono path). Terminations are classified by cause, see 4a.
4. At least 8 eligible claimable cards observed.
5. The token reconciliation in 4b closes exactly.

**Fail:** any eligible miss, any false claim, or a Chrono-caused stop condition. A failure is investigated offline first; nothing is tuned live, and no rerun is started without a new approval. **Inconclusive:** fewer than 8 eligible cards or a recording gap; reported as such, never as a pass.

**Limit stated up front:** 0 misses in about 10 to 15 cards bounds the miss rate only loosely (for 10 cards the 95% upper bound is about 26%). A pass shows the observed failure mode is gone on the observed layouts, not that recall is proven.

### 4a. Classification of unexpected terminations (PM amendment 1)

Each unexpected stop is classified by cause from the session files and recording, not by its timing:
- **Inherited and unrelated to Chrono:** e.g. the BUG-002 boss-wave stun and its protective termination, the BUG-005 closeout timeout, the inherited storage-warning stop, focus loss, the operator's F10. **Not a Chrono failure.** It is not a failure of this phase, but it may leave the evidence **insufficient** (fewer than 8 eligible cards, or a coverage gap), and is then reported as inconclusive, with the matches before and after the stop counted separately. Restart from the lobby only; a stop mid post-match is not restarted in place.
- **Chrono-caused:** a stop, abort or wrong input arising in the card detector, the latch or the claim sequence. Counts as a failure.
- **Unattributable:** reported as such; neither a pass nor a Chrono failure until the cause is shown.

### 4b. Exact Chrono Token reconciliation (PM amendment 2)

Reported per session and per match, all from screenshots and the recording, never from logs alone:
`start balance + tokens earned (card amounts shown on the claim pop-ups and the event page) - tokens claimed by hand = end balance`, with the event page's unclaimed amount before and after.
- Each observed collection outcome is tied to a match: claimed (pop-up and balance step), visible and not claimed, progress-only (no tokens), not visible.
- Any difference between the computed and the observed end balance is listed with the matches it could belong to; an unexplained difference is an open uncertainty and blocks a pass until explained (a pre-existing unclaimed amount, such as the 800, is carried as its own line, not folded in).
- Outcomes are kept apart: **recognition** (latched), **collection** (balance rose), **continuation** (the next match started and the flow continued without a stop). A card can pass one and fail another; each is reported on its own.

## 5. Outside this scope (kept separate)

The SPACE timing and observation-window question (correction C1), event awareness, defeat handling, combined feature compatibility (Arcana buying and Feature 7), unseen card layouts, other events. If the session shows a card removed by the second SPACE, it is recorded as an observation only.

## 6. What comes back and how it is reported

Private (never committed): recording, screenshots, session folder via `scripts/collect_diagnostics.py`, per-match notes. I report three lists (verified observations; inferred explanations; outstanding uncertainties) and separate **local validation / GitHub-hosted CI / deferred CI**. Hosted CI is not needed for any of this; the documentation commits stay local until a justified push.

## 7. Owner decisions needed

1. Approve the session as amended (length, window, criteria, 4a and 4b). The PM leaves the gameplay-specific configuration and the execution to your explicit approval.
2. `SMELT_RATING` and `MAX_HOURS` for the run.
3. Whether the 800 unclaimed tokens stay unclaimed.
4. Who edits A7's settings (I give the exact lines; you apply them).
