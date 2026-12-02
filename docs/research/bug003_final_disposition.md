# BUG-003 final engineering disposition: the obsolete-pending proposal

Written 2026-12-02 on the development machine, starting HEAD `4e75901ad02acd0a626db1d22bb338545e97daa3`. Offline analysis and documentation only. The proposal stays **unintegrated**: nothing here changes the runtime, the protective stops, or any candidate.

## 1. Confirmed evidence

The original stop is explained (`docs/research/core_defect_original_evidence_findings.md`, section 3): in the owner's RC2 stage-4B run the cancel was sent in preparation at 87.834 s, the operator paused from 88.883 s to 107.377 s (18.49 s), and the three fresh observations after the resume were `combat` with the Rune `ready`. The Rune state was one the cancel expects; the **phase had changed** during the pause, and the existing rule requires both. The PM confirmed that reading. Preparation began at 87.069 s and lasts about 15 s, so it ended during the pause.

## 2. The proposal in one paragraph

After a pause, if a tap is still pending, the existing rule reconciles it (counted as an acknowledgement) or stops. The proposal adds a third outcome, **retired as indeterminate**: when the phase differs, or the pause was 14.0 s or longer, the tap's wave can no longer be identified, so the tap is neither acknowledged nor interrupted and nothing is sent. It applies only if the ability reads clear, the cause was a plain pause, and no tap was already retired in the match. Everything else keeps today's protective stop.

## 3. Assumptions, checked against all the evidence now available

| Assumption                                                                                           | Status against the evidence                                                                                                                                                                                                                                                                                                                                           |
|------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| The runtime knows only the phase, never the wave                                                     | **Confirmed.** The stop in stage 4B is exactly a phase mismatch; the code and tests agree.                                                                                                                                                                                                                                                                            |
| A pause shorter than the shortest phase cannot hide a whole phase (`PHASE_MIN_SECONDS` = 14.0 s)     | **Strengthened.** The original basis was 10 preparation phases (14.5 to 15.0 s). The overnight session adds 84 complete preparation phases: minimum 14.5 s, maximum 15.5 s, median 15.0 s. The constant sits 0.5 s under the shortest ever seen. The owner's 18.49 s pause exceeds the longest (15.5 s). Still one game mode and difficulty (the solo runs recorded). |
| A same-phase observation after a long pause may be another wave, so it is not evidence about the tap | **Confirmed by test** (a 40 s pause and the same phase is acknowledged today), and not contradicted by any recording. The recordings contain only the one pause (stage 4B), so how often long same-phase resumes occur is unknown.                                                                                                                                    |
| The ability must read clear before a tap is retired                                                  | **Not checkable on this log.** RC2 recorded no stun reading for the resumed frames. The guard is retained; builds with the new diagnostics will record it.                                                                                                                                                                                                            |
| One retirement per match is enough                                                                   | **A policy choice, not an evidence-derived number.** Seven RC2 sessions hold one pause. The limit prevents a stuck loop; it should be confirmed or changed by the PM.                                                                                                                                                                                                 |
| A retired tap is indeterminate, not acknowledged                                                     | **Conservative and, for stage 4B, probably an undercount.** The Rune was ready at 107.4 s after being active from 77 s, which fits a landed cancel (an uncancelled Rune would still be active). An operator keypress during the pause cannot be excluded, which is why the proposal does not claim it.                                                                |

## 4. Accounting accuracy

