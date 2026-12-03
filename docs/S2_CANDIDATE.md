# S2 supervised candidate: screen-aware startup (Feature #7, v1.4 test build)

**S2 is an unpublished, experimental test build. It is not RC3, not S1b, not a release, not a stable v1.4, and it is not installed anywhere automatically.** Builds exist side by side and none changes another:

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | elevated id `15413531109` | the accepted v1.3 baseline, unchanged |
| S1b | `b6f5954bc47b661c549818c0be67f4a72fdbf4be` | `BloodHuntAFK-v1.3-S1b-b6f5954-admin`, id `15499800058` | the accepted intermediate milestone (victory summary), unchanged |
| **S2** | named in `S2_MANIFEST.txt` | `BloodHuntAFK-v1.4-S2-<source sha>-admin` | this build |

## What S2 adds over S1b

The bot starts from the screen it finds. With the three new settings on:

| Started on | S2 does |
|---|---|
| Victory summary with One More Round | One click after three consecutive summary samples over at least 1.0 s (the S1b behaviour, unchanged) |
| **Defeat** summary with One More Round | The same click under the same rule. Counted as `adopted defeat replays`, never as a victory |
| Victory or defeat **progression or results** | Presses SPACE (the original SPACE template on screen on two consecutive samples, at most five presses, 3 s apart, key not held), then the summary click. It does not press SPACE when a Chrono reward could be bypassed |
| **Character select** with Thor and an active Confirm | Hands over to the existing next-match wait: one guarded Confirm, wait for the acknowledgement, then preparation and arming |
| The lobby with no established routine, loading screens, anything unrecognised | Nothing (protective hold) |
| A run you are managing and the character **dies** | The same post-match flow after a defeat: SPACE, One More Round, counted as `defeats`, not `victories` |

Defeat recognition is a positive match of the DEFEAT banner (an extra entry in `profiles/16x9/wave_templates.npz`). A defeat is never inferred from a missing victory header.

## Settings (all default OFF; the build fails otherwise)

| Setting | What it does when on |
|---|---|
| `WAVE_STARTUP_ADOPT` | Needed for every startup action below (the S1b transition) |
| `WAVE_DEFEAT` | Recognise the DEFEAT screens and handle a defeat like a victory, at startup and after a death in a managed run |
| `WAVE_STARTUP_ADVANCE` | Press SPACE on progression and results at startup |
| `WAVE_STARTUP_HERO` | Confirm Thor at character select at startup |
| `WAVE_STARTUP_SHADOW`, `WAVE_BOSS_PHASE`, `WAVE_CHRONO`, `WAVE_HEAL` | As in S1b and RC3 (leave `WAVE_CHRONO` off outside a Chrono event) |

`WAVE_AWARE` and `WAVE_AUTHORIZED_TEST` must also be on for any wave-aware test. For the acceptance tests turn on `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE` and `WAVE_STARTUP_HERO`, and leave `WAVE_CHRONO` off.

## Install (side by side, never over RC3 or S1b) and roll back

1. Download the S2 artifact named in `S2_MANIFEST.txt` from the GitHub Actions run, and check its SHA-256 against the digest GitHub shows.
2. Unzip into a **new folder** (for example `C:\!Games\BloodHuntAFK-S2\`). Do not unzip over RC3 or S1b.
3. The program keeps everything in its own folder. Edit that folder's `settings.py` for the test, then run `BloodHuntAFK-console.exe wave-check` first.
4. **Roll back:** close the bot and delete the S2 folder. RC3 and S1b are untouched. If something misbehaves, set `WAVE_STARTUP_ADOPT = False` or stop the bot.

## Known limitations

- With `WAVE_CHRONO` on, progression and results are never advanced (the bot holds for you), because the Chrono event state is not known. Keep it off outside the event.
- A death with an unacknowledged Rune press followed by a storage-full warning still stops the bot.
- The large DEFEAT banner that appears before the DEFEAT header is not modelled.
- A lobby with no routine is a hold. Starting a run from the lobby is not part of this build.
- Chrono Rush compatibility is a separate workstream and is not accepted here.
- Not live-tested at the time of building: the offline tests are the only evidence until the acceptance checklist is run.

## Stop immediately if

S2 clicks anywhere other than One More Round or the hero Confirm button, clicks twice, presses anything other than SPACE, presses SPACE more than five times, or acts on a screen that is not in the table above. Report it before any further test.
