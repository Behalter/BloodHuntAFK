# v1.5 internal release-readiness assessment (Feature #6 with Feature #7)

Prepared by the developer for independent PM review, 2026-12-03. **This is an assessment, not a release.** It authorizes no merge, no tag, no publication and no further live test. Chrono Rush is a separate workstream and gates nothing here. The authoritative register stays `docs/ACCEPTANCE_STATUS.md` (sections 0.43 to 0.55 for this release).

**PM review (2026-12-03): completed; the assessment is accepted within its documented conditions. Candidate designation: A6 was designated the v1.5 internal release candidate by the owner on 2026-12-03 (section 0.58); internal only, nothing merged, tagged or published.**

## 1. Recommendation

A6 is ready to be named the **v1.5 internal release candidate**, subject to the PM's decision and the owner's explicit approval. Every gate set for Feature #6 and for its combination with Feature #7 has been met within the conditions listed in section 5, and the accepted defects are accepted only within those conditions. What remains is decisions (naming, release notes, publication), not development. No rebuild is proposed.

## 2. Exact accepted source and candidate identity

| Item | Value |
|---|---|
| Accepted source | `f02aa0854aab0d53508576e8149aa2d9b16ab173` on branch `candidate/a6` |
| Candidate run (18 of 18 steps) | 47256934455, success |
| Validation run (14 of 14 steps) | 47256930699, success |
| Elevated artifact | `BloodHuntAFK-v1.5-A6-f02aa08-admin`, id 15805576582, wrapper SHA-256 `89c1343d7db40472f5443e41262e44ecfa405bd6d97ae6358ed538af98b6dd0e`, 63,089,189 bytes |
| Inner archive | SHA-256 `3306b9bd69a48125bef6cd68d6b78b7971482361a6769c459513371c5e4d5998`, 1097 entries |
| Executables (from `A6_MANIFEST.txt`) | `BloodHuntAFK.exe` `53372a10...`, `BloodHuntAFK-console.exe` `e58c267a...` (full hashes in the manifest) |
| Non-elevated validation artifact | id 15805611359, digest `sha256:40346076eb07f07ad1ce13b9192fa532965a100d0084ee72832aab3a527bebf6` |
| Installed and verified | `C:\!Games\BloodHuntAFK-A6\BloodHuntAFK`: ten manifest files match; all thirteen experimental settings ship `False`; elevated `wave-check` 5 of 5, exit 0 (PM-accepted installation integrity, section 0.51) |
| Offline tests | 1618 pass at the accepted source (1 skipped, 1 expected failure, both long-standing) |
| Documentation head | `380d38b` (CI run 47266436078, success). **Between `f02aa08` and `380d38b` only documents changed** (checked by `git diff` over `bloodhunt`, `scripts`, `tests`, `build.ps1`, the spec, `profiles`, `data`, `requirements.txt`: empty) |
| Scope against the accepted v1.4 baseline S2 (`d14ec12`) | `bloodhunt/` changes only in `wave_runtime.py` (the Arcana runner, the visit window, the faster act-mode loop) and `settings.py` (four settings); new `scripts/arcana_*` modules; `build.ps1` ships the card references and the order file; `data/arcana/thor_preference_order.json`; `profiles/16x9/arcana_cards.npz` and `arcana_templates.npz` |
| Default state | `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_PLAN`, `WAVE_ARCANA_BUY` and every other experimental setting default **off**; buying needs the owner to turn on `WAVE_ARCANA_BUY` |

How A6 was reached from A5 and A4, one defect at a time: A4 `4ab4c93` (D-A3-1 corrections); A5 `82b1519` (D-A4-2 visit-window gate in `wave_runtime.py`); A6 `f02aa08` (D-A5-1 close wait in `arcana_buyer.py`). The Rune controller and its protective terminations are unchanged since RC3.

## 3. Acceptance matrix

| Gate | Evidence | Result (decision) |
|---|---|---|
| Core v1.3 (RC3 `51965f6`) | CI 46493125131, live acceptance, elevated `wave-check` (section 0.14) | Accepted core baseline (2026-12-02) |
| Feature #7 / v1.4 (S2 `d14ec12`) | Live acceptance V1 to V8, CI 47025259155, artifact 15679264881 (sections 0.28, 0.29) | Accepted internal v1.4 baseline |
| Feature #6 observer (A1, A2) | Live runs, sections 0.33 to 0.37 | A2 accepted as the observation baseline; D-A1-1 closed |
| B0 offline build | Card reader, buyer, planner, replay; 10 of 10 planned clicks agree with the oracle (sections 0.41, 0.42) | Complete |
| B1 plan only (A3) | Sections 0.44 | Accepted with documented limitations (3 of 4 logged visits named live) |
| B2 one purchase (A4) | Section 0.49: two purchases verified on video | Accepted with limitations |
| B3 one complete match (A6) | Section 0.52: video and session, 5 of 5 best-ranked, 4 confirmed and 1 corroborated, no closing G, victory, no overlay abort | Accepted (PM) |
| Consecutive-match reliability (B4 objective) | Section 0.53: three matches, 15 of 15 best-ranked, each with a new budget of five, original replay twice, logs only | Accepted as logs-based evidence (PM) |
| Feature #6 with Feature #7, normal operation | Section 0.54: two matches with all four Feature 7 settings on | Accepted (PM), no video |
| Feature #7 recovery paths with buying on (R1 to R3) | Section 0.55: start on a victory summary, on a victory progression screen and on hero selection | Accepted (PM), no video; the R3 hand-over decision is distinct from the Confirm action that followed |
| D-A1-1 (early visit filed under the previous match) | Section 0.37 | Closed |
| D-A3-1 (false opening from a badge flicker) | Offline correction (0.47); positive recognition and the balance wait verified live (0.49); the flicker rejection verified offline only | Accepted within the demonstrated conditions |
| D-A4-2 (own G colliding with a Rune tap) | A5 gate; 40 collision-free wave-end visits across A5 and A6 (36 on A6) | Accepted within the demonstrated conditions; residual race documented |
| D-A5-1 (closing G reopening the shop) | A6 close wait; the failing scenario passed 9 of 9 times on A6 | Accepted within the demonstrated conditions; 2.5 s limitation retained |
| D-A4-1 (misleading `shop_closed_before_click` label) | Section 0.49 | **Deferred** (no behavioural effect) |

