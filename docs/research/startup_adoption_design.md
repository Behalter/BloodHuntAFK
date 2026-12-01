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
| match ending, banner, MVP                | `adopt_closeout`, adopted_partial, coverage full  | latch feed                           | SPACE and replay (Chrono on) or SPACE (no verified victory) |
| progression, results                     | `adopt_closeout`, adopted_partial, coverage partial | latch feed                         | as above                                             |
| final summary                            | `adopt_closeout` or `hold_for_operator`, coverage none | per section 6                   | everything unless section 6 allows it                |
| match found, map loading                 | `next_match_wait`, no match to adopt              | the existing next-match wait         | Rune, replay, SPACE                                  |
| hero selection                           | `next_match_wait`, **requires approval**          | the existing next-match wait         | Rune, replay, SPACE; the existing hero Confirm click is a new unattended situation |
| lobby                                    | `hold`                                            | (phase E) Start, only if solo verified | any Start click                                    |
| chrono event page                        | `hold_for_operator`                               | none                                 | everything                                           |
| blessing shop overlay                    | `protective_hold`                                 | none                                 | everything                                           |
| unknown                                  | `hold`; stop after the existing 120 s limit       | none                                 | everything                                           |
| conflict                                 | `protective_hold`; **stop after 10 s**            | none                                 | everything                                           |

A fully managed match is never gated: once the machine has armed normally it returns `managed` and the existing runtime flow applies unchanged. A preparation screen after an adopted match starts a **new** fully managed match.

Pause: `resume()` clears the settling window and the conflict timer, keeps the identity and coverage, and (only while nothing is adopted) restarts the 120 s clock, an assumption to confirm against the runtime's own `arm_since` handling. Resume never clears a stop.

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
| No victory ever verified in a closeout | terminal stop after the existing 90 s limit: "possible defeat or draw"                     |
| Navigation before a verified victory | blocked: SPACE and replay stay gated until the victory is verified                          |
| Conflicting evidence             | `protective_hold`; terminal stop if it lasts more than 10 s (new bound, needs approval); a conflict that clears resets the timer |
| Focus loss                       | terminal stop, in every state; no resume without a new machine and a fresh assessment             |
| Nothing adopted in 120 s         | terminal stop (the existing limit)                                                                |
| Pause                            | resume keeps identity, requires a fresh settle                                                    |

A terminal stop is sticky: later good inputs change nothing.

## 6. Chrono Rush priority for partial post-match starts

**Coverage** describes how much of the card window the run saw. The card appears on a late `results` sub-screen (recordings: 1.7 to 4.0 s into the results flow), so: starting at match ending, banner or MVP is **full**; at progression or results **partial**; at the final summary **none**; a match this run watched end from combat is **full**.

- Before the summary, with Chrono on, an **adopted** match feeds the latch first and **blocks SPACE and replay** until the reward latches or the summary arrives (the recordings show the flow still ends without SPACE).
- Summary with the reward **latched**: the normal Chrono claim flow; replay blocked.
- Summary with Chrono on, no latch and coverage **partial or none**: **`hold_for_operator`** (PM decision 1, applied to partial coverage as well; see open decision 1).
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

1. **Coverage versus the shadow's `window_observed`.** The accepted shadow treats any post-match state before the summary as "window observed"; this design is stricter (starting at progression or results is **partial** and holds at the summary). Align the classifier to the stricter rule?
2. **Hero selection start:** allow the existing hero Confirm click in an unattended start, or hold for the operator?
3. **Conflict bound:** 10 s before a terminal stop (new number).
4. **SPACE blocked while an adopted match is in the card window with Chrono on:** accepted? (Recordings suggest flows end without SPACE, not verified on this account's timing.)
5. **Defeat and draw evidence** is a precondition for any live adoption of a closeout.
6. Pause assumption: a pause restarts the 120 s startup clock only while nothing is adopted.

## 12. Limitations

Dev-machine, offline: the machine is verified against synthetic sequences and the classifier, and the lobby detector against two recordings of one account and one layout; no live run, no gaming-PC timing, no defeat data. The inputs it assumes (verified victory, latch, button, ability state) are the runtime's existing values, not yet read from a real adoption.
