# Chrono card recognition: offline engineering assessment (2026-12-04)

Prepared by the developer for PM review after the live diagnostic phase (register sections 0.70 to 0.74). **An assessment only: no runtime, threshold, reference, test, build or candidate change is made or proposed for approval here.** All frames and recordings are private and stay outside Git; only aggregate numbers are recorded. Evidence classes: LIVE (the bot's own grab or its logs), RECORDED (the owner's screen recording), OFFLINE (replay or arithmetic on stored frames), SOURCE (code reading), INFERRED.

## 1. What is established and what is not

**Established (LIVE, OFFLINE).** The unchanged A6 detector scores the Chrono card heading 0.789 on the bot's own screen grab, at the card's post-spending position (x=627, y=119 at 1280 wide), in all 22 session 2 match cycles (logs) and on all six manual snapshots (section 0.74). The heading threshold is 0.80, so the detector reports `absent`. The same frames recorded by the owner's screen recorder score 0.812 to 0.816. The gate was open (6 to 7 eligible samples per match overlapped the card). This is the immediate failure mechanism.

**Not established.** Why the live frame scores 0.789 (the sub-pixel phase of the card against the reference, the recording's smoothing and the 211 px layout move are consistent with the data but the move itself was not reproduced); how the score behaves at other card positions in the game; whether a future layout change will pass or fail.

**Observation recorded (PM request).** The claim-message score is a second narrow margin. Live message scores on the six snapshots ran 0.706 to 0.767 against a 0.70 threshold. Across all recorded claimable-card frames in four recordings (about 290 with the heading found) the message fell below 0.70 in three: 0.683 (a count-up transition, session 1 match 2), 0.693 and 0.699 (session 2 matches 4 and 14). Real progress-only cards scored 0.074 to 0.079 (two cards, five frames, session 1 matches 3 and 4). A single dip does not matter alone, because the latch needs two consecutive claimable samples, but the margin is thin on the claimable side and wide on the progress-only side.

## 2. Reproducibility

- **Deterministic detector.** The detector is template matching over a fixed mask; the same frame gives the same score. The live value 0.789 repeated to three decimals in 22 of 22 cycles across 100 minutes and on six independent snapshots; it does not look like noise.
- **Reproducible offline from private frames.** The scripts in the private evidence folders reproduce every figure: `chrono_2026-12-04_session2_review/analysis` (scan, replay, 3 px phase scans), `..._live_path_diagnostic/analysis` (registration, template scores) and `..._part2/analysis` (live against recorded masks, phase grid, negative scan). They use only the unchanged detector and the A6 reference file.
- **Phase grid (new).** Shifting a frame over the nine sub-pixel phases (0 to 2 px at 1920 in each axis) gives heading scores: live snapshot min 0.748, max 0.938, **4 of 9 phases at or above 0.80**; recorded frame min 0.752, max 0.954, 4 of 9; session 1 frame at its old position min 0.741, max 0.972, 5 of 9. So with this template and threshold, roughly half of the possible card phases would fail even with a card in perfect view. Session 1 sat at a passing phase (live 0.804; 0.801 to 0.808 on the recording scan), a margin of 0.001 to 0.008; session 2 at a failing one.
- **Not reproduced.** The card at other layout positions; any other account, resolution, display mode or game build; the live grab under a different window state.

## 3. Evidence limitations

1. Two accounts of layout only: card at x=768 (session 1) and x=627 (session 2). Nothing in between or beyond; no event other than Chrono Rush.
2. 1920x1080, borderless, one monitor (Part 1 and 2 only: the long sessions' display mode was not logged), Nightmare 1, Thor, solo.
3. The recording of session 2 ends at about 4,826 s; matches 19 to 22 have a card by inference only. The owner's 800 unclaimed tokens reconcile only if match 23 counted (section 0.71).
4. The live grab was observed through `snap` (the same `Screen.grab`), not inside a bot run; the six snapshots were taken manually after a SPACE press, not by the runtime's sampling.
5. The phase experiments shift stored frames by whole pixels with wrap-around; they model a translation of the card, not a different layout or a different render of the game. They show sensitivity, not the game's behaviour.
6. No defeat card, no second claimable-card type, no card with a different reward icon or count of items; no fade-in or count-up frame was captured live.
7. The recording's encoder, bit rate and colour handling are unknown beyond what the frames show.
8. Both references were calibrated on recordings of 2026-11-28; the claim of "recording favours the template" is an inference from the scores.

## 4. Regression coverage

**What exists (SOURCE).** `tests/test_chrono_card_detection.py` (12 tests), `tests/test_chrono_latch_timing.py` (15), `tests/test_chrono_diagnostics.py`, `tests/test_chrono_flow.py`, `tests/test_chrono_settings.py`, `tests/test_chrono_event_state.py`, the startup matrix and `tests/golden_chrono_equivalence.json`. The detector tests paint the shipped templates' own masks onto a blank 1280x720 frame at the reference positions, optionally with a share of pixels dropped, and pin the thresholds (heading 0.80, message 0.70) by source text. The latch, flow and eligibility tests cover the state machine.

**What it does not cover, and why this failure passed every test.**
- The synthetic frame is the template itself, so the heading scores 1.00 at the reference position and degrades only by random pixel drop. The test `heading_survives_light_degradation` accepts up to 5 percent drop; it models neither the 1.5x downscale of a real 1080p frame nor its sub-pixel phase.
- No test uses real pixels (they would carry the owner's screen), none uses a card at a position other than the reference or a controlled offset, and none sweeps the phases. The 211 px move and the 3 px phase structure are outside the suite.
- Nothing tests the live grab against recorded frames, or the message score near its threshold on real renderings.
- The 12 detector tests pass today, and they should: they test the logic, not the margin of the real card. A margin regression of this size would go unnoticed by the suite.

**Gap, for the PM to decide on (not a request to change anything).** If a correction is ever authorized, acceptance data for it would be: a phase sweep of real cropped heading and message regions (the crops contain no UID and are small), fixtures from the six live snapshots and the session 1 frames, negative fixtures from non-card frames of the same screens, and the nine-phase minimum as the figure of merit, with the latch behaviour unchanged. None of it is built.

## 5. False-positive risks (observed, offline)

Data: the heading and message scores of the unchanged detector over four recordings sampled four times a second (about 25,400 frames: session 2, session 1, the Part 1 and Part 2 recordings).
- **Heading, non-card frames.** The highest score on any frame with no card is **0.569** (session 2; 0.475, 0.431 and 0.363 in the other three recordings); only one frame in session 2 scored 0.5 or more. The lowest steady-state heading on a real card is 0.748 in any phase and 0.789 live. The lowest fade-in frame was 0.70. There is therefore a wide separation between card and non-card frames in these recordings (about 0.18 between the highest non-card frame and the lowest steady card, about 0.13 counting the lowest fade-in frame), and the 0.80 threshold sits well inside the card distribution at several phases, not near the negatives.
- **Message, progress-only cards.** Two real progress-only cards (five frames) scored 0.074 to 0.079; claimable cards scored 0.683 to 0.77. The separation is about 0.6 against a threshold of 0.70, so the message check is not near the progress-only population in these data; its weakness is on the claimable side (transient dips, above).
- **Other screens.** The Battlepass `CAN EXCHANGE` card, the lobby, the hero select, the MVP and the final summary all scored below 0.58 on the heading. The latch also requires an eligible screen and the victory header, and two consecutive claimable samples.
- **Not covered by the data.** A different event's card or logo; a defeat screen with a card; a card from another event shown at the same location; a changed UI theme; a different resolution. The heading template reads the event title, so the risk from other events is considered low but is untested. A false claim would press the claim sequence (open the Chrono page, claim, leave) and then start the next match, so a false positive is bounded by that sequence and the `ChronoFlow` verification; it would not smelt or buy.
- **Direction of any future correction.** The numbers above describe separation only. A change that lowered a threshold or relaxed a reference would move toward the negatives (the heading by up to about 0.13 to 0.18 and the message by 0.6 before a negative is touched in these data) but the recordings do not cover the cases in the previous point. No value is proposed.

## 6. Status

Nothing changed: A6 (f02aa08), S2, RC3 and every earlier candidate are as accepted; no threshold, reference, test or setting was altered. The 800 unclaimed tokens are untouched. Private evidence preserved. This assessment closes the diagnostic phase at the PM's direction; any correction, test addition or event-time check is a decision for the PM and the owner.
