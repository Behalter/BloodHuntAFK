# Original core-defect evidence: BUG-005, BUG-003 and BUG-004

Written 2026-12-01 on the development machine, starting HEAD `ce95919373f186787a678bb0c02b6881c7e833e1`. Evidence label: **gaming-PC session data (RC2), analysed offline** from the seven original session folders the owner copied from the gaming PC. Only `actions.csv` and `samples.csv` exist in each folder (no console log, no trace file, no images). The originals were read in place and not modified; nothing from them is committed. Every number below is reproduced by `docs/research/core_defect_evidence_analysis.py <folder>`, which prints aggregates only. Documentation change only: no runtime, controller or protective-stop change.

The two RC2 Kingpin sessions in the folder (`_010629_848`, `_011847_869`) are byte-identical (SHA-256) to the copies already analysed.

## 1. The seven folders

| Folder                             | What it is                                                                                              | Last record                                                                               |
|------------------------------------|---------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------|
| `wave_session_20261129_004539_422` | Stage 4A startup stop                                                                                   | 13.872 s, `ABORTED: operator stop.`                                                       |
| `wave_session_20261129_004834_344` | **Stage 4B: BUG-003**                                                                                   | 108.446 s, `STOPPED: pre-pause Rune tap unresolved; no automatic retry.`                  |
| `wave_session_20261129_005308_587` | Stage 4C focus loss                                                                                     | 81.602 s, `ABORTED: focus loss.`                                                          |
| `wave_session_20261129_010629_848` | RC2 Kingpin session 1 (BUG-002)                                                                         | 311.297 s, `STOPPED: resume state not verified within 30 seconds.`                        |
| `wave_session_20261129_011847_869` | RC2 Kingpin session 2 (BUG-002)                                                                         | 300.272 s, `ABORTED: focus or geometry changed during capture.`                           |
| `wave_session_20261129_013446_374` | **Third RC2 session: BUG-004**                                                                          | 336.434 s, `STOPPED: storage warning after launch, repeat routine, or smelting disabled.` |
| `wave_session_20261129_021445_245` | **Overnight session: BUG-005** (started 02:14:45 local per the folder name; 22 matches; 15,204 samples) | 7606.365 s, `STOPPED: closeout timeout; no further input.`                                |

## 2. BUG-005: closeout timeout in match 22

**Session:** `wave_session_20261129_021445_245`. **Files examined:** `actions.csv` (1,041 rows), `samples.csv` (15,204 rows). Match 22 spans 5,429.8 s to 7,606.4 s (about 03:45:14 to 04:21:31 local, derived from the folder name).

### 2.1 Timeline of match 22

| Time (s)            | Observation                                                                                                                                                                                                           |
|---------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 5,429.8             | Rune controller armed                                                                                                                                                                                                 |
| 5,443.97 to 5,562.9 | Seven activate or cancel taps, all acknowledged                                                                                                                                                                       |
| 5,690.98            | `long_wave_activate` attempted and acknowledged. **Last Rune action of the match.**                                                                                                                                   |
| 5,690 to 5,808      | Rune active; then cooldown to 5,816.5 s; then `combat` with the Rune **ready** from 5,817.0 s                                                                                                                         |
| 5,817.0 to 7,498.2  | 3,361 consecutive samples (1,681 s) of `combat`, Rune ready, nothing else. No Rune action, no phase change.                                                                                                           |
| 7,498.7 to 7,515.7  | 35 samples (17 s) of `unknown`, no markers (`no_positive_classification`). `hud_suspended` logged at 7,501.8 s.                                                                                                       |
| 7,516.2 to 7,525.2  | `mvp` screen in three bursts (4, 5 and 8 samples) separated by single `unknown` samples. `input_disabled` at 7,516.30 s: "match ending/results evidence". **Closeout starts here.**                                   |
| 7,525.7 to 7,526.2  | 2 `unknown` samples                                                                                                                                                                                                   |
| 7,526.7 to 7,606.3  | **160 consecutive samples (80 s): raw screen `unknown`, marker `acquired` only, reason `unresolved_screen_markers`.** The skip control scores 1.000 in every `nav_evidence` row (17 rows), `victory=False` in all 17. |
| 7,606.365           | `STOPPED: closeout timeout; no further input.` (90.06 s after the closeout began)                                                                                                                                     |

