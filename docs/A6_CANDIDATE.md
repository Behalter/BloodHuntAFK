# A6 candidate: supervised Arcana buyer with the D-A5-1 close-wait correction (on top of the A5 visit-window gate for D-A4-2) (Feature #6, v1.5)

**A6 is an unpublished, EXPERIMENTAL test build. It is not RC3, not S2, not A1, A2, A3, A4 or A5, not a release and not a stable v1.5. Its buying is OFF by default. The D-A5-1 correction has been verified offline only and has not run on the real game; D-A4-2 and its residual race stay open and B3 is not accepted. Every live stage needs the owner's separate approval; installing A6 authorizes nothing.** Builds exist side by side and none changes another:

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated id `15413531109` | accepted v1.3 baseline, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted internal v1.4 baseline, unchanged |
| A1 | `b49804c087e81a8c99d917f46202925caea9a51b` | id `15687823689` | observation-only diagnostic, unchanged |
| A2 | `6aa854e35a94c1138dc0718549a93187c69d6b0c` | id `15729682237` | observation baseline, unchanged |
| A3 | `66499e511454bfab15b7ddfee6b08f82831f3355` | id `15764770573` | carries D-A3-1, unchanged |
| A4 | `4ab4c9310d2c81ffc6cbc75368df8be9a35f698d` | id `15784892704` | B2 accepted; B3 not accepted (D-A4-2); unchanged |
| A5 | `82b15190258481a22f274484c33f8e70b8024077` | id `15802750178` | installation integrity accepted; B3 not accepted (D-A5-1); unchanged |
| **A6** | named in `A6_MANIFEST.txt` | `BloodHuntAFK-v1.5-A6-<source sha>-admin` | this build |

## What A6 changes over A5

Only `scripts/arcana_buyer.py` (one setting, `autoclose_wait` = 2.5 s, one helper and two guarded closes), tests and documents; the build fails if anything under `bloodhunt/`, `build.ps1`, the spec, the profiles or the shipped data differs from A5. **The Rune controller, its aborts and the D-A4-2 visit-window gate are as in A5.**

The defect (D-A5-1, found at stage B3 on A5): at the match ceiling the buyer pressed G to close the store about 0.1 s before the game closed it by itself after the fifth purchase, so the G reopened it; the open store hid the Rune HUD and the Rune never fired. The correction: the buyer sends no closing G (match ceiling or no points) within `autoclose_wait` of its own last card click; it waits for the game's own close, and presses G once only if the store is still open after that wait. Reading and clicking the next set of a multi-point visit are not delayed.

## Settings (all default OFF; the build fails otherwise)

`WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`, `WAVE_CHRONO`, `WAVE_BOSS_PHASE`, `WAVE_STARTUP_SHADOW`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO`, `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_PLAN` and `WAVE_ARCANA_BUY`.

## Install (side by side) and roll back

1. Download the A6 artifact named in `A6_MANIFEST.txt` and check its SHA-256 against the digest GitHub shows (the digest is of the wrapper download); unzip the inner archive.
2. Unzip into a **new folder** (for example `C:\!Games\BloodHuntAFK-A6\`), never over an earlier build.
3. Run `BloodHuntAFK-console.exe wave-check` elevated first.
4. **Roll back:** close the bot and delete the A6 folder. To switch the buyer off, set `WAVE_ARCANA_PLAN = False` and `WAVE_ARCANA_BUY = False`.

## Known limitations (all retained; no race is described as eliminated)

- **The residual race of D-A4-2 is an explicit limitation; its frequency has not been established.** If G is sent from a calm HUD state and a Rune proposal arises within about 0.35 s, before the shop appears, the unchanged controller can still end the session (`ABORTED ... cause=overlay` within about 0.5 s of an `open_requested` row). A5's B3 run showed four wave-end visits without a collision, which is supportive evidence only.
- **The D-A5-1 wait is a timing assumption:** the game closed the store 1.1 to 1.6 s after a click on video; a close later than 2.5 s would still be toggled by the closing G. A6 has not run on the real game.
- A store left open after any abort or session stop is not closed by the bot; the operator closes it.
- The gate and the wait are verified offline only; the real timings are not reproduced by the fixtures.
- **The purchase-confirmation rule is NOT validated.** Outcomes are `confirmed`, `corroborated` or `unknown`.
- D-A4-1 (a misleading trace label) is unchanged. The balance reader cannot read 3. 1920x1080 only. Thor only.

## Stop immediately if

The bot presses a key other than F, the heal key or `ARCANA_KEY`; clicks anywhere other than a card body; repeats G within a second; opens the store when no point is available; buys more than one card per point; or the session ends with an overlay abort. Press F10 where possible and report before any further test.
