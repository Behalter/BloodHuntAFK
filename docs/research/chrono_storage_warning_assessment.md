# BUG-008: Chrono claim sequence and the storage warning (engineering assessment)

Written 2026-12-05 on the development machine. **Assessment only.** No runtime code, setting, profile, build or CI was touched; no game interaction. Sources: the A8 combined-session evidence (private, `combined_2026-12-05_A8_session_run`), the A6 evidence already in the register (sections 0.62 and 0.64), current source (`bloodhunt/wave_runtime.py`, `scripts/chrono_flow.py`, `bloodhunt/routines.py`, `profiles/16x9/profile.json`), the BUG-004 documents, and one offline template score on a saved frame. Labels: **VERIFIED** (log, screenshot, source), **OFFLINE** (computed on saved frames or tests), **INFERRED**, **UNVERIFIED**.

## 1. Registration

Registered as **BUG-008**, separate from BUG-001 (recognition), BUG-007 (amount page) and BUG-002 (stun recovery), and from the run-2 observation-gap stop and BUG-004 (smelt outcome). Status: open **design limitation**; the protective stop is preserved; nothing authorized beyond this assessment.

## 2. What happens, and why it is structural

VERIFIED (A8 combined session, M11, 03:42): the claim completed (2773.3 s), the flow left the event page and clicked START (2777.8 s), the game showed its gear-limit banner on the lobby, and `ChronoFlow.observe` aborted on that one sample (`scripts/chrono_flow.py:58`; stop text `Chrono Rush storage warning; lobby smelting path not verified`). The game was left on the lobby with the banner; nothing was clicked after the stop.

The game raises that warning when a match start is attempted with a full gear store. On the ordinary path the attempt is the **One more round** click on the results screen, where the existing handlers deal with it. In a Chrono detour the replay click never happens: the attempt is the lobby **START** click, which is always **after** the flow has left the summary. Consequences:
- **VERIFIED (source):** the flow's only storage branch that preserves the original path (`wave_runtime.py:615`, stage `summary`) can fire only if a warning is already showing at the summary. With a full store and a normal detour the warning arrives at the START stage, where every storage hit aborts.
- **INFERRED:** the stop is therefore not luck: once the store is full, the next match that takes a Chrono detour ends the session, and the next match that takes the ordinary replay path runs the routine instead. Chrono matches were 3 of 10 in the combined session and 9 of 24 in run 2, so roughly a third of full-store events would end an unattended Chrono session. The frequency of a full store is itself a small-sample estimate (A6 overnight: matches 2 and 40; A8: the first warning after about 34 matches since the previous smelt).
- **VERIFIED (source), asymmetry:** the ordinary handlers require two consecutive banner samples (`storage_streak >= 2`); the Chrono flow aborts on one.

## 3. Existing storage handling: validated, unverified, boundary

| Item | Status | Basis |
|---|---|---|
| Storage-full routine, started from the **results** screen, rating filter, completing to the next match | **Validated live, operationally** | The developer's real-game run (2026-11-21, 1920x1080); three A6 sequences on 2026-12-04 (matches 2 and 40 overnight, match 24 later), each `sequence_done` then `match_found`, rating 6500 (register sections 0.62, 0.64) |
| Banner detection on the results screen | Validated live | Scores 1.00 on the message, at most 0.19 elsewhere (project notes) |
| Banner detection on the **lobby** | **OFFLINE, positive** | `routine_storage_full` returns a hit of **0.959** at (960,137) on the saved stop frame, and **no hit** on two lobby frames without the banner (run-2 baseline and post-session screenshots) |
| That the routine **freed gear** | **Unverified (BUG-004 open)** | Success is only inferred from the next match starting; probe summaries report `first_suspect_no_effect=Start`; one manual smelt reconciled exactly, the routine's own outcome never has |
| The Legendary confirmation popup (step 9) | Conditional, unverified for the routine | Owner-confirmed absent for a non-Legendary manual selection |
| The routine **from the lobby** | **Unverified; not usable as recorded** | Step 1 clicks (1391, 949), a results-screen spot (PREPARE left of ONE MORE ROUND). On the lobby that spot is empty background; the lobby PREPARE is at about (1590, 641). Steps 2 to 13 (Forge tab onward, PLAY NOW, START at (1689, 893)) end on the lobby START, which matches the lobby layout, but nothing shows that the page reached from the lobby PREPARE is the page steps 2 to 13 were recorded on |
| Chrono deferral when the warning precedes departure | OFFLINE only | `tests/test_chrono_diagnostics.py` (storage_defers_the_claim), `tests/test_chrono_flow.py` (abort test); never live |
| Other screen shapes | Not available | The 16x10 profile has no routine |

**Design boundary:** the original path owns storage handling at the results screen (verified summary and accounting required, Chrono deferred if latched, one routine per match boundary via `smelt_used`, which resets for each match); the Chrono flow owns the lobby and stops on any warning. Nothing owns "warning on the lobby after a verified claim".

