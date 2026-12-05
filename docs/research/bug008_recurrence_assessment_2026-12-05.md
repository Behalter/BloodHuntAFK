# BUG-008: recurrence assessment and reconsidered scope (2026-12-05)

Assessment only. No runtime, setting, profile, build, CI or game interaction. Extends `chrono_storage_warning_assessment.md` (the §0.88 assessment); established research there is not repeated.

## 1. What the latest evidence shows

Three A8 sessions have run since the first BUG-008 stop. Their terminations differ:

| Session (log time) | Matches | Termination | Class |
|---|---|---|---|
| 11:06 to 12:32 | 19 | `ABORTED: operator stop.` | Inherited (operator) |
| 12:55 to 13:51 (`wave_session_20261205_125525_718`) | 12 | `STOPPED: Chrono Rush storage warning; lobby smelting path not verified.` at M13 | **BUG-008 recurrence** |
| 16:45 to 17:15 (`wave_session_20261205_164523_273`) | 7 | `ABORTED: focus loss.`, foreground was `SearchHost.exe` (Windows search flyout), `Windows.UI.Core.CoreWindow` | Inherited (focus loss), not BUG-008 |

The most recent session by clock is the focus-loss one. If the owner's report refers to the 13:51 stop, it is confirmed. If it refers to the 17:15 stop, it is a different mechanism.

## 2. Confirmed recurrence (13:51), compared with the first stop (03:42)

CONFIRMED (log and saved frame, no inference needed):

| Observation | First stop (M11) | Recurrence (M13) |
|---|---|---|
| Last stage reached | `start_match` (stage await_match) | same |
| Claim | acknowledged, zero balance observed | same |
| Time from START attempt to abort | 1.1 s | 1.1 s |
| Stop text | `...storage warning; lobby smelting path not verified.` | same |
| Stop frame | Lobby, Play tab, gear-limit banner, START visible | same layout |
| `routine_storage_full` offline score at (960,137) | 0.9594 | 0.9590 |
| Settings file (SHA-256 `798e72ab...04fc1`) | same | **same, unchanged** |

Frame hashes differ (the frames are different captures); the scores agree to 0.0004. Same mechanism, same stage, same timing. This is a confirmed recurrence, 2 of 2 stops, not a different failure.

CORROBORATED: no storage routine ran in any of the three sessions (log has no `storage_full` lines). The ordinary results-screen storage path has not been exercised in A8 at all.

INFERRED (weak): both stops fell on a Chrono detour, which happens on roughly one match in three. If any match were equally likely to hit the full store first, two of two on Chrono matches has about an 11% chance. Two samples are not conclusive. A structural reason is plausible but unproven (the Chrono START always follows a fresh lobby arrival, the ordinary path clicks ONE MORE ROUND from the results screen).

UNVERIFIED: the Forge item count at the 13:51 stop. No owner screenshot of it exists. The three owner screenshots dated 12:39 to 12:43 belong to an unrelated tool and were not used. Also unknown: what the owner did to the store between 03:42, 12:32 and 16:45 (the later sessions ran with no warning, so the store must have had room; manual smelting is the likely cause but is not recorded).

## 3. Does it change the assessment?

It moves BUG-008 from "single observation, design limitation" to "reproduced limitation that ends every long Chrono session that starts with a store near its limit". Together with BUG-002, it is now one of the two known causes of long-session termination. What it does not show: the routine works from the lobby (still unverified), or that the store fills at a predictable rate.

## 4. Option B in light of the new evidence

Option B stays the right shape, with one design change prompted by your sharing question, below. Re-ranking of the earlier risks:

- R1 (lobby route differs from the recorded one): still the main risk and still unmeasured. The lobby PREPARE is at about (1590,641) in the stop frame. The Hero page reached from it is unverified, though step 2 onward only needs the FORGE tab at (571,38).
- R2 (banner lifetime shorter than two samples): reduced, not removed. At the abort sample, 1.1 s after START, the banner was visible in both stops. How long it stays is unmeasured. A fallback is to treat one banner sample plus an unchanged lobby (START still visible, no match found) as the trigger, which needs the owner's decision on the safety trade-off.
- R3 (destructive action from an unexercised state): unchanged, see §6.

## 5. Sharing the existing storage architecture

Assessed from source. Yes, it can be shared, with a small, local change rather than a second routine.

