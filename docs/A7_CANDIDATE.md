# A7 candidate: Chrono Rush card recognition with the nine-phase evaluation (on top of A6)

**A7 is an unpublished, EXPERIMENTAL test build. It is not A6 (the designated v1.5 internal candidate), not RC3, not S2, not a release. It has not run on the real game: its single runtime change, `scripts/chrono_detector.py`, is verified offline only (register sections 0.77 to 0.81). Installing A7 authorizes nothing; every live stage needs the owner's separate approval.** Every experimental setting ships OFF, including `WAVE_CHRONO`.

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| A6 | `f02aa0854aab0d53508576e8149aa2d9b16ab173` | id `15805576582` | designated v1.5 internal candidate, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted v1.4 baseline, unchanged |
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | id `15413531109` | accepted v1.3 baseline, unchanged |

## What differs from A6

Only `scripts/chrono_detector.py` (plus tests and documents). The Chrono reference bundle `chrono_templates.npz` is byte-identical to A6's (SHA-256 `d635bcad7d2c79f7e8a408a890e5b88fab49414c2be329ca913ed51a9d8a4bd4`), and the thresholds (heading 0.80, claim message 0.70) are unchanged. The build fails if anything else differs.

**Why:** in a 90-minute session the detector never recognised a claimable card: the live heading score was 0.789 against 0.80. The score depends on the sub-pixel phase of the 1.5x downscale (period 3 px at 1920x1080), and only 4 or 5 of the 9 phases pass. When the first evaluation is not `available` and the frame is exactly 1920x1080, A7 evaluates the same rules at the other eight phases and returns the best verdict.

## Offline evidence (not live)

72 of 72 real-pixel fixtures; the frozen A6 golden results hold; 0 of 12,555 non-card frames accepted; 21 of 21 claimable recorded cards latched; progress-only cards never. The full test suite passes.

## Limits that remain

Two observed card layouts only; one resolution phase structure (1.5x); other events, defeat cards and unseen layouts are uncovered; the second SPACE press still removes the card (about 3.3 s of visibility in bot runs); performance figures are offline; no live run of the changed code. The threshold mutation coverage limitation is documented in section 0.80.

## Use

Install into a NEW folder beside A6. Live acceptance (Phase D) is a separate approval; `A7_CHRONO_TEST.md` in this package is the evidence procedure.
