# Acceptance status: RC3, S1, S1b, S1c and the open issue register

Synchronized 2026-12-01 on the development machine from the repository records, GitHub API metadata and the PM's confirmation of owner work. Documentation only: no source, runtime, candidate or artifact was changed. Starting HEAD `a153fc3bbaeb046cf55b61a46b3eaea9fd1558ec`. This page consolidates; the build records (`RC3_ACCEPTANCE_PLAN.md`, `S1_CANDIDATE_RECORD.md`, `S1B_CANDIDATE_RECORD.md`, `S1C_REWARD_VISIBILITY_AUDIT.md`) and `PROJECT_STATE.md` keep the detail and the history.

## 1. How to read the labels

| Label             | Meaning                                                                                                                                                 |
|-------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------|
| Implemented       | The change exists in source.                                                                                                                            |
| Offline-validated | Unit tests, mocked-runtime checks and a successful CI run. Development-machine and CI results only.                                                     |
| Packaged          | A GitHub Actions build produced a downloadable artifact from a recorded source.                                                                         |
| Installed         | Someone installed it on the gaming PC. Needs a record.                                                                                                  |
| Owner-verified    | The owner ran or checked something on the gaming PC. Where the PM confirmed it, it is labeled PM-confirmed and was **not** reproduced by the developer. |
| Accepted          | An explicit acceptance decision exists. No candidate below has one.                                                                                     |
| No record         | The repository holds no record. This is **not** a failed test and **not** a pass.                                                                       |
| Not exercised     | The condition has not been run. This is **not** a pass.                                                                                                 |

Environments are kept apart everywhere: CI (GitHub Actions), development machine (offline, mocked), gaming PC (owner only).

## 2. Candidate status

| Candidate               | Source                               | Implemented | Offline-validated                                      | Packaged                           | Installed                                             | Owner-verified                                                                                     | Accepted                                      |
|-------------------------|--------------------------------------|-------------|--------------------------------------------------------|------------------------------------|-------------------------------------------------------|----------------------------------------------------------------------------------------------------|-----------------------------------------------|
| RC3 (frozen)            | `51965f6`                            | Yes         | Yes: CI run 46493125131 (14 of 14); 326 tests (dev)    | Yes (`15413531109`, `15412374619`) | Yes: two supervised sessions                          | Partial: see section 3                                                                             | No: frozen candidate under acceptance         |
| S1 (original)           | `cb3c624`                            | Yes         | Yes: CI run 46569393584 (17 of 17); 867 tests (dev)    | Yes (`15448514149`)                | Yes: owner session `wave_session_20261201_085519_078` | Partial: one session; positive path fine; the stability defect was found                           | No: superseded by S1b                         |
| S1b (stability)         | `b6f5954`                            | Yes         | Yes: CI run 46667793867 (17 of 17); 938 tests (dev)    | Yes (`15499800058`, `15498720686`) | Yes, PM-confirmed: `C:\!Games\BloodHuntAFK-S1b`       | Partial, PM-confirmed: install, manifest, 7 of 7 SHA-256, elevated `wave-check` exit 0 (section 4) | No: live final-summary acceptance outstanding |
| S1c (Chrono-compatible) | branch only (`ad9db26` to `67b8ae7`) | Yes         | Yes: CI run 46675000989 (14 of 14); synthetic fixtures | **No** (no artifact)               | No                                                    | No                                                                                                 | No                                            |
| Branch head             | `a153fc3`                            | n/a         | CI run 46802219596 (14 of 14); 1,159 tests (dev)       | Branch builds are not candidates   | n/a                                                   | n/a                                                                                                | n/a                                           |

The S1 and S1b runs are the dedicated candidate workflows (17 steps each); the RC3, S1c and branch-head runs are the standard validation workflow (14 steps), and S1c is not a candidate build. The PM verified all four run results independently.

## 3. RC3 acceptance results by environment

Frozen source `51965f6210669ac6542154217924364586991533`; checklist: `docs/RC3_ACCEPTANCE_PLAN.md`. RC3 is the frozen candidate **under acceptance**. Earlier wording that called it "the accepted candidate" meant the candidate designated for acceptance, not an acceptance decision.

