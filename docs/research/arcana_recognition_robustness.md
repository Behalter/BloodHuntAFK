# Feature #6: offline recognition robustness evaluation (2026-12-01)

A focused investigation of the failures reported by the recognition assessment (`docs/research/arcana_offline_recognition_assessment.md`). Strictly offline and non-actuating: `scripts/arcana_robustness_assessment.py` reads the private recordings and prints the tables below. It defines **no threshold, gate or timing rule** and makes no purchase or eligibility decision; where it compares scores it compares them with what settled frames produced in the same footage, which describes this sample and validates nothing. Starting HEAD `2ad59ab`. The recordings and every derived image are private and are not committed. BUG-006 stays open.

**Same limits as before:** Thor, one machine, 1920x1080, two recordings, 10 selections in 8 of 9 labeled visits, 10 offer sets, one labeler. The frames of a visit are near-duplicates: frame counts are shown beside visits and are never independent encounters. Reference and evaluation material are separated as before (P1: the Common Arcana overview as the reference; P2: the opening frames of the other recording; one named sample per digit with that visit excluded). Synthetic fixtures appear only in the tests of the code and are not gameplay evidence.

## 1. The reported deficiencies, and what each one is

| Reported deficiency                         | What the evidence shows                                                                                                                                                                   | Verdict                                                                                                                      |
|---------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------|
| Wrong reads with high scores in transitions | The 19 wrong reads that scored at or above the lowest settled score all come from the last frames before the shop is replaced, when the card area is almost black (contrast about 1 to 2) | Actual failure of the closed-set reader on a blank band; a misleading score                                                  |
| Unreadable or partly drawn names            | Names are readable until about +0.2 s after a selection; the chosen card is lost to lightning and then white; the other cards fade; the next set is legible again from about +0.7 s       | Actual loss of the information in the picture, not a defect of the reader alone                                              |
| Stale zero on a reopened shop               | The display shows 0 for the first moments of every reopening after a zero-balance close (6 of 6); the reader reports the displayed 0 correctly                                            | A display hazard; the reader is right about the screen and wrong about the balance                                           |
| Ambiguous digits during cross-fades         | The digit's winner flips from the old to the new value within about 0.05 s of the midpoint, after a selection and after a reopen                                                          | A brief real ambiguity                                                                                                       |
| Settled versus transitional results         | Settled: right in every read of every visit. Transitional: between 53% and 63% right in every visit with a selection                                                                      | Actual difference, consistent across visits                                                                                  |
| Unknown cards                               | Each of six unknown identities was read as one particular known card every time, at moderate scores                                                                                       | A limit of a closed-set argmax (an answer is always given); separable from known cards in settled frames of this sample only |
| 13 missing card-and-position combinations   | No evidence at all; where a card was seen at two or three positions the settled scores differ by at most 0.029                                                                            | Insufficient evidence, not a failure                                                                                         |

## 2. Failure taxonomy

| Class                              | Description                                                         | Where it was seen                                                   |
|------------------------------------|---------------------------------------------------------------------|---------------------------------------------------------------------|
| F1 Overlay on the name             | Border and lightning drawn over the chosen card's name              | early chosen card: 18 of 125 reads wrong                            |
| F2 White-out                       | The chosen card becomes a plain white card                          | late chosen card: 137 of 195 wrong                                  |
| F3 Fade-out                        | The other cards lose contrast and disappear                         | late other cards: 237 of 390 wrong                                  |
| F4 Blank band                      | The card area is almost black while the shop title is still present | dark panel: 76 of 84 wrong, including every high-scoring wrong read |
| F5 Ghost cards with shard patterns | The next set fades in under white shard patterns                    | fade-in: 13 of 99 wrong                                             |
| F6 Unknown card                    | A card the reference lacks is read as a particular known card       | all six unknown identities, every read                              |
| H1 Stale digit                     | The balance display shows the previous 0 after a reopen             | 6 of 6 reopenings after a zero close                                |
| H2 Cross-fade                      | Two digits are blended                                              | after every selection and every such reopen                         |
| E1 Missing evidence                | Combinations, digits and cases with no observation                  | see section 7                                                       |

F1 to F5 are wrong reads in frames whose names are not fully drawn; none occurred in a settled frame (0 of 5,124 wrong). F4 matters most because the shop title is still present in those frames, so a reader gated only by the title would still attempt a read.

### Where each failure sits in the sequence (P1)

