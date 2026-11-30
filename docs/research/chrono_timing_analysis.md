# BUG-001: can post-match navigation leave a claimable Chrono Rush reward behind?

Status: **investigation. No runtime change, no deployment.** Frozen RC3 source `51965f6` is untouched (the branch head also contains the accepted-but-undeployed P0 diagnostics). Chrono Rush is not live until Friday 2026-12-04, so nothing here is a live result.

Evidence labels: **source** (code read), **dev-test** (mocked runtime or synthetic frames on the development machine), **data** (private recordings and session logs, offline), **hypothesis** (not demonstrated).

Reproduction: `docs/research/chrono_clip_scores.py` (recordings) and `chrono_session_timing.py` (session logs). Tests: `tests/test_chrono_card_detection.py` (12) and `tests/test_chrono_latch_timing.py` (15), characterization only.

## 1. Verified ordering of the post-match flow (source)

All in `bloodhunt/wave_runtime.py`, inside the `if closeout_since is not None:` block (line 687), in this order each tick (every 0.5 s):

| Step | What happens | Line |
|------|--------------|------|
| 1 | Victory is confirmed after two consecutive victory frames (`victory_observed`) | about 697 |
| 2 | **The reward latch is fed**, but only if Chrono is enabled and the latch is not yet set, and the frame is an "eligible card" frame: screen `progression` or `results`, `victory_header` marker present, phase not preparation or combat. The detector is not asked about any other frame | 701 to 706 |
| 3 | The latch (`RewardLatch`) sets after **two consecutive** eligible samples that each classify the card as `available` | `scripts/chrono_flow.py` |
| 4 | Final-summary streak is updated | 711 |
| 5 | Replay is considered (two final-summary samples, victory observed, active One More Round button). **With the latch set** it starts the Chrono claim sequence (`ChronoFlow`) instead of clicking replay; **without it** the bot clicks replay | 766 to 799 |
| 6 | SPACE advancement is considered: two consecutive eligible samples with the SPACE template visible, at least 3 s since the last SPACE, at most 5 presses | 810 to 832 |

Two details matter. The latch is fed **before** SPACE in the same tick, and a pause resets the latch streak and the navigation streaks (lines 264 and 279). Everything after the latch (`ChronoFlow`) stops loudly on error; **a missed latch is silent**.

## 2. Every point at which the bot can leave a claimable card

| Exit | Bot input? | Silent if the card was claimable and not yet latched? |
|------|------------|--------------------------------------------------------|
| SPACE press (line 828) | Yes | **Yes.** No log says a card was on screen |
| Replay click on the final summary without a latch (line 784 onward) | Yes | **Yes.** `match_complete` and `replay` rows only |
| The game advancing by itself after its own timeout | No | Yes. The bot never saw the card |
| Pause or resume during the results flow | Streaks reset | Yes |
| `closeout timeout` after 90 s (line 718) | Stop | No (a stop is logged) |
| Unexpected next-match screen before replay (line 715) | Stop | No |
| Storage warning during the flow | Smelt path | Logged `deferred` only if the latch was already set |
| `ChronoFlow` errors (timeouts, observation gap, unexpected states) | Stop | No |

## 3. What the data shows

**The card is late in the results flow and short-lived.** In both Nov 28 recordings (made while the event was live), at 4 Hz:

| Recording | Results flow | Card first seen | Card window | Card gone before the summary |
|-----------|--------------|-----------------|-------------|------------------------------|
| Kingpin   | 80.0 to 86.5 s | 81.76 s (1.7 s into the flow) | 3.0 s (13 samples) | by 85.0 s |
| Capwolf   | 56.75 to 67.3 s | 60.76 s (4.0 s into the flow) | 4.75 s (20 samples) | by 65.8 s |

Both cards appeared only on a `results` sub-screen, after the `progression` sub-screen, never on the summary. A 3 to 4.75 s window holds 6 to 9 bot samples, so two consecutive sightings fit comfortably **if the screen is not cut short**.

**The detector's margin is razor-thin on one real card.** The Kingpin recording's card scored **0.810** for the heading (threshold 0.80) and **0.72 to 0.77** for the message (threshold 0.70). The Capwolf card scored 0.97 to 0.98 and 0.91 to 0.98. The scores are constant across each card's window, so a card at the Kingpin level either detects on every frame or on none, which would look like a card that is "sometimes missed" from match to match.

**What the synthetic tests measure** (the shipped templates painted at reference positions): the heading is found anywhere within about x −335 to +560 px and y ±29 px of its reference; the claim message must sit within about ±6 px of its fixed offset from the heading, and a message outside that is reported as a progress-only card (`not_confirmed`), not as absent. The heading template tolerates about 28% pixel loss before dropping under 0.80, and the message about 50%. The Kingpin card's 0.81 corresponds to being right at that edge.

