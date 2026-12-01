# Feature #6: offline recognition assessment of the BLESSING SHOP (2026-12-01)

A feasibility measurement, not a recognizer. Strictly offline and non-actuating: the readers are in `scripts/arcana_offline_readers.py`, the assessment is `scripts/arcana_recognition_assessment.py`, and neither is imported by the runtime or the purchase controller or sets a threshold. The recordings, screenshots and every derived image are private and are not committed; what is committed is the code, the tests and the labels (`tests/fixtures/arcana_owner_labels/recording_truth.json`). Starting HEAD `b3fc6b8`. BUG-006 stays open.

**Every statement below is about this footage only:** Thor, one machine, 1920x1080, two recordings (10 selections in 8 of the 9 labeled visits, 10 distinct offer sets, 11 cards) and the owner's 30 still images. The frames of a visit are near-duplicates, so frame counts are shown beside visit and set counts and are never read as independent samples. Missing evidence is reported as missing, never as success.

## 1. How reference and evaluation material are separated

| Reader                  | Reference material                                                                                                                                                                                      | Evaluation material                                                                                     |
|-------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------|
| Shop title              | The production `post_shop` template (built from an earlier recording; unchanged)                                                                                                                        | Both recordings and the 30 still images                                                                 |
| Card names, protocol P1 | Name bands cut from the two Common Arcana overview screenshots (a different screen, capture and scale, rescaled by the card-width ratio 240/216). Two scroll positions of one interface, so one cluster | Every shop frame of both recordings                                                                     |
| Card names, protocol P2 | The opening frame of every visit of ONE recording (the first shop frame: no cursor, no hover)                                                                                                           | Every frame of the OTHER recording; a card absent from the reference is an unknown card for that reader |
| Balance digit           | One crop per digit: `1` from visit A1, `0` from visit B2, `2` from visit B3                                                                                                                             | Every other visit; a digit's own reference visit is excluded from the evaluation of that digit          |
| Price                   | none (colour and ink shares are only tabulated)                                                                                                                                                         | Settled frames                                                                                          |

Truth comes from one labeler's reading (`recording_truth.json`: offer sets, balances, selection times). The phase boundaries (for example the animation ends at +0.47 s after a selection's first frame, the next set is fully drawn by +0.80 s) are constants read off the full-rate review of the ten selections, and each selection's first frame t0 is from that file, so the timeline is derived from the same footage it is applied to.

## 2. Results by observation type

### 2.1 The shop title (the production marker, unchanged)

| Test                                                  | Result                                                                                                   |
|-------------------------------------------------------|----------------------------------------------------------------------------------------------------------|
| 17 store still images                                 | all score 0.999                                                                                          |
| 13 non-store still images (11 gameplay, 2 overview)   | scores -0.239 to 0.378                                                                                   |
| Every recorded frame in both recordings' shop windows | 0 frames with a score between 0.1 and 0.9: the title is present or absent, never half-present            |
| Opening and closing                                   | one frame each (a cut); the title stays present through a selection animation until the shop is replaced |

### 2.2 The three card identities

Reads are counted per card position; an "argmax" is the reference with the best score (no threshold is applied).

| Group (P1: overview reference, all 11 cards)      | Reads | Visits | Right | Wrong | Lowest right score / margin               |
|---------------------------------------------------|-------|--------|-------|-------|-------------------------------------------|
| Opening frame (no cursor)                         | 81    | 9      | 81    | 0     | 0.750 / 0.282                             |
| Settled, as bright as at opening                  | 2816  | 9      | 2816  | 0     | 0.756 / 0.286                             |
| Settled, lighter than at opening (hover inferred) | 1372  | 9      | 1372  | 0     | 0.630 / 0.235                             |
| Settled after the set changed                     | 855   | 2      | 855   | 0     | 0.525 / 0.182                             |
| Animation, first 0.21 s, the chosen card          | 125   | 8      | 107   | 18    | 0.189 / 0.007                             |
| Animation, first 0.21 s, the other cards          | 250   | 8      | 250   | 0     | 0.676 / 0.286                             |
| Animation, +0.15 to +0.47 s, the chosen card      | 195   | 8      | 58    | 137   | 0.000 / 0.000                             |
| Animation, +0.15 to +0.47 s, the other cards      | 390   | 8      | 153   | 237   | 0.112 / 0.006                             |
| Dark and closing (+0.47 s on)                     | 84    | 8      | 8     | 76    | 0.101 / 0.006 (a wrong read scored 0.836) |
| Next set fading in (+0.53 to +0.80 s)             | 99    | 2      | 86    | 13    | 0.403 / 0.021                             |

