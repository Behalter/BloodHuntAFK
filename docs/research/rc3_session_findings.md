# RC3 gaming-PC sessions: findings reproduced from the CSVs

Evidence label: **gaming-PC session data, analysed offline on the development machine** (the two private session folders as supplied by the owner; only times, scores and counts are recorded here). Frozen RC3 candidate: source `51965f6`. The scripts are `rc3_session_analysis.py` and `rc3_session_overlay_analysis.py` in this folder.

Sessions: `…_145355_622` (session 1: 243 samples, 10 actions, 60 trace rows) and `…_145814_239` (session 2: 1,610 samples, 123 actions, 280 trace rows). `WAVE_BOSS_PHASE` was on in both sessions (the boss columns are filled in 1 trace row of session 1 and 28 of session 2).

## A. Cancel aborted by the shop overlay: reproduced

| Event                                               | Time (s)   |
|-----------------------------------------------------|------------|
| Activation acknowledged                             | 105.214    |
| Cancel tap                                          | 119.390 (14.176 s after the activation acknowledgement) |
| Rune still active                                   | 119.620, 120.121 |
| First cooldown frame                                | 120.621 (1.231 s after the tap, 15.407 s after the activation acknowledgement) |
| `blessing_shop` overlay                             | 121.122 (1.732 s after the tap; the 3 s deadline had not expired) |
| `unacknowledged` row and `terminated`               | 121.183 / 121.184 |

- The rule that fired is the one documented in `docs/proposals/overlay_pending_acknowledgement.md` (two consecutive expected observations; the overlay check runs first). The timeline matches it to the second, with the acknowledgement one observation short.
- The same session's earlier cancel behaved the same way: tap 88.372, first cooldown 89.594 (1.222 s later), acknowledged 90.167. The 1.22 to 1.23 s tap-to-cooldown latency is therefore repeatable, and a cooldown only 15.4 s after the activation acknowledgement is far inside the 60 s duration. Both support a cancel-related transition. **Neither proves delivery causation**, and the overlay hid the Rune afterwards.
- **How often does the overlay appear?** In session 1 it appeared in three episodes: 74.6 to 75.1 s (5.0 s into a combat phase), 93.1 to 95.1 s (5.5 s into a preparation phase) and 121.1 s (2.5 s into a preparation phase). Only the last overlapped a pending tap. In session 2 it appeared **zero times in 805 s** (15 preparation phases). That is not what a game that opens the shop automatically every preparation would produce. **The owner has since confirmed opening the Arcana Store by hand during testing**, so Finding A is classified as an operator-triggered shop-overlay interruption, not unsolicited game behavior (PM decision, 2026-11-30).
- **Are the existing diagnostics sufficient?** They were sufficient to reconstruct what the bot observed (`samples.csv`) but not to name the cause from `actions.csv`, which gave one text for three causes, nor the streak. They cannot say what happened under the overlay or prove the cancel landed. P0 (below) closes the first two gaps; the last two are inherent.

## B. Boss-phase path worked: reproduced

- Six `boss_applied = 1` rows at 247.691, 248.191, 248.692, 249.192, 249.692 and 250.193 s. Phase cue 0.9636 in all six; boss panel 0.4630 to 0.4664; portrait ring 105.25 to 106.75. Thresholds are 0.88, 0.15 and 50.
- The standard detector held combat at 245.2 to 247.2 s, lost it for these six frames, and the match-ending banner followed at 250.693 s. The path therefore bridged the last 2.5 s of the fight. No stun occurred, so this is **not** a stun-recovery result.
- The single `boss_phase` row is at 247.865 s, inside that fight. Two matches completed with automatic replay (match completions at 280.163 s and 569.339 s, replays acknowledged); the third match ended by operator stop at 805.087 s.
- **Four real guard rejections** (the cue passed, the panel did not), each a single unknown frame: three between preparation and combat in session 2 at 244.688 s (cue 0.9636, panel 0.0039), 536.357 s (0.9693, 0.0132) and 775.987 s (0.9632, 0.0544), and one in the middle of combat in session 1 at 104.107 s (0.9694, 0.0221). The 0.15 panel threshold rejected all four with a wide margin. A text-only cue would have labelled them combat; for the three transition frames that is the screen the guard exists for, and for the mid-combat flicker it is the same result the standard detector gives, since the path only recovers boss fights. The three `unknown_run` triggers at 262.2, 549.9 and 790.0 s are post-match frames with the cue at 0.000, so nothing there approached the thresholds.
- **Limits.** The trace holds only the 28 frames around its triggers, so it cannot show that no other frame was ever upgraded; the `actions.csv` row marks only the first upgrade. In the trace the `raw_phase` column holds the phase after any upgrade, so a row's pre-upgrade phase must be read from `boss_applied`. One boss fight and no stun were seen.

## C. Cadence: reproduced

| Session | Samples | Median interval | Maximum | Intervals above 0.6 s |
|---------|---------|-----------------|---------|-----------------------|
| 1       | 243     | 0.500 s         | 0.510 s | 0                     |
| 2       | 1,610   | 0.500 s         | 0.501 s | 0                     |

Both are inside the 0.6 s acceptance limit and match the RC2 cadence (median 0.500 s, maximum 0.504 s).

## P0: diagnostic-only change to acknowledgement aborts

Approved by PM and implemented separately from this analysis. Abort conditions, decisions and inputs are unchanged. The three aborts now keep their exact legacy phrase and add a bracketed field list, for example for the RC3 timeline:

`ABORTED: acknowledgement timeout or phase/overlay change. [cause=overlay; intent=cancel; streak=1/2; age=2.50s; now=blessing_shop/unknown; prev=preparation/cooldown; before=active; expect=cooldown|ready; phase=preparation]`

(That example comes from the scripted mocked timeline, whose frame spacing differs from the real session's, hence its age.) See `tests/test_ack_diagnostics.py`: a golden snapshot taken from the runtime before the change shows identical inputs, clicks, action and sample rows, counters and timings over 26 scenarios.
