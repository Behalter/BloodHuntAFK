# Feature #7: screen-aware startup (preliminary investigation)

Status: **phases A, B and C done on the development branch.** The classifier is offline; the only runtime change is an optional, observation-only shadow assessment behind `WAVE_STARTUP_SHADOW` (default OFF; section 12). No live clicks or keypresses, frozen RC3 (`51965f6`) untouched, Chrono Rush behavior unchanged, phases D and E not started. The classifier itself is not imported by the runtime (a test pins this); the runtime imports only the shadow wrapper, and only when the setting is on.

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

## 10. Limitations and open decisions (A; see section 13 for the PM decisions)

1. The classifier is only as good as the existing detectors: 25% (Capwolf) and 46% (Kingpin) of the sampled frames are `unknown` (hold). It adds no recognition.
2. `lobby` is the Chrono-calibrated Blood Hunt lobby only; other lobbies, the MATCH FOUND overlay and queue screens are unknown today.
3. Both recordings are the same event on one account and one layout; no defeat, no 16:10, no mid-combat startup.
4. PM decisions needed: behavior at the final summary (replay or hold), how adopted matches are reported, and whether step E is wanted at all.
5. Dev-machine offline results only; no live validation.

## 11. Phase B: characterization of unknown, transitional and overlay states (dev-test and frames)

`docs/research/startup_unknown_characterization.py` gives every `unknown` sample (2 Hz) the first matching cheap cue: black, match overlay (the match_found marker at 0.30 to 0.85), lobby partial (two or more Chrono lobby templates at 0.60 or more), guarded boss path would accept, ability bar, else other.

| Recording | Samples | unknown   | black     | match overlay | lobby partial | boss guard | other      |
|-----------|---------|-----------|-----------|---------------|---------------|------------|------------|
| Capwolf   | 206     | 51 (25%)  | 9 (18%)   | 5 (10%)       | 3 (6%)        | 8 (16%)    | 26 (51%)   |
| Kingpin   | 179     | 83 (46%)  | 1 (1%)    | 0             | 0             | 71 (86%)   | 10 (12%)   |

Percentages are of the unknown samples. One more sample in Kingpin matched the ability-bar cue.

**Findings.**

