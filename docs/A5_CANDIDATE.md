# A5 candidate: supervised Arcana buyer with the D-A4-2 visit-window correction (Feature #6, v1.5)

**A5 is an unpublished, EXPERIMENTAL test build. It is not RC3, not S2, not A1, A2, A3 or A4, not a release and not a stable v1.5. Its buying is OFF by default. The D-A4-2 correction has been verified offline only and has not run on the real game; D-A4-2 stays open and B3 is not accepted. Every live stage needs the owner's separate approval; installing A5 authorizes nothing.** Builds exist side by side and none changes another:

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated id `15413531109` | accepted v1.3 baseline, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted internal v1.4 baseline, unchanged |
| A1 | `b49804c087e81a8c99d917f46202925caea9a51b` | id `15687823689` | observation-only diagnostic, unchanged |
| A2 | `6aa854e35a94c1138dc0718549a93187c69d6b0c` | id `15729682237` | observation baseline, unchanged |
| A3 | `66499e511454bfab15b7ddfee6b08f82831f3355` | id `15764770573` | carries D-A3-1, unchanged |
| A4 | `4ab4c9310d2c81ffc6cbc75368df8be9a35f698d` | id `15784892704` | B2 accepted; B3 not accepted (D-A4-2); unchanged |
| **A5** | named in `A5_MANIFEST.txt` | `BloodHuntAFK-v1.5-A5-<source sha>-admin` | this build |

## What A5 changes over A4

Only `bloodhunt/wave_runtime.py` (one constant, one pure helper `visit_window_open` and its call site), tests and documents; the build fails if `scripts/`, `build.ps1`, the spec, the profiles, the card references or the order file differ from A4, or if more of `wave_runtime.py` is removed than the visit-window change. **The Rune controller, its acknowledgement logic and every protective termination are unchanged.**

The defect (D-A4-2, found at stage B3 on A4): the bot opened the Arcana store with G a fraction of a second before the Rune controller's scheduled wave-end cancel tap; the controller ended the session on the overlay (`cause=overlay`) with the store still open. The correction: the store is not opened while the HUD shows preparation with the Rune active (the wave-end cancel is due) or combat with the Rune ready (an activation is due). It opens after the cancel is acknowledged and the existing five seconds have passed. The bot sends no input after any abort (the overlay abort is one of several protective terminations).

## Settings (all default OFF; the build fails otherwise)

`WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`, `WAVE_CHRONO`, `WAVE_BOSS_PHASE`, `WAVE_STARTUP_SHADOW`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO`, `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_PLAN` and `WAVE_ARCANA_BUY`.

## Install (side by side) and roll back

1. Download the A5 artifact named in `A5_MANIFEST.txt` and check its SHA-256 against the digest GitHub shows (the digest is of the wrapper download); unzip the inner archive.
2. Unzip into a **new folder** (for example `C:\!Games\BloodHuntAFK-A5\`), never over an earlier build.
3. Run `BloodHuntAFK-console.exe wave-check` elevated first.
4. **Roll back:** close the bot and delete the A5 folder. To switch the buyer off, set `WAVE_ARCANA_PLAN = False` and `WAVE_ARCANA_BUY = False`.

## Known limitations (all retained)

- **The residual race of D-A4-2 is an explicit limitation; its frequency has not been established.** If G is sent from a calm HUD state and a Rune proposal arises within about 0.35 s, before the shop appears, the unchanged controller can still end the session. Live signature: `ABORTED ... cause=overlay` within about 0.5 s of an `open_requested` row.
- The gate is verified offline only; the real confirmation lag is not reproduced by the fixtures. A purchase can be delayed while the Rune stays ready in combat (the point is kept).
- A store left open after any abort is not closed by the bot; the operator closes it.
- The unreadable-balance fallback has run live once (B3 visit 1); the click then rests on the persisted badge alone and a `balance_unread` row is written. The false-badge rejection of D-A3-1 is verified offline only.
- **The purchase-confirmation rule is NOT validated.** Outcomes are `confirmed`, `corroborated` or `unknown`.
- D-A4-1 (a misleading trace label) is unchanged. The balance reader cannot read 3. 1920x1080 only. Thor only.

## Stop immediately if

The bot presses a key other than F, the heal key or `ARCANA_KEY`; clicks anywhere other than a card body; repeats G within a second; opens the store when no point is available; buys more than one card per point; or the session ends with an overlay abort. Press F10 where possible and report before any further test.