| where in the sequence                                             | reads | right | wrong | wrong reads' score min / median / max | right reads' contrast min / median / max | wrong reads' contrast min / median / max | most frequent wrong reads                                                    |
|-------------------------------------------------------------------|-------|-------|-------|---------------------------------------|------------------------------------------|------------------------------------------|------------------------------------------------------------------------------|
| settled (opening, hover, after a set change)                      | 5124  | 5124  | 0     | -                                     | 53.8 / 74.3 / 84.1                       | -                                        | -                                                                            |
| early animation, chosen card (border and lightning over the name) | 125   | 107   | 18    | 0.000 / 0.128 / 0.262                 | 0.1 / 56.7 / 70.5                        | 0.0 / 0.1 / 28.9                         | first_blood read as lethal_strike (6); boss_hunter read as lethal_strike (3) |
| early animation, other cards                                      | 250   | 250   | 0     | -                                     | 29.4 / 66.2 / 82.7                       | -                                        | -                                                                            |
| late animation, chosen card (white-out)                           | 195   | 58    | 137   | 0.000 / 0.230 / 0.430                 | 0.0 / 65.5 / 69.7                        | 0.0 / 25.1 / 85.0                        | first_blood read as ironclad (27); chain_lightning read as ironclad (26)     |
| late animation, other cards (fading out)                          | 390   | 153   | 237   | 0.084 / 0.103 / 0.266                 | 0.8 / 11.2 / 34.5                        | 0.4 / 0.8 / 0.9                          | iron_body read as lethal_strike (35); indomitable read as lethal_strike (35) |
| dark panel (cards gone)                                           | 84    | 8     | 76    | 0.109 / 0.378 / 0.836                 | 0.5 / 0.5 / 1.0                          | 0.3 / 0.8 / 36.3                         | boss_hunter read as ironclad (5); iron_body read as ironclad (5)             |
| next set fading in (ghost cards, shard patterns)                  | 99    | 86    | 13    | 0.233 / 0.274 / 0.464                 | 2.3 / 37.3 / 62.0                        | 35.5 / 45.6 / 61.2                       | swift_evasion read as final_prey (5); swift_evasion read as ironclad (3)     |

### Why some scores mislead (P1)

Settled frames produced 5124 right reads with a lowest score of 0.525, a median of 0.884 and a lowest margin of 0.182. Wrong reads outside settled frames compared with those figures (a comparison, not a threshold):

| category                                                          | wrong reads | score at or above the lowest settled right score | score at or above the settled median | margin at or above the lowest settled right margin | highest wrong score | highest wrong margin |
|-------------------------------------------------------------------|-------------|--------------------------------------------------|--------------------------------------|----------------------------------------------------|---------------------|----------------------|
| early animation, chosen card (border and lightning over the name) | 18          | 0                                                | 0                                    | 0                                                  | 0.262               | 0.012                |
| late animation, chosen card (white-out)                           | 137         | 0                                                | 0                                    | 0                                                  | 0.430               | 0.123                |
| late animation, other cards (fading out)                          | 237         | 0                                                | 0                                    | 0                                                  | 0.266               | 0.049                |
| dark panel (cards gone)                                           | 76          | 19                                               | 0                                    | 17                                                 | 0.836               | 0.419                |
| next set fading in (ghost cards, shard patterns)                  | 13          | 0                                                | 0                                    | 0                                                  | 0.464               | 0.056                |

The wrong reads with the highest scores:

| recording | visit | container time (s) | offset from selection (s) | role   | truth         | read as       | score | margin | contrast |
|-----------|-------|--------------------|---------------------------|--------|---------------|---------------|-------|--------|----------|
| B         | B3    | 135.942            | +0.52                     | chosen | boss_hunter   | first_blood   | 0.836 | 0.412  | 2.3      |
| B         | B3    | 135.942            | +0.52                     | other  | swift_evasion | deep_freeze   | 0.820 | 0.419  | 2.3      |
| B         | B4    | 212.731            | +0.52                     | other  | deep_freeze   | lethal_strike | 0.810 | 0.336  | 1.9      |
| B         | B3    | 135.942            | +0.52                     | other  | deep_freeze   | indomitable   | 0.808 | 0.369  | 2.2      |
| B         | B4    | 212.731            | +0.52                     | other  | indomitable   | iron_body     | 0.790 | 0.308  | 1.8      |
| A         | A1    | 35.115             | +0.52                     | other  | boss_hunter   | lethal_strike | 0.780 | 0.400  | 1.0      |

