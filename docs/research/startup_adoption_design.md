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
- Summary with Chrono on, no latch and coverage **partial or unobserved**: **`hold_for_operator`** (`chrono_window_partial` or `chrono_window_unobserved`). *(Superseded for S1c on the branch: an UNOBSERVED window with no card seen now proceeds; a partial window and a seen card still hold. The machine default is unchanged. See section 15.7.)*
- Summary with Chrono on, no latch and coverage **full**: the normal closeout, then a guarded replay.
- Chrono off: a guarded replay needs a verified victory **and** an active One More Round button; SPACE needs a verified victory.

Existing Chrono code (latch, `ChronoFlow`, SPACE rules) is untouched.

## 7. A lobby detector independent of `WAVE_CHRONO` (proposal, measured)

`scripts/lobby_detector.py` reads only the six lobby templates from `chrono_templates.npz`, which **ships in every build** (`build.ps1` and both workflows copy and verify it), so the lobby can be recognized with Chrono off. It uses the same templates, boxes, masks and thresholds as `ChronoDetector` (a test pins the thresholds in both files). It does not search for the reward card, read the event page or look for the reward popup.

**It is difficulty-agnostic (section 14).** `lobby` needs the event icon, the `BLOOD HUNT` mode name and the idle `START` button; `solo_verified` adds the party and matchmaking markers (`TEAM 1/4`, auto-fill off). The shipped difficulty label template reads "NIGHTMARE 1", so it is scored only as information after the decision (`calibrated_label`) and never required. `matches_chrono()` adds the label back and reproduces `ChronoDetector` exactly (tested on synthetic frames and on the recordings).

Modes: `exact` (whole frame to 1280x720, identical pixels to Chrono), `crops` (only the lobby boxes), `auto` (crop prefilter that only rejects below 0.60, then exact decides). Crop scores differ from exact by up to 0.10 (0.20 for team_solo) on the recordings, so crops never accept a lobby.

**Measured on the two Nov 28 recordings (385 samples, 11 lobby frames; dev machine):**

| Detector                         | Median ms per frame | Max ms | Mismatches against Chrono |
|----------------------------------|---------------------|--------|---------------------------|
| Chrono full classify (today)     | 3.5 to 3.6          | 8.3    | n/a                       |
| Lobby, exact                     | 1.6                 | 2.3    | 0                         |
| Lobby, auto (recommended)        | **0.12**            | 2.5 (a lobby frame) | 0                 |

A later run on a busier machine gave 5.8 / 2.2 / 0.21 ms (full Chrono, exact, auto): the ratios hold. The difficulty-agnostic verdict (event icon, mode name, Start) accepted **the same 11 lobby frames** (10 solo) as Chrono and differed on none of the 385 samples, because every recorded lobby is Nightmare 1; the recordings cannot show behavior at another difficulty.

On the 11 accepted frames the weakest template is the **event icon**: minimum 0.805, median 0.987 (one frame sits 0.005 above the 0.80 threshold, the same razor-thin margin seen on the Kingpin reward card). `BLOOD HUNT` scores at least 0.987, `START` at least 0.998 and the calibrated label at least 0.999. Lobby recognition on a darkened or overlaid lobby is fragile through the event icon, not through the difficulty.

**Cost estimate for startup:** replacing the Chrono call the shadow makes on unknown frames with the lobby detector cuts it from about 3.3 ms to about 0.12 ms median, and for sessions with Chrono **off** adds about 0.12 ms where the lobby was not evaluated at all (about 0.03% of a 500 ms tick). With Chrono on the event page would still need the Chrono call or a similar read-only event check.

**Not verified by this detector (needed):** the lobby at any other difficulty (no frames), whether the `START` template (an idle light button with dark text) can match an unactionable button (searching, disabled), the lobby under the MATCH FOUND! overlay or popups, parties other than solo, the 16:10 profile (the boxes are 16:9). It does not read or claim a difficulty.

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
3. ~~A Nightmare 1 reader is a precondition for any live hero Confirm.~~ **Withdrawn (section 14):** the game keeps the user's selected difficulty and no difficulty reader is required; the existing Thor portrait and Confirm/Cancel evidence is the basis of a guarded Confirm. Frames at other difficulties are still needed to check the existing recognition (section 14.5).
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

**13.2 Guarded hero-selection Confirm (model only; the Nightmare 1 requirement in the first version of this paragraph was withdrawn, see 14.2).** The future action `hero_confirm` is offered only when all of these hold: a verified Thor portrait, an active Confirm button with no Cancel visible, safe focus (a focus loss stops every state). It is offered **once**: after the click is recorded it is blocked for good, an acknowledgement (Thor + Cancel) hands back to the next-match wait, and no acknowledgement within 10 s is a terminal stop. Missing evidence holds for the operator and names what is missing. Source finding: **the existing hero check reads the Thor portrait and the Confirm/Cancel button only; its log line says "Nightmare 1" but no template on that screen reads the difficulty.** That evidence is enough for the guarded Confirm; no difficulty is required.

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

