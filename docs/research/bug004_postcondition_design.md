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
| Smelt rewards ("Acquired") screen seen after confirm| **No: needs a new small crop** (step 10's screenshot exists privately) | A smelt actually executed                          |
| Forge open / filter applied / confirm popup / list cleared | **No: new crops**                                 | Where in the sequence a failure happened (diagnostic)           |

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

## 6. Evidence requested from the owner (private; never committed)

- The third-session console log lines for the 13 steps (clicked coordinates, any warnings).
- Fresh `snap` screenshots, on the gaming PC at 1920x1080, of: the forge after SELECT ALL; the smelt confirmation popup (with and without the "contains Legendary gear" variant); the rewards screen; the forge after a successful smelt; the filter with a rating that matches nothing.
- The result of `routine check` on the gaming PC for the current profile, which compares click spots to the stored screenshots.
- Whether the smelt confirmation popup always appears. The profile's step 9 click lands on empty background when it does not, so its postcondition must tolerate both variants.

## 7. Risks and non-goals

- A false "failed" stops a run that was fine. That is the conservative direction and matches today's stop behavior.
- A false "success" would be worse, so success requires the rewards screen and the next-match evidence both.
- No retry, no re-run of the routine, and no change to the click sequence is proposed here.
