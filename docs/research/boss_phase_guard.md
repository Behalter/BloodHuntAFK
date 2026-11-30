# BUG-002 — Combat-specific guard for the boss-phase cue

Status: **guard validated offline; integrated behind a default-OFF setting (`WAVE_BOSS_PHASE`) for supervised RC3 testing.** Evidence label: offline recognition testing on the development machine against two private recordings, plus mocked-runtime integration tests. Not Windows acceptance. Only aggregates are recorded here.

Code: `scripts/boss_phase_guard.py` (guard cues), `scripts/boss_phase_runtime.py` (the runtime orchestrator), `scripts/boss_phase_templates.py` (embedded templates, generated), the wiring in `bloodhunt/wave_runtime.py`. Reproduction: `docs/research/boss_phase_guard_experiment.py`, `boss_phase_integration_check.py`, `build_boss_phase_templates.py`. Tests: `tests/test_boss_phase_runtime.py` (24), `test_boss_phase_wiring.py` (11), `test_boss_phase_settings.py` (10).

## 1. The problem PM identified

The "Phase" word is shown during preparation as well as combat, so the text cue alone only says the gameplay HUD is up. The guard must separate boss combat from preparation **without depending on the preparation banner staying above its threshold**.

I tested this directly rather than assuming it. In real frames I faded the preparation banner (and, separately, the match-ending banner) to 50%, 25% and 0% and ran the real `detect()`. Results for the **text-only** candidate on those frames:

| Banner state                              | Preparation frames labelled combat (Kingpin / Capwolf clip) | Ending frames labelled combat |
|-------------------------------------------|-------------------------------------------------------------|-------------------------------|
| Untouched (banner score 0.84 / 0.86 min)  | 0 / 0                                                       | 0 / 0                         |
| Faded to 25% or less (banner score 0.00)  | **26 of 26 / 30 of 30**                                     | 20 of 20 / 20 of 20 (from 50%) |

So the PM's concern is confirmed: with a weak or missing banner the text-only candidate labels **every** preparation and ending frame as combat.

## 2. Candidate guards, measured

A guard should be present in every boss-combat frame and absent from every other frame. Measured on both recordings (boss frames: Kingpin 80, Capwolf 11):

| Guard                                         | Boss frames, lowest score   | Every other frame, highest | Verdict |
|-----------------------------------------------|-----------------------------|----------------------------|---------|
| Existing orange health-bar run                | Kingpin 406; **Capwolf 0**  | 86 / 97                    | Fails on Capwolf |
| Saturated bar run, any hue                    | 410 / 93                    | 301 / **880**              | Not reliable |
| Portrait-ring contrast                        | 93.5 / 97.5                 | 8.8 / 28.8                 | Strong |
| Boss-panel outline template (cross-clip)      | 0.27 / 0.35                 | 0.06 / 0.06                | Strong, independently validated |

**The existing health-bar evidence is not reliable.** The bar run reads 406 to 412 on every Kingpin boss frame but is near zero on most Capwolf frames, because the fill colour changes as the boss takes damage (orange and blue, then green and purple at a lower bar count). Used as the guard it recognises only 36% of Capwolf boss frames. It would also fail late in a fight whenever the orange portion shrinks.

The panel outline and the portrait ring are colour-independent: the boss panel (a winged frame holding the bar, a white portrait ring with a countdown, the boss name and an HP line) looks the same for every boss, while preparation shows only the "<boss> INCOMING" banner and no panel.

### A finding that changed the design

The two cues were **not** independent as first built: the portrait ring lies inside the panel region, and blanking the ring dropped the panel score's minimum from 0.32 to 0.22. The panel outline now **excludes a 34-pixel zone around the ring**, so the two cues rest on disjoint evidence. Because the panel's lowest boss score is then 0.27 against a non-boss highest of 0.06, its threshold is set mid-gap at **0.15**. This is a new cue's own threshold; no existing threshold changed.

## 3. Results (independent splits: templates built from one clip, tested on the other)

"Text only" is the Phase word cue alone. "Production rule" is the integrated rule: the Phase cue at the existing 0.88, **and** the panel outline **and** the portrait ring, with the post-match classifier showing nothing.

