# Feature #7 final offline acceptance readiness: S1b, S1c and the open requirements

Written 2026-12-02 on the development machine, starting HEAD `4b915074ca7dce09296660878052730129d5eb65`. Offline, non-actuating review and characterization only: no change to navigation, input or recovery behavior, no protective stop relaxed, no game launched, no candidate packaged, frozen RC3, S1 and S1b untouched, no private evidence committed. S1b's installation and integrity checks are PM-confirmed owner evidence and are not repeated or re-requested.

## 1. Evidence base

| Source                                                     | What it is                                                                                                                                                                                                                                                                                                                       |
|------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| S1 live session `wave_session_20261201_085519_078` (owner) | One run of the S1 candidate: positive path fine (one startup replay and acknowledgement, Thor confirmation and arming, one fully managed match, 18 of 18 Rune actions acknowledged, normal replay, operator stop); defect found (first final-summary sample 3.532 s, click 3.990 s). The raw archive is **not on this machine**. |
| S1b on the gaming PC (PM-confirmed owner evidence)         | Installed at its own folder; manifest source and workflow ids matched; 7 of 7 SHA-256 checks passed; elevated frozen console `wave-check` exit 0 (PASS lines not captured); shipped settings inspected. **No behavior test run.**                                                                                                |
| S1b offline                                                | CI run 46667793867 (17 of 17), 938 tests at the time, 12 of 13 mutations of the correction caught (the survivor is a redundant guard).                                                                                                                                                                                           |
| S1c offline                                                | CI run 46675000989 (14 of 14), synthetic fixtures; reward-visibility audit (`docs/S1C_REWARD_VISIBILITY_AUDIT.md`), not repeated here.                                                                                                                                                                                           |

## 2. S1b requirements-to-evidence matrix

Evidence levels: **PM-confirmed** (owner, gaming PC), **live-S1** (the S1 session, indirect for S1b), **offline** (tests on the development machine), **unverified**. Chrono column: **independent** (no event or setting needed), **setting** (needs only the Chrono setting, not a live event), **event** (needs a live reward card).

| #    | Requirement (checklist or design)                                                                  | Evidence                                                                                                                                                                                                                              | Status               | Chrono      |
|------|----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------|-------------|
| B-01 | The installed artifact is the named source and workflow                                            | PM-confirmed (manifest ids matched)                                                                                                                                                                                                   | Supported            | independent |
| B-02 | File integrity                                                                                     | PM-confirmed (7 of 7 SHA-256)                                                                                                                                                                                                         | Supported            | independent |
| B-03 | Side-by-side install; RC3 and S1 untouched                                                         | PM-confirmed (separate folder)                                                                                                                                                                                                        | Supported            | independent |
| B-04 | Frozen console `wave-check` passes                                                                 | PM-confirmed (exit 0); individual PASS lines not captured                                                                                                                                                                             | Supported            | independent |
| B-05 | Shipped settings default OFF (all seven)                                                           | The build fails otherwise (CI, every build) and the owner inspected them; the inspection result is not recorded beyond "inspected"                                                                                                    | Supported (CI)       | independent |
| B-06 | Intended case: one click after 3 consecutive final-summary samples over at least 1.0 s             | Offline: guard and runtime tests, golden scenarios. Live-S1: the click, acknowledgement and hand-off worked (with the S1 guard). **S1b live: not run**                                                                                | **Unverified live**  | independent |
| B-07 | The S1 defect is corrected (no click on the first summary sample after results)                    | Offline: reproduced from the two reported times and a **reconstructed** cadence (the archive is absent); six golden scenarios. **S1b live: not run**                                                                                  | **Unverified live**  | independent |
| B-08 | The click lands on One More Round                                                                  | Same code path as the runtime's own replay (template hit, click point, guarded click); live-S1 positive path; **S1b live not run**. The offline fixture cannot tell a right position from a wrong one (its click point is a constant) | Supported indirectly | independent |
| B-09 | Counted as an adopted replay, never a match or victory                                             | Offline (log row and stats asserted); not seen live                                                                                                                                                                                   | Offline only         | independent |
| B-10 | Hand-off to hero confirmation, preparation, arming and a managed match                             | Live-S1 (Thor confirmation, arming, one fully managed match, 18 of 18 acknowledged); the S1b hand-off code is unchanged                                                                                                               | Supported (S1)       | independent |
| B-11 | No click on results, MVP, progression, banner, lobby, loading, hero selection, preparation, combat | Offline: golden scenarios with the setting on, all without clicks; **live not run**                                                                                                                                                   | Offline only         | independent |
| B-12 | No click on a defeat or draw summary                                                               | Offline: a summary without the victory header (synthetic). **No defeat or draw screen has ever been recorded**, so the real screens are unverified                                                                                    | **Unverified**       | independent |
| B-13 | Held mouse button: `ABORTED: startup replay preflight failed.`                                     | Offline                                                                                                                                                                                                                               | Offline only         | independent |
| B-14 | Pause and focus loss restart settling; no click                                                    | Offline (adopter and runtime level)                                                                                                                                                                                                   | Offline only         | independent |
| B-15 | One click per session; no key press; nothing else                                                  | Offline                                                                                                                                                                                                                               | Offline only         | independent |
| B-16 | Unchanged: stop after 120 s without arming                                                         | Offline (golden)                                                                                                                                                                                                                      | Offline only         | independent |
| B-17 | With the Chrono setting ON, S1b holds for the operator (no click)                                  | Offline: machine default flag, and, **new**, the S1b rule modeled at runtime level on the current tree (`tests/test_startup_runtime_chrono_matrix.py`); live not run                                                                  | Offline only         | setting     |
| B-18 | "Never acts while a Chrono reward is on screen" (stop condition)                                   | A live reward card exists only during the event. Offline: a seen card holds. With the setting OFF the design is to replay regardless (documentation corrected, section 5)                                                             | **Event-dependent**  | event       |

