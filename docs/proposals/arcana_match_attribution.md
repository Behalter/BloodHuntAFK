# D-A1-1: shop visits credited to the wrong match (assessment and proposed resolution)

Status: **approved by the PM 2026-12-03 and implemented in the observer only (see section 9); not packaged.** A1, S2 and RC3 are unchanged. No purchase execution, packaging, merge, tag or publication is involved. Missing final-zero readings, balance 3 and the overlay limitation are out of scope.

## 1. Requirement this protects

Arcana points are a per-match budget (`docs/research/arcana_requirements_baseline.md` section 1a): a complete match **awards exactly five points** (one at match start, one after each of the four pre-boss waves), the player may **redeem** fewer, cards purchased per match are at most five, and **shop visits** earn nothing. Future match-specific accounting therefore needs every visit filed under the match it happened in. The first point of a match is available from its start, so the visits most at risk are exactly the early ones this defect misfiles.

## 2. What went wrong (evidence: session `wave_session_20261203_005415_712`, SHA-256 `ca8f2a378477b3f992fd2216fb20fe83031fb893d1e68a999a05f127c7a0899a`)

| Time (s) | Event |
|---|---|
| 274.2 to 276.7 | progression, results, final_summary (match 1 over) |
| 278.6 | `match_found` seen |
| 310.7 to 313.2 | owner's first match 2 visit (shop open during loading or preparation of match 2); logged as visit 6 of **match 1** |
| 313.7 | runtime arms a fresh controller |
| 314.2 | `match_change 1 -> 2` |

Result: `per_match=1:6,2:4` against the owner's 5 and 5. The owner's purchases per visit were 0 0 3 0 2 then 1 1 1 1 1, so match 1 as attributed shows 6 purchases, **more than the five points a match awards**: a direct, independent proof that the data is wrong, and a usable acceptance check.

## 3. Root cause (source)

The observer takes the match number from the runtime's `match` variable (`bloodhunt/wave_runtime.py`, the `arcana_observer.feed(now, match, row, image)` call). The runtime increments `match` only at `prep_streak >= 2`, that is after the replay click, a verified hero confirmation and two consecutive "preparation, rune ready" observations (`match += 1`, about line 676). That is the runtime's own readiness gate for pressing F, and it is deliberately late. The shop is already reachable during loading and early preparation, so a visit in that window carries the old number. The increment itself is correct for its purpose; only its use as the observer's attribution key is wrong.

A second effect with the same cause: the observer logs each boundary screen once per match number, so match 2's `map_loading` and `hero_selection` rows were suppressed (they had already been seen "in match 1").

## 4. Proposed resolution (narrow, observer only)

**Attribute by evidence the observer already receives: the screen sequence.**

1. The observer keeps its own match number. A **new match begins** at the first confirmed (2 consecutive samples) `match_found`, `map_loading` or `hero_selection` that follows at least one confirmed post-match screen (`progression`, `results` or `final_summary`; `victory_banner` and `mvp` do not count alone) since the last start. It then logs `match_change` (`source=boundary`) and resets visit numbering and the first-seen set.
2. The effective match is **`max(observer number, runtime number)`**. If the runtime increments later and reaches the already-advanced number, nothing more is logged. If the runtime advances first (a boundary the classifier missed), `match_change` is logged with `source=runtime`, which is today's behavior, so the change can only improve attribution.
3. One additive CSV column, `runtime_match`, is written on every row so each log carries its own cross-check of the two counters. A disagreement that persists (observer ahead by more than one, or runtime ahead of the observer by a confirmed boundary) is written once as a `match_counter_mismatch` row.
4. An open visit is closed at a boundary exactly as at present (`match_changed`), and a pause closes it as today.

**Not changed:** `wave_runtime.py` (so every runtime decision, the golden equivalence files and the F-tap logic stay byte-identical), recognition, thresholds, the settings, the wire-up guard test, and the `ArcanaObserver` public interface (`feed`, `note_pause`, `finish`, `close`).

**Rejected alternative:** have the runtime pass `match + 1` while `waiting_next` is set. It touches the runtime, depends on a flag with several writers (including the Chrono detour), and cannot be checked from the log alone. It could be kept as an extra cross-check later, not as the fix.

## 5. Affected components

