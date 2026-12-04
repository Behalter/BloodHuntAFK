# Chrono Rush: evidence-collection procedure for the 2026-12-04 to 2026-12-06 window (drafted by the developer)

**Draft. It needs the owner's explicit approval and authorizes nothing.** It follows the PM's instruction that no correction is introduced before the event evidence has been reviewed. It changes no code, setting default, recognition reference or package. Baseline: `docs/CHRONO_RUSH_CURRENT_STATE.md` (accepted by the PM as the investigation baseline).

## 1. Aim

Establish, from the real event, three things that must be kept apart:
1. **Reward availability:** a claimable card was on screen (from the recording and the owner's notes).
2. **Detector recognition:** the bot's detector recognized it (from the detector scores and the latch in the session files).
3. **Successful collection:** the claim sequence ran and the token balance rose (from the claim rows and the balance).

Historical claims among detected cards never establish detector recall; only a card seen on the recording with no recognition can show a miss. **This procedure collects evidence; it does not test a fix.**

## 2. Build selection (developer-owned recommendation; owner to approve)

**Recommended: A6** (`C:\!Games\BloodHuntAFK-A6\BloodHuntAFK`, source `f02aa08`), with the Arcana buyer and every Feature 7 setting **off**. Reasons: the Chrono detector, flow and templates are byte-identical to frozen RC3, so findings transfer to RC3; A6 additionally writes the per-match `chrono match_summary` row and the SPACE context (observation only, proven equivalent to the unmodified runtime offline), which record the very quantities the hypotheses H1 to H4 depend on: eligible samples, best heading and message scores, the longest claimable streak, SPACE times against the first sighting. With the Feature 7 settings off, the post-match path is the original one. A6 stays the designated v1.5 internal candidate and is not modified.

**Alternative: frozen RC3** (`C:\!Games\BloodHuntAFK-RC3`), which the register names for the BUG-001 live acceptance. Same Chrono code, no summary rows, so the per-match scores and the SPACE-versus-sighting times would have to be reconstructed from the recording and `samples.csv` only. **Not chosen unless the owner or PM prefers the frozen artifact for formal acceptance.**

Neither build is changed. S2 and every earlier candidate are untouched.

## 3. Settings (A6, in its own `settings.py`)

On: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_CHRONO`. **Off, explicitly:** `WAVE_BOSS_PHASE`, `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_PLAN`, `WAVE_ARCANA_BUY`, `WAVE_STARTUP_ADOPT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO`, `WAVE_DEFEAT`, `WAVE_STARTUP_SHADOW`, `WAVE_HEAL`. (Buying stays off because Chrono ON with buying has never run; mixing them would blur the evidence. A combined run is a separate later decision.) The owner changes the file, not the developer.

## 4. How to run

1. 1920x1080, Thor, solo, the game in front, no window switching. Record the **whole session** with the screen recorder.
2. Start the bot from the lobby, **before** match 1, then start the match yourself (a start on a results or summary screen holds for the operator with Chrono on).
3. Note the Chrono token balance before the session and after every claim.
4. **Do not touch the keyboard or mouse during the post-match flow.** A card the bot does not claim is the evidence; if you claim it by hand afterwards, say so.
5. For every match write one line (any note app): did a reward card appear on the results screens; roughly when after the results screen opened and for how long; claimed by the bot, visible and not claimed, or not visible. Screenshot any card the bot ignored and any card that shows progress without the claim message.
6. Stop with F10 for the stop conditions below, or at the end of your session. Keep Friday, Saturday and Sunday data separate.

**Stop and report if** the bot presses a key other than F, X and SPACE, clicks anything other than the claim sequence's own targets and One More Round, clicks twice on the same screen, or the session ends with an `ABORTED` line other than your own stop. A visible card that the bot does not claim is **not** a stop condition: it is the evidence to keep.

**Cost of an unclaimed card:** a card the bot misses may be lost tokens; the owner accepts this by approving the run, and may claim by hand after the flow if preferred (noted in step 4).

## 5. What comes back (private, never committed)

`actions.csv`, `samples.csv`, `detector_trace.csv` and the other session files via `scripts/collect_diagnostics.py` (`docs/COLLECT_DIAGNOSTICS.md`), the recording, the screenshots and the per-match notes. Only aggregates are recorded in the repository.

## 6. How the findings will be reported

Three separate lists, never merged:
- **Verified observations:** what the recording, the session files and the balance show directly, match by match (visible and claimed; visible and not claimed; not visible), with the detector scores and times.
- **Inferred explanations:** each hypothesis (H1 margin, H2 SPACE near a late card, H3 card not shown, H4 uncovered layout) marked supported, contradicted or untested by the specific rows that bear on it.
- **Outstanding uncertainties:** what the window could not show (recall without a recording of every match, layouts not seen, empty claims or continuation if they did not occur).

**No correction (including C1 and the event-state model) is proposed from this draft.** Any correction, build or configuration change comes only after the evidence is reviewed and needs the PM's approval and the owner's decision. No merge, tag or publication follows.

## 7. Notes added 2026-12-04 after the overnight A6 session (section 0.62)

- **Current A6 settings.** The installed A6 folder was last run with buying, Feature 7 and `WAVE_DEFEAT` on. Section 3 needs every one of them turned **off** before the evidence run; check the file, not memory.
- **Trace caps.** `detector_trace.csv` stops at 2000 rows and `arcana_trace.csv` at 1500. For Chrono, rely on `actions.csv`, `samples.csv` and the `chrono match_summary` rows (not capped in the overnight session); expect no detector trace after roughly the 20th match of a long session. A review of extended-session coverage is a backlog item, not part of this window.
- **BUG-002.** A long run can still end at a boss-wave stun (match 54 of the overnight session). A stopped session is not a Chrono finding; note the time of the stop and restart from the lobby.

## 8. Draft: evidence session 2, extended collection (2026-12-04; needs explicit owner approval; authorizes nothing)

**Basis.** Session 1 (section 0.67 of the register) was accepted by the PM as successful initial evidence. Outstanding: detector recall over extended operation, varied card positions, defeat-screen behavior, and the combination with Features 6 and 7. This draft addresses the first two only. The ownership of this procedure stays with the developer, subject to the owner's explicit approval. No code, setting default, reference or package changes; A6 and every accepted baseline stay as they are.

**Aim.** Collect enough consecutive matches to see how often a claimable card is present, recognized and collected, and what the detector reads when it is not claimable (the margin observation: heading 0.804 against 0.800 is unresolved, not a defect cause). Keep reward availability (the recording), detector recognition (`chrono match_summary`) and collection (balance, pop-up) separate.

**Build and settings.** Unchanged from section 3: A6, `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_CHRONO` on, everything else off (the installed file already holds this; the original is backed up). Buying and Feature 7 stay off: a combined Chrono, Feature 6 and Feature 7 session is a **separate later decision** and is not part of this draft.

**Length.** About 12 to 15 consecutive matches (roughly 70 to 90 minutes). Expect one claimable card about every third match (progress was +625 per match against a 2,000 step), so about four or five claimable cards, with the other matches showing the progress-only card. Both are evidence. The detector trace cap (2000 rows) is not expected to be reached within 15 matches; the session rows and the Chrono summary rows are the main record.

**Before.** (1) The bot stopped, the game at the lobby, solo, Nightmare 1, auto-fill off. (2) Open the battlepass page and screenshot the Chrono Token balance; open the event page and screenshot the progress and the unclaimed amount. (3) Start the screen recording of the whole session (1920x1080); about 6 GB for 80 minutes. (4) Start the bot from the lobby, then start match 1 yourself.

**During.** Do not touch the keyboard or mouse during the post-match flow. A card the bot does not claim is evidence: do not claim it by hand until the session is over (or note the time if you do). If the bot stops (for example the boss-wave stun-recovery timeout, section 0.65), note the time, do not restart in the middle of a post-match flow, and restart from the lobby; a stop is not a Chrono finding.

**After.** (1) Stop the bot with F10 on a lobby or a post-match screen. (2) Repeat the battlepass and event page screenshots. (3) Open the session folder name from the bot log (the last `Wave reports:` line). (4) Do not delete or move the recording or the session folder. (5) Tell the developer the recording file name and the number of matches you saw.

**Developer review (read-only), per match:** outcome and completion; card on screen (claimable, progress-only, none) read from the recording; the recognition rows and scores; collection (pop-up, balance); the balance chain against the before and after screenshots; any discrepancy between recording and logs; the three-list report (verified, inferred, uncertain). Counting rule for recall: **only a claimable card seen on the recording and not recognized can show a miss**; a count of recognized cards never establishes recall. Record the heading score of every recognized card so the margin can be tracked.

**What this session cannot answer.** Defeat-card behavior (with `WAVE_DEFEAT` off the bot's defeat handling is not under test; a deliberate defeat is not requested), the combined Feature 6 and Feature 7 operation, varied card positions beyond what appears, and recall over many hours. The event ends about early Monday 2026-12-07 by the on-screen timer.

**No correction** is proposed, and none is considered before this evidence is reviewed and the PM approves.