## 14. Difficulty-agnostic startup and diagnostic containment (2026-11-30)

**14.1 Shadow pause-hook containment.** Defect (demonstrated on `c895ed0`): `startup_shadow.note_pause()` was the one shadow call without exception handling, and an exception raised there escaped the pause block and **crashed the whole run**, not just the shadow. It is now wrapped like every other shadow operation: the exception type is logged once (`startup shadow disabled: <ExceptionType>`), the shadow is switched off, and the normal resume sequence continues; only `Exception` is contained, as with the other hooks.

Evidence: `tests/golden_pause_equivalence.json` was taken from the runtime **before** the fix and covers seven pause scenarios (a pause during an unknown startup, after arming, with a pending Rune, in the closeout, during an active ChronoFlow, two pauses, one long pause). With shadow OFF, shadow ON, and shadow ON with `note_pause()` raising, **key presses, clicks, sample rows, action rows (other than the shadow's own `startup` rows), counters, termination text and the clock times at which each pause started and ended are identical** to the golden (the failing hook was injected with seven exception types). Also tested: the failure is reported once, a second pause does not call the disabled shadow again, the hook is never called with the shadow off, an active ChronoFlow plus a pause stops before the hook (the runtime's own stop), and the hook runs exactly once per resume when healthy. 15 tests; the five mutations of the fix (the unprotected call restored, a narrower or broader `except`, no report, no switch-off) are all caught.

**14.2 Any Nightmare difficulty.** Nightmare 1 is the current acceptance configuration, not a restriction. Startup preserves the difficulty already selected in the game: it never selects, resets or changes it, never requires a particular one, and never claims one was verified unless a reader actually recognized it (none exists). `Decision.difficulty` is `not_read` unless a recognized value is passed in; decisions are identical for any value (tested over every start state, with Chrono on and off).

Source audit of what the existing recognition assumes:

| Template                                   | Reads                                  | Sensitivity to another difficulty digit (simulation) |
|--------------------------------------------|----------------------------------------|------------------------------------------------------|
| Lobby label (`nightmare`, Chrono bundle)   | "NIGHTMARE **1**" (the digit is 5.8% of the width of a 69x17 px crop) | blanked 0.953, shifted 0.967, inverted 0.837, replaced by a wide bright block **0.793** against the 0.80 threshold |
| Hero-selection marker (`post_hero_mode`)   | "BLOOD HUNT-NIGHTMARE **1**" (the digit is 1.4% of its width)         | at least 0.975 for every variant against the 0.85 threshold |
| `BLOOD HUNT`, `START`, `TEAM 1/4`, event icon | no difficulty                       | not applicable |

`docs/research/difficulty_label_sensitivity.py` produces these numbers. They are a **simulation on the shipped templates, not evidence from another difficulty**: the hero-screen marker is almost certainly unaffected, while the small lobby label could fall below its threshold for some digits. The existing `ChronoDetector.lobby` test requires that label, so its answer is Nightmare-1-calibrated; the Chrono flow (the hand-off from the claim to the lobby) is unchanged by this work.

Design changes:

