# Feature #7 phase D: adoption architecture (offline design and test preparation)

Status: **offline only.** `scripts/startup_adoption.py` (the state machine) and `scripts/lobby_detector.py` (the standalone lobby detector) are pure modules with tests. **Nothing in the runtime imports either** (a test pins this). No new gameplay input, no live adoption, no lobby Start, frozen RC3 (`51965f6`) untouched, no deployment before Friday's Chrono Rush test. Builds on `startup_screen_design.md` (phases A to C).

Evidence labels: **source**, **dev-test** (offline tests or recordings on the development machine), **design** (a proposal; not demonstrated), **needed** (gaming-PC evidence).

## 1. Architecture

```
runtime values already computed each tick            (unchanged runtime; phase E/D wiring would come later)
  timeline row, Chrono/lobby observation ──► StartupObserver ──► Assessment (state, stable, evidence)
  rune_run, ability state, focus, latch,                              │
  victory_verified, replay button, defeat ──► Inputs ─────────────────┤
                                                                       ▼
                                                        AdoptionMachine.step(t, inputs)
                                                                       ▼
                                      Decision(mode, status, coverage, report, rune, blocked, future, counters)
                                                       (pure; sends_input is always False)
```

The machine owns **identity** (`fully_managed` or `adopted_partial`), **card-window coverage**, the **timers** (startup 120 s and closeout 90 s, both already in the runtime, plus a new 10 s conflict bound) and the **terminal stop**. It never decides how a click or key press is made; "future" actions are symbolic names.

Modes: `observe`, `arm_normal`, `adopt_combat`, `adopt_closeout`, `managed`, `next_match_wait`, `hold`, `hold_for_operator`, `protective_hold`, `protective_stop` (terminal).

## 2. Deterministic adoption by starting state

A state is acted on only once the observer calls it stable (3 samples spanning 1.0 s, gaps up to 2.5 s). Until then the mode is `observe` and everything is blocked.

| Start state                              | Mode / identity                                   | Future actions allowed              | Blocked or gated                                     |
|------------------------------------------|---------------------------------------------------|--------------------------------------|------------------------------------------------------|
| preparation                              | `arm_normal`, **fully_managed**                   | the existing arm rule                | Rune before combat                                   |
| combat, Rune state stable                | `adopt_combat`, **adopted_partial**               | Rune press only per section 3        | press unless the Rune policy allows it               |
| combat, Rune unknown or not yet stable   | `observe`, no identity                            | none                                 | Rune press                                           |
| match ending, banner, MVP                | `adopt_closeout`, adopted_partial, coverage **unobserved so far** | latch feed           | SPACE and replay (Chrono on) or SPACE (no verified victory) |
| progression, results                     | `adopt_closeout`, adopted_partial, coverage partial so far | latch feed                  | as above                                             |
| final summary                            | `adopt_closeout` or `hold_for_operator`; coverage is final here | per section 6          | everything unless section 6 allows it                |
| match found, map loading                 | `next_match_wait`, no match to adopt              | the existing next-match wait         | Rune, replay, SPACE                                  |
| hero selection                           | `hold_for_operator` until the evidence is complete; then `next_match_wait` with one guarded Confirm (section 13) | `hero_confirm` once, offline model only | Rune, replay, SPACE |
| lobby                                    | `hold`                                            | (phase E) Start, only if solo verified | any Start click                                    |
| chrono event page                        | `hold_for_operator`                               | none                                 | everything                                           |
| blessing shop overlay                    | `protective_hold`                                 | none                                 | everything                                           |
| unknown                                  | `hold`; stop after the existing 120 s limit       | none                                 | everything                                           |
| conflict                                 | `protective_hold`; **stop after more than 10 s of continuous conflict** (section 13) | none | everything                              |

A fully managed match is never gated: once the machine has armed normally it returns `managed` and the existing runtime flow applies unchanged. A preparation screen after an adopted match starts a **new** fully managed match.

Pause: see section 13. `resume()` mirrors the runtime's resume block (all three timers restart; an active ChronoFlow turns the pause into a stop); identity, counters and the latch are kept. Resume never clears a stop.

## 3. Adopting combat: Rune states

