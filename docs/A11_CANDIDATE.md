# A11 candidate: experimental lobby smelting after a Chrono claim (BUG-008, A10 plus one runtime line)

**A11 is an unpublished, EXPERIMENTAL test build. It is not A10, A9, A8, A7, A6 (the designated v1.5 internal candidate), RC3 or S2, and not a release. Its one change is verified offline only and has not run on the real game. Installing A11 authorizes nothing; every live stage, and in particular any destructive smelting test, needs the owner's separate approval.** Every experimental setting ships OFF, including `WAVE_CHRONO_LOBBY_SMELT` (fourteen settings, as in A10).

| Build | Source | Artifact | Status |
|-------|--------|----------|--------|
| A10 | `c54d07e224bdd89a9c854a5120989bc5fdee6858` | id `15974490091` | BUG-008 acceptance candidate; the overnight session ran the lobby smelt to its last step, then aborted on the observation gap (the defect A11 corrects); unchanged |
| A9 | `ccc76f957211f98d5f1d412bd29c704827110652` | id `15964293564` | unchanged |
| A8 | `8a46cda1f0034a4241b890ab5e1a0cc147cd9feb` | id `15916923705` | Chrono acceptance candidate, unchanged |
| A7 | `8e1cdf98553c3b8cebbcd1588d6937f296a5b7bb` | id `15913056113` | unchanged |
| A6 | `f02aa0854aab0d53508576e8149aa2d9b16ab173` | id `15805576582` | designated v1.5 internal candidate, unchanged |
| S2 | `d14ec1218f6e99a7a7054b46be9ac3cadda95577` | id `15679264881` | accepted v1.4 baseline, unchanged |
| Frozen RC3 | `51965f6210669ac6542154217924364586991533` | id `15413531109` | accepted v1.3 baseline, unchanged |

## What differs from A10

One line in `bloodhunt/wave_runtime.py`. After the lobby smelt routine (about 20 s, during which the loop makes no observation) the loop now restarts its observation-gap clock (`last = None`), as the two results-origin smelt paths already did. In A10 the first tick after the routine saw a gap of about 20 s against the 2.5 s limit and aborted with "observation gap" right after the Start click, leaving a match running with no bot. The gap watchdog itself is unchanged: more than 2.5 s without an observation still aborts, also after a routine (tests cover a plain match, after a lobby routine and after a results routine). Scripts, profiles, bundles, data, the spec, the build script and the settings are byte-identical to A10's; the build fails otherwise.

## Limits that remain

The filter value the game applied is not verified (only the typed text is read back; the heading check is BUG-009). Legendary confirmation from the lobby is unsupported. Gates were validated on 1920x1080 only. BUG-004 (exact per-event smelt outcome), the banner lifetime and next-match recognition after a lobby smelt (not recorded in A10, which aborted first) and B1 to B5 remain outstanding. L1 was demonstrated in the A10 overnight session. No settings migration for an older `settings.py`.

## Use

Install into a NEW folder beside A10, A9, A8, A7 and A6. A supervised, recorded live test is a separate approval; no live test is authorized by this build.