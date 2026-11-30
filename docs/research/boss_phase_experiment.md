# BUG-002 — Boss-phase recognition experiment

Status: **offline experiment and prototype.** Superseded for integration purposes by docs/research/boss_phase_guard.md, which adds the combat-specific guard PM required (the Phase word alone is present during preparation) and integrates the guarded path behind the default-off setting WAVE_BOSS_PHASE. The text-only candidate described below is not integrated. Evidence label: offline recognition testing on the development machine against two private recordings (aggregates only are recorded). Not Windows acceptance.

Code: `scripts/boss_phase_candidate.py` (prototype), `tests/test_boss_phase_candidate.py` (18 synthetic tests), `docs/research/boss_phase_experiment.py` (reproduces every number below from the recordings and the two timeline CSVs).

## 1. Question

Can a recognition cue that does not depend on the boss portrait or boss name restore phase recognition in the boss phase, without lowering any global threshold, without false positives on other screens, and without blurring the difference between gameplay phase and ability availability?

## 2. What the images showed

Every gameplay screen shows the objective line "Phase (n/5): <objective>" at the top left, including preparation. Only the icon to the left of the word changes (a wave icon in normal waves, a boss portrait in the boss phase) and the text after the colon. The line is absent after the fight. The existing header template is 58x20 pixels, mostly the icon fragment (its columns 0 to 15) plus the tops of the letters, which is why a boss portrait breaks it. The word "Phase" itself is identical in every wave and for every boss.

## 3. Candidate

A cue that matches only the word "Phase" (a 50x17 pixel region at 1920x1080), taking the better of two text segmentations:

- the existing brightness mask (`light_text`), and
- a local-contrast mask (bright pixels that are also clearly brighter than their surroundings), which ignores bright, colourful backgrounds.

The score is a normalized correlation against a consensus template, with the existing 0.88 header threshold unchanged. The combination rule only ever upgrades an **unknown** phase to **combat**, requires a classifiable F icon, and returns every other baseline result untouched (preparation, ending, victory, post-match, and combat itself).

Alternatives tried on the same clips (cross-clip recall at 0.88; first number template from Capwolf evaluated on Kingpin, second the reverse):

| Segmentation                              | Kingpin boss frames | Capwolf frames |
|-------------------------------------------|---------------------|----------------|
| Existing brightness mask                  | 64%                 | 100%           |
| Brightness and low saturation (< 90)      | 65%                 | 100%           |
| Brightness and low saturation (< 60)      | 56%                 | 77%            |
| White only (min channel > 170, spread < 45) | 58%               | 73%            |
| Grey > 200                                | 65%                 | 77%            |
| Local contrast                            | 96%                 | 80%            |
| **Better of brightness and local contrast** | **98%**           | **100%**       |

The white-only idea, which seemed natural, was worse. The failures of the brightness mask come from a large animated billboard behind the HUD: its multicolour stripes count as text.

## 4. Results (independent splits: a template built from one clip, evaluated on the other)

Ground truth is by clip time from visual inspection and the unambiguous banners; boundary samples are excluded and listed in section 5.

| Class                         | Samples | Baseline combat | Candidate combat |
|-------------------------------|---------|-----------------|------------------|
| Kingpin boss, ability clear   | 48      | 4 (8%)          | 47 (98%)         |
| Kingpin boss, ability blocked | 32      | 3 (9%)          | 30 (94%)         |
| Capwolf boss                  | 11      | 3 (27%)         | 11 (100%)        |
| Normal wave combat            | 19      | 19 (100%)       | 19 (100%)        |
| Match-ending banner           | 40      | 0               | 0                |
| Post-match, loading           | 175     | 0               | 0                |
| Preparation                   | 56      | 0               | 0                |

- Kingpin boss window (13.25 to 53.25 s): phase recognised in **7 of 80** samples at baseline and **77 of 80** with the candidate.
- Recovery-gate analogue (three identical recognised phase and Rune observations with the ability clear): longest run **1 to 11**, satisfactions **0 to 7**. The baseline reproduces the RC2 wedge.
- The two classes the candidate is not supposed to change did not change: it altered the baseline phase on **0 of 271** frames outside true combat (97 in the Kingpin clip, 174 in the Capwolf clip).

## 5. False-positive analysis, and where it is thin

