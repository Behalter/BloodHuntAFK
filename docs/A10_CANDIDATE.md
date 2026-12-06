# A10 candidate: experimental lobby smelting after a Chrono claim (BUG-008, A9 without the heading check)

**A10 is an unpublished, EXPERIMENTAL test build. It is not A9, A8, A7, A6 (the designated v1.5 internal candidate), RC3 or S2, and not a release. Its change is verified offline only and has not run on the real game. Installing A10 authorizes nothing; every live stage, and in particular any destructive smelting test, needs the owner's separate approval.** Every experimental setting ships OFF, including `WAVE_CHRONO_LOBBY_SMELT` (fourteen settings, as in A9).

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| A9 | `ccc76f957211f98d5f1d412bd29c704827110652` | id `15964293564` | first lobby smelting build; Stage 1 session 1 stopped at its applied-rating heading check (a false refusal); unchanged |
| A8 | `8a46cda1f0034a4241b890ab5e1a0cc147cd9feb` | id `15916923705` | Chrono acceptance candidate (BUG-007 correction), partially live-validated; unchanged |
| A7 | `8e1cdf98553c3b8cebbcd1588d6937f296a5b7bb` | id `15913056113` | unchanged |
| A6 | `f02aa0854aab0d53508576e8149aa2d9b16ab173` | id `15805576582` | designated v1.5 internal candidate, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted v1.4 baseline, unchanged |
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | id `15413531109` | accepted v1.3 baseline, unchanged |

## What differs from A9

One thing: the applied-rating check (reopen the Gear Filter, read the red heading, confirm again) is no longer part of the lobby route. In the first live A9 session it refused a correctly applied rating 4500: the heading reader's digit images come from resized owner screenshots and a zero scored 0.78 on the live 1920x1080 capture against a 0.85 floor. The check needed extra navigation and belongs to BUG-009 (rating verification for both origins). The lobby plan is now the lobby entry step followed by the results routine's own steps, as they are, with every screen still recognised before the next click and the typed rating still read back from the box before CONFIRM; anything unrecognised stops the run with no further click. A rating containing a 9, or the heading's five-digit limit, no longer matters (the box digits cover 0 to 9, at most four digits). The heading reader, its images, the optional `compose(..., applied_check=True)` and their tests stay in the code for BUG-009, switched off. The bundle `lobby_smelt_templates.npz` is byte-identical to A9's. The results-screen storage routine, the Chrono detector, the spec, the data and every other bundle are unchanged; the build fails otherwise.

## Limits that remain

The filter value the game actually applied is not verified by this build (only the typed text is read back); the supervised recording and the owner's view of SELECTED/total are the check. Legendary confirmation from the lobby is unsupported (no reference frame; the routine never clicks that spot and stops). The screens were validated on 1920x1080 only. BUG-004 (smelt outcome), L1 (locked gear survives a real smelt) and B1 to B5 are outstanding; BUG-008 live acceptance is pending (A9 session 1 showed the hand-off, the lobby navigation, the rating entry and the filter application). No settings migration for an older `settings.py`.

## Use

Install into a NEW folder beside A9, A8, A7 and A6. A supervised, recorded live test is a separate approval; no destructive live test is authorized by this build.