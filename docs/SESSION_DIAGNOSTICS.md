# Session diagnostics: what the bot records, how much, and what to send (A12, operator guide)

Everything here is **observation only**. None of it changes what the bot decides or does, and a failure in any of it is
swallowed (reported once in `bot.log`) without touching the run. No images, no screenshots and no personal data are
recorded: the files hold numbers, labels and times. They stay in the git-ignored `debug` folder next to the program.

## The session folder (`debug\wave_session_<date>_<time>_<ms>`)

| File | What it holds | Size and limit |
|---|---|---|
| `samples.csv` | one row per observation (about two a second) | about 15 MB a day, not capped |
| `actions.csv` | every decision and action, with its outcome | about 1 MB a day, not capped |
| `detector_trace.csv` | recognition scores around incidents (stun, HUD loss, long unknown stretches) | first 2,000 rows |
| `detector_trace_recent.csv` | **new.** The same columns for the rows after those 2,000: the most recent 1,500 | at most 1,500 rows, replaced as a whole at the end of each incident and when the session ends |
| `arcana_trace.csv`, `arcana_trace_recent.csv` | the same pair for the Arcana shop observer (1,500 and 1,500 rows) | bounded |
| `arcana_plan.csv`, `storage_trace.csv` | buyer decisions; smelt screens | small, not capped |
| `timing_record.txt` | **new.** The loop timing lines below (also written to `bot.log`) | a few lines |

The first file of each pair keeps the start of the session and the earliest incidents exactly as before. The `_recent`
file keeps the latest incidents however long the session runs, so a stop after many hours still has its last minutes.
Rows are in time order inside each file; the two files do not overlap. `bot.log` says at the end how many rows each trace
kept and how many older rows were dropped after the cap.

## The two timing lines

- `timing_summary [<session>] <seconds>s: loop timing: ticks=...; intervals=...; histogram ...; longest ...` is written
  once at the end of every session. It counts the time between loop ticks (normally 0.5 s). Intervals right after a smelt
  routine or a pause are not counted, because the loop's clock is deliberately restarted there.
- `gap_diagnostic [<session>] <seconds>s: measured gap ...` is written only when the bot stops with `ABORTED: observation
  gap` (more than 2.5 s between two observations). It says the measured gap, how long the previous round of work took, how
  long its final wait asked for and took, and the **unaccounted** time: time the bot did not measure (inside a screen
  capture, or outside the program, for example the computer pausing it). **It does not say why.** Read it as "where the time
  was not spent", never as a cause.

The 2.5 s limit itself is unchanged.

## What to send after an unexpected stop

Run `scripts\collect_diagnostics.py` (see `docs/COLLECT_DIAGNOSTICS.md`): it takes the `.csv`, `.txt` and `.log` files of
the session, including the new ones. Add a recording if you have one; it is the only way to see the screen at the time.

## Limits (retained, not hidden)

- **Abrupt termination.** The `_recent` files are replaced at the end of each incident (or Arcana visit) and when the
  session closes normally. If the program is killed, the computer loses power or the process crashes, the rows of the
  incident in progress are not in the `_recent` file; the previous incident's rows are. `timing_summary` and the retention
  figures are written only on the normal exit path, so a killed session has no summary line. `gap_diagnostic` is written
  before the bot stops itself, so it exists for every `observation gap` stop, but it can only say what the bot measured.
- **Rows between the two files.** A trace that overflows its first cap keeps the first rows and the latest ones. Rows
  between the two are not kept (the count is in the `bot.log` summary), so a very long session can still lack the middle.
  `samples.csv` and `actions.csv` are not capped and cover the whole session.
- **No cause.** Neither timing line names a cause. Unaccounted time can be inside a screen capture, in the operating system,
  or in another program; the recording and the computer's own logs are the only other evidence.
- **Existing tools and evidence.** Older sessions have no `_recent` or `timing_record.txt` files and are read exactly as
  before. `detector_trace.csv` and `arcana_trace.csv` keep their columns, their first rows and their meaning; tools that
  read them still work and see only the first part. A tool that wants the whole picture reads the `_recent` file too (same
  columns, later rows). `actions.csv` has no new rows or columns.
- **Frozen builds.** `wave-check` now prints one more PASS line that runs the timing record and the bounded rows inside the
  executable, using a temporary folder that is removed afterwards.
