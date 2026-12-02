# BUG-004 — Smelt postcondition design

Status: design and unwired model only. No runtime behavior changed, no retries proposed.
Evidence labels used below: **source** (read the code), **dev-test** (executed on the development machine), **reported** (owner log, not independently reproduced), **unknown**.

## 1. The problem, restated precisely

`routines.run_guarded` returns `True` when every step of the profile sequence was *sent* (click, key, wait) and no guard tripped. It does not look at the screen. So "routine completed" means "inputs were dispatched", not "gear was smelted".

- **source:** `run_guarded` verifies the guard (stop/pause, exact window, capture geometry, session limit) and click coordinates before acting; it never inspects an outcome.
- **dev-test:** `docs/research/bug004_completion_characterization.py` (3 tests, passed; its copy of `run_guarded` is byte-identical to `bloodhunt/routines.py`) shows no-effect callbacks still return success, a guard failure stops remaining steps, and invalid geometry stops before any callback.
- **reported:** third RC2 session: all 13 steps logged, `sequence_done` at 335.89 s, then `STOPPED` for the storage warning at 336.43 s, and the owner saw the gear still present.
- **source:** after `sequence_done` the runtime sets `smelt_used`, waits for next-match recognition, and stops if the storage-warning template reappears. So the stop 0.54 s after `sequence_done` is the existing outcome check doing its job. **Inference, not observed:** the warning was probably visible again right after the final START click, which would mean storage was still full when the routine ended.
- **unknown:** which step failed, or whether any smelt executed. `routines.py` and `storage_recovery.py` are byte-identical between the pre-RC2 parent and tested RC2, so this is not shown to be an RC2 regression.

## 2. Observable postconditions

| Signal                                              | Exists today?                                          | What it proves                                                  |
|-----------------------------------------------------|--------------------------------------------------------|-----------------------------------------------------------------|
| Storage-full warning absent after START             | Yes (`routine_storage_full` template, checked on launch)| Enough space was freed (necessary for success)                  |
| Next-match screen seen (match found/loading/hero)   | Yes (post-match detector screen labels)                | The absence of the warning is positive, not a missed frame      |
| Smelt rewards ("Acquired") screen seen after confirm| **No: needs a new small crop** (CORRECTED 2026-12-02: no step-10 screenshot exists, see `bug004_reference_asset_recovery.md`) | A smelt actually executed                          |
| Forge open / filter applied / confirm popup (conditional, see section 9) / list cleared | **No: new crops**                                 | Where in the sequence a failure happened (diagnostic)           |

The two signals that already exist prove only the end state. The rewards screen is the one new signal that separates the competing explanations (section 4), so it is the highest-value addition.

## 3. Verdict model (implemented, unwired)

`scripts/storage_postcondition.py`, tested by `tests/test_storage_postcondition.py` (13 tests, including an exhaustive 162-case comparison against an independently written oracle).