| Check                                                                  | CI                              | Development machine                | Gaming PC (owner)                                                                                                           |
|------------------------------------------------------------------------|---------------------------------|------------------------------------|-----------------------------------------------------------------------------------------------------------------------------|
| Build, frozen `wave-check`, settings upgrade, archive checks           | Pass: run 46493125131, 14 of 14 | n/a                                | No record of the elevated `wave-check` output                                                                               |
| Offline regression                                                     | Included in the run             | 326 tests pass at that SHA         | n/a                                                                                                                         |
| Install and first launch, settings preserved, boss setting off         | n/a                             | n/a                                | No record (the sessions ran, so it was installed and launched)                                                              |
| Setting-OFF control session                                            | n/a                             | n/a                                | No record                                                                                                                   |
| Cadence (median 0.500 s; limit 0.6 s)                                  | n/a                             | n/a                                | Observed in two sessions: median 0.500 s, maxima 0.510 s and 0.501 s, none above 0.6 s                                      |
| Boss-phase path with the setting on                                    | n/a                             | Offline guard evaluation           | Observed: six upgraded frames bridging the last 2.5 s of one boss fight; four guard rejections, each a single unknown frame |
| Boss-phase negative checks (preparation, results, lobby, shop)         | n/a                             | n/a                                | No record of an itemized result. The four guard rejections are partial evidence only                                        |
| Kingpin stun recovery                                                  | n/a                             | n/a                                | Not exercised: no stun occurred in the supplied sessions                                                                    |
| Cancel aborted by the shop overlay (Finding A)                         | n/a                             | Reproduced from the CSVs           | Observed; PM classified it as an operator-triggered interruption (owner opened the store by hand)                           |
| Detector trace file behavior                                           | n/a                             | Bounded-size and overhead measured | Trace rows were present in the supplied sessions; the full checklist item has no itemized result                            |
| Storage routine trace (`storage_trace.csv`) and `sequence_done` timing | n/a                             | Overhead measured                  | No record                                                                                                                   |
| Chrono Rush live behavior (BUG-001)                                    | n/a                             | Source analysis only               | Not exercised in an RC3 Chrono window; the next window is 2026-12-04 to 2026-12-06                                          |

RC3 does not contain the P0 acknowledgement diagnostics, the BUG-001 D1/D2 summary, or any startup code. The raw session folders are private and not in the repository; only aggregates are recorded.

## 4. S1, S1b and S1c: what differs

S1 and S1b are **not** RC3 plus startup only. `git diff 51965f6 b6f5954` changes 16 files under `bloodhunt/` and `scripts/` (2,498 insertions).

| Content                                                                   | RC3 | S1  | S1b     | S1c     | Default                          |
|---------------------------------------------------------------------------|-----|-----|---------|---------|----------------------------------|
| Chrono correction, detector and storage traces, boss path                 | Yes | Yes | Yes     | Yes     | Boss path off                    |
| P0 acknowledgement diagnostics (`7f0565a`)                                | No  | Yes | Yes     | Yes     | Always on (diagnostic text only) |
| BUG-001 D1/D2 Chrono summary and SPACE context (`33cfb03`)                | No  | Yes | Yes     | Yes     | Observation only                 |
| Startup shadow (observation only)                                         | No  | Yes | Yes     | Yes     | `WAVE_STARTUP_SHADOW` off        |
| Lobby detector no longer needs the Chrono event icon                      | No  | Yes | Yes     | Yes     | Always on                        |
| Guarded startup replay (`WAVE_STARTUP_ADOPT`)                             | No  | Yes | Yes     | Yes     | Off                              |
| Replay with Chrono setting ON when the reward window is unobserved        | No  | No  | No      | **Yes** | Off (needs the adoption setting) |
| Exact final-summary guard (three consecutive samples over at least 1.0 s) | No  | No  | **Yes** | Yes     | With adoption                    |
| Arcana modules (offline, not imported by the runtime)                     | No  | Yes | Yes     | Yes     | Not used by the runtime          |

Each of S1 and S1b was built from `fb366c6` or `5cd2980` plus only its workflow and documents, so each contains every runtime change on the branch up to that point.

### 4.1 S1b owner evidence (PM-confirmed, not reproduced by the developer)

The PM confirmed that the following was done with the owner on the gaming PC:

| Item                                    | Record                                                                                                                                                                         |
|-----------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Installation                            | Installed separately at `C:\!Games\BloodHuntAFK-S1b`.                                                                                                                          |
| Manifest                                | Source and workflow identifiers matched the expected candidate.                                                                                                                |
| File integrity                          | All seven SHA-256 file checks passed.                                                                                                                                          |
| Elevated frozen console `wave-check`    | Completed with exit code 0. The individual PASS lines were **not captured**.                                                                                                   |
| Shipped settings                        | Inspected. The inspection result is not recorded beyond the fact that it was done; the CI build check shows all seven experimental or authorization settings default to False. |
| **Live exact-final-summary correction** | **Outstanding.** S1b has not been recorded as run against the defect it corrects.                                                                                              |

