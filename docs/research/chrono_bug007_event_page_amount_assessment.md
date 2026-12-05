# BUG-007: event-page claim-amount misclassification (offline assessment, 2026-12-04)

Offline, read-only, narrowly scoped. **No runtime, threshold or reference change; no A8; no hosted CI.** Evidence classes: LIVE (bot's own frame), RECORDED/CAPTURED (owner screenshots), OFFLINE (unchanged detector on those frames), SOURCE, INFERRED. A7 recognition is **not** classified as failed or live-accepted by this session.

## 1. Defect statement

On the Chrono Rush event page, an unclaimed amount whose first digit is 8 (observed: **x800**) is read by the event-page classifier as zero. With a bright CLAIM button the page then classifies as `uncertain`, which the claim stage never accepts, so the flow waits for the 30 s stage timeout and stops itself: `STOPPED: Chrono Rush timeout in claim` (Phase D match 1, session `wave_session_20261204_234038_115`, 23:44:39 to 23:45:09).

## 2. Evidence supporting the reported cause

- **LIVE, session rows:** `chrono available` at 229.2 s (heading 0.938, message 0.928, 2 of 4 evaluated frames available), `leave_summary` and `open_chrono` attempts logged, no `claim_tokens` attempt, then the stage timeout. Recognition, latch and navigation worked; collection did not start.
- **LIVE, bot's stop frame** (`chrono_stop.png`, 1920x1080, the bot's own grab): page shows x800 and an enabled CLAIM button.
- **OFFLINE, unchanged detector on that frame:** `event_title` 0.991, `claim_label` 0.978, **`zero` 0.826** (threshold 0.80), `claim_bright` 0.929 (needs above 0.60 for a candidate). Code (`ChronoDetector.classify`): `zero` true with `bright >= .10` falls to `uncertain`; `claim_candidate` requires `not zero`.
- **SOURCE:** `ChronoFlow` claim stage is eligible only on `event == 'claim_candidate'`; anything else resets the streak; the 30 s stage limit aborts. The flow is identical in RC3, A6 and A7.
- **Mechanism, visual:** the `zero` template is the glyphs "x0" in a yellow mask at a fixed spot. In "x800" the "x8" occupies that spot; the 8 and 0 silhouettes are nearly the same in the mask, so the match is 0.826.
- **Real-frame scan** (152 16:9 frames across private evidence and screenshots; 13 event pages; unchanged detector):

| Amount | Frames | `zero` score | Event verdict |
|---|---|---|---|
| x1300, x100, (one more, `161415`) | 3 | 0.425 to 0.443 | claim_candidate (correct) |
| **x800** | **4** (stop frame, owner baseline screenshot, two earlier diagnostic frames) | **0.814 to 0.830** | **uncertain (wrong)** |
| x0 | 3 (with and without popup) | 0.964 to 0.995 | empty with popup; `uncertain` without (see 5) |

The four x800 frames were all misclassified: the defect reproduces on every real x800 page, and A6/RC3 would behave the same (identical code).

## 3. Why it was not seen before

Not a regression of A7. Earlier successful claims were of amounts with first digit 1 (x100, x1300) and the pre-RC2 archive amounts are not recorded here. The x800 baseline was an unclaimed carry-over from session 2; leaving it unclaimed (an owner decision I recommended) made it the first x8 page the claim stage saw.

## 4. Regression coverage gaps

- No test classifies a **real event-page frame**; flow tests use synthetic observations with `event="claim_candidate"` set by hand, so the amount classifier is untested on real pixels.
- No test relates the `zero` threshold to real non-zero amounts; the gap between x0 (about 0.96 or higher) and x800 (about 0.83) is thin on the low side of the 0.80 threshold.
- The Phase A fixture set holds cards only; no event-page crops exist in `tests/fixtures/chrono_real/`.

## 5. Outstanding uncertainties (not shown)

- **Other amounts.** Only first digits 1 and 8 are observed. Leading 0, 6 or 9 (similar glyph shapes) are unmeasured; amounts above x1300 and the in-between values are unseen. 3 real x0 frames and 4 x800 frames are a small base.
- **Idle x0 page.** An idle x0 page with a dimmed CLAIM text (`Screenshot 171958`) classifies `uncertain` (`claim_bright` 0.938, the button background stays yellow). Session 1's continuation passed through the leave stage, so real post-claim frames must differ; not reconciled here.
- **Cause class.** The mechanism is shown on the real frame; whether further event-page states are fragile is not.
- The recording has not been reviewed for the 30 s stall (the stop frame and session rows suffice for the cause).
- Possible correction options (not proposed here, no implementation): a stricter `zero` threshold (the observed gap suggests a value between 0.83 and 0.96; the data are too few to fix one), or reading the amount digits instead of an "x0" template. Either is gameplay-specific, needs your approval, and would be a new candidate (A8) with its own real-pixel fixtures.

## 6. Status

BUG-007 registered (open). Phase D stopped; match 1 recorded as a Chrono-caused collection failure (event-page classifier), distinct from BUG-001 (card recognition). The 800 tokens stay unclaimed. Evidence preserved privately in `chrono_2026-12-04_phaseD_run1` and `chrono_2026-12-04_phaseD_before`. A6 and A7 are unchanged.