- **success:** rewards screen seen, warning absent after launch, next-match screen seen, and `confirm <= acquired <= launch` in time. This is rare by construction: exactly one of the 27 tri-state combinations of the three signals qualifies.
- **failed:** warning reappeared after launch (reason says whether a smelt was confirmed), or any step screen was positively identified as absent.
- **unverified:** nothing contradicts it but required evidence is missing.
- `input_completed` (`run_guarded`'s return value) carries **no weight**: flipping it never changes a verdict (tested).
- Every non-success verdict means stop. No verdict authorizes a retry.

## 4. What the verdicts would tell us about BUG-004

| Observation                                              | Reading                                                                  |
|----------------------------------------------------------|--------------------------------------------------------------------------|
| Rewards screen seen, warning still present after START   | Smelted, but not enough space freed (rating threshold, or too little gear at/below it) |
| No rewards screen, warning present                       | No smelt executed: an input did not land, or nothing was eligible        |
| No rewards screen, filtered list empty or SMELT disabled | Nothing eligible at that rating; clicks were fine                        |
| Step screen absent at step N                             | The click before step N did not land; N localizes it                     |

These are hypotheses until real screens are scored. The model only says what to look for.

## 5. Proposed phases (each needs its own approval)

1. **Done (this change):** model and tests, unwired.
2. **Observation only, no behavior change:** score each routine step's expected-next-screen crop and record the numbers in a private trace beside the session CSVs, as the BUG-002 trace does. The sequence, timing, inputs and stops stay exactly as today. This should localize the failing step on the next occurrence.
3. **Gating, separate review:** require `success` before the runtime continues; otherwise stop. The existing protective stop already covers the warning case, so this mostly adds precision to the stop reason. Retries remain out of scope.

### Phase 2 status (implemented, observation only)

`scripts/storage_trace.py` and an optional `observer` argument on `routines.run_guarded` record a private `storage_trace.csv` during the guarded routine. Per step it logs how much the screen changed since the previous step (an overall mean absolute difference and a 4x4 grid on a 64x36 grey thumbnail), the existing classifier's screen label, and timing. A step that is expected to change the screen but barely did is flagged `suspect_no_effect`, and the summary row names the first such step: that is the point where the observed screen diverges from a working sequence.

- **Read-only:** looks happen inside each step's existing absolute-time wait, so no input, step, order, wait or guard changes. Tests prove identical inputs and fake-time timestamps with and without it (capture time is charged to the fake clock), and fault injection (a slow observer, an input-sending observer) made that test fail as it should. With `observer=None` the original path runs.
- **Cost (development machine):** about 25 ms per step (capture 16.5, classify 7, thumbnail 1.2), inside a 150 ms lead. Two small timing effects exist: the baseline thumbnail adds about 1 ms before the first click, and the final START step (no wait) is looked at after its click, delaying `sequence_done` by about 25 ms.
- **Bounded and isolated:** a few rows per run, 500 per session, numbers only, and any error disables it for the session.
- **Limits:** this is not visual verification. It cannot say a step reached the *right* screen, only that the screen changed. Ambient animation can hide a no-effect click, the 1.0 threshold is uncalibrated (raw numbers are authoritative), and steps that may legitimately not change the screen (typing, the confirmation popup variant, dismissing rewards) are never flagged. The rewards-screen reference crop remains the outstanding evidence dependency, and no full-verification claim is made.
- The characterization harness's copy of `run_guarded` characterizes the RC2 function; the current function adds only the optional observer.

## 6. Evidence requested from the owner (private; never committed)

- The third-session console log lines for the 13 steps (clicked coordinates, any warnings).
- Fresh `snap` screenshots, on the gaming PC at 1920x1080, of: the forge after SELECT ALL; the smelt confirmation popup (with and without the "contains Legendary gear" variant); the rewards screen; the forge after a successful smelt; the filter with a rating that matches nothing.
- ~~The result of `routine check` on the gaming PC~~ (withdrawn 2026-12-02: the routine's step screenshots are not shipped, so it draws on blank images). The reduced list is `docs/BUG004_SMELT_SCREENSHOT_GUIDE.md`.
- ~~Whether the smelt confirmation popup always appears. The profile's step 9 click lands on empty background when it does not, so its postcondition must tolerate both variants.~~ **Answered 2026-12-02: it does not always appear** (owner-confirmed no-popup manual smelt, section 9). The "empty background" premise is also not supported: without a popup the ACQUIRED overlay is on screen.

## 7. Risks and non-goals

- A false "failed" stops a run that was fine. That is the conservative direction and matches today's stop behavior.
- A false "success" would be worse, so success requires the rewards screen and the next-match evidence both.
- No retry, no re-run of the routine, and no change to the click sequence is proposed here.

## 9. Manual smelt observation (2026-12-02): observed outcomes versus assumptions

Source: four owner screenshots of one successful manual smelt and the owner's statement that SMELT produced **no confirmation popup**. Full assessment: `docs/research/bug004_manual_smelt_evidence.md`. Private screenshots are not committed.

| Item                                                                        | Status                                                                                                                                                  |
|-----------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------|
| A confirmation popup appears after SMELT                                    | **Corrected.** It is not unconditional: no popup in this manual smelt (owner-confirmed). The original author tied it to Legendary gear in the selection. |
| An ACQUIRED rewards overlay follows the smelt                               | **Observed**, one item (URU SHARD) with its quantity, SPACE CONTINUE, the forge blurred behind.                                                         |
| The overlay proves a smelt                                                  | **Not by itself.** It is generic. Smelt-specific evidence is the combination: URU SHARD quantity equal to the projected proceeds, the balance change, the selection count.   |
| Currency and item counts                                                    | **Reconcile exactly**: 168,169,280 + 325,920 = 168,495,200; 871 - 765 = 106.                                                                            |
| Production recognition                                                      | Labels all four frames `unknown`; no marker above 0.277 (threshold 0.85). Nothing recognizes smelt screens, and the overlay is not mistaken for a post-match screen (one frame each). |
| The CONFIRM spot in the no-popup case                                       | **Unknown**: the click would land while the ACQUIRED overlay is up.                                                                                      |
| Why the RC2 run left the gear in place                                      | **Not explained.**                                                                                                                                      |

Consequence for the verdict model: a postcondition must not assume a confirmation step, and must not treat the word ACQUIRED alone as proof. The model stays unwired and unchanged.

## 10. Outcome models after the manual evidence (2026-12-02)

The mechanics baseline and the assessment of both unwired models are in `docs/research/bug004_smelt_mechanics_baseline.md`. In short: the screen-ordering model here had a defect (it required the confirmation popup) and an overstatement (the rewards screen "proves a smelt"); both are corrected, and a separate pure model, `scripts/smelt_outcome.py`, represents reconciliation of the reward, the projection, the currency balance and the item counts. Neither is wired into the runtime. The owner confirms the manual smelt contained no Legendary gear; the popup's Legendary condition is historically documented, accepted by the owner as the working requirement, and not owner-verified.
