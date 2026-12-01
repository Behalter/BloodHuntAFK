# Feature #7: screen-aware startup (preliminary investigation)

Status: **offline prototype and design only.** No runtime change, no live clicks or keypresses, frozen RC3 (`51965f6`) untouched, Chrono Rush behavior unchanged. Nothing here is imported by the runtime (a test pins this). Any experimental runtime switch added later is default OFF.

Evidence labels: **source** (code read), **dev-test** (offline tests or recordings on the development machine), **frames** (individual frames I looked at), **hypothesis** (not demonstrated), **needed** (must come from the gaming PC).

Reproduction: `docs/research/startup_dry_run.py <repo> <video>...` (private recordings, numbers out only); tests in `tests/test_startup_classifier.py` (40); prototype in `scripts/startup_classifier.py`.

## 1. Audit: what exists today (source)

| Component                                   | What it gives startup                                                                                      |
|---------------------------------------------|------------------------------------------------------------------------------------------------------------|
| `scripts/post_match_detector.py`            | `ScreenObservation(screen, markers)`: victory_banner, mvp, progression, results, final_summary, match_found, map_loading, hero_selection, blessing_shop; conservative (unknown when markers conflict) |
| `scripts/analyze_video.detect` + wave bundle | Phase (preparation, combat, match_ending, post_match) and visible Rune state                              |
| `scripts/lifecycle_timeline.combine`        | One label per sample from phase and screen; reports `classifier_disagreement` and `unresolved_screen_markers` instead of guessing |
| `scripts/chrono_detector.ChronoDetector`    | `lobby` (Blood Hunt lobby: event icon, mode, difficulty, Start), `solo_verified`, event page state, reward popup, reward card |
| `scripts/chrono_flow.py`                    | `RewardLatch`, and `ChronoFlow` which already clicks Start in the lobby and waits for the next match       |
| Runtime hero check (`wave_runtime.py`)      | Thor + Confirm + no Cancel for two samples, then a Confirm click, then Thor + Cancel                       |
| `profiles/16x9/templates`                   | One More Round, SPACE (skip), storage-full dialog, in-game portrait and Left-Shift markers                 |

**Current startup behavior (source).** The runtime arms only on two consecutive `preparation` samples with the Rune ready, and aborts with `no stable preparation/ready state within 120 seconds` otherwise. Starting in combat, in the results flow, in the lobby or in a loading screen therefore waits and then stops. The next-match path (replay, hero check, preparation) exists but only after the bot has itself clicked replay or the Chrono hand-off, because it depends on `replay_seen` and `hero_verified`.

**Not available today:** a queue or matchmaking-search screen, a main menu that is not the Blood Hunt lobby, defeat/draw screens, in-match menus, error dialogs, a black-frame (loading) indicator.

## 2. Screen-state inventory

The prototype's 17 states, each from existing detector output only (no new templates):

| State            | Family      | Evidence used                                                                  |
|------------------|-------------|--------------------------------------------------------------------------------|
| preparation      | in_match    | wave phase preparation (+ Rune ready for arming)                               |
| combat           | in_match    | wave phase combat (+ visible Rune state)                                        |
| match_ending     | post_match  | wave phase match_ending                                                         |
| post_match       | post_match  | wave phase post_match, no screen marker                                         |
| victory_banner   | post_match  | marker                                                                          |
| mvp              | post_match  | marker                                                                          |
| progression      | post_match  | victory header + acquired                                                       |
| results          | post_match  | victory header only                                                             |
| final_summary    | post_match  | victory header + summary (carries One More Round)                               |
| match_found      | transition  | marker                                                                          |
| map_loading      | transition  | marker                                                                          |
| hero_selection   | transition  | marker                                                                          |
| blessing_shop    | overlay     | marker                                                                          |
| lobby            | menu        | Chrono lobby flag, only when the frame has no other label                       |
| chrono_event     | menu        | Chrono event page or reward popup, only when the frame has no other label       |
| unknown          | unknown     | nothing positively recognized                                                   |
| conflict         | conflict    | detector disagreement, unresolved markers, lobby plus event page, or menu evidence during match or results |

Rule: a frame that fits one state is that state; anything else is `conflict` or `unknown`, and both always mean **hold**. A claimable card counts only on progression and results, the same frames that feed the latch.

