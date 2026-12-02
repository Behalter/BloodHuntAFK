# GitHub issue status updates (drafted 2026-12-02, to be posted by the owner or PM)

## Synchronization status: COMPLETE (recorded 2026-12-02)

All seven drafts below were posted by the PM through ChatGPT's GitHub connection after the consolidation commit `ba16b10`. The drafts are kept unchanged as the historical record. Do **not** repost them. All seven issues remain open; BUG-006 stays tracked under Issue #6. Verified through the public GitHub API on 2026-12-02: each comment exists on its issue and carries the `status-sync 2026-12-02` marker.

| Issue | Posted comment |
|---|---|
| #1 | https://github.com/Behalter/BloodHuntAFK/issues/1#issuecomment-7349809274 |
| #2 | https://github.com/Behalter/BloodHuntAFK/issues/2#issuecomment-7350071327 |
| #3 | https://github.com/Behalter/BloodHuntAFK/issues/3#issuecomment-7352081846 |
| #4 | https://github.com/Behalter/BloodHuntAFK/issues/4#issuecomment-7352089567 |
| #5 | https://github.com/Behalter/BloodHuntAFK/issues/5#issuecomment-7352136919 |
| #6 | https://github.com/Behalter/BloodHuntAFK/issues/6#issuecomment-7352174894 |
| #7 | https://github.com/Behalter/BloodHuntAFK/issues/7#issuecomment-7352179917 |

The text below this point is the historical drafting record (written when no posting credentials were available on the development computer).

**Why drafts.** The development machine has no GitHub credentials and no `gh` (the repository rule since 2026-11-30 is that comments are drafted for the owner). Nothing was posted. Issue numbers were read from the repository through the public API on 2026-12-02 before drafting.

| Issue | Title                                                                              | State | Existing comments                                   | Draft below                     |
|-------|------------------------------------------------------------------------------------|-------|-----------------------------------------------------|---------------------------------|
| #1    | BUG-001: Chrono Rush collection failure reported in v1.3 RC1                       | open  | 2 (2026-11-28 manual validation; 2026-11-29 RC2 CI) | Comment 1                       |
| #2    | BUG-002: Kingpin stun interruption required manual intervention in v1.3 RC1        | open  | 1 (2026-11-29 RC2 CI)                               | Comment 2                       |
| #3    | BUG-003: Pause/resume state reconciliation can terminate despite fresh recognition | open  | 0                                                   | Comment 3                       |
| #4    | BUG-004: Storage routine reports completion without verified smelting outcome      | open  | 0                                                   | Comment 4                       |
| #5    | BUG-005: Match closeout timeout despite repeated Skip recognition                  | open  | 0                                                   | Comment 5                       |
| #6    | Feature: automated Arcana Store purchases with weighted three-card selection       | open  | 0                                                   | Comment 6 (also covers BUG-006) |
| #7    | Feature: screen-aware startup and safe navigation to One More Round                | open  | 0                                                   | Comment 7                       |

**No issue exists for BUG-006** ("Unresolved Arcana transaction bypasses purchase limits"). It is a defect designation approved by the PM, not an issue number. To avoid a duplicate, Comment 6 records it under Feature #6. The PM may open a dedicated issue instead.

**Avoiding duplicate comments.** Each draft starts with the marker `<!-- status-sync 2026-12-02 -->`. Before posting, search the issue's existing comments for that marker; none of the existing comments contain it. **No issue should be closed**: every one stays open (the register is `docs/ACCEPTANCE_STATUS.md` section 0). Candidate versions: frozen RC3 `51965f6`; S1 `cb3c624`; S1b `b6f5954`; S1c is development history only. Branch head at drafting time `b6eb730`, CI run 46906692331 (14 of 14), 1,271 local tests.

---

## Comment 1: issue #1 (BUG-001)

```
<!-- status-sync 2026-12-02 -->
**Status (2026-12-02): open; partially accepted; live acceptance outstanding.**

Established: the card-local detector correction is in RC2 and in frozen RC3 (`51965f6`, CI run 46493125131, 14/14). One live claim was verified on RC2 (reward card available 276.76 s, claim acknowledged 293.78 s with reward confirmation and zero balance). Source analysis (`docs/research/chrono_timing_analysis.md`): the card appears late and briefly in the results flow (1.7 to 4.0 s in; visible 3.0 to 4.75 s), the latch needs two consecutive eligible samples, and a missed latch is silent. No defect is demonstrated; the hypotheses (detector margin, SPACE landing near a late card, no claimable card on some matches, an uncovered layout) are still open. Pre-RC2 archive: 22 events, 22 begins, 22 claims, which is conditional success on detections, not recall.

Instrumentation: a per-match Chrono summary row and SPACE context (commit `33cfb03`) are in S1, S1b and the branch, NOT in RC3. An optional event-state model exists, unwired.

Remaining uncertainty: detector recall; other card layouts; negative cases (empty claims).
Outstanding acceptance: event-dependent. A live Chrono window on frozen RC3 (next 2026-12-04 to 2026-12-06): varied card positions, empty claims, continuation. Offline tests are not acceptance.
Candidates: RC3 `51965f6` (frozen, under acceptance). Keep this issue open.
```

