# Development log

Append dated entries with work completed, evidence, exact tested commit or artifact identity, test status, limitations and next action. Keep historical entries; add corrections explicitly. See PROJECT_STATE.md for the current checkpoint.

## 2026-11-28 — RC1 baseline and BUG-001
- Initial RC1 deployment: [46161274819](https://github.com/Behalter/BloodHuntAFK/actions/runs/46161274819); owner installed elevated Windows build and reported successful frozen wave-check and settings persistence. Focus-loss protection stopped accidental foreground change. No main merge or formal release.
- Owner reported Chrono Rush rewards not collected and Kingpin stun requiring manual intervention. Issues #1 and #2 remain open.
- Chrono correction d95a991ddbb3ccb3b35d3256d77d5bd37df97e98; [CI 46202528470](https://github.com/Behalter/BloodHuntAFK/actions/runs/46202528470) succeeded (121 tests reported passing). Elevated archive packaging checked; execution on owner PC pending.

## 2026-11-28 — BUG-002 offline research
- Feature branch HEAD confirmed identical to BUG-001 correction before research. Recovered private recording, prototype and template from Library. Reproduced narrow label test, then found missing stun events and a disabled-HUD/cooldown ambiguity. Investigated additional Q HUD evidence and separate comparison recording.
- Prior session reported 24/24 synthetic standalone tests and 312 recorded-frame classifications; see PROJECT_STATE.md for numbers and limitations. No integrated runtime correction, full regression rerun or RC2 build.
- Direct git network unavailable; connector access verified. Initial prototype text blob hash mismatch: not attached. Exact isolated checkpoint ZIP uploaded with matching Git blob SHA efed04167c2c6fa3105580fac1d967b91b0caa0a. Owner received separate broader research backup.
- Owner requested permanent cross-chat continuity; agreed to repository checkpoints and incremental updates. This documentation/research checkpoint preserves work in progress without changing application code or publishing raw evidence. Next action: verify recovered isolated candidate and establish integrated validation plan from current source.

## 2026-11-28 — research source transfer and policy checkpoint
- Verified checkpoint HEAD and recovered archive; fresh local run of the expanded standalone suite: 36/36 passed, 0.156 s. Matched all four new source/test Git blob hashes to local files. Existing pause_recovery.py blob matches the archived dependency.
- Baseline documentation-only CI run 46217347975 reports success. No integrated runtime change in this checkpoint. Next: integrate recovery safely and exercise mocked runtime paths, then verify complete Windows CI.

## 2026-11-28 — proposed runtime integration
- Verified full baseline Windows CI run 46218262102, 157 tests passed in 0.304 s at 39213839bcded5aa21fe60e17ff335b32ded7e8c; all packaging and frozen checks succeeded.
- Recovered five prepared integration blobs and reviewed code/test fixtures, corrected fixture to include the capture immediately following replay. Attached runtime, preview helper, frozen check, workflow check and 14 mocked runtime tests to the feature branch. No game execution; new tests not yet run. Next action: inspect new CI for this commit and correct failures. No RC2 candidate or acceptance claim.

## 2026-11-28 — first integration CI and assertion correction
- Run 46220472250 at 15624b7a43f051d1cf86de5559296e887ea4165d: 170/171 passed in 0.361 s; packaging skipped. Failure: replay fixture counted activation and replay acknowledgements together. Source inspection confirms both event types intentionally use the same status. Test now separately asserts both events and the combined total; runtime unchanged.
- Prepared RC2 artifact naming in both workflows. Combined validation remains the deployment gate; separate elevated workflow changed to manual-only to prevent duplicate candidates. Next CI result pending; no accepted or published release.

## 2026-11-29 — RC2 CI passed, owner acceptance pending
- Windows CI run 46228172553, job 141237802088, exact tested commit 2303bcb0de86313d6c879204165acc85dffb5fc6: all 171 tests passed (0.413 s). Source/frozen recognition checks include 19 wave, 12 Chrono and 3 ability references; settings migration and both package integrity checks succeeded.
- Elevated RC2 artifact 15296478506 (62,605,688 bytes, expires December 13 UTC); non-elevated artifact 15296453914. No published release. See RC2_ACCEPTANCE.md for supervised acceptance and rollback. Both issues remain open until owner validation.

## 2026-11-29 — owner Windows acceptance stage 1
- Owner supplied elevated RC2 console wave-check output: all 3 ability, 19 wave and 12 Chrono references loaded; exit code 0. Frozen runtime smoke check passed on owner PC. GUI launch, settings retention/persistence, safety controls and defect acceptance remain outstanding. Next stage: verify GUI launch and settings persistence.

## 2026-11-29 — owner Windows acceptance stage 2
- Owner supplied requested GUI screenshots following reopening: GUI launch, retained primary settings and saved environment confirmation, 16x9 profile, 1920x1080 game window detected, stopped status. Stage 2 accepted on owner evidence. Screenshots not committed. Next: read-only screen recognition review while stopped. No runtime changes.

## 2026-11-29 — owner Windows acceptance stage 3A
- Owner Check Screen output confirmed foreground title Marvel Rivals, class UnrealWindow, 16x9 at 1920x1080. At threshold 0.80 all five scores were negative: replay .26, skip .33, LShift .28, portrait .31, storage .10. Captured check.png not yet reviewed; correctness of negative classifications and active safety controls remain unverified.

## 2026-11-29 — stage 3A screenshot review
- Owner-provided 1920x1080 Check Screen capture reviewed: Blood Hunt lobby; none of the five target templates is present. All five negative classifications are appropriate. Stage 3A passed for foreground detection and negative recognition only. Positive recognition and active safety control behavior are not yet verified. No screenshot committed; no runtime or settings change.

## 2026-11-29 — stage 3B capture review
- Stage 3B attempt: owner Check Screen capture was Thor hero selection with 8 seconds remaining, not an in-match HUD. Scores replay .13, skip .32, LShift .31, portrait .33, storage .12; all five correctly rejected at .80. Positive in-match recognition remains unverified. No threshold or source changes.

## 2026-11-29 — stage 3B positive replay recognition
- Stage 3B follow-up: owner-provided Check Screen screenshot and output show post-match defeat, with One More Round 1.00 correctly matched; skip .27, LShift .31, portrait .34, storage .19 correctly rejected at .80. Positive replay template recognition verified, not actual replay authorization or execution. Positive in-match HUD recognition and active safety controls remain unverified. No threshold/source change; screenshot not committed.

## 2026-11-29 — in-match recognition and startup stop
- Stage 3B completed: owner Check Screen screenshot showed first-wave preparation with actual HUD and Vampires Incoming banner. LShift 1.00 and portrait 1.00 correctly matched; replay .16, skip .35, storage .12 correctly rejected at .80. Read-only original template recognition passed; no runtime action was verified by this capture.
- Stage 4A startup stop: owner provided runtime log showing ABORTED: operator stop at 13.87 seconds elapsed, zero completed matches, Rune attempts, acknowledgements or interruptions. Startup stop passed. Elapsed session duration is not stop latency; active gameplay stop behavior not yet verified. Next: pause/resume and focus-loss safety observations, including fresh recognition and no input while paused or unfocused. Both defect acceptance checks remain pending.

## 2026-11-29 — pause/resume safety acceptance
- Stage 4B owner log: controller armed at 62.63 s; activation attempt 76.83 s, acknowledged 77.65 s; cancellation attempted 87.83 s; operator pause 88.88 s; resume 107.38 s with fresh recognition, counters and ending latch preserved; unresolved pre-pause cancellation led to protective stop at 108.45 s with no automatic retry. No attempts recorded during 18.50 s pause. Final totals: two attempts, one acknowledged, zero interrupted, zero completed matches. Pause/resume registration and conservative unresolved-action stop passed on log evidence; actual absence of device input was not independently measured. Uncomplicated resume, active F10 stop and focus-loss behavior on RC2 remain unverified. No BUG-001/002 acceptance inferred.

## 2026-11-29 — active-session focus-loss acceptance
- Stage 4C owner log: controller armed 64.68 s, one action attempted 79.36 s and acknowledged 80.18 s. Foreground changed to SearchHost.exe (different window handle); focus diagnostic and ABORTED: focus loss both recorded at 81.60 s. No subsequent attempts or refocus recorded. Final totals: one attempt, one acknowledged, zero interrupted, zero completed matches. Active-session focus-loss protection passed on log evidence; actual device input and sub-sample stop latency not independently measured. Uncomplicated pause/resume, active operator stop and both defect acceptance checks remain unverified.

## 2026-11-29 — BUG-003 triage and source review
- BUG-003 opened: https://github.com/Behalter/BloodHuntAFK/issues/3. Owner reports resume did not appear to continue; prior log confirms resume registration followed by unresolved-action protective stop. Source review: scripts/pause_recovery.py requires three stable observations; pending_reconciled requires original phase plus expected state. bloodhunt/wave_runtime.py retains pending action and terminates if reconciliation fails. Exact resumed screen/state not established. Pause/resume remains partial acceptance. Next work unit: input-free investigation of synthetic observation transitions, distinguishing historical unknown outcomes from present observations; preserve safety guards. No runtime change, no new regression execution, no RC2 release or issue closure.

## 2026-11-29 — BUG-002 live acceptance failed
- RC2 BUG-002 live acceptance FAILED (owner session 2026-11-29 01:06–01:11 local). Four activation/cancellation pairs acknowledged; last cancel at elapsed 264.27 s. HUD suspended 279.78 s; stun detected 281.29 s (label .369, disabled .925, normal .000); recovery pending; terminal STOPPED: resume state not verified within 30 seconds at 311.30 s. No fifth activation attempt, final counts 8 attempted/8 acknowledged/0 interrupted/0 matches. Private 149.91 s recording inspected using sampled frames: wave 4, Kingpin with alternating disabled/normal-looking HUD, Stunned visible around 68 and 90 s, owner-reported manual activation consistent with visible effect near 102 s, MVP then stationary victory rewards screen. Video/log not precisely time synchronized. Runtime had stopped; subsequent absence of navigation is not independent evidence of navigation defect; BUG-001 not exercised by this run. Exact cause of missing recovery verification not established. Next evidence: owner session diagnostic report (private), and offline observation analysis. No code change or new test execution; keep RC2 unreleased, all three issues open.

## 2026-11-29 — first verified Chrono claim and repeat Kingpin failure
- Second RC2 live acceptance session: BUG-002 reproduced (8/8 first-four-wave action acknowledgements; stun detection 237.25 s, scores label .334/disabled .923/normal .000; no fifth activation attempt; owner reports manual activation). Match-ending latch at 248.24 s before recovery timeout; victory verified, results navigated. BUG-001 first successful live case: reward-card availability 276.76 s, final summary verified, collection acknowledgement 293.78 s with reward confirmation and zero balance. Private 138.04 s 1920x1080 video sampled: Chrono card on left adjacent to claimable Esports card at video 116–117 s; 100-token reward confirmation and zero claimable balance at 134 s, zero persists at 136–137 s. Video ends before runtime termination. After collection, next-match request recorded 299.80 s; foreground handle absent and focus/geometry abort 300.27 s. Next match not verified; cause of missing foreground unknown. BUG-001 partial acceptance, consistency across layouts and negative cases not yet verified; BUG-002 failed twice; BUG-003 partial pause acceptance/open. Preserve existing guards. No runtime change, new tests, issue closure or release. Retain private session evidence and investigate offline.

## 2026-11-29 — private paired-session CSV analysis
- Private owner ZIP contained both requested sessions, each actions.csv and samples.csv. Offline CSV inspection: first 623 samples/21 action records; second 600 samples/52 action records; total 1223/73. Strictly after logged stun detection, first session 60 observations: 52 unknown/unknown, 5 combat/ready, 3 combat/cooldown; second session 23 observations through 248.688 s inclusive: 18 unknown/unknown, 1 combat/ready, 1 combat/cooldown, 1 combat/active, 2 match_ending/unknown. Neither contains three consecutive identical recognized gameplay phase/Rune observations in these windows. First four action pairs acknowledged in both. Logs lack per-frame ability detector confidence and therefore do not establish underlying detector-level cause of individual unknowns. Second archive confirms claim acknowledgement and terminal focus/geometry diagnostic after next-match request, but not reason for absent foreground. BUG-002 remains failed, BUG-001 partial success, BUG-003 open. Next: preserve evidence privately, input-free review of observation quality and diagnostic completeness; no runtime modifications or additional regression execution. No raw archive/logs committed.
