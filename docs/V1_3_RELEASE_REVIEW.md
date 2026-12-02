# Core v1.3 final release review (frozen RC3)

Prepared 2026-12-02 on the MSI gaming PC; documentation only; starting HEAD `ba13d55`. Applies the register (`docs/ACCEPTANCE_STATUS.md` sections 0.7 to 0.11) and the decision sheet (`docs/V1_3_RELEASE_DECISION_SHEET.md`). **This is a review package, not a publication.** Publication needs explicit owner approval. Release notes: `docs/V1_3_RELEASE_NOTES.md`.

## 1. Disposition summary (owner and PM direction, 2026-12-02)

| Item | Disposition |
|---|---|
| BUG-001 | Separate Chrono Rush acceptance milestone |
| BUG-002 | **Documented operational limitation accepted for release consideration (G2 Exit B approved). The defect is not fixed.** |
| BUG-003 | Protective stop retained |
| BUG-004 | Automatic smelting outcome remains unverified |
| BUG-005 | 90-second protective timeout retained |
| BUG-006 | Deferred to Feature #6 |
| Anomaly A-1 | Investigate only on new evidence |
| Features #6, #7; S1c | Outside core v1.3; S1c is development history only |

Historical defect reproduction is no longer a prerequisite; no further investigation is requested.

## 2. Identities and integrity (re-read 2026-12-02)

| Item | Value | Status |
|---|---|---|
| Source | `51965f6210669ac6542154217924364586991533` | Exists in the repository; on branch history |
| CI run | `46493125131`, workflow "Wave-aware Windows validation", head SHA = the source above | completed, success, 14 of 14 steps (re-read through the GitHub API) |
| Elevated artifact | id `15413531109`, name `BloodHuntAFK-v1.3-rc3-admin`, 62,669,711 bytes, `sha256:7ad0eaad50a69ffef757d63d7061e27b685f19bb9c2f6e290bc002becfc1a737` | Not expired; expires 2026-12-14 19:16 UTC; built from the source above |
| Non-elevated validation artifact | id `15412374619`, name `wave-aware-1.3-rc3-validation-no-admin`, 62,668,852 bytes, `sha256:47c351e6f0c74be406b399a0b1bf8728e6651b6d9ef9b9a3aea568aef20ac88d` | Not expired; expires **2026-12-07 19:15 UTC**; validation build, not for release |

**Integrity records available:** the API digests above match the digests recorded in the repository. **Not available:** artifact contents have not been read, no download was made (GitHub requires authentication for artifact downloads) and no digest of a downloaded zip has been compared; the installed RC3 folder's location and file integrity are not recorded. Integrity is therefore "recorded digest matches the API", not "the installed or downloaded bytes were checked".

## 3. Offline checks run for this review (development-class evidence)

- Detached checkout of `51965f6` in a scratch clone (the permanent workspace was untouched): **326 tests passed**, matching the recorded RC3 baseline; source `wave-check` **exit 0** with five PASS lines (ability references 3, wave templates 19, trace imports 34 + 27 columns, boss-phase imports 2 + 2, Chrono templates 12).
- RC3 shipped defaults (`bloodhunt/settings.py`): `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`, `WAVE_CHRONO` and `WAVE_BOSS_PHASE` are all `False`; `RUN_ROUTINES` is `True`.
- These do not replace gaming-PC checks of the frozen executable.

## 4. Minimum remaining non-actuating checks (frozen artifact and configuration)

None starts the game. They need the owner or PM because the development session has no artifact access.

| # | Check | Expected |
|---|---|---|
| N1 | Download the elevated artifact; compute its SHA-256 | Equals the digest in section 2 |
| N2 | Compare the installed RC3 files with the artifact (as done for S1b: manifest source and run identifiers, per-file SHA-256) | Identifiers `51965f6` and run `46493125131`; all files match |
| N3 | Elevated console `wave-check` on the installed RC3; keep the output | Exit 0; five PASS lines as in section 3 (closes A6) |
| N4 | Open `settings.py` in the install | The five defaults in section 3 are `False` |
| N5 | Open the window once with an existing settings file | The "experimental setting added (off)" message, existing values preserved (part of A2) |

## 5. Concrete findings for release consideration

**No concrete technical reason was found that the frozen candidate cannot be considered for release.** The following are release-preparation items, not defects in RC3:

1. **Wave-aware enablement is framed as test-only.** In RC3, enabling `WAVE_AWARE` also requires `WAVE_AUTHORIZED_TEST` ("enable only in an explicitly authorized test environment"; the window labels it "Authorized environment (saved confirmation)"). That wording does not fit a public opt-in feature. Changing it would be a new candidate, which is not approved; the release notes must instead tell users what the gate means. **PM/owner decision.**
2. **The shipped README does not mention wave-aware mode or Chrono Rush** (no occurrence in the RC3 README). The release notes carry the description. Editing the README for the artifact would also be a new candidate.
3. **G1** (a supervised owner session on RC3 with Chrono off, recording the setting-off control and `storage_trace.csv` behavior) remains listed in the decision sheet. It is evidence collection, not a defect. The PM may keep it as a go/no-go item or accept its absence; it is not decided here.

## 6. Blockers versus incomplete historical evidence

