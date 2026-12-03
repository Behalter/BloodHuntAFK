# A1 live observation test (Feature #6, observation only)

Goal: record what the observer sees during two ordinary matches so the runtime's match counter can be compared with the screens. **You play the shop yourself; the bot never touches it.** Game at 1920x1080. Needs the A1 folder, `settings.py` with `WAVE_AWARE`, `WAVE_AUTHORIZED_TEST` and `WAVE_ARCANA_OBSERVE` on and everything else off (`WAVE_CHRONO` off).

1. Run `BloodHuntAFK-console.exe wave-check` (it must pass) and start the bot as for any wave-aware run.
2. Play a normal Blood Hunt match. At each of the five points (the start and after each of the first four waves) open the shop yourself. Choose a card at some of them and leave others unspent, so both cases appear. Do not use the bot's own keys for this.
3. When the match ends let the bot do its usual One More Round and play the second match the same way.
4. Stop with F10 after the second match has started. Do not switch windows before then (focus loss stops the bot).
5. Collect the session with `scripts\collect_diagnostics.py` (see `docs/COLLECT_DIAGNOSTICS.md`) and send the archive privately. It includes `arcana_trace.csv`, `actions.csv` and `samples.csv`.

Stop immediately (F10) if the bot does anything on the shop screens. What the report will answer: whether visits, boundary screens and the match number agree, whether the digit reads at the runtime's sampling rate, and whether anything in the observer disturbs the normal run.