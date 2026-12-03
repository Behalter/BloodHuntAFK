# A3 candidate: supervised Arcana buyer, staged acceptance B1 to B4 (Feature #6, v1.5)

**A3 is an unpublished, EXPERIMENTAL test build. It is not RC3, not S2, not A1, not A2, not a release and not a stable v1.5. Its buying is OFF by default and has never run on the real game. Every live stage (B1 to B4) needs the owner's separate approval; installing A3 authorizes nothing.** Builds exist side by side and none changes another:

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated id `15413531109` | accepted v1.3 baseline, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | `BloodHuntAFK-v1.4-S2-d14ec12-admin`, id `15679264881` | accepted internal v1.4 baseline, unchanged |
| A1 | `b49804c087e81a8c99d917f46202925caea9a51b` | `BloodHuntAFK-v1.5-A1-b49804c-admin`, id `15687823689` | accepted observation-only diagnostic, unchanged |
| A2 | `6aa854e35a94c1138dc0718549a93187c69d6b0c` | `BloodHuntAFK-v1.5-A2-6aa854e-admin`, id `15729682237` | accepted observation baseline (attribution), unchanged |
| **A3** | named in `A3_MANIFEST.txt` | `BloodHuntAFK-v1.5-A3-<source sha>-admin` | this build |

## What A3 adds over A2

Two new experimental settings, both **off by default**, and the files they need:

* `WAVE_ARCANA_PLAN` (stage B1): the bot reads the shop and the HUD badge and writes `arcana_plan.csv` saying what it WOULD do (`would_open`, `would_click` with slot and card). It sends nothing.
* `WAVE_ARCANA_BUY` (stages B2 to B4, replaces the plan setting): the bot presses `ARCANA_KEY` (default `g`) to open the store when a point is available and clicks the best offered card by the owner-approved Thor order (`data/arcana/thor_preference_order.json`), then closes the store. Supervised testing only; F10 stops it.
* `ARCANA_KEY = "g"`.
* Shipped data: `profiles/16x9/arcana_cards.npz` (card-name references, 1920x1080 only) and the order file.

Policy (owner-approved): spend every point, highest-ranked offered card, ties to the lower slot, no saving, duplicates allowed, the Rune has priority. The buyer's safety rules (at most 5 purchases per match, G never repeated blindly, an unknown outcome stops buying for the match, three in a row stop it for the session, an owner-opened shop is never clicked, a click needs all three names read on two consecutive samples) are documented in `A3_SUPERVISED_TEST.md` (`docs/ARCANA_BUY_SUPERVISED_TEST.md`) and `docs/ARCANA_PLANNER.md`.

Nothing else changes: the A2 observer, A1 behaviour, S2 and RC3 logic are untouched when the new settings are off.

## Settings (all default OFF; the build fails otherwise)

`WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`, `WAVE_CHRONO`, `WAVE_BOSS_PHASE`, `WAVE_STARTUP_SHADOW`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO`, `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_PLAN` and `WAVE_ARCANA_BUY`.

## Staged acceptance (each stage needs the owner's separate approval)

B1 plan only (nothing sent), B2 one supervised purchase, B3 one complete match, B4 two consecutive matches. Settings, what is sent, pass and stop criteria per stage: `A3_SUPERVISED_TEST.md`. **No stage is authorized yet.**

## Install (side by side) and roll back

1. Download the A3 artifact named in `A3_MANIFEST.txt` and check its SHA-256 against the digest GitHub shows (the digest is of the wrapper download).
2. Unzip into a **new folder** (for example `C:\!Games\BloodHuntAFK-A3\`), never over RC3, S2, A1 or A2.
3. Run `BloodHuntAFK-console.exe wave-check` first.
4. **Roll back:** close the bot and delete the A3 folder. To switch the buyer off, set `WAVE_ARCANA_PLAN = False` and `WAVE_ARCANA_BUY = False`.

## Known limitations (all retained)

- **Act mode has never run on the real game.** The click point, the mouse return, the camera effect and the achievable loop rate (0.12 s while a visit is in progress) are first observed at B2.
- **The purchase-confirmation rule is NOT validated.** Outcomes are `confirmed`, `corroborated` or `unknown`; a missing observation is never "failed". B2 and B3 produce the first evidence.
- Focus loss or pause in the middle of a visit is covered at the runner level only.
- The balance reader cannot read 3. Five cards have references from a single recording (Final Prey, Lethal Strike and Swift Evasion have two strips each).
- 1920x1080 only. Thor only. No GUI preference editor (a future enhancement, not in v1.5).
- Everything noted for A2 (single-sample visit, overlay abort within about 3 s of a wave end) is unchanged.

## Stop immediately if

The bot presses a key other than F, the heal key or `ARCANA_KEY`; clicks anywhere other than a card body; repeats G; or buys when no point is available. Press F10 and report before any further test.