- **Settled frames:** all 5,124 reads (opening, hover, after a set change) were right under P1, in 9 visits and 8 sets, with a lowest score of 0.525 and a lowest margin of 0.182. These reads come from an independent source (the overview), so they are not a self-test.
- **Cross-recording (P2):** every read of a card that the reference contained was right in settled frames (lowest right score 0.864 under hover; 0.992 to 0.996 unhovered). Reads of a card the reference did not contain (unknown cards, 2,281 of them across the opening and settled groups) scored at most 0.477, so in settled frames there was a gap between a known card (at least 0.864) and an unknown one (at most 0.477). In the animation, dark and fade phases that gap disappears: unknown cards reached 0.856 and wrong reads 0.847.
- **Positions:** under P1 the settled reads cover 20 of the 33 card-and-position combinations: Boss Hunter left and middle; Chain Lightning middle and right; Close Quarters middle and right; Deep Freeze all three; Final Prey middle; First Blood left and middle; Indomitable left and right; Iron Body middle and right; Ironclad middle and right; Lethal Strike left; Swift Evasion left. The other 13 have no evidence (including Boss Hunter right, Final Prey left and right, Lethal Strike middle and right, Swift Evasion middle and right).
- **Ordinary cursor hover:** hover lowered the scores (lowest 0.630 against 0.756 unhovered) without causing a wrong read.
- **Cursor over a name (named cases, labeled by eye, N=3):** all three were read right under P1 (scores 0.580 to 0.683); under P2 two were right and one was an unknown card. Three frames and two cards are not adequate evidence.
- **Transitions:** during a selection and the closing the readings are not reliable: the chosen card fails once it whitens (58 of 195 right late), the dimmed cards fall away (153 of 390), the dark phase is mostly wrong (8 of 84) and a wrong read there scored 0.836, higher than the lowest right score in settled frames (0.525). A high score therefore does not by itself show that the screen is settled.

### 2.3 The balance (REMAINING) digit

| Group                                                                           | Reads | Visits | Right | Wrong |
|---------------------------------------------------------------------------------|-------|--------|-------|-------|
| Settled, truth 1                                                                | 949   | 7      | 949   | 0     |
| Settled, truth 2                                                                | 68    | 1      | 68    | 0     |
| Settled, truth 0                                                                | none  | -      | -     | -     |
| During a selection, before the digit changes, truth 1                           | 64    | 7      | 64    | 0     |
| During a selection, before the digit changes, truth 2                           | 9     | 1      | 9     | 0     |
| During a selection, after the digit changed, truth 0                            | 84    | 8      | 84    | 0     |
| During a selection, after the digit changed, truth 1                            | 27    | 2      | 27    | 0     |
| Cross-fading after a selection or a reopen (either neighbouring value accepted) | 229   | 8      | 229   | 0     |
| A reopened shop's first 0.09 s: the display shows a stale 0                     | 36    | 6      | 36    | 0     |

- **A reopened shop shows a stale zero.** At every reopening that followed a visit which ended at zero (A2, A3, A4, A5, B3, B4) the digit read 0 for about the first 0.09 s and cross-faded to the real balance by about 0.30 s. At the first opening of a match (A1, B1) it showed the real value at once. The reader read the displayed 0 correctly in all 36 frames; what it read was not the real balance.
- **After a selection** the digit changes about 0.10 to 0.35 s after the selection's first frame.
- **A zero that is not a reference.** Steady zero has no independent evaluation (visit B2 is both its reference and its only long zero); zero is evaluated only in the stale openings and the selection tails.
- **Digits 3, 4 and 5 have no evidence at all**, and digit 2 is evaluated in one visit.

### 2.4 The displayed price

- The price was `1` on every card in every frame, so no reader of the price **digit** can be shown to discriminate: a reader that always answered 1 would have scored the same.
- The price **colour** separated by balance in all 4,782 settled price boxes (9 visits, correlated): balance 0: red share 0.12 to 0.14 and dark share 0.00 to 0.01; balance above 0: red share 0.00 and dark share 0.08 to 0.15.
- There is no evidence for a price other than 1 or for a price that differs between cards.

### 2.5 Settled versus transitional states

| Phase                       | Frames | Dimmest card median | Brightest card median | Most yellow pixels | Largest name-strip change |
|-----------------------------|--------|---------------------|-----------------------|--------------------|---------------------------|
| opening                     | 27     | 178 to 193          | 193 to 216            | 0                  | 74.7                      |
| settled                     | 1681   | 135 to 193          | 158 to 217            | 0                  | 10.1                      |
| animation, first 0.21 s     | 125    | 115 to 186          | 208 to 255            | 49                 | 32.0                      |
| animation, +0.15 to +0.47 s | 195    | 35 to 115           | 36 to 255             | 210                | 49.2                      |
| dark                        | 28     | 35 to 71            | 36 to 71              | 0                  | 26.1                      |
| next set fading in          | 33     | 39 to 177           | 41 to 184             | 0                  | 44.2                      |

