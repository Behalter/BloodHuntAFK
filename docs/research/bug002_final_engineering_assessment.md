# BUG-002 final offline engineering assessment (Kingpin stun recovery)

Written 2026-12-02 on the development machine, starting HEAD `7fa4a5836041449bec3195a53bd26d6e3f80d1ec`. Offline analysis and non-actuating characterization only: existing private session records, existing recordings' documented results and mocked-runtime tests. No change to automated input, recovery, recognition or any protective stop; no game launch; no new owner recording requested; no private evidence committed (the new replay data are run-length encodings of phase and Rune, with no timestamps, images or identifiers). Frozen RC3, S1 and S1b are untouched.

Labels: **recorded** (in the private RC2 or RC3 session files, which the owner supplied), **offline-recording** (measured on the two private recordings, documented earlier), **replay** (the mocked runtime fed the recorded observation structure), **modeled** (a stand-in replaces something that needs images), **assumed**, **unknown**.

## 1. The two original failures

Both are RC2 Kingpin boss fights (Nightmare 1, solo, 2026-11-29). In each the first four activation and cancel pairs were acknowledged (8 of 8) and the fifth activation, due at the start of the boss fight, was never attempted.

| Session          | Recorded sequence after the fourth acknowledged cancel                                                                                                                                                                                                                                | Outcome                                                                                                                                        |
|------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------|
| 1 (`..._010629`) | Preparation 15 s, then the boss fight: phase `unknown` from 12.4 s after the cancel (the preparation-to-combat boundary); HUD suspended 1.51 s **before** the stun was detected; stun detected (ability disabled 0.925); 9 recognized samples among the 69 of the window (60 unknown) | `STOPPED: resume state not verified within 30 seconds`, 30.006 s after the stun; no fifth activation; the owner reports activating by hand     |
| 2 (`..._011847`) | The same preparation, then unknown from the boss start; stun detected (disabled 0.923) about 5.1 s after the unknown onset; 5 recognized samples among 32, never more than one in a row                                                                                               | The owner's manual activation ended the fight; the match-ending latch came 10.989 s after the stun, before the 30 s limit; no fifth activation |

## 2. Root-cause disposition

| Question                                                                   | Disposition                                                                                                                                                                                                                                                                                                                                               |
|----------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Why did the fifth activation never happen in either session?               | **Established (recorded and replay).** The phase was `unknown` for most of the boss window (87% and 84%), so the controller had no combat phase to act on. The runtime acts only on a recognized phase.                                                                                                                                                   |
| Why did session 1 stop with "resume state not verified within 30 seconds"? | **Established (recorded and replay).** After the stun the resume gate needs three identical recognized observations in a row. The longest run was 2 (session 1) and 1 (session 2), so the gate could not pass; the 30 s limit then ended the run. The replay reproduces the intervals to within 0.1 s.                                                    |
| Was the stun the cause?                                                    | **No, not for the failure to recover.** The unknown onset came before the stun (4.6 and 5.1 s) in both sessions. In the replay of session 1 with **no stun at all** the same observations stop the run anyway (`HUD recovery not verified within 30 seconds`). The stun added a second timer; it did not create the blind spot.                           |
| Why was the phase unknown in the boss fight?                               | **Supported offline, not live-confirmed (H4).** On the two private recordings the standard detector recognized the boss phase in 9% of samples; there is no combat banner or wave icon there, and the objective line carries a boss portrait. Kingpin and Capwolf present different pixels to the same templates. Evidence is two clips from another day. |
| Did the stun itself disable the ability or the detector (H1)?              | **Not supported offline** (the F-icon probe stayed classified in 99% of unknown samples). The ability reading after the stun is **not recorded** in either session.                                                                                                                                                                                       |
| Does the stun-recovery logic itself work?                                  | **Exercised only offline** (24 + 24 synthetic tests and the replays). It has **never run on a real stun with recognition working**: in both RC2 sessions recognition prevented it, and in RC3 no stun occurred.                                                                                                                                           |

## 3. Boss-phase recognition versus stun recovery