1. **Boss-phase combat is the largest unknown** (86% of Kingpin's, runs up to 12 s): the HUD shows the "(5/5): Defeat KINGPIN" phase line and a boss bar the standard phase detector does not accept. The guarded boss path (default OFF) would upgrade all 71 samples, so with `WAVE_BOSS_PHASE` on, a start in a boss fight becomes a normal combat adoption. With it off the startup holds, which is safe.
2. **Black frames** between screens (up to 4 s) are the unknown to wait out: a strided read of the frame already in memory identifies them (the shadow records `cue=black` and the abstention `transition_black_frame_wait`).
3. **MATCH FOUND! over the lobby**: the banner animates over a darkened lobby for several seconds; the marker catches about the first second, the lobby detector rejects the darkened lobby. It resolves into map loading. Needed for phase E's acknowledgement; unknown until then is the correct answer.
4. **Capwolf "other" (26 samples)**: the frames I looked at are (a) the **post-boss dialogue with a countdown** ("...is this really the end of the story?", a 101 s timer; in-game HUD, before the match-ending banner) and (b) the **map introduction splash** ("BLOOD-NIGHT NEW YORK ... NIGHTMARE 1") after the map-loading marker. Both are time-limited transitions that must read as unknown or wait, never as combat or lobby. I did not look at every one of the 26; the rest are not characterized.
5. **Kingpin "other" (10)** and the single lobby-partial frames are not inspected.

**Gaming-PC evidence still essential** (reduced from section 8; everything else there is optional until a phase needs it):

| For         | Evidence                                                                                           |
|-------------|----------------------------------------------------------------------------------------------------|
| Phase D     | Defeat and draw post-match screens (the bot and the adoption plan assume a victory)                |
| Phase E     | Lobby Start button states: idle, searching or cancel, disabled; party versus solo; the lobby and hero screens at other Nightmare difficulties (the selected difficulty is preserved, never required) |
| Phase E     | The full-duration MATCH FOUND! overlay and the frames after it (acknowledgement design)            |
| Phase D/E   | Whether the post-boss dialogue and the introduction splash look the same on other maps             |

## 12. Phase C: shadow-mode startup assessment (observation only, default OFF)

**Enable (supervised testing only):** add `WAVE_STARTUP_SHADOW = True` to `settings.py`. Absent or false, nothing new is imported, constructed or computed. Not in the window, not in frozen RC3; no migration needed because the runtime reads it with a default of false.

**Active window:** only while the bot is not armed and not waiting for a next match, which is the whole of today's startup, and it ends when the bot arms or the session ends.

**Rows in `actions.csv`** (intent `startup`; columns unchanged; no commas; every row says `sends_input=no`):

- `assessment`, written only when the settled picture changes (state, stable, proposed action, abstention reason or Chrono window coverage), at most 60 per session: state, stable, family, `settled_for` (samples and seconds, which is the confidence the discrete classifier has), evidence, proposed action, ready, abstain reason, `chrono_window` (`n/a`, `unobserved`, `partial` or `full`; evidence so far, final at the summary), Chrono priority and the adoption verdict (`adopt:adopted_partial` or `no:<reason>`).
- `summary`, exactly one per session, when the bot arms or the session ends: how it ended, the first stable state and how long it took, the last state, action and abstention, the row count and the end reason.

**Recorded decisions** *(the Chrono-on hold below is S1b behavior; S1c replaces it for an unobserved window, see `startup_adoption_design.md` section 15.7)* (PM, 2026-11-30; refined in the phase D round 2, see `startup_adoption_design.md` section 13): with Chrono on and the card window not observed IN FULL a start at the final summary reports `hold_for_operator` (abstain `chrono_window_partial` or `chrono_window_unobserved`); with Chrono off it reports `guarded_replay_future`. An adopted match is `adopted_partial`, a verified victory is counted separately and an adopted match is never `fully_managed`. The lobby row lists the phase E requirements (verified Blood Hunt mode, an actionable Start control, an appropriate party and matchmaking state, safe focus and input conditions, one bounded click, transition acknowledgement; the selected Nightmare difficulty is preserved and never required) and reports `lobby_start_not_implemented (phase E)`. The shadow's pause hook is contained like every other shadow operation (`startup_adoption_design.md` section 14.1).

**Avoiding redundant image work.** Every value the shadow uses was already computed that tick (the timeline row and its detector results). The two additions, both only on frames labelled unknown while the window is open: the Chrono detector (to tell a lobby or event page from nothing; skipped when Chrono is disabled, so the lobby then reads as unknown) and a strided read of the frame for the black cue.

**Equivalence to the pre-change runtime.** `tests/golden_startup_equivalence.json` was generated from the unmodified runtime over 17 startup scenarios (start in preparation, combat, combat then closeout, results with Chrono on and off, final summary with Chrono on and off, lobby with and without Chrono, event page, unknown then arm, unknown for 120 s, conflicting evidence, match found, pause, focus loss and stop during startup). With the setting off or on, key presses, clicks, every action row (other than the new rows), sample rows, counters, termination text and the Chrono detector call count are identical, except that with it on the extra Chrono calls equal **exactly** the unknown frames before arming. A failing shadow (error in `feed` or `summary`) changes nothing and disables itself.

**Cost** (dev machine, real 1080p frames): Chrono classify 3.3 ms median (8.3 max) on an unknown frame, black cue 14 microseconds, the assessment 4 microseconds per tick; about 0.7% of a 500 ms tick, on unknown frames while unarmed only. For scale the wave detector takes 2.3 ms and the post-match classifier 7.7 ms per tick.

**Limitations.** (1) It reports only what the existing detectors conclude; boss-phase combat reads as unknown unless `WAVE_BOSS_PHASE` is also on. (2) The window is the unarmed startup only: a match the bot never arms for (for example a start in combat) stays in the window until the 120 s limit, so rows are bounded by the cap, not by time. (3) No Windows run yet: the first real startup log is the evidence still needed (section 11 list, plus one supervised session with the setting on, started in several screens, to read the rows). (4) The adoption verdict is advice in a log row; nothing consumes it.

## 13. PM decisions applied (2026-11-30)

1. Final summary: hold for the operator when Chrono collection is on and the card window was not observed; guarded replay (future) after positive final-summary and active-button confirmation when Chrono is off.
2. Adopted matches are `adopted_partial`; unknown prior Rune history is preserved; verified victories and fully managed matches are separate counters.
3. Lobby Start is a desired capability (phase E): verified Blood Hunt mode, an actionable Start control, an appropriate party and matchmaking state, safe focus and input, one bounded click, transition acknowledgement. **Superseded 2026-11-30:** Nightmare 1 is no longer a requirement; the user's selected difficulty is preserved (`startup_adoption_design.md` section 14).
