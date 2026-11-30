# RC3 settings: the experimental boss-phase recognition path

`WAVE_BOSS_PHASE` is **off by default**. With it off, RC3 behaves as the verified runtime does: nothing for the new path is constructed or computed. Turn it on only for supervised RC3 testing.

## What it does

When the standard wave detector cannot tell what phase a frame is in, and the post-match classifier sees nothing, the new path may call the frame **combat**. It does so only when the F icon is classifiable, the "Phase" word is seen, and the boss panel at the top centre of the screen (its outline **and** the portrait ring) is seen. It never changes a preparation, ending, victory or post-match result, never touches ability or stun logic, and does nothing during normal waves that the standard detector already recognises.

## Requirements

`WAVE_AWARE = True` and `WAVE_AUTHORIZED_TEST = True` (the wave-aware runtime must be running; the setting has no effect otherwise), at 1920x1080 in English at the default HUD scale.

## Turning it on

Use either way; the setting is read when you press Start, so change it while the bot is stopped.

1. **In the window:** open the Advanced section and tick `WAVE_BOSS_PHASE`. Existing installations get the (disabled) line added automatically the first time the window or any command loads `settings.py`; the message "Added the experimental boss-phase setting (off); existing settings preserved." confirms it.
2. **By editing `settings.py`** (next to the exe): set the line to
   `WAVE_BOSS_PHASE = True`
   If the line is missing, add it on its own line at the end. It must be exactly `True` or `False`.

## Confirming it is on

- The session log shows `EXPERIMENTAL boss-phase recognition is ON (WAVE_BOSS_PHASE); supervised testing only.` at the start.
- The first time the path recognises combat in a session, `actions.csv` gets one `boss_phase` row, and the window's counters show `boss phase upgrades`.
- `detector_trace.csv` (only written when a trace trigger fires) has four trailing columns, `boss_cue`, `boss_panel`, `boss_ring` and `boss_applied`. They are blank when the path did not look at a frame (the setting is off, the phase was already known, or a post-match screen was showing).

## Turning it off

Set `WAVE_BOSS_PHASE = False` (or untick it) and press Start again. If the path ever fails internally it switches itself off for the rest of the session and writes one line to the log.

## What to send back after a session

The private session folder's `actions.csv`, `samples.csv`, `detector_trace.csv` and `storage_trace.csv` if they exist, and the console log. They contain scores and labels only, no images. Do not post them publicly.