### 2.2 Verified findings

1. **The stop is the existing timeout, working as written.** The closeout began at 7,516.302 s and the stop came 90.06 s later. The runtime never saw a victory banner, a `victory_header` marker or a summary, so `victory` stayed false and no SPACE or replay was allowed. No input was sent after the closeout began.
2. **The screen the runtime held on was a progression-type screen without its victory header.** The `acquired` marker appears on the progression screen of every victory (43 of 43 `acquired` samples in matches 1 to 21 also carry `victory_header`); here it appears alone. The skip control scored 1.000, the same score at which the bot pressed SPACE in the normal closeouts (the first SPACE of match 1 was at skip score 1.000, the second at 0.999).
3. **Matches 1 to 21 give a very regular victory closeout.** In all 21: the `match_ending` phase was classified for 20 or 21 samples; `victory_banner` for 3 to 5 samples; `victory_seen` 13.5 to 14.5 s after `input_disabled`; `match_complete` 32.9 to 36.4 s after; and **411 of 411** results, progression and summary samples carried `victory_header`. `unresolved_screen_markers` occurred **0 times in 10,854 samples** of matches 1 to 21 and 160 times in match 22.
4. **Match 22 is abnormal before the closeout.** Armed to `input_disabled` took 2,086.5 s against 114.6 to 243.7 s for the other 21. Its longest continuous combat run was 1,936 s; in matches 1 to 21 it was 10 to 49.5 s. After the last Rune action at 5,690.98 s there was no action for 1,810 s.
5. **The timing of the end is the normal one.** From the first unclassified frame after combat (HUD loss at 7,498.7 s) to the first `mvp` frame is 17.5 s. In matches 1, 20 and 21 the time from the `match_ending` onset to the first `mvp` frame is 16.5 to 17 s.
6. **No match-ending banner and no victory banner were classified in match 22.** In all 21 earlier matches both were.

### 2.3 Missed victory marker versus defeat or draw

**The recorded files do not establish which.** What bears on each, stated without choosing:

| Hypothesis                                                                                    | What supports it                                                                                                                                                              | What counts against it                                                                                                                                                                                                                                      |
|-----------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Victory markers were missed                                                                   | The end-of-match timing is the normal 17 to 17.5 s; the post-MVP screen type and skip score match what a victory shows at the moment SPACE is pressed.                        | It needs three independent recognitions to fail in one match: the match-ending phase, the victory banner and the `victory_header` marker. They failed 0 of 21, 0 of 21 and 0 of 411 times in the other matches. It does not explain the 1,936 s combat run. |
| The match did not end in an ordinary victory (defeat, draw, time-out or another presentation) | Every victory element is absent, not one; the match was abnormal for 28 minutes before; the extra `acquired` screen looks like a progression screen without a victory header. | No defeat, draw or time-out screen has ever been recorded here, so nothing shows what one looks like or that the classifier would miss all of it. The `acquired` marker is not specific to victories.                                                       |

The weight of the recorded evidence is against an ordinary victory sequence with a single missed marker, but it cannot say whether the match was a defeat, a draw, a time-out or a victory shown differently. **The root cause of the missing victory is not established.** What is established is the mechanism of the stop, the abnormal length of the match, and the exact point where the observations diverge from all 21 victories.

### 2.4 Remaining uncertainties and owner evidence

