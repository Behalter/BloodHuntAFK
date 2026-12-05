# BloodHuntAFK — development continuity instructions

Onboarding order: this file, then PROJECT_STATE.md, DEVELOPMENT_LOG.md and section 0 of docs/ACCEPTANCE_STATUS.md (the authoritative acceptance register). Read this file, [current project state](docs/PROJECT_STATE.md), and [development log](docs/DEVELOPMENT_LOG.md) before starting or resuming development. These are the current handoff; CLAUDE.md, BOT_NOTES.md, docs/WAVE_AWARE_PLAN.md and docs/VIDEO_ANALYSIS.md are supporting historical/architecture references, not authoritative current status. Check live source if documents disagree.

## Workflow
- Repository: Behalter/BloodHuntAFK. Active branch: feature/wave-aware-rune. Verify HEAD and inspect changes since the last tested commit before editing. Do not assume documentation commit HEAD was itself tested.
- Project owner is the Windows acceptance tester. Assistant acts as technical lead, developer, architect, QA, release engineer and project manager. Routine repository inspection, development, regression tests, feature-branch commits, CI and issue updates have standing authorization from the owner. Do not merge main, tag or publish a formal release without explicit approval.
- Execute approved tasks using available tools rather than repeatedly asking permission or describing intended work. Return control when a meaningful deliverable, genuine blocker, consequential decision outside authorization, or actual tool limitation is reached.
- Preserve existing safety protections. No anti-cheat bypass, concealment, process injection or security circumvention. Do not launch or operate the actual game from development tooling; owner performs Windows acceptance.
- Verify actual results. Distinguish reported historical evidence, independently executed checks, hypotheses, unintegrated experiments, committed code, CI and Windows acceptance. Never invent results or count an unexecuted test as passing.
- No raw recordings, full screenshots, debug logs containing identifiers, credentials, personal paths or private data in Git. Public-safe synthetic fixtures, small cropped references and sanitized summaries only. The repository is public.

## CI and compute cost policy (owner directive, 2026-12-04; standing)
- The GitHub Actions allowance and a $10/month hard-capped paid budget are shared with GhostworksArcade. The December 2026 included compute was exhausted in four days.
- Local first: targeted local tests for routine changes; broader local suites only when scope or risk justifies; favour real integration boundaries and reproducible defect coverage over test counts; reuse valid evidence; no repeated full regression or mutation campaigns without a stated reason.
- Hosted CI: do not trigger it for documentation-only changes where practical; consolidate related changes before pushing; reserve full matrices for integration, acceptance-candidate and release-candidate milestones; no redundant runs; investigate a failed job before rerunning; rerun only affected jobs where supported; never retry billing-blocked workflows.
- Reports must separate: local validation completed; GitHub-hosted CI completed; CI outstanding or intentionally deferred (and why more hosted CI is needed, if so). Never present deferred CI as passed.
- Workflow trigger changes are proposed to the PM first, never edited unprompted. Self-hosted runners may be considered later, but nothing is installed, registered or configured, and no service or system setting is touched, without explicit owner approval.
- This does not weaken acceptance criteria, protective controls, release gates, source verification or evidence requirements, and the owner and PM authorization boundaries are unchanged.

## Durable checkpoint protocol
1. At session start, read these three documents, inspect current HEAD, issues, relevant source and latest CI. Reconcile discrepancies.
2. Before substantial changes, record the next work unit and baseline in PROJECT_STATE.md. During development preserve reproducible work in small commits or clearly labeled non-runtime research checkpoints; never silently leave the only copy in a chat or temporary execution environment.
3. At every meaningful milestone (including failed experiments, test runs, blockers and outstanding CI), update PROJECT_STATE.md with current status, exact tested SHA, evidence, limitations, artifact locations and the first actionable next step. Append a dated entry to DEVELOPMENT_LOG.md. Keep the state file concise and roll history into the log. Commit checkpoint updates alongside associated code when practical.
4. Verify the branch ref and read back the files after each checkpoint commit. Report what is actually committed versus local only. For CI, save run ID, tested SHA and status; do not claim completion while pending. A docs-only checkpoint is not evidence of new runtime testing.
5. Before returning control to the owner, persist the latest recoverable milestone. If tools prevent a commit, explicitly report the gap and provide a recoverable local artifact if available. Resume from the last durable checkpoint after any interruption.

## Environments and evidence labels
- Three separate environments exist. The assistant normally works on the development machine and then has no direct access to the gaming PC, its install directories, local settings, screenshots, recordings or diagnostic logs. **Since 2026-12-02 the assistant may also run on the MSI gaming PC** (permanent workspace `%USERPROFILE%\Documentsepo_projects\BloodHuntAFK`, local `.venv`); there it still must not launch the game, modify installs under `C:\!Games`, or commit or alter private evidence under `C:\!Transfer`, and results from it are still development-machine-class evidence (source tests), not gaming-PC acceptance.
  - **Development machine (assistant):** source inspection, offline recognition tests, mocked integration tests, local unit tests. Never runs Marvel Rivals or BloodHuntAFK against the game.
  - **GitHub Actions:** Windows CI validation (tests, template checks, frozen/elevated packaging, archive integrity) and build artifacts. GitHub is the shared source of truth and the build distribution channel.
  - **Gaming PC (owner):** the only place Windows acceptance testing happens. The owner installs candidate builds from GitHub artifacts and returns sanitized results; private diagnostic artifacts are transferred by the owner on request.
- Every reported result must name the environment it came from. Label evidence as one of: source inspection, development-machine test, GitHub Actions run (run ID + SHA), or gaming-PC acceptance. A result from one environment is not evidence for another; only gaming-PC acceptance can close an issue.
- Chrono Rush is live only Friday through Sunday. Live Chrono testing windows: 2026-12-04 to 2026-12-06, then each following weekend. Target RC3 readiness is Thursday 2026-12-03, tentative and conditional on satisfactory engineering and QA results. Chrono work during the week is offline only.

## Restart prompt
Continue BloodHuntAFK development in Behalter/BloodHuntAFK on feature/wave-aware-rune. Read AGENTS.md, docs/PROJECT_STATE.md and docs/DEVELOPMENT_LOG.md, verify HEAD, then resume the next action. Update the checkpoint as work progresses.