## 4. Cumulative evidence on A6

Nine matches with five purchases each: B3 (1), the three-match run (3), the combined run (2) and R1 to R3 (3). **45 purchases, all 45 the best-ranked offered card by the owner's order** (checked against `arcana_plan.csv`; 41 `confirmed`, 4 `corroborated`, 0 `unknown`, 0 `failed` as a class). The four corroborated outcomes are the four first visits whose balance did not read within 1.2 s (the unreadable-balance fallback; five live uses including A4's B3). 36 collision-free wave-end visits (the visits after the match-start one in each match). Rune taps on A6: 81 sent, 78 acknowledged; the 3 unacknowledged ones coincided with the victory and are logged as terminal interruptions, as designed. No overlay abort, no closing G, no key other than F, X, G and the Feature 7 SPACE steps, no click other than a card or the recovery clicks, and no `buyer_stop` in any accepted session. Recordings exist for B3 (section 0.52) and for the A4 B2 run; the later sessions are logs only.

## 5. Outstanding limitations (all retained, none removed by this assessment)

1. **D-A4-2 residual race.** If G is sent from a calm HUD state and a Rune proposal arises before the shop appears (about 0.35 s), the unchanged controller ends the session (`ABORTED ... cause=overlay`). Its frequency has not been established; the timing window being narrow does not show it is unlikely over extended operation. 40 collision-free visits are positive evidence only.
2. **D-A5-1 timing assumption.** The game closed the store 1.1 to 1.6 s after a click on video; a close later than 2.5 s would still be toggled by the closing G.
3. **A shop left open after any abort or stop is not closed by the bot** (a deliberate decision: no input after a protective termination). The Rune cannot act while it is open; the operator closes it.
4. **Unreadable balance.** The balance reader has no reference for the digit 3 and sometimes does not settle; the click then rests on the persisted badge (4 of 45 purchases on A6). Not every purchase rests on a verified positive balance. **The purchase-confirmation rule is not formally validated**; outcomes are `confirmed`, `corroborated` or `unknown`, never `failed`.
5. **False-badge rejection** (D-A3-1) is verified offline only; no flicker occurred in the accepted live sessions.
6. **Evidence limits:** the absence of video in the unattended and recovery sessions (clicks inferred from logged consequences); the defeat path with buying (a defeat summary, a defeat progression, a death during a match) was not exercised in the combined runs; Chrono Rush was off throughout.
7. **Scope:** 1920x1080 only, Thor only, solo. The card references come from a limited number of recordings. Attribution of a match's first visit can be `screen_only` or `runtime_only` before it is `verified` (the purchases are filed under the right match).
8. **Protective terminations are by design:** focus loss, an observation gap and the operator's stop end a session; starting the bot after preparation has begun means the Rune never arms (three sessions on the evening of 2026-12-03 were of this kind and are not attributed to A6).
9. **Inherited v1.3 and v1.4 limitations** as recorded in sections 0.11, 0.28 and 0.29 (BUG-001 to BUG-005 remain as accepted for RC3; the inherited storage-warning stop).
10. **Future, not in v1.5:** a GUI Arcana Preferences editor; Chrono Rush work; the D-A4-1 label.

## 6. Fallback builds (all preserved unchanged)

| Build | Source | Use as fallback |
|---|---|---|
| S2 (v1.4) | `d14ec12`, artifact 15679264881 | **Primary fallback**: accepted, no Arcana buying |
| RC3 (v1.3) | `51965f6`, artifact 15413531109 | Accepted core baseline |
| A2 | `6aa854e`, artifact 15729682237 | Accepted observation-only baseline |
| A5 | `82b1519`, artifact 15802750178 | Not a fallback for buying: carries D-A5-1 (a stuck shop after the fifth purchase) |
| A4 | `4ab4c93`, artifact 15784892704 | Not a fallback for buying: carries D-A4-2 |
| A3 | `66499e5`, artifact 15764770573 | Not a fallback for buying: carries D-A3-1 |
| A1 | `b49804c`, artifact 15687823689 | Historical (carries D-A1-1) |

Rollback of A6: close the bot and delete its folder, or set `WAVE_ARCANA_PLAN` and `WAVE_ARCANA_BUY` to `False` (buying off). Install side by side, never over another build.

## 7. Decisions that are not the developer's

Whether to designate A6 the v1.5 internal release candidate; the wording of the limitations in any release notes; whether the residual race and the 2.5 s assumption need further live exposure before a public release; what, if anything, is merged into `main` (the branch is 297 commits ahead of `main`, `33f5883`); any tag or publication. None of these is authorized, and none has been prepared beyond this document.