Counting: of 18 requirements, 5 are supported by PM-confirmed or CI evidence (B-01 to B-05), 2 more by the S1 live run (B-08 indirectly, B-10), 9 rest on offline evidence only (B-06, B-07, B-09, B-11, B-13 to B-17), 1 is unverifiable without a real defeat or draw (B-12), and 1 depends on the event (B-18). **Every requirement except B-18 is independent of Chrono Rush** (B-17 needs only the setting).

## 3. S1c disposition (kept distinct from S1b)

| Item                                                                                                                                                                  | Status                                                                                                                                                                                                                                                                                         |
|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Behavior                                                                                                                                                              | Chrono on, window unobserved, no card seen: one guarded replay (logged `chrono_window_unobserved`). A seen card, a latched reward, an active flow, partial coverage, an unverified victory, an inactive button and the exact summary guard still block.                                        |
| Offline validation                                                                                                                                                    | CI run 46675000989; the runtime matrix above pins, for every adoption scenario, that S1c equals the setting-off run except where a card was seen, and that the S1b model never clicks with the setting on                                                                                      |
| Packaged, installed, accepted                                                                                                                                         | **No, no, no.** No artifact exists                                                                                                                                                                                                                                                             |
| Documented limitations (not repeated)                                                                                                                                 | One detector observation is the only card evidence; the event state is permanently `unknown`; no real startup frame was used; a reward popup over the summary is not read                                                                                                                      |
| **Open decision (PM)** *(RESOLVED 2026-12-02: S1c retained as development history, not promoted, not expanded, not packaged; see `ACCEPTANCE_STATUS.md` section 0.1)* | The audit records that S1c implements the earlier "Chrono compatibility" requirement, which expands live behavior beyond S1b, and was committed under a later restriction on expanding live input. **No PM disposition of that deviation is recorded.** It is a decision, not an evidence gap. |
| Live acceptance                                                                                                                                                       | Would need a candidate build, an installation and an owner session. The parts that need a live reward card are event-dependent; a Chrono-on summary with no card needs only the setting                                                                                                        |

## 4. Remaining acceptance blockers

1. **S1b live behavior tests** (Test 2 first, then Test 1, then the no-click set and pause and focus): none has been run. Not Chrono-dependent.
2. **No defeat or draw screen has ever been recorded**, so B-12 can only become verified if one is seen. Independent of Chrono and not producible offline.
3. **The exact-archive replay of the S1 defect** is impossible here (the raw archive is not on this machine); the regression rests on reported times.
4. **The S1c scope decision** (section 3).
5. **B-18** depends on a live reward card; it matters for S1c and for the stop condition's wording, not for S1b's setting-off path.

## 5. Documentation consistency review