## 3. Dry-run results on the two Nov 28 recordings (dev-test, 2 Hz)

| Recording | Samples | unknown | conflict | Notable states                                                                          |
|-----------|---------|---------|----------|------------------------------------------------------------------------------------------|
| Capwolf   | 206 (102.5 s) | 51 (25%) | 0   | preparation, combat, match_ending, banner, mvp, progression, results, summary, lobby, chrono_event, match_found, map_loading |
| Kingpin   | 179 (89.0 s)  | 83 (46%) | 0   | preparation, combat (sparse), match_ending, banner, mvp, progression, results, summary, match_found |

"Start anywhere" simulation (a fresh observer begun at every 2 s offset, up to 6 s of observation, three samples spanning one second required): a stable state was reached in 204 of 206 (Capwolf) and 174 of 179 (Kingpin) starts, mean 1.5 to 1.6 s, worst 5.5 s. The stable state was `unknown` for 47 of 206 (Capwolf) and 87 of 179 (Kingpin) starts, which means **hold**.

**What the unknowns are (frames).** I inspected three unknown frames; all other unknown samples are not inspected. Observed: boss-phase combat (a Kingpin frame at 35 s, "Defeat KINGPIN" phase; the long unknown stretches in that recording are probably the same, not verified; the HUD differs from normal combat, which is BUG-002 hypothesis H4); the **MATCH FOUND! banner drawn over the lobby**, which the match_found marker recognizes only for the first second and the lobby detector does not recognize at all; and a **black frame** between screens. All are safe outcomes (hold) but they limit how often a startup can proceed.

## 4. State machine

```
sample -> classify_frame -> StartupObserver (3 samples, span >= 1.0 s, gap <= 2.5 s)
       -> Assessment(state, stable) -> propose() -> dry-run Proposal (never sends input)
```

Post-match screens settle as one family (banner, MVP, progression and results follow each other without help). Interleaved unknowns, state changes, gaps over 2.5 s and clock resets restart the window. `conflict` never settles. Flapping never settles.

## 5. Safe transitions and acknowledgements (design)

Every row names the precondition, the evidence that acknowledges the action and the failure path. In this phase all `sends_input` values are false; a later phase may enable one row at a time only with PM approval.

| State                              | Future action                           | Precondition                                                    | Acknowledged by                                                | On failure                                     |
|------------------------------------|-----------------------------------------|-----------------------------------------------------------------|----------------------------------------------------------------|------------------------------------------------|
| preparation                        | arm when ready (the existing rule)      | stable, Rune visible and ready                                   | armed row, then combat observed                                 | existing 120 s limit                           |
| combat                             | adopt the running match                 | stable and a visible Rune state for two samples                  | first Rune action acknowledged exactly as today                 | observe only; never press on an unknown Rune   |
| post-match, before the summary     | adopt the closeout, latch feed first    | family stable                                                    | victory observed twice (existing)                               | existing 90 s closeout limit                   |
| final_summary                      | existing replay rule                    | two summary samples and an active One More Round                 | match_found, map_loading or hero_selection after the click      | existing replay retry rules                    |
| match_found, map_loading           | continue the next-match wait            | transition stable                                                | hero_selection then preparation                                 | existing 120 s limit                           |
| hero_selection                     | existing hero check                     | Thor, Confirm, no Cancel for two samples                         | Thor + Cancel, then preparation                                 | existing 120 s limit                           |
| lobby                              | **hold** (a Start click is a later phase) | verified solo Blood Hunt lobby                                  | match_found or map_loading within a bound after one Start click | stop, never repeat the click                   |
| blessing_shop, chrono_event        | **hold**                                | not characterized at startup                                     | none                                                            | wait for it to clear, then operator            |
| unknown, conflict                  | **hold**                                | none                                                             | none                                                            | bounded wait, then stop with a diagnostic      |

## 6. Chrono Rush priority when starting on a post-match screen

