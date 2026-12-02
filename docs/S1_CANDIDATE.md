# S1 supervised candidate: guarded startup adoption (Feature #7, first transition)

**S1 is an experimental, supervised-test build. It is not RC3, not a release, and it is not installed anywhere automatically.** The frozen RC3 (source `51965f6210669ac6542154217924364586991533`, elevated artifact `15413531109`) is a separate, unchanged comparison build.

*(Update 2026-12-01: "not installed anywhere automatically" means the build is never installed for you. The owner has installed S1 by hand and run one session; see `docs/S1_CANDIDATE_RECORD.md`. S1 also contains every runtime change after RC3 up to `fb366c6`, not only the startup transition; see `docs/ACCEPTANCE_STATUS.md`, section 4.)*

## What S1 adds to RC3's behavior

The startup transition below, **unless you turn it on, nothing changes its behavior.** (The diagnostic text added by P0 and the observation-only Chrono summary are always on; they send no input.) Every experimental feature is off by default (`settings.py`):

| Setting                 | Default | What it does when you turn it on                                                                      |
|-------------------------|---------|-------------------------------------------------------------------------------------------------------|
| `WAVE_STARTUP_ADOPT`    | False   | **The S1 transition.** If the bot is started on a stable, verified-victory final summary with an active One More Round button and Chrono collection off, it clicks One More Round **once** through the existing guarded click path, then continues with the existing next-match and hero-confirmation flow. It never presses a key, never touches the difficulty, never opens the Arcana Store, and does nothing on any other screen. |
| `WAVE_STARTUP_SHADOW`   | False   | Observation only: writes `startup` rows to `actions.csv` saying what a screen-aware startup would conclude. Sends nothing. |
| `WAVE_BOSS_PHASE`       | False   | The experimental boss-phase recognition from RC3 (unchanged; leave off for S1 tests).                  |
| `WAVE_CHRONO`           | False   | Chrono Rush collection (unchanged). **With it on, S1 never adopts from a summary** and holds for you.   |

Also off by default, as in RC3: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_HEAL`. The build checks all seven are `False` in the shipped `settings.py` and fails if any is not.

Besides the S1 transition, S1 contains the diagnostics added since RC3 (all observation only, no new input): the per-match `chrono match_summary` row and SPACE context text (D1/D2), the pending-acknowledgement diagnostics (P0), and the optional startup shadow. Gameplay decisions of RC3 are unchanged; the adoption wiring only runs when `WAVE_STARTUP_ADOPT` is on, and with it off an automated comparison against the pre-change runtime shows identical key presses, clicks, sample rows, action rows, counters and pause timings.

## Install (side by side, never over RC3)

1. Download the S1 artifact from the GitHub Actions run named in `S1_MANIFEST.txt` (artifact `BloodHuntAFK-v1.3-S1-<source sha>-admin`) and check the SHA-256 against the artifact digest GitHub shows.
2. Unzip it to a **new folder** (for example `C:\BloodHuntAFK-S1\`). **Do not unzip over your RC3 folder.**
3. The program keeps everything in its own folder (`settings.py`, `debug\`, `bot.log`, `profiles\`); nothing is written elsewhere.
4. Open the S1 folder's `settings.py` and set what the test needs (`docs/STARTUP_ADOPT_SUPERVISED_TEST.md`, shipped as `S1_SUPERVISED_TEST.md`). Do **not** copy your RC3 `settings.py` over it unless you also add the flags you want: a missing S1 flag simply means off.
5. Run `BloodHuntAFK-console.exe wave-check` first; it must report the recognition templates and exit cleanly.

## Roll back

Close the bot, **delete the S1 folder**. RC3 is untouched because S1 never shared its folder; there is no installer, registry entry or other file to undo. To go back without deleting, simply start RC3 from its own folder. If something misbehaves during a test, turn `WAVE_STARTUP_ADOPT` back to `False` (or stop the bot with your stop key): the bot then behaves as RC3 does.

## Stop immediately if

S1 clicks anywhere other than One More Round, clicks more than once, presses a key, acts while a Chrono reward is on screen, or acts on a screen that is not a victory final summary. Report it before any further test.

## Not in S1

Hero-selection or lobby adoption, mid-match adoption, any Arcana Store behavior, difficulty selection, and any unattended post-match adoption other than this single click. Those are offline designs only.
