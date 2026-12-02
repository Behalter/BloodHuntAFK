# S1b supervised candidate: guarded startup adoption with the exact final-summary guard (Feature #7)

**S1b is an experimental, supervised-test build. It is not RC3, not S1, not a release, and it is not installed anywhere automatically.** *(Update 2026-12-01: the owner has installed it by hand; see `docs/S1B_CANDIDATE_RECORD.md`.)* Three builds exist side by side and none changes another:

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated id `15413531109` | the acceptance baseline, unchanged |
| S1 | `cb3c624ea90be65322cf82ef963803f99f0b6f89` | `BloodHuntAFK-v1.3-S1-cb3c624-admin`, id `15448514149` | the original candidate, unchanged; **has the stability defect below** |
| **S1b** | named in `S1b_MANIFEST.txt` | `BloodHuntAFK-v1.3-S1b-<source sha>-admin` | this build |

## What S1b fixes

In the S1 supervised session (`wave_session_20261201_085519_078`) the first `final_summary` sample was at 3.532 s and the startup click at 3.990 s. The intended guard is three consecutive observations of the final-summary screen over at least 1.0 s. The classifier's stability groups banner, MVP, progression, results and summary into one post-match family, so earlier progression and results samples satisfied it and the first summary sample could click.

**The correction:** the startup replay click now needs at least **three fresh, consecutive `final_summary` samples spanning at least 1.0 s**. Results, progression, MVP, banner, unknown, conflicting evidence, a sampling gap over 2.5 s, a pause or a focus loss restart the count. Unchanged: the separate victory-header requirement (two consecutive frames), the active One More Round check, one bounded click through the existing guarded click path, the existing acknowledgement and hand-off to the next-match and hero-confirmation flow, the preserved Nightmare difficulty, and every Chrono protection (with `WAVE_CHRONO` on it still never adopts from a summary). With adoption off, behavior is identical to before (an automated comparison against the pre-correction runtime).

## Settings (all default OFF)

| Setting                 | Default | What it does when you turn it on |
|-------------------------|---------|----------------------------------|
| `WAVE_STARTUP_ADOPT`    | False   | The S1b transition: on a stable, verified-victory final summary with an active One More Round button and Chrono collection off, click once, then continue with the existing flow. |
| `WAVE_STARTUP_SHADOW`   | False   | Observation only: `startup` rows saying what a screen-aware startup would conclude. |
| `WAVE_BOSS_PHASE`       | False   | RC3's experimental boss-phase recognition (leave off). |
| `WAVE_CHRONO`           | False   | Chrono Rush collection (unchanged). |

`WAVE_AWARE`, `WAVE_AUTHORIZED_TEST` and `WAVE_HEAL` are also off by default. The build fails if any of the seven is not `False` in the shipped `settings.py`.

## Install (side by side, never over RC3 or S1) and roll back

1. Download the S1b artifact named in `S1b_MANIFEST.txt` from the GitHub Actions run, and check its SHA-256 against the digest GitHub shows.
2. Unzip into a **new folder** (for example `C:\BloodHuntAFK-S1b\`). Do not unzip over RC3 or S1.
3. The program keeps everything in its own folder; nothing is written elsewhere. Edit that folder's `settings.py` for the test and run `BloodHuntAFK-console.exe wave-check` first.
4. **Roll back:** close the bot and delete the S1b folder. RC3 and S1 are untouched. If something misbehaves, set `WAVE_STARTUP_ADOPT = False` or stop the bot.

## Stop immediately if

S1b clicks anywhere other than One More Round, clicks more than once, presses a key, clicks less than one second after the first final-summary sample, acts while a Chrono reward is on screen, or acts on a screen that is not a victory final summary. Report it before any further test.

## Not in S1b

Hero-selection or lobby adoption, mid-match adoption, any Arcana Store behavior, difficulty selection, and any unattended post-match adoption other than this single click.
