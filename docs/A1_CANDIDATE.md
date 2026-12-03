# A1 diagnostic candidate: Arcana observer (Feature #6, v1.5 observation-only test build)

**A1 is an unpublished, EXPERIMENTAL, observation-only diagnostic build. It is not RC3, not S2, not a release and not a stable v1.5. It buys nothing, selects no card and sends no key or click of its own.** Builds exist side by side and none changes another:

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated id `15413531109` | the accepted v1.3 baseline, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | `BloodHuntAFK-v1.4-S2-d14ec12-admin`, id `15679264881` | the accepted internal v1.4 baseline, unchanged |
| **A1** | named in `A1_MANIFEST.txt` | `BloodHuntAFK-v1.5-A1-<source sha>-admin` | this build |

## What A1 adds over S2

One experimental setting, `WAVE_ARCANA_OBSERVE`, **off by default**. When it is on (and wave-aware mode is on) the bot only watches the BLESSING SHOP and writes `arcana_trace.csv` into the session folder (`debug\wave_session_...`): shop visits (open, close, duration), the REMAINING balance digit when it is clearly readable (blank otherwise, never guessed), a flag for a large change of the offer picture inside a visit (corroboration only, not a purchase detector), the first sighting per match of the match-boundary screens, and the runtime's match number. Numbers and short labels only, no pictures, at most 1,500 rows. Everything else in the bot behaves as in S2 with the S2 settings off. Shop choices stay entirely manual. Design and results: `docs/ARCANA_OBSERVER.md` in the repository.

The balance digit is read against `profiles\16x9\arcana_templates.npz` (digits 0, 1, 2, 4 and 5; there is no reference for 3). The file ships in this package and is listed in `A1_MANIFEST.txt`; without it the balance is simply unread.

## Settings (all default OFF; the build fails otherwise)

`WAVE_ARCANA_OBSERVE` is new. The other ten (`WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`, `WAVE_CHRONO`, `WAVE_BOSS_PHASE`, `WAVE_STARTUP_SHADOW`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE`, `WAVE_STARTUP_HERO`) are as in S2. For the observation test turn on only `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST` and `WAVE_ARCANA_OBSERVE`.

## Install (side by side, never over RC3 or S2) and roll back

1. Download the A1 artifact named in `A1_MANIFEST.txt` from the GitHub Actions run, and check its SHA-256 against the digest GitHub shows.
2. Unzip into a **new folder** (for example `C:\!Games\BloodHuntAFK-A1\`). Do not unzip over RC3 or S2.
3. Edit that folder's `settings.py` for the test, then run `BloodHuntAFK-console.exe wave-check` first.
4. **Roll back:** close the bot and delete the A1 folder. RC3 and S2 are untouched. To switch the observer off, set `WAVE_ARCANA_OBSERVE = False`.

## Known limitations

- 1920x1080 only. Thresholds for the digit reading and the picture-change flag are initial and uncalibrated.
- Balance 3 has no reference; a refused selection, purchased-bonus reset and other resolutions are not handled.
- The observer does not say which card was chosen, whether a purchase succeeded, or how many points were earned.
- Offline replay of the recordings validated visits, boundary screens and digit reads; the runtime's match counter, the `preparation` boundary and real sampling timing have not been observed live.
- Everything about S2 that is a limitation (Chrono hold, storage-warning stop, lobby hold) is unchanged.

## Stop immediately if

The bot opens or closes the shop, clicks a card, presses G or any key other than its own F and heal keys, or does anything on the shop screens. A1 is meant to do nothing there. Report it before any further test.