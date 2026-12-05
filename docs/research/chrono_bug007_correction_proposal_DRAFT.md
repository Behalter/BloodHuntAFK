# BUG-007 correction proposal (DRAFT for owner and PM review, 2026-12-04)

**Draft. It authorizes nothing: no runtime change, no A8, no hosted CI, no live run, no merge, tag or publication. Needs the owner's explicit approval (gameplay-specific). A6, A7, the 800 unclaimed tokens and BUG-001's existing offline correction stay as they are.** Basis: `docs/research/chrono_bug007_event_page_amount_assessment.md` and one small extra offline measurement below (7 existing frames, no new research).

## 1. Defect in one line

The event-page "zero" test (`fixed('zero') >= .80`, the glyphs "x0" in a yellow mask) accepts "x8" of x800, so a claimable page classifies `uncertain` and the claim stage times out.

## 2. Added measurement: the score depends on sub-pixel phase here too

Same method as the card heading (nine 1/3-pixel shifts of the 1.5x downscale), applied to the `zero` score on existing real 1920x1080 event-page frames:

| Amount (frames) | `zero` score range over 9 phases |
|---|---|
| x800 (2 frames) | **0.787 to 0.826** (so the live misread depends on the phase; some phases already read it correctly) |
| x1300, x100 (1 frame each) | 0.413 to 0.446, 0.392 to 0.425 |
| x0 (1 frame, popup state) | 0.933 to 0.995 |

Gap between the highest wrong-class value (x800 at 0.826) and the lowest true zero (0.933) is about 0.11. The A7 nine-phase change does not touch this path: the event block runs on the first-phase image only.

## 3. Proposed scope (smallest change that closes the observed failure)

**One file, `scripts/chrono_detector.py`, one constant in the event block:** raise the zero threshold from 0.80 to **0.88** (the midpoint of the observed gap, about 0.05 margin to each side). Nothing else: the card path, the bright test, the thresholds of title and label, the flow, the settings, the bundle and `bloodhunt/` stay byte-identical. A8 would differ from A7 by that one line (plus tests and documents).

**Alternatives considered, not recommended now:**
- *Read the amount's digits instead of testing "x0"* (new templates for each digit): addresses every amount, but needs references for all digits and many more real frames; larger change than the evidence justifies.
- *Check both zero and the non-zero state in every phase*: adds cost and does not remove the need for a calibrated threshold.
- *Treat `uncertain` with a bright button as claimable*: weakens a protective gate (an empty page could be clicked); rejected.

## 4. Evidence requirements before a build

1. **Real event-page fixtures** (the gap in the suite): crops of the event page from the existing frames (x800 x2, x1300, x100, x0 with popup, and the idle-x0 `171958` frame), cut to the title, label and amount regions so the UID strip is not included, pasted on a black 1280x720-equivalent canvas as in `tests/fixtures/chrono_real/`. Needs the owner's privacy approval to commit, as in Phase A (the guard allowlist already covers that folder).
2. **Phase sweep test:** every fixture at all nine phases must give the expected event (x800/x1300/x100 `claim_candidate`; x0 with popup `empty`).
3. **Golden:** the 152-frame offline scan before and after must be identical except the four x800 frames (`uncertain` to `claim_candidate`). Non-event frames stay `absent` (the zero test sits inside the title and label gate, so they cannot change).
4. **Source pin** for the threshold (the same approach as Phase C), because behaviour tests do not catch a loosened constant between the observed values.

## 5. Limitations that remain (stated, not solved)

- Amounts other than first digits 1 and 8 are unmeasured (leading 0, 6, 9 may also score high against "x0"). 0.88 is calibrated on three amounts and one true-zero frame; a new amount could fall in the gap or above it.
- Direction of the risk: a too-low threshold stalls a claimable page (the observed failure, protective); a too-high one could read a true x0 as non-zero and click CLAIM on an empty page (not observed; its effect is unverified and likely harmless but not shown). The 0.05 margin is the only protection and rests on one true-zero frame, observed at 9 phases.
- The idle-x0 `uncertain` observation (dimmed CLAIM text, bright button background) is not changed or explained by this proposal.
- Offline only until a live run; no live behaviour of A8 exists.

## 6. Process if approved

Implement and test locally only (targeted tests, one golden, no mutation campaign); documents stay local. **A8 would be an acceptance-candidate milestone**: its one hosted build (same A7 workflow pattern, difference gate against A7) is the single justified hosted run, requested separately with the push. Installation and a repeat Phase D (with the 800 still unclaimed, which is itself the real regression case) are separate owner approvals. The three-way reporting (local validation, hosted CI, deferred CI) applies.

## 7. Owner decisions

1. Approve the scope (threshold 0.88 in the one file) or ask for the digit-reading alternative.
2. Approve committing the cropped event-page fixtures (privacy review as in Phase A).
3. Keep the 800 unclaimed for the repeat run (recommended: it is the live regression case).
