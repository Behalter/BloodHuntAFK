# A13 candidate: GUI and configuration usability (A12 plus window, configuration, session and identity files)

**A13 is an unpublished, EXPERIMENTAL test build. It is not A12, A11, A10, A9, A8, A7, A6 (the designated v1.5 internal candidate), RC3 or S2, and not a release. It changes the window and the configuration tools only: the runtime, the recognition modules, the profiles, the diagnostics and the shipped settings are byte-identical to A12. It has not run on the real game, and installing it authorizes nothing; every live stage needs the owner's separate approval.** Every experimental setting ships OFF (fourteen settings, as in A12).

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| A12 | `c488b1919c5ff74ada0b718e43c8298a15e6a1c2` | id `16021935182` | current operational candidate until A13 is installed and approved; unchanged |
| A11 | `0c141c8e93c02f793f9cdc6dacf0cb797ab60604` | id `15990994770` | fallback, unchanged |
| A10 | `c54d07e224bdd89a9c854a5120989bc5fdee6858` | id `15974490091` | unchanged |
| A9 | `ccc76f957211f98d5f1d412bd29c704827110652` | id `15964293564` | unchanged |
| A8 | `8a46cda1f0034a4241b890ab5e1a0cc147cd9feb` | id `15916923705` | Chrono acceptance candidate, unchanged |
| A6 | `f02aa0854aab0d53508576e8149aa2d9b16ab173` | id `15805576582` | designated v1.5 internal candidate, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted v1.4 baseline, unchanged |
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | id `15413531109` | accepted v1.3 baseline, unchanged |

## What differs from A12

The window (`bloodhunt/gui.py`) and three new modules without a window of their own (`config_tools.py`, `session_info.py`, `install_info.py`), plus tests and notes. The build fails if any other file differs from A12.

- **Five tabs:** Settings, Experimental, Advanced, Configuration, Session. The opt-in test flags moved from Advanced to Experimental, with an advisory (never blocking) line when a flag is on and something it needs is off.
- **Marks:** a blue dot = the value differs from the one this candidate ships; an amber pencil = edited, not saved yet. Help names the exact setting identifier and the shipped value.
- **Backups:** `settings_backups\` beside `settings.py`, newest 20 kept. One is made at the first changed Save of each window session and before every import or restore; if it cannot be made, nothing is replaced.
- **Import / export / restore:** an imported file is read as data (never run), previewed, validated as a whole, and applied only on confirmation. Restore shipped uses this candidate's built-in copy. Export writes a validated copy. All of it is locked while the bot runs.
- **Candidate identity** is read from the installed `A13_MANIFEST.txt`, not hardcoded.
- **Session tab:** how the latest session ended, the A12 loop-timing summary, gap records and trace retention, with missing or older records stated as such.
- **Folders menu:** settings, sessions, latest session, backups, the bot's folder.

Defaults, behavior during a run, `actions.csv`, `samples.csv` and every diagnostic file are unchanged.

## Limits

Everything A12 lists remains (BUG-008 live acceptance pending, BUG-004 reconciliation and B1 to B5 outstanding, BUG-002 without a qualifying live event, BUG-009, unattributed observation gaps). The window was exercised offline, in a hidden window and in the frozen build's self-test, not by a person on the real screen. Restore shipped replaces the whole file (your own comments in it go; a backup is kept). The Arcana preferences editor is not part of A13.

## Use

Install into a NEW folder beside A12 and the earlier builds. Installation and configuration need the owner's separate approval.