- Starting **before the summary** (match_ending through results): the latch feed must run on every eligible sample before SPACE or replay is considered, exactly as in a normal closeout. The adoption plan marks `chrono_window_partial`: a card shown before startup cannot be recovered, and the summary row records that.
- Starting **at the final summary**: the card window has passed and the claim state is unknown. The prototype flags `chrono_window_unobserved` and offers two paths for a **PM decision**: follow the normal replay (reward possibly left behind), or hold for the operator.
- Starting in the lobby or on the event page: no claim flow exists from there; hold.
- Existing Chrono code (`RewardLatch`, `ChronoFlow`, the latch feed, SPACE rules) is not touched.

## 7. Adopting an already-running match

`adoption_plan()` starts every counter at zero (completed matches, Rune attempts, acknowledged, interrupted, Chrono claims) and tags the match `adopted`, with `rune_history_known=false` and `chrono_latched=false`. Rules:

1. **Mid-combat:** adopt only after a stable combat state with a visible Rune state for two samples; press the Rune key only when it shows ready. An earlier press cannot be known, so the first action is acknowledged under the normal rule.
2. **Closeout:** the observed victory counts as one victory; its Rune acknowledgements stay unknown. Open decision: the closeout check `accounted()` passes trivially with zero attempts, so an adopted match would be reported like a normal one; a later phase should report it as `adopted` instead of "all Rune attempts acknowledged".
3. **Transition screens:** no match to adopt; continue the existing next-match wait without counting a match.
4. **Preparation:** an ordinary arm, not an adoption.
5. Boss-phase combat reads as unknown on the standard detector, so adoption holds there unless the guarded boss path (default OFF) is on.

## 8. Missing visual evidence (needed from the gaming PC)

Record 1920x1080 at 4 Hz or better; timestamps and what the owner did matter more than polish. Private; numbers only come back.

1. **Lobby variants:** Blood Hunt lobby with and without a party, other game modes, Start button states (idle, searching, cancel), whatever the queue screen looks like.
2. **MATCH FOUND! over the lobby for its whole duration** (the marker catches about one second of it).
3. **Loading and black frames** between screens, and the hero-loading screen.
4. **Boss-phase and normal combat** at several moments, including a startup in the middle of a boss phase.
5. **In-match overlays:** Esc menu, scoreboard, death and respawn, spectating, reconnect, disconnect, error dialogs.
6. **Post-match variants:** defeat and draw screens (the bot only knows victory), other MVP layouts, reward popups, daily-reward or rank-up popups over the lobby.
7. **Game window states:** minimized, unfocused, windowed with borders, the 16:10 profile.
8. **Storage-full dialog** appearing over the lobby, preparation or results at startup.
9. **Non-game screens** (launcher, login, patch): to confirm they classify as unknown.

## 9. Proposed implementation plan (each step needs PM approval)

| Step | Scope                                                                                              | Default | Proof required                                                    |
|------|----------------------------------------------------------------------------------------------------|---------|-------------------------------------------------------------------|
| A    | Offline classifier, dry run, tests (this work)                                                     | n/a     | 40 tests, mutation-checked, real-recording dry run                |
| B    | Gaming-PC evidence collection (section 8) and extension of the classifier with any missing states  | n/a     | frames labeled; new states tested on them                         |
| C    | Shadow mode in the runtime: log-only `startup_assessment` rows, setting OFF by default            | OFF     | golden equivalence versus the unchanged runtime; cost measured; no extra image work beyond what is benchmarked and approved |
| D    | Adopt closeout and mid-match (no new clicks): arm from combat or the results flow, Chrono priority kept | OFF | mocked-runtime tests for each state; Chrono tests unchanged; adopted matches reported as adopted |
| E    | Lobby Start click with acknowledgement and a bounded single attempt                                | OFF     | supervised gaming-PC run; new lobby evidence                      |

## 10. Limitations and open decisions

1. The classifier is only as good as the existing detectors: 25% (Capwolf) and 46% (Kingpin) of the sampled frames are `unknown` (hold). It adds no recognition.
2. `lobby` is the Chrono-calibrated Blood Hunt lobby only; other lobbies, the MATCH FOUND overlay and queue screens are unknown today.
3. Both recordings are the same event on one account and one layout; no defeat, no 16:10, no mid-combat startup.
4. PM decisions needed: behavior at the final summary (replay or hold), how adopted matches are reported, and whether step E is wanted at all.
5. Dev-machine offline results only; no live validation.