### 4.2 S1c

- **Behavior.** With `WAVE_STARTUP_ADOPT` on, a verified-victory final summary with an active One More Round button and an **unobserved** Chrono reward window replays once, where S1 and S1b held for the operator. The window is logged as unobserved, which shows only that it was not seen. Still blocking: a seen claimable card, a latched reward, an active ChronoFlow, partial coverage, an unverified victory, an inactive button, and the S1b guard. Settings stay off by default.
- **Live input behavior changed.** With Chrono on, startup adoption may click where S1 and S1b held. The change was committed during an assignment that restricted expanding live input (see `docs/S1C_REWARD_VISIBILITY_AUDIT.md`).
- **Evidence limits.** The tests use synthetic card observations; no real startup-time frame was used, so how often the detector would miss a card is unmeasured. The live adopter's event state is always unknown.
- **No candidate artifact exists.** Nothing is packaged, nothing is installed, and it has had no gaming-PC acceptance. The existing S1b artifact does not contain it and must not be used to test it.

## 5. Artifact expiration

| Artifact                                   | Id          | Digest (first and last 4 hex) | Created (UTC)    | Expires (UTC)    | Note                                                                  |
|--------------------------------------------|-------------|-------------------------------|------------------|------------------|-----------------------------------------------------------------------|
| RC3 elevated `BloodHuntAFK-v1.3-rc3-admin` | 15413531109 | `7ad0eaad` to `a737`          | 2026-11-30 19:16 | 2026-12-14 19:16 | Covers the 12-04 to 12-06 Chrono window plus about one week           |
| RC3 non-elevated validation                | 15412374619 | `47c351e6` to `ef88d`         | 2026-11-30 19:15 | 2026-12-07 19:15 | One day after the window closes; not rebuilt for expiry (PM decision) |
| S1 elevated                                | 15448514149 | `10bf6af8` to `e00d`          | 2026-12-01 03:34 | 2026-12-31 03:34 | Superseded by S1b                                                     |
| S1b elevated                               | 15499800058 | `63077797` to `dba7`          | 2026-12-01 14:30 | 2026-12-31 14:30 | Installed (PM-confirmed)                                              |
| S1b non-elevated validation                | 15498720686 | `f3d69485` to `6397`          | 2026-12-01 14:29 | 2026-12-15 14:29 |                                                                       |

Full digests are in the build records. All five were re-read through the API on 2026-12-01 and match; none had expired. After expiry an artifact can only be replaced by rebuilding from the recorded source, which produces a new id and digest. Branch pushes keep producing new artifacts named `...rc3...` with different ids; they are not RC3 and must not be installed for acceptance. The contents of the artifacts have not been read by the developer (that needs authentication).

## 6. Open issue register