Against the three settled minima together (score 0.525, contrast 53.8, margin 0.182); these minima come from the same footage, so this describes the sample and is not a rule:

| wrong reads outside settled frames | score >= lowest settled | contrast >= lowest settled | margin >= lowest settled | score and contrast | score and margin | contrast and margin | all three |
|------------------------------------|-------------------------|----------------------------|--------------------------|--------------------|------------------|---------------------|-----------|
| 481                                | 19                      | 41                         | 17                       | 0                  | 16               | 0                   | 0         |

**What the numbers say.** Every wrong read that scored at or above the lowest settled right score (19 of 481) is a blank-band read in the dark phase; the other phases never exceeded 0.464 (the fade-in; the animation phases 0.430). Any one of the three measures alone lets some wrong reads through (score 19, contrast 41, margin 17 of 481); no wrong read matched the settled minimum on score and contrast together, or on contrast and margin together, in this sample. The minima come from the same footage, so this describes the sample: it is not a rule, and it has not been validated on anything else.

A visual check of the last frames of a closing selection confirms the cause: at about +0.50 s the panel is almost black with faint ghost outlines, the title is still recognized, and the name band has almost no contrast, so a normalized correlation there has nothing to measure and still returns a sizeable number.

### Contrast and errors (P1)

| name-band contrast (std of gray), tabulation bins | reads | wrong | wrong share | wrong reads' score min / median / max |
|---------------------------------------------------|-------|-------|-------------|---------------------------------------|
| 0 to 15                                           | 496   | 370   | 75%         | 0.000 / 0.107 / 0.836                 |
| 15 to 30                                          | 96    | 27    | 28%         | 0.151 / 0.228 / 0.321                 |
| 30 to 45                                          | 134   | 38    | 28%         | 0.165 / 0.236 / 0.379                 |
| 45 to 60                                          | 162   | 21    | 13%         | 0.274 / 0.323 / 0.464                 |
| 60 to 255                                         | 5379  | 25    | 0%          | 0.315 / 0.409 / 0.457                 |

### Profile over the selection sequence (P1)

| offset from the selection's first frame | chosen: right/reads | chosen: mean score | other: right/reads | other: mean score | next set fading in: right/reads |
|-----------------------------------------|---------------------|--------------------|--------------------|-------------------|---------------------------------|
| -0.1 to +0.0 s                          | 36/36               | 0.84               | 72/72              | 0.86              | -                               |
| +0.0 to +0.1 s                          | 38/56               | 0.58               | 112/112            | 0.86              | -                               |
| +0.1 to +0.2 s                          | 61/61               | 0.79               | 122/122            | 0.86              | -                               |
| +0.2 to +0.3 s                          | 28/60               | 0.41               | 96/120             | 0.67              | -                               |
| +0.3 to +0.4 s                          | 0/63                | 0.31               | 1/126              | 0.10              | -                               |
| +0.4 to +0.5 s                          | 2/57                | 0.19               | 3/114              | 0.15              | -                               |
| +0.5 to +0.6 s                          | 0/15                | 0.41               | 5/30               | 0.52              | 20/24                           |
| +0.6 to +0.7 s                          | -                   | -                  | -                  | -                 | 30/39                           |
| +0.7 to +0.8 s                          | -                   | -                  | -                  | -                 | 36/36                           |
| +0.8 to +0.9 s                          | -                   | -                  | -                  | -                 | -                               |

A descriptive picture of one session: the chosen card is right before the border reaches it (-0.1 to 0.0 s), partly lost under the lightning (0.0 to 0.1 s: 38 of 56), readable again between the flashes (0.1 to 0.2 s: 61 of 61), and gone from +0.3 s on; the other cards stay right until about +0.2 s and fall away after +0.3 s; the next set is mostly legible again from +0.5 s (20 of 24), 30 of 39 at +0.6 to +0.7 s and 36 of 36 at +0.7 to +0.8 s. These are observations of ten selections, not timing rules.

### Cross-recording reader and unknown cards (P2)