- `scripts/arcana_observer.py`: match derivation, `screen_first` reset, new column, mismatch row.
- `scripts/arcana_observer_replay.py`: unchanged call, but its single-match assumption (match always 1) is now replaced by the observer's own boundary derivation, which is also an improvement for clips spanning a match end.
- Tests: `tests/test_arcana_observer.py`, `tests/test_arcana_observer_runtime.py` (new cases); `docs/ARCANA_OBSERVER.md` (column and rule).
- A1 files and installs are not touched. Delivering the fix to the gaming PC needs a **new, separately approved candidate** (an A2, not a rebuild of A1).

## 6. Regression risks and how each is covered

| Risk | Cover |
|---|---|
| A false boundary advances the number early, splitting one match | Needs a prior confirmed post-match screen and 2 samples; hero_selection at session start (no prior post-match) cannot advance; the persistent-disagreement row makes any error visible |
| A missed boundary (classifier gap) | `max(...)` falls back to the runtime number, today's behavior; no worse than A1 |
| One More Round after a defeat, storage-full smelt detour, Chrono detour between matches | Tests for each sequence; the rule needs only the post-match then match_found/map_loading/hero_selection order, not the runtime's route |
| Session ends between a match end and the next start | No new match; the summary stays as today |
| Observer disturbs the run | The existing tests stay: on equals off for events, samples, presses and clicks; a failing observer cannot alter the run; the module still imports no input code |
| CSV column added | Additive at the end; readers keyed by column name; the replay and analysis scripts updated and tested |
| Replay results change | The 21-clip results (27 visits, 0 false, 20 correct and 0 wrong reads) must be reproduced exactly; only match numbers on clips that span a match end may differ |

## 7. Acceptance criteria

1. **Synthetic runtime tests** (the existing fixture): a visit between `match_found` and the runtime's re-arm is attributed to the next match with visit number 1 there; a visit before the results screens stays in the old match; defeat then One More Round, storage-full and Chrono sequences each give the right split; a missed boundary falls back to the runtime; no double `match_change`; `hero_selection` at session start does not advance; a persistent disagreement writes one `match_counter_mismatch`.
2. **Unchanged behavior:** the full existing suite (1,477 tests at A1) plus the new ones pass; the golden equivalence files and the on-equals-off comparison are unchanged; `wave_runtime.py` is byte-identical to A1's (checked by diff).
3. **Mutation testing** of the new rule (boundary set, confirmation count, the `max`, the reset), all mutants killed.
4. **Offline replay:** the 21 recordings reproduce the accepted per-visit results; any differing match number is on a clip that spans a match end and is listed.
5. **Live (one supervised, manual two-match session on the future candidate; no purchases automated):** the log's `per_match` equals the owner's visit counts exactly in both matches, including one visit made during loading or early preparation of match 2; per-match purchases the owner reports never exceed five; every `match_change` agrees with the runtime counter; no input is sent during any visit.
6. **Integrity check for the accounting stage:** a match whose attributed purchases exceed five is rejected as inconsistent data. This check applies to owner-supplied counts during acceptance; the observer cannot count purchases itself (an unread balance is unknown, never zero).

## 8. Decision needed from the PM

Approve this scope (observer only, runtime untouched), and agree that the delivery is a separate A2 candidate that needs its own approval, or hold it until match-specific accounting is scheduled. No work starts before that decision.

## 9. As implemented (differences from the proposal)

- **No silent promotion (PM qualification).** Instead of `max(observer, runtime)` with a mismatch note, every row carries `attribution` (`session_start`, `verified`, `screen_only`, `runtime_only`) and `runtime_match`; `screen_only` becomes `verified` only when the runtime's counter reaches the same number, and that moment is an `attribution_confirmed` row. The runtime fallback is labelled `runtime_only`.
- **One guard added after offline replay.** Two recordings showed the results screen still visible behind the Match Found pop-up, which counted one match end twice (match 1 to 2 to 3). A new match is now declared only if the previous one had begun (its preparation seen); a missed preparation leaves the next match to the runtime's fallback, which is flagged, never silent.
- The additional `results` rows that appear under the new match in two recordings (with the results screen still visible behind the Match Found pop-up) are **transitional-screen observations, not verified completion of the new match**: they say nothing about whether that match has begun or ended, and the observer does not use them as such (a new match end is accepted only after the new match's preparation has been seen).
- A `match_counter_mismatch` row is also written once if the runtime's counter jumps by two or more.
- Results: `docs/ACCEPTANCE_STATUS.md` section 0.35. Delivery to the gaming PC still needs a separate approved candidate (A2).