| Id      | Subject                                                | Status                                                                                                                                                                         |
|---------|--------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| BUG-001 | Chrono Rush reward handling (issue #1)                 | Open, partially accepted. Correction preserved; no RC3 Chrono-window evidence yet. Observation diagnostics are in S1 and S1b, not in RC3.                                      |
| BUG-002 | Kingpin stun recovery (issue #2)                       | Open. Failed twice on RC2. RC3's boss-phase path (off by default) bridged one fight with no stun; stun recovery has not been observed.                                         |
| BUG-003 | Pause and resume (issue #3)                            | Open. The obsolete-pending patch stays unintegrated in `docs/proposals/bug003/`.                                                                                               |
| BUG-004 | Smelt outcome not verified (issue #4)                  | Open. RC3 adds observation-only storage diagnostics; no gaming-PC result is recorded.                                                                                          |
| BUG-005 | Closeout timeout                                       | Open. Existing evidence retained; no GitHub issue number is recorded in the repository.                                                                                        |
| BUG-006 | Unresolved Arcana transaction bypasses purchase limits | Open. A defect designation, not a GitHub issue number. The legacy controller still has the defect; the isolated accounting model is validated offline and not connected to it. |

## 7. Feature status

- **Feature #6 (Arcana Store):** **paused** after the PM accepted its isolated accounting milestone (CI run 46802219596, 14 of 14; 1,159 local tests). Source and tests are preserved. No further Arcana research, evidence collection or accounting work is scheduled. Nothing is connected to a purchase or the runtime. BUG-006 stays open.
- **Feature #7 (screen-aware startup):** S1, S1b and S1c as in section 2. Accepted: nothing. Outstanding: live exact-final-summary acceptance of S1b; for S1c, a candidate build, an installation and acceptance, none of which exist.

## 8. Outstanding verification relevant to the Chrono Rush period (2026-12-04 to 2026-12-06)

- RC3 results with no record (section 3) stay unrecorded rather than assumed to pass. The Chrono window is the first chance to exercise BUG-001 on RC3 live.
- S1b live final-summary acceptance, and any S1c work, are separate from RC3 and must not be mixed into RC3 acceptance.
- The gaming-PC `wave-check` PASS lines were not captured for S1b; capture them next time.
- The RC3 non-elevated artifact expires 2026-12-07, one day after the window.

## 9. Update after the pre-Chrono defect review (2026-12-01)

BUG-003, BUG-004 and BUG-005 stay open. New offline evidence, decisions needed and blockers are in `docs/research/pre_chrono_core_defects_review.md`. In short: BUG-003 has a verified, rebased, unapplied proposal awaiting a PM decision; BUG-005 is blocked on private closeout rows and a diagnostics decision; BUG-004 is blocked on a rewards-screen reference and a live trace. Nothing was installed, packaged or accepted.

## 10. Update after the diagnostics change (2026-12-01)

The BUG-003 (option B) and BUG-005 diagnostics exist on the development branch only. They are not in RC3, S1 or S1b and have not been packaged, installed or accepted. BUG-001 to BUG-006 stay open. Owner files still required, and the dispositions: `docs/research/core_defect_diagnostics_and_evidence.md`.

## 11. Update after the original evidence analysis (2026-12-01)

BUG-003, BUG-004 and BUG-005 stay open. The original RC2 session files were analysed (`docs/research/core_defect_original_evidence_findings.md`): the BUG-003 stop is explained (phase condition after an 18.5 s pause), the BUG-005 mechanism is established but the cause of the missing victory is not, and the BUG-004 cause is not established. Nothing was changed in the runtime, the protective stops, or any candidate.

## 12. Update after the engineering disposition (2026-12-02)

BUG-001 to BUG-006 stay open. BUG-003: final disposition in `docs/research/bug003_final_disposition.md`; the proposal is applicable (third rebase) and unintegrated. BUG-005: the match 22 outcome is unknown and unrecoverable; the prolonged combat is unresolved anomaly A-1 (no BUG designation); the 90 s timeout is retained. BUG-004: screenshot guide `docs/BUG004_SMELT_SCREENSHOT_GUIDE.md`. Nothing was installed, packaged or accepted.

## 13. Update after the BUG-004 asset recovery (2026-12-02)

BUG-004 stays open. No smelt reference screenshot exists or is recoverable (`docs/research/bug004_reference_asset_recovery.md`); the owner checklist is reduced to the screens that can show whether a smelt happened (`docs/BUG004_SMELT_SCREENSHOT_GUIDE.md`). Nothing was changed in the runtime or the smelting routine.

## 14. Update after the manual smelt assessment (2026-12-02)

BUG-004 stays open. One owner-confirmed manual smelt completed without a confirmation popup and reconciles exactly in currency and item count (`docs/research/bug004_manual_smelt_evidence.md`); the historical RC2 failure is not explained. Nothing was changed in the runtime, the smelting routine or any candidate.

## 15. Update after the outcome model reconciliation (2026-12-02)

BUG-004 stays open. Two pure, unwired outcome models now represent the manual evidence (`docs/research/bug004_smelt_mechanics_baseline.md`); the owner-verified behavior (no popup without Legendary gear, exact reconciliation) is kept apart from the historically documented Legendary popup. The historical RC2 failure is not explained and nothing in production behavior changed.

## 16. Update after the BUG-002 assessment (2026-12-02)

BUG-002 stays open. Both original RC2 failures are explained offline as a boss-phase recognition blind spot, not as a stun-recovery defect; stun recovery has never been exercised on a real stun with recognition working, and RC3's live boss-phase observation had no stun (`docs/research/bug002_final_engineering_assessment.md`). No candidate, input, recovery or protective-stop change was made.

## 17. Update after the Feature #7 readiness review (2026-12-02)

No Feature #7 candidate is accepted. S1b: installed and integrity-checked (PM-confirmed); none of its behavior tests has been run; the requirement-level matrix is in `docs/research/feature7_acceptance_readiness.md`. S1c: branch only; its live-input scope deviation still awaits a PM disposition. Everything outstanding for S1b is independent of Chrono Rush except the live reward-card case.
