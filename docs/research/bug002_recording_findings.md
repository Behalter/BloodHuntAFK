# BUG-002 — Findings from the two original recordings

Evidence label: **offline recognition testing on the development machine** (recordings are private and not in the repo; only aggregate numbers appear here). This is not Windows acceptance and not a live-session result.

Scripts: `bug002_video_timeline.py` (runs the shipped detectors at 2 Hz, the runtime tick rate) and `bug002_video_stats.py`.

## 1. What the recordings are

| Clip       | Duration | Content                                                                          |
|------------|----------|----------------------------------------------------------------------------------|
| Primary    | about 90 s, 1920x1080 | Kingpin boss phase, six or seven stun episodes, victory and results |
| Comparison | about 104 s, 1920x1080 | A normal wave, then a Capwolf boss phase with no stun, then results  |

Both objective lines read "Phase (5/5): Defeat <boss>", so the boss fight is the fifth and final phase. This matches the RC2 sessions, where the HUD became unknown at the fifth wave's start.

## 2. Verified observations

1. **Preparation to combat in the primary clip.** At 0 to 13 s the "KINGPIN INCOMING" banner is shown and phase is recognised in 26 of 26 samples. At 13.0 s the banner disappears and combat starts, but the screen has no combat title banner, no wave icon, and the boss health bar only appears at about 14 s. Phase recognition then collapses.
2. **Recognition collapses in the boss phase, with or without stun.** From 13.0 to 53.5 s (81 samples) phase is recognised in 7, or 9 percent. It is 8 percent while the ability reads clear and 9 percent while it reads blocked, so the stun is not what suppresses it.
3. **No generic combat route works for the boss phase.** In that window the combat banner never reaches its 0.86 threshold, and the "Phase" header route never reaches 0.88. Only the boss-objective route fires, in 7 of the 80 samples where the boss bar is visible. Its score has median 0.843 and maximum 0.932 against a 0.90 threshold, so it hovers just under the line.
4. **The comparison clip shows the same weakness without any stun.** In its boss-bar segment (25 to 31 s) phase is recognised in 3 of 12 samples, while the same clip's normal wave before it is recognised in 49 of 50 samples. The header score is 0.92 to 0.95 in the normal wave's combat samples (19 samples) and 0.60 to 0.67 in the boss segment.
5. **The F-icon classification is not the cause.** In 73 of the 74 unknown-phase samples the F-icon probe still returns a clear state (ready, active or cooldown). This argues against H1.
6. **The recovery gate could never have passed.** The three-in-a-row clear gate was satisfied 0 times in the whole Kingpin boss fight (longest qualifying run: 1 sample). That matches the RC2 outcome: recovery pending, then a 30 s timeout with no fifth activation.
7. **What the detector reads at the top left.** The objective line is "Phase (5/5): Defeat KINGPIN" with a boss portrait at its left, where normal waves show a generic wave icon. The header route's region includes that icon, and the boss-objective route's region includes the portrait and the first letters of the boss name. Kingpin and Capwolf therefore present different pixels to the same templates.
8. **Stun onset.** In the primary clip the whole ability bar switches from normal to disabled (red, with a prohibition mark on E, F and Q) between two consecutive samples, 17.0 s and 17.5 s. The detector's first blocked reading is the first sample in the stun, so the detector shows no lag here beyond the 0.5 s sampling interval. Seven blocked episodes of about 0.5 to 4 s occur between 17.5 and 52 s.
9. **The unknown onset precedes the first stun reading in the recording too.** Phase becomes unknown at 13.0 s and the first stun is at 17.5 s, a gap of about 4.5 s. In the RC2 sessions the same gap was 4.58 s and 5.07 s.

## 3. Hypotheses

| Hypothesis                                                          | Verdict from these recordings                                                           |
|---------------------------------------------------------------------|------------------------------------------------------------------------------------------|
| H1: stun overlay lowers the F-icon colour match                     | Not supported: the probe stays classified in 99 percent of unknown-phase samples        |
| H2: header or objective occluded                                    | Partly supported: screen effects lower the objective score, but the header never reaches threshold even in clean frames |
| H3: combat banner is brief, so only the header route is available   | Refined: in the boss phase there is no combat banner at all, and the header route also fails |
| H4: boss-phase HUD differs from the calibration; stun is not the initiating cause | Strongly supported by items 1 to 4, 7 and 9 |

Preserving the PM instruction: H1 to H4 stay on record until live evidence agrees. This is strong support, not live confirmation.

## 4. What cannot be established

- **Time correlation with the RC2 logs.** The recordings are from a different day and cannot be synchronised to the RC2 `samples.csv` timestamps. The comparison with the RC2 sessions is qualitative (same phase, same ordering, a similar 4.5 to 5 s gap).
- **Whether the live RC2 frames behave like these two recordings.** Two clips and one session each of Kingpin and Capwolf are a small, correlated sample.
- **The calibration source.** Which recording the boss-objective template was calibrated from is not confirmed. The difference between Capwolf (scores 0.885 to 0.965) and Kingpin (median 0.843) fits a boss-specific template, but that is an inference.
- **Sampling.** Findings use 2 Hz samples, so stun onset is bracketed to a 0.5 s interval.

## 5. Consequences

- The RC3 detector trace stays in the build. It will confirm on live frames which route scores fall short, and it supplies the Kingpin numbers needed before any recognition change.
- A candidate recognition change would be to avoid reading the portrait and boss-name pixels (for example, matching only the word "Phase" and the "(5/5)" counter). It would change recognition and therefore needs its own offline test on these clips, PM approval, and live acceptance. It is not proposed for implementation here.
- No thresholds, timings or recovery logic were changed.