| where in the sequence                                             | reads | right | wrong | wrong reads' score min / median / max | right reads' contrast min / median / max | wrong reads' contrast min / median / max | most frequent wrong reads                                                  |
|-------------------------------------------------------------------|-------|-------|-------|---------------------------------------|------------------------------------------|------------------------------------------|----------------------------------------------------------------------------|
| settled (opening, hover, after a set change)                      | 2843  | 2843  | 0     | -                                     | 53.8 / 74.8 / 81.4                       | -                                        | -                                                                          |
| early animation, chosen card (border and lightning over the name) | 76    | 66    | 10    | 0.000 / 0.197 / 0.256                 | 0.0 / 56.5 / 70.5                        | 0.0 / 23.7 / 28.9                        | first_blood read as lethal_strike (3); first_blood read as boss_hunter (3) |
| early animation, other cards                                      | 137   | 137   | 0     | -                                     | 29.9 / 67.7 / 81.4                       | -                                        | -                                                                          |
| late animation, chosen card (white-out)                           | 116   | 36    | 80    | -0.024 / 0.219 / 0.407                | 0.0 / 63.6 / 69.7                        | 0.0 / 31.7 / 85.0                        | first_blood read as ironclad (27); boss_hunter read as ironclad (21)       |
| late animation, other cards (fading out)                          | 215   | 114   | 101   | -0.034 / -0.000 / 0.120               | 0.5 / 6.7 / 33.6                         | 0.7 / 0.7 / 0.8                          | iron_body read as boss_hunter (20); indomitable read as lethal_strike (14) |
| dark panel (cards gone)                                           | 48    | 3     | 45    | 0.068 / 0.328 / 0.847                 | 0.5 / 0.6 / 1.0                          | 0.3 / 0.8 / 36.3                         | boss_hunter read as ironclad (6); iron_body read as ironclad (6)           |
| next set fading in (ghost cards, shard patterns)                  | 49    | 47    | 2     | 0.442 / 0.448 / 0.454                 | 2.3 / 36.7 / 60.5                        | 59.9 / 60.1 / 60.3                       | boss_hunter read as ironclad (1); indomitable read as ironclad (1)         |

Settled known cards under P2: 2843 right reads, lowest score 0.864.

| evaluated frames                             | card the reference did not contain | settled reads | highest settled score | reference it was read as (count) | transitional reads | highest transitional score |
|----------------------------------------------|------------------------------------|---------------|-----------------------|----------------------------------|--------------------|----------------------------|
| A frames, reference from the other recording | chain_lightning                    | 514           | 0.443                 | indomitable (514)                | 105                | 0.520                      |
| A frames, reference from the other recording | close_quarters                     | 483           | 0.452                 | boss_hunter (483)                | 103                | 0.498                      |
| A frames, reference from the other recording | lethal_strike                      | 127           | 0.415                 | final_prey (127)                 | 34                 | 0.429                      |
| B frames, reference from the other recording | deep_freeze                        | 897           | 0.342                 | ironclad (897)                   | 173                | 0.856                      |
| B frames, reference from the other recording | final_prey                         | 82            | 0.477                 | iron_body (82)                   | 35                 | 0.476                      |
| B frames, reference from the other recording | swift_evasion                      | 178           | 0.393                 | iron_body (178)                  | 52                 | 0.386                      |

Under P2 every settled read of a card that the reference contained was right (lowest score 0.864). The six unknown identities (three in each direction) were each read as one specific known card for every settled frame, at scores of at most 0.477, so in settled frames there is a gap between a known card (at least 0.864) and an unknown one (at most 0.477). In transitions the gap closes: an unknown card reached 0.856. With only six unknown identities and no case of a twelfth card, this says little about how an unfamiliar card would be treated.

### Card-and-position coverage and position effect (P1)

| card            | left                                   | middle                                 | right                                  |
|-----------------|----------------------------------------|----------------------------------------|----------------------------------------|
| boss_hunter     | 623/623 reads, 3 visit(s), lowest 0.63 | 326/326 reads, 2 visit(s), lowest 0.75 | no evidence                            |
| chain_lightning | no evidence                            | 107/107 reads, 1 visit(s), lowest 0.78 | 514/514 reads, 3 visit(s), lowest 0.88 |
| close_quarters  | no evidence                            | 268/268 reads, 1 visit(s), lowest 0.91 | 215/215 reads, 2 visit(s), lowest 0.91 |
| deep_freeze     | 194/194 reads, 1 visit(s), lowest 0.88 | 525/525 reads, 2 visit(s), lowest 0.89 | 178/178 reads, 1 visit(s), lowest 0.88 |
| final_prey      | no evidence                            | 82/82 reads, 1 visit(s), lowest 0.91   | no evidence                            |
| first_blood     | 230/230 reads, 2 visit(s), lowest 0.84 | 87/87 reads, 1 visit(s), lowest 0.91   | no evidence                            |
| indomitable     | 356/356 reads, 2 visit(s), lowest 0.86 | no evidence                            | 194/194 reads, 1 visit(s), lowest 0.85 |
| iron_body       | no evidence                            | 186/186 reads, 2 visit(s), lowest 0.84 | 525/525 reads, 2 visit(s), lowest 0.84 |
| ironclad        | no evidence                            | 127/127 reads, 1 visit(s), lowest 0.92 | 82/82 reads, 1 visit(s), lowest 0.93   |
| lethal_strike   | 127/127 reads, 1 visit(s), lowest 0.92 | no evidence                            | no evidence                            |
| swift_evasion   | 178/178 reads, 1 visit(s), lowest 0.53 | no evidence                            | no evidence                            |

