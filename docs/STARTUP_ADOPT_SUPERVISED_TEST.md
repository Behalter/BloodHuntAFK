# Supervised Windows test: guarded startup adoption (Feature #7, first transition; S1b)

> **Scope and status (2026-12-02).** This checklist describes the **S1b artifact** (source `b6f5954`, installed by the owner and integrity-checked: manifest, 7 of 7 SHA-256 checks, frozen `wave-check` exit 0; PM-confirmed). **None of the tests below has been run on S1b.** The only live run so far was the owner's S1 session (`wave_session_20261201_085519_078`): positive path fine (one startup replay and acknowledgement, Thor confirmation and arming, one fully managed match, 18 of 18 Rune actions acknowledged), which found the defect Test 2 targets. The sentence below that "nothing here has been run on the gaming PC yet" was true when written and is superseded by this note.
>
> **S1b versus the development branch (S1c).** Everything below about the Chrono setting being ON is S1b behavior (it holds for you). On the branch head (S1c, no candidate artifact exists) a summary with the Chrono setting on and **no reward card seen** replays once, logged as `chrono_window_unobserved`; a card seen still holds. There is no S1c checklist. Both behaviors are pinned offline in `tests/test_startup_runtime_chrono_matrix.py`.
>
> **The "acts while a Chrono reward is on screen" stop condition.** With `WAVE_CHRONO` off the design is to replay regardless of a visible reward (the setting declares that nothing is collected); with it on, S1b holds. So on S1b the condition can only mean a defect. Do not treat a replay with the setting OFF while a reward card is visible as a failure of this checklist.

**Experimental, default OFF.** This is a checklist for the owner. It is NOT part of the frozen RC3 build and nothing here has been run on the gaming PC yet; every claim below is what the offline tests say should happen. It ships inside the S1 candidate as `S1_SUPERVISED_TEST.md` and inside S1b as `S1b_SUPERVISED_TEST.md`. **S1b replaces S1 for this test:** S1 clicked on the first final-summary sample after progression and results (first summary sample 3.532 s, click 3.990 s in the 2026-12-01 session); S1b needs three consecutive final-summary samples over at least one second.

## What it does

If the bot is started while the game already shows the **final summary** (the screen with One More Round), and all of these hold, it clicks One More Round **once** and then continues exactly as after its own replay (hero confirmation, preparation, arming):

- the **final-summary screen itself** has been seen on three consecutive samples spanning at least one second (earlier progression or results samples do not count; any other screen, a gap, a pause or a focus loss restarts the count);
- the victory header was seen on two consecutive frames (a defeat or a draw has no victory header);
- the One More Round button is active;
- no Chrono reward could be bypassed: the **Chrono setting (`WAVE_CHRONO`) is off**. With it on, the bot **never** adopts from a summary (it cannot have watched the reward window while unarmed) and holds for you.

It never presses a key, never changes the difficulty, never opens the Arcana Store, and does nothing on any other screen.

## Setup

1. Use the **S1b candidate** (`S1b_README.md` in its folder explains installing it side by side and rolling it back), **not** RC3 and not S1. Keep RC3 and S1 in their own folders.
2. In `settings.py`: `WAVE_AWARE = True`, `WAVE_AUTHORIZED_TEST = True`, `WAVE_CHRONO = False`, and add `WAVE_STARTUP_ADOPT = True`. Optionally `WAVE_STARTUP_SHADOW = True` to also log what the startup assessment concluded.
3. Record the screen at 1920x1080.

## Test 1: the intended case

1. Finish a match by hand until the **final summary** shows and stays. Do not touch the keyboard or mouse afterwards.
2. Start the bot.
3. Expected: **at least one second after the first final-summary sample** (check `samples.csv`: the click time in `actions.csv` minus the time of the first `final_summary` row must be 1.0 s or more), one click on One More Round; in `actions.csv` one `replay attempt` row whose details start `original template score=` and end `[adopted_partial; startup adoption; victory_frames=...; chrono=off; ...]`, then `replay acknowledged` when the match search starts, then the usual hero confirmation and arming.
4. In the stats: `adopted replays = 1`; **no** `victories` or `matches` increment for that first replay.

## Test 2: the S1 defect case (results, then the summary)

1. Start the bot while the **progression or results screen** is showing, before the summary appears. Do not touch anything.
2. Expected: no click while progression and results are on screen. When the final summary appears, **the click comes only after three consecutive final-summary samples, at least one second after the first one** (S1 clicked about 0.46 s after it). `startup adopt_decision` rows show `summary_samples=1`, `2`, then `3` before the click.
3. If the click comes less than one second after the first `final_summary` sample, that is a failure: stop and report it with `samples.csv` and `actions.csv`.

## Tests that must NOT click

Start the bot on each of these and confirm no click happens and the bot keeps its normal behavior (it stops after 120 s without arming, as before):

- the summary with `WAVE_CHRONO = True` (expect `startup adopt_decision ... mode=hold_for_operator`);
- the results or MVP screens;
- a defeat or draw summary, if you can produce one (please note what it looks like);
- the summary with a mouse button held down (expect `ABORTED: startup replay preflight failed.`);
- the lobby, loading screens, hero selection, preparation (preparation arms as usual).

## Pause and focus

Press the pause key while sitting on the summary, wait, resume: the bot must settle again for about a second before any click. Click another window before starting: no click.

