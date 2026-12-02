# Pre-Chrono core defects: BUG-003, BUG-005 and BUG-004 reviewed offline

Written 2026-12-01 on the development machine, starting HEAD `1ac9e12bd79ff281a5901288c377b648590d3040`. Everything here is existing repository evidence plus mocked-runtime tests. No runtime, controller or candidate file changed, no input was sent, no game was launched, and frozen RC3, S1 and S1b are untouched. Evidence labels: **source** (code read), **dev-test** (mocked runtime, development machine), **reported** (owner log, aggregated, not reproduced by the developer), **unknown**.

New isolated tests (all characterize today's behavior, none changes it): `tests/test_bug003_owner_timeline.py` (12), `tests/test_closeout_timeout_characterization.py` (9), `tests/test_storage_outcome_characterization.py` (9). Full suite: 1,189 tests pass (1,159 before).

> **Update (2026-12-01, later).** The PM approved BUG-003 option B and the BUG-005 diagnostics. They are implemented on the branch and described in `docs/research/core_defect_diagnostics_and_evidence.md`, together with the evidence inventory and the files still required from the owner. The stop decisions, the 90 s timeout and the BUG-003 proposal (still not applied) are unchanged. The sentence in section 3.1 that the stop text carries no cause is superseded for builds that include the change.

## 1. Defect status

| Defect  | Failure                                                             | Cause known?                                                                                                     | Fix exists?                                         | Status after this review                                                  |
|---------|---------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------|---------------------------------------------------------------------------|
| BUG-003 | Resume after a pause with a pending Rune tap stops the run          | Mechanism: yes (source, dev-test). Which resumed screen in the owner's session: no.                              | Yes, a proposal (unwired); now rebased and verified | Open. Decision needed. The proposal is technically applicable.            |
| BUG-005 | Closeout stops with a timeout after 90 s                            | Mechanism: yes (source, dev-test). Why the victory was never verified in the recorded case: no.                  | No                                                  | Open. Blocked on evidence that exists privately and on a design decision. |
| BUG-004 | Smelting routine completed but the owner saw the gear still present | Not established. Attempted: yes. Observed outcome: only the warning check. Confirmed smelt: nothing observes it. | No (unwired model and observation-only trace exist) | Open. Blocked on a rewards-screen reference and a live trace.             |

## 2. BUG-003: pause and resume (issue #3)

### 2.1 Demonstrated root cause, and what is not demonstrated

The owner's RC2 stage-4B log (`docs/RC2_ACCEPTANCE.md`): cancellation attempted 87.83 s, operator pause 88.88 s, resume 107.38 s, then `STOPPED: pre-pause Rune tap unresolved; no automatic retry` at 108.45 s. Two attempts, one acknowledged, zero interrupted. The pause lasted **18.50 s** (reported).

Demonstrated (source and dev-test, `tests/test_bug003_owner_timeline.py`):
- The runtime keeps a pending tap through a pause. After three fresh stable observations it keeps the tap only if the resumed phase equals the tap's phase **and** the Rune is in the expected state. Otherwise it stops, sends nothing, and does not relabel the tap.
- It ignores how long the pause lasted. The mocked runtime reproduces the owner's counts exactly (two attempts, one acknowledged, zero interrupted, no key sent after the pause) for a resume into the next phase and for a resume in the same phase with the Rune still active. A resume in the same phase with the expected Rune state is reconciled and counted as an acknowledgement for any pause length from 1 s to 40 s.
- The 18.5 s pause is longer than every preparation phase observed (14.5 to 15.0 s in 10 phases, reported), so the pending cancel's own phase instance was over by the time the game resumed.

**Not demonstrated:** which of the two stopping screens the owner saw. The resumed screen was not recorded. So the stop is consistent with, but not proven to be, a phase change. What can be said exactly: any screen that stops the run today would be retired by the proposal.

Two distinct problems follow from the same missing information:
1. **Usability (the reported defect):** a protective stop after a long pause, with no retry.
2. **Accuracy (not reported, shown by test):** after a long pause the runtime may count a tap as acknowledged because a later wave happens to be in the same phase and Rune state.

### 2.2 The existing proposal

`docs/proposals/bug003/` (decision table, `obsolete-pending.patch`) and the unwired `scripts/pending_reconciliation.py`. It retires a tap as **indeterminate** (never acknowledged, never interrupted) when the phase differs or the pause was 14 s or longer, only if the ability reads clear, the cause was a plain pause, and none was retired in the match. It sends no input and retries nothing.

| Question                    | Result                                                                                                                                                                                                                                                                                                                                                           |
|-----------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Technically applicable?     | Yes, with one trivial rebase. Against `1ac9e12` the original patch fails on one hunk (the import block, because later imports were added); the other seven runtime hunks apply with offsets.                                                                                                                                                                     |
| Rebased patch               | `docs/proposals/bug003/obsolete-pending-rebased-1ac9e12.patch` (7 files, +250 -35). It applies cleanly to a clean `1ac9e12` tree (`git apply --check`) and the full suite then passes (1,179 tests).                                                                                                                                                             |
| Conflict with later work    | Two P0 golden-equivalence scenarios (`ack_pause_phase_changed`, `ack_pause_long_same_phase`) pin the pre-change stop that the proposal changes on purpose. The rebased patch excludes exactly those two from the golden comparison; they are covered by `tests/test_pause_obsolete_pending.py`.                                                                  |
| Regression coverage         | Its own 21 tests plus the 14-test pause/resume matrix, the identity characterization and an exhaustive oracle over thousands of combinations. Mutation check redone on the rebased tree: six mutations (no retirement limit, pause length ignored, every pause long, ability not required, origin not required, unknown pause treated as short) are each caught. |
| Behavior on the owner's log | Every resumed screen that stops today is retired (4 of 6 screens), and the 2 that reconcile today (preparation, Rune cooldown or ready) would also be retired after an 18.5 s pause.                                                                                                                                                                             |

### 2.3 Remaining deficiencies

- **Cost of the proposal:** a tap that today reconciles correctly after a long pause becomes an indeterminate retirement. A session that pauses often could be refused at replay for lack of a genuine acknowledgement.
- **The 14 s constant** rests on one mode and about ten phases (Nightmare 1 solo). A different mode or a game update could shorten phases.
- **Wave identity is still unknown;** only the phase is tracked. Reading the objective-line wave number is not validated (only 4 and 5 were seen).
- **The resume gate** depends on phase recognition, which is weak in boss phases.
- **Not live-tested.** No gaming-PC result exists for any of it.
- **Missing root-cause evidence** is the resumed screen of the owner's session.

### 2.4 Decision needed

| Option                                                                                  | Behavior change | Resolves the unknown cause?               | Needs                                 |
|-----------------------------------------------------------------------------------------|-----------------|-------------------------------------------|---------------------------------------|
| A. Integrate the rebased proposal                                                       | Yes             | Moot: it handles both candidate causes    | PM approval, gaming-PC acceptance     |
| B. Diagnostic only: add the pause length, resumed phase and Rune state to the stop text | No              | Yes, on the next pause with a pending tap | PM approval for a runtime text change |
| C. Leave as is                                                                          | No              | No                                        | Nothing                               |

Recommendation: **B first, then A** if the PM accepts retirement as the intended behavior. B costs nothing in behavior, mirrors the accepted P0 change, and would turn the unknown into a recorded fact the next time a pause is tested. Neither was done here.

## 3. BUG-005: closeout timeout (issue #5)

### 3.1 Demonstrated failure conditions

After the match ends and Rune input is latched off, the runtime starts a closeout. It leaves by replaying (verified victory, verified summary and the original replay button), by SPACE advancement (verified victory, skip control found, at most 5 presses), or it stops. `STOPPED: closeout timeout; no further input.` fires **90 s after closeout starts**. Dev-test (`tests/test_closeout_timeout_characterization.py`, mocked runtime, no input):

| Condition after closeout starts                                                             | Result                                                               |
|---------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| Skip control found, victory never verified (the recorded signature)                         | Timeout after 90 s, no key and no click after closeout began         |
| Victory verified but no summary and no button                                               | Same timeout                                                         |
| Victory and summary verified, replay button not recognized                                  | Same timeout                                                         |
| Summary without the victory header, replay button present (defeat, draw or a missed marker) | Same timeout                                                         |
| Victory verified with the skip control                                                      | SPACE up to 5 times, then `STOPPED: bounded SPACE advancement limit` |
| Same screens with a verified victory                                                        | Normal replay (control)                                              |

The 90 s limit sits between 90.0 s and 91.0 s at the 0.5 s cadence. While waiting, the runtime logs a `closeout` row on each screen change and a `nav_evidence` row about every 5 s (victory flag and the two button scores).

### 3.2 Known versus suspected

| Item                                                                                                                                                            | Status                                   |
|-----------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------|
| The recorded case: overnight session, 21 verified completions, match 22 closeout timed out about 04:21 with no verified victory although skip scores were 1.000 | Reported (aggregated; raw files private) |
| The mechanism that produces that stop                                                                                                                           | Known (source, dev-test)                 |
| Why the victory was not verified in match 22                                                                                                                    | **Unknown**                              |
| Suspected: the match ended without a victory (defeat or draw; no such screen has been recorded)                                                                 | Suspected                                |
| Suspected: a victory screen whose header marker was not recognized                                                                                              | Suspected                                |
| Suspected: an interrupted final activation changed how closeout began                                                                                           | Suspected                                |
| Whether the 90 s limit itself is wrong                                                                                                                          | Unknown; no evidence either way          |

### 3.3 Existing and missing evidence

- **Existing reproduction coverage:** none at runtime level before the nine tests above (earlier tests only checked that the stop text reaches the detector trace and that the startup machine has its own limit).
- **Missing:** the `closeout` and `nav_evidence` rows and the samples around 04:21 of that overnight session. They exist in the owner's private session files (the aggregated review did not record them). They would show the screen and markers the bot saw and whether the victory flag ever turned on. No new gameplay is needed to read them.
- **Missing:** a reference for a defeat or draw screen. None exists in the repository.
- **Going forward:** RC3 and the S1 builds write `detector_trace.csv` around a non-routine termination, which includes this stop; the `closeout` and `nav_evidence` rows in `actions.csv` are the main record. Whether the trace carries victory markers is unverified.

### 3.4 Outstanding engineering decisions

1. Is stopping after 90 s without a verified victory the intended behavior? (A stop is conservative and silent about cause.)
2. Add a cause to the stop text (victory flag, last screen and markers, button scores), diagnostic only? Recommended, same reasoning as BUG-003 option B.
3. Recognize defeat and draw screens? Needs references that do not exist.
4. Change the 90 s limit? Not without evidence; the tests pin it.

## 4. BUG-004: smelting outcome (issue #4)

### 4.1 Attempted, observed and confirmed

| Level                                       | What exists                                                                                                                                                                                          |
|---------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Attempted                                   | `run_guarded` returns True when every step was **sent**; `sequence_done` is logged. Reported in the RC2 session: 13 steps, `sequence_done` at 335.89 s.                                              |
| Observed                                    | Only the storage-full warning check. In the RC2 session the run stopped 0.54 s after `sequence_done` (reported). Inference, not observed: the warning was visible again after the final START click. |
| Confirmed (a smelt executed)                | **Nothing observes it.** The rewards screen has no reference crop. The owner saw the gear still present (reported).                                                                                  |
| Which step failed, or whether any smelt ran | Unknown. The routine and recovery files are byte-identical between the pre-RC2 parent and RC2, so this is not shown to be an RC2 regression.                                                         |

Dev-test (`tests/test_storage_outcome_characterization.py`, mocked runtime): the runtime logs `sequence_done` and a `match_complete` row (`...confirmed before storage routine`) and counts a victory **when the routine starts**, whatever happens afterwards. If the warning is back after the routine the run stops with `STOPPED: storage warning after launch, repeat routine, or smelting disabled.`; it never repeats the routine and sends nothing more. If the warning is absent afterwards the run continues, and **no row of any kind says whether a smelt happened**. A warning before the summary is verified does not start the routine.

One more consequence: a successful-looking run and a run where the routine silently did nothing are indistinguishable in the log whenever the warning does not return.

### 4.2 Existing diagnostics and what they cannot do

- `scripts/storage_postcondition.py` is an unwired verdict model (13 tests) that would call a smelt `success` only with the rewards screen, no warning after launch and next-match evidence in order. It carries no weight on the input result.
- `scripts/storage_trace.py` (in RC3 and later builds) records per-step screen-change numbers and flags a step expected to change the screen that barely did. It is observation only and cannot say a step reached the right screen. No gaming-PC `storage_trace.csv` is recorded in the repository.

### 4.3 Blockers

- The smelt rewards-screen reference crop and the other screens listed in `docs/research/bug004_postcondition_design.md`, section 6 (owner evidence, private).
- A live occurrence with the trace (needs a storage-full event; not Chrono-dependent but not schedulable).
- Whether the smelt confirmation popup always appears (the profile's step 9 lands on empty background otherwise).

## 5. Recommended priority order

1. **BUG-003.** Actionable now: a verified, rebased proposal and a cheap diagnostic option. Needs a PM decision (A, B or C in 2.4). Gaming-PC acceptance applies only to a behavior change.
2. **BUG-005.** Potentially the most costly in practice, since it ended an overnight run after 22 matches, but blocked on reading the private closeout rows of that session and on a decision about diagnostics. Retrieving those rows is existing evidence, not new gameplay.
3. **BUG-004.** Blocked on references and a live trace. The only offline-actionable item is the diagnostic question of whether the log should say that no smelt outcome was observed.

## 6. What changed in the repository

Three new test files, the rebased proposal patch, a short applicability note in `docs/proposals/bug003/DECISION_TABLE.md`, and entries in `docs/PROJECT_STATE.md`, `docs/DEVELOPMENT_LOG.md` and `docs/ACCEPTANCE_STATUS.md`. No source or runtime file, and no workflow, artifact, candidate or private evidence.

Redundant guards found while mutation-checking the new tests (documented, not tested): in closeout, `victory_observed` in the replay condition is implied by a verified summary (which already requires the victory header); and the `smelt_used` guard in the closeout block is unreachable after a routine because the runtime has already moved to waiting for the next match.
