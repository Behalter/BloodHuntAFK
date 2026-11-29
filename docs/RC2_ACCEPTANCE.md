# v1.3 RC2 — owner acceptance

Candidate: [elevated Windows artifact](https://github.com/Behalter/BloodHuntAFK/actions/runs/46228172553/artifacts/15296478506).
[Tested commit](https://github.com/Behalter/BloodHuntAFK/commit/2303bcb0de86313d6c879204165acc85dffb5fc6), [successful CI](https://github.com/Behalter/BloodHuntAFK/actions/runs/46228172553). 171/171 tests. Artifact expires December 13, 2026 UTC. CI does not establish live Windows acceptance.

## Installation and rollback
1. Stop and close RC1. Preserve its complete installation and settings.py.
2. Download the RC2 artifact while signed into GitHub; extract outer archive and then the contained release ZIP into a separate folder. Keep its new executable, internal libraries and supplied recognition bundles together.
3. Save a copy of the fresh RC2 settings.py, then copy only the existing RC1 settings.py into the new installation. Do not overwrite RC2 binaries or recognition bundles. Confirm settings load, persist after reopening, and match the intended configuration. No new settings are required by BUG-002.
4. From elevated PowerShell opened in the new installation, run ` .\\BloodHuntAFK-console.exe wave-check` (omit leading space if copied). Check exit code 0 and output showing 19 wave, 12 Chrono, 3 ability references.
5. On any unexpected behavior, stop, preserve session logs privately, close RC2 and use the unchanged RC1 folder if rollback is needed. Do not overwrite or delete the only settings backup.

## Acceptance observations
Record pass/fail/not exercised for launch, settings persistence, window recognition, frozen check, pause/resume, stop, focus-loss handling and normal observed lifecycle. Keep tests supervised; do not count an unobserved condition as passed.
- BUG-001: available Chrono rewards, varied card positions, no unrelated card confusion, empty reward state, correct continuation.
- BUG-002: observed Kingpin interruption, blocked versus clear HUD, actual Rune state after recovery, no mistaken acknowledgement, repeated interruption, focus/pause/stop and match-ending behavior. A manual intervention is not a successful automatic recovery.
- Record unexpected behavior rather than attempting to bypass an abort or input safeguard. Use ordinary operator controls and end the session if uncertain.

## Evidence and disposition
Session diagnostic directory is under debug/wave_session_* in the installation. Relevant files are actions.csv and samples.csv. Record actual match and time, expected/observed behavior, manual interventions and termination reason. Relevant event names include stun_detected, stun_recovery_pending, stun_redetected, stun_recovered, interrupted, reconciled, acknowledged and input_disabled. These are observations, not proof of causation. Keep raw logs and recordings private; provide only relevant diagnostics when requested. Leave both issues open until acceptance. No formal release or main merge without owner approval.

## Acceptance results to date
- 2026-11-29: elevated Windows console wave-check PASS (owner-provided output); 3 ability, 19 wave and 12 Chrono references; exit code 0. Remaining observations not yet verified. Next: GUI launch and settings retention/persistence.

- Stage 2: PASS on owner-provided GUI screenshots following requested reopening. Expected primary settings displayed and game window detected at 1920x1080; no gameplay or active safety control behavior demonstrated. Next: Check Screen while stopped.

- Stage 3A: Owner Check Screen output confirmed foreground title Marvel Rivals, class UnrealWindow, 16x9 at 1920x1080. At threshold 0.80 all five scores were negative: replay .26, skip .33, LShift .28, portrait .31, storage .10. Captured check.png not yet reviewed; correctness of negative classifications and active safety controls remain unverified.

- Owner-provided 1920x1080 Check Screen capture reviewed: Blood Hunt lobby; none of the five target templates is present. All five negative classifications are appropriate. Stage 3A passed for foreground detection and negative recognition only. Positive recognition and active safety control behavior are not yet verified.

- Stage 3B attempt: owner Check Screen capture was Thor hero selection with 8 seconds remaining, not an in-match HUD. Scores replay .13, skip .32, LShift .31, portrait .33, storage .12; all five correctly rejected at .80. Positive in-match recognition remains unverified. No threshold or source changes.

- Stage 3B follow-up: owner-provided Check Screen screenshot and output show post-match defeat, with One More Round 1.00 correctly matched; skip .27, LShift .31, portrait .34, storage .19 correctly rejected at .80. Positive replay template recognition verified, not actual replay authorization or execution. Positive in-match HUD recognition and active safety controls remain unverified. No threshold/source change; screenshot not committed.

- Stage 3B completed: owner Check Screen screenshot showed first-wave preparation with actual HUD and Vampires Incoming banner. LShift 1.00 and portrait 1.00 correctly matched; replay .16, skip .35, storage .12 correctly rejected at .80. Read-only original template recognition passed; no runtime action was verified by this capture.
- Stage 4A startup stop: owner provided runtime log showing ABORTED: operator stop at 13.87 seconds elapsed, zero completed matches, Rune attempts, acknowledgements or interruptions. Startup stop passed. Elapsed session duration is not stop latency; active gameplay stop behavior not yet verified. Next: pause/resume and focus-loss safety observations, including fresh recognition and no input while paused or unfocused. Both defect acceptance checks remain pending.

- Stage 4B owner log: controller armed at 62.63 s; activation attempt 76.83 s, acknowledged 77.65 s; cancellation attempted 87.83 s; operator pause 88.88 s; resume 107.38 s with fresh recognition, counters and ending latch preserved; unresolved pre-pause cancellation led to protective stop at 108.45 s with no automatic retry. No attempts recorded during 18.50 s pause. Final totals: two attempts, one acknowledged, zero interrupted, zero completed matches. Pause/resume registration and conservative unresolved-action stop passed on log evidence; actual absence of device input was not independently measured. Uncomplicated resume, active F10 stop and focus-loss behavior on RC2 remain unverified. No BUG-001/002 acceptance inferred.

- Stage 4C owner log: controller armed 64.68 s, one action attempted 79.36 s and acknowledged 80.18 s. Foreground changed to SearchHost.exe (different window handle); focus diagnostic and ABORTED: focus loss both recorded at 81.60 s. No subsequent attempts or refocus recorded. Final totals: one attempt, one acknowledged, zero interrupted, zero completed matches. Active-session focus-loss protection passed on log evidence; actual device input and sub-sample stop latency not independently measured. Uncomplicated pause/resume, active operator stop and both defect acceptance checks remain unverified.

- BUG-003 opened: https://github.com/Behalter/BloodHuntAFK/issues/3. Owner reports resume did not appear to continue; prior log confirms resume registration followed by unresolved-action protective stop. Source review: scripts/pause_recovery.py requires three stable observations; pending_reconciled requires original phase plus expected state. bloodhunt/wave_runtime.py retains pending action and terminates if reconciliation fails. Exact resumed screen/state not established. Pause/resume remains partial acceptance. Next work unit: input-free investigation of synthetic observation transitions, distinguishing historical unknown outcomes from present observations; preserve safety guards. No runtime change, no new regression execution, no RC2 release or issue closure.
