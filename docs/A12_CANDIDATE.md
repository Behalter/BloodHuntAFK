# A12 candidate: observation-only session diagnostics (A11 plus diagnostic modules)

**A12 is an unpublished, EXPERIMENTAL test build. It is not A11, A10, A9, A8, A7, A6 (the designated v1.5 internal candidate), RC3 or S2, and not a release. Its changes are observation-only, verified offline and in the frozen build's self-check, and have not run on the real game. Installing A12 authorizes nothing; every live stage needs the owner's separate approval.** Every experimental setting ships OFF (fourteen settings, as in A11).

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| A11 | `0c141c8e93c02f793f9cdc6dacf0cb797ab60604` | id `15990994770` | current operational candidate until A12 is installed and verified; unchanged |
| A10 | `c54d07e224bdd89a9c854a5120989bc5fdee6858` | id `15974490091` | unchanged |
| A9 | `ccc76f957211f98d5f1d412bd29c704827110652` | id `15964293564` | unchanged |
| A8 | `8a46cda1f0034a4241b890ab5e1a0cc147cd9feb` | id `15916923705` | Chrono acceptance candidate, unchanged |
| A7 | `8e1cdf98553c3b8cebbcd1588d6937f296a5b7bb` | id `15913056113` | unchanged |
| A6 | `f02aa0854aab0d53508576e8149aa2d9b16ab173` | id `15805576582` | designated v1.5 internal candidate, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted v1.4 baseline, unchanged |
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | id `15413531109` | accepted v1.3 baseline, unchanged |

## What differs from A11

Diagnostics only; no decision, setting, recognition, recovery, transaction, watchdog threshold or gameplay behavior changes. The two lines that matter for the watchdog (`tick - last > 2.5` and the restarts of `last`) are unchanged and the build fails if their count differs from A11's.

- **Observation-gap record.** When the bot stops with `ABORTED: observation gap`, one line of measured values (the gap, the previous round of work, its final wait, the unaccounted rest) is written to `bot.log` and `timing_record.txt` in the session folder. It names no cause.
- **Bounded trace retention.** `detector_trace.csv` and `arcana_trace.csv` keep their first rows exactly as before; later rows go to `detector_trace_recent.csv` and `arcana_trace_recent.csv` (the latest 1,500 rows, same columns).
- **Session timing summary.** One line at the normal end of a session: tick counts, a histogram of the intervals, the longest ones, and what each trace kept and dropped.
- **Self-check.** `wave-check` prints one more PASS line that runs the timing record and the bounded rows inside the executable using a temporary folder.
- **Operator guide.** `docs/SESSION_DIAGNOSTICS.md` (also in the package as part of the documents).

`actions.csv` and `samples.csv` are unchanged in schema and content for the same inputs; the existing golden tests (the A11 equivalence) pass unchanged.

## Limits that remain

Everything A11 lists remains: BUG-008 live acceptance (post-routine continuation, banner lifetime) is pending, BUG-004 exact reconciliation and B1 to B5 are outstanding, BUG-002 has no qualifying live event, the applied filter value is not verified (BUG-009), and the observation-gap causes of the earlier incidents are unattributed. The recent files are written at the end of an incident and at a normal close, so an abrupt termination loses the rows of the incident in progress; the summary line exists only on a normal exit. Rows between the two trace files are not kept. See `docs/SESSION_DIAGNOSTICS.md`.

## Use

Install into a NEW folder beside A11 and the earlier builds. A supervised, recorded live test is a separate approval; no live test is authorized by this build.
