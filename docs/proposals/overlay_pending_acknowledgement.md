# RC3 finding A: pending cancel aborted by the blessing-shop overlay

Status: **P0 (diagnostics only) approved by PM and implemented after the RC3 freeze; P1 is not implemented and an overlay still aborts while an acknowledgement is unresolved.** The frozen RC3 candidate (source `51965f6`, artifact ids in PROJECT_STATE) does NOT contain P0. Real-session results are in docs/research/rc3_session_findings.md; section 1 below describes the situation before those sessions were available.

Evidence labels: **source** (code read), **dev-test** (mocked runtime on the development machine), **reported** (the timeline in the PM handoff), **unavailable** (private RC3 session folders, which have not reached the development machine; nothing below was reproduced from them).

## 1. What was and was not verified

- **Not verified:** Findings A, B and C themselves. I searched Downloads, Desktop, Documents and the scratch area for `wave_session_20261130_145355_622` and `wave_session_20261130_145814_239` and found neither. Items 1 and 3 of the assignment (independent reproduction from the CSVs) are therefore **blocked on the files**.
- **Verified from source:** the exact acknowledgement rule, and that it predicts the reported timeline to the second (section 2).
- **Verified by test:** the rule's behavior on a scripted timeline that mirrors the report (section 4). That is a characterization of the rule, not a reproduction of the session.

## 2. The rule involved (source)

`bloodhunt/wave_runtime.py`, the `if pending is not None:` block in the main loop (about lines 926 to 957). A tap sets `pending = (intent, phase, before, expected, deadline, streak)`; for a cancel that is `("cancel", "preparation", "active", {"cooldown", "ready"}, now + 3 s, 0)`. On each later frame, in this order:

1. **Abort** (`"ABORTED: acknowledgement timeout or phase/overlay change."`) if the deadline has passed, **or the frame's screen is `blessing_shop`**, or the HUD is valid in a different phase.
2. Otherwise count the observation: an expected Rune state adds to the streak; the starting state resets it; a different valid state aborts as "contradictory".
3. Acknowledge when the streak reaches **two** consecutive expected observations.

The overlay test is in step 1, so it runs **before** the frame is counted. `scripts/lifecycle_timeline.combine` labels any frame whose post-match classifier reports the shop as `blessing_shop` (with an unknown, preparation or combat phase) and hides the Rune reading for it, so while the overlay is up the Rune state is unobservable.

Applied to the reported timeline: tap at 119.390 s (deadline 122.390 s); Rune still active until about 120.1 s (streak 0); cooldown at 120.621 s (streak 1, one observation short); overlay at 121.122 s, step 1 fires, run aborts; the `unacknowledged` row is logged at termination (121.183 s). Every reported time is consistent with the rule, and the 3 s deadline had not expired.

## 3. Are the existing diagnostics sufficient?

| Question                                                         | Answer from the existing files |
|------------------------------------------------------------------|--------------------------------|
| What did the bot observe, frame by frame, before the abort?      | Yes, from `samples.csv` (label, Rune, reason every 0.5 s) |
| Which of the three conditions caused the abort?                  | **No from `actions.csv` alone.** Overlay, timeout and phase change all end with the identical text, and the `unacknowledged` row repeats it (dev-test, `test_three_unrelated_causes_end_with_the_identical_message`). It can only be inferred by reading `samples.csv` beside it |
| How far along the acknowledgement was (the streak)?              | Not recorded; only inferable from `samples.csv` |
| Did the cancel actually land?                                    | **Not established.** The rule reads observed Rune state only, so a cooldown pair is accepted whatever caused it (dev-test). One cooldown frame is consistent with a landed cancel and also with the Rune simply running out |
| What happened while the overlay was up?                          | Not observable: the Rune reading is hidden, and `detector_trace.csv` does not trigger (overlay frames are labelled `blessing_shop`, not unknown) |

So a valid cancellation cannot be told from an ambiguous transition with certainty, but **one existing datum can narrow it**: the time between the activation's acknowledgement and the cooldown observation. The Rune lasts `F_DURATION` (60 s in the shipped settings), so a cooldown well inside that interval cannot be a natural expiry. In the two RC2 sessions every cancel was sent 32 to 48 s after its activation and was acknowledged about 1.8 s after the tap (which includes the two-observation delay); in the reported timeline the first cooldown frame came 1.23 s after the tap. This needs `actions.csv` from the session to check; it is **not** claimed here.

## 4. Characterization tests (committed, no behavior change)

`tests/test_pending_overlay_characterization.py` (10 tests, mocked runtime, all passing):

- the reported timeline (tap, active, one cooldown, overlay) aborts one observation short, never acknowledges, and never repeats the tap;
- ready counts like cooldown for a cancel;
- an overlay before any expected observation aborts;
- an overlay cannot be waited out: later cooldown frames are never counted;
- two consecutive expected observations before the overlay acknowledge, and the overlay is then not an abort;
- an overlay with nothing pending does not stop the run;
- a cooldown pair is acknowledged whatever caused it (the semantics gap);
- a non-expected observation resets the streak;
- overlay, timeout and phase change end with identical text (the diagnostic gap);
- a cooldown during an activation is a distinct "contradictory" abort.

## 5. Options

| Option | Change | Behavior | Verdict |
|--------|--------|----------|---------|
| **P0 diagnostics only** | Give each abort cause its own reason text, and add the pending intent, streak, age and last observation to the `unacknowledged` row. Optionally log the first overlay frame while a tap is pending | None. Only strings and log fields change | **Recommended**; needs PM review because it touches the runtime and the strings |
| P1 suspend instead of abort | While the overlay is up, freeze the streak; when it closes require two fresh expected observations in the same phase before the deadline (extended by the overlay time up to a cap), else abort | Changes a protective stop into a conditional continue | **Not recommended now.** The state under the overlay is unobservable, so a cooldown seen before it proves nothing about the cancel; the case has one occurrence; a wrong continue costs more than an aborted session |
| P2 do nothing | Keep the abort | None | Safe; leaves the diagnostic gap |

Do not treat cooldown alone as proof of cancellation, and do not turn this into an acknowledged tap: P1, if it were ever approved, would still need a fresh post-overlay confirmation.

## 6. Proposed tests for P0 (to be added with it)

- Each cause yields a distinct reason: overlay, timeout, phase change, contradictory.
- The `unacknowledged` row records intent, streak (0 to 1), pending age and the last observed screen and Rune.
- Overlay with a pending tap and a streak of 1 reports "overlay during pending acknowledgement (streak 1 of 2)" and still aborts.
- Behavioral equivalence: with the new text, every existing scenario's presses, clicks, counters and stop/continue decisions are identical (only strings differ).
- A tap that was acknowledged before the overlay logs no overlay-abort row.

## 7. Remaining risks

- **Resolved:** the owner confirmed opening the Arcana Store by hand, and the CSVs show it never appeared in 805 s of session 2, so the overlay is operator-triggered, not routine game behavior. The abort therefore fires only when the operator opens a shop menu while an acknowledgement is unresolved, which is the protective behavior intended. P1 remains unapproved and nothing further is proposed for it.
- Nothing here is verified against the real session data.

## 8. Needed from the owner

The two session folders (private, copied to the development machine, for example into `C:\Users\PeterSchutz\Downloads\`), and whether the shop was opened by hand or appeared on its own at 121.1 s.
