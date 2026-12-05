# BUG-002 consolidated engineering assessment (2026-12-05)

BUG-002 (boss-wave stun recovery) is returned to the active engineering assessment priority (owner and PM; Option A is the interim disposition for BUG-008). **Assessment only.** This document consolidates existing research and adds one new offline reading of the A8 sessions. No runtime, setting, build, CI, live experiment or push; A6, A7, A8 and private evidence unchanged. Sources reused, not repeated: `docs/research/bug002_final_engineering_assessment.md` (2026-12-02), `docs/research/bug002_recording_findings.md`, `docs/research/boss_phase_experiment.md`, `docs/research/boss_phase_guard.md`, register sections 0.2, 0.61, 0.62, 0.64, 0.65, 0.87 and the v1.3 release decision (G2 Exit B). Labels: VERIFIED, OFFLINE, INFERRED, UNKNOWN.

## 1. Established findings

1. **The failure mechanism is established (VERIFIED, recorded sessions and replay).** The runtime acts only on a recognized phase. In a boss fight the phase goes `unknown` at the start of the boss wave (before any stun, 4.6 to 5.6 s earlier in six of seven stun matches). After a stun the resume gate needs **three consecutive observations that are recognized, positively clear and consistent**; the boss HUD never gave a run of three within 30 s, so the protective stop ends the session (`resume state not verified within 30 seconds`). With recovery pending, or with the phase unknown, the fifth activation is never proposed.
2. **The stun was not necessary for the failure.** A replay of RC2 session 1 with no stun at all stops the same way. The blind spot is recognition, not stun handling (OFFLINE replay, `tests/test_bug002_rc2_replay.py`).
3. **The stun-recovery logic itself has worked live.** Four live recoveries in the A6 sessions of 2026-12-04 (overnight matches 6, 53, 54 first stun; session A match 15): the first live evidence that recovery resumes after a real stun.
4. **Frequency (A6, Nightmare 1 solo Thor, `WAVE_BOSS_PHASE` off):** 97 boss waves, 7 with a stun, 4 recovered, **3 ended the run**; every one of the three long unattended sessions ended at a boss-wave recovery timeout (about 3.1 percent of boss waves, 95 percent interval roughly 0.6 to 9). All three are within the validated scope (owner-confirmed Nightmare 1). Not an A6 regression: the pattern predates A6 (RC2, 2026-11-29) and the controller and recovery are byte-identical since RC3.
5. **Timing (VERIFIED over 94 completed matches):** the fifth activation followed the boss preparation within 3.5 s in 91; the three late activations (27.8, 23.8, 18.3 s) all had a stun and recovered; the three stopped matches had no activation. All six late or missing matches had a stun event.
6. **Boss-specific recognition (OFFLINE, two recordings):** the standard detector recognizes the Kingpin boss window in 9 percent of samples and Capwolf differently; the guarded cue recognizes 94 to 98 percent (Kingpin, clear and stunned), 100 percent on Capwolf, 0 of 271 false combat frames outside combat.

## 2. Corrections attempted

| Correction | Status |
|---|---|
| Stun recovery (`stun_recovery.py`, `stun_runtime_policy.py`, `pause_recovery.py`) | In RC2 and every later build, **unchanged** (digest tripwire); works live; never the failing component |
| Boss-phase recognition cue (`WAVE_BOSS_PHASE`, RC3, **default off**) | Validated offline; live: one non-Kingpin-identified fight in RC3 (6 frames upgraded, 4 rejected, no stun) and the A8 combined session below. Never run on a live boss fight **with a stun** (register item A3) |
| Modeled correction (replay with unknown frames upgraded) | Offline: recovery then proceeds and the fifth activation is acknowledged. Shows only that recovery works once recognition is supplied |
| Resume gate, 30 s limit, HUD timer | **Not changed**; documented as a protective stop. Any change would alter a safety behavior |
| Release disposition | RC3 and later ship with BUG-002 as a documented limitation (G2 Exit B, accepted for release consideration; not a claim that it is fixed) |

