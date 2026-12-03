# Feature #6: the observation-only Arcana observer (v1.5 milestone, 2026-12-02)

Status: implemented on the development branch behind `WAVE_ARCANA_OBSERVE` (default **off**). Not packaged, not live-tested, not part of S2 or RC3. **No purchase, click or key is sent by anything in this milestone.** Scope: 1920x1080 only (PM). The completed accounting, ledger and contract-check work is unchanged and is not connected to this observer.

## 1. What it does

While the wave-aware runtime is running, `scripts/arcana_observer.py` looks at each frame the loop has already captured and classified, and writes one bounded file, `arcana_trace.csv`, into the session folder. It stores numbers and short labels only (no images), writes at most 1,500 rows, and any error switches it off for the rest of the session while the run carries on. Nothing reads its output.

| Event | Meaning |
|---|---|
| `visit_open` / `visit_close` | A shop visit, from the production `blessing_shop` classification confirmed on two consecutive samples. The open time is the first shop sample; the close time is the first sample without the shop. Detail: screen before and after, duration, sample count, the balance readings in order (`1>0`, `unread`), and `picture_changed=0/1` |
| `visit_sample` | At most 8 per visit: the first three samples and every new balance reading or first big picture change. Columns: `balance` (a digit or blank), `bal_score`, `bal_margin`, `picture_change` |
| `screen_first` | The first confirmed sighting per observer match of a boundary screen (progression, results, final summary, Match Found, map loading, hero selection, preparation), so the runtime's match counter can be compared with the screens afterwards |
| `match_change` | The match number rows are filed under changed (see section 6); reports the visits in the previous match and the `source` (a boundary screen, or the runtime counter as a fallback) |
| `attribution_confirmed` | The runtime's counter caught up with a match the observer had declared from the screens: lists the visits (numbered inside that match) that were screen-only until now |
| `match_counter_mismatch` | Written once when the two counters differ by two or more, or the runtime's counter jumps by two or more |
| `session_summary` | Visits in total and per match, whether reference digits were loaded, how the session ended |

The balance digit is read against reference digits (`profiles/16x9/arcana_templates.npz`, five small grey crops for 0, 1, 2, 4 and 5, exported offline from named frames with `python -m scripts.arcana_observer --output ... --digit D RECORDING SECONDS`). A reading is reported only when the best digit scores at least 0.90 and leads the runner-up by at least 0.15 (initial, uncalibrated limits); otherwise it is blank, never 0. It is not read in the first 0.4 s of a visit because a reopened shop shows a stale 0 first. Digit 3 has never been seen and has no reference: a 3 would be unread or misread as a neighbour, and the observer cannot tell which. Without the reference file the balance is simply unread.

`picture_changed` records that the offer area changed a lot inside a visit (mean grey difference above 15, uncalibrated). That happens when a card is chosen and when a new set fades in. It is **corroboration of activity only**: not a purchase confirmation, not proof of a new set, not ownership.

## 2. What it deliberately does not do

It does not say which card was chosen, whether a purchase succeeded, how many points were earned, or which match a purchase belongs to. It registers no confirmation indicator (PM: purchase confirmation stays corroborating only). The accepted uncertainty rules are untouched: an unresolved click counts as spent, an unknown stays unknown, corroboration is never confirmation. Balance 3, a refused selection, purchased-bonus reset and other resolutions are not required and not handled.

## 3. Offline validation (all 21 Blood Hunt recordings on the gaming PC, replayed sequentially at 2 Hz through the production classifier and the observer; `python -m scripts.arcana_observer_replay`)

* **Visits:** 27 found in the six clips with shop footage, matching the known counts exactly: `...146,419,260` 5, `...147,926,024` 5, `...241,800,162` 5, `...243,692,344` 5, `...706,443,940` 5, `...724,137,367` 2. **Zero visits in the 15 clips without a shop** (no false visit).
* **Balance, first reading per visit against the label or the visible digit:** 20 read correctly, **0 wrong**, 7 unread (one in `...146,419,260`, one unlabelled visit in `...147,926,024`, one in `...243,692,344`, four in `...706,443,940` where chat text or a lower-quality capture hides the digit). Sequences such as `1>0` and `2>1` are the displayed digit changing when a card is chosen. **Caveat:** the reference digits come from four of these recordings (1, 0 and 2 from the labelled clips, 4 and 5 from `...243,692,344`), so the reads of those exact visits are partly in-sample; the digit 5 margin sits close to the 0.15 limit (about 0.152).
* **`picture_changed` against the labelled selections:** the ten labelled visits of `...146,419,260` and `...147,926,024` agree exactly (flagged in every visit with at least one labelled selection, not flagged in the two with none). `...241,800,162` 5 of 5 and `...243,692,344` 0 of 5, which is consistent with the earlier findings (five selections; none, with balances 4 and 5 accumulating). It is therefore a useful corroborating signal and not a purchase detector.
* **Match boundaries:** the screens appear in the documented order in every clip that holds a transition, for example `...243,692,344`: progression 86 s, results 90, final summary 92, Match Found 95, map loading 101, hero selection 108 (index time). The offline replay has no runtime match counter, so this validates the boundary screens, **not** the runtime counter; that comparison needs a live session log.
* The wave phase is not available offline, so the `preparation` boundary was not exercised by the replay (it is covered by unit tests).