| Aspect             | Boss-phase recognition                                                                                  | Stun recovery                                                                                                  |
|--------------------|---------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------|
| What it does       | Turns an `unknown` phase into combat when the HUD, the boss panel and the portrait ring are all present | After a stun, waits for three consistent, positively clear observations, then lets the advisor act again, once |
| Where it lives     | `scripts/boss_phase_*`, behind `WAVE_BOSS_PHASE` (default off)                                          | `scripts/stun_recovery.py`, `stun_runtime_policy.py`, `pause_recovery.py`                                      |
| Changed since RC2? | Added in RC3                                                                                            | **Not changed**: byte-identical in RC2, RC3 and the development branch (pinned by a test)                      |
| What it fixes      | The blind spot that starved recovery                                                                    | Nothing: it was never the failing component                                                                    |
| Live evidence      | RC3: 6 upgraded frames in one boss fight, no stun                                                       | None                                                                                                           |

**A successful boss-phase observation without a stun is not a stun-recovery acceptance result.** The RC3 session shows the cue working in one fight (six frames; four real guard rejections; no false combat) and nothing about recovery.

## 4. The frozen RC3 correction and the development branch

- **RC3 scope (51965f6):** one new input to the existing flow. When the standard detector leaves the phase `unknown`, the post-match classifier sees nothing, the F icon is classifiable, the "Phase" word passes at the existing 0.88, the boss-panel outline passes 0.15 and the portrait ring passes 50, the cue upgrades the frame to combat with the classified Rune. Default **off**; the owner turns it on for supervised testing. Plus observation-only `detector_trace.csv` and `storage_trace.csv`. No threshold, timing, recovery or input change.
- **Development branch versus RC3:** the boss files and the three recovery modules are unchanged. The runtime differs by the P0 acknowledgement diagnostics, the pause and closeout stop text, the startup work and the BUG-001 observation rows. None changes the stun or boss decisions (the recovery decision lines and the boss hook are identical; this was checked in the diff).

## 5. What the evidence established, by source

| Source                                                                | Finding                                                                                                                                                                                                                                                                                                                                                   |
|-----------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Session CSVs, RC2 (recorded)                                          | The sequence and intervals above. Unknown share of the boss window 87% and 84%; longest identical recognized run 2 and 1.                                                                                                                                                                                                                                 |
| Replay in the mocked runtime (new, `tests/test_bug002_rc2_replay.py`) | Session 1: HUD suspended 1.5 s before the stun, stop 30.0 s after it, no fifth activation: the recorded outcome. Session 2: the ending latch 11.0 s after the stun, no stop. Session 1 with no stun and with a clear ability throughout: still stops. Nothing here needed the stun.                                                                       |
| Overnight RC2 session, 21 matches (recorded; **new use**)             | Boss windows are mostly short (4 to 8 samples), but of the 5 windows of 12 or more samples, 4 had 58% to 71% unknown and the HUD was suspended in two of them (one recovered after about 13 s). No stun occurred in any of the 22 matches. So the collapse recurs in long boss windows; the stun is rare. Boss identity in those matches is not recorded. |
| Recordings (offline-recording)                                        | 9% recognition in the Kingpin boss window; 98% and 94% (clear and stunned) with the guarded cue, 100% on Capwolf, 0 of 271 false combat frames outside combat.                                                                                                                                                                                            |
| RC3 sessions (recorded)                                               | The cue upgraded 6 frames in one boss fight and rejected 4 transition frames; no stun; cadence unchanged. The boss in that fight is not identified as Kingpin.                                                                                                                                                                                            |
| Modeled correction (new)                                              | With the unknown frames upgraded to combat (Rune ready, then active) by a stand-in, the replay of session 1 recovers (3 consistent observations in 3 s), attempts the fifth activation and has it acknowledged. This shows only that the existing recovery proceeds once recognition is supplied.                                                         |

## 6. Verified versus assumed

