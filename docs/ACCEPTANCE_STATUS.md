# Acceptance status: the authoritative register for RC3, S1, S1b, S1c and every open issue

Synchronized 2026-12-01 on the development machine from the repository records, GitHub API metadata and the PM's confirmation of owner work. Documentation only: no source, runtime, candidate or artifact was changed. Starting HEAD `a153fc3bbaeb046cf55b61a46b3eaea9fd1558ec`. This page consolidates; the build records (`RC3_ACCEPTANCE_PLAN.md`, `S1_CANDIDATE_RECORD.md`, `S1B_CANDIDATE_RECORD.md`, `S1C_REWARD_VISIBILITY_AUDIT.md`) and `PROJECT_STATE.md` keep the detail and the history.

## 0. Authoritative register (2026-12-02)

**This section is the single authoritative acceptance register.** Sections 1 to 17 below are the history it was built from and are kept unchanged except where a note says a statement is superseded. Written on the development machine from existing repository records, GitHub API metadata and PM-confirmed owner evidence; documentation and project administration only. Starting HEAD `b6eb73050df2f6f7f3510af439819e396aba5671`.

**An offline test, a CI run or a mocked-runtime replay is never frozen-artifact acceptance or gaming-PC acceptance.** Nothing below is accepted unless a row says "accepted" and names its evidence.

### 0.0 Environment note (2026-12-02)