**SPACE timing in real sessions** (`chrono_session_timing.py`):

| Session | Results window | SPACE presses (seconds after the window opened) | Latch |
|---------|----------------|--------------------------------------------------|-------|
| RC2 session 2 (reward claimed) | 274.7 to 280.2 s | 0.58 and 4.06 | latched 276.756 s, 2.0 s into the window, between the two presses |
| RC3 session 2, match 1 (event not live) | 276.7 to 281.2 s | 0.59 | none (no card) |
| RC3 session 2, match 2 (event not live) | 564.9 to 569.8 s | 1.6 | none (no card) |

The first SPACE comes 0.6 to 1.6 s into the flow and the second at least 3 s later (RC2: 4.06 s). Flows where the bot pressed SPACE lasted 5 to 6 s, against 6.5 and 10.5 s in the two recordings, which fits SPACE shortening the flow but compares different matches.

**Mocked runtime** (dev-test): a card first seen at the second eligible sample lets SPACE fire in the **same tick as the first sighting**, one sample before the latch can complete; a card seen in a single sample leaves **no log row at all**; flicker between two sightings resets the streak; a card on `mvp`, `victory_banner`, `final_summary`, or on results without the `victory_header` marker is never latched.

## 4. Verified facts versus hypotheses

**Verified (source and dev-test):** the ordering and eligibility rules above; the latch needs two consecutive eligible samples; SPACE can be sent in the same tick as the first sighting; a missed latch and a single sighting produce no log; only `progression` and `results` feed the latch; the claim message must sit within a few pixels of its offset.

**Verified (data):** the card appears on a late `results` sub-screen for 3.0 to 4.75 s; the Kingpin card's detector margin is about 0.01 for the heading; the RC2 claim latched between two SPACE presses.

**Not a verified defect:** no instance of a claimable card that was visible and missed has been demonstrated. The 200 unclaimed tokens (reported, not independently verified) are not yet attributable.

**Hypotheses, in order of how well the evidence supports them:**

1. **H1, detector margin.** A card layout like the Kingpin recording's sits within about 0.01 of the heading threshold, so small rendering differences could hide it across a whole window. Test: score every card window in the next session (section 6, D1).
2. **H2, SPACE landing near a late card.** If the card appears 3 s or more into the flow, the second SPACE (3 or more seconds after the first) could land within about 1 s of its first appearance, leaving fewer than two samples. In the RC2 claim the card appeared about 1.5 s in, so this did not occur there; the Capwolf recording's card appeared 4.0 s in with no SPACE. Test: card first-seen time against SPACE times.
3. **H3, card not shown or not claimable on some matches.** The pre-RC2 audit of the overnight session found claims at matches 1, 3, 6, 9 and 13 of its 21 completed matches, and none from 14 to 21. That irregularity could reflect event rules, not misses. Test: the owner records, per match, whether a card was visible.
4. **H4, a layout the detector does not cover** (a card outside the search window, or a message offset beyond about 6 px). Test: screenshots of any visible card the bot ignored.

## 5. Tests

Committed (characterization, no behavior change): detector states (claimable, progress-only, absent, neighbor message, placement and offset tolerances, degradation margins), the latch rules, eligible screens, SPACE ordering and spacing, replay with and without a latch. Mutation checks: making the latch fire on one sighting fails 9 tests; making `mvp` and `victory_banner` eligible fails the screen-rule test.

Proposed, for use only when a correction is approved: a card first seen at the second eligible sample must not be followed by SPACE before the latch completes (the same-tick hazard); a progress-only card on screen must not be treated as claimable; every match with Chrono enabled must leave exactly one summary row saying whether a card heading was ever seen.

## 6. Recommendation

**No speculative correction.** Evidence does not show a defect, only unobserved failure modes.

**D1, observation-only diagnostics (recommended, needs PM review).** Per match with Chrono enabled, write one `chrono_summary` row to `actions.csv`: latch-eligible samples seen, whether a card heading was ever found, the best heading and message scores, the longest sighting streak, SPACE times relative to the first eligible sample and relative to the first sighting. Optionally log card state changes while the latch is unset. It uses values already computed and does not change any decision. This is what would distinguish H1 to H4, and it is the only diagnostic that settles whether a missed claim was a detection failure, a navigation failure or no card.

**D2, text-only context on the SPACE row** (like P0): the latch streak and card state at the time of each SPACE press.

**C1, candidate correction (not proposed for implementation yet).** Do not press SPACE while the card heading is visible and the latch is unset. It changes input behavior and should wait for D1 evidence.

## 7. Friday 2026-12-04 gaming-PC acceptance checklist (frozen RC3, elevated artifact `15413531109`)