## Comment 2: issue #2 (BUG-002)

```
<!-- status-sync 2026-12-02 -->
**Status (2026-12-02): open. Offline investigation complete; acceptance outstanding.**

Established (`docs/research/bug002_final_engineering_assessment.md`, commit `4b91507`, CI 46903800112, 14/14, 1,261 tests): in both RC2 Kingpin sessions the phase was `unknown` for 87% and 84% of the boss window, beginning 4.6 to 5.1 s BEFORE the first stun, so the fifth activation was never due and the three-identical-observation resume gate could not pass (longest recognized run 2 and 1). Replaying the recorded structure in the mocked runtime reproduces the recorded intervals within 0.1 s, and the same observations stop the run with no stun at all. The stun-recovery code is byte-identical in RC2, RC3 and the branch. Visual cause (boss HUD differs from the calibration) is supported on two recordings, not live-confirmed. A fresh look at the overnight RC2 session found 4 of 5 long boss windows 58 to 71% unknown and no stun in 22 matches.

Correction: RC3 (`51965f6`) adds a guarded boss-phase cue behind `WAVE_BOSS_PHASE`, default OFF, plus observation-only `detector_trace.csv`. One RC3 fight showed the cue working (6 upgraded frames, no stun): that is recognition evidence only, NOT a stun-recovery result.

Remaining uncertainty: ability readings during a real stun are unrecorded; stun recovery has never run live with recognition working.
Outstanding acceptance: a supervised Kingpin fight with a stun and the cue on: `boss_phase` row, boss-window recognition near 94 to 98%, `stun_recovered` within 30 s, the fifth activation acknowledged, the existing negative checks, no new stop reason.
Candidates: RC3 `51965f6` (frozen). Keep open.
```

## Comment 3: issue #3 (BUG-003)

```
<!-- status-sync 2026-12-02 -->
**Status (2026-12-02): open. Stop cause established; integration decision and live acceptance outstanding.**

Established (`docs/research/core_defect_original_evidence_findings.md`, commit `4e75901`, CI 46812174307): in the RC2 stage-4B session the cancel was sent in preparation at 87.834 s, the pause lasted 88.883 to 107.377 s (18.49 s), and the three fresh observations were combat with the Rune ready. The Rune state was expected; the PHASE had changed (preparation lasts about 15 s; 84 complete preparation phases measured 14.5 to 15.5 s), so the existing rule stopped as designed. The cancel very likely took effect. The protective stop is unchanged.

Retained, NOT integrated: a retire-as-indeterminate proposal (`docs/research/bug003_final_disposition.md`, commit `6fc2d36`, CI 46814328614; rebased patch `docs/proposals/bug003/obsolete-pending-rebased-4e75901.patch`, applies cleanly to a clean `4e75901` tree, 1,231 tests pass there). Option B (diagnostic reporting only) is implemented on the branch (commit `ce95919`, CI 46810373483; golden equivalence over 21 mocked scenarios): the stop now records the pause duration, pending tap and resumed screen/state. Not in RC3, S1 or S1b.

Remaining uncertainty: the ability reading on resumed frames was not recorded in RC2; how often long same-phase pauses occur.
Outstanding: PM decision whether to integrate the proposal (a behavior change); then gaming-PC acceptance steps; live verification of the diagnostics on the next pause with a pending tap.
Candidates: none contains a correction (RC3 behaves as RC2). Keep open.
```

## Comment 4: issue #4 (BUG-004)

```
<!-- status-sync 2026-12-02 -->
**Status (2026-12-02): open. RC2 cause not established; production behavior unresolved.**

Established: in the RC2 session all 13 routine steps were sent over 27.6 s, `samples.csv` has a 27.7 s hole during the routine, and the storage-full warning matched 0.54 s after `sequence_done` (commit `4e75901`). Nothing recorded confirms a smelt. The routine's step screenshots were never committed or shipped, so no reference images exist (`docs/research/bug004_reference_asset_recovery.md`, `9dfcca2`). The owner's manual smelt (no Legendary gear) showed no confirmation popup, an ACQUIRED overlay with URU SHARD 325,920, and reconciled exactly: balance 168,169,280 to 168,495,200, items 871 - 765 = 106 (`d013c8f`, CI 46899540513). The Legendary popup is the original developer's documented behavior, accepted by the owner as the working requirement, not owner-verified.

Isolated models only, unwired (`docs/research/bug004_smelt_mechanics_baseline.md`, `7fa4a58`, CI 46901601573, 1,249 tests): a screen-ordering model (the popup is now optional) and a reconciliation model; a generic ACQUIRED title or a completed sequence never counts as proof. Observation-only `storage_trace.csv` is in RC3, S1 and S1b.

Remaining uncertainty: why the RC2 run left the gear; the overlay's persistence; what the routine's old confirm click does with no popup.
Outstanding: PM decision on production behavior (popup-conditional routine; gating on a verified outcome); readers for the inputs do not exist; no live trace of a storage-full routine exists.
Candidates: RC3 `51965f6` carries the trace only. Keep open.
```

