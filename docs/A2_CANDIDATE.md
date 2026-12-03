# A2 diagnostic candidate: Arcana observer with match attribution (Feature #6, v1.5 observation-only test build)

**A2 is an unpublished, EXPERIMENTAL, observation-only diagnostic build. It is not RC3, not S2, not A1, not a release and not a stable v1.5. It buys nothing, selects no card and sends no key or click of its own.** Builds exist side by side and none changes another:

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated id `15413531109` | the accepted v1.3 baseline, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | `BloodHuntAFK-v1.4-S2-d14ec12-admin`, id `15679264881` | the accepted internal v1.4 baseline, unchanged |
| A1 | `b49804c087e81a8c99d917f46202925caea9a51b` | `BloodHuntAFK-v1.5-A1-b49804c-admin`, id `15687823689` | the accepted observation-only diagnostic, unchanged |
| **A2** | named in `A2_MANIFEST.txt` | `BloodHuntAFK-v1.5-A2-<source sha>-admin` | this build |

## What A2 changes over A1

Only the observer's file output. **Nothing under `bloodhunt/` differs from A1** (the runtime, its match counter, every decision and all protective behaviour are the same). A1 filed a shop visit made while the next match was loading under the match that had just ended (defect D-A1-1). A2 also follows the screens: a new match is declared at the first confirmed Match Found, map loading or hero selection after a confirmed results or summary screen, once the previous match has been seen to begin. Every row of `arcana_trace.csv` now ends with two more columns:

* `runtime_match`: the runtime's own match counter on that row.
* `attribution`: `session_start` (the first match), `verified` (screens and the runtime counter agree), `screen_only` (the screens say a new match began but the runtime has not caught up: **uncertain**) or `runtime_only` (the runtime advanced and no boundary was seen: **fallback, uncertain**). An uncertain attribution is never promoted without the runtime agreeing.

New rows: `attribution_confirmed` (the runtime caught up; lists the visits it confirms) and `match_counter_mismatch` (written once if the counters differ by two or more). The session summary lists the attribution per match. Results rows seen behind the Match Found pop-up are transitional-screen observations, **not** verified completion of the new match. An unread balance is unknown, never zero.

The experimental setting is still `WAVE_ARCANA_OBSERVE`, **off by default**. The balance digit still uses `profiles\16x9\arcana_templates.npz` (digits 0, 1, 2, 4, 5; no reference for 3), shipped in this package and listed in `A2_MANIFEST.txt`.

## Settings (all default OFF; the build fails otherwise)

`WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`, `WAVE_CHRONO`, `WAVE_BOSS_PHASE`, `WAVE_STARTUP_SHADOW`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO` and `WAVE_ARCANA_OBSERVE`. For the observation test turn on only `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST` and `WAVE_ARCANA_OBSERVE`.

## Install (side by side, never over RC3, S2 or A1) and roll back

1. Download the A2 artifact named in `A2_MANIFEST.txt` from the GitHub Actions run, and check its SHA-256 against the digest GitHub shows.
2. Unzip into a **new folder** (for example `C:\!Games\BloodHuntAFK-A2\`). Do not unzip over RC3, S2 or A1.
3. Edit that folder's `settings.py` for the test, then run `BloodHuntAFK-console.exe wave-check` first.
4. **Roll back:** close the bot and delete the A2 folder. The other builds are untouched. To switch the observer off, set `WAVE_ARCANA_OBSERVE = False`.

## Known limitations

- 1920x1080 only. Thresholds for the digit reading and the picture-change flag are initial and uncalibrated and are not changed in A2.
- The final balance after a purchase is often not read (the game closes the shop when the last point is spent): unknown, never zero. Balance 3 has no reference.
- The observer does not say which card was chosen, whether a purchase succeeded, or how many points were earned.
- The match attribution has been validated offline (21 recordings) and by synthetic tests only; its live behaviour is what the supervised test checks. A match whose preparation is never classified, or a defeat path with no results screen, falls back to the runtime's counter and is labelled `runtime_only`.
- Opening the shop within about 3 s of a wave end can still trigger the existing overlay abort (unchanged from RC3, S2 and A1); wait about 5 s after a wave.
- Everything about S2 that is a limitation (Chrono hold, storage-warning stop, lobby hold) is unchanged.

## Stop immediately if

The bot opens or closes the shop, clicks a card, presses G or any key other than its own F and heal keys, or does anything on the shop screens. A2 is meant to do nothing there. Report it before any further test.