## 4. Tests and regressions

New: `tests/test_arcana_observer.py` (31 unit tests: debounce and timing, numbering, boundaries, readings, caps, failure isolation, pause and finish, reference-file validation, an import check that the module cannot act) and `tests/test_arcana_observer_runtime.py` (9 tests through the real runtime loop: off by default writes and says nothing and the observer module is not even imported; on changes no decision, no press, no click and no row of `actions.csv` or `samples.csv`; a failing observer cannot disturb the run; a pause closes a visit; the file is closed). Mutation check of the observer and its runtime hooks: 24 deliberate breakages, all caught (two survivors in the first run were weak tests and were strengthened). Eight older isolation guards that said "the runtime imports no Arcana module, there is no Arcana setting and no Arcana file in the profiles" now name the single allowed exception (`tests/arcana_guard.py`), and the accounting, ledger, controller, transactions, catalog, ranking and contract-check modules are still forbidden from the runtime. The full suite and the golden equivalence files pass with the setting off.

## 5. Known limits and what is needed to use it live

Not packaged: a candidate needs the new reference file `profiles/16x9/arcana_templates.npz` added to the package and a separate approval. A live session is the only way to compare the runtime's match counter with the boundary screens, to see `preparation`, and to see real timing at the runtime's sampling rate (a visit shorter than about one second may not be confirmed on two samples). Thresholds are initial and uncalibrated. 1920x1080 only.

## 6. Which match a visit belongs to (D-A1-1 correction, after A1; not in the A1 candidate)

The runtime's match number advances late (only once it is ready to press F), so in A1 a shop visit made while the next match was loading was filed under the old match. The observer now follows the screens itself and says on every row how its match number was reached. **The runtime's counter, its decisions and all protective behaviour are unchanged**: nothing in `bloodhunt/` was modified, and the observer still only reads.

**Rule.** A new match is declared at the first confirmed (two samples) Match Found, map loading or hero selection that follows a confirmed progression, results or final summary screen, and only if the previous match had really begun (its preparation was seen, or the session began in it). The last condition matters because the results screen can still be visible behind the Match Found pop-up (found offline in two recordings: without it one match end counted twice). A victory banner or MVP screen alone is not evidence of a finished match. The additional `results` rows that appear under the new match in two recordings (with the results screen still visible behind the Match Found pop-up) are **transitional-screen observations, not verified completion of the new match**: they say nothing about whether that match has begun or ended, and the observer does not use them as such (a new match end is accepted only after the new match's preparation has been seen).

**Columns added at the end:** `runtime_match` (the runtime's own counter on that row, blank in offline replay) and `attribution`:

| `attribution` | Meaning | Verified? |
|---|---|---|
| `session_start` | the first match of a session: the runtime's own number; there is nothing earlier to compare with | n/a |
| `verified` | the screen evidence and the runtime's counter agree (an `attribution_confirmed` row records the moment) | yes |
| `screen_only` | the screens say a new match has begun but the runtime's counter has not caught up. Never promoted without the runtime agreeing | **no** |
| `runtime_only` | the runtime's counter advanced and the observer saw no boundary (a screen was missed): a fallback | **no** |

A visit made before the runtime re-arms is therefore filed under the new match and marked `screen_only`; if the runtime then reaches the same number it is confirmed, and if it never does it stays `screen_only` in the summary (`attribution=1:session_start,2:screen_only`). Offline replay has no runtime counter, so there nothing but `session_start` and `screen_only` can occur. Rows of one `match_change` carry the old match (the change takes effect after the row). Unknown stays unknown: a blank balance is still never zero.

**Limits.** A boundary the classifier never confirms leaves the runtime's number in charge and marks the match `runtime_only`. A defeat path that shows no confirmed results or summary screen behaves the same way. 1920x1080 only, as before.