## Comment 5: issue #5 (BUG-005)

```
<!-- status-sync 2026-12-02 -->
**Status (2026-12-02): open. Mechanism established; cause and match outcome unknown; timeout retained.**

Established (`docs/research/core_defect_original_evidence_findings.md`, `4e75901`): in the overnight session match 22 the closeout began at the MVP screen and held 90.06 s on a progression-type screen with the `acquired` marker but no `victory_header` (skip control 1.000, victory flag false); no match-ending or victory banner was classified, against 21 of 21 earlier matches (411 of 411 result-type samples carried the header). The 90 s protective timeout is retained unchanged. The match outcome is UNKNOWN and historical result evidence is unavailable (owner-confirmed); a missed marker and a non-victory ending cannot be separated. The match also had a 1,936 s combat run (earlier matches at most 49.5 s), recorded separately as unresolved anomaly A-1, not assumed to be the cause (`bug003_final_disposition`/findings commit `6fc2d36`).

Instrumentation (commit `ce95919`, branch only; not in RC3, S1 or S1b): the timeout now records the observed screen, victory verification status, markers, button history and screens seen, with identical decisions over 21 mocked scenarios.

Remaining uncertainty: the cause of the missing victory; what a defeat or draw screen looks like (none ever recorded).
Outstanding: no correction proposed; evidence is outcome-based (a recurrence under a build that carries the diagnostics).
Candidates: none contains a change. Keep open.
```

## Comment 6: issue #6 (Feature: Arcana Store) and BUG-006

```
<!-- status-sync 2026-12-02 -->
**Status (2026-12-02): open; development paused after the PM accepted the isolated accounting milestone. No live behavior exists or is approved.**

Offline only, nothing integrated (no frozen candidate imports any Arcana module): owner-verified 11-card Common Arcana catalog and mechanics baseline (`docs/research/arcana_requirements_baseline.md`); ranking; offline recognition readers and robustness assessment (`002b08f`, CI 46767119198; `2ad59ab`); isolated, match-scoped accounting and ownership model (`a153fc3`, CI 46802219596, 1,159 tests). Recognition has no production thresholds or gates.

BUG-006 (a designation, not an issue number; no separate issue exists, recorded here to avoid a duplicate): "Unresolved Arcana transaction bypasses purchase limits". D2, D4, D5 and D7 are addressed only in the isolated model; D1 and D3 stay as labeled safeguards; D6 and D8 remain open. The legacy controller `scripts/arcana_controller.py` is unchanged (docstring only) and still has the defect, so BUG-006 stays open.

Remaining uncertainty: recognition accuracy beyond one machine and 28 correlated frames; the decisive confirmation signal; other characters and resolutions.
Outstanding: all live behavior (store recognition thresholds, controller integration, any purchase) is unapproved. No further Arcana research, evidence collection or accounting work is scheduled.
Candidates: none. Keep open.
```

## Comment 7: issue #7 (Feature: screen-aware startup)

```
<!-- status-sync 2026-12-02 -->
**Status (2026-12-02): open. No candidate accepted. S1b is the comparison baseline; S1c is development history.**

Established: S1 (`cb3c624`) was run once live by the owner (positive path fine, defect found: first final-summary sample 3.532 s, click 3.990 s) and is superseded. S1b (`b6f5954`, CI run 46667793867, 17/17; 12 of 13 mutations caught) fixes it with an exact guard (three consecutive final-summary samples over at least 1.0 s). The owner installed S1b separately and the PM confirmed: manifest identifiers matched, 7 of 7 SHA-256 checks passed, the frozen console `wave-check` exited 0 (PASS lines not captured), shipped settings inspected. Requirement-level matrix: `docs/research/feature7_acceptance_readiness.md` (`b6eb730`, CI 46906692331).

PM decision on S1c (2026-12-02): its implementation (`ad9db26` to `67b8ae7`) is retained as development history only; it is NOT an accepted candidate, its behavior is not to be expanded, no packaging or production approval is granted, and an unobserved reward window must not be represented as verified absence of rewards.

Remaining uncertainty: no S1b behavior test has been run live; real defeat/draw screens have never been recorded.
Outstanding acceptance (Chrono-independent): S1b live Test 2 (the S1 defect case), Test 1, the no-click set, pause and focus, and the Chrono-ON hold (needs only the setting). Event-dependent: only the live reward-card case.
Candidates: S1b `b6f5954` (installed, behavior unverified); S1 `cb3c624` superseded; S1c none. Keep open.
```
