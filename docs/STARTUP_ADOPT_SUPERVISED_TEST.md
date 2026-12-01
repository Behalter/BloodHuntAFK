# Supervised Windows test: guarded startup adoption (Feature #7, first transition)

**Experimental, default OFF.** This is a checklist for the owner. It is NOT part of the frozen RC3 build and nothing here has been run on the gaming PC yet; every claim below is what the offline tests say should happen. It ships inside the S1 candidate as `S1_SUPERVISED_TEST.md`.

## What it does

If the bot is started while the game already shows the **final summary** (the screen with One More Round), and all of these hold, it clicks One More Round **once** and then continues exactly as after its own replay (hero confirmation, preparation, arming):

- the summary is stable (three samples over one second);
- the victory header was seen on two consecutive frames (a defeat or a draw has no victory header);
- the One More Round button is active;
- no Chrono reward could be bypassed: the **Chrono setting (`WAVE_CHRONO`) is off**. With it on, the bot **never** adopts from a summary (it cannot have watched the reward window while unarmed) and holds for you.

It never presses a key, never changes the difficulty, never opens the Arcana Store, and does nothing on any other screen.

## Setup

1. Use the **S1 candidate** (`S1_README.md` in its folder explains installing it side by side and rolling it back), **not** RC3. Keep RC3 installed in its own folder.
2. In `settings.py`: `WAVE_AWARE = True`, `WAVE_AUTHORIZED_TEST = True`, `WAVE_CHRONO = False`, and add `WAVE_STARTUP_ADOPT = True`. Optionally `WAVE_STARTUP_SHADOW = True` to also log what the startup assessment concluded.
3. Record the screen at 1920x1080.

## Test 1: the intended case

1. Finish a match by hand until the **final summary** shows and stays. Do not touch the keyboard or mouse afterwards.
2. Start the bot.
3. Expected: about one second after the bot first sees the summary, one click on One More Round; in `actions.csv` one `replay attempt` row whose details start `original template score=` and end `[adopted_partial; startup adoption; victory_frames=...; chrono=off; ...]`, then `replay acknowledged` when the match search starts, then the usual hero confirmation and arming.
4. In the stats: `adopted replays = 1`; **no** `victories` or `matches` increment for that first replay.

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
