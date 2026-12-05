# Chrono card detection margin: next engineering proposal (DRAFT, 2026-12-04)

Written by the developer, who owns this proposal; **a draft for the PM and the owner. It authorizes and changes nothing**: no runtime modification, build, merge, tag or publication. A6 (f02aa08), S2, RC3 and every accepted baseline stay unchanged. Evidence base: register sections 0.70 to 0.76 and `docs/research/chrono_session2_offline_assessment.md`.

## 1. Problem to solve
The unchanged detector rejects a real, claimable card whose live heading score is 0.789 against a 0.80 threshold, and the score depends on the card's sub-pixel position (4 to 5 of 9 phases pass). Recall in session 2 was 0 of 18 verified cards. The aim is a detector whose recognition of a real claimable card does not depend on that phase, without claiming progress-only cards or other screens.

## 2. Proposed phases (each needs its own explicit approval; none is started)

**Phase A: offline evidence, no runtime or build change.** Add test-only artifacts: (1) real-pixel fixtures cropped from the private frames (the heading and message regions only, no UID; the owner confirms before anything is committed); (2) a nine-phase sweep as the figure of merit (the minimum heading and message score over the phases, per layout); (3) negative fixtures from non-card frames of the same screens, including the Battlepass exchange card, the lobby and the summary; (4) a replay of the recorded score sequences through `RewardLatch` for the latch qualification above. The tests would run on the current detector and are expected to fail the phase sweep, which documents the defect. Deliverable: the tests and a report. Needs: the owner's approval to commit the fixtures; the PM's approval of the acceptance criteria below.

**Phase B: candidate evaluation, offline only.** Evaluate, on the Phase A corpus, a small number of candidate changes and pick at most one on evidence. Candidates, none selected: (i) a phase-tolerant heading match (match on a lightly smoothed mask or take the best score over a one-pixel neighbourhood), keeping 0.80; (ii) a lower heading threshold with the reference unchanged, justified by the margin between the weakest card phase and the highest negative; (iii) a reference re-derived from live-grab frames, which changes a recognition reference and so needs the PM's explicit approval; (iv) combinations. The developer's initial lean, before the data decide, is (i), because it removes the dependence on phase instead of moving the line; (ii) is the smallest change but spends separation margin without fixing the cause. The message threshold stays at 0.70 unless Phase A shows a case against it (transient dips of 0.683 to 0.699 were seen; the latch qualification applies).

**Phase C: implementation and candidate build.** Only after the PM approves a Phase B selection and the owner approves the build: one narrowly scoped change to the Chrono detector, with the golden equivalence tests for every other path unchanged, a new internal candidate (A7) built beside A6, A6 preserved. No merge, tag or publication.

**Phase D: one live validation session of the candidate**, run as in `CHRONO_EVIDENCE_PROCEDURE.md` section 8 with the recording, against the acceptance criteria below. Needs the owner's explicit approval.

## 3. Acceptance criteria (proposed for PM approval)
1. **Recall (offline):** on every card fixture, at all nine phases in both layouts, the candidate classifies `available` (the current detector fails 4 to 5 of 9).
2. **Specificity (offline):** every negative fixture and every non-card frame of the four recordings classifies `absent` or `not_confirmed`, with the highest non-card score reported and a stated margin to the threshold.
3. **Progress-only:** the progress-only cards of session 1 (matches 3 and 4) are never `available`.
4. **Behaviour unchanged elsewhere:** latch, flow, SPACE timing, eligibility and every non-Chrono golden test pass unmodified; the Rune controller untouched.
5. **Live (Phase D):** every claimable card on the recording is recognized and claimed (recall counted from the recording, never from recognitions), with the balance chain reconciled, and the heading scores of recognized cards logged.

## 4. Limitations to carry into any decision
- Four recordings, one account and resolution, two layouts: the data cannot show behaviour on unseen layouts, other events or future game versions; the phase sweep models translations of a stored frame, not all possible layouts.
- A threshold or matching change reduces the separation from non-card frames, which the existing corpus (highest negative 0.569) cannot show to be safe elsewhere; defeat cards and other events remain untested.
- Phase D proves recognition on one session; recall over long operation stays outstanding.
- The second SPACE (about 4.5 s into the window) removes the card; its interplay with a late latch is separate (the register's correction C1) and is not part of this proposal.
- The detector references were calibrated on recordings of 2026-11-28; this proposal does not alter them unless candidate (iii) is chosen and approved.

## 5. Decisions needed
The PM: approve or amend the phases and the acceptance criteria. The owner: whether Phase A may start (a test-only change, the fixture crops committed), and the later phases separately. Nothing here is requested to be done now.