| Category | Items |
|---|---|
| **Concrete release blockers** | None found |
| **Pre-publication conditions (not defects)** | N1 to N5; owner approval; publication before 2026-12-14, or a separately approved rebuild (new id and digest); the section 5 decisions |
| **Accepted documented limitations** | BUG-002 (Exit B), BUG-003, BUG-005, BUG-004 (unverified), Chrono not fully accepted |
| **Incomplete historical evidence (not blockers)** | RC3 checklist items with no record (A2); individual `wave-check` lines (A6); the BUG-002 stun recovery never run live; BUG-004 root cause; BUG-005 match 22 outcome; live Chrono-off isolation during an event |

## 7. Verified, unverified and accepted

| Verified | Unverified | Accepted limitation |
|---|---|---|
| Source and CI identity; artifact digests and expiry (API); RC3 source tests and wave-check; shipped defaults; cadence in two owner sessions | Artifact bytes and installed-file integrity; settings-preserved message; setting-off control session; `storage_trace.csv` behavior; live Chrono-off during an event; BUG-004 routine success | BUG-002 boss recognition (default off) and stun recovery not exercised live; BUG-003 and BUG-005 stops; Chrono collection not fully accepted |

## 8. Verification results added 2026-12-02 (MSI gaming PC, non-actuating, read-only)

Local files used: the owner's downloaded RC3 archive in the Downloads folder and the installed RC3 folder under `C:\!Games`. Nothing was modified; the archive was extracted into a scratch folder.

| Check | Result |
|---|---|
| N1 archive SHA-256 | **Match.** `BloodHuntAFK-v1.3-rc3-admin.zip` (62,669,711 bytes) hashes to `7ad0eaad50a69ffef757d63d7061e27b685f19bb9c2f6e290bc002becfc1a737`, equal to the recorded and API digest |
| N2 installed files versus archive | The artifact wraps one inner zip (`BloodHuntAFK-v1.3-rc3.zip`, 63,039,150 bytes). **1,075 of 1,076 files byte-identical** to the installed RC3 folder; the one difference is `settings.py` (owner-tuned). 16 install-only files are session output (`bot.log`, `debug/`) |
| N3 frozen console `wave-check` | **Exit 0, five PASS lines, empty stderr**, run from a scratch extraction of the archive. Caveat: it was started un-elevated (the executable's administrator request was bypassed with `RunAsInvoker` for this scratch copy; the check only loads modules and templates), so it is not the elevated run the plan names |
| N4 shipped defaults | The archive's `settings.py` has `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`, `WAVE_CHRONO` and `WAVE_BOSS_PHASE` all `False` |
| N5 settings preservation | The installed `settings.py` differs from the shipped file only in owner-tuned lines (the smelt rating, `MAX_HOURS`, and `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_CHRONO`, `WAVE_BOSS_PHASE` set to `True`). That fits preserved settings but does not show the upgrade message appeared. **Note:** the installed RC3 therefore runs with Chrono and the boss cue ON; a setting-off control session would need the owner to turn them off |

Still needing the owner: an elevated run of `wave-check` if the PM wants the elevated result; the G1 session (the PM may keep or drop it).

## 9. Remaining RC3 requirement: the elevated `wave-check` (owner instructions)

PM decisions 2026-12-02: the preserved, integrity-verified archive satisfies artifact preservation; the configuration comparison is supporting evidence, not proof of the upgrade message; the **elevated** `wave-check` remains the final executable verification; the administrator and authorized-environment requirements are preserved and the elevation prompt is not bypassed (the earlier un-elevated scratch run in section 8 is supporting evidence only).

It needs the owner because Windows asks for approval to run an administrator program. It starts nothing in the game and sends no input. Run it from an elevated console so the executable's own administrator request is satisfied:

1. Right-click Windows PowerShell and choose **Run as administrator**; approve the prompt.
2. Paste these two lines (the output goes to the transfer folder, not into the installed folder):

```
& "C:\!Games\BloodHuntAFK-RC3\BloodHuntAFK-console.exe" wave-check *> "C:\!Transfer\RC3_wave-check_elevated.txt"
"exit=$LASTEXITCODE" | Add-Content "C:\!Transfer\RC3_wave-check_elevated.txt"
```

3. Tell the PM or Claude it is done; the result is read from that file (this machine holds the folder).

**Expected:** `exit=0` and five `PASS:` lines (ability references 3, wave runtime 19 templates, trace imports 34 + 27 columns, boss-phase imports 2 + 2, Chrono templates 12). A scratch un-elevated run of the same archive's executable wrote no files; the check reports "no file written" for its trace imports. Anything other than exit 0 with five PASS lines is a NO-GO input under section 7 of the decision sheet.

## 10. Final verification and acceptance (2026-12-02)

The owner-executed elevated console `wave-check` on the installed RC3 folder (output preserved at `C:\!Transfer\RC3_wave-check_elevated.txt`, written 2026-12-02 13:36 local; the file is UTF-16 and is not committed; its SHA-256 is `6a869063d24792fc6d7fd462a7c62e8d73937d717033e9944292863b7ce3b41b`) reads: five PASS lines (ability HUD runtime and 3 ability templates; frozen executable wave runtime and 19 templates; detector and storage trace diagnostics, 34 + 27 columns, observation only, no file written; experimental boss-phase recognition, 2 + 2 embedded template sets, off by default; Chrono Rush runtime and 12 templates) and `exit=0`. Read by Claude from the preserved file; the run itself was the owner's.

Section 9's requirement is therefore satisfied, and the release review is closed. Frozen RC3 (`51965f6210669ac6542154217924364586991533`) was accepted as the core v1.3 baseline on the PM's recommendation with the owner's explicit approval (`docs/ACCEPTANCE_STATUS.md` 0.14). This is not a publication; the release notes remain a draft pending separate owner approval.