Claude Code may run on **either** Windows computer. The previous development computer (offline work; no `gh`, no GitHub write credentials) and the MSI gaming PC are both valid. On the MSI PC (observed 2026-12-02: hostname `MSI`, IPv4 192.168.1.2, candidate installs under `C:\!Games`, private evidence under `C:\!Transfer`, no mapped `T:\`), the permanent workspace is `%USERPROFILE%\Documentsepo_projects\BloodHuntAFK` with a repository-local `.venv` (Python 3.13, pinned `requirements.txt`; git-ignored). Running on the gaming PC does not change the rules: never launch the game, never modify installs under `C:\!Games`, never commit or alter private evidence under `C:\!Transfer`.

### 0.1 Formal PM decision on S1c (2026-12-02)

- S1c's existing implementation (commits `ad9db26` to `67b8ae7`, on the development branch only) is **retained as development history**.
- S1c is **not promoted to an accepted candidate**, and its behavior is **not to be expanded further**.
- **S1b (`b6f5954`) is retained as the established comparison baseline.**
- An **unobserved reward window must not be represented as verified absence of rewards.** (Today S1c logs it as `chrono_window_unobserved`; a test asserts no "forfeit", "lost", "missed" or "accepted" wording. Any future text must keep that distinction.)
- **No S1c packaging or production approval has been granted.** No S1c candidate artifact exists.
- This resolves the scope decision left open by `docs/S1C_REWARD_VISIBILITY_AUDIT.md` section 6.

### 0.2 State of every defect and feature

Legend: **Yes**, **No**, **Partial**, **n/a**. Revisions are named in 0.3.

| Item                             | Investigation complete                                                | Correction in a frozen candidate                                            | Isolated model only                                     | Proposal retained, unintegrated                                    | Diagnostic instrumentation                                                 | Acceptance outstanding                                                                      | Event-dependent evidence outstanding     |
|----------------------------------|-----------------------------------------------------------------------|-----------------------------------------------------------------------------|---------------------------------------------------------|--------------------------------------------------------------------|----------------------------------------------------------------------------|---------------------------------------------------------------------------------------------|------------------------------------------|
| BUG-001 Chrono (issue #1)        | Partial: source analysis done, no defect demonstrated, cause unproven | Yes: card-local detector correction in RC2 and frozen RC3                   | Chrono event-state model (unwired)                      | None                                                               | Per-match summary and SPACE context: S1, S1b, branch (**not RC3**)         | **Yes**: varied card positions, empty claims, continuation; partial live acceptance only    | **Yes** (Chrono Rush window)             |
| BUG-002 Kingpin (issue #2)       | **Yes** (final offline assessment)                                    | Yes: boss-phase recognition cue in RC3, **default off**; recovery unchanged | No                                                      | None                                                               | `detector_trace.csv` in RC3 and later builds                               | **Yes**: supervised Kingpin fight with a stun, cue on; stun recovery never run live         | No (needs a Kingpin stun, not the event) |
| BUG-003 Pause/resume (#3)        | **Yes** (stop cause established from the original files)              | **No** (RC3 behaves as RC2)                                                 | No                                                      | **Yes**: obsolete-pending retirement (rebased patch)               | Stop text with pause duration, pending tap, resumed state: **branch only** | **Yes**: PM decision on integrating the proposal; live verification of whichever is chosen  | No                                       |
| BUG-004 Smelt outcome (#4)       | Partial: RC2 cause **not established**; manual smelt reconciled       | **No** (RC3 adds observation only)                                          | **Yes**: screen-ordering model and reconciliation model | **Yes**: gating on a verified outcome (design phase 3, unapproved) | `storage_trace.csv`: RC3, S1, S1b, branch                                  | **Yes**: production behavior unresolved; no live trace of a storage-full routine exists     | No                                       |
| BUG-005 Closeout timeout (#5)    | Partial: mechanism established; cause and match outcome **unknown**   | **No** (timeout retained unchanged)                                         | No                                                      | None                                                               | Closeout stop text with screen, victory status, markers: **branch only**   | Outcome-based only: a recurrence under a build that carries the diagnostics                 | No                                       |
| BUG-006 Arcana limits (no issue) | **Yes** (D1 to D9 dispositions)                                       | **No**                                                                      | **Yes**: isolated accounting and ownership model        | **Yes**: connecting the model to the controller (unapproved)       | None                                                                       | Open while the legacy controller defect remains                                             | No                                       |
| Feature #6 Arcana (issue #6)     | Offline phases complete; **paused**                                   | **No** (Arcana modules are in source; nothing in production imports them; see 0.8 for what is and is not verified about packaging)                       | **Yes** (catalog, ranking, accounting, readers)         | **Yes**: any live purchase behavior (unapproved)                   | None                                                                       | Everything live: no recognition thresholds, no controller integration, no purchase          | No                                       |
| Feature #7 S1 (issue #7)         | n/a                                                                   | S1 `cb3c624`: has the stability defect; **superseded**                      | n/a                                                     | n/a                                                                | Startup shadow rows                                                        | None (superseded)                                                                           | n/a                                      |
| Feature #7 S1b                   | **Yes** (readiness matrix)                                            | S1b `b6f5954`: exact final-summary guard; installed, integrity-checked      | n/a                                                     | n/a                                                                | Startup shadow rows                                                        | **Yes**: no behavior test has been run live (Test 2, Test 1, no-click set, pause and focus) | Only the live reward-card case           |
| Feature #7 S1c                   | Offline complete                                                      | **No** (no artifact; development history, **not accepted**)                 | n/a                                                     | **Retained as history, not to be expanded or packaged** (PM)       | `card_frames_evaluated` and unobserved-window wording                      | **None sought**: no promotion approved                                                      | Yes, but no live S1c work is approved    |

Not repeated here: which test counts and CI runs back each row (they are in the research documents named in the issue updates).

### 0.3 Revisions and candidates

| Name                          | Source or artifact                                                                                                                           | Status                                                                                                  |
|-------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------|
| RC3 (frozen)                  | `51965f6210669ac6542154217924364586991533`; CI run 46493125131 (14 of 14); elevated artifact 15413531109, non-elevated 15412374619           | **ACCEPTED 2026-12-02 as the core v1.3 baseline** (PM recommendation, explicit owner approval; see 0.14); not published; installed and used in two owner sessions |
| S1                            | `cb3c624ea90be65322cf82ef963803f99f0b6f89`; run 46569393584; artifact 15448514149                                                            | Installed and run once; superseded by S1b                                                               |
| S1b                           | `b6f5954bc47b661c549818c0be67f4a72fdbf4be`; run 46667793867; artifacts 15499800058, 15498720686                                              | Installed and integrity-checked (PM-confirmed); behavior tests outstanding; **the comparison baseline** |
| S1c                           | `ad9db26` to `67b8ae7` on the branch; run 46675000989                                                                                        | Development history; **no artifact; not accepted**                                                      |
| Development branch            | `feature/wave-aware-rune`; HEAD at the start of this change `b6eb730`; CI run 46906692331 (14 of 14), 1,271 tests                            | Not a candidate; branch builds are not RC3                                                              |
| Isolated models and proposals | Arcana accounting `a153fc3`; BUG-004 models `7fa4a58`; BUG-003 rebased patch `6fc2d36`; BUG-002 replay `4b91507`; stop diagnostics `ce95919` | Offline only; none is in a frozen candidate                                                             |

### 0.4 Remaining backlog

**A. Chrono-independent requirements** (priority order)

| #  | Requirement                                                                                                                                                                      | Owner of the next step             |
|----|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------|
| A1 | S1b live behavior tests: Test 2 (the S1 defect case), Test 1, the no-click set, pause and focus, and the Chrono-ON hold (the setting only)                                       | Owner, gaming PC                   |
| A2 | RC3 checklist items with no record: first-launch and `wave-check` output, the setting-off control session, `storage_trace.csv` behavior, the itemized boss-phase negative checks | Owner, in sessions already planned |
| A3 | BUG-002: a supervised Kingpin fight with a stun and `WAVE_BOSS_PHASE` on (it needs the fight, not the event)                                                                     | Owner, when a Kingpin stun occurs  |
| A4 | BUG-003: the PM decision to keep the stop, or integrate the retained proposal                                                                                                    | PM                                 |
| A5 | BUG-004: the PM decision on production behavior (popup-conditional routine; gating on a verified outcome); no readers exist                                                      | PM                                 |
| A6 | ~~Capture the individual `wave-check` PASS lines on the next run~~ **DONE 2026-12-02** (owner-executed, elevated; see 0.14)                                                                                                                   | Owner                              |
| A7 | ~~Post the issue updates drafted in `docs/ISSUE_UPDATES_2026-12-02.md`~~ **DONE 2026-12-02**: all seven comments posted by the PM; IDs recorded in that file                    | PM (complete)                      |

**B. Chrono-dependent requirements**

| #  | Requirement                                                                                                                                                                                      |
|----|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| B1 | BUG-001 live acceptance on frozen RC3 in a Chrono window (next 2026-12-04 to 2026-12-06): varied card positions, empty claims, continuation                                                      |
| B2 | The live reward-card stop condition of the S1b checklist (a reward card on screen), and any live evidence about S1c's unobserved-window behavior, which is **not sought** under the S1c decision |
| B3 | The Chrono per-match summary rows (S1 and S1b only, not RC3) cannot be validated in an RC3 session                                                                                               |

**C. Naturally occurring evidence opportunities** (nothing is requested; keep the files if they occur)

| #  | Opportunity                                                                          | Helps                         |
|----|--------------------------------------------------------------------------------------|-------------------------------|
| C1 | A Kingpin stun with the boss-phase cue on                                            | BUG-002                       |
| C2 | A pause with a tap pending, on a build that carries the stop diagnostics             | BUG-003                       |
| C3 | A storage-full event with `storage_trace.csv` (RC3, S1 or S1b)                       | BUG-004                       |
| C4 | A closeout timeout or a very long final combat, on a build with the stop diagnostics | BUG-005 and anomaly A-1       |
| C5 | A defeat or draw summary screen                                                      | S1b requirement B-12; BUG-005 |
| C6 | A Chrono reward window while a Chrono-enabled build runs                             | BUG-001                       |

**D. Unapproved or unintegrated engineering proposals** (none is approved; none may be treated as accepted)

| #  | Proposal                                                                                           | Where it lives                                                           |
|----|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|
| D1 | BUG-003 obsolete-pending retirement                                                                | `docs/proposals/bug003/` (rebased patch, unapplied)                      |
| D2 | BUG-004 gating on a verified outcome; wiring either outcome model; readers for the inputs          | `scripts/storage_postcondition.py`, `scripts/smelt_outcome.py` (unwired) |
| D3 | BUG-006: connecting the isolated accounting model to a controller; replacing the legacy controller | `scripts/arcana_transactions.py` (unwired)                               |
| D4 | Feature #6 live behavior (recognition thresholds, controller, purchases)                           | Arcana modules (offline only)                                            |
| D5 | Boss-phase cue on by default                                                                       | Setting `WAVE_BOSS_PHASE`, default off                                   |
| D6 | S1c promotion, expansion or packaging                                                              | **Declined by the PM decision above**                                    |
| D7 | Feature #7 beyond S1b (hero or lobby adoption, mid-match adoption, difficulty selection)           | Design documents only                                                    |
| D8 | The Chrono event-state model                                                                       | `scripts/chrono_event_state.py` (unwired)                                |

### 0.5 Frozen candidate preservation (re-read through the GitHub API on 2026-12-02 14:58 UTC)

| Artifact                    | Id          | Source    | Digest prefix         | Expires (UTC)        | Days left | Status      | Local installation (known)                                         |
|-----------------------------|-------------|-----------|-----------------------|----------------------|-----------|-------------|--------------------------------------------------------------------|
| RC3 elevated                | 15413531109 | `51965f6` | `sha256:7ad0eaad50a6` | 2026-12-14 19:16     | 12.2      | Not expired | Installed by the owner (sessions run on it); location not recorded |
| RC3 non-elevated validation | 15412374619 | `51965f6` | `sha256:47c351e6f0c7` | **2026-12-07 19:15** | **5.2**   | Not expired | Not installed (validation build)                                   |
| S1 elevated                 | 15448514149 | `cb3c624` | `sha256:10bf6af8e0bb` | 2026-12-31 03:34     | 28.5      | Not expired | Installed and run once; location not recorded                      |
| S1b elevated                | 15499800058 | `b6f5954` | `sha256:63077797e90e` | 2026-12-31 14:30     | 29.0      | Not expired | Installed at its own folder (PM-confirmed)                         |
| S1b non-elevated validation | 15498720686 | `b6f5954` | `sha256:f3d694851f79` | 2026-12-15 14:29     | 13.0      | Not expired | Not installed                                                      |

All digests, sources and expiry times match the build records. **Approaching expiration:** the RC3 non-elevated validation artifact (about 5 days; the PM decided not to rebuild it for expiry) and, later, the RC3 elevated artifact (12 days, after the Chrono window) and the S1b validation artifact (13 days). **Nothing is rebuilt solely because of an approaching expiry.** The installed RC3, S1 and S1b folders on the gaming PC are unaffected by artifact expiry.

### 0.7 Core v1.3 release scope (PM decisions, 2026-12-02)

- **Frozen RC3 (`51965f6`) is the core v1.3 acceptance baseline.** This is **not** public release approval.
- The **current development branch is not an approved release candidate.** No new candidate is approved.
- **Features #6 and #7 are excluded** from the core v1.3 release scope. S1b remains the separate Feature #7 comparison baseline; S1c remains development history only.
- Later core diagnostic improvements (BUG-003/005 stop text, BUG-001 D1/D2 summary) **remain on the development branch**, pending a separate integration decision.
- All isolated models and retained proposals stay unwired or unintegrated. Existing protective stops are unchanged.

### 0.8 Packaging and reachability, stated precisely (2026-12-02)

Four different claims, kept apart. Evidence: static import analysis of the branch (2026-12-02), `BloodHuntAFK.spec`, `build.ps1`, and the S1b workflow's archive check.

| Claim | Arcana modules (`scripts/arcana_*.py`, `data/arcana/*.json`) | Standalone lobby detector |
|---|---|---|
| Present in source | **Yes** (development branch; not in RC3) | **Yes** |
| Included in packaged artifacts | **Not verified.** The spec packages only `settings.py` as data and builds from `BloodHuntAFK.py`, so PyInstaller would include only imported modules; `build.ps1` copies no `scripts/` or `data/`. No CI step checks the frozen archive for Arcana modules (the S1b step checks startup and Chrono-diagnostics modules only), and artifact contents have not been read. So inclusion is neither confirmed nor ruled out | Same: not verified |
| Imported by production | **No** (nothing under `bloodhunt/` or `BloodHuntAFK.py`, directly or lazily) | **No** (imported by tests and a research script only) |
| Active at runtime | **No** | **No** |

The earlier phrase "Arcana modules ship" is withdrawn: it asserted packaging inclusion without evidence.

### 0.9 Acceptance classification (2026-12-02)

Nothing below is accepted. "Candidate gate" means an item the existing RC3 checklist and register list as outstanding for core acceptance; **which item gates the release is a PM decision not made here.**

| Class | Items |
|---|---|
| Core acceptance items outstanding (RC3) | A2 (RC3 checklist items with no record), A6 (capture `wave-check` PASS lines), B1 (BUG-001 live acceptance in a Chrono window) |
| Known unresolved core defects (open, none accepted) | BUG-001 (partial), BUG-002 (needs a live stun, A3), BUG-003 (protective stop retained; A4 decision), BUG-004 (cause unknown; A5 decision), BUG-005 (cause and outcome unknown; timeout retained), anomaly A-1 (untracked) |
| Experimental features outside core scope | Feature #6 Arcana and BUG-006's legacy-controller defect (unimported modules); Feature #7 S1, S1b, S1c and the `WAVE_STARTUP_*` settings; S1b live behavior tests (A1) |
| Unapproved branch integrations | Stop-text and Chrono-summary diagnostics (unconditionally active on a branch build, not in RC3); D1 to D8 (BUG-003 patch, BUG-004 gating, BUG-006 wiring, Feature #6 live behavior, boss cue default-on, S1c, Feature #7 beyond S1b, Chrono event-state model) |
| Non-blocking documentation discrepancies | The lobby-detector row (corrected above); the Arcana packaging phrase (corrected above); stale "drafts" and BUG-005 wording (corrected 2026-12-02 earlier); older sections 1 to 17 still use "development machine" for work now done on either computer |

### 0.10 Final core release decisions (PM, 2026-12-02)

1. Core v1.3 includes the **opt-in wave-aware functionality**, not only the original timer baseline.
2. Chrono reward-collection acceptance is a **separate milestone** and does not automatically block core release.
3. Chrono-disabled isolation is supported by source inspection and existing synthetic tests; **live event-period isolation is unverified**.
4. **BUG-002 remains an outstanding core acceptance concern** (not waived).
5. **BUG-003** may be treated as a documented operational limitation; the protective stop is unchanged.
6. **BUG-004** remains an unresolved automatic-smelting limitation; manual smelting success does not establish routine success.
7. **BUG-005** may be treated as a documented operational limitation; the 90-second timeout is unchanged.
8. Features #6 and #7 remain outside core v1.3.
9. Later branch diagnostics remain deferred.
10. Frozen RC3 remains the core comparison baseline, **not an approved public release**.

Gates, disclosures, identities and go/no-go criteria: `docs/V1_3_RELEASE_DECISION_SHEET.md`. This refines the classification in 0.9: BUG-003 and BUG-005 are documented limitations, BUG-004 an unresolved limitation, BUG-002 an open core acceptance concern; none is accepted.

### 0.11 Release-preparation dispositions (owner and PM, 2026-12-02)

Historical defect reproduction is no longer a prerequisite for release consideration; open defects may remain documented limitations, and investigation is driven by new evidence.

- BUG-001: separate Chrono Rush acceptance milestone.
- **BUG-002: the documented operational limitation is accepted for release consideration; G2 Exit B is approved.** This does **not** establish that the defect is fixed. It remains open, and stun recovery has still never run live with recognition working.
- BUG-003: protective stop retained. BUG-004: automatic smelting outcome remains unverified. BUG-005: 90-second timeout retained.
- BUG-006: deferred to Feature #6. Anomaly A-1: investigate only on new evidence.
- Features #6 and #7 outside core v1.3; S1c development history only.

Review package: `docs/V1_3_RELEASE_REVIEW.md` (identities, integrity status, remaining checks N1 to N5, blockers versus incomplete evidence) and draft `docs/V1_3_RELEASE_NOTES.md`. Final publication needs explicit owner approval.

### 0.12 Verification results and workstreams (2026-12-02, gaming PC, non-actuating)

- **Workstream A (core v1.3):** RC3 archive and installed-file checks N1 to N5 completed except where noted; results are in `docs/V1_3_RELEASE_REVIEW.md` section 8. A6 (PASS lines) is satisfied by a scratch-copy un-elevated run of the frozen console.
- **Workstream B (Feature #7):** the S1b archive hashes to the recorded digest (`63077797...dba7`); all 1,079 files of the installed S1b folder are byte-identical to it; its installed `settings.py` equals the shipped one, all seven experimental settings `False` (closes the "recorded only as inspected" gap in B-05); the frozen S1b console `wave-check` run from a scratch extraction gave exit 0 with the five PASS lines (B-04, un-elevated). The S1 session archive exists on this machine; its exact cadence is recorded in `docs/research/feature7_acceptance_readiness.md` section 9. No live behavior test has been run (unchanged).
- **Workstream C (Feature #6):** 332 Arcana unit tests pass; no new verification gap identified; next deliverable and dependencies are in the development log entry of 2026-12-02. Feature #6 remains paused for live behavior.
- **Workstream D (Chrono Rush):** frozen RC3 identities unchanged; no Chrono investigation.

### 0.13 PM acceptance and open verification (2026-12-02)

- **Core v1.3:** the RC3 archive and installed-file integrity results are accepted. The preserved, integrity-verified archive satisfies artifact preservation. The configuration comparison is supporting evidence, not proof of the upgrade notification. **The elevated `wave-check` remains the final executable verification requirement**; owner instructions are in `docs/V1_3_RELEASE_REVIEW.md` section 9. Historical gameplay reproduction is not a release prerequisite.
- **Feature #7:** S1b integrity, configuration and offline stability evidence accepted; S1b remains the comparison baseline; no further offline investigation.
- **Feature #6:** an isolated offline data-contract check (`scripts/arcana_contract_check.py`, 35 tests in `tests/test_arcana_contract_check.py`) compares the ranking, transaction book and ledger data and reports contradictions without repairing them. It selects no action and nothing imports it. It does not establish that purchase confirmation, match boundaries or earned points are observed: with no decisive indicator registered, every confirmation is an operator statement (declared), the match boundary and points earned are declared, and the check reports each as declared or unknown.
- **Chrono Rush:** baseline preserved; no investigation.

### 0.14 Core v1.3 acceptance (PM recommendation and explicit owner approval, 2026-12-02)

**Frozen RC3 is accepted as the core v1.3 baseline.** The PM recommended acceptance and the owner explicitly approved. This is an acceptance of the frozen candidate, **not public release**: nothing is merged, tagged or published, and public publication needs separate owner approval.

- **Accepted identity:** source `51965f6210669ac6542154217924364586991533`; CI run 46493125131 (14 of 14); elevated artifact id 15413531109 (`sha256:7ad0eaad50a69ffef757d63d7061e27b685f19bb9c2f6e290bc002becfc1a737`). RC3 is not rebuilt or modified.
- **Final executable verification:** The owner-executed elevated console `wave-check` on the installed RC3 folder (output preserved at `C:\!Transfer\RC3_wave-check_elevated.txt`, written 2026-12-02 13:36 local; the file is UTF-16 and is not committed; its SHA-256 is `6a869063d24792fc6d7fd462a7c62e8d73937d717033e9944292863b7ce3b41b`) reads: five PASS lines (ability HUD runtime and 3 ability templates; frozen executable wave runtime and 19 templates; detector and storage trace diagnostics, 34 + 27 columns, observation only, no file written; experimental boss-phase recognition, 2 + 2 embedded template sets, off by default; Chrono Rush runtime and 12 templates) and `exit=0`. Read by Claude from the preserved file; the run itself was the owner's.
- **Accepted limitations are unchanged and not fixed:** BUG-002 (G2 Exit B), BUG-003 (stop retained), BUG-004 (smelting unverified), BUG-005 (90 s timeout retained), Chrono collection not fully accepted, and live Chrono-off isolation during an event unverified. Their GitHub issues stay open for evidence-driven triage.
- **Not claimed:** the RC3 checklist items with no record (A2, apart from what 0.12 and 0.13 verified), the setting-off control session, and the upgrade message remain unverified. No supervised owner session on RC3 is recorded as run for this decision.
- **Milestone:** the core v1.3 release-preparation milestone is **complete**. RC3 is the accepted comparison baseline. Feature #6, Feature #7 (S1b baseline; S1c history only) and Chrono Rush stay separate workstreams outside core v1.3. The draft release notes (`docs/V1_3_RELEASE_NOTES.md`) are not approved for publication.

### 0.15 Feature #6 and #7 next milestones (2026-12-02)

- **Feature #7:** the outstanding S1b acceptance items are consolidated into one checklist for an explicitly authorized test environment at the end of `docs/STARTUP_ADOPT_SUPERVISED_TEST.md`. B-01 to B-05 are satisfied; B-06 to B-17 need the owner's live tests and none is Chrono-dependent (B-17 needs only the setting); B-12 needs a real defeat or draw; B-18 stays event-dependent. S1b remains the baseline; S1c unchanged; nothing was run.
- **Feature #6:** evidence findings are in `docs/research/arcana_transaction_safety.md` section 10, pinned by `tests/test_arcana_recording_truth_dependencies.py`. Purchase confirmation: persistent consequences observed in 10 of 10 labeled selections, no negative case, **no indicator registered, PM decision pending**. Match boundary: specifiable from the runtime's boundary screens (300 of 300 counter increments), not independently verified. Points earned: never displayed; derivable only from balance plus confirmed spend; exact only from a complete history. Nothing implemented; Feature #6 stays paused for live behavior.

### 0.16 Feature #6 evidence-classification validation (2026-12-02)

PM decisions: purchase-confirmation observations stay **corroborating only** (no decisive-indicator registration); match-boundary evidence supports the documented mechanics but is not independently verified ground truth; points may be derived from complete records and partial records keep their uncertainty; balances above 2 stay unverified.

Validation with synthetic fixtures only. **Already satisfied by the existing models and tests (no change):** a balance fall corroborates but never confirms (`tests/test_arcana_transactions.py`, `test_arcana_accounting.py`); an unregistered indicator cannot confirm and the default book registers none; a corroborated click is not ownership and never reaches the ledger. **Gaps found and closed in the isolated contract check** (`scripts/arcana_contract_check.py`, 13 new tests; it only reports): a same-visit balance sequence that contradicts itself; a ledger declared history-complete while the book holds unresolved clicks or confirmed records of an unknown match (so its exact count is not supported); an operator confirmation contradicted by a balance reading, or by a second operator statement; and points declared for an unknown match. Each is reported as a finding, never repaired or downgraded. 46 mutations of the checker (30 earlier, 16 new) were all killed. No indicator was registered and no reader, action selection or runtime change was made. Unresolved: the owner-side items already listed in `docs/research/arcana_transaction_safety.md` section 10 (no negative case, no balance reader, balances above 2).

### 0.17 S1b recorded-screen validation (2026-12-02)

A new owner recording (a defeat followed by a full victory sequence) was played back offline through the exact S1b adopter source, decision only: 128 of 509 simulated start times end in a replay decision, all at least 1.001 s after the first final-summary sample, 0 violations of the S1b rule; no decision on any defeat screen; none with the Chrono setting on; the original S1 source on the same readings gives 72 decisions 0.501 s after the first summary sample. This is **offline evidence only, not live behavioral acceptance**; the S1b live tests in `docs/STARTUP_ADOPT_SUPERVISED_TEST.md` remain outstanding. Details: `docs/research/feature7_acceptance_readiness.md` section 10. The earlier live session with the experimental settings off is invalid for Feature #7 and is not reopened.

### 0.18 Feature #6 supplementary recording review (2026-12-02)

The third recording was inspected offline for missing Arcana evidence (`docs/research/arcana_transaction_safety.md` section 10.1). **No refused or unsuccessful selection and no balance above two** are in it (five of five selections succeeded; every balance was 1). It adds one independently observed match boundary (defeat summary through One More Round, Match Found, map title, hero selection, preparation with the first point), which fills the M12 recording gap for one boundary but does not verify the runtime's match counter over a session. No contradiction of M2, M3, M5 or M8; one unexplained repeat of an identical offer set across a selection. No evidence dependency is closed; the recording stays private.

### 0.19 Feature #6 higher-balance evidence (2026-12-02)

The fourth recording was verified against the original (`docs/research/arcana_transaction_safety.md` section 10.2; mechanics rows M2, M4, M6, M11 and M12 updated). **Closed:** balances 4 and 5 are displayed (3 unobserved); the unspent point balance resets at a match boundary (5 at the end of one match, 1 at the start of the next, with a new offer set); the One More Round route is recorded for a defeat and a victory. **Still open:** purchased-bonus reset (no purchase, no display), a refused selection, balance 3, and the runtime match counter against independent boundaries. A first reading that the shop closed at about 44 s was corrected to about 42.9 s. No model, reader or test changed; the footage stays private.

### 0.20 Feature #6 offline accounting milestone closed (2026-12-02)

The isolated accounting, ledger and contract-check modules were probed against the newly established facts (balances 4 and 5, the unspent-point reset, victory and defeat transitions). Everything already held except two missing consistency checks, now added to the isolated contract check with 7 tests (a balance read above the declared points plus confirmed spends; a balance above the standard five). Incomplete histories and unresolved purchases remain represented as uncertain. **The offline accounting milestone is closed.** The eight dependencies that cannot be resolved offline are listed in `docs/research/arcana_transaction_safety.md` section 10.3. Feature #6 stays paused for live behavior; nothing is wired.

### 0.21 Feature #7 offline integration validation on the exact S1b source (2026-12-02)

Run in an isolated scratch checkout of `b6f5954` (938 tests pass there), input interfaces mocked, nothing changed in S1b or RC3. Dispositions (offline only; none is live behavioral acceptance): **pause and resume consistency PASS** (74 pause and 26 resume tests plus the golden pause scenarios; a new test pins that a pause right after the click never yields a second click); **focus-loss consistency PASS** (11 tests: terminal, no click); **session-state transitions and accounting PASS** (adopted replays counted once and never as a match or victory; one summary per session); **separation of experimental and default configurations PASS** (setting off equals the pre-change runtime in every golden scenario; the adopter is imported only when the setting is on; shipped defaults off); **error handling and protective stops PASS** (a failing adopter or pause hook is contained and switched off; every stop unchanged); **duplicate-event protection: PASS for the repeated click, repeated rows and repeated summary, and one defect found**: the adopter's guards treat a sample with the SAME timestamp as a new sample (a clock moving backwards is handled, an equal time is not), so two distinct samples plus a repeated one satisfy "three consecutive samples". Provisionally low severity: the runtime loop as written takes one time per tick, but uniqueness of monotonic timestamps is not guaranteed and is **not claimed**, so the defect is not described as unreachable; it exists in S1b and the branch, is **not fixed** (no runtime change was approved) and is documented by an expected-failure test in `tests/test_startup_event_properties.py` that turns into a visible unexpected success when corrected (changing the `<` comparison to `<=` in the adopter's summary-run guard makes it pass). **Not establishable offline:** live pause and focus behavior, the click's landing and the real hand-off, real tick behavior; the consolidated live checklist in `docs/STARTUP_ADOPT_SUPERVISED_TEST.md` is unchanged.

### 0.22 Feature #7 offline engineering milestone concluded (2026-12-02)

PM decisions: the six integration properties have supporting offline evidence; the duplicate-timestamp defect is acknowledged, provisionally low severity, **not by itself an acceptance blocker**, and its expected-failure regression is preserved; frozen S1b is not modified; external behavioral requirements remain unverified. CI for `fd9f593` completed with success (run 46978407473).

Using the S1b requirement matrix (`docs/research/feature7_acceptance_readiness.md`) with the evidence added since:

| Class | Requirements |
|---|---|
| **Verified offline** (tests, goldens, recorded-screen playback through the exact S1b adopter; not live) | B-01 to B-05 (identity, integrity, side-by-side install, frozen `wave-check` exit 0, shipped defaults off); B-06 and B-07 (the click comes only after three consecutive final-summary samples at least 1.0 s apart, earliest 1.001 s after the first on a recorded victory, and the original S1 source decides at 0.501 s on the same readings); B-09 (an adopted replay is never a match or victory); B-11 (no decision on any recorded non-summary screen); B-14 (pause and focus); B-15 (one click per session, no key); B-16 (the 120 s stop); B-17 (the Chrono-ON hold, 0 decisions); the six integration properties of 0.21 |
| **Documented limitations** | Duplicate-timestamp defect (0.21); defeat and draw screens carry no named classifier label (a defeat read `unknown` or `conflict`, protected only by the missing victory header); recorded playback is 2 Hz from a variable-frame-rate recording of a 29 s steady summary that does not contain the original flicker, uses the adopter module rather than the executable, and does not model focus or pause; S1b holds when the Chrono setting is on and S1c is history only; the earlier live session with the experimental settings off is invalid and was not reopened |
| **Outstanding external behavioral requirements** (no offline evidence can establish them) | B-06 and B-07 live (Test 2, then Test 1); B-08 the click landing on One More Round in S1b (only the S1 live session and the same code path support it); B-10 the live hand-off to hero confirmation, preparation and arming; B-11 live; B-12 a live defeat (played back offline with no decision) and any draw, none recorded; B-13 a real held mouse button; B-14 live pause and focus; B-17 live Chrono-ON hold; B-18 a live reward card (event-dependent). Procedure: `docs/STARTUP_ADOPT_SUPERVISED_TEST.md` |

**History reconciliation:** the Feature #6 commit `d301276` (the contract check comparing balance readings with declared points, 7 tests, and the closed offline accounting milestone, section 0.20) is an ancestor of `fd9f593`, was pushed after the previous PM baseline `4d8980c`, and its CI run 46969612445 completed with success. The linear order since `97b8e59` is `4d23db3`, `6c20da3`, `4d8980c`, `d301276`, `fd9f593`; test counts 1,329, 1,329, 1,329, 1,336, 1,341 (one expected failure). Nothing was lost or rewritten.

### 0.23 Diagnostic collection utility (2026-12-02)

The repository had no collector for BloodHuntAFK session records (the owner's earlier `DIAG` and `R3` archives came from other, separate packages). `scripts/collect_diagnostics.py` is a new standalone, read-only, standard-library utility with owner instructions in `docs/COLLECT_DIAGNOSTICS.md`: it takes a session folder (by path, newest in a debug folder, or a chooser window), collects `.csv`, `.txt`, `.log` and `.json` files, records the candidate's manifest identifiers, program SHA-256 and `WAVE_*` settings when an install is named, lists missing expected files without creating them, excludes images, video, archives, programs, links and credential-like names by default, never writes inside the session or install, and writes a ZIP with a `.sha256` file. Validated with synthetic files only (24 tests, one skipped where symlinks need privileges, and 19 of 19 mutations killed); a smoke run found that the checksum file had Windows line endings that `sha256sum -c` rejects, fixed and pinned byte-exactly. It is not wired into the bot, not part of any candidate, and nothing private was collected into Git.

### 0.24 Independent release scopes and final scope decisions (2026-12-02)

Owner direction and PM decisions: Chrono Rush is not a general release gate. Feature #7 and Feature #6 are independent workstreams. RC3 (frozen) and S1b (comparison baseline) are preserved; nothing is reopened, built, packaged or published by this entry.

| Scope | Ordinary acceptance gates (must be met) | Event-specific compatibility gates (deferred; do not gate the release) | Documented limitations |
|---|---|---|---|
| v1.3, core RC3 | Accepted 2026-12-02. Open before publication: owner approval to publish and of the release notes, which must disclose the limitations | Chrono Rush acceptance (BUG-001 live in an event window) | BUG-002 (Exit B, defect not fixed), BUG-003 (stop retained), BUG-004 (smelting unverified), BUG-005 (90 s timeout), Chrono not fully accepted |
| v1.4, Feature #7 Auto Start (S1b baseline) | Live checklist tests 0 to 4 in `docs/STARTUP_ADOPT_SUPERVISED_TEST.md` (B-06 to B-11, B-13 to B-16); B-17 (Chrono setting ON holds, no click) stays an ordinary safety requirement; a packaged candidate and owner go-ahead (neither authorized yet); shipped `WAVE_STARTUP_*` settings default off | B-18 (never acts while a Chrono reward is on screen; needs a live reward card); S1c behavior | B-12 live (defeat or draw summary) is opportunistic: if none occurs it stays a limitation. The duplicate-timestamp defect stays documented, not fixed. **Chrono-off replay behavior must be disclosed:** with `WAVE_CHRONO` off S1b replays regardless of a reward card, so a reward could be skipped during an event |
| v1.5, Feature #6 Arcana Store | External implementation and acceptance dependencies (`arcana_transaction_safety.md` section 10.3, items 4 to 8): runtime match-boundary counter verified against independent boundaries; the earned-points balance reader; recognition (balance, shop-closed, set-replaced); the acknowledgement delay and round identity; connecting a controller and purchase, which fixes BUG-006 and needs production approval; live supervised purchase tests | None. Chrono Rush is not a dependency | Items 1 to 3 (decisive purchase-confirmation indicator, a refused selection, purchased-bonus reset) remain documented limitations **provided uncertainty is preserved: an unresolved click counts as spent for limits, an unknown stays unknown, and corroboration is never represented as confirmation** |
| Chrono Rush compatibility | Separate event-specific acceptance workstream | B-18, S1c, the full Chrono acceptance, and whether the Chrono-off replay needs a stricter guard than disclosure | Not a gate for v1.3, v1.4 or v1.5 |

The offline accounting and offline engineering milestones stay closed. Feature #6 items 4 to 8 stay open and external to the offline model.

### 0.25 S1b live behavioral acceptance results (2026-12-02, owner-run on the gaming PC)

Owner-run, supervised, S1b unmodified (installed program hashes unchanged; RC3 untouched). Settings: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_STARTUP_ADOPT`, `WAVE_STARTUP_SHADOW` and `WAVE_BOSS_PHASE` on, `WAVE_CHRONO` off except in the B-17 test (restored). Evidence is private: eight collector archives in `C:\!Transfer` (`diag_wave_session_20261202_*`), not in Git. Times are from `samples.csv` and `actions.csv`.

| Requirement | Result | Evidence (session) |
|---|---|---|
| B-07, B-11 progression and results; the S1 defect | **Pass** | Test 2 (`203340_811`): no click on progression or results; first summary sample 8.509 s, click 9.946 s (1.437 s later; S1 was 0.46 s) |
| B-06, B-08, B-09 (partly), B-10 (partly) | **Pass** | Test 1 (`205024_903`): the summary was already showing; click 1.427 s, first try, score 1.000, acknowledged 1.05 s later, matches 0, one adoption. The `adopted replays` counter is in the window stats and was not seen in the log |
| B-12 live defeat | **Pass** (accidental, owner) | `204058_390`: real defeat summary, no victory header, `unknown`, protective hold then protective stop; no click for 49.5 s |
| B-11 lobby, loading, hero selection, preparation | **Pass** | `205446_797` lobby 31 s; `205731_719` loading, hero selection (hold for operator), preparation; all `sends_input=no` |
| B-14 pause and resume on a summary | **Pass** | `210449_841`: paused at 0.3 s, resumed at 13.7 s, no input while paused, settling restarted, click 1.45 s after resume |
| B-13 held mouse button | **Pass** | `211059_686`: `ABORTED: startup replay preflight failed.`, no click |
| B-17 Chrono ON | **Pass** | `211339_984`: `hold_for_operator`, `chrono=on`, no click for 30 s (ended by owner leaving the game: `ABORTED: focus loss`, as designed) |
| B-14 game not in front at Start | **Pass, weak evidence** | `211534_370`: no session files written, `bot.log` shows 32 s with no assessment and no input; owner reported nothing clicked |
| B-15, B-16 | Not tested separately | B-15 holds across all sessions (one adoption, no keys); the 120 s stop was not run |
| B-18 | Deferred (Chrono-specific) | PM decision 2026-12-02 |

**Findings.**
1. **Observation O-1, one lost first click.** In Test 2 the first adoption click (9.946 s) moved the pointer and the button did not respond; the standard 5 s replay retry (`REPEAT_CLICK_AFTER`, main loop, not startup adoption) clicked at 15.371 s and the match search began 1.5 s later. It did not recur in the next two clicks (Tests 1 and 4). Cause unknown (possibly the game not yet accepting clicks 1.5 s after a SPACE press). Not classified as a defect on one occurrence; the checklist wording "clicks twice" does not distinguish this retry from adoption.
2. **Limitation L-1.** Started on the Victory (progression) screen, S1b only waits: it never advances progression or results (`future=latch_feed|space_advance`, decision only), so the owner must advance the screens; it stops after 120 s without arming. Disclose.
3. **Limitation L-2.** No click on a defeat summary (verified live). The owner asks whether defeat should also be replayed; this is a scope decision for the PM (a positive defeat recognition, stats handling, a new candidate and live test); not authorized by this entry. The main loop's own replay retry also requires the victory header at one place; not traced.
4. **Correction.** Blood Hunt has no draw screen (owner); "draw" in B-12 and the checklist is inapplicable.
5. Defects found in S1b: none. Regression: no code changed; the S1b and RC3 program files are unchanged (SHA-256 prefixes `51a21538`, `594fdd64`; `e667ebde`, `7f64a750`); CI for the tested source is unchanged and successful.

**Remaining v1.4 items.** B-16 (120 s stop) optional; elevated `wave-check` on S1b optional (B-04 is already PM-confirmed); the `adopted replays` counter in the window; the PM decisions on defeat adoption (L-2) and on a packaged v1.4 candidate and owner approval, which are not authorized yet.

### 0.26 v1.4 screen-aware startup: scope decisions and implementation (2026-12-02)

**PM and owner decisions.** S1b is accepted as the successful intermediate victory-summary milestone, not as the completed v1.4 Auto Start. The v1.4 scope is a screen-aware startup: start from whichever Blood Hunt screen is showing. Defeat adoption must not increment the victory count, and adoption statistics stay separate. Owner answers: defeat handling applies **both** at startup and when the bot dies in a run it is managing; a lobby with no established routine stays a **protective hold** (standalone lobby startup is out of v1.4, and PREPARE then START is not assumed to be a valid sequence); the smelting and Chrono routines that legitimately visit the lobby are unchanged. Chrono compatibility stays a separate workstream. RC3 and S1b are preserved.

**Implementation** (development branch, commits `c9595fc` and `d37f039`, CI run 47023280339 success). Three new settings, all default off: `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO`. With all three off the runtime is unchanged (the golden equivalence files still pass).

| Owner expectation | Mechanism | Evidence so far |
|---|---|---|
| Defeat screen with One More Round: start another round | A positive `DEFEAT` header marker (`scripts/defeat_marker.py`, an optional entry in `profiles/16x9/wave_templates.npz`, reference from the owner's 2026-12-02 defeat recording) labels defeat progression, results and summary. The same one-second summary rule and guarded click as a victory. Counted as `adopted defeat replays`, never a victory | The banner scored at least 0.993 on every defeat screen and at most 0.289 on about 260 other frames of three recordings. Offline and synthetic runtime tests; **no live run yet** |
| Progression or results (SPACE needed): press SPACE | At startup the adopter asks for the runtime's existing bounded SPACE rule (the SPACE template on two consecutive samples, 3 s apart, at most five presses, key not held). Never while a Chrono reward could be bypassed | Offline only |
| Character select: ensure Thor, Continue | With a verified Thor portrait and an active Confirm button the adopter hands over to the runtime's existing next-match wait, which makes its own single guarded Confirm and waits for the acknowledgement and preparation | Offline only. The original hero confirmation has been seen live in S1 and S1b sessions |
| Death during a managed run | The closeout accepts the defeat header like the victory header: advance, replay, `defeats` counter, `match_complete ... defeat`. The Rune acknowledgement accounting that gates a victory replay is logged and does not gate a defeat replay | Offline only. This is today an ABORT or a stop after about 90 s |
| Lobby without a routine | Unchanged: hold | Seen live (S1b) |

New counters: `defeats`, `adopted defeat replays`, `adopted advances`, `adopted hero hand-overs`; `adopted replays` and `victories` keep their meaning. 72 new tests (marker 17, adopter 32, runtime loop 23) plus fixture options; 1,437 tests pass (1 skipped, 1 expected failure). Mutation check: 21 of 24 deliberate breakages are caught; the other three are redundant guards (the machine already stops on focus loss, the runtime's wait already prevents a second hand-over, and the runtime already sets `replay_seen` on a hero frame).

**Known limits.** With `WAVE_CHRONO` on, a progression or results screen holds for the operator and is never advanced, because the Chrono event state is unknown (keep it off outside the event). A death with an unacknowledged Rune press followed by a storage-full warning still stops (the storage path keeps its accounting rule). The mid-run defeat banner before the DEFEAT header appears is not modelled. Hand-over and advance need `WAVE_STARTUP_ADOPT`.

**Next.** A packaged candidate and the live checklist (`docs/STARTUP_ADOPT_SUPERVISED_TEST.md`, section "v1.4 additions"); neither the packaging nor the live tests have been approved or run.

### 0.27 S2 unpublished test candidate built (2026-12-02)

Owner and PM approval: S2 is an **unpublished** v1.4 test candidate. No merge into main, no release, no tag, and v1.4 is not stable until acceptance is complete. RC3 and S1b are unchanged; S2 installs in its own folder.

| Item | Value |
|---|---|
| Source commit | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` (branch `candidate/s2`; the implementation is `c9595fc` and `d37f039`, CI on the feature branch run 47023280339) |
| Workflow | `S2 supervised candidate`, run 47025259155, success: all offline regressions, the source wave-check, the frozen console wave-check with the three new settings on, the frozen-archive module check (including `scripts.defeat_marker`), the defeat header in the shipped bundle, all ten experimental settings default off |
| Elevated artifact | `BloodHuntAFK-v1.4-S2-d14ec12-admin`, id 15679264881, 62,810,192 bytes, `sha256:6d1dc7f071df7ce33921467d51bcd86489e9e960761923cefc9c7dc359ffbc5b`, expires 2027-01-02 |
| Non-elevated validation | `BloodHuntAFK-v1.4-S2-d14ec12-validation-no-admin`, id 15680903423, `sha256:046d960f468abae4bc870f2218664ff10a565d0adb47233fba14f3786f8d4102`, expires 2026-12-17 |
| Location | the GitHub Actions run page (a download needs a signed-in browser); installed copy `C:\!Games\BloodHuntAFK-S2` once the owner has downloaded it |
| Documents | `docs/S2_CANDIDATE.md` (shipped as `S2_README.md`, with install, rollback and limitations), `docs/STARTUP_ADOPT_SUPERVISED_TEST.md` section "v1.4 additions" (shipped as `S2_SUPERVISED_TEST.md`) |

Live acceptance (checklist V1 to V8) has not been run.

### 0.28 S2 live acceptance results, V1-V8 (2026-12-02, owner-run on the gaming PC)

Owner-run, supervised, S2 unmodified (source `d14ec1218f6e99a7a7054b46be9ac3cadda95577`, CI run 47025259155, elevated artifact 15679264881, zip SHA-256 `6d1dc7f0...bc5b`; installed files matched `S2_MANIFEST.txt`). Settings: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO` on; `WAVE_CHRONO` off except V8 (restored). RC3 and S1b program hashes unchanged (`e667ebde`, `7f64a750`; `51a21538`, `594fdd64`). Evidence is private (collector archives in `C:\!Transfer`, `diag_wave_session_20261202_22*`), not in Git. **PM decision:** the V1-V8 results are accepted, subject to final release review.

| Test | Start state | Result | Evidence |
|---|---|---|---|
| V1 | Defeat summary | **Pass.** One click at 1.61 s (1.1 s after the first sample), score 1.000, `outcome=defeat`, match found 3.36 s, no victory frame | `222114_755` |
| V2 | Victory progression | **Pass.** One SPACE at 1.56 s, then one summary click at 4.94 s, match found 5.98 s (run twice; the second session also began here) | `222508_759`, `223750_086` |
| V3 | Defeat progression | **Pass.** One SPACE at 3.18 s, defeat verified 6.18 s, one click 6.56 s, match found 8.90 s | `222830_092` |
| V4 | Character select, Thor, active Confirm | **Pass.** Hand-over 1.06 s, one Confirm 1.62 s, CANCEL seen 2.61 s, Rune controller armed 16.6 s, first F acknowledged | `223106_970` |
| V5 | Death mid-run | **Pass.** `defeat_seen` 132.0 s, one SPACE 132.5 s, `match_complete: defeat and final summary confirmed` 135.4 s, one click, match found 136.4 s | `223750_086` |
| V6 | Victory summary (S1b Test 1) | **Pass.** Click 1.35 s after the first sample, score 1.000, acknowledged 1.04 s later. Test 2 is V2 | `224352_570` |
| V7 | Lobby; hero selection without Thor | **Pass.** `hold` (`state_not_recognized`) and `hold_for_operator` (`hero_confirm_evidence_missing`); no click and no key in either | `224748_805`, `224909_815` |
| V8 | Victory progression, `WAVE_CHRONO` on | **Pass as a protective hold.** `chrono=on`, no SPACE and no click for 19 s | `225351_376` |

**Recorded observations (no defects).**
1. **Recurring observation O-2, lost first click.** In V5's first segment (a victory summary after a SPACE advance) the first click at 4.94 s did not respond; the standard retry at 10.36 s (score 0.995) did, and the match search began 1.0 s later. The same pattern was seen once in S1b (O-1). It was not seen in V1, V2, V3 or V6. Occasional, recovered by the existing retry, cost about 5 s; cause unknown. Not classified as a defect.
2. **Defeat counter unverified.** The `defeats` and `adopted defeat replays` counters are held in the window's status line and are not written to the session files or `bot.log`. The files show the behaviour (`outcome=defeat`, `defeat and final summary confirmed`, zero victory frames, and the final line "Matches completed: 0"), which is consistent with a defeat not being counted as a victory, but the counters themselves were not independently established. **Unverified** until read from the window or logged.
3. Every `ABORTED: focus loss` in these sessions was the owner leaving the game to report; it is the designed stop, not a finding.
4. The collector exits with code 255 although the archive and checksum are written correctly; cosmetic.

**V8 scope.** V8 validates a temporary protective hold: while `WAVE_CHRONO` is on, a Victory progression is not advanced because the Chrono event state is unknown. It does **not** validate Chrono Rush compatibility. **PM decision:** this limitation is deferred to the separate Chrono Rush acceptance workstream; it is not a permanent intended behaviour and does not block ordinary v1.4 acceptance.

**Remaining before any release decision.** ChatGPT's final release review and the owner's and PM's release decisions. S2 is not merged, published or designated stable; no further candidate was built.
### 0.29 S2 formally accepted as the internal v1.4 baseline (2026-12-02)

**Decision (owner and PM).** Frozen S2 is approved as the accepted internal v1.4 baseline. S2 is source `d14ec1218f6e99a7a7054b46be9ac3cadda95577`, CI run 47025259155, elevated artifact `BloodHuntAFK-v1.4-S2-d14ec12-admin` (id 15679264881, zip SHA-256 `6d1dc7f071df7ce33921467d51bcd86489e9e960761923cefc9c7dc359ffbc5b`), installed at `C:\!Games\BloodHuntAFK-S2`. The basis is the live acceptance record in section 0.28 (V1 to V8 passed, no defects) and the PM's acceptance of it. **Feature #7 ordinary acceptance is closed.** This is internal acceptance: S2 is not merged, tagged or published, and no release is approved.

**Preserved.** The exact S2 candidate, installation and archive stay unchanged (the only edit to the installed folder was restoring `WAVE_CHRONO` to False during V8, as the procedure required). RC3 (`51965f6`) remains the accepted fallback; S1b (`b6f5954`) remains a historical milestone.

**Retained limitations.**
1. With `WAVE_CHRONO` on, a progression or results screen is held for the operator and never advanced (a temporary protective hold, not Chrono compatibility; deferred to the Chrono Rush workstream, not a permanent intended behaviour).
2. **Storage-warning limitation (clarified).** A death with an unacknowledged Rune press followed by a storage-full warning stops with `STOPPED: storage warning without verified match closeout.` This is an **inherited** limitation: the same check is in RC3 and S1b and S2 did not add or loosen it. It was **identified through source inspection**, has **not been observed during live acceptance**, and has **no established frequency**. The stop declines to start smelting and clicks nothing; no risk beyond early termination of an unattended run is known.
3. The big DEFEAT banner before the header appears is not modelled.
4. A lobby with no established routine is a protective hold; standalone lobby startup is out of v1.4.
5. Hand-over and advance need `WAVE_STARTUP_ADOPT`.
6. Recurring observation O-2 (an occasional lost first click, recovered by the existing retry) and the unverified defeat counters (section 0.28) remain recorded.

**Chrono and priorities.** Chrono-specific compatibility stays a separate workstream. The primary development priority is now **Feature #6 (Arcana Store)**; the completed offline accounting work is not reopened.
### 0.30 Feature #6: additional recordings reviewed (2026-12-02, offline)

Targeted review of the other gaming-PC recordings (`docs/research/arcana_additional_recordings_review.md`): 17 further Blood Hunt clips and 8 unrelated screen recordings, scored with the production markers at 2 Hz, originals untouched and outside Git. **Two clips hold genuine shop footage not previously reviewed for Arcana:** `clip_1,795,706,443,940.mp4` (a complete match: five shop visits, Match Found to final summary) and `clip_1,795,724,137,367.mp4` (two visits and a third summary-to-first-point boundary). **No new evidence** for multiple selections in a visit, new balances (only 1 is read), purchased-bonus reset, or other resolutions (all clips are 1920x1080). Match-boundary evidence is partly new (one full match, three more transitions) and still does not verify the runtime counter. The complete-history value of `...706,443,940` needs per-selection labelling, not done. Documentation discrepancy: the Arcana recognition module docstring says no recording contains a store frame; that is wrong for these two calibration clips. No code, test, model or runtime change; nothing requested from the owner. Observation-only build not started by this entry.
### 0.31 Feature #6 (v1.5): observation-only Arcana observer implemented (2026-12-03)

PM and owner approval: observation only; no purchase, click or key; experimental setting off by default; S2 and RC3 preserved; accounting, ledger and contract work not reopened; balance 3, a refused selection, purchased-bonus reset and other resolutions are not blockers; initial acceptance limited to 1920x1080; the supplementary complete-match recording is retained and labelling its selections is not a prerequisite. Packaging and any purchase execution are **not** authorized.

**Implementation.** `scripts/arcana_observer.py` (passive; writes `arcana_trace.csv`: shop visits, a guarded balance-digit reading, a big-picture-change corroboration flag, match boundary screens and the runtime's match number), `WAVE_ARCANA_OBSERVE` (default False) and a four-line failure-isolated hook in `bloodhunt/wave_runtime.py` (feed, pause, finish, close), reference digits `profiles/16x9/arcana_templates.npz` (0, 1, 2, 4, 5; exported offline from named frames), and the offline replay tool `scripts/arcana_observer_replay.py`. Design, columns, limits and results: `docs/ARCANA_OBSERVER.md`.

**Offline validation.** All 21 Blood Hunt recordings replayed: 27 visits found in the six shop clips, all matching the known counts, **0 false visits in the 15 others**; balance reads 20 correct, **0 wrong**, 7 unread (partly in-sample references; digit 5 margin close to its limit); the picture-change flag agrees with all ten labelled visits and corroborates the other clips' known selections (it is not a purchase detector); boundary screens in the documented order. The runtime match counter is **not** validated (needs a live session). **Regression.** 1,476 tests before this change plus the new ones pass with the setting off and on; golden equivalence unchanged; 40 new tests; mutation check 24 of 24 caught after two weak tests were strengthened. Eight older isolation guards now name the one allowed exception and still forbid every other Arcana module from the runtime.

**Genuine blockers:** none for the offline stage. **Next (needs approval):** a packaged candidate including the reference file, and a supervised live session to compare the match counter with the boundary screens and to see the `preparation` boundary and real timing.
### 0.32 A1 observation-only diagnostic candidate built (2026-12-03)

**Approvals.** The PM accepted the offline observation milestone (commit `1c70547`, CI run 47039442523) subject to its documented limitations; owner and PM approved a separate, unpublished, experimental observation-only candidate. No purchase execution, automated card selection or additional gameplay input is authorized. RC3 and S2 are unchanged and not rebuilt.

| Item | Value |
|---|---|
| Source commit | `b49804c087e81a8c99d917f46202925caea9a51b` (branch `candidate/a1`; the same commit is on `feature/wave-aware-rune`) |
| Candidate workflow | `.github/workflows/a1-candidate.yml`, run 47040795494, **success**: all 14 build steps passed, including the regressions (1,477 tests), the frozen-build checks and the archive check |
| Elevated artifact | `BloodHuntAFK-v1.5-A1-b49804c-admin`, id 15687823689, 62,841,033 bytes, GitHub digest `sha256:b69aee155a546212a4acaac9682a26d08e0336e1f386cf16abd4e32974f0ac1a`, expires 2027-01-02 |
| Non-elevated validation artifact | `BloodHuntAFK-v1.5-A1-b49804c-validation-no-admin`, id 15687698863, digest `sha256:c65d4e8efd6542de05c48f722ab4d74f20f74c9601c449697e9eaf26d8613f0c`, expires 2026-12-17 |
| Branch validation CI (same commit) | run 47040792661, success |

**What the workflow verifies (build fails otherwise):** the frozen console migrates a legacy settings file, finds every recognition template and accepts `WAVE_ARCANA_OBSERVE = True` without altering it; the frozen archive contains `scripts.arcana_observer` and `scripts.arcana_offline_readers`; the shipped `arcana_templates.npz` equals the source file (SHA-256) and loads with exactly the digits 0, 1, 2, 4 and 5; **all eleven experimental or authorization settings, including `WAVE_ARCANA_OBSERVE`, are `False` in the shipped `settings.py`**; the zip contains the executables, settings, the three bundles, `A1_README.md`, `A1_SUPERVISED_TEST.md` and `A1_MANIFEST.txt` (which lists each file's SHA-256 and the RC3 and S2 identities). `build.ps1` gained one optional step: it ships `arcana_templates.npz` when the file exists, with the same hash check (RC3 and S2 artifacts are unaffected: they were built earlier).

**Not verified by me:** the contents of the downloaded zip (artifact downloads need a signed-in browser); the owner's download and local manifest comparison, as for S2, are the independent check. **Limits:** see `docs/A1_CANDIDATE.md` (1920x1080 only; uncalibrated thresholds; no reference for balance 3; the match counter, the `preparation` boundary and real sampling timing are unobserved live). **Next:** owner download, install in a new folder and the observation test in `docs/ARCANA_OBSERVE_SUPERVISED_TEST.md`, only on request.
### 0.33 A1 live observation: single-match run, partial acceptance (2026-12-03)

**PM decision.** The PM accepted the single-match observation results, including the owner-confirmed five purchases and the missed final balance in visit 3, as **partial A1 acceptance**. Cross-match counter verification and per-match visit numbering remain original A1 objectives and are **not dropped**: a second, two-match supervised run on the same A1 candidate is approved. All Arcana interaction stays manual; no new implementation, rebuild, automated purchasing or threshold change (including none based on visit 3) is authorized. RC3 and S2 are unchanged.

**Evidence.** Session `wave_session_20261203_004253_992` (A1 install, 1920x1080, one match, ended by the operator's F10). Archive `diag_wave_session_20261203_004253_992_20261203_054808.zip`, SHA-256 `b38a8f690111bd504653efd246dd0e7e2f7e1dedb1fbe10886cf956f3fbbea20` (private, outside Git). An earlier overlay-abort session was also collected: `diag_wave_session_20261203_003232_940_20261203_053608.zip`, `f80f0a2dada74ce49e888c014faf8286e619cfde05467659984e09d24acc980f`. Five other sessions in the first attempts ended by focus loss or by the existing overlay/acknowledgement rule (RC3 finding A) and are not collected.

| Visit | Owner did (confirmed) | A1 logged |
|---|---|---|
| 1 | bought 1 card, balance 0 | balance 1 then 0, picture change |
| 2 | opened and left | balance 1, no picture change |
| 3 | bought 2 cards, balance 0 | balance 2, picture change, then blank until close; **final 0 not read** |
| 4 | opened and left | balance 1, no picture change |
| 5 | bought 2 cards, balance 0 | balance 2 then 1 then 0, picture change |

**Findings.** Five visits detected, none false. Every balance reading shown was correct (scores 0.93 or higher); no wrong read. The boundary screens (hero_selection, preparation, progression, results) were logged once each, in order. A1 sent no input during any shop visit; all 8 F taps fell between visits; the run ended only on the operator's F10. The visit 3 gap is a missed read (the shop closed before the digit settled after the second purchase), reported blank as designed, and not a wrong value; the thresholds are not changed. The picture-change flag is per visit and cannot count purchases (visit 5 had two). **Not exercised live:** `match_change` and per-match visit numbering (one match played), covered so far only by unit tests and offline replay.

**Operating note.** Opening the shop within about 3 s of a wave end can collide with the bot's own cancel F tap and trigger the existing overlay abort (RC3 finding A, unchanged, not an observer defect); waiting about 5 s after a wave avoids it.

**Still open.** The two-match supervised run, then the final A1 acceptance recommendation. No packaging beyond A1, no merge, tag or publication.

### 0.34 A1 final acceptance as an observation-only diagnostic (2026-12-03)

**PM decision.** The PM approved final A1 acceptance as an **observation-only diagnostic candidate, subject to the documented limitations**, after independently verifying the section 0.33 commit `2695c23` and CI run 47045972790 (success). A1, S2 and RC3 are unchanged; no rebuild, threshold change, merge, tag or publication. No purchase execution, automated selection or additional gameplay input is authorized.

**Second supervised run.** Session `wave_session_20261203_005415_712` (A1 install, 1920x1080, two matches in one session, ended by the operator's F10). Archive `diag_wave_session_20261203_005415_712_20261203_060448.zip`, SHA-256 `ca8f2a378477b3f992fd2216fb20fe83031fb893d1e68a999a05f127c7a0899a` (private, outside Git). Owner-reported purchases per visit: match 1 `0 0 3 0 2`, match 2 `1 1 1 1 1`.

| Visit | Owner bought | A1 logged |
|---|---|---|
| 1 | 0 | balance 1, no picture change |
| 2 | 0 | balance 2, no picture change |
| 3 | 3 | read 2, 1, 0 (the starting 3 blank: no reference digit); picture change |
| 4 | 0 | balance 1, no picture change |
| 5 | 2 | read 2, 1; final 0 not read; picture change |
| 6 | 1 | balance never read; picture change; **filed under match 1** |
| 7 | 1 | balance 1, final 0 not read, picture change |
| 8 | 1 | read 1, 0; picture change |
| 9 | 1 | balance 1, final 0 not read, picture change |
| 10 | 1 | balance 1, final 0 not read, picture change |

**Results.**
- **Passed:** all 10 visits detected, none false. Picture change on 7 of 7 purchase visits and on 0 of 3 no-purchase visits. No wrong balance value. Boundary screens in order. The runtime match counter advanced once, 1 to 2 (`match_change`, logged), and the visit number within a match restarted at 1. A1 sent no input during any visit; all F taps fell between visits; nothing aborted.
- **OPEN DEFECT D-A1-1, visit attribution:** the first match 2 visit (owner's visit 1 of run 2) was recorded as visit 6 of match 1. It occurred at 310.7 s, before the runtime advanced the match number (314.2 s, when it armed the next match's controller). The session summary reads `per_match=1:6,2:4` against the owner's 5 and 5. The match-counter increment passed; **per-match visit attribution did not**, and this acceptance criterion is recorded as failed, not passed. A visit made after the next match's loading screen and before the controller re-arms is credited to the previous match. The visit itself is real and logged once. Not fixed in A1; any change is a new scoped item that the PM must approve.

**Reconciled final-zero statistics (correction of my earlier report).** My earlier "3 of 7" was wrong: it dropped the first session and miscounted. Across both sessions there are **10 purchase-containing visits**: first session visits 1, 3, 5; second session visits 3, 5, 6, 7, 8, 9, 10. The final balance 0 was read in **4 of the 10** (first session visits 1 and 5; second session visits 3 and 8) and not read in 6 (first session visit 3; second session visits 5, 6, 7, 9, 10). In second session visit 6 no balance was readable at all (score about 0.80, below the 0.90 threshold), so that visit never had a chance of a final reading. Match-by-match: session 1 2 of 3, session 2 2 of 7.

**Owner clarification: the shop closes by itself.** When the last available Arcana point is spent, the game closes the shop automatically. The quick exits and many missed final-zero readings are therefore **expected game behavior**, not manual closures and not by themselves a recognition deficiency: the shop leaves the screen soon after the purchase animation, so there may be no stable sample showing 0. All 10 purchases ended at balance 0 (owner-confirmed), so all 10 visits ended by that automatic closure. The log cannot say per visit whether a close was automatic or manual (a close is only "first non-shop sample"), and I have not verified which misses were caused by the closure. The unread samples do not store their scores, so a borderline 0 read is also possible: the 0 readings that were accepted passed the margin threshold only just (0.151 to 0.152 against 0.15). That is a hypothesis, not a finding, and the thresholds are **not** changed.

**Retained observation limitation.** The final balance after a purchase is read only some of the time. **An unread balance means unknown, never zero**: the observer reports blank, and a missing final reading must not be taken as "no purchase" or as "balance 0". The observer also cannot independently establish every purchase outcome; the picture-change flag corroborates that something changed (and cannot count purchases: second session visit 3 had three, one flag), and the balance sequence counts them only when each step is read. Balance 3 has no reference digit.

**Final recommendation, accepted by the PM.** A1 is accepted as an observation-only diagnostic: visit detection, boundary screens, match-counter increment, picture-change corroboration and the no-input property all held live at 1920x1080 over two sessions. Open items are listed below.

**Open items after section 0.34.**
1. **D-A1-1** (above): visit attribution across a match boundary. Needs a PM decision on whether a scoped fix is wanted; not part of A1.
2. Missed final-zero readings: documented limitation; automatic shop closure expected; recognition thresholds unchanged.
3. Reference digit for balance 3 absent; resolutions other than 1920x1080 not accepted (both previously agreed as non-blockers).
4. Overlay/acknowledgement abort when the shop opens within about 3 s of a wave end (RC3 finding A, existing, unchanged); wait about 5 s.
5. No purchase execution or automated selection is authorized. Packaging beyond A1, merge, tag and publication need separate approval. A1 stays unpublished and experimental.

### 0.35 D-A1-1 correction implemented, observer only (2026-12-03)

**Approval.** The PM approved the narrowly scoped, non-actuating correction of D-A1-1 with the qualification that uncertain or fallback attribution stay distinguishable from verified attribution and never be promoted silently. The runtime's match counter and all protective behaviour are unchanged: **no file under `bloodhunt/` was modified** (verified by diff). A1, S2 and RC3 are unchanged; no A2 candidate was built. The five-point award rule (section 1a of the requirements baseline) is accepted.

**Changed files.** `scripts/arcana_observer.py` (match derivation, two columns, three event types), `scripts/arcana_observer_replay.py` (passes no runtime counter), `tests/test_arcana_match_attribution.py` (new, 27 tests), `tests/test_arcana_observer_runtime.py` (one new runtime test), `docs/ARCANA_OBSERVER.md` (section 6), `docs/proposals/arcana_match_attribution.md` (section 9, as implemented).

**What it does.** A new match is declared from the screens at the first confirmed Match Found, map loading or hero selection after a confirmed results or summary screen, if the previous match had really begun. Every row carries `runtime_match` and `attribution`: `session_start`, `verified` (screens and the runtime counter agree; an `attribution_confirmed` row records it), `screen_only` (not yet agreed, uncertain) or `runtime_only` (fallback after a missed boundary). A gap of two or more between the counters, or a runtime jump of two, writes one `match_counter_mismatch` row. The session summary lists the basis per match.

**Offline finding that changed the design.** Replaying the 21 recordings showed two clips where the results screen is still visible behind the Match Found pop-up, so one match end counted twice. A new match is now declared only after the previous one has been seen to begin (its preparation); a missed preparation falls back to the runtime and is flagged.

**Validation.**
- **Offline replay, all 21 recordings:** the visit rows (27 visits, with every balance, score, margin and picture-change value) are identical to the accepted observer's, clip by clip (21 of 21). Four clips that contain a match end now log one `match_change` each (source `screen`, attribution `screen_only` because replay has no runtime counter); in two of them the results screen is also logged once under the new match. The additional `results` rows that appear under the new match in two recordings (with the results screen still visible behind the Match Found pop-up) are **transitional-screen observations, not verified completion of the new match**: they say nothing about whether that match has begun or ended, and the observer does not use them as such (a new match end is accepted only after the new match's preparation has been seen).
- **Regression:** full suite 1,505 tests passed (1,477 at A1 plus 28 new), 1 skipped and 1 expected failure as before; the wired-in guard, the on-equals-off decision comparison, the failing-observer test and the no-input-modules check pass unchanged.
- **Mutation testing** of the new rule: 28 mutants, 24 killed; the 4 survivors are equivalent (a mutated tuple member that is not a boundary screen, two redundant guards, and a no-op on the offline path).
- **Synthetic runtime test of the defect:** a visit made while the next match loads is filed under match 2 as visit 1 with `screen_only` and `runtime_match` 1; the runtime's decisions and inputs are identical with the observer on and off.

**Not validated.** Live behaviour (a two-match supervised run on a new candidate) and the defeat path are unobserved. Delivery needs a separate A2 candidate and approval; none is requested here. Missing final-zero readings, balance 3 and the overlay limitation are unchanged and not addressed.

### 0.36 A2 observation-only diagnostic candidate built (2026-12-03)

**Approvals.** The PM verified commit `10614874` and CI run 47052170893, accepted the offline D-A1-1 correction for diagnostic candidate packaging, and approved packaging a separate A2 observation-only candidate. The extra `results` rows seen behind Match Found are transitional-screen observations, not verified completion of the new match (documented in section 0.35, `docs/ARCANA_OBSERVER.md` and the proposal). No purchase execution, automated selection or added input is authorized; no merge, tag or publication. A1, S2 and RC3 are unchanged and were not rebuilt.

| Item | Value |
|---|---|
| Source commit (frozen) | `6aa854e35a94c1138dc0718549a93187c69d6b0c` (branch `candidate/a2`; the same commit was the head of `feature/wave-aware-rune` when built) |
| Candidate workflow | `.github/workflows/a2-candidate.yml`, run 47121593414, **success**, 14 build steps passed (17 jobs steps including setup and post) |
| Elevated artifact | `BloodHuntAFK-v1.5-A2-6aa854e-admin`, id 15729682237, 62,845,010 bytes, GitHub digest `sha256:6c9f9ead2e65446825bb176fab3367ff60ef942e84ea820e583e2a3174d25d91`, expires 2027-01-02 |
| Non-elevated validation artifact | `BloodHuntAFK-v1.5-A2-6aa854e-validation-no-admin`, id 15731556370, 62,841,694 bytes, digest `sha256:8a32c5200faf3e68a0a562a0860a58ef0f5e41ffab0d11c928acbeabe0e49bc1`, expires 2026-12-17 |
| Same-commit validation CI | run 47121568141, success |

**Differences from A1.** `git diff b49804c 6aa854e` shows nothing under `bloodhunt/`, `profiles/` or `build.ps1`: the runtime, the recognition bundles and the build script are identical to A1's. The package differs in the observer (`scripts/arcana_observer.py`), its replay script, the new tests, the documents and the new workflow. Shipped bundle hashes (equal to the source files, checked by the workflow): `arcana_templates.npz` `6b4ef127311715628206aeef321d08a59beed945ad8fc8368f516df5a87919ba`, `wave_templates.npz` `47df3cc1771f97c1008e1bdf361d3605437d174fe46ce065fe81edf4cc9dfcbb`, `chrono_templates.npz` `d635bcad7d2c79f7e8a408a890e5b88fab49414c2be329ca913ed51a9d8a4bd4`.

**What the workflow verified (the build fails otherwise):** RC3, S2 and A1 sources are ancestors of the commit; compile, the full test suite (1,505 tests) and the source wave-check; the frozen console migrates a legacy settings file and accepts all experimental flags on without altering them; the frozen archive contains the observer modules; the three bundles' hashes equal the source files'; the shipped Arcana digits load with exactly 0, 1, 2, 4, 5 and the observer exposes the `runtime_match` and `attribution` columns; all 11 experimental or authorization settings default to False; the A2 documents and `A2_MANIFEST.txt` are in the package, which holds every listed entry.

**Not verified by me:** the contents of the downloaded zip (artifact downloads need a signed-in browser); the owner's download, digest comparison and comparison of the shipped files with `A2_MANIFEST.txt` are the independent check, as for A1. Live behaviour is unobserved: the supervised test is `A2_SUPERVISED_TEST.md` (a two-match run with a visit made as early as possible in match 2). Installation, if approved, is side by side in a new folder.

### 0.37 A2 accepted as the observation-only diagnostic baseline; D-A1-1 closed (2026-12-03)

**PM decision.** The PM approved A2 (source `6aa854e`, elevated artifact `BloodHuntAFK-v1.5-A2-6aa854e-admin`) as the accepted observation-only diagnostic baseline and closed D-A1-1 as live-verified. The PM independently verified CI run 47122092526 (all 14 steps passing). A2 stays unpublished and experimental with the default-off setting `WAVE_ARCANA_OBSERVE`; no merge, tag or publication; no rebuild, no threshold change, no reopened observation research. A1, S2 and RC3 are unchanged.

**Live evidence (one supervised two-match session on the gaming PC, 1920x1080, all Arcana interaction manual; session `wave_session_20261203_102924_462`, archive `diag_wave_session_20261203_102924_462_20261203_153627.zip`, SHA-256 `c9210d85dcc529b700127ea08af6cc6c5545b65911cf93303368947f39c85aa5`, kept outside Git).**

| Check | Owner's written record | Observer |
|---|---|---|
| Visits, match 1 | 5 (cards bought 1 0 0 0 4) | 5; picture change on visits 1 and 5 only |
| Visits, match 2 | 2 (cards bought 1 1) | 2; summary `per_match=1:5,2:2;attribution=1:session_start,2:verified` |

- The D-A1-1 case: the first match-2 visit was made while the next match was loading (runtime counter still 1). It was filed as match 2, visit 1, `screen_only`, because `match_change from=1;to=2;visits_in_previous=5;source=screen:match_found` had been logged at 272.8 s; about 2 s later the runtime counter reached 2 and an `attribution_confirmed` row promoted it to `verified`. Nothing was promoted silently.
- Match 1 purchases came to 5 (1 and 4), within the five points a match awards; the A1 symptom (more than five attributed to one match) did not recur. Match 2's `map_loading` and `hero_selection` rows are present (A1 lost them).
- No `match_counter_mismatch` row. None of the seven visits overlapped a bot action in `actions.csv`; the wave-end cancel tap came before each visit.

**Retained limitations (unchanged, none a new defect).**
- Single-sample visit: match-2 visit 1 lasted 1.0 s with one sample, so picture-change corroboration was unavailable and its one reported purchase is not evidenced by the trace. A purchase of the last point closes the shop at once (expected game behavior).
- Final balance after spending was not read in visit 5 (reads 2, then 1 during the four purchases); balance 3 was unreadable in visit 4; the overlay limitation stands. Unknown is never recorded as zero.
- The defeat path is unobserved live; a match whose preparation is never classified falls back to `runtime_only`. The extra `results` rows behind Match Found are transitional-screen observations (section 0.35).
- Not purchase execution, selection or any input: none is authorized.

### 0.38 Feature #6 (v1.5): remaining functional scope taken over by the developer (2026-12-03)

The PM verified commit `be9e921` as documentation-only and closed A2 observation acceptance. The PM assigned the remaining gameplay-specific implementation and testing decisions of Feature #6 to the developer, to be built on the accepted research, accounting work and A2 findings, with no reopened research and no further observation-only candidate without a demonstrated need. The developer's scope, decisions, plan and the three owner decisions needed (card order, how the shop opens and closes, live input authorization) are in `docs/proposals/feature6_v15_functional_scope.md`. Nothing is implemented and no live action is authorized. Stage B0 (offline) needs nothing from the owner. A2, A1, S2 and RC3 are unchanged; Chrono Rush is independent.

### 0.39 Thor Arcana preference order approved; GUI preferences editor registered as a future enhancement (2026-12-03)

**Owner decision O1.** The owner approved this Thor preference order, best first: Lethal Strike, First Blood, Chain Lightning, Boss Hunter, Close Quarters, Deep Freeze, Iron Body, Indomitable, Ironclad, Swift Evasion, Final Prey. It supersedes the provisional ratings (`thor_strategy_provisional.json`, left unchanged and no longer the choice rule). It is stored in the new `data/arcana/thor_preference_order.json` (kind `preference_order`, character `thor`, status `owner_approved`), apart from the universal catalog, and pinned by `tests/test_arcana_preference_order.py` (4 tests: the exact order, one entry per catalog card, no preference data in the catalog, the file's kind). No code reads it yet; the buyer is stage B0. Owner decisions O2 (opening and closing the shop) and O3 (live input authorization) remain open.

**Future enhancement (owner request, not in v1.5 scope).** An Arcana Preferences editor in the GUI: reorder cards, save between sessions, restore the default ranking; character-specific sets to be considered. The catalog stays distinct from preference data. Recorded in `docs/proposals/feature6_v15_functional_scope.md` section 8. A1, A2, S2 and RC3 are unchanged.

### 0.40 Feature #6: owner decisions consolidated (2026-12-03)

The owner confirmed in one record: the Thor card order (section 0.39); the store controls and timing (G opens and closes the store, spending the last point closes it, combat and the preparation countdown continue while it is open, heroes can take damage, the game is not paused: baseline M18 to M20); the six spending preferences (spend all five points, take the highest-ranked card, no saving, duplicates allowed, no minimum quality, the Rune first); the distinction between confirmed, corroborated and unknown outcomes (a missing observation is not a failed purchase; automatic closing is expected; the proposed confirmation rule is not established by the owner's approval); and the live-test structure B1 to B4 (observation and decision logging, one supervised purchase, one full match, two consecutive matches), each stage needing the owner's separate approval. The GUI preferences editor stays a future enhancement outside v1.5. Incorporated into `docs/research/arcana_requirements_baseline.md` (section 1b) and `docs/proposals/feature6_v15_functional_scope.md` (sections 5, 6 and 6a). Packaging, merge, tag and publication need separate approval. A1, A2, S2 and RC3 are unchanged. Remaining owner decisions: none; the PM's decision on the confirmation rule (D6) is open.

### 0.41 Feature #6 offline build (B0): card reader, buying core, plan-only planner, replay (2026-12-03)

**Owner and PM inputs.** The owner's decisions (section 0.40) are final. The PM (commit `4e8d992`, CI run 47166953399 success) did not register the purchase-confirmation rule as validated: confirmed, corroborated and unknown stay distinct. Packaging and each live stage need separate approval; no live input is authorized. A1, A2, S2 and RC3 are unchanged (A2's source stays frozen on `candidate/a2`).

**What was built (all offline; nothing sends input; there is no setting that buys).**

| Piece | File | Notes |
|---|---|---|
| Card and badge readers | `scripts/arcana_cards.py`, bundle `profiles/16x9/arcana_cards.npz` (11 cards, 185 KB of grey name strips), builder and evaluator `scripts/build_arcana_cards.py` | Names by template correlation with accept gates (score 0.60, margin 0.18); unread below them. Click point = card body centre (unverified until B2). Highlight brightness is evidence only. |
| Buying core | `scripts/arcana_buyer.py` | Pure state machine: `plan` mode (stage B1) and `act` mode (stages B2 to B4, not reachable from the runtime). Owner order, five-possible-purchases ceiling per match, G never repeated blindly, visit budget, close when not buying, Rune and window gates, outcomes `confirmed` / `corroborated` / `unknown` only, never `failed`. |
| Planner | `scripts/arcana_planner.py`, setting `WAVE_ARCANA_PLAN` (default off, needs `WAVE_ARCANA_OBSERVE`) | Failure-isolated like the observer; writes `arcana_plan.csv`; hooks in `bloodhunt/wave_runtime.py` (feed, pause, finish, close). Document: `docs/ARCANA_PLANNER.md`. |
| Replay harness | `scripts/arcana_buyer_replay.py` | Both recordings through title marker, readers, observer's balance reader and the buyer in plan mode; compares with the oracle (best card of the owner's truth set by the owner's order). |

**Evidence (recordings A and B, 1920x1080, one labeler; private, not committed).**
- Card names, leave-one-visit-out over every settled frame (5,013 reads in 9 labeled visits): 4,634 right, **0 wrong**, 0 known-but-unread, 379 reads of a card that was absent from the references (the held-out visit's own cards) all rejected, 0 wrongly accepted. Lowest right score 0.869, lowest margin 0.395 (opening-frame references from the same capture; the offline research's overview-screenshot references were weaker). Cross-recording: no wrong, no wrong accepts. The five cards seen in only one recording have two to four reference strips each (final prey, lethal strike and swift evasion two).
- HUD badge: 0 red pixels when absent, 133 or more when present; present in the 3 s before every visit that had a point (9 of 9 with a point), absent for the whole zero-balance visit B2 (0 of 15). **Correction to my earlier statement:** the A2 observer never read the badge, and the badge is hidden while the shop is open; inside the shop only the balance, or the badge seen just before opening, counts.
- Replay in plan mode: **10 planned clicks for the 10 selections** in the recordings, all 10 agree with the oracle (slot and card); none planned for the zero-balance visit. The owner's own picks happened to equal the oracle's in all 10.
- Tests: 1,572 pass (1,509 before; 63 new: buyer 52 in `tests/test_arcana_buyer.py` including the classification table and the act-mode scenarios, planner 6, runtime integration 5), 1 skipped and 1 expected failure as before. Mutation check on the new modules: 39 of 39 mutants killed (the first pass left six survivors: five fixed with new tests, one unreachable branch removed).
- Data integrity: the bundle holds only 40x220 grey strips of card titles (no account identifier region); preference order and catalog stay separate files, pinned by tests; five existing isolation guards were updated on purpose (the runtime may now name the planner and two default-off settings; there is still no module in the runtime that can send an Arcana input).

**Remaining limitations.** Act mode is covered by scripted tests only; a recording cannot answer a G or a click, so its closed-loop behaviour, the click point, the camera effect and the real confirmation signals are first seen at B2. The runtime samples at about 2 Hz; act mode needs about 10 Hz during a visit (not built). The Rune-window rule is an input (`window_ok`, `rune_clear`) that the runtime does not yet compute; the planner passes True. The balance reader still cannot read 3; the buyer then relies on the badge seen before opening and, after a click that leaves the shop open, on the game rule that the shop closes at zero. References for five cards come from one recording. Only 1920x1080. A completed hand-bought visit with no consequence observed is never read as a failed purchase.

**Not done, by instruction:** packaging, any live stage, merge, tag, publish. The GUI preferences editor stays a future enhancement.

### 0.42 Feature #6 act path built offline, unpackaged (2026-12-03)

**Instruction.** The PM accepted commit `d174120` (CI run 47172910212, 14 of 14) and the offline planning milestone within its limits, asked the developer to keep ownership of the remaining implementation and staged acceptance without reopening A1 or A2 research and without unnecessary intermediate diagnostic milestones, and noted that Chrono Rush is expected to begin on 2026-12-04 and must not be blocked by this work. The confirmation rule stays unvalidated; packaging and each live stage need separate approval.

**Built (offline; nothing packaged; nothing run on the game).** The runner (`scripts/arcana_planner.py`) now has an `act` mode: it carries out the buyer's `open`, `click` and `close` decisions through two callbacks the runtime supplies, and in `plan` mode it still calls nothing. In `bloodhunt/wave_runtime.py`: the setting `WAVE_ARCANA_BUY` (default off, needs `WAVE_ARCANA_OBSERVE`, replaces `WAVE_ARCANA_PLAN`) and `ARCANA_KEY` (default g); guarded callbacks `arcana_press` and `arcana_click` (focus, stop, pause and tick-age guards; the key refused while physically held; the click refused while a mouse button is held; the mouse parked in the middle of the game afterwards); the visit window (a settled Rune HUD state, no Rune tap awaiting acknowledgement, the last Rune tap at least `ARCANA_AFTER_F` = 5 s old: RC3 finding A); and a faster loop (0.12 s instead of 0.5 s) only while an act-mode visit is in progress. Buying turns itself off, with a log line, when the observer is off, the card references or the order are missing, or the store key is unknown or one of the bot's own keys (Rune, heal, pause, quit, space). Documents: `docs/ARCANA_PLANNER.md` (updated) and `docs/ARCANA_BUY_SUPERVISED_TEST.md` (the stages B1 to B4 with settings, what is sent, pass and stop conditions).

**Regression and validation.** 1,591 tests pass (1,572 at `d174120`, 19 new: 6 runner act-mode tests, 1 focus test and 12 runtime tests through the real loop with fake devices, 3 of them for the held key, the held mouse button and the parked mouse), 1 skipped and 1 expected failure as before. Through the real runtime loop with fake devices: nothing store-related is sent with the setting off (also with plan on); with it on, the key is pressed once and one click lands on the best-ranked card (slot 1 for the test set) and no second key press follows the automatic close; the Rune presses are identical with buying on when no point is available; no visit starts within five seconds of a Rune tap or with an unsettled HUD; a pending tap blocks a visit even without the five-second rule. Mutation check of the new code: all mutants killed except these equivalent or redundant guards, listed so they are not mistaken for gaps: the runner's own mode test (the buyer never emits `open`, `click` or `close` in plan mode), the HUD screen name beside the settled-Rune test, the runtime-level focus value passed to the runner (the callbacks and the buyer enforce it), the extra `safe_input()` and bounds test inside the click callback (a text test pins the call; the bounds cannot fail for the shipped click points) and the unknown-key test inside the key callback (`arcana_key_ok` already refused it). Five existing isolation guards were extended on purpose: the runtime may name the runner, the settings `WAVE_ARCANA_BUY` and `ARCANA_KEY` and the helper names listed in `tests/arcana_guard.py`; two source-text tests pin that the runtime sets act mode in exactly one place, behind `WAVE_ARCANA_BUY`, and that the runner has exactly one key call and one click call.

**Limitations, unchanged or new.** Act mode has never run on the real game; the fake-device fixture cannot model a focus loss at the faster rate, so focus and pause mid-visit are covered at the runner level only; whether the 0.12 s tick is achievable with the real capture and detection cost is first measured at B2 (the time budget of a visit is in seconds, not ticks, so a slower loop shortens the number of samples, not the time); the click point, the mouse return, the camera behaviour and the real confirmation signals are B2 observations; the confirmation rule is unvalidated; the balance reader still reads no 3; 1920x1080 only. Nothing here touches Chrono, and no live stage will be proposed during the Chrono Rush event window without the owner's word.

### 0.43 A3 candidate delivered for the staged B1 to B4 acceptance (2026-12-03, unpublished, experimental)

- **Identity:** one candidate, `A3`, source commit `66499e511454bfab15b7ddfee6b08f82831f3355` on branch `candidate/a3` (also pushed to `feature/wave-aware-rune`). It is A2 plus the offline Feature #6 buyer; A2 `6aa854e`, A1 `b49804c`, S2 `d14ec12` and RC3 `51965f6` are ancestors and untouched.
- **CI (this commit):** A3 candidate run 47181732070, success, 17 of 17 steps (compile, 1591 unit tests with 1 skipped and 1 expected failure, source wave-check, non-elevated validation build, frozen checks, default-off check of 13 settings, manifest, repackage, archive check); wave validation run 47181725971, success, 14 of 14.
- **Artifacts:** elevated `BloodHuntAFK-v1.5-A3-66499e5-admin`, id 15764770573, GitHub digest `sha256:a2411c86e71c731e135e50d730e6bdd82be00ed5f9361513603f161b884c3e3a` (digest of the wrapper download); non-elevated `BloodHuntAFK-v1.5-A3-66499e5-validation-no-admin`, id 15764155387, digest `sha256:f9fc8ba99eae0c7dff18d494718fbb32b225a835bf4085ad6ad4833f46d2ca14`. Inner SHA-256 of every shipped file is listed in `A3_MANIFEST.txt` inside the package, which the owner checks after download.
- **Packaging:** `build.ps1` now ships `profiles/16x9/arcana_cards.npz` and `data/arcana/thor_preference_order.json` with hash verification; the workflow verifies the new modules (`arcana_planner`, `arcana_buyer`, `arcana_cards`) are in the frozen archive, the shipped bundles and order file equal the source, the 11 references match the 11 ordered cards, and the frozen console accepts all experimental flags ON.
- **Defaults:** `WAVE_ARCANA_PLAN` and `WAVE_ARCANA_BUY` ship False (13 experimental settings verified False in the shipped `settings.py`). No input is sent unless the owner switches them on.
- **Documentation shipped:** `A3_README.md` (`docs/A3_CANDIDATE.md`), `A3_SUPERVISED_TEST.md` (`docs/ARCANA_BUY_SUPERVISED_TEST.md`), `A3_MANIFEST.txt`.
- **Not done, retained:** no live stage is authorized (B1 to B4 each need the owner's separate approval); the purchase-confirmation rule is unvalidated; act mode has never run on the real game; the click point, mouse return and loop rate are first seen at B2; the other documented limitations stand. No merge, tag or publication. Chrono Rush has priority when it is available.
- **Next:** the owner downloads the artifact, checks the manifest and installs side by side (for example `C:\!Games\BloodHuntAFK-A3`), then decides on B1 (plan only, sends nothing).

### 0.44 A3 stage B1 (plan only): two live sessions reviewed (2026-12-03)

Settings: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_PLAN` on; `WAVE_ARCANA_BUY` off. Installed `C:\!Games\BloodHuntAFK-A3` (zip digest and all ten manifest hashes verified; elevated `wave-check` 5 PASS, PM-accepted). The owner opened the shop by hand. Private evidence (session folders, the recording `clip_1,796,334,445,101.mp4`) stays outside Git.

- **Session 1** (`wave_session_20261203_163642_993`, not recorded, 114.8 s): `would_open` once at the match start (badge seen); no visit logged; ended by the documented overlay abort (shop opened 1.35 s after a wave-end Rune cancel tap). Supporting only: no card evidence.
- **Session 2** (`wave_session_20261203_164224_051`, recorded, 162.2 s, started on the previous match's final summary, so the observer labels the match 2 `screen_only` throughout and the runtime counted 1): five Arcana points appeared (`would_open` at 43.0, 72.6, 102.1, 131.6, 159.6 s). Four visits were logged (46.0, 79.1, 111.1, 138.1 s); the fifth shop opened 1.83 s after the wave-4 cancel tap, which is the documented overlay abort (`cause=overlay`, `now=blessing_shop`), so it has no visit rows. Recording time = session time minus about 14.9 s (all five shop openings align within 0.4 s).
- **Recording versus plan** (the owner's choice read from the cursor and the selection effect on the recording):

| Visit | Offered | Live plan | Owner took | Offline 10 Hz replay of the recording |
|---|---|---|---|---|
| 1 | close_quarters, lethal_strike, swift_evasion | lethal_strike (slot 1) | lethal_strike | lethal_strike |
| 2 | ironclad, swift_evasion, boss_hunter | none: shop closed before a click (1.5 s visit) | boss_hunter | boss_hunter |
| 3 | boss_hunter, final_prey, chain_lightning | chain_lightning (slot 2) | chain_lightning | chain_lightning |
| 4 | final_prey, close_quarters, first_blood | first_blood (slot 2) | first_blood | first_blood |
| 5 | final_prey, lethal_strike, ironclad | none: session aborted as the shop opened | lethal_strike | lethal_strike |

- **No regression:** both aborts are the already documented overlay abort (the shop opened within about 3 s of a wave-end cancel tap), with the same signature as before; `actions.csv` and the log show only F taps (every one acknowledged in session 2 until the abort), no store key and no click; the planner has no send path in plan mode. The buyer's own opening is kept at least 5 s after the last Rune tap (`ARCANA_AFTER_F`), so this collision is not expected from an act-mode visit.
- **B1 criteria:** satisfied: no wrong card (3 live plans, 5 of 5 on the replay), each live plan equals the best-ranked offered card and the owner's choice, no `would_open` without a point (the badge was present for the whole 3 s before every one of the 5 visits), nothing sent. Partly met: a plan for every opened shop (3 of 4 logged visits live, 3 of 5 shops opened; visit 2 was shorter than the plan-mode 0.5 s sampling needs for two stable reads, visit 5 lost to the abort; the replay at 10 Hz names both correctly). Unverified: a plan that differs from the owner's choice (the owner followed the order every time); a strict comparison of Rune decisions against a planner-off run (no divergence seen); a complete five-visit match without an abort; the `screen_only` to `verified` upgrade when started mid-flow.
- **Decision recorded (developer):** another B1 session is not necessary. The unmet items are either plan-mode artifacts that act mode does not share (0.12 s tick instead of 0.5 s while a visit runs) or need act mode (B2 to B4). No code, threshold or build changed. B2, B3 and B4 remain unapproved.
- **B1 acceptance decision (PM, 2026-12-03): B1 accepted with documented limitations; no third B1 session is required.** Recorded as the PM stated it: all three generated plans agreed with the approved Thor preference order; no incorrect card name was observed in the plans; no unauthorized store input was observed; no planner-related regression was identified; both sessions ended with the previously documented overlay acknowledgement abort. **Planning coverage is recorded as 3 of 4 logged visits (3 of 5 shops the owner opened), not 4 of 4**: the quick manual selection in visit 2 closed before the conservative two-stable-read requirement was met, which is consistent with that requirement, and the offline replay of the same recording is supplementary evidence only, not live coverage. **Not achieved:** complete-match validation; a formal matched control comparison (planner off versus on). **Still documented:** the session-start match attribution discrepancy (started on the previous match's final summary: observer `screen_only`, runtime counter 1). The evidence stays private and preserved outside Git. No rebuild, threshold change or reopened observation work.
- **Remaining acceptance requirements:** B2 (one supervised purchase), B3 (one complete match) and B4 (two consecutive matches) each need the owner's separate approval; they must produce the first live evidence for the click point, the mouse return, the camera effect, the achievable loop rate and the purchase-confirmation rule, which stays unvalidated and reported as confirmed, corroborated or unknown. A matched planner-off control and a complete-match run remain open until B3. A3 stays experimental and unpublished: no merge, tag or publication.

### 0.45 A3 first act-mode session (owner-approved B2, run beyond B2 scope; logs only, no recording) (2026-12-03)

Session `wave_session_20261203_172447_153` (private, outside Git), `WAVE_ARCANA_BUY` on. B2 was approved as one purchase followed by F10; the bot was left running for two matches (operator stop at 409 s). B3 and B4 were not approved, so this is recorded as an over-scope B2 run and counts only as supporting evidence; the PM decides how it is counted. **No recording exists and the owner does not remember the visual details**, so nothing below is visually verified.

- **First match** (observer match 2, started on the previous match's final summary, attribution `screen_only`): 5 of 5 points spent. Each visit: one G, one click at the slot centre (x 960, 695 or 1225, y 580), the shop closed by itself, no repeated G. Picks Chain Lightning, Lethal Strike, Lethal Strike, Lethal Strike, First Blood: each the best-ranked offered card by the Thor order. Outcomes: 5 `corroborated` (1 by balance 1 then closed, 4 by the chosen card's highlight), 0 `confirmed`, 0 `unknown`.
- **Second match** (observer match 3): the start point was opened (G 267.06 s) and a click sent at 268.56 s on First Blood (the correct best card of Indomitable, Chain Lightning, First Blood). Outcome `unknown;no_evidence`: the balance digit stayed at 0.798/0.309 in both samples (below the reading gate) and no highlight was caught; the shop closed by itself 1.65 s after the click, which fits a purchase but is not evidence under the rule. The buyer stopped buying for that match as designed, so the later points were not spent. Whether the point was actually spent is unknown.
- **Loop:** 18 of 18 Rune taps acknowledged, no overlay abort, no input other than F, G and the card clicks. One visit ended 0.4 s before a scheduled Rune cancel tap (narrow margin, no effect). `match_counter_mismatch` (observer 3, runtime 1) is the already documented start-mid-flow attribution discrepancy.
- **Unverified (no recording, not remembered):** that each click landed on the intended card, the mouse return to the middle, the camera effect, and whether the second-match point was spent. The B2 pass criteria on these three therefore remain open.
- **Open for the PM/owner:** whether to repeat B2 recorded (one purchase, F10) before B3; the second-match `unknown` outcome has no determined cause. No code, threshold or build was changed. The confirmation rule stays unvalidated.

### 0.46 A3 recorded act-mode session: first purchase verified on video; one false shop opening from a badge flicker (2026-12-03)

Session `wave_session_20261203_173619_412` with the recording `clip_1,796,337,706,720.mp4` (both private, outside Git); `WAVE_ARCANA_BUY` on. The owner let the bot run to the end of the match (operator stop at the results screen, 282 s), beyond the approved one purchase; recorded as over scope, supporting evidence for B2. Recording time = session time plus about 15 s (both shop openings align within 0.2 s).

- **Visit 1 (the B2 purchase), verified on the recording:** G pressed once at the match-start point; offered Swift Evasion, Lethal Strike, Final Prey; one click at x 960, y 580 landed on the middle card, which lit up, the cards faded and the shop closed by itself about 2.1 s after the open; no second G. Chosen: Lethal Strike, the best-ranked offered card. Outcome `corroborated` (balance 1, then closed). The camera view before and after the visit is the same (no turn seen). The mouse return to the middle of the screen is not observable on the recording (the pointer is not drawn in gameplay), so it stays unverified.
- **Visit 2 was a false opening:** the shop showed a balance of 0 (REVANAS 0) and, after the bot's click on Chain Lightning, the game said "Insufficient Attempts"; nothing was bought. The bot opened it because the HUD badge detector read present for about 0.2 s at 78.74 s on the recording while a red or orange Thor effect crossed the badge area (confirmed on the frames: no badge in the HUD at that moment; the real badge, a red card with 1, is seen at 50 s and 120 s). The badge pixel count showed the same kind of short flickers at 73.4, 73.75, 75.2 and 78.7 s; none lasted more than 0.2 s, the real badge lasts for seconds. The bot's response was safe: the outcome was `unknown;no_evidence`, it pressed G once to close the shop (3.05 s after opening, no rapid repeat), it stopped buying for the rest of that match as designed, and no card was bought by mistake. The cost was that the real points of that match were not spent by the bot.
- **Reading of the earlier session (section 0.45):** its second-match `unknown` outcome may have the same kind of cause or a different one; with no recording that is not determined.
- **Defect (developer finding, not yet fixed):** the badge gate (`badge_present`, 60 red pixels in the badge box, two samples at the 0.12 s tick) accepts a short red or orange effect. B1 and the earlier replays did not show it because the owner opened the shop by hand. Proposed correction, to be measured offline on all recordings before any build: require the badge to persist for about a second before it can start a visit, and do not click when a settled in-shop balance reads 0. No code, threshold or build was changed. A correction needs a new candidate (A4) and the PM's approval to package.
- **B2 criteria now:** shop opened by G once, best-ranked card clicked, the click landed on that card, outcome corroborated, no camera turn: met on the recording. Mouse return: unverified. The false opening is a new finding against the badge gate that must be fixed or accepted before B3. B3 and B4 remain unapproved; the confirmation rule stays unvalidated.

### 0.47 Defect D-A3-1 (false shop opening from the HUD badge gate): offline correction and evidence (2026-12-03, unpackaged)

**Registered separately from B2.** Defect: the badge reader accepted a short red or orange effect over the HUD box as "a point is available", so the bot opened an empty shop (section 0.46). Not inferred to explain the unresolved unrecorded outcome of section 0.45.

- **Measurement** (`scripts/arcana_badge_scan.py`, 10 Hz, production screen classifier, six recordings: the two labelled ones, the B1 and B2 recordings and the two of 2026-12-02): every run of the raw badge reading while no shop is open. 21 runs were not followed by a shop opening and are not a real badge: 20 lasted 0.10 to 0.45 s with the HUD label present or absent; one lasted 1.96 s in the red boss arena of the B1 recording, where the HUD label is absent (the label count there reads 0 against about 490 to 540 elsewhere). Real badges that ended in a shop opening lasted 0.66 s (an owner opening at once) and 1.1 s or more, up to 176 s.
- **Correction (buyer and planner only; the observer, the runtime wiring and every other module unchanged):** (1) `badge_visible` = badge pixels AND the ARCANA STORE label (`hud_label_present`, 150 white pixels in the label box) is what the planner reports; (2) the buyer counts the badge as a point only after an unbroken `badge_hold` of 1.0 s (an absent or unread sample breaks the run; before that it is unknown); (3) the closed-screen points decision uses the persisted value, never the raw sample; (4) a second G now also waits `retry_gap` after the last G (it was measured only from the start of the closed run, which the hold would otherwise loosen); (5) **the second concern, a click with zero points:** the B2 click went out about 0.2 s after the shop opened, before the in-shop balance could be read (it first read 0 about 0.6 s after the click), so the existing rule that a read zero blocks a click came too late. The bot's own first click of a visit now waits `balance_wait` (1.2 s) for the settled balance: a read of 1 or more clicks at once, a read of 0 closes the shop without a click, and a balance that never reads (balance 3 has no reference digit) is waited for and then the persisted badge decides, with a `balance_unread` row in the trace. Later sets of the same visit, the owner's visits and plan mode do not wait. The first cause (the false badge) and this ordering gap are separate; either alone could have produced the recorded empty click, so both are closed. No threshold of the card or balance readers changed.
- **Regression evidence:** every one of the 21 false runs is rejected by the rule (the label gate removes the arena run and the others without a label; the hold removes the rest, the longest label-present false run being 0.45 s). All real runs of 1.1 s or more pass. Offline replay of the two labelled recordings: 10 of 10 planned clicks agree with the oracle, 0 differ, 0 unlabeled, as before. Replay of the B2 recording: no `would_open` at the 78.7 s flicker, none in the arena, one at the real badge (112.7 s). Replay of the B1 recording: `would_open` at each of the five real points and none in the arena. Test suite 1610 tests pass (18 new: flicker, gaps, unread break, hold length and configuration, unknown versus no points, owner-opened shop, zero balance, label and red-scene reader tests, planner reader test, runtime flicker flow and steady-badge flow, and five for the balance wait); sixteen mutations of the new rules were all caught (one initial survivor, absent versus unread badge, got its own test). Existing tests that assumed an immediate open now give the badge one second.
- **Changed files:** `scripts/arcana_buyer.py`, `scripts/arcana_cards.py`, `scripts/arcana_planner.py`, `scripts/arcana_buyer_replay.py` (use `badge_visible`), new `scripts/arcana_badge_scan.py`; tests `tests/test_arcana_buyer.py`, `tests/test_arcana_planner.py`, `tests/test_arcana_observer_runtime.py`; docs `docs/ARCANA_PLANNER.md`. Nothing under `bloodhunt/` changed. A3 (`candidate/a3`, `66499e5`), A2, A1, S2 and RC3 are untouched.
- **Explicit limitation (PM instruction):** a purchase attempt does NOT always rest on a verified positive balance. When the balance never reads within `balance_wait` (balance 3 has no reference digit, or the digit does not settle) the click goes ahead on the persisted badge alone and the trace carries a `balance_unread` row. Both corrections remain pending live verification. The earlier unrecorded unknown outcome (section 0.45) remains undetermined.
- **Residual risks, stated:** a red or orange effect that stays over the box for more than a second with the HUD label showing was not seen (the longest was 0.45 s) and would take the same safe path as before (an `unknown` outcome, one closing G, buying stopped for that match); the one-second hold delays the bot's own opening by about a second and the balance wait delays its first click by up to 1.2 s (the shop does not close by itself while waiting); the live loop rate, the mouse return and the confirmation rule remain as documented. This is offline evidence only: the fix has not run on the real game.
- **Not done:** no candidate built or packaged (a subsequent candidate needs separate approval); B3 and B4 remain unapproved.

### 0.48 A4 candidate delivered: A3 plus the two D-A3-1 corrections (2026-12-03, unpublished, experimental)

- **Identity:** `A4`, source commit `4ab4c9310d2c81ffc6cbc75368df8be9a35f698d` on branch `candidate/a4` (also on `feature/wave-aware-rune`). A3 (`66499e5`, branch `candidate/a3` unchanged), A2, A1, S2 and RC3 are ancestors and untouched. Packaged under the developer's candidate-delivery ownership after the PM's verification of `95dc94c` and CI 47227713055; no live stage is authorized by it.
- **CI (this commit):** A4 candidate run 47229555700, success, 18 of 18 steps; wave validation run 47229526986, success, 14 of 14. The candidate workflow adds: A3 as a required ancestor; a step that fails if A4 changes any file outside `scripts/`, `tests/`, `docs/` and its own workflow, or changes anything under `bloodhunt/`, `build.ps1`, the spec, `profiles/`, `data/` or `requirements.txt` relative to A3; a check that the corrections exist with their defaults (`badge_hold` 1.0, `balance_wait` 1.2, `badge_visible`, `hud_label_present`); and the A3 checks (1610 tests, frozen console with all flags on, 13 settings default False, bundle and order-file hashes equal to the source, the 11 references match the 11 ordered cards).
- **Artifacts:** elevated `BloodHuntAFK-v1.5-A4-4ab4c93-admin`, id 15784892704, GitHub digest `sha256:401015adfa25064c6f4d356753ba3195c6ae8f97cddedd7da5490e5bdc61749d`; non-elevated `BloodHuntAFK-v1.5-A4-4ab4c93-validation-no-admin`, id 15785272236, digest `sha256:26f6d88425225be3273f3670875403737ca131fd8067eb6ea5039bcb40fb1ae9` (digests are of the wrapper downloads; the inner SHA-256 of every shipped file is in `A4_MANIFEST.txt`).
- **Shipped documents:** `A4_README.md` (`docs/A4_CANDIDATE.md`), `A4_SUPERVISED_TEST.md` (`docs/ARCANA_BUY_SUPERVISED_TEST.md`, with the post-B1 status and the repeat-B2 criteria), `A4_MANIFEST.txt` (lists RC3, S2, A1, A2 and A3 as separate builds).
- **Limitations retained and stated in the package:** the corrections are offline-verified only; the unreadable-balance fallback (a click may rest on the persisted badge alone, with a `balance_unread` row); the mouse return not observable on video; the confirmation rule unvalidated; the earlier unrecorded unknown outcome undetermined; the one-second badge hold and up to 1.2 s balance wait delay the first purchase of a match; 1920x1080 and Thor only.
- **Local package verification (developer, 2026-12-03):** the downloaded zip's SHA-256 equals GitHub's digest `401015ad...`; unzipped into the new folder `C:\!Games\BloodHuntAFK-A4` (no existing build touched); all 10 files listed in `A4_MANIFEST.txt` match their SHA-256; the manifest names source `4ab4c93`, run 47229555700 and RC3, S2, A1, A2 and A3 as separate builds; all 13 experimental settings are False in the shipped `settings.py` (`ARCANA_KEY` is `g`); the card references, the Thor order file and the wave, chrono and arcana-digit bundles are byte-identical to the installed A3. **Elevated `wave-check` (owner, administrator PowerShell 5.1, from `C:\!Games\BloodHuntAFK-A4`): exit code 0, five of five checks passed** (ability HUD runtime with 3 recognition templates; frozen wave runtime with 19; detector and storage diagnostics; experimental boss-phase recognition; Chrono Rush runtime with 12). **The PM accepts the A4 installation integrity; no rebuild is required.** The self-check does not validate Arcana functionality: A4 stays experimental and both D-A3-1 corrections stay pending live verification. The repeat of B2 on A4 needs the owner's explicit approval; B3 and B4 remain unapproved; no merge, tag or publication.

### 0.49 A4 live B2 repeat: two purchases verified on video (2026-12-03, owner-approved, recorded)

Session `wave_session_20261203_194848_944` in `C:\!Games\BloodHuntAFK-A4\debug` with the recording `clip_1,796,345,452,107.mp4` (both private, outside Git). Settings: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_BUY` on; plan and everything else off. Procedure (developer-owned, owner-approved): record from before the start, no input by the owner, stop with F10 after the second purchase, so that the first two points and the wave-1 combat window between them are covered. Recording time = session time minus about 3.25 s (both shop openings align within 0.1 s).

- **Visit 1 (match start):** the badge appeared 1.33 s before the bot's G (hold 1.0 s plus the sampling); the store opened once; the offer was Close Quarters, Lethal Strike, Boss Hunter; the bot waited for the balance (it read 1 at 0.36 s after the shop opened) and then clicked slot 1 (x 960, y 580) 0.74 s after the G; the middle card, Lethal Strike, lit up (selection effect on the recording), the balance went 1 to 0 and the shop closed by itself 1.59 s after the open. Best-ranked offered card by the Thor order: yes. Outcome **confirmed** (`highlight+balance_lowered`).
- **Visit 2 (after wave 1):** the real badge appeared at the wave end and stayed 6.45 s until the store opened (the bot waits for the Rune window, five seconds after the last Rune tap); the offer was Boss Hunter, Lethal Strike, Indomitable; balance read 1 before the click; click on slot 1; Lethal Strike lit up; shop closed by itself after 1.58 s. Best-ranked offered card: yes. Outcome **confirmed** (`highlight+closed_after_balance_1`).
- **B2 criteria, all met on A4:** store opened by one G per visit, no second G; the best-ranked card was clicked and the click landed on it; outcome confirmed (twice); the shop closed by itself; **mouse return verified:** the pointer tip sits at about the centre of the screen (960, 540) in the first shop frame of visit 2, 40 px above the click point and at the same place as in the first shop frame of visit 1, so it came back after the click; **no camera turn** (the view is the same before and after both visits).
- **No regression seen:** the Rune tap before the second visit and every Rune tap were acknowledged; the only inputs were F, two G and two clicks (no closing G was needed); no overlay abort; no store opening without a point.
- **D-A3-1, live disposition:** the **balance-wait correction is verified live**: both clicks followed a read balance of 1, no `balance_unread` row, so neither attempt used the unreadable-balance fallback (the fallback itself is still unexercised live). The **badge-persistence correction is verified in the positive direction only**: the bot opened exactly one second after a real badge appeared and never otherwise. **Rejection of a live flicker was not exercised: no false badge reading occurred in game in this run** (the only two raw runs outside the real badges lasted 0.12 s on loading screens), so that part rests on the offline measurement of section 0.47. D-A3-1 therefore stays open until a run exposes a flicker (a complete match, stage B3, covers far more combat than this one) or the PM decides otherwise.
- **Observations:** the trace labels the last visit end of a visit whose last point was spent as `shop_closed_before_click` (a log label after a confirmed click, no behavioural effect; not changed). The purchase-confirmation rule stays unvalidated: two `confirmed` outcomes are evidence, not validation. The earlier unrecorded unknown outcome (section 0.45) stays undetermined. The mouse return and camera result are from one run with clicks on slot 1 only.
- **B2 accepted on A4 (PM, 2026-12-03; commit `1008939` independently verified as documentation-only).** Limitations of the visual evidence retained: one recorded run, two purchases, both on slot 1; the mouse return is read from the pointer position in the first frame of the second shop opening (the pointer is not drawn in gameplay); the camera result is a comparison of the framing before and after; the outcome classes come from the bot's own highlight and balance observations. **Confirmed outcome classifications are not validation of the purchase-confirmation rule**: two `confirmed` outcomes are evidence for the rule, which stays unvalidated.
- **D-A3-1 remains open (PM):** positive badge recognition (the store opened exactly one second after a real badge, never otherwise) and the balance wait (both clicks after a read balance of 1) are demonstrated live; **false badge rejection remains offline-verified only** (no flicker occurred in game); **the unreadable-balance fallback remains unexercised live.**
- **Defect D-A4-1 (low-priority diagnostic, registered separately):** after a confirmed click whose shop then closes by itself, the planner trace ends the visit with `visit_end` = `shop_closed_before_click`, which reads as if the shop had closed before the click. The behaviour is correct (the click was made and its outcome recorded first); only the label is misleading: the buyer is back in its reading state for a possible next set when the shop closes. Both visits of the recorded run carry it. Not corrected: no rebuild solely for this (PM); it can be fixed with the next change that touches the buyer, and until then analysts must read the `click_outcome` row, not that label, for the order of events.
- **Next stage:** B3 (one complete match) needs the owner's separate approval; its developer-owned procedure is drafted in `docs/ARCANA_BUY_SUPERVISED_TEST.md` and authorizes nothing. A4 and all previous candidates are unchanged.

### 0.50 A4 live B3 (one complete match): not accepted; defect D-A4-2 registered and corrected offline (2026-12-03, owner-approved, recorded)

Session `wave_session_20261203_202958_189` in `C:\!Games\BloodHuntAFK-A4\debug` with the recording `clip_1,796,348,123,550.mp4` (both private, outside Git). Settings as in section 0.49. The owner stopped the bot by hand because it was not going to recover. **B3 is not accepted (PM): the match was not completed and not every criterion was met.** B2 acceptance and every earlier acceptance decision are retained.

- **Visit 1 (match start):** the balance was unreadable for 1.2 s, so the bot went ahead on the persisted badge (`balance_unread`) and clicked slot 1, Boss Hunter (best of Deep Freeze, Boss Hunter, Final Prey); outcome corroborated. **This is the first live use of the unreadable-balance fallback**; it worked once, which is one observation, not a validation.
- **Visit 2 (after wave 1), the failure:** the bot sent G at 75.40 s (the badge had been held one second at the wave end). The Rune controller, unchanged, sent its scheduled wave-end cancel tap (F) at 75.83 s. The shop appeared at 75.92 s while that tap was awaiting its acknowledgement, and the controller ended the whole session: `ABORTED: ... cause=overlay; intent=cancel; streak=0/2; age=0.08s; now=blessing_shop/unknown; before=active; expect=cooldown|ready; phase=preparation`. No card was clicked, the shop stayed open and nothing else was sent. The recording shows the shop open from about 73.2 s (recording time) for about 14 s, one point still unspent, the wave countdown readable at the top and the Rune HUD not visible. The owner's hypothesis (the shop and the Rune interfere) is confirmed.
- **Defect D-A4-2 (registered, new integration defect in act mode):** the buyer's visit window knew only a Rune tap that had already been sent (`pending`) and the five seconds after the last tap (`ARCANA_AFTER_F`). It did not know that the controller was about to tap, so a store opened by the bot at a wave end (Rune still active, cancel due) or when the Rune is ready in combat (activation due) can land on the controller's tap. The earlier runs passed because their opening happened to fall about five seconds after the cancel. This corrects the statement in section 0.44 that the five-second rule makes this collision unexpected for act-mode visits. It is not the manual-open abort of section 0.44: that was the owner opening the shop; this one is the bot's own G.
- **Corrective assessment (offline; developer-owned decision):** the corrective is prevention in the buyer's gate only; the accepted Rune controller, its overlay abort and every other abort are unchanged. The visit window (`visit_window_open` in `bloodhunt/wave_runtime.py`) now also requires that the HUD is not in a state from which the controller proposes a tap: preparation with the Rune active (the wave-end cancel) and combat with the Rune ready (the activations). The store therefore opens after the cancel is acknowledged and five seconds after it, as in the runs that worked. **Rejected: letting Rune taps proceed while the shop is open** (needs a change to the accepted controller, and the Rune HUD is not visible under the shop, so a tap could not be acknowledged). **Not added: any input after an abort.** Sending a closing G after a termination was considered and left out: the overlay abort is one of several protective terminations (focus loss, observation gap, operator stop, input preflight), additional input after those is not inherently safe, and nothing proves the shop state at that moment; a shop the bot leaves open is closed by the operator.
- **Regression evidence:** 1615 tests pass (1610 before; five new: the window states and the five-second rule as pure checks, the wave-end flow opens the store only after the cancel acknowledgement and without an overlay abort, a badge in a tap state opens nothing, and the same flow with the state gate removed does open, which shows the test detects the defect). The Rune decisions with buying on and no point are unchanged (existing test). Changed files: `bloodhunt/wave_runtime.py`, `tests/test_arcana_observer_runtime.py`, plus these documents.
- **Remaining limitations:** (1) a residual race: if the HUD is in a calm state when G is sent and a Rune proposal arises within the 0.3 to 0.4 s before the shop appears (the badge shows only at match start and wave ends, so this needs the end of preparation or a wave end to coincide with the opening), the unchanged controller can still abort; not reproducible offline, not measured live. (2) The state gate can delay a visit while the Rune sits ready in combat for a long time; points persist, so the purchase is late, not lost. (3) The offline flows cannot reproduce the controller's real confirmation lag, so the live behaviour of the gate is unverified. (4) The shop left open after any abort is not closed by the bot. (5) D-A3-1 dispositions and D-A4-1 are unchanged; the purchase-confirmation rule stays unvalidated. Nothing is rebuilt or packaged; A4, A3, A2, A1, S2 and RC3 are unchanged. A candidate, any live stage, B4, merge, tag and publication are separate decisions. Chrono Rush stays tomorrow's priority.

- **PM review of the correction (2026-12-03):** CI run 47247302244 on `56e12e4` verified independently (success, 14 of 14 steps). The offline correction is accepted as preliminary evidence only; **D-A4-2 remains open.** The accepted Rune controller and the protective termination behaviour are unchanged (diff of `bloodhunt/` between `4230805` and `56e12e4`: only the constant, the helper `visit_window_open` and its call site in `bloodhunt/wave_runtime.py`). Declining any input after an abort is accepted. **The residual race is retained as an explicit limitation; its frequency has not been established, and the narrow timing window alone does not show that it is unlikely in extended operation.** My timing analysis (the controller needs the same state on two consecutive samples, so its tap trails the HUD change by about 0.9 s in B3 against a G-to-shop latency of about 0.35 s) bounds the cases; it is based on one logged wave end and is not a measurement. The live signature to look for in a repeat: an `ABORTED ... cause=overlay` within about 0.5 s of an `open_requested` row. No packaging, live stage, merge, tag or publication is authorized; no candidate exists for this correction.

- **A5 candidate delivered (2026-12-03, PM-authorized packaging; experimental, unpublished):** source `82b15190258481a22f274484c33f8e70b8024077` on `candidate/a5`; candidate run 47250939128 success, validation run 47250934685 success; elevated artifact `BloodHuntAFK-v1.5-A5-82b1519-admin`, id 15802750178, digest `sha256:6a1468d6b81982fee29e72d8605d142ccc7436df30c03e926245a20060a5c5be` (wrapper download); non-elevated validation artifact id 15802025440, digest `sha256:5e0c60e75ac306176ef4ad47694cef658915bd53bd7eabfbaa0642bc5228ad81`. A5 differs from A4 only in `bloodhunt/wave_runtime.py` (the visit-window gate), tests, documents and its workflow (enforced by the build). Not yet downloaded or locally verified; D-A4-2 remains open; B3 not accepted; limitations as in `docs/A5_CANDIDATE.md`. No live stage, B4, merge, tag or publication is authorized.

- **A5 local package verification (2026-12-03, developer):** the downloaded wrapper `BloodHuntAFK-v1.5-A5-82b1519-admin.zip` (63,083,508 bytes) has SHA-256 `6a1468d6...a5c5be`, identical to the digest GitHub shows and the PM verified. The inner archive (SHA-256 `3b0f5657...df81`, 1097 entries) was extracted into the new folder `C:\!Games\BloodHuntAFK-A5\BloodHuntAFK`; all ten files of `A5_MANIFEST.txt` match their recorded SHA-256 (`sha256sum -c`: ten OK). The manifest names source `82b15190258481a22f274484c33f8e70b8024077`, run 47250939128, and lists A4 (`4ab4c93`, artifact 15784892704) as separate. Shipped `settings.py`: all thirteen experimental or authorization settings are `False` (`ARCANA_KEY = "g"`). The settings file, the four bundles and the order file are byte-identical to A4's manifest hashes; only the two executables differ, as expected from the runtime change. The A4, A3, A2, A1, S2 and RC3 folders were not touched. The elevated `wave-check` is for the owner to run; no live stage is authorized; D-A4-2 remains open.

- **A5 elevated wave-check and installation integrity accepted (2026-12-03, PM):** the elevated `BloodHuntAFK-console.exe wave-check` from `C:\!Games\BloodHuntAFK-A5\BloodHuntAFK` passed all five checks with exit code 0. The PM formally accepts A5 installation integrity. No rebuild or further installation verification is required. The self-check does not independently validate Arcana functionality or the D-A4-2 correction; D-A4-2 remains open and the residual race remains a documented limitation. A5 stays experimental and unpublished; A4, A3, A2, A1, S2 and RC3 are unchanged; no live stage, B3 repeat, B4, merge, tag or publication is authorized.

### 0.51 A5 live B3 (one complete match): not accepted; defect D-A5-1 registered and corrected offline (2026-12-03, owner-run, recorded)

Session `wave_session_20261203_214417_381` in `C:\!Games\BloodHuntAFK-A5\BloodHuntAFK\debug` with the recording `clip_1,796,352,513,888.mp4` (both private, outside Git). Settings as in section 0.49 (`WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_BUY` on). The owner stopped the bot at 205.6 s, closed the shop by hand and activated the Rune by hand to finish the match. **B3 is not accepted: the match was not completed by the bot.** D-A4-2 and every earlier decision are unchanged.

- **Five purchases, all best-ranked by the order:** visits at 42.3, 75.6, 101.6, 125.9 and 152.3 s took Indomitable (of Swift Evasion, Indomitable, Final Prey), Boss Hunter, Boss Hunter, First Blood (of First Blood, Boss Hunter, Chain Lightning) and Iron Body (of Indomitable, Iron Body, Final Prey). Every outcome `confirmed`; no `balance_unread`; one G and one click per visit up to the fifth.
- **D-A4-2 evidence (not a closure):** four wave-end visits (75.6 to 152.3 s) each followed an acknowledged cancel by 3.7 s or more (tap to G at least 5.5 s); all eight Rune taps of the session were acknowledged; no overlay abort. This is supportive evidence for the visit-window gate in one match; the residual race is neither shown nor excluded.
- **Defect D-A5-1 (new, registered; buyer closing G races the game's own close):** after the fifth purchase the balance read 0 at 153.6 s and the buyer, at its match ceiling of five, requested a closing G at 153.72 s. The game closes the store by itself after the last point is spent (visits 1 to 4: 1.1 to 1.3 s after the click). On the recording the shop was open from 149.68 s, closed at 150.98 s (recording time; session time about 153.7 s) and open again from 151.23 s until the owner closed it at 209.68 s: the game's own close came at, or just before, the bot's G, so the G reopened the store. The buyer then saw an open store, logged `close_unanswered` and `buyer_stop_session`, and did nothing more. With the store open the Rune HUD is masked, so the controller could not act and the Rune was not activated: the owner's report. No overlay abort and no Rune tap was pending, so this is not D-A4-2. Visits 1 to 4 avoided the same G only by luck of timing: the points-unknown state held the buyer back for a few samples until the shop had closed.
- **Corrective (offline; developer-owned decision):** in `scripts/arcana_buyer.py` the buyer no longer sends a closing G for the match ceiling or for "no points" within `autoclose_wait` (2.5 s) of its own last card click; it waits for the game to close the store. If the store is still open after that wait, it closes it with one G, as before. Reading and clicking the next set of a multi-point visit are not delayed. `bloodhunt/` is unchanged (the Rune controller, its aborts and the visit-window gate are as in A5). 1618 tests pass (1615 before; three new: no G when the store closes by itself after the fifth purchase, one G once the wait has passed, and the same wait for the no-points close; with the wait disabled all three fail). Changed files: `scripts/arcana_buyer.py`, `tests/test_arcana_buyer.py` and these documents.
- **Limitations:** the 1.1 to 1.6 s auto-close timing rests on this session and section 0.49; a store that closes later than 2.5 s after a click would still be toggled by the closing G. A store left open by any other path is still not closed by the bot after a session stop. Nothing is rebuilt or packaged; A5, A4, A3, A2, A1, S2 and RC3 are unchanged. A new candidate (A6), a B3 repeat, B4, merge, tag and publication need separate decisions. Chrono Rush stays tomorrow's priority.

- **PM review (2026-12-03):** commit `998fb80` and CI run 47255034337 verified independently (14 of 14 steps). D-A5-1 is accepted as a distinct defect and the offline correction as preliminary evidence. Retained from the A5 B3 run: five correct purchases, five confirmed outcome classifications, eight acknowledged Rune taps, four wave-end visits without a collision, no overlay abort. B3 remains not accepted because the match was not completed. **The remaining timing limitations (the D-A4-2 residual race and the 2.5 s wait of D-A5-1) are explicit; neither race is described as eliminated.** A5 and all earlier candidates are unchanged. Packaging and gameplay acceptance stay with the owner; no A6 exists; no merge, tag or publication is authorized.

### 0.6 Genuine blockers needing owner or PM attention

1. ~~**GitHub issue updates cannot be posted from the development machine**~~ **Resolved 2026-12-02: the PM posted all seven comments (IDs in `docs/ISSUE_UPDATES_2026-12-02.md`); no repost.** Original text: **GitHub issue updates cannot be posted from the development machine** (no `gh` and no credentials; the repository's rule is that comments are drafted for the owner). The drafts are in `docs/ISSUE_UPDATES_2026-12-02.md`.
2. **S1b behavior tests** have not been run; they gate any S1b acceptance decision.
3. **BUG-003 and BUG-004 production behavior** each await a PM decision (A4, A5).
4. **BUG-006 has no dedicated GitHub issue** (a designation only); it is tracked under Issue #6 and no dedicated issue is currently required (PM, 2026-12-02).

## Register history (sections 1 to 17)

The sections below were written as updates between 2026-12-01 and 2026-12-02 and are kept as the record. **Where one disagrees with section 0, section 0 governs** (for example, section 4.2 and section 7 describe S1c as awaiting a scope decision, and section 6 lists issue statuses that section 0.2 supersedes).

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
| Standalone Chrono-independent lobby detector (`scripts/lobby_detector.py`) | No  | Source only | Source only | Source only | **Not imported by the runtime; not active.** Corrected 2026-12-02 (was "Always on"). The startup classifier still derives "lobby" from the Chrono detector (`chrono.lobby`), so with the Chrono setting off the startup path does not use it. |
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
| BUG-005 | Closeout timeout                                       | Open. Existing evidence retained; tracked as GitHub Issue #5 (mapping corrected 2026-12-02; the earlier statement that no number was recorded was stale).                                                                                        |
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