| Finding                                                                                                                                                                             | Resolution (history kept, dated notes)                                                       |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------|
| `STARTUP_ADOPT_SUPERVISED_TEST.md` said nothing had been run on the gaming PC, and described Chrono-on behavior without saying it is S1b-only                                       | Scope and status note added (what ran, what did not, S1b versus S1c)                         |
| The same checklist's stop condition "acts while a Chrono reward is on screen" contradicts the design (with the setting off the bot replays regardless)                              | Clarified in the note; the condition can only mean a defect on S1b                           |
| `startup_adoption_design.md` (sections 6 and 15.2) and `startup_screen_design.md` still state that with Chrono on the bot never adopts / holds                                      | Marked superseded for S1c, with a new section 15.7                                           |
| The `startup_adopter.py` module docstring said the Chrono-on rule is "never clicks unless the event is known to be inactive" (S1b wording; the code clicks on an unobserved window) | Docstring corrected (comment only; the code is unchanged, checked by comparing syntax trees) |
| `S1_CANDIDATE.md` says S1 never adopts with Chrono on                                                                                                                               | Correct for S1; unchanged                                                                    |
| `ACCEPTANCE_STATUS.md` and the S1b record                                                                                                                                           | Consistent with the evidence above; this report adds the requirement-level matrix            |

## 6. Offline regression coverage

Existing coverage is broad (the adopter, the machine, the classifier, the shadow and the runtime level: more than 300 startup tests, goldens taken from the pre-change runtime).

