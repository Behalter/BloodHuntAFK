# Chrono card detection: Phase A findings (offline regression characterization, 2026-12-04)

Developer's report for PM review. Phase A of `docs/research/chrono_detector_margin_proposal_DRAFT.md`: **offline, non-actuating, test-only.** No runtime, threshold, reference, setting, build or candidate change; A6 (f02aa08) and every accepted baseline are unchanged (`git status` shows only new test and fixture files; `scripts/`, `bloodhunt/` and `profiles/` are untouched). Phases B, C and D keep their own approval gates and are not started.

## 1. What was added
- `tests/test_chrono_real_card_fixtures.py`: 15 tests. `tests/fixtures/chrono_real/`: 19 small PNG crops, a manifest and a README with the privacy review.
- The suite now runs 1,633 tests: OK, 1 skipped, 2 expected failures (the long-standing one and the new target test below), 27.8 s.
- Method: a crop of a real 1920x1080 frame is pasted on a black canvas at its original place and shifted by 0 to 2 px in each direction (the nine sub-pixel phases against the 1.5x downscale). For the card fixtures the crop reproduces the full frame's heading and message scores (tested). Negative crops cover less of the search window, so their scores can only be lower (tested).

## 2. Existing coverage against the newly demonstrated failure
| | Existing detector tests (12) | New real-pixel tests (15) |
|---|---|---|
| Card | the shipped template's own mask painted on a blank 1280x720 frame | real crops of live grabs and recordings, 1920x1080 |
| Score of a clean card | 1.00 at every offset (phase-blind; a test now proves it) | 0.748 to 0.972 depending on phase; live card 0.789 |
| Degradation | random pixel drop up to 5 percent accepted | sub-pixel phase, the live grab, the recording |
| Would it catch the session 2 failure | no: it passes today | yes: `current_*` tests pin the 0.789 rejection; the target test fails |
The 12 existing tests remain correct for what they test (the logic and tolerances of an ideal card). The failure lies in the gap between that ideal card and a real rendering, which the old suite could not express.

## 3. Findings (all OFFLINE on the unchanged detector)
1. **The session 2 failure is reproduced as a test.** The three live-grab fixtures score 0.789 (absent); the recorded frames of the same card score 0.812 to 0.82 (available or, with a message of 0.697, not_confirmed).
2. **Nine-phase pass rate.** Heading at or above 0.80 in 4 of 9 phases for 7 of 8 claimable fixtures and 5 of 9 for the session 1 one; the range is 0.741 to 0.972 (min 0.741 to 0.753, max 0.938 to 0.972). Live and recorded frames of the same layout pass at different phases (live at phases 1 and 2 of the first row, recorded at 0 and 2), so the live grab is not just the recording shifted.
3. **Session 1's layout is marginal even on recorded frames.** One claimable frame (session 1 match 2) scores 0.798 and is `absent`; the live bot did claim that card (0.804 live), so the pass in session 1 was by margin and phase, not a safe region.
4. **Message margin.** Live message scores 0.765, 0.765, 0.706; a recorded claimable frame 0.697 (not_confirmed).
5. **Progress-only cards** (message about 0.08) are never `available` at any phase (passes today; a guard for any future change).
6. **Negatives.** Nine non-card fixtures (progression, MVP, results after the card, final summary, lobby, event page; both layouts) are `absent` at all nine phases; heading at most 0.20 (0.569 on the full corpus).
7. **Latch replay.** `RewardLatch` on the recorded class sequences: latch at sample 2, 3 or 4 as in section 0.76; a dip before the latch postpones it (`AnAAAA` latches at 4), and a late dip or a card that leaves can lose it (`.AnAnA`, `An` never latch).
8. **Target test.** `test_target_every_claimable_card_is_recognized_at_all_nine_phases` is an `expectedFailure`: it states the needed recognition and fails today. When a correction is approved and it passes, it reports as an unexpected success and the decorator is removed on purpose.
9. **Mutation check (in memory, nothing saved).** Lowering the heading threshold to 0.74 flips two `current_*` tests and the target stays an expected failure (some phases score 0.737 to 0.752): the tests detect a threshold change and do not pass on a partial one.

## 4. Privacy review of the crops
Reviewed by the developer on a contact sheet (kept privately): the crops show only the Chrono card column (event logo, progress count such as `637 / 2000`, the reward text), MVP and lobby art, and event text. No UID, account name, friend or chat text appears. A crop showing a `Lv.` level was dropped. The README records the review and the rule "never add a full frame". The owner viewed the sheet and confirmed the crops before commit.

## 5. Limits
- Two layouts, one account, one resolution, one display mode, one build: the corpus does not show behaviour on unseen layouts, other events or future events, and the shift experiments model translations of stored frames, not other renders.
- The live fixtures are three snapshots of one appearance of one card; the recorded ones are encoder output.
- The `current_*` tests pin today's behaviour, including the defect; they must be updated on purpose by a future approved change.
- Not covered here: defeat cards, other reward types, other resolutions, the two broader questions below.

## 6. Two separate engineering considerations (owner, retained; not part of this scope)
- **Is the post-match observation window before SPACE sufficient?** Facts only: in the bot runs SPACE fires about 1.0 s and 4.5 s into the window and the card is visible about 3.3 s (it appears after the first SPACE), while in manual play the card stays about 8 s until SPACE. A card that is first recognized late can be dismissed by the second SPACE; this is the register's correction C1 and the latch timing already characterized offline. It needs its own review.
- **Should Chrono Rush event availability influence post-match behaviour?** The unwired event-state model (`scripts/chrono_event_state.py`, `docs/research/chrono_event_state_design.md`, register item D8) exists. It needs its own review.
Neither is a cause of the 22 misses (the gate was open and the card was on screen; the heading score decided), and neither is introduced into any correction scope here.

## 7. Request
The PM: review these findings and the 15 tests; decide on Phase B. The owner has confirmed the crops.
