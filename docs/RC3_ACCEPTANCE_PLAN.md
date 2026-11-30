# RC3 gaming-PC acceptance plan (draft, 2026-11-30)

Draft for PM review. RC3 does not exist yet. Only the owner can run these checks on the gaming PC. Each result must be recorded with its environment label (see AGENTS.md): development-machine test, GitHub Actions run, or gaming-PC acceptance. Tests elsewhere never close an issue.

## A. Detector trace (BUG-002 diagnostics)

The trace is observation only. Acceptance must check both that it works and that it changed nothing.

1. **Produced when it should be.** In a session with a Kingpin encounter, `detector_trace.csv` appears beside `samples.csv` and `actions.csv` in the private session folder, with a row tagged `unknown_run` or `stun_detected`. A session with no trigger creates no file.
2. **Bounded.** The file stays under about 600 KB and 2,000 rows. No images are written anywhere by the trace.
3. **No behavior change.** The session's decisions match what the same frames would have produced without it: no new aborts, no new `STOPPED`/`ABORTED` reasons, and action acknowledgements behave as in RC2 for the same situation. (The mocked equivalence test proves this offline; this step checks it live.)
4. **Complete runtime overhead, not only file writing.** The trace has three costs: the extra F-icon colour classification run on every recorded frame, the row build and ring append, and CSV writing while a capture window is open. Development-machine measurements put the complete idle cost at roughly 40 to 320 microseconds per frame (0.2 to 0.8 percent of the recognition work, under 0.07 percent of the 0.5 s tick) across quiet and loaded runs. The gaming-PC check is cadence, which `samples.csv` already records: compare the interval between consecutive `seconds` values with the RC2 sessions (median 0.500 s, maximum 0.504 s in both). Acceptance: median interval 0.500 s, no interval above 0.6 s, and no `observation gap` abort.
5. **Read-only.** The F-icon classification reads the frame and writes nothing; this is proven offline by tests and needs no live check beyond item 3.
6. **Return the file privately** so the missing scores (route flags, F-icon coverages, pre-mask Rune probe, stun scores) can distinguish hypotheses H1 to H4.

## B. BUG-002 (Kingpin)

Not expected to be fixed by RC3's diagnostics. Acceptance is evidence capture: at least one Kingpin session with the trace file returned. A recovery change needs that evidence first and a separate PM approval.

## C. BUG-003 (pause/resume)

No behavior change is proposed yet. The synthetic matrix (tests/test_pause_resume_matrix.py) records today's behavior. Live checks, only if a change is later approved: pause and resume with no pending action; pause and resume with a pending action across a phase change; F10 stop while paused; focus loss while paused. F10 stop and unpaused focus-loss protection must not regress.

## D. BUG-004 (smelting)

Phase 2 observation is in the build: a guarded storage routine writes `storage_trace.csv` beside the other private session files. Acceptance:
1. Produced when a storage routine runs; absent otherwise. At most a few rows per routine, numbers only.
2. No behavior change: the routine's steps, clicks and waits look as in RC2. Two known, small timing effects are part of the check and must stay small: the baseline thumbnail adds about 1 ms before the first click, and the final START step is looked at after its click, so `sequence_done` arrives about 25 ms later than it otherwise would (capture about 16.5 ms, classification about 7 ms, thumbnail about 1.2 ms on the development machine). Accept up to about 0.1 s; anything larger, or any change to the click timing of the earlier steps, is a defect. The summary row's `first_suspect_no_effect` names the first step that should have changed the screen but barely did, if any.
3. Return the file privately. It narrows where a failure happened; it does not verify the smelt. The rewards-screen crop and the other items in docs/research/bug004_postcondition_design.md section 6 are still needed.
No gating, retries or changed smelting actions are included.

## E. BUG-001 (Chrono Rush)

Live windows Fridays through Sundays; the next is 2026-12-04 to 2026-12-06. Preserve the existing correction. Record per-match claim availability against collection, including layouts with adjacent event cards.

## F. Always

Settings persist across reopen; F8, F9 and F10 work as in RC2; no private recordings, raw logs or identifiers are committed.