- **Reusable as is:** `RUN_ROUTINES`, `SMELT_RATING`, the `routine_storage_full` template (scores identically on lobby and results banners), `smelt_used` (one routine per match boundary), the `guard()` closure (foreground, window, stop, pause), `storage_observer`, `routines.run_guarded`, and the proof check (next match found).
- **Origin-specific, the only real difference:** `storage_full` step 1 clicks (1391,949), a results-screen spot. Steps 2 to 13 (Forge tab, filter, rating, select all, smelt, conditional confirm, SPACE, Overview, Play now, START) start from the Hero page and are origin-independent in design, though unverified from a lobby entry.
- **Proposed shape:** `guarded_smelt(origin)` selects `entry_step + steps[1:]`. For the lobby origin the entry is one new profile step (lobby PREPARE). The 12 shared steps are not duplicated, so any fix to the routine applies to both paths.
- **Where the decision lives:** `ChronoFlow` stays a pure state machine and gains a distinct outcome (storage warning after claim) in place of the immediate abort. The runtime, not the flow, runs the routine, as it already does for the results path. This keeps the flow free of input.
- **Not shareable:** the three storage handlers (closeout, waiting_next, Chrono flow) have different streak rules (two samples versus one). The lobby entry should require two samples to match the other two.

## 6. Remaining validation requirements

**BUG-004 (smelt outcome).** The routine's effect on the store is still inferred from the next match starting. Required before any unattended use: Forge item count (`SELECTED: 0/N` or the list size) before and after, in a supervised run, plus the ACQUIRED overlay. A hosted or offline test cannot establish this.

**Unintended permanent change.** Smelting is irreversible. Specific safeguards to require:
1. Owner re-confirms `SMELT_RATING`. The A8 file holds 6500, which is above the shipped default, so any unlocked item at or below it is destroyed, Legendary included.
2. Owner confirms valuables are locked in game (the game's own protection is the only guard; the bot cannot read lock state).
3. Run at most once per match boundary (`smelt_used`), and stop on a second warning (existing text).
4. Run only after `claim_verified` and two banner samples, never on a banner seen outside the lobby after a claim.
5. Abort on any guard failure, as today. No step may be retried blindly. A mid-routine abort leaves the game in a Forge or Hero screen, so the stop text must say so.
6. Default-OFF new setting; everything off means today's behaviour exactly.
7. A conditional-confirm check for the Legendary popup that cannot click a different dialog (the CONFIRM spot, 794,829, is empty background when no popup shows; confirm that again from the lobby entry).

**Evidence still needed, by owner** (all manual, no bot):
- E1: lobby with PREPARE visible, then the page it opens (FORGE tab visible).
- E2: banner lifetime after START in the lobby (short screenshot series or recording).
- E3: Forge item count before and after a manual smelt at the current rating.
- E4: a recorded, supervised live test with a full store and a Chrono detour (the only way to count misses and false actions; the Phase D criteria also need a recording).

## 7. Recommended design scope

Option B as in §6 of the earlier assessment, with these refinements:
- One shared routine with an origin-specific entry step (§5), not a copy.
- New default-OFF setting, separate from `RUN_ROUTINES` (which stays the master smelting switch).
- Two-sample banner requirement, after `claim_verified`, at the START or await-match stage only.
- Existing stops preserved for: a second warning, a failed or interrupted routine, no next match.
- Out of scope: SPACE timing, event awareness, detector, claim stages, defeat handling, the observation-gap stop, other screen shapes, BUG-004 gating logic.
- Implementation waits for E1 and E2, because the entry coordinates and the trigger rule depend on them.

Offline test additions at implementation time: ChronoFlow outcomes per stage; runtime tests with scripted lobby frames for success, repeat warning, interrupted routine, and the setting off; plus the existing suite. One hosted run only if a candidate is approved.

## 8. Owner decisions needed

1. Move BUG-008 from deferred (Option A) to Option B development, or keep Option A with the disclosure.
2. Supply E1 and E2 (manual screenshots), and E3 and E4 if a live test is acceptable.
3. Confirm the intended `SMELT_RATING` and that valuables are locked.
4. Accept a separate default-OFF setting for the lobby path.
5. Say which stop you meant: the 13:51 stop is BUG-008; the 17:15 stop is focus loss (`SearchHost.exe` took the foreground).

## 9. Evidence preserved (private, outside Git)

`C:\Users\succe\Documents\BloodHuntAFK_private_evidence\combined_2026-12-05_A8_sessions_2_3_storage_recurrence_and_focus_loss\`: full `bot.log`, the three session folders (11:06, 12:55 with `chrono_stop.png`, 16:45), the A8 `settings.py`, and `SHA256SUMS.txt`. Earlier folders are untouched. The installed A6, A7 and A8 builds were not modified.
