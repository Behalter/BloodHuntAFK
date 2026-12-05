# Chrono card detection: Phase B candidate comparison (offline, 2026-12-04)

Developer's report for PM review, owner-approved. Phase B of `docs/research/chrono_detector_margin_proposal_DRAFT.md`: **offline analysis on stored frames only.** No runtime, threshold, reference, setting, test, build or candidate change; the frozen A6 (f02aa08) and every accepted baseline are unchanged; Phases C and D are not started and need their own approval. The scoring scripts and outputs are private (`chrono_2026-12-04_phase_b`), not part of the product. The SPACE observation-window question and the event-awareness model are kept out of this comparison, as directed.

## 1. Method and corpus
- **Fixtures (Phase A, 19 real crops):** 8 claimable, 2 progress-only, 9 negative, each at the nine sub-pixel phases (0 to 2 px at 1920 in each axis): 72 claimable, 18 progress-only and 81 negative cases. These are **synthetic translations of stored frames** of two **independently observed layouts**: A (session 1, card at x=768 of 1280) and B (session 2, x=627), the latter also as the bot's own live grab (3 snapshots).
- **Recordings:** the four private recordings sampled every 0.5 s: 12,714 frames, of which 159 show a card (21 claimable appearances and 2 progress-only ones) and 12,555 do not.
- **Scorers** evaluate the unchanged detector's templates and thresholds unless stated. A fast crop-and-resize path reproduces the detector's heading and class on every fixture (0 differences in 19).
- Not evaluated: native-resolution (non-resampled) references and any new reference recording; these replace references and are outside this comparison.

## 2. Candidates
- **K0, current.** Heading at least 0.80, message at least 0.70, one phase (what A6 does).
- **K1, heading threshold only** (0.70 to 0.78). The smallest change.
- **K1m, two thresholds:** heading 0.74 and message 0.64.
- **K2, phase-tolerant evaluation.** Evaluate the unchanged classifier on the frame at the nine sub-pixel phases of the 1.5x downscale (shift the 1920x1080 frame by 0 to 2 px each way before resizing) and accept a card if any phase classifies it `available`. Thresholds and references unchanged.
- **K3, continuous matching** (the value channel against the template mask, no brightness threshold).
- **K5, a heading reference re-derived from a live frame** (one from the live session 2 grab, one from the session 1 recording), at the current threshold.

## 3. Results
| | Claimable fixture-phases recognized (72) | Claimable cards latched on recordings (21) | Non-card frames accepted (12,555 + 81) | Progress-only accepted (2 cards + 18 phases) | Margins |
|---|---|---|---|---|---|
| K0 current | 32 | 21 (but the live grab failed 0 of 18; the recordings overstate) | 0 | 0 | heading 0.741 to 0.972 against 0.80 |
| K1 heading 0.70 to 0.74 | 58 (the message falls below 0.70 in 14 of 72) | 21 | 0 | 0 | heading 0.74 floor; message unchanged |
| K1m 0.74 / 0.64 | 72 | 21 | 0 | 0 | heading margin 0.001 over the weakest phase (0.741), message 0.005 over 0.645 |
| **K2 phase-tolerant** | **72** | **21** | **0** | **0** | **best-phase heading 0.938 to 0.972; message at that phase 0.838 or more; non-card heading at most 0.496 (K0 0.485)** |
| K3 continuous | not usable | not usable | non-card scores up to 0.842 against a card minimum 0.809: no separation | n/a | none |
| K5 derived reference | 0.729 to 1.0 over phases: still phase dependent | n/a | 0 | n/a | no better than K0 at other phases (0.729 to 0.74 minimum) |

Details that matter:
1. **The claim message is phase dependent too** (new): over the nine phases the unchanged message score runs 0.645 to 0.972 and falls below 0.70 in 14 of 72 cases. A change to the heading alone (K1, or a heading phase search at a fixed phase) therefore cannot reach full recall; it stops at 58 of 72.
2. **K2 solves both at once** because it evaluates the whole classifier (heading, anchored message) at each phase. All 72 claimable fixture-phases are recognized, including the live-grab fixtures that score 0.789 today; the claim message at the best phase is at least 0.838.
3. **Specificity of K2 on the recordings:** 0 of 12,555 non-card frames and 0 of the 81 negative fixture-phases classify `available`; the two progress-only cards (message about 0.08) never latch; the highest non-card heading at any phase is 0.496, about 0.30 below the threshold. Per-card latch outcome on the recordings: 21 of 21 claimable cards latch, with 6 `available` samples per card against 4 minimum for K0; the card frames K2 does not call `available` are the fade-in sample at the card's appearance (message 0.53 to 0.61) and the progress-only frames.
4. **Cost:** K2 takes about 24 ms per eligible sample on the development machine, against about 3.4 ms for the current classification; it is evaluated only on the eligible results/progression samples (about 13 per match, every 0.5 s).
5. **K3 is rejected:** continuous matching lets some non-card frames (mostly the frame just before the card fades in) score above the weakest card. **K5 is rejected:** re-deriving the reference does not remove the phase dependence and would be a reference replacement.

## 4. Distinction of the evidence
- **Synthetic perturbation coverage:** the nine phases are translations of stored frames, an exhaustive model of integer positions at 1920x1080 but not of other renders. K2 recognizing 72 of 72 is partly by construction (the fixtures sweep the phases that K2 searches); the independent content of the result is the two layouts, the live grab, the 12,555 non-card frames and the progress-only cards.
- **Independently observed layouts:** two (A and B). Layout A was never captured live (its frames come from the recording, and the bot's session 1 live claims are the only live evidence); layout B was captured live in three snapshots of one card appearance.

## 5. Limitations
- The phase set is specific to the 1.5x normalization of 1920x1080; other resolutions have other phase structures and are not evaluated, nor are fractional-pixel renderings, other events' cards, defeat cards or unseen layouts. The recordings are one account and one build.
- K2 raises the number of chances for a false peak ninefold; the observed non-card maximum moved from 0.485 to 0.496, but the corpus does not cover unseen screens.
- The live evidence for the claim-message phase effect is three snapshots; the sampling cadence and the second SPACE's interplay with a late latch are not part of this comparison.
- The thresholds themselves (0.80 and 0.70) are retained under K2; they are not shown to be optimal, only sufficient on this evidence.
- K1m reaches full fixture recall only at margins of 0.001 and 0.005, so it would not be robust to the next small rendering difference.

## 6. Recommended disposition
**Recommend K2 for a Phase C proposal**, subject to the PM's approval of the selection and the owner's approval of any build: it is the only candidate that meets the proposed recall criterion (all nine phases of both layouts) with the thresholds and references unchanged, its specificity margin is large, and it leaves the latch, the flow, the SPACE logic and the Rune controller untouched. Phase C would be one narrowly scoped change to the Chrono detector's classification (a nine-phase evaluation for 1920x1080 frames, current behaviour for other sizes), conversion of the Phase A target test from an expected failure to a passing one, an unmodified golden equivalence for every non-Chrono path, and an internal candidate (A7) built beside A6, with A6 preserved. K1m is the fallback only if K2 is rejected, and would need a separate margin discussion; K3 and K5 are not recommended. **Nothing in this document authorizes Phase C, a build, a merge, a tag or a publication.**