Combinations with no evidence: 13 of 33.

| card (seen at two or more positions) | mean settled score by position        | largest difference between positions |
|--------------------------------------|---------------------------------------|--------------------------------------|
| boss_hunter                          | left 0.751, middle 0.756              | 0.006                                |
| chain_lightning                      | middle 0.856, right 0.885             | 0.029                                |
| close_quarters                       | middle 0.912, right 0.911             | 0.001                                |
| deep_freeze                          | left 0.895, middle 0.897, right 0.895 | 0.001                                |
| first_blood                          | left 0.910, middle 0.912              | 0.002                                |
| indomitable                          | left 0.864, right 0.865               | 0.001                                |
| iron_body                            | middle 0.839, right 0.839             | 0.000                                |
| ironclad                             | middle 0.928, right 0.928             | 0.001                                |

Thirteen of the 33 combinations have no evidence. For the eight cards seen at two or three positions the mean settled score differs between positions by at most 0.029 (Chain Lightning) and by 0.006 or less for the other seven, so nothing in the evidence suggests position matters. That is a statement about the covered combinations only: the 13 uncovered ones, including Boss Hunter on the right, Final Prey on the left and right, Lethal Strike in the middle and on the right, and Swift Evasion in the middle and on the right, are **untested, which is different from failing**. The lowest settled scores sit where the cursor covers a name (Swift Evasion left 0.53, Boss Hunter left 0.63).

### Stale zero on a reopened shop

| visit | real balance | what preceded it           | digit the reader showed (from seconds after the opening) | last second a wrong digit was read | reads the real digit for good from (s) |
|-------|--------------|----------------------------|----------------------------------------------------------|------------------------------------|----------------------------------------|
| A A1  | 1            | start of the match         | 1 from 0.01                                              | none                               | 0.01                                   |
| A A2  | 1            | a visit that ended at zero | 0 from 0.01 then 1 from 0.16                             | 0.15                               | 0.16                                   |
| A A3  | 1            | a visit that ended at zero | 0 from 0.01 then 1 from 0.18                             | 0.16                               | 0.18                                   |
| A A4  | 1            | a visit that ended at zero | 0 from 0.02 then 1 from 0.18                             | 0.16                               | 0.18                                   |
| A A5  | 1            | a visit that ended at zero | 0 from 0.01 then 1 from 0.18                             | 0.16                               | 0.18                                   |
| B B1  | 1            | start of the match         | 1 from 0.00                                              | none                               | 0.00                                   |
| B B2  | 0            | a visit that ended at zero | 0 from 0.01                                              | none                               | 0.01                                   |
| B B3  | 2            | a visit that ended at zero | 0 from 0.01 then 2 from 0.18                             | 0.16                               | 0.18                                   |
| B B4  | 2            | a visit that ended at zero | 0 from 0.00 then 2 from 0.18                             | 0.16                               | 0.18                                   |
| B B5  | unlabeled    | a visit that ended at zero | 0 from 0.01                                              | -                                  | no truth                               |

By the reader's output the real digit is read for good from 0.16 to 0.18 s after a stale opening, with the wrong digit last read at 0.15 to 0.16 s. By eye the zero stays clean until about 0.09 s and the cross-fade ends near 0.30 s; the reader's winner changes at the midpoint of that cross-fade. First openings of a match (A1, B1) showed the real value at once; B2 opened at zero (nothing to be stale about); B5 is unlabeled, so its zero cannot be called stale or real.

### Balance cross-fades

