# A4 candidate: supervised Arcana buyer with the D-A3-1 corrections, staged acceptance B2 to B4 (Feature #6, v1.5)

**A4 is an unpublished, EXPERIMENTAL test build. It is not RC3, not S2, not A1, not A2, not A3, not a release and not a stable v1.5. Its buying is OFF by default. The two D-A3-1 corrections below have been verified offline only and have not run on the real game. Every live stage (B2, B3, B4) needs the owner's separate approval; installing A4 authorizes nothing.** Builds exist side by side and none changes another:

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated id `15413531109` | accepted v1.3 baseline, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | `BloodHuntAFK-v1.4-S2-d14ec12-admin`, id `15679264881` | accepted internal v1.4 baseline, unchanged |
| A1 | `b49804c087e81a8c99d917f46202925caea9a51b` | `BloodHuntAFK-v1.5-A1-b49804c-admin`, id `15687823689` | accepted observation-only diagnostic, unchanged |
| A2 | `6aa854e35a94c1138dc0718549a93187c69d6b0c` | `BloodHuntAFK-v1.5-A2-6aa854e-admin`, id `15729682237` | accepted observation baseline, unchanged |
| A3 | `66499e511454bfab15b7ddfee6b08f82831f3355` | `BloodHuntAFK-v1.5-A3-66499e5-admin`, id `15764770573` | B1 accepted, B2 partly accepted; carries defect D-A3-1; unchanged |
| **A4** | named in `A4_MANIFEST.txt` | `BloodHuntAFK-v1.5-A4-<source sha>-admin` | this build |

## What A4 changes over A3

Only `scripts/` (buyer, card and badge reader, planner, replay and a new badge-scan tool), tests and documents. **Nothing under `bloodhunt/` differs from A3, and `build.ps1`, the spec, the profiles, the card references and the Thor order file are identical**; the build fails if any of that differs. The defect, found on the recorded B2 run: a red effect over the HUD box read as "a point is available" for about 0.2 s, the bot opened an empty shop and clicked before the balance could be read; the game answered "Insufficient Attempts" and nothing was bought.

1. **Badge gate.** The badge counts only with the ARCANA STORE label beside it, and the buyer treats it as a point only after it has read present without a gap for `badge_hold` (1.0 s). Before that it is unknown. The bot therefore opens the store about a second after the badge appears.
2. **Settled-balance wait.** The bot's own first click of a visit waits up to `balance_wait` (1.2 s) for the in-shop balance: a read of 1 or more clicks, a read of 0 closes the shop without a click. **Limitation: when the balance never reads (balance 3 has no reference digit, or the digit does not settle), the click goes ahead on the persisted badge alone and a `balance_unread` row is written. So not every purchase attempt rests on a verified positive balance.**
3. A second G also waits `retry_gap` after the last G.

Settings, the Thor order, the spending policy and all other behaviour are as in A3.

## Settings (all default OFF; the build fails otherwise)

`WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`, `WAVE_CHRONO`, `WAVE_BOSS_PHASE`, `WAVE_STARTUP_SHADOW`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO`, `WAVE_ARCANA_OBSERVE`, `WAVE_ARCANA_PLAN` and `WAVE_ARCANA_BUY`.

## Staged acceptance (each stage needs the owner's separate approval)

B2 one supervised purchase (partly accepted on A3; it must be repeated recorded on A4 to verify the corrections, then stop with F10), B3 one complete match, B4 two consecutive matches. Settings, what is sent, pass and stop criteria: `A4_SUPERVISED_TEST.md`. **No stage is authorized yet.**

## Install (side by side) and roll back

1. Download the A4 artifact named in `A4_MANIFEST.txt` and check its SHA-256 against the digest GitHub shows (the digest is of the wrapper download); unzip the inner archive.
2. Unzip into a **new folder** (for example `C:\!Games\BloodHuntAFK-A4\`), never over RC3, S2, A1, A2 or A3.
3. Run `BloodHuntAFK-console.exe wave-check` elevated first.
4. **Roll back:** close the bot and delete the A4 folder. To switch the buyer off, set `WAVE_ARCANA_PLAN = False` and `WAVE_ARCANA_BUY = False`.

## Known limitations (all retained)

- **Act mode has run on the real game only through A3's supervised sessions.** The corrections of A4 have not run live.
- The unreadable-balance fallback above. A red effect lasting over a second with the HUD label showing was not seen (the longest recorded was 0.45 s); it would take the safe path: an `unknown` outcome, one closing G, buying stopped for that match.
- The mouse return to the middle of the screen is not observable on video. The camera did not turn at B2.
- **The purchase-confirmation rule is NOT validated.** Outcomes are `confirmed`, `corroborated` or `unknown`; a missing observation is never "failed". Every outcome seen so far was `corroborated` or `unknown`.
- One unrecorded unknown outcome (an earlier session, first purchase of a second match) remains undetermined; it is not attributed to D-A3-1.
- The first purchase of a match is delayed by the one-second badge hold and up to 1.2 s of balance wait.
- The balance reader cannot read 3. Five cards have references from a single recording (Final Prey, Lethal Strike and Swift Evasion have two strips each).
- 1920x1080 only. Thor only. No GUI preference editor (a future enhancement, not in v1.5).
- Everything noted for A3 and A2 (single-sample visit, overlay abort within about 3 s of a wave end when the owner opens the shop by hand, session started mid-flow shows `screen_only` attribution) is unchanged.

## Stop immediately if

The bot presses a key other than F, the heal key or `ARCANA_KEY`; clicks anywhere other than a card body; repeats G within a second; opens the store when no point is available (the game shows a balance of 0 or "Insufficient Attempts"); or buys more than one card per point. Press F10 and report before any further test.