**Genuinely missing, now added** (`tests/test_startup_runtime_chrono_matrix.py`, 10 tests):
- The S1b Chrono-on hold at runtime level on the current tree (it had survived only as the machine's default flag). Modeled by giving the same adopter `proceed_if_unobserved=False`; the model is not a run of the S1b artifact.
- The full Chrono matrix over all 23 adoption scenarios: S1b and S1c identical with the setting off; S1c equal to the setting-off run with it on except where a card was seen; the S1b model never clicking with it on; the two differing exactly where the unobserved window is the only obstacle.
- Checklist-to-code drift: the log rows and settings the checklist quotes are produced by a real run and exist in the code, and the checklist states which build it describes.

**Not coverable offline:** real defeat and draw screens; the real click position (the fixture's click point is constant; the click uses the same path as the runtime's own replay); the exact S1 cadence; any live behavior.

## 7. Consolidated non-Chrono-dependent backlog (ordered)

1. S1b live Test 2 (the defect case), then Test 1; owner, gaming PC; needs no event.
2. S1b live no-click set and pause and focus checks, including the Chrono-ON hold (the setting only).
3. Capture the `wave-check` PASS lines the next time it is run.
4. Record a defeat or draw summary if one occurs naturally (also useful for BUG-005's anomaly A-1).
5. PM decision on the S1c scope deviation (keep as implemented, or return to the S1b policy).
6. If the S1 archive is ever available on the development machine, replace the reconstructed cadence with the exact sequence.
7. Optional offline: a position-derivation characterization of the adoption click if the fixture is extended.
**Event-dependent (kept separate):** S1c live acceptance with a real reward card; the detector's miss rate on startup card screens; deriving an event state; the SPACE-in-card-window question (design 15.6); a reward popup over the summary.

## 8. Dispositions

Feature #7: **no candidate is accepted.** S1b is installed and integrity-checked with its behavior tests outstanding; S1c exists only on the branch.

## 9. Exact S1 startup cadence (added 2026-12-02)

Item 6 of the backlog is now closed: the S1 session folder `wave_session_20261201_085519_078` is on the gaming PC (private; numbers only are recorded here, nothing is committed). In `samples.csv` the screens ran: progression (0.03 to 1.53 s), results (2.03 to 3.03 s), **final_summary at 3.532, 3.993 and 4.493 s**, then results at 4.994 s, unknown, and match_found at 6.496 s. The S1 click (`replay attempt`) is logged at 3.990 s, on the second final-summary sample, 0.46 s after the first.

Applying the S1b rule (three consecutive final-summary samples over at least 1.0 s) to this exact sequence: the final-summary run has three samples spanning 0.961 s, then returns to results, so **S1b's guard would not have fired on this sequence**. This is rule application to recorded data, not an S1b live run; the reconstructed cadence used earlier is replaced by this record, and B-07 stays "S1b live: not run".

## 10. Recorded-screen playback of a defeat and a victory (2026-12-02)

Offline and non-actuating: no input of any kind, no game, no change to a recognition threshold, the runtime or any candidate. Recording `clip_1,796,241,800,162.mp4` (owner, 1920x1080, about 59 fps variable, 254.26 s; SHA-256 `ca5b2e62...b33c`, original left untouched in the owner's Videos folder; the footage is private and is not committed). A private 18 s stream copy of the defeat part is preserved with its hash in the transfer folder (`S1b_Recorded_Screen_Validation`). Method: the production classifiers read the recording at 2 Hz (the runtime tick); the stored readings were then replayed through the **S1b** startup adopter module from the exact S1b source (`b6f5954`, not the frozen executable), decision only, with the Chrono setting off. Frames were also inspected by eye to confirm what each segment shows.

**Observed screens (container time, 2 Hz samples):**

| Seconds | What the screen is | Production reading |
|---|---|---|
| 0.0 to 6.0 | Defeat progression (title DEFEAT) | screen `unknown`, marker `acquired`; startup state `conflict`, protective hold |
| 6.5 to 7.5 | Character view before the summary buttons | `unknown`, no marker |
| 8.0 to 11.0 | **Defeat final summary** with One More Round | `unknown` with marker `summary`; startup state `conflict`; button reads 0.998 (active); **no victory header** |
| 11.5 to 12.0 | After the owner's click | `unknown` |
| 12.5 to 13.5 | Match Found | `match_found` |
| 14.5 to 15.5 | Lobby behind a Match Found banner, button visible | `unknown`, marker `summary` |
| 18.0 to 20.0 | Map title (loading) | `map_loading` |
| 24.0 to 42.5 | Hero selection | `hero_selection` |
| 48.0 to 50.0, 89.0 to 90.5, 113.5 to 115.0, 146.5 to 147.5, 181.5 to 182.5 | Five Arcana shop openings | `blessing_shop` at each |
| 206.0 to 207.5 | Victory banner | `victory_banner` |
| 209.5 to 217.5 | MVP | `mvp` (one `unknown` sample at 214.5) |
| 218.0 to 223.0 | Victory progression | `progression`, markers `acquired`, `victory_header` |
| 223.5 to 224.5 | Victory results | `results`, `victory_header` |
| 225.0 to 254.0 | **Victory final summary**, stable for 29 s (59 samples); button active from 225.5 | `final_summary`, `summary`, `victory_header` |

The defeat screens are not recognized as named screens: the classifier has no defeat label, so they read `unknown` or `conflict`. The protection is the absence of the positive victory header.

**S1b playback results (decision only):**
- 509 simulated start times (the bot started on every sample). 128 end in a guarded-replay decision, all started between 189.0 and 252.5 s, i.e. late in the match or later; **0 of the 128 violate the S1b rule** (three consecutive final-summary samples spanning at least 1.0 s, victory header present, button active). The earliest decision is at 226.017 s, **1.001 s after the first final-summary sample** (225.02 s). Starting on progression (218.0 s), results (223.5 s) or the first final-summary sample all give 226.017 s.
- **Defeat:** 25 of 25 start times during the defeat screens (before 12.5 s) produce no decision; the victory-frame count stays 0 and the adopter holds.
- With the Chrono setting on: 0 decisions (the S1b hold).
- **Comparison, the original S1 source (`cb3c624`) on the same readings:** 72 decisions at 225.517 s, 0.501 s after the first final-summary sample after only two samples, which violates the S1b rule. So this recording reproduces the S1 defect case on recorded screens and shows S1b's correction on it.

**What this is not:** it is offline evidence (recorded screens, the S1b adopter module, decision only). It is **not live behavioral acceptance**: the click, its landing position, the runtime's own checks, focus, pause, the hand-off to hero confirmation and a real session are not exercised. The earlier live session (14:41 to 14:49) is invalid for Feature #7 because the experimental settings were off; that was not reopened.

**Limitations:** the final summary here is steady for 29 s, so the S1 flicker pattern (a short summary run that returns to results) is not in this recording; sampling is 2 Hz from a variable-frame-rate recording; no draw screen is recorded; focus loss and pause are not modeled.

**Requirement effects:** B-12 (no click on a defeat) now has real defeat screens played back offline with no decision (live defeat still not run, and no draw yet); B-06 and B-07 gain recorded-screen evidence; B-11 is supported offline for the screens above. Outstanding live acceptance is unchanged: the consolidated checklist in `docs/STARTUP_ADOPT_SUPERVISED_TEST.md` (Test 2, Test 1, the no-click set, pause and focus, the Chrono-ON hold, a live defeat or draw).