- **Cue on frames without the HUD** (post-match, results, summary, loading): maximum **0.246** against a 0.88 threshold, so the cue has a large margin on those screens.
- **The cue cannot tell preparation, ending and combat apart.** It scores 0.83 to 0.98 on all HUD-bearing screens. Safety on those screens comes entirely from the existing, earlier checks. Their margins in these clips: the preparation banner's lowest score is **0.839** (Kingpin clip) and **0.858** (Capwolf clip) against a 0.78 requirement, a margin of only about 0.06 to 0.08, and the ending banner's lowest is **0.953** and **0.981** against 0.90. The preparation banner is the thinnest protection: if that banner fades or animates below 0.78 while the HUD is up, the candidate would label the frame combat.
- **Boundary samples** (excluded from the scores, so reported here): at 13.0 s and 53.5 s in the Kingpin clip and 9.5 s and 25.0 s in the Capwolf clip, the baseline says unknown and the candidate says combat. At 13.0 s, 25.0 s and 53.5 s combat is visually the correct reading; at 9.5 s it is the last frame before the next preparation banner.
- **Negatives are limited** to post-match, results, loading and the match-ending banner. Not covered: lobby, hero selection, menus, the blessing shop overlay, other maps and other languages.

## 6. Gameplay phase versus ability availability

The cue returns a phase only, and `apply_candidate` has no ability input. The Rune state continues to come from the F-icon classifier, and stun detection still comes from the ability detector. In the Kingpin clip the candidate recognised phase in 94% of blocked frames, so a stun is now visible to the runtime as "combat, ability blocked" instead of "unknown", which is the situation the existing stun-recovery logic was built for. The F icon in a stun reads as a cooldown colour; that existing misreading is unchanged.

## 7. Cost

About 0.1 to 0.25 ms per frame for the cue on the development machine (0.082 ms in the scratch version, 0.242 ms for the committed module in the last run, which varies with load), against roughly 2 ms for `detect()` and about 20 ms for the full recognition work. It would run only when the baseline phase is unknown. That is about 0.05% of the 0.5 s tick.

## 8. Recorded-timeline replay (mocked runtime)

Each clip's per-frame timeline was fed through the existing mocked-runtime fixture with the baseline phase and with the candidate phase. The Kingpin baseline reproduces the RC2 terminal state, `STOPPED: resume state not verified within 30 seconds`. With the candidate the run gets past that wedge. **This does not show end-to-end correctness:** a recording cannot react to the bot's own key presses, so the candidate run ends later in an acknowledgement timeout that is an artifact of replay.

## 9. Limitations

1. **Two clips, two bosses, one day.** The cross-clip protocol keeps each template away from its own test frames, but both clips were used to choose the box, the segmentation and the combination, so the numbers are optimistic. Seven segmentations were compared on the same clips.
2. **Small templates.** Each is a consensus of five frames from one clip. A production template should use more frames, including frames from other maps and bosses.
3. **Ground truth** is by time segment, from the HUD and banners; it is partly derived from the same detectors that are being compared.
4. **Fixed pixel geometry**, like every existing template: 1920x1080, the default HUD scale, English text. Other resolutions are resized to 1920x1080 before matching, which is untested for this cue.
5. **No live evidence** and no data for the RC2 sessions' own frames.
6. **The strip is shown in preparation too,** so the cue by itself would mislabel a preparation frame whose banner fails.

## 10. Recommendation

**The candidate is suitable for a controlled runtime integration, not for an unreviewed one.** It removes the measured wedge on both bosses, adds nothing outside true combat on 271 frames, and costs little. The remaining uncertainty is generalisation, and the preparation-banner margin.

Proposed integration (not done; needs PM review):
- Add the cue after `detect()` and only when the baseline phase is unknown and the F icon is classifiable; upgrade to combat with the classified Rune. Keep every existing route.
- Gate it behind a setting, so it can be switched off without a new build, and log the cue score in the detector trace so live frames can confirm or refute this evidence.
- Embed the template as constants, built from more frames than these experiments used, and have `wave-check` import it.

Proposed regression plan:
1. Unit tests (done) plus tests on the embedded template.
2. Behaviour equivalence: with the setting off, identical decisions to today; with it on, identical decisions on every frame whose baseline phase is already known (a property test over the integration fixture's scenarios).
3. Numbers-only recorded-timeline fixtures derived from the clips (per-frame scores and labels, no images) replayed through the mocked runtime, with the replay limitation stated.
4. A margin check on the preparation banner: require a recorded minimum above 0.78 by a stated margin on new recordings, or add a second guard for preparation.
5. Gaming-PC acceptance: a Kingpin session and a Capwolf session with the trace returned; phase recognition in the boss phase at the offline rate or better; no new aborts; no activation during preparation; stun episodes handled by the existing recovery. Also sessions that include lobby, hero selection, the shop overlay and loading, where the trace must show no false combat.

Decisions required before integration: whether to integrate for RC3 at all; the preparation-banner guard; whether the setting defaults on; whether more recordings can be provided first.
