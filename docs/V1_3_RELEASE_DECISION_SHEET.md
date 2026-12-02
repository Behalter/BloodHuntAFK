# Core v1.3 release decision sheet

Prepared 2026-12-02 on the MSI gaming PC from existing repository records. Documentation only; starting HEAD `ed37505`. The register is `docs/ACCEPTANCE_STATUS.md` section 0 (this sheet applies sections 0.7 to 0.10 and does not repeat the register). **This sheet is not a release approval, not a tag and not a publication.** A GO below means "the listed criteria are met"; publication needs a separate PM and owner decision.

## 1. Identities

| Item | Identity |
|---|---|
| Core comparison baseline (frozen RC3) | source `51965f6210669ac6542154217924364586991533`; CI run `46493125131` (14 of 14) |
| RC3 elevated artifact | id `15413531109`, `sha256:7ad0eaad50a69ffef757d63d7061e27b685f19bb9c2f6e290bc002becfc1a737`, expires 2026-12-14 19:16 UTC |
| RC3 non-elevated validation artifact | id `15412374619`, `sha256:47c351e6f0c74be406b399a0b1bf8728e6651b6d9ef9b9a3aea568aef20ac88d`, expires **2026-12-07 19:15 UTC** |
| Development branch (not a candidate) | `feature/wave-aware-rune`, HEAD at preparation `ed37505`; CI run `46933505127` succeeded |
| Out of scope, preserved | S1 `cb3c624`, S1b `b6f5954` (Feature #7 comparison baseline), S1c (history only) |

Artifact availability was last read through the GitHub API on 2026-12-02 (all unexpired). After expiry an artifact can only be replaced by a rebuild from the recorded source, which gives a new id and digest and is **not approved**.

## 2. What v1.3 contains (PM decisions 2026-12-02)

- The opt-in wave-aware functionality (`WAVE_AWARE`, default off) on top of the original timer loop. A default install runs the original timer loop; BUG-002, BUG-003 and BUG-005 apply only after a user enables `WAVE_AWARE`.
- Chrono Rush collection (`WAVE_CHRONO`, default off) is in the build but its **acceptance is a separate milestone**; the boss-phase cue (`WAVE_BOSS_PHASE`, default off) is experimental.
- Excluded: Features #6 and #7, S1c, and all branch diagnostics (stop text, Chrono summary), which are deferred.

## 3. Verified versus unverified

| Area | Verified (and by what) | Unverified |
|---|---|---|
| Build and imports | RC3 CI run 46493125131 (14 of 14), frozen `wave-check` in CI | `wave-check` on the gaming PC: exit and PASS lines never recorded for RC3 |
| Chrono-off isolation | Source inspection of RC3; synthetic mocked-runtime tests on the branch (zero detector calls, golden-equivalent events) | **Live isolation during a Chrono Rush event period**; RC3 itself replayed in the mocked runtime |
| Cadence | Two owner sessions: median 0.500 s, maxima 0.510 s and 0.501 s | n/a |
| Boss-phase cue (setting on) | One boss fight bridged live (six upgraded frames, four single-frame guard rejections) | Any stun recovery; itemized negative checks |
| Settings upgrade and setting-off control | Sessions ran, so install and launch occurred | No record of the settings-preserved message, setting-off control session, or `storage_trace.csv` behavior |
| BUG-001 Chrono collection | Some successful live collection (RC2/RC3 era) | Varied card positions, empty claims, continuation (separate milestone) |
| Smelting routine | Manual smelt reconciled exactly (owner evidence) | **Routine success never verified**; manual success does not establish it |

## 4. Remaining release gates

| Gate | Requirement | Resolvable before 2026-12-04 | Owner |
|---|---|---|---|
| G1 | RC3 checklist items with no record (section 3 of the register: A2) and the `wave-check` PASS lines (A6): one supervised owner session on installed RC3 with Chrono off covers first launch, settings preserved, the setting-off control, and `storage_trace.csv` behavior | Yes | Owner |
| G2 | BUG-002 (decision 4: **remains an outstanding core acceptance concern; not waived**). Exit A: a supervised Kingpin fight with a stun and `WAVE_BOSS_PHASE` on recovers. Exit B: the PM records, in writing, acceptance of the disclosed limitation | Exit B: **approved 2026-12-02** (limitation accepted for release consideration; the defect is not fixed) | PM (done); Exit A not sought |
| G3 | PM approves the release-note disclosures in section 6 | Yes | PM |
| G4 | RC3 artifacts remain available at the time of any publication, or a rebuild is separately approved | Time-bound (see section 1) | PM |

Non-gates (documented limitations or separate milestones): BUG-003, BUG-005, BUG-004 (as a disclosed unresolved limitation), BUG-001 acceptance, Features #6 and #7.

## 5. Known operational limitations

- **BUG-003 (limitation, stop unchanged):** pausing while a Rune tap is pending, with a phase change during the pause, ends the session with a protective stop. Operator-initiated only.
- **BUG-005 (limitation, 90 s timeout unchanged):** a match whose closeout never shows verified victory ends the session. One occurrence in a 22-match overnight session; cause and match outcome are unknown and unrecoverable.
- **BUG-004 (unresolved):** the automatic smelting routine reports completion without proving gear was smelted; its failure cause is unknown. The existing check that stops the session if the storage warning returns remains.
- **BUG-002 (outstanding concern):** with the boss cue off (default), boss fights can fail recognition, so Rune reactivation and recovery may not occur; RC3's own acceptance plan expects the RC2 failure as the control. Stun recovery has never run live with recognition working.
- **Chrono:** reward cards are ignored when `WAVE_CHRONO` is off; collection, when on, is not fully accepted.

## 6. Proposed release-note disclosures (for PM approval)

1. Wave-aware mode is opt-in and supervised use is recommended; the default remains the original timer loop.
2. Chrono Rush collection is optional, off by default, and not fully accepted; with it off, reward cards are not collected.
3. The boss-phase recognition option is experimental and off by default; boss fights may not be recognised.
4. A pause with an unresolved Rune action, and a closeout that cannot be confirmed, each stop the session by design.
5. Automatic smelting of a full storage is unverified; check storage before unattended sessions.
6. Isolation of the Chrono-off configuration during a live Chrono Rush event has not been tested.

## 7. Go / no-go criteria (proposed)

**GO** requires all of: G1 complete with no new `STOPPED` or `ABORTED` reason in the setting-off control and no cadence sample above 0.6 s; G2 Exit A or Exit B recorded; G3 approved; G4 satisfied; and the identities in section 1 unchanged.

**NO-GO** on any of: a failed `wave-check`; settings not preserved on upgrade; a new stop reason or crash in the setting-off control; a regression versus the recorded RC2/RC3 behavior; an RC3 artifact expired with no approved rebuild; or the PM withholding Exit B while Exit A has not occurred.

An optional, non-gating observation: a Chrono-off supervised session during the 2026-12-04 to 2026-12-06 window would turn decision 3's unverified item into evidence; nothing is requested.

## 8. Outcome (2026-12-02)

The PM recommended acceptance of frozen RC3 as the core v1.3 baseline and the owner explicitly approved. Recorded facts, not inferences:

- **Elevated `wave-check`:** five PASS lines, `exit=0`, owner-executed on the installed RC3 (details in `docs/ACCEPTANCE_STATUS.md` 0.14).
- **G1:** no supervised owner session is recorded as run; the acceptance decision was taken without it, and its items stay listed as unverified. **G2:** Exit B approved earlier (limitation accepted; defect not fixed). **G3:** the disclosures remain a draft; publishing them needs owner approval. **G4:** the integrity-verified archive is preserved locally; the GitHub artifacts expire 2026-12-07 (validation) and 2026-12-14 (elevated).
- **Status:** core v1.3 release preparation is complete and RC3 is the accepted baseline. **Public publication requires separate owner approval.** No merge, tag or release has been made.
