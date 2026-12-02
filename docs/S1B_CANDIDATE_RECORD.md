# S1b supervised candidate: build record

**S1b is a supervised-test candidate (Feature #7, first guarded startup transition with the exact final-summary guard). It is not RC3, not S1 and not a release.** *(Update 2026-12-01: the original sentence said it "has not been installed anywhere". The PM has since confirmed that it was installed on the gaming PC with the owner; see the owner-evidence section below.)* Written 2026-12-01 from GitHub API data and the CI runs. The zip carries `S1b_README.md`, `S1b_SUPERVISED_TEST.md` and `S1b_MANIFEST.txt` (see `docs/S1B_CANDIDATE.md`).


> **Scope note (added after a later PM assignment).** The build recorded here is the *stability-only* S1b interim: it fixes the final-summary guard but still never adopts when `WAVE_CHRONO` is on. A later assignment ('S1b: Continuous Farming with Chrono Enabled') also requires one guarded replay with Chrono ON. That needs a further change and a new, separately identified candidate; artifact 15499800058 does not contain it and must not be used to test it.
## Owner evidence on the gaming PC (PM-confirmed, not reproduced by the developer)

The PM confirmed that the following was completed with the owner. These are recorded as PM-confirmed owner evidence, not as tests the developer ran.

| Item                                | Record                                                                                                  |
|-------------------------------------|---------------------------------------------------------------------------------------------------------|
| Installation                        | Installed separately at `C:\!Games\BloodHuntAFK-S1b`.                                                 |
| Manifest                            | Source and workflow identifiers matched the expected candidate.                                         |
| File integrity                      | All seven SHA-256 file checks passed.                                                                   |
| Elevated frozen console `wave-check`| Completed with exit code 0. Individual PASS lines were not captured.                                    |
| Shipped settings                    | Inspected (the result is not recorded beyond that).                                                     |
| Live exact-final-summary correction | **Outstanding.** Not yet recorded as run against the defect.                                            |

An unexercised condition is not a pass: the correction itself has no gaming-PC result yet. CI run 46667793867 passed 17 of 17 steps (PM-verified). S1b contains every runtime change on the branch at `5cd2980` (P0, the D1/D2 Chrono summary, the startup shadow, the lobby detector change, the startup adopter and the offline Arcana modules), not only the stability correction. See `docs/ACCEPTANCE_STATUS.md`.

## The defect it corrects

S1 session `wave_session_20261201_085519_078` (private archive, not in this repository): first `final_summary` sample 3.532 s, startup click 3.990 s. The intended guard is three consecutive final-summary samples over at least 1.0 s; the classifier's stability is shared by the whole post-match family, so earlier progression and results samples satisfied it. I did not have the raw archive on the development machine: the regression uses the two reported times and a reconstructed half-second cadence for the samples before them. A replay of the exact archive timestamps is possible if the archive is placed where I can read it.

## Identity

| Item                      | Value |
|---------------------------|-------|
| Correction commit         | `5cd2980482cb076134716962bf128d960dd81041` (`scripts/startup_adopter.py` plus tests and golden) |
| **S1b source commit**     | **`b6f5954bc47b661c549818c0be67f4a72fdbf4be`**, on branch `candidate/s1b` (also on `feature/wave-aware-rune`) |
| Relation                  | `5cd2980` plus **only** the S1b workflow, `docs/S1B_CANDIDATE.md` and the checklist edit: no runtime, script or test file differs (`git diff --stat 5cd2980 b6f5954` lists those three files) |
| Workflow                  | `S1b supervised candidate`, run **46667793867**, event `push` to `candidate/s1b`, every step success |
| **S1b elevated candidate**| artifact **`BloodHuntAFK-v1.3-S1b-b6f5954-admin`**, id **15499800058**, 62,767,365 bytes, digest `sha256:63077797e90ed25706933d8de40db11b4cc1a56d3cfd68445e575307ecc3dba7`, retained until 2026-12-31 |
| S1b non-elevated validation build | `BloodHuntAFK-v1.3-S1b-b6f5954-validation-no-admin`, id 15498720686, digest `sha256:f3d694851f79d75df3f4148557fc6a81e0cc446d469002441042d066ff0e6397`, retained until 2026-12-15 |
| Validation run on the same commit | run 46667760035 (`Wave-aware Windows validation`), success. The run for the correction commit itself (46667587099) was cancelled by the newer push; the validation run on `b6f5954` covers identical code |

## What ran and passed

Identify the source (RC3 an ancestor), install, compile, all offline regressions (938 tests pass on the same tree on the development machine) and the source `wave-check`, the non-elevated build, the frozen checks (templates, settings migration, experimental flags on, startup modules inside the frozen archive, bundle hashes), the elevated build, **the shipped `settings.py` defaults all seven experimental or authorization settings to False**, repackaging with the documents and manifest, the archive-contents check and both uploads.

## Not verified by me

I could not download or open the artifacts (that needs authentication), so I have not read `S1b_MANIFEST.txt`. A local frozen run is blocked by endpoint protection on the development machine (not bypassed); the frozen checks ran on the clean CI runner. The "not run against the game" statement was true when this record was written; the later PM-confirmed install and `wave-check` are in the owner-evidence section above, and the live final-summary correction has still not been run.

## Separate builds, all unchanged

| Build | Source | Artifact (digest) |
|-------|--------|-------------------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated 15413531109 (`sha256:7ad0eaad50a69ffef757d63d7061e27b685f19bb9c2f6e290bc002becfc1a737`), expires 2026-12-14; non-elevated 15412374619 (`sha256:47c351e6f0c74be406b399a0b1bf8728e6651b6d9ef9b9a3aea568aef20ac88d`), expires 2026-12-07 |
| S1 (has the defect) | `cb3c624ea90be65322cf82ef963803f99f0b6f89` | 15448514149 (`sha256:10bf6af8e0bbb3a19abe0d0dcf23bca251f49d07b1062883707b15160b34e00d`), branch `candidate/s1` still at `cb3c624` |
| S1b | `b6f5954bc47b661c549818c0be67f4a72fdbf4be` | 15499800058 (digest above) |

The digests of RC3 and S1 were re-read through the API after the S1b build and are identical to the values recorded earlier.

## Install, rollback, checklist

Side by side in a new folder, roll back by deleting it, all feature settings off by default: `docs/S1B_CANDIDATE.md` and `docs/STARTUP_ADOPT_SUPERVISED_TEST.md` (they ship in the zip). Test 2 of the checklist is aimed at this defect: start while progression or results is showing, and confirm the click comes at least one second after the first `final_summary` sample.

## To remove the candidate

Delete the branch `candidate/s1b` and the S1b artifacts; nothing else refers to them.