## 4. Constraints, safety, impact

**Architecture.** `ChronoFlow` is a pure state machine with no input; `guarded_smelt()` is a closure inside the runtime and hard-wires the results-origin routine. Routine data lives per screen shape in `profile.json`. `RUN_ROUTINES` ships **True**, so it cannot be the only gate for new behaviour. A new default-OFF setting would change the frozen "thirteen settings ship False" check and its workflow text.

**Safety.** Smelting is permanent (locked gear is protected by the game; the rating is the owner's `SMELT_RATING`). Anything that sends clicks from a state never exercised live carries a mis-click risk; the old step-1 spot is harmless on the lobby, but a wrong replacement could open another page. The routine's outcome is not verifiable by the bot (BUG-004). A single-sample trigger would let a false banner start a destructive sequence; the existing handlers deliberately require two. The Chrono reward must never be put at risk: any handling must occur only **after** `claim_verified`, never in the open_event, claim or verify stages.

**Impact on accepted functionality.** A6's and RC3's accepted behaviour does not change if all new code is gated on `WAVE_CHRONO` (off by default) and a new default-OFF flag, and the results-origin routine and the profile steps stay byte-identical. The shared file `wave_runtime.py` and `profile.json` would change, so the candidate difference gate (profile and runtime currently must be empty-diff against the previous candidate) needs a deliberate, explained exception. The protective stop remains in every other stage and for any anomaly.

## 5. Options

- **A. Disclose and keep the stop.** Operator smelts when the stop appears (or before a long Chrono session). No risk; no unattended continuity.
- **B. Gated lobby handling after a verified claim (proposed scope below).**
- **C. Pre-emptive smelting before Chrono sessions.** Rejected as a design: needs knowledge of the store state the bot cannot read, and adds destructive actions without a trigger.

## 6. Proposed scope for B (design is the developer's; needs explicit owner approval)

1. Handle the warning **only** in the START or await-match stages after `claim_verified`, with the existing two-sample banner requirement; every other stage keeps today's stop.
2. Run a **lobby-origin variant** of the existing routine once per match boundary (the existing `smelt_used` semantics): a new profile routine whose first step is the lobby PREPARE and whose remaining steps are the existing steps 2 to 13 unchanged, plus the lobby banner/START pre-check.
3. After the routine, require the **existing** proof (next match found, no repeat warning) and keep today's stop texts for a second warning, an interrupted routine or a missing next match.
4. A new **default-OFF experimental setting**; nothing changes for A6, RC3 or any build with it off.
5. Out of scope: SPACE timing, event awareness, the detector, the claim stages, defeat handling, the observation-gap stop, BUG-004 gating, other shapes.

## 7. Risks

R1 wrong lobby route or coordinates (page differs from the recorded one); R2 banner lifetime shorter than two samples in the lobby (a streak gate could miss it; then the stage times out into today's stop); R3 destructive action on a false banner; R4 routine completes but frees nothing (BUG-004), so the same warning returns and the stop fires (acceptable: that is the preserved stop); R5 profile/gate changes touching accepted baselines; R6 timing: the event timer in the 10:27 screenshot read 1d 20h, so the event ends about 2026-12-07 early morning; a built and live-tested candidate within that window is unlikely, and the limitation only exists while Chrono is on in an event.

## 8. Evidence required before any build

- **E1 (owner screenshots, manual, no bot):** lobby with PREPARE; the page after clicking it (FORGE tab visible); confirm steps 2 to 13 coordinates hold from that entry.
- **E2:** banner lifetime in the lobby after START (a screenshot series or a short owner recording).
- **E3:** Forge item count before and after in the live test (the screen shows `SELECTED: 0/N`), which gives the outcome evidence BUG-004 lacks.
- **E4:** a supervised, **recorded** live test with a full store and a Chrono detour; the recording is the only way to count misses and false actions.

## 9. Regression validation (local first, one hosted run only if a candidate is approved)

Offline: new ChronoFlow tests for each stage (warning before claim, at START, at await, after a second attempt, routine interrupted); runtime integration tests with scripted frames for success, repeat warning, interruption and single-sample banner; golden equivalence (`tests/golden_chrono_equivalence.json`, 23 scenarios) **identical with the flag off**; source pins for the unchanged stop strings and the deferral branch; the existing storage tests; the full suite once after staging. Candidate gates: difference against A8 limited to the runtime file, the one profile routine, tests, docs and its workflow; frozen checks updated to fourteen default-OFF settings; hosted CI deferred until the PM approves a single justified run (standing cost directive).

## 10. Decisions needed

Owner and PM: A or B; the new-setting approach; whether the profile gate may change for one routine key; who supplies E1 to E3; and whether a live test is feasible before the event ends.