The history before adoption is unknown, so **a Rune that is already active or cooling down is never counted as something this run pressed or had acknowledged** (`counts_as_acknowledged` is always false).

| Visible Rune | Run length   | Ability   | Decision                                                                     |
|--------------|--------------|-----------|------------------------------------------------------------------------------|
| unknown      | any          | any       | observe; never press on an unknown Rune state; no identity is claimed         |
| any known    | under 2      | any       | observe; not stable                                                           |
| active       | 2 or more    | any       | observe; pressed earlier by an unknown cause; no press, no retry              |
| cooldown     | 2 or more    | any       | observe; wait until ready; the first press afterwards is attempt 1            |
| ready        | 2 or more    | blocked   | observe; the existing stun recovery rules apply                               |
| ready        | 2 or more    | unknown   | observe; not positive evidence that a press would register                    |
| ready        | 2 or more    | clear     | **may press**; attempt 1 under the normal acknowledgement rule                |

After adoption the counters start at zero (attempts, acknowledged, interrupted, completed matches, claims). A first press acknowledged later is counted normally; nothing before it is. If the Rune state disappears afterwards the machine stops pressing and keeps the identity.

## 4. Identity, verified victories and fully managed matches

| Match              | Victory verified (runtime's two-frame rule) | Report                              | verified_victories | fully_managed_matches |
|--------------------|---------------------------------------------|-------------------------------------|--------------------|-----------------------|
| armed at preparation | yes                                       | `fully_managed`                     | 1                  | 1                     |
| adopted            | yes                                         | `adopted_partial_verified_victory`  | 1                  | **0**                 |
| adopted            | no                                          | `adopted_partial`                   | 0                  | 0                     |

An adopted match can never become fully managed, however it ends. A verified victory is recorded either way, so a victory seen at the end of an adopted match is not lost.

## 5. Protective behavior

| Situation                        | Behavior                                                                                         |
|----------------------------------|--------------------------------------------------------------------------------------------------|
| Defeat or draw observed          | terminal stop (needs a detector, see section 8; the machine takes a flag)                         |
| Closeout lasting 90 s              | terminal stop, **whether or not** a victory was verified (the runtime's rule); this also bounds every operator hold in a closeout |
| Navigation before a verified victory | blocked: SPACE and replay stay gated until the victory is verified                          |
| Conflicting evidence             | `protective_hold`; terminal stop after more than 10 s of CONTINUOUS conflict (offline design only); any other sample, unknown and loading frames included, ends the run |
| Focus loss                       | terminal stop, in every state; no resume without a new machine and a fresh assessment             |
| Nothing adopted in 120 s         | terminal stop (the existing limit, counted from the start or the last resume)                     |
| Pause                            | resume keeps identity, requires a fresh settle                                                    |

A terminal stop is sticky: later good inputs change nothing.

## 6. Chrono Rush priority for partial post-match starts

**Coverage** (`full`, `partial`, `unobserved`, `n/a`) is evidence about how much of the card window the run actually saw, and it is **never inferred from the first post-match screen**. The card appears only on `progression` and `results` frames (recordings: 1.7 to 4.0 s into the results flow) and the latch needs two consecutive claimable samples there. The classifier's `WindowTracker` declares **full** only when the run began at the start of the window (an early screen, or it watched the match end from combat), saw at least two card-screen samples, saw nothing break continuity (no sampling gap over 2.5 s, no pause, no unknown, conflict or overlay frame after the first card-screen sample) and then saw the window end. **Partial**: some card screens seen, but not provably all (a start on progression or results, or a break in continuity). **Unobserved**: no card screen was seen (a start at the summary, or an early start that jumped past the card screens). The value is evidence so far and is final at the summary.

- Before the summary, with Chrono on, an **adopted** match feeds the latch first and **blocks SPACE and replay** until the reward latches or the summary arrives (the recordings show the flow still ends without SPACE).
- Summary with the reward **latched**: the normal Chrono claim flow; replay blocked.
- Summary with Chrono on, no latch and coverage **partial or unobserved**: **`hold_for_operator`** (`chrono_window_partial` or `chrono_window_unobserved`).
- Summary with Chrono on, no latch and coverage **full**: the normal closeout, then a guarded replay.
- Chrono off: a guarded replay needs a verified victory **and** an active One More Round button; SPACE needs a verified victory.

Existing Chrono code (latch, `ChronoFlow`, SPACE rules) is untouched.

## 7. A lobby detector independent of `WAVE_CHRONO` (proposal, measured)

`scripts/lobby_detector.py` reads only the six lobby templates from `chrono_templates.npz`, which **ships in every build** (`build.ps1` and both workflows copy and verify it), so the lobby can be recognized with Chrono off. It uses the same templates, boxes, masks and thresholds as `ChronoDetector` (a test pins the thresholds in both files) and so gives the same answer. It does not search for the reward card, read the event page or look for the reward popup.

Modes: `exact` (whole frame to 1280x720, identical pixels to Chrono), `crops` (only the lobby boxes), `auto` (crop prefilter that only rejects below 0.60, then exact decides). Crop scores differ from exact by up to 0.10 (0.20 for team_solo) on the recordings, so crops never accept a lobby.

**Measured on the two Nov 28 recordings (385 samples, 11 lobby frames; dev machine):**

| Detector                         | Median ms per frame | Max ms | Mismatches against Chrono |
|----------------------------------|---------------------|--------|---------------------------|
| Chrono full classify (today)     | 3.5 to 3.6          | 8.3    | n/a                       |
| Lobby, exact                     | 1.6                 | 2.3    | 0                         |
| Lobby, auto (recommended)        | **0.12**            | 2.5 (a lobby frame) | 0                 |

Real lobby frames score between 0.805 and 0.99 on the weakest lobby template (median 0.987): **one frame sits 0.005 above the 0.80 threshold**, the same razor-thin margin seen on the Kingpin reward card, so lobby recognition on a darkened or overlaid lobby is fragile.

**Cost estimate for startup:** replacing the Chrono call the shadow makes on unknown frames with the lobby detector cuts it from about 3.3 ms to about 0.12 ms median, and for sessions with Chrono **off** adds about 0.12 ms where the lobby was not evaluated at all (about 0.03% of a 500 ms tick). With Chrono on the event page would still need the Chrono call or a similar read-only event check.

**Not verified by this detector (needed):** Nightmare 1 versus another difficulty (the template is the word "Nightmare"; the level digit is not read), Start button active versus searching or disabled, the lobby under the MATCH FOUND! overlay or popups, the 16:10 profile (the boxes are 16:9).

## 8. Recognition gaps

1. **Defeat and draw screens**: no detector, no evidence. Until one exists the only protection is that nothing navigates without a verified victory and the 90 s closeout stop.
2. **Start button state and difficulty digit** (lobby Start, phase E).
3. **MATCH FOUND! over the lobby** for its whole duration (acknowledgement design, phase E).
4. **Boss-phase combat** reads unknown unless the guarded boss path is on; adoption mid-boss then holds.
5. **Hero selection**: the existing hero check clicks Confirm; an unattended start there is a new situation.
6. **16:10** and non-default window layouts for the lobby detector.

## 9. Tests (offline, no runtime)

`tests/test_startup_adoption.py` (50): each start state, the Rune matrix (every combination of 5 states, 4 run lengths and 3 ability states), adoption in active and cooldown, identity and victory counters, protective behavior (defeat, focus loss in six states, conflict bound and reset, closeout and startup limits, pause and resume, sticky stop), Chrono priority (coverage at each start, latched summary, operator hold, full coverage, Chrono off), two journeys, determinism (same inputs give the same decisions and trail), and import purity (classifier and dataclasses only; the runtime imports neither module).

`tests/test_lobby_detector.py` (18): decisions on synthetic lobby frames and their variants, parity with `ChronoDetector` in all three modes and at 1080p, independence from Chrono (loads from a bundle holding only the six arrays, imports nothing from settings or the runtime), validation.

**Mutation checks:** 33 deliberate defects (a Rune press while active, cooling down, blocked, unstable or unknown; an acknowledgement claimed; an adopted match counted as fully managed; focus loss, defeat or conflict ignored; a stop that is not sticky; a removed closeout or startup limit; resume clearing a stop; removed Chrono navigation blocks or coverage hold; managed matches gated; a missing hero approval; replay without a verified victory or an active button; Start not gated on solo; loosened lobby or solo thresholds; removed margin; a too-strict prefilter; a dropped lobby marker; ignored solo markers; a loader that accepts a missing template) are all caught. The first round let two survive (an effectively equivalent blocked-ability branch, and Start gating on solo) and tests were added for both.

Suite: 568 tests passing on the development machine.

## 10. What wiring phase D would need (not done)

Map the runtime's existing values to `Inputs`: `victory_verified` from `victory_observed`, `latch_available` from `chrono_latch.available`, `replay_button_active` from the replay template hit, `ability` from the existing ability observation, `rune_run` from the observer, `focus_ok` from the foreground check, `chrono_enabled` from the setting. First step would be to extend the shadow rows with the machine's decision (still observation only), then a golden-equivalence run like phase C, and only then any action, one state at a time, each with its own approval.

## 11. Open decisions for the PM

Round 1 items 1 (coverage), 2 (hero Confirm), 3 (conflict bound) and 6 (pause) were resolved by PM direction and are implemented offline in section 13. Still open:

1. **SPACE blocked while an adopted match is in the card window with Chrono on:** accepted? A results screen that needs SPACE costs 20 s, then an operator hold, then the 90 s closeout stop (section 13). Option: allow SPACE after the window has been watched in full with no latch for a minimum dwell; not implemented.
2. **Defeat and draw evidence** is a precondition for any live adoption of a closeout.
3. **A Nightmare 1 reader** is a precondition for any live hero Confirm; the existing check verifies Thor and the Confirm button only.
4. **New offline-design numbers:** 20 s protected results limit and 10 s hero acknowledgement limit (the 10 s conflict bound was accepted for offline design).

## 12. Limitations

Dev-machine, offline: the machine is verified against synthetic sequences and the classifier, and the lobby detector against two recordings of one account and one layout; no live run, no gaming-PC timing, no defeat data. The inputs it assumes (verified victory, latch, button, ability state) are the runtime's existing values, not yet read from a real adoption.

## 13. Refinements (round 2, offline)

Applied to the pure machine, the classifier, the advisory shadow rows and their tests; the only runtime edit is one observation-only line (below). Frozen RC3 and all gameplay behavior are unchanged.

**13.1 Coverage in all reporting.** `Assessment.window_coverage` (`n/a`, `unobserved`, `partial`, `full`) and `window_began` (`from_match`, `early`, `late`, `summary`) replace the earlier boolean. The classifier's summary proposal, the adoption plan flag `chrono_window`, the machine's decisions and the shadow's `startup assessment` and `startup summary` rows (`chrono_window=`) all use it. A change of coverage is written into the row key. The tracker's value for each start (Chrono on):

| Sequence                                                      | Coverage at the summary |
|---------------------------------------------------------------|-------------------------|
| MVP, MVP, results x3 (no gap), summary                        | full                    |
| MVP only, any length                                          | unobserved              |
| MVP, one results sample, summary                              | partial                 |
| results x3, summary (a late start)                            | partial                 |
| summary only                                                  | unobserved              |
| combat, match ending, MVP, results x2, summary                | full                    |
| any of the full sequences with a pause or a gap over 2.5 s inside the window | partial   |
| unknown, conflict or overlay frame after the first card sample | partial                |
| unknown frames before the first card sample                   | full (they cannot hide a card) |

**13.2 Guarded hero-selection Confirm (model only).** The future action `hero_confirm` is offered only when all of these hold: verified Thor, verified Nightmare 1, an active Confirm button with no Cancel visible, safe focus (a focus loss stops every state). It is offered **once**: after the click is recorded it is blocked for good, an acknowledgement (Thor + Cancel) hands back to the next-match wait, and no acknowledgement within 10 s is a terminal stop. Missing evidence holds for the operator and names what is missing. Source finding: **the existing hero check reads the Thor portrait and the Confirm/Cancel button only; its log line says "Nightmare 1" but no template on that screen reads the difficulty.** So today the Nightmare 1 input would always be false and a startup at hero selection holds for the operator; a Nightmare 1 reader (new evidence and a new detector) is a precondition for any live Confirm.

**13.3 Conflicts, unknown and loading frames.** The 10 s bound (offline design only) is on CONTINUOUS conflicting evidence: any other sample ends the run and resets the timer, and the decision reports `conflict_seconds` for the current run. Unknown frames are accounted separately (`unknown_seconds`, informational) and loading screens are their own state; neither counts as conflict. Flapping between conflict and unknown is not caught by the conflict timer but is bounded by the existing 120 s startup limit while nothing is adopted (tested).

**13.4 Chrono-protected partial closeouts.** An adopted match in the card window, Chrono on, no latch: latch feed first; SPACE and replay held.

| Results behavior | Result |
|------------------|--------|
| Advance by themselves, no card | at the summary `hold_for_operator` (`chrono_window_partial`), never a navigation; the 90 s closeout limit then stops the session |
| Advance by themselves, reward latched in the window | at the summary the normal Chrono claim flow; a ChronoFlow then owns input |
| Need SPACE, no card | SPACE held; after 20 s `hold_for_operator` (`results_not_advancing`; a manual SPACE is acceptable); the 90 s closeout limit stops the session |
| Need SPACE, reward latched | SPACE allowed after a verified victory; no operator hold |
| Operator presses SPACE at the hold | the summary decision follows (partial coverage: hold for the operator) |

With Chrono off the victory rule applies (SPACE only after a verified victory) and the 90 s limit bounds a screen that never advances. Fully managed matches are never held.

**13.5 Pause and resume aligned with the runtime (source).** The runtime's resume block sets `arm_since = resumed` (always), `closeout_since = resumed` (if set), `next_since = resumed` (when waiting for the next match), discards the observation streaks and the latch streak (the latch and every counter are kept), and a pause that finds a ChronoFlow active stops with "Chrono Rush sequence interrupted by pause; inspect current screen". The machine's `resume()` mirrors this: the three timers restart (the earlier "only while nothing is adopted" rule was wrong), identity and coverage inputs are kept, the observer's `note_pause()` discards the settling window and marks a pause inside the card window as a break in continuity, and an active ChronoFlow turns the pause into a terminal stop. The closeout limit also matches the runtime: 90 s from the closeout start, **unconditional** (the earlier "unless a victory is verified" was wrong). A next-match limit (120 s) was added from the same source.

**13.6 Shadow hook (the one runtime edit).** `startup_shadow.note_pause()` is called after the runtime's own resume bookkeeping, only when the shadow is on. Without it a short pause (under 2.5 s) would not show as a gap and a pause inside the card window could be reported as full coverage. Golden equivalence over the 17 startup scenarios (shadow off and on) still holds, and three new scenarios (undisturbed window, pause inside it, pause before it) are checked on versus off.

**13.7 Tests and mutation checks.** Suite: 638 passing (568 before). New or changed: coverage tracker and reporting (17 classifier, 9 shadow), hero Confirm (12), conflict accounting (8), protected closeouts (11), pause and resume (11), plus updated expectations. 31 deliberate defects in this round's logic (coverage inferred without evidence, continuity ignored, pause or gap not breaking the window, an early start declared full, a late start counted as early, partial passing the summary, hero Confirm without Thor, Nightmare 1 or the Cancel check, a repeated Confirm, a removed acknowledgement limit, a conflict run that never ends, resume keeping any of the three timers, a pause ignoring an active ChronoFlow, a closeout limit conditional on victory, a removed next-match limit, no operator hold or no SPACE block in a protected window, gameplay returning during a flow, a shadow that ignores a pause, a removed runtime hook) are caught. Two survive because they are equivalent in effect: the tracker's explicit pause flag duplicates the gap rule (a pause also clears the previous timestamp), and coverage in the shadow's row key never changes alone in a real flow. The first round let one real gap through (gameplay returning during a ChronoFlow) and a test was added.

**13.8 Cost.** Unchanged in practice: the coverage tracker adds nothing measurable (the shadow's assessment is 4.2 microseconds per tick before and after); no new image work.