| after a selection (offset from its first frame) | reads | old value | new value | neither | margin min / median / max |
|-------------------------------------------------|-------|-----------|-----------|---------|---------------------------|
| +0.10 to +0.15 s                                | 33    | 33        | 0         | 0       | 0.070 / 0.319 / 0.363     |
| +0.15 to +0.20 s                                | 28    | 15        | 13        | 0       | 0.007 / 0.157 / 0.299     |
| +0.20 to +0.25 s                                | 31    | 0         | 31        | 0       | 0.180 / 0.273 / 0.320     |
| +0.25 to +0.30 s                                | 29    | 0         | 29        | 0       | 0.296 / 0.321 / 0.348     |
| +0.30 to +0.35 s                                | 30    | 0         | 30        | 0       | 0.242 / 0.339 / 0.358     |


| after a reopen (seconds from the opening, visits that open stale) | reads | read as 0 | read as another digit | margin min / median / max |
|-------------------------------------------------------------------|-------|-----------|-----------------------|---------------------------|
| 0.00 to 0.05 s                                                    | 19    | 19        | 0                     | 0.207 / 0.309 / 0.356     |
| 0.05 to 0.10 s                                                    | 18    | 18        | 0                     | 0.146 / 0.308 / 0.350     |
| 0.10 to 0.15 s                                                    | 18    | 18        | 0                     | 0.001 / 0.213 / 0.330     |
| 0.15 to 0.20 s                                                    | 18    | 5         | 13                    | 0.007 / 0.121 / 0.255     |
| 0.20 to 0.25 s                                                    | 18    | 0         | 18                    | 0.106 / 0.270 / 0.325     |
| 0.25 to 0.30 s                                                    | 18    | 0         | 18                    | 0.281 / 0.345 / 0.358     |

After a selection the digit's winner is the old value for every read up to +0.15 s, mixed between +0.15 and +0.20 s (15 old, 13 new, smallest margin 0.007), and the new value for every read from +0.20 s (90 of 90). After a stale reopen it is 0 up to 0.15 s, mixed between 0.15 and 0.20 s, and the real digit from 0.20 s. The ambiguity is confined to about 0.05 s around the midpoint in this sample.

### By recording, visit and offer set (P1)

| recording and visit | offer set(s), card initials in position order | settled reads right/total | transitional reads right/total |
|---------------------|-----------------------------------------------|---------------------------|--------------------------------|
| A A1                | bo/ir/ch                                      | 294/294                   | 56/105                         |
| A A2                | le/ir/cl                                      | 381/381                   | 64/102                         |
| A A3                | in/ir/cl                                      | 264/264                   | 56/102                         |
| A A4                | fi/bo/ch                                      | 444/444                   | 60/105                         |
| A A5                | in/cl/ch                                      | 804/804                   | 56/105                         |
| B B1                | fi/fi/ir                                      | 246/246                   | 55/105                         |
| B B2                | bo/de/ir                                      | 1023/1023                 | -                              |
| B B3                | bo/de/ir; sw/bo/de                            | 1086/1086                 | 156/261                        |
| B B4                | de/ch/in; de/fi/in                            | 582/582                   | 159/258                        |

Settled reads were right in every visit (A1 to A5, B1 to B4); transitional reads were between 53% and 63% right in every visit with a selection. B2 had no selection and so no transitional reads.

## 3. What cannot be resolved from the existing evidence
- **A rule for when a read can be trusted.** The comparisons above describe what settled frames produced in this footage; nothing here can be validated against independent footage, so no threshold, gate or timing rule is offered.
- **The 13 untested combinations** (and the steady zero, digits 3 to 5, any price other than 1, and the cursor over a name beyond three frames) need offer sets and balances that the recordings do not contain. Nothing here shows they would fail; no further owner gameplay is requested, and it would be needed only if a reader is to be relied on at those positions or values.
- **Unknown-card behavior** beyond six identities, and any twelfth card.
- **Other characters, resolutions, machines and sessions.**
- **B5** (unlabeled).

## 4. Reproducing
From the repository root: `python -m scripts.arcana_robustness_assessment tests/fixtures/arcana_owner_labels/recording_truth.json <images_root> <recordings_dir>` (about a minute; it needs the private recordings and the overview screenshots). It builds on `prepare()` in `scripts/arcana_recognition_assessment.py`, whose own output is unchanged by that factoring. The committed tests exercise every analysis on synthetic inputs and mutation checks of them pass; they cannot run the real evaluation.