## 3. New reading: A8 sessions (OFFLINE, my own method, indicative only)

In the A8 sessions (run 2, cue **off**, 24 matches; combined session, cue **on**, 10 matches) there was **no stun event, no boss or stun row, no stop of this kind**, and every match proposed its five activations. Over the window after the fourth cancel the unknown share was 8 percent (run 2) and 3 percent (combined), the largest single window 25 percent, against 84 to 87 percent in the RC2 failures and 58 to 71 percent in long A6 windows. In the combined session the cue was evaluated on 76 trace rows and **never applied** (applied 0 on 113 rows; the panel scores 0.005 to 0.057 sit under the 0.15 requirement). Reading: in these 34 boss waves the boss HUD did not collapse the recognition, so the fights were probably not of the Kingpin type (boss identity is not recorded; INFERRED). Caveats: the window definition differs from the earlier analyses; run 2's detector trace hit its 2000-row cap; none of this is evidence about stun recovery or about the cue on a Kingpin fight.

## 4. Unresolved questions

Why the fifth activation is on time in 91 of 94 matches and not in the others (the stable-frame requirement against intermittent recognition is consistent but untested); what the ability detector reads during and after a real Kingpin stun (never recorded); whether the cue works on a live Kingpin fight with a stun; what disabled the ability at the end of session A match 39 (no trace); whether the boss identity determines the collapse (not recorded); the Rune cooldown reading in session B (separate item); the effect of the trace row caps on future evidence.

## 5. Available evidence

RC2 sessions 1 and 2 (records and recordings, private); the RC2 overnight session (21 matches); three A6 long sessions of 2026-12-04 (no video; detector trace missing after match 21 and 22; session B match 7 and A match 39 stops); RC3 live session; A8 run 2 and combined session (no stun). No live stun with recognition working and no live Kingpin fight with the cue on.

## 6. Existing regression coverage

`test_stun_recovery` (24), `test_stun_runtime_integration` (24), `test_pause_recovery`; `test_boss_phase_wiring` (11), `test_boss_phase_runtime` (24), `test_boss_phase_candidate` (18), `test_boss_phase_settings` (10); `test_bug002_rc2_replay` (12, the recorded structure, the no-stun stop, the ending latch, the digest tripwire; six mutations all caught). Counts as documented 2026-12-02; the full suite passes (1656 on 2026-12-05). **Gaps:** the real cue on real frames is not in CI (private recordings); a real stun under the boss path cannot be modeled with image frames; the combined pending-tap, stun and unknown-boss case is only partly covered.

## 7. Outstanding engineering and acceptance requirements

- **Acceptance (unchanged, none met):** a supervised Kingpin fight with a stun and `WAVE_BOSS_PHASE` on: boss-window recognition near the offline rate; `stun_detected` then `stun_recovered` within 30 s with ability scores in the trace; the fifth activation attempted and acknowledged; the negative checks of the RC3 acceptance plan (no combat label on preparation, ending, results, loading, lobby, shop); no new stop reason. A run with the cue working and no stun does not satisfy it. A recording is needed to count.
- **Evidence to collect first (no engineering needed):** boss identity per match; a trace that survives an overnight session; ability scores during a stun.
- **Open design space, not a proposal (needs evidence and owner approval):** supervised sessions with the cue on until a Kingpin stun occurs; and, only if the cue proves insufficient, review of the resume-gate cadence. Neither is recommended yet; the gate is a protective stop and the cue is the only correction aimed at the established cause.
- **Cost note:** local-first; any candidate needs the standing single-justified-hosted-run rule.

## 8. Decisions for the PM and owner

Whether to adopt cue-on supervised sessions as the evidence route (a configuration choice, not a change); whether boss identity and the trace caps should be addressed before such sessions; and the priority relative to the deferred BUG-008 Option B.
