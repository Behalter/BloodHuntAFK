# A7 candidate build proposal (DRAFT, 2026-12-04)

Written by the developer, who owns it; **a draft for the owner's explicit approval and the PM's review. It authorizes and changes nothing**: no build, installation, live run, merge, tag or publication. A6 (f02aa08, branch `candidate/a6`, its workflow and its artifact 15805576582) and every accepted baseline stay exactly as they are. Basis: register sections 0.70 to 0.81 and `docs/research/chrono_phase_c_offline_results.md`.

## 1. What A7 would be
A6 plus one change: the nine-phase card evaluation in `scripts/chrono_detector.py` (section 0.80). Same references, thresholds, settings and defaults; every experimental setting ships `False`. A7 is an internal test candidate for Chrono Rush recognition, not a release; A6 remains the designated v1.5 internal candidate until the PM and the owner decide otherwise.

## 2. Build mechanism (copied from A6, with A7-specific checks)
- A new `.github/workflows/a7-candidate.yml` (A6's file untouched), triggered only by a push to a new branch `candidate/a7` or a manual run, built on `windows-latest`. The branch is created from the current feature-branch head (after CI is green). Nothing is pushed to `main`; no tag, no release, no draft release.
- **Source identity checks:** A6's source `f02aa0854aab0d53508576e8149aa2d9b16ab173` and every earlier candidate source in the A6 list must be ancestors of the A7 commit.
- **Difference gate (the key safeguard):** `git diff --name-only f02aa08 HEAD` may list only `scripts/chrono_detector.py`, `tests/`, `docs/` and `.github/workflows/a7-candidate.yml`; and `git diff --quiet f02aa08 HEAD -- bloodhunt build.ps1 BloodHuntAFK.spec profiles data requirements.txt` must be empty, so the runtime, the build script, the spec, every shipped reference and the data are byte-identical to A6.
- **Offline regressions in the build:** `compileall`, the full unittest suite (1,640 tests today, including the frozen A6 golden and the corrected privacy guard), the source `wave-check`.
- **Frozen-build checks retained from A6** (recognition templates, settings migration, experimental flags accepted, frozen-archive modules, bundle hashes, shipped defaults and the nine A6 correction checks), plus new ones: the shipped `chrono_templates.npz` hashes to `d635bcad7d2c79f7e8a408a890e5b88fab49414c2be329ca913ed51a9d8a4bd4` (the A6 value); the shipped detector has the phase path (`PHASES`, `ChronoDetector._card_at_other_phases`) and the same documented thresholds; the shipped detector classifies a fixture-based card at a failing first phase as `available` (run from the frozen source archive, not from the developer's machine).
- **Artifacts:** a non-elevated validation zip (14 days) and an elevated candidate `BloodHuntAFK-v1.5-A7-<commit>-admin` with an `A7_MANIFEST.txt` (SHA-256 of the files, the A6 hash for comparison, the commits it is based on) and an `A7_README.md` (what changed, how to install side by side, how to roll back). Never published.

## 3. What the owner would do afterwards (separate decisions, not requested now)
1. Install A7 in a **new** folder beside A6 (never over it); roll back by deleting that folder.
2. Run the elevated `wave-check` (the same five checks, exit code 0), as for A6.
3. Phase D: a recorded Chrono session with A7 (`CHRONO_EVIDENCE_PROCEDURE.md` section 8): recall counted from the recording, balance chain reconciled, heading and message scores of recognized cards logged, same layout as session 2. Needs its own approval; defeat cards and other layouts remain unobserved.

## 4. Known limits to carry into the decision
- Offline evidence only for the changed code: no live run; the cost of about 21 ms per post-match sample is an offline measurement; two observed layouts and one resolution phase structure; defeat cards, other events and unseen layouts uncovered.
- **Mutation coverage limit:** behaviour tests do not catch a loosening of the phase path's heading threshold between 0.50 and 0.80 (fixture negatives reach 0.20, the corpus 0.496); the source-text pin and the corpus scan cover it. A7's build keeps that pin as part of the regressions.
- The startup hold with Chrono on may now see cards A6 could not; the second SPACE still removes the card (C1, out of scope).
- A build is not an acceptance: A7 stays unaccepted until a PM-reviewed live session.

## 5. Decisions needed
The owner: approve or decline **building** A7 on GitHub (this consumes Actions minutes on the public repository and produces unpublished artifacts); installation and the live session are separate. The PM: review the difference gate and the checks. Nothing is done until approved.