The RC3 build has no Chrono diagnostics, so Friday is **evidence collection with the owner's eyes and a recording**, not a pass or fail on a new fix.

1. Settings: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST` and `WAVE_CHRONO` on, and `WAVE_BOSS_PHASE` **off**, so the Chrono evidence is not mixed with the experimental boss path. Record the screen at 1920x1080 for the whole session.
2. For each match note, from the recording: did the Chrono card (gift icon, "CAN CLAIM THE FOLLOWING") appear on the results screen? At what time after the results screen first appeared, and for how long? Take a screenshot of any card the bot did not claim, and of any card that shows progress without the claim message.
3. Note the token balance before the session and after each claim.
4. Do not touch the keyboard during the post-match flow.
5. After the session return `actions.csv` and `samples.csv` (private). A claim shows as `chrono available`, `begin`, `claim_tokens acknowledged`. A visible card with no `chrono available` row is the failure to investigate: record its time against the SPACE rows.
6. Classify every match: card visible and claimed; card visible and **not** claimed (the failure); card not visible.
7. Keep the Friday to Sunday data separate by day. P0 and any diagnostics are not in this build.

## 8. D1 and D2 implemented (development branch only, observation only)

**Not in the frozen RC3 build** (`51965f6`, elevated artifact `15413531109`). Friday 2026-12-04 is still evidence collection on RC3. Any CI artifact built from this branch is a development artifact, not an accepted candidate. P0 is likewise not in RC3.

**D1.** One `chrono match_summary` row in `actions.csv` per Chrono-enabled match (columns unchanged, no commas in the details). It is written at replay, when the Chrono claim sequence finishes, at the next match arm, or at session end (before `terminated`), whichever comes first, and only once. Fields, `; `-separated:

| Field                                  | Meaning                                                                                       |
|----------------------------------------|-----------------------------------------------------------------------------------------------|
| outcome                                | `claim_verified`, `collection_incomplete`, `latched_not_collected`, `not_latched`             |
| evidence                               | `not_evaluated` (no eligible frame was classified), `not_recognized`, `recognized_not_claimable`, `claimable_seen_once`, `claimable_latched` |
| status, ended_by                       | `completed` (replay, chrono_flow_done) or `interrupted` (session_end, next_match); `end_reason` carries the stop text |
| eligible, evaluated, window            | eligible samples, samples the detector classified, first-last eligible time (sample clock)    |
| heading_best, message_best             | best scores seen, including below threshold; `not_evaluated` if the detector gave none        |
| states, longest_streak                 | counts of absent / not_confirmed / available; longest consecutive claimable streak            |
| first_recognized, first_claimable      | sample-clock times; `_rel` is relative to the first eligible sample                           |
| space, space_vs_first_sighting         | each SPACE relative to the window start and to the first recognized card                      |
| latched, collection_began, claim_verified, deferred | times and count                                                                  |

After a latch the runtime stops classifying (unchanged), so `evaluated` can be lower than `eligible`.

**D2.** SPACE attempt details keep the legacy phrase `original SPACE template score=...` and add `[latch_streak=N/2; latched=yes|no; card=absent|not_confirmed|available|not_evaluated:latched|not_evaluated:ineligible_frame]`, or `[chrono=off]`. The values are those after the same tick's latch feed, which runs before SPACE.

**Equivalence to the pre-change runtime.** `tests/golden_chrono_equivalence.json` was generated from the unmodified runtime over 23 mocked scenarios (success shape, single sighting, flicker, progress-only, below-threshold heading, no card, Chrono off, full claim, storage defer, SPACE limit, and interruptions by stop, focus loss, pause and frame exhaustion). Compared after the change: key presses, clicks, every action row (apart from the new summary rows and the SPACE suffix), every sample row, counters, termination text and the **number of detector calls**: all identical. Mutation checks (an extra detector call, a changed SPACE spacing, a missing summary, a duplicate summary, an altered legacy phrase) each fail the suite.

**Cost.** One tracker update is about 0.4 microseconds (0.11 when the frame is not eligible), the SPACE text 0.16 microseconds, the summary about 4 microseconds once per match; no detector call and no image work was added (dev-machine micro-benchmark, not a gaming-PC measurement).

**Limitations.** (1) The summary reports what the existing detector concluded; it cannot say a card was on screen that the detector scored as absent, so Friday still needs the recording. A below-threshold heading score is reported only when the detector exposes it. (2) After a latch no further card evidence is collected. (3) Times use the sample clock; a SPACE row's own `seconds` is logged a few milliseconds later. (4) The `next_match` ending is covered by the shared once-only guard, not by a mocked second-match scenario (the fixture cannot yet reach a second arm). (5) Dev-machine mocks only; no live Chrono validation.
