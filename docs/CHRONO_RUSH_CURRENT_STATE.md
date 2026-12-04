# Chrono Rush: consolidated current state (2026-12-03)

Prepared by the developer for the start of the Chrono Rush workstream, which is independent of the completed Feature #6 and Feature #7 scope. **Nothing here changes code, settings, recognition references or any package, and nothing here is an acceptance or a decision.** Sources: `docs/ACCEPTANCE_STATUS.md` (sections 0.2, 0.3, 0.4, 0.24, 0.28 to 0.29, the RC3 and S1 sections), `docs/RC2_ACCEPTANCE.md`, `docs/research/chrono_timing_analysis.md`, `docs/research/chrono_event_state_design.md`, `docs/S1C_REWARD_VISIBILITY_AUDIT.md`, `docs/ISSUE_UPDATES_2026-12-02.md`, and a read-only comparison of the A6 source with RC3.

Evidence classes used below: **LIVE** (observed on the real game, recordings or session logs), **OFFLINE** (tests, simulations, synthetic or recorded-frame replay; not a live result), **SOURCE** (code reading), **UNVERIFIED** (hypothesis or assumption).

## 1. What the bot does with Chrono Rush

Chrono Rush is an event (Friday to Sunday) that puts a reward card ("CAN CLAIM THE FOLLOWING", gift icon) on a late results sub-screen after a victory. With `WAVE_CHRONO` on, the runtime feeds a detector on `progression` and `results` frames, sets a **latch** after two consecutive claimable sightings, and then runs the claim sequence (`ChronoFlow`) instead of the plain replay click. With `WAVE_CHRONO` off (the default) reward cards are not collected. The expected window of this event is 2026-12-04 to 2026-12-06 (the date comes from the register; no live frame of this window exists yet).

## 2. What is known, by evidence class

**LIVE**
- **Two event recordings (2026-11-28):** the card appears on a late `results` sub-screen, 1.7 s (Kingpin) and 4.0 s (Capwolf) into the results flow, and stays 3.0 s and 4.75 s; never on the summary. Detector scores: Kingpin heading **0.810 against a 0.80 threshold** and message 0.72 to 0.77 (against 0.70); Capwolf 0.97 to 0.98 and 0.91 to 0.98.
- **One verified claim on RC2:** card available at 276.76 s (latched 2.0 s into the window, between two SPACE presses at 0.58 s and 4.06 s), claim acknowledged at 293.78 s with reward confirmation and a zero balance.
- **Pre-RC2 owner archive (12 sessions, 134 completed matches):** 22 detected cards, 22 claim attempts, 22 acknowledged claims, 22 following match searches. This is conditional success on detections, **not detector recall**. One overnight session: 21 completions with claims at matches 1, 3, 6, 9 and 13 and none at 14 to 21 (unexplained: no event rule, miss or missing card is established); match 22 ended in a closeout timeout. The owner reports 200 tokens collected by hand that morning; the attribution to specific matches was not verified.
- **RC3 sessions with the event not live:** no card, no latch (isolation with the event off is source and offline only; **live event-period isolation is unverified**).
- **Chrono ON with startup (S2, live V8 and B-17):** the bot holds for the operator on a progression, results or summary screen with no click (a protective hold, validated as such; it is not Chrono compatibility).
- **v1.5 work (A1 to A6) never ran with `WAVE_CHRONO` on and the event was not live: it contributes no Chrono evidence.**

**OFFLINE**
- Source-order characterization tests for the detector and the latch (`tests/test_chrono_card_detection.py` 12, `tests/test_chrono_latch_timing.py` 15, plus the flow, diagnostics, settings, event-state and startup-matrix test files); mutation checks (a one-sighting latch fails 9 tests).
- **Detector tolerances measured on synthetic paints:** the heading is found within about x -335 to +560 px and y +-29 px of its reference; the claim message must sit within about +-6 px of its offset (otherwise it is a progress-only card); the heading tolerates about 28 percent pixel loss and the message about 50 percent.
- **D1 and D2 diagnostics** (a per-match summary row and SPACE context): observation-only, proven equivalent to the unmodified runtime over 23 mocked scenarios (`tests/golden_chrono_equivalence.json`).
- **Event-state model** (`scripts/chrono_event_state.py`, unwired): two-week synthetic simulation; `auto` with a schedule misses nothing in either world but only relieves some holds; declaring `off` by hand misses live decisions.
- S1c fixtures (single-sample card evidence while unarmed): synthetic only.

**SOURCE**
- The latch is fed before SPACE in the same tick; **a card first seen at the second eligible sample can be followed by SPACE in the same tick as the first sighting, one sample before the latch completes**; a single sighting or a missed latch writes no log row (a miss is silent); only `progression` and `results` frames with the victory header feed the latch; after a latch the runtime stops classifying.
- Exits that can leave a claimable card behind silently: a SPACE press, a replay click without a latch, the game advancing by itself, a pause or resume in the results flow.