- What the game showed at about 04:19 to 04:21 on 2026-11-29, and whether match 22 was won. Needed: the owner's recollection, or the game's own match history or result record for that match if it exists.
- Why the final combat lasted about 28 minutes with no action (a boss that did not die, a stuck state, the owner away). Needed: anything the owner recalls; nothing else exists in the files.
- A reference screenshot of a defeat or draw result, if the owner can obtain one without gameplay (for example from the game's history or a past capture).

## 3. BUG-003: stage-4B pause and resume

**Session:** `wave_session_20261129_004834_344`. **Files examined:** `actions.csv` (8 rows), `samples.csv` (181 rows).

### 3.1 Timeline

| Time (s)           | Observation                                                                                          |
|--------------------|------------------------------------------------------------------------------------------------------|
| 62.627             | Armed                                                                                                |
| 76.835 / 77.648    | Activate attempted and acknowledged (combat, Rune ready then active)                                 |
| 77.06 to 86.57     | `combat`, Rune active (20 samples)                                                                   |
| 87.069 to 88.570   | `preparation`, Rune **active** (4 samples). The preparation phase began at 87.069 s.                 |
| 87.834             | **Cancel attempted** (in preparation, Rune still active; expected after a cancel: cooldown or ready) |
| 88.883             | Operator pause. The next sample is 18.81 s after the last one before it.                             |
| 107.377            | Resume                                                                                               |
| 107.379 to 108.380 | Three fresh stable observations: **`combat`, Rune `ready`**                                          |
| 108.445 / 108.446  | `unacknowledged` and `STOPPED: pre-pause Rune tap unresolved; no automatic retry.`                   |

### 3.2 Verified findings

- **The reconciliation condition that stopped the run was the phase condition.** The existing rule keeps a pending tap only if the resumed phase equals the tap's phase **and** the Rune is in the expected state. The tap was sent in `preparation`; the resumed phase was `combat`. The Rune state, `ready`, **was** in the expected set (cooldown or ready), so the Rune condition was met and the phase condition was not. (The script prints both conditions.)
- **The pause spanned the end of the preparation phase.** Preparation began at 87.069 s and the pause lasted from 88.883 s to 107.377 s (18.49 s). Preparation phases lasted 14.5 to 15.0 s elsewhere, so it ended during the pause and the next wave's combat had begun by the resume.
- **The cancel very likely took effect.** The Rune was active from about 77 s; it was **ready** at 107.4 s. In the overnight session the Rune stays active for about 118 s and then spends about 9 s in cooldown. An uncancelled Rune would still have been active at 107.4 s. This is an inference; it cannot exclude an operator keypress during the pause, since the log records only the bot's input.
- So the protective stop fired on a tap that probably had been delivered, because the runtime cannot tell a delivered tap from an undelivered one once the phase has changed. The mocked-runtime reproduction (`tests/test_bug003_owner_timeline.py`, resumed in the next phase) matches this log in every count.

### 3.3 Remaining uncertainties

- The stun detector's reading on the resumed frames is not recorded (RC2 has no trace file), so which guard conditions of the unapplied proposal would hold cannot be checked from this session. The phase-difference case would be retired under the proposal if the ability read clear.
- Whether the owner pressed anything during the pause.

**Root cause of the stop: established** at the level of the reconciliation condition (a phase change across an 18.5 s pause). No further owner evidence is needed for it.

## 4. BUG-004: third RC2 session and the smelting routine

**Session:** `wave_session_20261129_013446_374`. **Files examined:** `actions.csv` (48 rows), `samples.csv` (619 rows). There is no console log in the folder.

### 4.1 Timeline

| Time (s)           | Level            | Observation                                                                                                                                                                                        |
|--------------------|------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 48.125             | Attempted        | Armed; nine Rune taps in total (activate or cancel); 8 acknowledged, 1 unacknowledged (the final activation at 272.49 s, with the match ending at 273.27 s). Matches the owner's count of 9 and 8. |
| 273.271 to 306.286 | Observed         | Normal victory closeout: victory banner, MVP, results, progression, final summary                                                                                                                  |
| 300.820 / 304.296  | Attempted        | SPACE twice (skip scores 1.000 and 0.999)                                                                                                                                                          |
| 307.209 / 307.210  | Attempted        | `match_complete`, then the replay (One More Round) click                                                                                                                                           |
| 306.232 to 308.211 | Observed         | `final_summary` with the victory header (last sample before the routine)                                                                                                                           |
| 308.275            | Attempted        | `storage_full` routine begins ("original profile sequence; rating=6700")                                                                                                                           |
| 308.211 to 335.891 | **Not recorded** | **A 27.68 s hole in `samples.csv`**: the routine runs blocking, so no screen was sampled during the 13 steps                                                                                       |
| 335.891            | Attempted        | `sequence_done` ("waiting for next-match recognition"): the 13 steps' inputs were all sent                                                                                                         |
| 335.891 to 336.391 | Observed         | Two `unknown` samples, no classification                                                                                                                                                           |
| 336.434            | Observed         | `STOPPED: storage warning after launch, repeat routine, or smelting disabled.` The storage-full warning template matched on a fresh frame 0.54 s after `sequence_done`.                            |

### 4.2 Attempted, observed and confirmed

| Level                                            | Established by these files                                                                                                                                                                    |
|--------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Attempted                                        | All 13 steps were sent over 27.6 s (308.275 to 335.891 s). `run_guarded` returned True.                                                                                                       |
| Observed interface state                         | The warning template was matched within 0.54 s of the last step. Nothing between 308.2 s and 335.9 s was sampled, so no screen during the routine was observed, including the rewards screen. |
| Confirmed (a smelt executed, or space was freed) | **Nothing.** The owner's report that the gear was still present is not in these files.                                                                                                        |

### 4.3 Verified findings and uncertainties

- The warning was present (or present again) immediately after the final step. That fits the earlier inference that storage was still full when the routine ended; it does not say why.
- **Not established:** which step failed, whether any smelt ran, whether the warning was visible during the routine, and whether the 0.54 s match was the same popup that started the routine. The step-level numbers do not exist for RC2 (`storage_trace.csv` came later, in RC3).
- **Root cause: not established.** The files bound the problem to the interval 308.2 to 335.9 s, which they do not cover.

### 4.4 Remaining owner evidence

- The console log lines for the 13 steps of this run (the clicked coordinates and any warnings).
- The screens listed in `docs/research/bug004_postcondition_design.md`, section 6 (forge after SELECT ALL; smelt confirmation popup with and without the "contains Legendary gear" variant; the rewards screen after a smelt; the forge after a successful smelt; the filter with a rating that matches nothing) and the `routine check` result for the current profile.
- A `storage_trace.csv` from an RC3, S1 or S1b session on a day a storage-full warning occurs.

## 5. Updated dispositions

| Defect  | Original root cause established?                                                                                                                                           | Disposition                                                                                                                                                                                                                                                                                             |
|---------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| BUG-003 | **Yes**, for the stop: the phase condition failed after an 18.5 s pause that spanned the end of preparation; the Rune condition was met and the cancel very likely landed. | **Open** as a usability and accuracy question. The stop is the designed protective behavior and is unchanged. The decision between keeping it and applying the retained proposal is the PM's; the evidence now supports the proposal's premise for this log. Diagnostics (option B) are on the branch.  |
| BUG-005 | The **mechanism**: yes. The **cause of the missing victory**: no.                                                                                                          | **Open.** Match 22 diverges from all 21 victories at every victory element and was abnormal for 28 minutes before. Defeat, draw, time-out and a missed marker cannot be separated from the files. The 90 s timeout and the stop are unchanged. Needs the owner's recollection or a match result record. |
| BUG-004 | **No.**                                                                                                                                                                    | **Open.** Attempted and observed are separated; nothing confirms a smelt. The files stop 27.7 s short of the evidence needed (the routine itself was not sampled). Needs the console lines, the reference screens and a live trace.                                                                     |
