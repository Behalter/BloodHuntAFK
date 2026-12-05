# A8 candidate: Chrono Rush event-page claim-amount correction (BUG-007, on top of A7)

**A8 is an unpublished, EXPERIMENTAL test build. It is not A7, not A6 (the designated v1.5 internal candidate), not RC3, not S2, not a release. Its single runtime change, in `scripts/chrono_detector.py`, is verified offline only (register sections 0.83 and 0.84) and has not run on the real game. Installing A8 authorizes nothing; every live stage needs the owner's separate approval.** Every experimental setting ships OFF, including `WAVE_CHRONO`.

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| A7 | `8e1cdf98553c3b8cebbcd1588d6937f296a5b7bb` | id `15913056113` | Chrono card recognition (nine phases); Phase D match 1 stopped at BUG-007; unchanged |
| A6 | `f02aa0854aab0d53508576e8149aa2d9b16ab173` | id `15805576582` | designated v1.5 internal candidate, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted v1.4 baseline, unchanged |
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | id `15413531109` | accepted v1.3 baseline, unchanged |

## What differs from A7

Only `scripts/chrono_detector.py` (plus tests and documents): the event-page test for a zero claim amount now needs a score of 0.88 instead of 0.80. The Chrono reference bundle is byte-identical to A6's and A7's (SHA-256 `d635bcad7d2c79f7e8a408a890e5b88fab49414c2be329ca913ed51a9d8a4bd4`). The card detection (BUG-001 correction, nine phases), the claim flow, the settings and `bloodhunt/` are unchanged. The build fails if anything else differs.

**Why:** in the first live A7 match the card was recognised and the event page opened, but the page showing x800 unclaimed was read as zero (the "x0" glyph test scored 0.826 on the "x8"), so the claim stage timed out and the bot stopped. Over nine sub-pixel phases, x800 scores 0.78 to 0.83 and a true x0 scores 0.93 or more.

## Offline evidence (not live)

8 real event-page fixtures; no non-zero amount reaches 0.88 at any phase, true zero always does; the claim stage accepts the x800 page through the flow; the verdicts of the unmodified detector are unchanged except the x800 misreads; the 152-frame historical scan changes only the four x800 frames. The full local suite passes.

## Limits that remain

Amounts other than first digits 1 and 8 (and zero) are unmeasured; an idle x0 page still reads `uncertain` (unchanged, unresolved); the event-page `claim_label` gate falls below its threshold at 3 of 9 sub-pixel phases (the live phase is the best one; deferred, not changed); the second SPACE still removes a card; no live run of the changed code.

## Use

Install into a NEW folder beside A7 and A6. A repeat of Phase D (with the 800 still unclaimed, the live regression case) is a separate approval; `A8_CHRONO_TEST.md` is the evidence procedure.