- **Hero Confirm model:** evidence is a verified Thor portrait and an active Confirm button with no Cancel visible (the runtime's existing checks), safe focus, one bounded click, acknowledgement by Thor + Cancel; the acknowledgement timer starts only after an actual click. No difficulty input exists.
- **Lobby Start (phase E, not built):** verified Blood Hunt mode, an actionable Start control, an appropriate party and matchmaking state (solo, auto-fill off), safe focus and input conditions, one bounded click, `match_found` or `map_loading` as the acknowledgement, and the difficulty policy. The lobby detector's `lobby` verdict no longer includes the label.
- **Classifier and shadow text** carry the policy and never name Nightmare 1 as a requirement. The classifier now also accepts an observation that has only `lobby` and `solo_verified` (the standalone detector's), so the shadow could later use the difficulty-agnostic detector without touching Chrono.
- **Not changed (limitations):** the shadow still builds its lobby verdict from the Chrono detector, so at another difficulty a lobby might read `unknown` and the startup would hold, which is safe. The runtime's hero-confirmation log line, `Thor + Nightmare 1 + CONFIRM`, claims a verification the check does not perform; changing it would alter an existing action row, so it is left for a separately approved change.
- **Automatic difficulty selection** is a possible future option, off by default so that the game's selection is preserved; it is not designed or implemented here.

**14.3 Defeat and draw gate.** `Inputs.defeat_handling_available` (default False; no detector exists) gates unattended post-match adoption: an adopted closeout may observe (latch feed) but offers no navigation action (SPACE advance, the Chrono claim flow, replay), reports `Decision.gates = ("defeat_draw_handling",)` and blocks `navigation`. Combat adoption, fully managed matches, operator holds and every stop are unaffected. The behavior tests model the future detector as present; the gate itself has 7 tests.

**14.4 Phase D decisions preserved (all tested).** Coverage is full, partial or unobserved evidence; incomplete coverage holds for the operator; 20 seconds never advances SPACE (the protected-results warning only asks the operator; the 90 s closeout limit still stops); the 20 s and 10 s values and the 10 s conflict bound are unchanged offline-design values; the hero acknowledgement timer starts only after a real Confirm click; defeat and draw handling is required before unattended post-match adoption; `adopted_partial` identity and unknown Rune history are kept with nothing invented; pause and resume, focus loss, the 90 s and 120 s timeouts and the protective stops are unchanged.

**14.5 Remaining evidence from the gaming PC** (none blocks this offline work):

1. Frames of the **lobby and hero-selection screens at other Nightmare difficulties** (at least two), to measure the label and marker scores and to confirm `BLOOD HUNT`, `START`, the event icon and the Thor portrait are unaffected.
2. **Start button states** (idle, searching, disabled) and whether the `START` template can match any but the idle one.
3. The full **MATCH FOUND! overlay** over the lobby.
4. **Defeat and draw screens** (the gate stays closed without them).
5. Whether the **results screen ever needs SPACE** to advance (the 20 s protected design assumes it might).
6. Party states other than solo, if the user may farm in a party.

**14.6 Tests.** Suite: 688 passing (638 before): pause containment 15, lobby difficulty-agnostic 9, classifier difficulty policy 5, machine difficulty-agnostic 8, gate 7, preserved decisions 6, plus updated expectations. 24 deliberate defects of this round (the pause hook unprotected, narrower or broader, unreported, never switching the shadow off; the lobby or solo verdict requiring the label; `matches_chrono` forgetting it; the hero Confirm requiring a recognized difficulty; decisions depending on the difficulty value; a difficulty claimed by default; a difficulty-changing action; Nightmare 1 back in the requirements; a policy that selects a difficulty; a classifier needing Chrono-only fields; the gate disabled, defaulting on, keeping the claim flow or not reported; the hero timer starting before the click; SPACE after 20 s; changed design values) are all caught.

## 15. First input-capable transition and the Chrono architecture (2026-12-01)

**15.1 Architecture clarification.** Chrono Rush is an intermittent event (Friday to Sunday). The core bot (matches, Rune, replay, startup, smelting, the Arcana Store) must work whether or not it is running, and the reward workflow takes priority only when a reward could be collected. The machine now says so explicitly: `collecting = the Chrono setting is on AND (the event is not known to be inactive OR a reward is already latched)`. `chrono_event` is `active`, `inactive` or `unknown`; **unknown is never treated as inactive**; a **latched reward is never skipped**; and screen coverage counts only if the runtime's latch feed was actually running (`latch_feed_active`). Today `inactive` comes only from the user (the Chrono setting off).

**Lobby recognition no longer depends on the event.** The standalone lobby detector required the Chrono **event icon**, so it would have failed whenever no event is running. Measured on the recordings, the icon is also the **least stable** lobby template: 0.000 on the frame where a live-event lobby first fades in (75.5 s) and 0.796 to 0.805 at its edges. The lobby verdict is now the mode name and the idle Start button (`BLOOD HUNT`, `START`, both at least 0.987 on every accepted frame), with the party markers for the solo verdict. The icon (and the difficulty label) are scored afterwards as information: an icon seen is evidence that an event is live; **an absent icon proves nothing**, so no "inactive" is inferred from it. The verdict accepts 14 recorded frames against Chrono's 11 (the same 11 plus three edge frames) and nothing else in 385 samples; `matches_chrono()` still reproduces the Chrono detector exactly. Whether a lobby outside an event period looks the same is **needed gaming-PC evidence**.

**15.2 The first transition: a guarded One More Round click at a final summary** (`scripts/startup_adopter.py`, setting `WAVE_STARTUP_ADOPT`, **default OFF**). It is the safest first input because the runtime already clicks this button in its own flow and it needs no Rune state. All of these must hold:

| Guard                              | How |
|------------------------------------|-----|
| The final summary is stable **as its own state** (S1b) | at least three fresh, consecutive `final_summary` samples spanning at least 1.0 s; results, progression, MVP, unknown, conflict, a gap over 2.5 s, a pause or a focus loss restart the count. The classifier's family-wide stability is NOT used: it let progression and results samples satisfy the guard (S1 clicked on the first summary sample) |
| A verified victory                 | the runtime's own rule, two consecutive frames with the victory header; a defeat or a draw has none |
| The button is active               | the runtime's template check, evaluated only on a stable verified summary |
| No Chrono reward could be bypassed | the Chrono setting off (nothing is collected); with it on the bot **never** adopts from a summary, because while unarmed it does not run the latch feed, so no coverage counts *(S1b behavior; superseded for S1c, section 15.7)* |
| One bounded click                  | one per session (`clicked_at`); afterwards the runtime's own rules for an unacknowledged replay apply |
| Safe input                         | the click goes through the runtime's `click_local` and `safe_input` (focus, geometry, mouse button, 0.75 s tick age); a refusal aborts like the runtime's own replay preflight |
| Pause, focus, stop, timeouts       | the runtime's own; a pause also clears the adopter's victory streak and settling window (contained) |

After the click the runtime sets the same state as after its own replay (`waiting_next`, `next_since`, the hero checks): the existing hero confirmation, preparation and arming follow unchanged. **An adopted replay is counted as `adopted replays`, never as a match or a victory** (the replay row keeps its legacy `original template score=` phrase and ends `[adopted_partial; startup adoption; ...]`). Rows `startup adopt_decision` (de-duplicated, capped at 40) record each decision. Every other proposal of the adoption machine (combat, hero, lobby) stays inert.

**Defeat and draw (judgement for the PM to confirm).** No defeat or draw detector exists. The machine's defeat/draw gate is treated as satisfied here only because the transition requires **positive** victory evidence (the victory header, twice), the same protection the normal replay relies on. If the PM wants a detector first, set `defeat_handling_available` to False in the adopter: the gate then removes the click and everything else stays.

**15.3 Evidence.** `tests/golden_adopt_equivalence.json` was taken from the runtime **before** the wiring (via `git stash`) over 17 scenarios. With the setting off or unset every scenario matches it exactly, pause timings included. With it on: 36 tests cover the click (once, only the click and its bookkeeping differ, no key press), every guard (Chrono on with an unknown event, a card in the results, no victory header, no active button, a flickering summary, focus loss, stop, pause, a held mouse button), the Chrono setting and event matrix (a 72-combination machine matrix plus adopter-level cases), and containment (a failing adopter or pause hook changes nothing and switches adoption off). 21 of 23 deliberate defects of the new logic are caught (two survive as redundant guards: the provider check already prevents a second click, and the runtime's earlier `waiting_next` handling already excludes that branch). Cost: the adopter takes about 7 microseconds per tick; the button check runs only on stable verified summary frames, which the runtime already evaluates every tick in its own closeout. Suite: 802 tests.

**15.4 Next transitions, one at a time (not built).**

| Next | Scope | Needs |
|------|-------|-------|
| Join the next-match wait | at match found, loading or hero selection while unarmed, enter the runtime's existing `waiting_next` so its existing, guarded hero Confirm (Thor portrait, Confirm without Cancel; the selected difficulty is never read or changed) runs | the same mocked regression style; evidence that the hero marker holds at other difficulties |
| Mid-match adoption | arm a controller mid-combat on a stable, visible Rune state with every counter at zero, tagged `adopted_partial` | a runtime arm variant, mocked Rune scenarios (ready, active, cooldown, unknown), the stun and pause protections |
| Lobby Start | one bounded click on an idle Start button with an acknowledgement | evidence that idle, searching and disabled can be told apart, the MATCH FOUND overlay, party states |

**15.5 Interaction with other input.** The input arbiter (`scripts/input_arbiter.py`, section 3 of `arcana_store_audit.md`) is designed but not yet wired. The first transition cannot conflict with a pending Rune action, the closeout or a Chrono flow: it only acts while the bot is unarmed and not waiting for a next match, when none of them exists. Wiring the arbiter becomes necessary with the second input-capable controller.

**15.6 Open decisions for the PM.** (1) The defeat/draw judgement above. (2) Whether `inactive` should also be derivable (an optional setting `auto`/`inactive`, or evidence from lobby frames outside an event period); a calendar can only be a hint. (3) A supervised Windows test of this transition (`docs/STARTUP_ADOPT_SUPERVISED_TEST.md`): the CI artifacts of the branch are development builds only; none has been delivered.

**15.7 Status note (2026-12-02): S1c supersedes the Chrono-on hold; history above kept.** S1b (`b6f5954`, installed) holds for the operator on a summary when the Chrono setting is on and no reward could have been watched. S1c (branch only, no artifact) sets the machine's `proceed_if_unobserved` flag in the adopter: an unobserved window with no card seen replays once (logged `chrono_window_unobserved`), while a seen card, a latched reward, an active flow and partial coverage still hold. The machine default (`False`) is unchanged. Nothing in this document's other statements about live behavior has been run on the gaming PC for S1b. Both behaviors are pinned at runtime level in `tests/test_startup_runtime_chrono_matrix.py`.