| Class                          | Samples | Baseline | Text only | Existing bar as guard | Production rule |
|--------------------------------|---------|----------|-----------|-----------------------|-----------------|
| Kingpin boss, ability clear    | 48      | 4 (8%)   | 47 (98%)  | 47 (98%)              | 47 (98%)        |
| Kingpin boss, ability blocked  | 32      | 3 (9%)   | 30 (94%)  | 30 (94%)              | 30 (94%)        |
| Capwolf boss                   | 11      | 3 (27%)  | 11 (100%) | 4 (36%)               | 11 (100%)       |
| Normal wave combat             | 19      | 19       | 19        | 19                    | 19              |
| Preparation                    | 56      | 0        | 0         | 0                     | 0               |
| Match-ending banner            | 40      | 0        | 0         | 0                     | 0               |
| Post-match, loading            | 175     | 0        | 0         | 0                     | 0               |

- **Kingpin boss window:** baseline 7 of 80, text only 77 of 80, guarded **77 of 80**.
- **Stunned and unstunned Kingpin frames** behave alike (98% and 94%), so the stun does not defeat the guard.
- **Capwolf boss frames:** 100%.
- **Weak or missing banner (real frames, real `detect()`):** at banner fades of 100%, 50%, 25% and 0%, frames labelled combat were **0 in every guarded variant** (preparation 26 and 30, ending 20 and 20), against 26/30 and 20/20 for text only.
- **Phase changed on any frame outside combat:** **0 of 271**.

## 4. Does the guard cause a new recognition failure?

- **No boss frame that text-only recognises is rejected by the guard** (an explicit check across all 91 boss frames: none).
- **One timing cost, at the start of a boss fight.** The boss panel appears about one second after combat begins, and the Phase cue alone would call that first frame combat. The guarded rule does not, so combat is recognised about **0.5 s (one sample) later, and at most about 1 s later,** at the start of a boss phase (the boundary frames at 13.0 s in the Kingpin clip and 25.0 s in the Capwolf clip). Before this work those frames were unknown, so this is a delay in a gain, not a loss, and activation timing is not sensitive to it.
- **The guard cannot recover normal waves**: it needs the boss panel, so a normal wave whose standard routes fail stays exactly as it is today.

## 5. Production design

- Upgrade **only** an unknown phase, **only** when the post-match classifier sees nothing, the F icon is classifiable, the Phase cue reaches 0.88, the panel outline passes 0.15 and the ring passes 50. Nothing else is touched. There is no ability input.
- Embedded templates are one set **per source recording** and the runtime takes the best score, short-circuiting at the first that passes. A union consensus was worse (it dropped several boss frames to 0.84 to 0.88 on the unchanged 0.88 threshold), and a per-clip template can never score below that clip's independent cross-clip result, so the independent figures remain a valid lower bound.
- Errors disable the path for the session and are reported once. With the setting **off**, nothing is constructed or computed.

## 6. Performance (development machine; varies with load)

| Path through `BossPhaseCue.apply`                         | Cost per frame |
|-----------------------------------------------------------|----------------|
| Baseline phase already known, or a post-match screen seen | about 0 ms     |
| Unknown phase, no classifiable F icon                     | 0.13 to 0.14 ms |
| Unknown phase, HUD up, no boss panel (cue passes, panel fails on both templates) | about 4 ms |
| Unknown phase, real boss frame (cue, panel, ring)         | about 3.6 to 3.8 ms |
| For scale: existing `detect()`                            | 1.9 to 6.2 ms  |

The cue runs only on frames the standard detector left unknown, so a typical frame pays nothing. The worst case is under 1% of the 0.5 s tick.

## 7. Remaining unsupported or untested screen states

- **Other bosses, maps, game modes, languages, resolutions and UI scales.** Two bosses were seen, both in 1920x1080 English; the geometry is fixed like every existing template.
- **Lobby, hero selection, menus.** Not covered by any negative frame. The blessing shop overlay is excluded by the post-match classifier rule, not measured.
- **A boss alive with its panel hidden** (cutscenes, full-screen effects) is not recognised.
- **The first one to two seconds of a boss fight** (section 4).
- **Both clips informed the design,** the template choice and the thresholds' gaps; the cross-clip protocol limits but does not remove that bias. Boss-frame minimums are close enough to their thresholds (panel 0.27 against 0.15; the Phase cue itself reaches 0.84 to 0.88 on its hardest frames against 0.88) that live data may show misses; the trace records every score to find them.
- **No live evidence.** This is the experimental path's reason for being default-off.

## 8. Conclusion

The guard passes: it eliminates the demonstrated preparation and ending false positives, costs no boss recall, and does not depend on the preparation banner. It is integrated behind `WAVE_BOSS_PHASE`, default off, and needs supervised live confirmation before it could be relied on.
