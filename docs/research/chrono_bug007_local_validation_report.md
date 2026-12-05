# BUG-007 correction: local validation report (2026-12-05)

**Local engineering work, owner-approved (threshold 0.88; fixtures committed locally).** No A8 build, no push, no hosted CI, no live run. A7, A6 and every earlier baseline are unchanged. Hosted CI: **intentionally deferred** (not run, not passed) until the next acceptance-candidate milestone is approved.

## 1. The change

`scripts/chrono_detector.py`, event block only: `zero = fixed('zero') >= .80` becomes `>= .88` (plus a comment). Title and label gates (0.80), the bright tests (0.10, 0.60), the reward test, the card path (heading 0.80, message 0.70, nine phases), the flow, the settings, the bundle and `bloodhunt/` are untouched (`git diff --stat`: 1 file, 2 insertions, 1 deletion).

## 2. Reconciliation of the x800 datasets

| Dataset | What it was | x800 frames |
|---|---|---|
| Historical scan (assessment, 152 16:9 frames) | the unchanged detector on every event page found | **4 distinct frames** (6 files: two are copies in a second folder): the Phase D stop frame, a live `snap`, a recording frame, an owner screenshot |
| Phase-sweep measurement (proposal) | my selection of two files for a quick nine-phase sweep | 2 (the stop frame and the `snap`, which are the same screen: identical scores 0.787 to 0.826). The recording frame and the owner screenshot were left out of that quick pass; the screenshot is also 1919x1079, not a native grab |
| Fixture sweep (this report) | all four distinct x800 frames at nine phases | **4** |

Fixture sweep, `zero` score over nine phases: x800 **0.78 to 0.83** (4 fixtures), x1300 0.41 to 0.45, x100 0.38 to 0.43, true x0 **0.93 to 0.995** (popup fixture 0.933 to 0.995, idle fixture 0.939 to 0.987). Gap 0.83 to 0.93 unchanged from the proposal; the independent x800 evidence is three screens (the stop frame and the snap are one screen), one of them a tool-resized screenshot.

## 3. Results, behavioural versus source pin

**BEHAVIOURAL (detector and flow on real pixels), 16 new tests in `tests/test_chrono_event_page_fixtures.py` plus the full suite:**
- no non-zero amount reaches 0.88 at any of 9 phases (x800 x4, x1300, x100); both true-x0 fixtures reach it at every phase;
- every claimable page is `claim_candidate` at the live phase (0,0), and never `uncertain` or `empty` at any phase where the gate is open;
- the x0 pages are never `claim_candidate` at any phase; the popup page is `empty`;
- **through the flow:** the claim stage, given the x800 fixtures, issues `claim_tokens` on the second observation (the match 1 stall, reproduced offline and closed);
- **golden against the unmodified detector:** scores identical; the only verdict changes are x800 fixtures at phases where the old score was in [0.80, 0.88), `uncertain` to `claim_candidate`; x1300, x100 and x0 identical at all nine phases;
- **152-frame historical scan, old versus new detector:** 6 differences, exactly the 4 distinct x800 frames (6 files), all `uncertain` to `claim_candidate`; the other 9 event-page files and the 134 non-event files are identical (event, card, lobby, popup).

**SOURCE PIN (reads the source):** the constant `fixed('zero') >= .88` appears once and `.80` does not; the title/label, bright, reward and BUG-001 card thresholds are pinned unchanged.

**Mutation of the threshold (in-memory, restored after):** 0.80 fails 5 tests (4 behavioural, 1 pin); 0.95 fails 4 (3 behavioural, 1 pin); **0.86 fails only the source pin.** So behaviour tests guard the observed classes but cannot see a constant moved inside the 0.83 to 0.93 gap; the source pin does. Same limitation as the Phase C thresholds.

**BUG-001 coverage preserved:** the Phase A/C card fixture, golden, latch-replay and source-pin tests are unchanged and pass. Whole local suite: **1656 tests OK** (1640 before plus 16; 1 skipped, 1 expected failure, both long-standing), run once for this change.

## 4. Outstanding limitations (retained)

- **Idle x0 uncertainty.** An idle x0 page (dimmed CLAIM text, bright button background) still classifies `uncertain`; pinned as a characterization test, not a requirement; not changed or explained.
- **Limited amount coverage.** Only first digits 1 and 8 (and zero) are observed; leading 0, 6, 9 are unmeasured. 0.88 is calibrated on four x800 frames (three screens), x1300, x100 and two x0 frames.
- **New observation (not corrected):** the event-page gate itself is phase sensitive. `claim_label` falls below 0.80 at 3 of 9 phases (0.75 to 0.78), so those phases classify `absent`; the live grab and the recordings sit at the best phase (0.98), which is why match 1 reached the page. Left as is (protective gate retained, no scope creep); it matters only if a layout or resolution lands on another phase.
- **Direction of risk:** a too-high threshold could read a true x0 as non-zero (not observed, margin about 0.05 to the lowest true-zero phase score 0.933); a too-low one stalls a claimable page (the observed failure, protective).
- Offline only: no live run of the corrected code; Phase D must be repeated on an A8 candidate (separate approvals: build, install, run). The 800 stay unclaimed and are the live regression case.
