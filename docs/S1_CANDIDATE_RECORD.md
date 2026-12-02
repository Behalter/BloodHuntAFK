# S1 supervised candidate: build record

**S1 is a supervised-test candidate (Feature #7, the first guarded startup transition). It is not RC3 and not a release.** *(Update 2026-12-01: the original sentence here said it "has not been installed anywhere". That was true when this record was written; the owner has since installed S1 and run session `wave_session_20261201_085519_078` on it. See the status note below.)* Written 2026-12-01 from GitHub API data and the CI run; it is not inside the zip (the zip carries `S1_README.md`, `S1_SUPERVISED_TEST.md` and `S1_MANIFEST.txt`, see `docs/S1_CANDIDATE.md`).

> **Status note (2026-12-01, synchronization).** S1 is installed and was run once by the owner on the gaming PC (session `wave_session_20261201_085519_078`; the installation location is not recorded). The positive path worked (one startup replay and acknowledgement, Thor confirmation and arming, one fully managed match, 18 of 18 Rune actions acknowledged, a normal replay, an operator stop). The session found the final-summary stability defect that S1b corrects: first `final_summary` sample 3.532 s, click 3.990 s. No integrity or `wave-check` record for the S1 install is kept. S1 is not accepted and is superseded by S1b. CI run 46569393584 passed 17 of 17 steps (PM-verified).
>
> **What S1 contains.** S1 is **not** RC3 plus startup only. It carries every runtime change on the branch at `fb366c6`: the P0 acknowledgement diagnostics, the BUG-001 D1/D2 observation summary, the startup shadow, the lobby detector change, the startup adopter (off by default) and the offline Arcana modules. The "no runtime, script or test file differs" statement below compares S1 with `fb366c6`, not with RC3. Comparison with RC3: `docs/ACCEPTANCE_STATUS.md`, section 4.

## Identity

| Item                      | Value |
|---------------------------|-------|
| Source commit             | `cb3c624ea90be65322cf82ef963803f99f0b6f89` on branch `candidate/s1` (the same commit is on `feature/wave-aware-rune`) |
| Relation to the verified source | `fb366c6` plus **only** the S1 workflow, `docs/S1_CANDIDATE.md` and an edit to `docs/STARTUP_ADOPT_SUPERVISED_TEST.md`: no runtime, script or test file differs (`git diff --stat fb366c6 cb3c624` lists those three files) |
| Workflow                  | `S1 supervised candidate`, run **46569393584** (run number 1), event `push` to `candidate/s1` |
| **S1 elevated candidate** | artifact **`BloodHuntAFK-v1.3-S1-cb3c624-admin`**, id **15448514149**, 62,765,538 bytes, digest `sha256:10bf6af8e0bbb3a19abe0d0dcf23bca251f49d07b1062883707b15160b34e00d`, retained until 2026-12-31 |
| S1 non-elevated validation build | artifact `BloodHuntAFK-v1.3-S1-cb3c624-validation-no-admin`, id 15448369272, digest `sha256:de9a1c9f3f6ca89a96fe20489f576b64015c1ef9f46475359a3fed17eb3df1dc`, retained until 2026-12-15 |

The artifact name carries the source commit. **Other artifacts of this branch named `...rc3...` (for example `BloodHuntAFK-v1.3-rc3-admin` from every push) are ordinary development builds, not the frozen RC3.** Only artifact 15413531109 is the frozen elevated RC3.

## What ran and passed (run 46569393584, every step "success")

Identify the source (and the frozen RC3 commit is an ancestor and intact), install, compile, **all offline regressions** and the source `wave-check`, the non-elevated build, the **frozen checks** (the frozen console migrates a legacy settings file and finds all 19, 12 and 3 recognition templates; it accepts a settings file with `WAVE_STARTUP_ADOPT = True` and `WAVE_STARTUP_SHADOW = True` and leaves them unchanged; the lazily imported startup modules are inside the frozen archive; the recognition bundles match the source hashes), the elevated build, **the shipped `settings.py` defaults all seven experimental or authorization settings to False**, repackaging with the documents and `S1_MANIFEST.txt`, the archive-contents check, and both uploads.

The same source tree passes **802 offline tests** on the development machine (CI reported the regression step as passing; I could not read its log without authentication).

## Not verified by me

I could not download either artifact (that needs authentication), so **I have not opened the zip or read `S1_MANIFEST.txt`**; its contents are established only by the CI steps above. A local frozen run was blocked by Windows endpoint protection on the development machine (it refused to launch or even read a freshly built unsigned exe), which I did not try to bypass; the frozen checks ran on the clean CI runner instead. S1 has never been run against the game.

## Install, rollback, settings, checklist

Install side by side in a new folder, roll back by deleting it, all feature settings off by default, and the supervised test checklist: see `docs/S1_CANDIDATE.md` and `docs/STARTUP_ADOPT_SUPERVISED_TEST.md` (both ship in the zip as `S1_README.md` and `S1_SUPERVISED_TEST.md`).

## Frozen RC3 baseline (observed through the API on 2026-12-01, not modified by S1)

| Item                          | Value |
|-------------------------------|-------|
| Source                        | `51965f6210669ac6542154217924364586991533`, an ancestor of the S1 commit |
| Elevated artifact             | id 15413531109, `BloodHuntAFK-v1.3-rc3-admin`, 62,669,711 bytes, digest `sha256:7ad0eaad50a69ffef757d63d7061e27b685f19bb9c2f6e290bc002becfc1a737`, created 2026-11-30 19:16, **expires 2026-12-14 19:16** |
| Non-elevated validation build | id 15412374619, digest `sha256:47c351e6f0c74be406b399a0b1bf8728e6651b6d9ef9b9a3aea568aef20ac88d`, **expires 2026-12-07 19:15** |

The S1 workflow does not touch RC3's workflow or artifacts. The non-elevated RC3 artifact expires on 2026-12-07 (per the earlier PM decision it is not rebuilt solely for that); the elevated one used for acceptance lasts until 2026-12-14.

## To remove the candidate

Delete the branch `candidate/s1` and the S1 artifacts; nothing else refers to them.