**UNVERIFIED**
- **H1 detector margin:** a card like the Kingpin one sits about 0.01 above the threshold; a slightly different rendering could hide it for a whole window.
- **H2 a late card and the second SPACE:** the second SPACE (at least 3 s after the first) could land within a second of a late card's first appearance.
- **H3 cards not shown or not claimable on some matches** (event rules).
- **H4 a layout the detector does not cover** (a card outside the search window or a message offset beyond about 6 px).
- Detector recall; the number of card layouts in the wild (two recordings, one claim); varied card positions, empty claims and continuation after a claim (the BUG-001 acceptance items); this week's event could look different.
- **Chrono ON together with Arcana buying and with the Feature 7 recovery settings:** never run. The buyer acts only on `preparation` and `combat` frames and the claim sequence acts only on post-match frames, so a direct conflict is not expected, but this is an assumption.

## 3. Unresolved issues and inherited limitations

- **BUG-001** is open and only partially accepted: the card-local detector correction is in RC2, RC3 and every later build; no defect is demonstrated and no cause is proven; the acceptance items above are event-dependent.
- **Correction C1 is not implemented** (do not press SPACE while a card heading is visible and the latch is unset); the proposal waits for evidence from this window.
- **Replay with `WAVE_CHRONO` off during a live event skips any reward card** (the documented disclosure, section 0.24); whether it needs a stricter guard than disclosure is open.
- **S1c is development history only**, not accepted, no artifact; B-18 (never acting while a reward card is on screen) is deferred; the event-state model is unwired (item D8).
- **With `WAVE_CHRONO` on, startup adoption and SPACE advance hold for the operator** (an intentional protective hold); the startup classifier derives "lobby" from the Chrono detector, so with the setting off that path does not use it.
- **BUG-005** (the 90 s closeout timeout) and **BUG-004** (smelt outcome) can interrupt a long unattended session and are outside Chrono; the inherited storage-warning stop applies as before.
- **Not in RC3, present in S2 and A6:** the D1/D2 diagnostics. A frozen RC3 session produces no Chrono summary rows; the register's B3 notes this.

## 4. What the builds contain (checked read-only)

`scripts/chrono_detector.py`, `scripts/chrono_flow.py` and `profiles/16x9/chrono_templates.npz` are **byte-identical between RC3 (`51965f6`) and A6 (`f02aa08`)** (empty `git diff`; the shipped bundle hashes to `d635bcad...` in both installed folders). A6 adds, for Chrono: `scripts/chrono_diagnostics.py` and the D1/D2 hooks in `wave_runtime.py` (observation only), the S2 screen-aware startup behaviour (the hold above), and the unwired event-state module. `WAVE_CHRONO` is off by default in every build. RC3 (artifact 15413531109, expires 2026-12-14) and S2 (15679264881) are installed and unchanged; A6 is the designated v1.5 internal candidate.

## 5. Remaining preparation blockers and open decisions

No code defect blocks the window. What remains is decisions and logistics, none of them the developer's alone:

1. **Which build to run in the window.** The register (item B1) names frozen RC3 for BUG-001 acceptance; RC3 has identical Chrono code and no diagnostics. A6 has the same Chrono code plus the D1/D2 summary rows (more evidence per match) and the other v1.5 and startup behaviour. **Not decided.**
2. **Whether buying stays off during the window.** Chrono ON with buying has never run; keeping `WAVE_ARCANA_BUY` off keeps the evidence clean. **Not decided.**
3. **The evidence plan.** The documented checklist (`docs/research/chrono_timing_analysis.md` section 7) needs: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST` and `WAVE_CHRONO` on, `WAVE_BOSS_PHASE` off; the whole session recorded at 1920x1080; for each match whether a card was visible, when and for how long; a screenshot of any card the bot did not claim and of any progress-only card; the token balance before and after each claim; no keyboard input during the post-match flow; the session files returned privately. Each match is classified as claimed, visible and not claimed (the failure), or not visible. Per-day data stays separate.
4. **A start condition.** Start the bot from the lobby before match 1 (a start on a results screen holds with Chrono on); the window is not yet live, so nothing can be rehearsed on a real card.
5. **Privacy:** recordings, screenshots and session folders stay out of Git; only aggregates are recorded.
6. **Whether any correction (C1) or the event-state model is considered at all** is for after the evidence, and needs the PM's approval; no change is proposed here.

Nothing in the Feature #6 or Feature #7 acceptance depends on any of this; A6, S2, RC3 and every earlier candidate are unchanged.
