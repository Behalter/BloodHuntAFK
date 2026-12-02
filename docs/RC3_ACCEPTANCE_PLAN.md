# RC3 gaming-PC acceptance checklist (revised 2026-11-30)

Only the owner can run these checks on the gaming PC. Label every result with its environment (see AGENTS.md): development-machine test, GitHub Actions run, or gaming-PC acceptance. Tests elsewhere never close an issue. Chrono Rush live windows are Fridays through Sundays; the next is 2026-12-04 to 2026-12-06.

> **Results (2026-12-01).** The recorded results of this checklist, by environment, with unrecorded items marked "no record" and unexercised ones "not exercised", are in `docs/ACCEPTANCE_STATUS.md`, section 3. RC3 is the frozen candidate under acceptance; no acceptance decision exists.

## 0. What RC3 contains

- The established Chrono Rush recognition correction (unchanged).
- BUG-002 detector diagnostics (`detector_trace.csv`), observation only.
- BUG-004 storage routine diagnostics (`storage_trace.csv`), observation only: no success gating, no retries, no changed smelting actions.
- The experimental guarded boss-phase recognition path, **disabled by default** (`WAVE_BOSS_PHASE`; see docs/RC3_SETTINGS.md).

It does **not** contain the BUG-003 obsolete-pending retirement patch (kept in docs/proposals/bug003/ for later review). Pause/resume behaves as in RC2.

## 1. Install and first launch

1. Install RC3 in a separate folder; keep RC2 as rollback. Install the build from the exact GitHub Actions run named in the handoff; the artifacts are named `BloodHuntAFK-v1.3-rc3-admin` and `wave-aware-1.3-rc3-validation-no-admin`.
2. Run the elevated console `wave-check`. Expect PASS lines for the ability references (3), the wave templates (19), the detector and storage trace imports, the experimental boss-phase templates (2 + 2 sets), and the Chrono templates (12). Any failure stops acceptance.
3. Open the window with your RC2 settings in place. Expect the message that the experimental setting was added (off) and that existing settings were preserved. Confirm every value you had is unchanged, and that `WAVE_BOSS_PHASE` is **off**.

## 2. Setting OFF: must behave as the verified runtime

Run a normal supervised session with `WAVE_BOSS_PHASE` off.

- Normal waves, replay, Chrono Rush and guarded storage behave as in RC2 for the same situations.
- F8 pause, F9 undo and F10 stop work; unpaused focus loss still stops the run.
- No new `STOPPED`/`ABORTED` reasons appear, and there is no `boss_phase` row in `actions.csv`.
- Kingpin is still expected to fail as in RC2 while the path is off: that is the control.

## 3. Detector trace (BUG-002 diagnostics)

1. A session with a Kingpin encounter produces `detector_trace.csv` beside `samples.csv` and `actions.csv`, with a row tagged `unknown_run` or `stun_detected`. A session with no trigger creates no file.
2. Bounded: under about 600 KB and 2,000 rows; no images.
3. No behavior change: no new aborts and no new stop reasons compared with the same situation in RC2.
4. **Complete runtime overhead, not only file writing.** The trace has three costs: the extra F-icon colour classification on every recorded frame, the row build and ring append, and CSV writing while a capture window is open. Development-machine measurements put the complete idle cost at roughly 40 to 320 microseconds per frame. The gaming-PC check is cadence from `samples.csv`: RC2 sessions had a median interval of 0.500 s and a maximum of 0.504 s. Acceptance: median 0.500 s, no interval above 0.6 s, no `observation gap` abort.

## 4. Storage routine trace (BUG-004 observation)

1. `storage_trace.csv` is written when a storage routine runs and not otherwise; a few rows per routine, numbers only.
2. No behavior change in the routine's steps, clicks or waits. Two timing effects are part of this check and must stay small: the baseline thumbnail adds about 1 ms before the first click, and the final START step is looked at after its click, so `sequence_done` arrives **about 25 ms** later than it otherwise would (capture about 16.5 ms, classification about 7 ms, thumbnail about 1.2 ms on the development machine). Accept up to about 0.1 s; anything larger, or any change to earlier click timing, is a defect.
3. Return the file privately. It narrows where a failure happened; it does not verify the smelt. The rewards-screen crop and the other references in docs/research/bug004_postcondition_design.md section 6 are still needed.

## 5. Experimental boss-phase path (setting ON, supervised)

Turn `WAVE_BOSS_PHASE` on (docs/RC3_SETTINGS.md), stay with the bot, and stop it at the first doubt.

**Positive check (Kingpin):** the log shows the "EXPERIMENTAL ... ON" line; `actions.csv` gets a `boss_phase` row; after the first stun the run recovers (`stun_recovered`) instead of stopping with "resume state not verified within 30 seconds". Phase recognition in the boss window should be at the offline rate or better (about 96%).

**Negative checks (the cases the offline data could not cover).** Run or observe sessions that include each of these with the setting on, and confirm that the experimental path made no combat decision on them. **`detector_trace.csv` alone cannot show this:** it is written only around a trigger (an unknown-HUD run, a stun, a HUD suspension or an abnormal stop), so a missing row says nothing about a screen that never triggered it. Establish each negative from several independent sources:
- `actions.csv`: the path logs exactly one `boss_phase` row, the first time it upgrades a frame in a session. No `boss_phase` row in a session where the setting was on and the log has no "boss-phase recognition disabled" line means the path upgraded nothing in that whole session. A `boss_phase` row marks the first upgrade only, so its timestamp must fall inside a boss fight, not on any other screen.
- `samples.csv`: every frame the bot saw is there with its label. Look at the labels around each negative screen listed below; a `combat` label on preparation, ending, results, loading or lobby time is a failure whether or not the trace has a row. (Upgraded and standard combat frames look the same here, which is why the other sources are also needed.)
- The console log and the window's counters (`boss phase upgrades` should stay 0 in a session without a boss fight).
- Visual evidence: a screen recording or screenshots with the time of each negative screen noted, so a log time can be matched to what was actually on screen. Where a screen cannot be matched to a log time, report the result as **unverified**, not as passed.
- `detector_trace.csv`, when it exists, adds the scores for the frames it covers: no `boss_applied = 1` row on those, but only for those.

The negative screens:
- preparation of every wave, including the boss wave's "INCOMING" banner and countdown;
- the match-ending banner and the results, MVP and summary screens;
- loading, hero selection, the lobby and menus;
- the blessing shop overlay opened during a wave.

**Stop and report immediately if** any of these happens: the bot presses an ability during preparation; a new `STOPPED` or `ABORTED` reason appears that RC2 did not have; the log shows "boss-phase recognition disabled"; the cue recognises combat on a screen that is not boss combat.

**Return:** `actions.csv`, `samples.csv`, `detector_trace.csv` and the console log for each session, privately. The `boss_cue`, `boss_panel` and `boss_ring` columns show how close the hard frames come to the thresholds (0.88, 0.15 and 50).

**Known and accepted:** combat is recognised about 0.5 s (at most about 1 s) later at the start of a boss phase than the text cue alone would give, because the boss panel appears slightly after combat begins.

## 6. BUG-001 Chrono Rush (live window)

Preserve the existing correction. Record, per match, whether a claim was available and whether it was collected, including layouts with an adjacent event card.

## 7. Always

Settings persist across reopen; F8, F9 and F10 work as in RC2; no private recordings, raw logs or identifiers are committed to the public repository.
