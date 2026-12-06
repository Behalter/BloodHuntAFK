# A9 candidate: experimental lobby smelting after a Chrono claim (BUG-008, on top of A8)

**A9 is an unpublished, EXPERIMENTAL test build. It is not A8, A7, A6 (the designated v1.5 internal candidate), RC3 or S2, and not a release. Its change (the lobby-origin storage handling and the applied-rating check) is verified offline only and has not run on the real game. Installing A9 authorizes nothing; every live stage, and in particular any destructive smelting test, needs the owner's separate approval.** Every experimental setting ships OFF, including the new `WAVE_CHRONO_LOBBY_SMELT` (fourteen settings now).

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| A8 | `8a46cda1f0034a4241b890ab5e1a0cc147cd9feb` | id `15916923705` | Chrono acceptance candidate (BUG-007 correction), partially live-validated; unchanged |
| A7 | `8e1cdf98553c3b8cebbcd1588d6937f296a5b7bb` | id `15913056113` | unchanged |
| A6 | `f02aa0854aab0d53508576e8149aa2d9b16ab173` | id `15805576582` | designated v1.5 internal candidate, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted v1.4 baseline, unchanged |
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | id `15413531109` | accepted v1.3 baseline, unchanged |

## What differs from A8

With `WAVE_CHRONO_LOBBY_SMELT` off (the shipped default) behaviour is the same as A8: a storage warning after a Chrono claim stops the run. With it on (and `WAVE_CHRONO` and `RUN_ROUTINES`), two consecutive storage-warning samples in the lobby after a verified claim run the existing storage routine from the lobby: one lobby PREPARE entry step, then the routine's own steps, at most once per session. Every screen is recognised before the next click (hero page, forge page, gear filter, SELECT ALL / DESELECT ALL, enabled SMELT, overview page); the typed rating is read back from the box, and after CONFIRM the filter is reopened and its heading (the applied rating) must read `SMELT_RATING` before anything is selected. Anything unrecognised stops the run with no further click. Files: `bloodhunt/` (settings, wave_runtime, profiles, routines), `scripts/chrono_flow.py`, `scripts/lobby_smelt.py`, `profiles/16x9/profile.json` (one lobby entry step, kept apart from the routines), the new bundle `profiles/16x9/lobby_smelt_templates.npz`, `build.ps1` (copies that bundle). The Chrono detector, the Chrono bundle, the spec and the data are unchanged; the build fails otherwise. The results-screen storage routine is unchanged (BUG-009 is separate).

## Limits that remain

Ratings of five digits and ratings containing a 9 are refused (no heading digit template for 9). Legendary confirmation from the lobby is unsupported (no reference frame; the routine never clicks that spot and stops). The screens were validated on the owner's 1920x1080 screenshots only. BUG-004 (smelt outcome), L1 (locked gear survives a real smelt) and B1 to B5 (live end-to-end behaviour) are outstanding; the heading's update timing is only observable live. No settings migration for an older `settings.py` (the runtime reads a missing setting as off).

## Use

Install into a NEW folder beside A8, A7 and A6. A supervised, recorded live test is a separate approval; no destructive live test is authorized by this build.
