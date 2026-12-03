# A2 live observation test (Feature #6, observation only)

Goal: confirm on the real game that each shop visit is filed under the match it happened in, including a visit made while the next match is loading. **You play the shop yourself; the bot never touches it.** Game at 1920x1080. Needs the A2 folder, `settings.py` with `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST` and `WAVE_ARCANA_OBSERVE` on and everything else off (`WAVE_CHRONO` off).

1. Run `BloodHuntAFK-console.exe wave-check` (it must pass) and start the bot as for any wave-aware run.
2. Match 1: open the shop yourself at some of the five points (the start and after each of the first four waves), wait about 5 seconds after a wave before opening it, and buy at some visits and not others. Write down how many visits you made and how many cards you bought at each.
3. When match 1 ends let the bot do its usual One More Round.
4. **At the start of match 2, open the shop as early as you can** (while it is still loading or in preparation), then carry on as in match 1. Write down the visits and purchases of match 2 the same way.
5. Stop with F10 a few waves into match 2. Do not switch windows before then (focus loss stops the bot).
6. Collect the session with `scripts\collect_diagnostics.py` (see `docs/COLLECT_DIAGNOSTICS.md`) and send the archive privately, with your written counts.

Stop immediately (F10) if the bot does anything on the shop screens. What the report will answer: whether the visits per match equal your counts (the early match 2 visit especially), whether the `attribution` column marks that visit `screen_only` and then `verified`, and whether anything in the observer disturbs the normal run. A match gives five Arcana points in total, so no more than five cards can be bought per match.