| Statement                                                                                                | Status                                                                                          |
|----------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------|
| The runtime acts only on a recognized phase; unknown means no action                                     | Verified (source, tests, replay)                                                                |
| The resume gate needs three identical recognized observations; the recorded boss windows never gave them | Verified (data, replay)                                                                         |
| The 30 s resume limit and the HUD 3 s timer behave as the sessions show                                  | Verified (replay reproduces the intervals within 0.1 s; mutations of both limits are caught)    |
| The stun was not necessary for the stop                                                                  | Verified in the replay; **modeled**, since the real ability readings after the stun are unknown |
| The boss HUD is what defeats the standard detector (H4)                                                  | Supported offline on two recordings; **not live-confirmed**                                     |
| The guarded cue recognizes Kingpin boss frames, stunned or not                                           | Offline on the recordings only; live: one non-Kingpin-identified fight, no stun                 |
| The recovery logic works on a real stun                                                                  | **Unknown**                                                                                     |
| What the ability detector reads during and after a real Kingpin stun                                     | **Unknown** (no scores recorded in RC2; RC3's trace would record them but no stun occurred)     |
| Recovery behaves the same in RC3 and on the development branch as in RC2                                 | Verified (digest-pinned modules; recovery decision lines unchanged)                             |

## 7. Regression coverage

| Failure condition                                                                                                                          | Coverage                                                                                                                                                                      |
|--------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Recovery logic (stun, pending tap, budget, ending wins, focus, pause)                                                                      | `tests/test_stun_recovery.py` (24), `tests/test_stun_runtime_integration.py` (24), `tests/test_pause_recovery.py`                                                             |
| The boss-phase wedge with the setting off, and recovery with it on                                                                         | `tests/test_boss_phase_wiring.py` (11): synthetic frames, a stand-in cue                                                                                                      |
| The cue's own rules, guards and templates                                                                                                  | `tests/test_boss_phase_runtime.py` (24), `test_boss_phase_candidate.py` (18), `test_boss_phase_settings.py` (10)                                                              |
| **The recorded RC2 structure** (HUD suspended before the stun, sparse recognized frames, the 30 s stop, the ending latch before the limit) | **Newly covered**: `tests/test_bug002_rc2_replay.py` (12 tests). The older wedge scenario began with the stun immediately after arming and never had the HUD suspended first. |
| Stop without any stun on the same observations                                                                                             | **Newly covered**                                                                                                                                                             |
| Recovery logic unchanged since RC2                                                                                                         | **New tripwire** (digests of the three modules)                                                                                                                               |
| The real cue on real boss frames                                                                                                           | **Not in CI**: the recordings are private; the experiment scripts reproduce it locally only                                                                                   |
| A real stun under the boss path                                                                                                            | **Uncovered**: the mocked runtime's frames are not images, so only a stand-in is possible                                                                                     |
| A pending tap plus a stun plus an unknown boss phase                                                                                       | **Partly covered** (pending taps in recovery with the standard frames); no combined boss-on case beyond the modeled replay                                                    |

Mutation check of the new tests: six mutations (the 30 s limit, the HUD 3 s timer in two directions, the resume gate needing two or one observation, an unknown observation not resetting the gate) are all caught.

## 8. Remaining deficiencies

1. No live evidence of stun recovery at all, with or without the boss path.
2. The ability readings during and after a real stun are unrecorded (RC2) or unobserved (RC3).
3. The boss-phase cue has been seen live in one fight that is not identified as Kingpin.
4. The real cue cannot be regression-tested in CI (private recordings).
5. The replay reconstructs the stun sample from the log and assumes a clear ability reading afterwards; the first is the logged detection time, the second is the best case for recovery.
6. Only two bosses and two recordings back the offline recognition figures.

## 9. Acceptance requirements still outstanding (for a future live milestone; nothing is requested now)

Supervised RC3 (or later) with `WAVE_BOSS_PHASE` on, on a Kingpin fight in which a stun occurs:
- a `boss_phase` row, and boss-window phase recognition near the offline rate (about 94% to 98%) in `samples.csv` and `detector_trace.csv`;
- `stun_detected` followed by `stun_recovered` within the 30 s limit, with the ability scores in the trace;
- the fifth activation (or the correct next action) attempted and acknowledged after recovery, with no repeat of an unresolved tap;
- the existing negative checks in `docs/RC3_ACCEPTANCE_PLAN.md` section 5 (no combat label on preparation, ending, results, loading, lobby or the shop overlay);
- no new stop reason, and focus-loss, pause and stop behavior unchanged.
A run with the cue working and no stun does not satisfy the stun item.

## 10. Dispositions

| Item                      | Disposition                                                                                                                                                                                                                                                       |
|---------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| RC2 failure 1 (session 1) | Cause of the stop **established offline**: recognition blind spot at the boss start; the stun was not necessary. Underlying visual cause supported (H4), not live-confirmed.                                                                                      |
| RC2 failure 2 (session 2) | Same cause; the stop did not occur only because the match ended first.                                                                                                                                                                                            |
| BUG-002                   | **Open.** The recognition correction exists in RC3 (default off) and is validated offline; stun recovery has no live acceptance; the recovery code is unchanged and was never the failing component. No candidate, input or protective-stop change was made here. |
