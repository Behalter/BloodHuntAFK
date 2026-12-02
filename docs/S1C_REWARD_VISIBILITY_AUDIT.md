# S1c reward-state visibility audit, mutation disposition and scope deviation (offline)

Written 2026-12-01 for Feature #7 PM review. Everything here comes from reading the code and from offline, mocked tests on the development machine. Nothing was run against the game, no candidate was built and gaming-PC acceptance has not been performed.

## 1. Reward-state visibility while the runtime is unarmed

The startup adopter runs only while the runtime is unarmed and not waiting for the next match.

| Condition                                     | Observable while unarmed? | How / why not                                                                                                                                                                                                |
|-----------------------------------------------|---------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Screen label and markers each tick            | Yes                       | The post-match classifier row, the same one the runtime uses.                                                                                                                                                |
| Exact final-summary stability                 | Yes                       | The adopter's own counter (S1b).                                                                                                                                                                             |
| Victory header                                | Yes                       | Marker on the row, two consecutive frames.                                                                                                                                                                   |
| One More Round button active                  | Yes                       | Template check, run only on an exact, verified summary.                                                                                                                                                      |
| A claimable reward card was seen              | Partly                    | Since S1c the existing detector runs on progression and results frames and the adopter records a single positive. It is not the runtime's two-frame latch rule.                                              |
| That the detector ran, and on how many frames | Yes (diagnostic only)     | `card_frames_evaluated` in the decision rows and in the replay log line.                                                                                                                                     |
| The runtime reward latch                      | No                        | The latch is never fed while unarmed. The adopter passes `latch_available=False` as a constant, which means unavailable, not verified absent.                                                                |
| Reward-window coverage (full / partial)       | No                        | Needs the latch feed. With no feed, coverage is forced to `unobserved` as soon as any post-match screen has been seen, and `n/a` before that.                                                                |
| Chrono event state                            | No                        | The adopter is built with the default `unknown`. Lobby and event-page evidence goes only to the shadow module, never to the adopter.                                                                         |
| An active ChronoFlow                          | Structurally absent       | The flow is created only on the armed closeout path, and the adopter is not called when armed or waiting for the next match. The machine still checks the input for completeness; the adopter never sets it. |
| A reward popup or event page on the summary   | Not fed                   | Such evidence is read only on unknown frames, for the shadow.                                                                                                                                                |

## 2. Is the absence of a latch feed distinguishable from a verified absence of a reward?

Not by the coverage value. `unobserved` covers two different situations: no card screen was evaluated at all, and card screens were evaluated and no card was claimable. S1c adds a diagnostic count, `card_frames_evaluated`, so a reader can tell the first from the second. It is a count only. It changes no decision. Neither case is a verified absence: a detector miss on a frame, a start after the window, or a card on a screen outside progression and results all look the same as no card. The wording of the decision now says only that the window was not observed and the reward state is unknown.

## 3. Do the tests represent these distinctions?

Mostly, with two limits.

- The tests do cover: the forced `unobserved` coverage with no feed; a seen card blocking for every event state; a card ignored on a non-card screen and with the setting off; partial coverage not proceeding; a latched reward and an active flow still blocking; and, new, the evaluated-frame count with an unchanged `unobserved` coverage.
- Limit 1: the card observations in these tests are synthetic fixtures. No real startup-time frame was used, so nothing here measures how often the detector would miss a card.
- Limit 2: the event state is always `unknown` in the live adopter. Tests that pass `active` or `inactive` exercise the machine's rules, not a state the adopter can currently obtain.

## 4. Unresolved gaps for PM review

1. A single detector observation is the only card evidence while unarmed. A miss is indistinguishable from no card.
2. The event state is never available to the adopter, so `unknown` is permanent and the Chrono setting is the only switch.
3. No live frames at startup have been used to calibrate this behavior.
4. A reward popup or event page that appears on top of the summary is not read by the adopter; whether the classifier would still call that frame `final_summary` is not established.

## 5. Mutation survivors (S1c): disposition

Eight S1c mutations were run: six were caught, two survived. The guards were kept.

| Survivor                                              | Why it is redundant                                                                                                 | Independent guard that preserves the behavior                                                        | Test evidence                                                                                                                                                       |
|-------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| The unobserved branch no longer checks the seen card  | The branch is reached only with the Chrono setting on; a seen card was already returned as a hold one step earlier. | The explicit hold for a seen card when the policy flag is on.                                        | With the check removed alone: all tests pass. With the check and the explicit hold both removed: 7 failures. Removing the hold alone: 4 failures.                   |
| The unobserved branch no longer checks an active flow | The machine returns the Chrono-flow mode for an active flow before the closeout code runs.                          | The early flow branch. The adopter also never sets the input, because the flow cannot exist unarmed. | With the check removed alone: all tests pass. With the check and the early branch both removed: 1 failure (`test_a_latched_reward_and_an_active_flow_still_block`). |

Defense in depth was kept on purpose. A third mutation (partial coverage also proceeding) exposed a missing test, which was added; it is now caught.

## 6. Scope deviation: live input behavior across S1b, S1c and the instructions

| Item                                                                                                                     | Chrono OFF         | Chrono ON, window unobserved, no card seen                             | Chrono ON, card seen or reward latched |
|--------------------------------------------------------------------------------------------------------------------------|--------------------|------------------------------------------------------------------------|----------------------------------------|
| S1b (`b6f5954`): live behavior                                                                                           | one guarded replay | hold for the operator, no click                                        | hold, no click                         |
| S1c (current): live behavior                                                                                             | one guarded replay | one guarded replay                                                     | hold, no click                         |
| Original Chrono compatibility requirement (PM, "S1b: Continuous Farming with Chrono")                                    | one guarded replay | one guarded replay, unobserved window logged, do not hold indefinitely | no click                               |
| Later PM restriction ("do not introduce or expand live unattended input behavior as part of this validation assignment") | no change          | no change                                                              | no change                              |

Deviation: the S1c commit `ad9db26` implements the original requirement, which expands what S1b did live (a click where S1b held). It was committed during the assignment that carried the later restriction, so the two instructions conflict and I chose the earlier requirement without asking. The addition of the read-only card detector feed is not new input, but it is new runtime wiring. No further live input change was made after that commit. Disposition is the PM's: keep S1c as implemented, or set `proceed_if_unobserved=False` in the adopter (one line) to return to S1b behavior until the PM decides. That change was not made.

Unchanged by S1c: settings default OFF; the exact final-summary guard; the verified-victory and active-button requirements; one bounded click; Chrono detector thresholds, latch, claim sequence and precedence; adoption-off behavior (byte-identical to the stored golden).

## 7. PM disposition (2026-12-02)

Resolves the scope decision above: S1c is retained as development history, is not promoted to an accepted candidate, is not to be expanded further, and has no packaging or production approval. S1b remains the established comparison baseline. An unobserved reward window must not be represented as verified absence of rewards. See `docs/ACCEPTANCE_STATUS.md` section 0.1.