No single measure separates the phases: the early animation overlaps the settled range in both brightness measures, and the fade-in overlaps it in dimmest-card brightness. Late animation and dark are separated by a dim card (at most 115). The largest name-strip change within settled frames (10.1) is below the largest within every other phase (26.1 to 74.7), but only maxima were tabulated, so this does not show that individual frames separate, and **no gate is defined or validated here**.

### 2.6 Negative evidence: the Common Arcana overview and gameplay

- The production title marker scored 0.378 and -0.239 on the two overview images and at most 0.014 on the 11 gameplay frames: 0 of 13 labeled as the shop.
- Run **without** the title gate, the best name score at the shop's card positions was at most 0.366 on the 13 non-store images, against a best name score of at least 0.878 on the 17 store images (the best of three positions per image); the best digit score was at most 0.326 against at least 0.804. That is separation on 13 negatives, two of them one interface.

## 3. Unreadable and false-positive observations
- **Unreadable:** the chosen card's name from about +0.27 s after a selection; every name from the dark phase until the next set fades in (about +0.53 s); the balance digit during its cross-fades; the digit's real value for about 0.3 s after a reopen; the hint line under dialogue (not a requirement).
- **Wrong readings, all in transitions:** 18 of 125 early chosen-card reads, 137 of 195 late chosen-card reads, 237 of 390 late other-card reads, 76 of 84 dark reads and 13 of 99 fade-in reads under P1; none in any settled frame.
- **High-scoring wrong or unknown readings:** up to 0.836 (P1) and 0.856 (P2, an unknown card) in the dark phase.
- **Misleading but correct readings:** the stale 0 after a reopen (a correct read of a screen that does not show the balance).

## 4. Evidence coverage

| Case                                                | Evidence                                                    | Adequate?                                                                                                      |
|-----------------------------------------------------|-------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------|
| Shop title, open versus closed                      | 30 stills and 2,528 recorded frames; production marker      | Yes, for this footage and resolution                                                                           |
| All 11 Common Arcana identities                     | all 11 read right in settled frames under P1                | Yes for identity at 1920x1080; 3 cards (Lethal Strike, Final Prey, Swift Evasion) come from one offer set each |
| Different card positions                            | 20 of 33 card-and-position combinations                     | No (13 combinations have no evidence)                                                                          |
| Ordinary hover                                      | 1,372 settled reads, 9 visits                               | Yes (no wrong read; lower scores)                                                                              |
| Cursor over a name                                  | 3 named frames, 2 cards                                     | No                                                                                                             |
| Balance, nonzero, steady                            | digit 1 in 7 visits, digit 2 in 1 visit; digits 3 to 5 none | Partly                                                                                                         |
| Balance, zero, steady                               | no independent evaluation                                   | No                                                                                                             |
| Balance after a selection and a reopen              | 8 visits (selection), 6 reopenings (stale zero)             | Yes, as observation; the stale zero is a hazard                                                                |
| Price digit                                         | always 1                                                    | No (cannot show discrimination)                                                                                |
| Price colour by balance                             | 4,782 settled boxes, 9 visits                               | Partly (one price value, correlated)                                                                           |
| Selection animation                                 | 10 selections                                               | Yes to describe; reading is unreliable in it                                                                   |
| Offer-set transition (fade-in)                      | 2 transitions                                               | No                                                                                                             |
| Shop closure                                        | 8 closings                                                  | Yes to describe; names are unreadable in it                                                                    |
| Overview as negative                                | 2 images of one interface                                   | Partly                                                                                                         |
| Other resolutions, other characters, other hardware | none                                                        | No                                                                                                             |

## 5. Limitations
- One character, one machine, one resolution, one session; two recordings; 10 selections in 8 visits (9 labeled visits); 10 offer sets; one labeler.
- The labels, the phase constants and each selection's t0 come from the footage being assessed; the reference material (overview, other recording, a named sample per digit) is kept apart from the evaluation reads, but the timeline is not independent.
- Hover is inferred from brightness (a card more than 5 gray levels lighter than at opening); the cursor position itself is not detected.
- Visit B5 is unlabeled and excluded from the card and balance tables.
- No threshold, gate or decision rule was defined, so nothing here says when a read should be trusted; it says where reads were right and wrong on this footage.
- This does not establish general recognition accuracy.

## 6. Reproducing the assessment
From the repository root, with the private recordings in a folder and the evidence images in another: `python -m scripts.arcana_recognition_assessment tests/fixtures/arcana_owner_labels/recording_truth.json <images_root> <recordings_dir>`. It decodes the two recordings sequentially by container time (they are variable frame rate), prints the tables above and takes about a minute. The committed tests cover the readers on synthetic frames, the phase and digit logic, and the consistency of the truth labels; they cannot run the real evaluation because the recordings are private.

## 7. Follow-up
The failures reported here were investigated in `docs/research/arcana_recognition_robustness.md` (failure taxonomy, why some wrong scores mislead, the timing of the stale zero by reader output, unknown cards, position effects).