- **Today's exposure:** a long pause followed by the same phase and an expected Rune state is counted as an acknowledgement although the tap may belong to another wave. This is shown by test (40 s). The proposal removes it (such a tap is retired).
- **No false acknowledgement under the proposal:** a retired tap is never added to `acknowledged` or to `interrupted`; it has its own counter (`retired`, `Rune taps retired`) and its own log row with the reason, the pending phase, the resumed screen and Rune state, and the pause length.
- **The replay gate stays strict:** `accounted(...)` treats a retired tap as resolved-as-indeterminate so the run is not refused for it, but replay still needs at least one genuine acknowledgement (tests: a retired tap with a genuine acknowledgement proceeds; with none it is refused; without the retired accounting it is refused). In the stage-4B log the tally would be 2 attempts, 1 acknowledged, 1 retired: accounted, with the required genuine acknowledgement present.
- **Where it understates:** a tap that did land and is retired is not counted as acknowledged. In stage 4B that is probably one acknowledgement short. This is the safe direction; it can only make the replay gate stricter, never looser.
- **Where it changes a count that is correct today:** a long pause with the same phase and expected state that really was the same wave is retired instead of acknowledged. This is the intended cost; it is bounded by one per match.
- **Pause length measurement:** the runtime measures it from the pause row to the resume at a 0.1 s poll, including any wait for game focus; this is far finer than the 0.5 s margin to the threshold.

## 5. Limitations that remain

- The threshold is a measured constant for one mode; a different mode or a game update could shorten phases (the constant lives in a maintenance block owned by Content Design).
- Wave identity is still unavailable; reading the wave counter from the objective line is not validated.
- The resume gate depends on phase recognition, which is weak in boss phases.
- No gaming-PC test of any retirement exists. The proposal's acceptance steps (a pause during a pending cancel or activation; resume after a short pause, after a phase change and after more than 15 s) have not been run.
- A session that pauses often could be refused at replay for lack of a genuine acknowledgement (one retirement per match limits, but does not remove, this).

## 6. Regression coverage

| Area                                                      | Coverage                                                                                                                                                                                                                   |
|-----------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| The decision function                                     | `tests/test_pending_reconciliation.py` (9 tests, including an exhaustive comparison against today's rule over thousands of combinations); six mutations of the function are each caught.                                   |
| The runtime with the proposal applied                     | `tests/test_pause_obsolete_pending.py` (21 tests): retirement, boundaries at 13 s and 15 s, stun at resume, the limit, two cycles, exactly one new action after a retirement, accounting.                                  |
| Today's behavior, characterized                           | `tests/test_pause_resume_matrix.py` (14), `tests/test_pause_identity_characterization.py` (9), `tests/test_bug003_owner_timeline.py` (12: the owner log reproduced, and what the proposal does with every resumed screen). |
| Diagnostics on the guarded stops                          | `tests/test_stop_diagnostics.py`: the pause/resume stop text, with 21 golden scenarios proving the diagnostics changed no decision.                                                                                        |
| Tests that change on purpose when the proposal is applied | Three existing tests (the phase-changed stop in two places and the long-pause acknowledgement) and six golden pause scenarios; they are listed and adjusted in the rebased patch.                                          |

**Applicability.** The earlier rebased patch (`obsolete-pending-rebased-1ac9e12.patch`) no longer applies to the current head, because the stop diagnostics changed the same sites. A third rebase, `obsolete-pending-rebased-4e75901.patch`, applies cleanly to a clean `4e75901` tree (`git apply --check`) and the full suite then passes there (1,231 tests). Resolving the conflicts was mechanical: the import line, the reset of the match counters, and the stop site, where the diagnostic text now serves the remaining protective stops (a stun at resume, a second retirement, an unclear ability, an unreliable resume). The older patch is kept as history and marked superseded. **Neither patch is applied to the branch.**

## 7. Disposition

- **Root cause of the stop:** established.
- **Technical status of the proposal:** applicable, tested, mutation-checked and consistent with the confirmed evidence; its main assumption (the 14.0 s threshold) is better supported than when it was written.
- **Unintegrated, and awaiting a PM decision.** Approving it is a behavior change: a tap whose wave cannot be identified would be retired as indeterminate instead of stopping the run, and it needs the gaming-PC acceptance steps above. Two choices are the PM's: whether retirement is the intended behavior for a phase change during a pause, and the one-per-match limit.
- **BUG-003 stays open.**