## What to send back (private)

`actions.csv` and `samples.csv` for each test, a screenshot or a recording of the summary you started from, and a line on whether the click landed on the right button.

## Stop immediately if

the bot clicks anywhere other than One More Round, clicks twice, presses a key, or acts while a Chrono reward is on screen. Report it before any further test.

## Consolidated checklist for an explicitly authorized test environment (2026-12-02)

One page for the owner, built from the requirement matrix in `docs/research/feature7_acceptance_readiness.md` (B-01 to B-18). It adds no behavior and does not replace the tests above; the S1b package in the owner's install carries its own frozen copy of this document. S1b is the comparison baseline and S1c is out of scope.

**Already satisfied (nothing to repeat):** B-01 to B-05 (identity, integrity, side-by-side install, frozen `wave-check` exit 0, shipped settings all default off). Re-checked 2026-12-02 from the preserved archive: it matches the recorded digest, all installed files are identical to it, the installed `settings.py` equals the shipped one, and a scratch copy of the frozen console printed five PASS lines.

**Authorization.** "Authorized test environment" means the owner's own confirmation: set `WAVE_AUTHORIZED_TEST = True` in the S1b `settings.py` (never in RC3), together with `WAVE_AWARE = True`, `WAVE_CHRONO = False` and `WAVE_STARTUP_ADOPT = True` (`WAVE_STARTUP_SHADOW = True` is optional and logs only). Game at 1920x1080. Keep RC3 and S1 untouched.

| Order | Test | Requirements | Pass means | Needs the Chrono event? |
|---|---|---|---|---|
| 0 | Optional: elevated `wave-check` on the S1b folder, saved outside the install (same two lines as RC3, `docs/V1_3_RELEASE_REVIEW.md` section 9, with the S1b path) | B-04 PASS lines | exit 0, five PASS lines | No |
| 1 | **Test 2**: start the bot on progression or results, before the summary appears | B-07, B-06, B-11 | no click while progression or results show; the click comes only after three consecutive final-summary samples at least 1.0 s after the first (S1 clicked 0.46 s after it) | No |
| 2 | **Test 1**: start the bot on a final summary that has been showing | B-06, B-08, B-09, B-10 | one click, on One More Round, at least 1.0 s after the first summary sample; `adopted replays = 1`; no victory or match counted for it; hand-off to hero confirmation, preparation and arming | No |
| 3 | No-click set: results, MVP, lobby, loading, hero selection, preparation, and the summary with a mouse button held | B-11, B-13, B-15, B-16 | no click; held button gives `ABORTED: startup replay preflight failed.`; with no arming the bot stops after 120 s as before; never a key press | No |
| 4 | Pause and focus on the summary: pause, resume; click another window first | B-14 | about one second of settling after resume or refocus before any click; no click while unfocused | No |
| 5 | Chrono-ON hold: `WAVE_CHRONO = True` on the summary (the setting only) | B-17 | `mode=hold_for_operator`, no click | No (setting only) |
| 6 | Opportunistic: a defeat or draw summary, only if one occurs; note what it looks like (a real defeat was played back offline on 2026-12-02 with no decision; this is the live check) | B-12 | no click | No |

**Send back (private):** `actions.csv` and `samples.csv` per test, and one line on whether the click landed on the right button. **Stop immediately** if it clicks anywhere else, clicks twice, presses a key, or clicks less than 1.0 s after the first summary sample.

**Outside this checklist:** B-18 and any S1c behavior need a live reward card and are event-dependent; no S1c test is requested.

## v1.4 additions (screen-aware startup): live checklist for a v1.4 candidate (2026-12-02)

Not run yet; it needs a packaged candidate. Settings for these tests: `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST`, `WAVE_STARTUP_ADOPT`, `WAVE_DEFEAT`, `WAVE_STARTUP_ADVANCE` and `WAVE_STARTUP_HERO` on, `WAVE_CHRONO` off. Game at 1920x1080. Do not press SPACE or any key yourself after Start. Stop immediately if the bot clicks anywhere except One More Round or the hero Confirm button, clicks twice, or presses anything but SPACE.

| # | Start the bot on | Expected | Counters |
|---|---|---|---|
| V1 | a **Defeat** summary with One More Round | one click at least 1.0 s after the first summary sample, then the match search | `adopted defeat replays` 1, `victories` 0 |
| V2 | a **Victory** progression or results screen | SPACE presses (at most five, 3 s apart), then the summary click as in S1b | `adopted advances` 1 or more, `adopted replays` 1 |
| V3 | a **Defeat** progression or results screen | the same as V2 | `adopted defeat replays` 1, `victories` 0 |
| V4 | **Character select** with Thor and an active Confirm | one Confirm, then preparation and arming | `adopted hero hand-overs` 1 |
| V5 | start a normal run and let the character **die** | SPACE presses, then One More Round, and the run continues | `defeats` 1, `victories` unchanged |
| V6 | repeat S1b Tests 1 and 2 (victory summary, and victory progression with the start before the summary) | unchanged behaviour | as S1b |
| V7 | the lobby, loading and hero selection with no Thor evidence | no input (protective hold) | none |
| V8 | a Victory progression with `WAVE_CHRONO = True` | no SPACE, hold for the operator | none |

Send back, privately, `actions.csv` and `samples.csv` per test (the collector, `docs/COLLECT_DIAGNOSTICS.md`).

