# Chrono card detection: Phase C implementation proposal (DRAFT, 2026-12-04)

**Status update (2026-12-04): the owner approved implementation and offline testing only (no build). Done; see `docs/research/chrono_phase_c_offline_results.md` and register section 0.80. The build and installation sections below remain unapproved.**

Written by the developer, who owns it; **a draft for the owner's explicit approval and the PM's review. It authorizes and changes nothing**: no runtime edit, build, merge, tag or publication. The frozen A6 (f02aa08) and every accepted baseline stay unchanged. Basis: register sections 0.70 to 0.78, `docs/research/chrono_phase_b_candidate_comparison.md`. Out of scope and not combined: the SPACE observation window (correction C1) and the event-awareness model.

## 1. The change (candidate K2, nothing else)
In `scripts/chrono_detector.py`, `ChronoDetector.classify`, the card verdict (`card`, `scores["card"]`, `scores["available"]`) is computed as today at the frame's normal phase. **If that verdict is `available`, the result is returned exactly as A6 returns it.** Otherwise, and only when the frame is exactly 1920x1080 BGR, the same heading and message rules are evaluated at the other eight sub-pixel phases of the 1.5x downscale (the frame shifted 0 to 2 px right and down before it is resized), reusing the same `find`, the same templates and the same thresholds (heading at least 0.80, message at least 0.70, message anchored to the heading found at that phase). The best verdict wins (`available`, then `not_confirmed`, then `absent`, ties by heading score); `scores["card"]` is the best heading seen and `scores["available"]` the message at the winning phase. Everything else in `classify` (the event page, the reward popup, the lobby and solo checks) stays on the normal phase and is byte-for-byte unchanged. Frames of any other size or shape behave exactly as in A6.

What does not change: the thresholds, the references (`profiles/16x9/chrono_templates.npz` stays byte-identical; its hash is checked in the build), `RewardLatch`, `ChronoFlow`, the SPACE logic, eligibility, diagnostics, the startup classifier, the Rune controller, every setting and default. No new setting, no new dependency.

## 2. Files touched
- `scripts/chrono_detector.py`: the one runtime file.
- `tests/test_chrono_real_card_fixtures.py` and a new golden for the A6 reference (see 3); `tests/test_chrono_card_detection.py` untouched.
- Docs: `BOT_NOTES.md` (the detector description), the register and the development log.
- A new `.github/workflows/a7-candidate.yml` and a branch `candidate/a7` (as A1 to A6 were built); A6's workflow, branch and artifact are not touched.

## 3. Regression evidence required before any build
1. **Frozen A6 reference.** Before editing, generate from the unmodified A6 detector a golden of its verdict (`card`, heading, message) for every fixture at all nine phases and commit it (test data only). After the change: wherever A6 said `available`, the new detector's output is identical (same scores); everywhere else the verdict is never worse (an `absent` or `not_confirmed` may become `available`, never the reverse).
2. **Recall.** The Phase A target test (every claimable card at all nine phases) is converted from an expected failure to a passing test: 72 of 72 (the rec_B_3 message dips are covered by the best-phase message, at least 0.838).
3. **Specificity.** All 9 negative and both progress-only fixtures stay `absent` or `not_confirmed` at every phase; the Phase A negative tests pass unmodified. Re-run the Phase B corpus scan with the shipped function: 0 of 12,555 non-card recording frames `available`, the two progress-only cards never latch, 21 of 21 claimable cards latch.
4. **No change elsewhere.** The 12 existing detector tests (1280x720 synthetic frames, not resampled) pass unmodified; all chrono flow, latch, diagnostics, settings, event-state and startup tests and every golden equivalence pass unmodified; the full suite (1,633 tests today) passes; `git diff` against the A6 source shows only `scripts/chrono_detector.py` outside tests, docs and the new workflow.
5. **Cost.** Measured on the eligible path: about 24 ms per sample in the offline harness; the shipped function must stay within the same order and be evaluated only when the normal phase is not `available` (an `available` card costs nothing extra). Measured and reported, not asserted in a test.
6. **Mutation checks** that the new tests fail if the phase loop is removed or its thresholds loosened.

## 4. Build and install plan (each needs the owner's explicit approval)
- Build A7 on GitHub Actions from the dedicated branch `candidate/a7` with the same pre-build regressions, the frozen-source checks (the A6 hash and the reference-file hash), the settings-default check (every experimental setting ships `False`) and an elevated artifact, named with the source commit. Unpublished, no tag, no release, no merge into main.
- The owner installs A7 side by side in a new folder (never over A6) and runs the elevated `wave-check` (the same five checks). Not run by the developer.
- A7 is a test candidate only; A6 stays the designated v1.5 internal candidate until the PM and the owner decide otherwise.

## 5. Phase D (not requested here, separate approval)
A recorded session with A7 on the Chrono procedure of `CHRONO_EVIDENCE_PROCEDURE.md` section 8: recall counted from the recording (every claimable card recognized and claimed), the balance chain reconciled, the heading and message scores of recognized cards logged, the layout unchanged from session 2. Defeat cards and other layouts stay outstanding.

## 6. Risks and limits (carried into the decision)
- **Evidence:** two observed layouts, one account and resolution, a corpus of four recordings, three live snapshots of one appearance of one card. The nine phases are synthetic translations; unseen layouts, other resolutions (the phase set is specific to 1.5x), other events' cards and defeat cards are not covered.
- **Behavioural consequences, to be tested rather than assumed:** the startup logic also reads `observation.card` (a Chrono card on screen at startup holds the bot for the operator), so cards that A6 would not see may now trigger that hold; and a card that is recognized earlier can be followed by the second SPACE, which still removes it (correction C1, out of scope).
- **False peaks:** nine evaluations give a false peak nine chances on screens never seen; the observed non-card maximum moved from 0.485 to 0.496.
- **The live path is only observed through `snap`**; the first live proof is Phase D. Nothing here proves A7 recognizes a live card; the offline evidence shows it would on every stored live and recorded frame.
- **Rollback:** delete the A7 folder and keep running A6; nothing in A6 depends on A7.

## 7. Decisions needed
The owner: approve or decline (a) implementing the change and its tests on the feature branch (offline only, no build) and (b) building the A7 candidate on GitHub; installing and running A7 is a later, separate decision. The PM: review the scope and the acceptance evidence above. Phase D remains separate. Nothing here is done until approved.
