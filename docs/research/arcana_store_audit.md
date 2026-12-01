# Feature #6: Weighted Arcana Store (audit, offline design and test preparation)

> **Superseded in part (2026-12-01).** Owner-confirmed mechanics and the first owner recordings change several statements below: there is no one-purchase-per-round or per-visit limit, every card costs 1, points are earned at match start and after the four waves before the boss, reopening the store is not an earning event, acquired bonuses reset each match, and the screen is titled BLESSING SHOP. See `docs/research/arcana_requirements_reconciliation.md`.

Status: **offline only.** Five pure modules with tests: `arcana_catalog`, `arcana_ranking`, `arcana_recognition`, `arcana_controller` and `input_arbiter`. **Nothing in the runtime imports them** (a test pins this), there is no setting yet, and **no input of any kind exists**. Frozen RC3 is untouched. Purchases stay disabled until the store's real UI, currency mechanics and purchase acknowledgement have been verified on the gaming PC.

Evidence labels: **source** (code read), **frames** (individual frames I looked at in the two Nov 28 recordings), **dev-test** (offline tests), **hypothesis** (not demonstrated), **needed** (gaming-PC evidence).

## 1. What the repository already knows about the store

| Fact                                                                                                                                                                                                    | Evidence                                                                    |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------|
| The store is recognized as the `blessing_shop` screen: the title "BLESSING SHOP" (a 140x30 px marker at 1920x1080, `post_shop`), score 0.999 on the original reference clip                             | source, `WAVE_AWARE_PLAN.md`                                                |
| While it is open the Rune HUD is hidden: all 45 `blessing_shop` rows of one session have a visible Rune of `unknown`                                                                                    | source, `WAVE_AWARE_PLAN.md`                                                |
| A pending Rune action aborts under the overlay (RC3 finding A); P0 diagnostics are accepted, P1 (a fix) is not approved                                                                                 | source, `overlay_pending_acknowledgement.md`                                |
| The store appeared by itself before a boss in the original reference clip ("with different cards") but **zero times in 805 s** of RC3 session 2, and in session 1 only when the owner opened it by hand | source                                                                      |
| The owner opens it by hand; the in-game HUD carries an "ARCANA STORE" tag with a number and what looks like a **G** key cap, and an "ACQUIRED xNN" counter                                              | frames (3 frames; the meaning of the number and the key are **hypotheses**) |
| The wave phase detector, the post-match classifier and `combine()` already label an open store; nothing reads what is inside it                                                                         | source                                                                      |
| The input path is the runtime's guarded click (`click_local`, `safe_input`, focus and geometry checks) and the guarded routine pattern used for smelting                                                | source                                                                      |

**Neither available recording contains a store frame** (0 `blessing_shop` samples in 385). The only store image in the repository is the 140x30 title crop. There is therefore nothing to build or measure a currency, offer or confirmation reader on.

## 2. Safe conditions for entering or using the store (design)

The store takes over the screen and hides the Rune HUD, so a purchase can interfere with the core bot. A purchase would be allowed only when ALL of these hold on one observation (each a separate, tested hold reason in the controller):

1. focus is correct and the bot is not paused;
2. the store is **open and stable** (the label held for the settling window);
3. the wave phase is `preparation` (never combat, never the post-match flow);
4. **no Rune action is pending or due** (a pending cancel aborts under the overlay);
5. the input arbiter has granted the lease (no Chrono flow, no pending Rune, no closeout, no smelting, no startup navigation in progress);
6. the currency and the price of the chosen card are **read** (unread is not zero);
7. the chosen card is in the owner's catalog, worth buying, and affordable.

**Opening the store** is not designed yet: the opening control (the **G** key on the HUD tag is a hypothesis) and whether opening it is safe mid-wave are unverified. The first controller only acts when the store is already open (the owner opened it, or the game opened it before a boss).

## 3. What was built

- **Catalog** (`arcana_catalog.py`): the owner supplies the cards Thor can be offered. Each card has readable names, effect ratings (-5 to 5) in six fixed categories (damage, wave clear, boss utility, survivability, utility, economy) and an optional cost. Names match exactly after normalization; an ambiguous name, an unknown effect, a non-finite or out-of-range value is rejected when the catalog loads. **No real card is shipped**: inventing card effects would be guessing.
- **Ranking** (`arcana_ranking.py`): deterministic weighted selection. Weights, in the order the owner stated for Thor: damage 5, wave clear 5, boss utility 3, survivability 2, utility 1, economy 1 (**approved as provisional and editable**; they are data and every one can be replaced). **Policy (PM, 2026-12-01): buy the best affordable positive-value recognized card.** Going down the ranking: a card not scoring above zero ends the search (nothing worth buying); a card whose price is unread, ambiguous or invalid cannot be skipped over (a better card might be affordable), so it **holds**; an unaffordable card is passed over and recorded and the next-best is considered; the first affordable positive-value card is bought. An unreadable price *below* an affordable better card does not matter. Unknown cards are excluded and never block a recognized purchase; unread or invalid currency holds (unless nothing is worth buying, which is a skip); nothing affordable and positive is a skip. The choice does not depend on slot order; ties break on damage, then wave clear, then the lower price, then the lower slot. Every offer's contributions and the passed-over cards are returned. **Saving currency for a better card is deliberately not implemented**: it needs the game's real Arcana economy, so it can be designed separately once that is understood. A consequence worth knowing: buying the best affordable card now spends currency a later, better card might have needed.
- **Recognition interface** (`arcana_recognition.py`): the only reading that exists is the store state. Currency, offers and the purchase acknowledgement are reported as **unread**, never as zero or empty.
- **Controller** (`arcana_controller.py`): default OFF, and a **dry run until the UI is verified** (it records what it would have bought and returns no action). With both gates on: one click outstanding at a time; acknowledged by the currency falling by exactly the price (**an unverified proposal**); bounded per transaction, per visit, per earning round and by a failure breaker (the flat three-clicks-per-session placeholder was replaced, see section 7.5); never retried after an unconfirmed click; a closed store, a focus loss or a pause with a click outstanding is **unconfirmed**, never assumed to have worked; an unconfirmed purchase blocks later visits until the operator clears it.
- **Input arbiter** (`input_arbiter.py`, shared with Feature #7): one lease at a time, never preempted (the longest any controller waits is the holder's ttl); a higher-priority owner in progress blocks every lower one. Priority: Chrono flow, pending Rune, closeout, smelting, startup navigation, Arcana purchases.

## 4. Tests and measurements

129 offline tests (60 for the foundation, 21 for the affordable positive-value policy, 48 for the owner-verified catalog) with synthetic `TEST_*` cards: catalog validation (16 rejection cases), the priority order, determinism and slot-order independence, tie-breaks, unknown and unread handling, affordability, the controller's gates and acknowledgement paths, the arbiter's priority and lease rules, and import purity. **84 deliberate defects are caught** (36 for the foundation, 15 for the policy, 33 for the catalog work) (a wrong weight order, unknown cards bought, unread currency treated as zero, a second click while waiting, any currency drop counted as an acknowledgement, no timeout, a store close counted as success, ignored focus loss, no visit or session limit, a cleared operator latch, a lease that is preempted or never expires, reversed priority, and more).

Costs (development machine): ranking three offers from a 60-card catalog 8.6 microseconds; a controller step 12 microseconds with the store open, 1 with it closed; an arbiter request 0.7 microseconds; building a 60-card catalog 0.2 ms once. No image work exists yet, so there is no recognition cost to measure.

## 5. Evidence needed from the gaming PC (nothing below blocks further offline work)

1. **Recordings or screenshots of the open store** at 1920x1080: all three offers visible, then after a purchase, then with too little currency, then closing.
2. **What the number on the HUD tag is** and whether it is the spendable currency; where the currency is shown inside the store.
3. **The three offers' layout:** tile positions, where the name, the price and the card art are, whether a price can be misread.
4. **The purchase action:** the control (click, key), whether there is a confirmation dialog, what the screen shows immediately after, and **what a failed purchase looks like**.
5. **The opening control** (the G key?), when the game opens the store itself, whether it pauses the game, and how to close it.
6. **The card list for Thor** with the name each card shows and what it does, to author the catalog (the owner's call; weights stay data).
7. Whether the store can be open **during combat** and what the bot's Rune logic should do meanwhile (P1 is not approved).

## 6. Next supervised validation step

None yet: there is nothing input-capable. After items 1 to 4 arrive, the next step is read-only: add the currency and offer readers, measure them on those frames (and their cost), and only then design the first single-click purchase for supervised testing, default OFF, behind its own approval.

## 7. Owner-verified Common Arcana catalog (2026-12-01)

Source: the owner's two private 1920x1080 screenshots of the Blood Hunt > Hero > Arcana **overview** page, as recorded in GitHub Issue #6. **They are not the live three-offer purchase screen, and neither the screenshots nor any account identifier are in this repository** (a test checks the data directory holds only the two JSON files, no image, no digit run that could be an id).

### 7.1 Facts, kept apart from strategy

| Where                                                                                                                       | Holds                                                                                                                                                                                                          |
|-----------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **[Renamed 2026-12-01 to `common_catalog.json`; see the requirements baseline, N1]** `data/arcana/thor_common_catalog.json` | **Facts only:** names, the on-screen text as recorded, the numbers in it, the condition, what duplicates do. No rating, weight, score, price or cost (a facts file carrying one is rejected).                  |
| `data/arcana/thor_strategy_provisional.json`                                                                                | **Provisional strategy only:** ordinal 0 to 5 ratings per category, status `provisional`, basis text saying they are not measured. Applied on top of the facts, editable, replaceable without touching a fact. |

The facts (names exactly as read; effects as recorded):

| Card            | On-screen effect (as recorded)                                                                                                        |
|-----------------|---------------------------------------------------------------------------------------------------------------------------------------|
| Lethal Strike   | Total Damage Bonus +10%                                                                                                               |
| Deep Freeze     | Damage has a 3% chance to freeze enemies for 0.5 s; frozen enemies explode on defeat. Duplicate Arcana increase the explosion damage. |
| Chain Lightning | Damage has a 20% chance to trigger chain lightning against multiple targets. Duplicate Arcana increase the trigger chance.            |
| Close Quarters  | 20% bonus damage against close-range enemies                                                                                          |
| First Blood     | 30% bonus damage against healthy enemies                                                                                              |
| Boss Hunter     | 20% bonus damage against bosses                                                                                                       |
| Final Prey      | 30% increase to Ultimate Ability charge speed (**not** Awakening Rune charge or cooldown)                                             |
| Iron Body       | 15% Health Bonus                                                                                                                      |
| Indomitable     | 5% Damage Reduction                                                                                                                   |
| Ironclad        | 5% Block Rate                                                                                                                         |
| Swift Evasion   | 2% Dodge Rate                                                                                                                         |

**[Superseded in part 2026-12-01: 'one Arcana is earned per round' is wrong (see M2 in the requirements baseline); 'three random offers' is unverified.]** Owner-confirmed mechanics, recorded as such: **three random offers per selection, no reroll, cards can repeat, bonuses stack cumulatively, one Arcana is earned per round.** The text that goes with them states what is *not* known: earning one Arcana per round does **not** establish a card price; no price, balance display or purchase acknowledgement has been observed, so the catalog carries **no cost for any card** and `mechanics.price` is null.

### 7.2 The provisional ratings and what they produce

Under the approved weights (damage 5, wave clear 5, boss utility 3, survivability 2, utility 1, economy 1, **unchanged and configurable**):

| Card            | Provisional ratings               | Weighted score |
|-----------------|-----------------------------------|----------------|
| Lethal Strike   | damage 4, wave clear 4            | 40             |
| Chain Lightning | damage 2, wave clear 5            | 35             |
| Close Quarters  | damage 3, wave clear 3            | 30             |
| First Blood     | damage 3, wave clear 3            | 30             |
| Deep Freeze     | damage 1, wave clear 2, utility 1 | 16             |
| Final Prey      | damage 1, wave clear 1, utility 2 | 12             |
| Boss Hunter     | boss utility 4                    | 12             |
| Iron Body       | survivability 3                   | 6              |
| Indomitable     | survivability 2                   | 4              |
| Ironclad        | survivability 1                   | 2              |
| Swift Evasion   | survivability 1                   | 2              |

These are **ordinal judgements from the owner's stated objective, not measurements and not damage models.** They put the owner's four tentative clear-speed candidates (Lethal Strike, Chain Lightning, Close Quarters, First Blood) above everything else and Boss Hunter above every survivability card; no effect is counted under both damage and boss utility. Two cards tie exactly (Close Quarters and First Blood have identical ratings): the tie-break (damage, wave clear, lower price, lower slot) picks the lower slot, deterministically. Survivability as a *run-completion guardrail* (prefer it when a run is defensively weak) needs run state and is **not** modeled; the static weights make it a low priority, as stated.

### 7.3 Three random, non-rerollable offers

The ranking compares **only the three offers shown**, never the pool of eleven. A reading with fewer or more than three offers is a failed reading and **holds**. The same card may appear twice in one set (each slot is ranked on its own; equal cards resolve to the cheaper, then the lower slot). There is no reroll action anywhere in the code (a test checks). All **165 possible three-card sets** are checked against an independent oracle written over the raw data, in every slot order, plus **3,000 seeded random scenarios** (unknown cards, unread, ambiguous or invalid prices, invalid currency) for the policy's invariants: only an offered, recognized, positive-value, affordable card is ever chosen.

### 7.4 Repeats and cumulative stacks

- Bonuses stack cumulatively, so a repeat scores like the first copy by default.
- **Owned counts are used only when verified.** `arcana_ledger` records an acquisition only with a statement of the evidence that verified it, starts with `history_complete = False` (so every count is a lower bound and `exact()` is `None`), and is **never** updated by the ranking or by the controller: a currency drop is not verification.
- **Chain Lightning** (duplicates increase the trigger chance) and **Deep Freeze** (duplicates increase the explosion damage) are recorded as increases with an **unstated amount**. The ranking flags them in `stack_notes` ("amount not stated by the game; not scored"; "owned at least N" when verified) and does **not** change their score. The shipped strategy contains **no** per-stack improvement. If the owner later learns a number, it can go into `duplicate_delta` (a catalog fact needs an `amount_source`); tests show a supplied delta scores exactly `delta x owned x weight` and only for verified copies.
- The effect of a first copy versus a duplicate on the plain stat cards (additive or multiplicative) is not stated and is not modeled.

### 7.5 Purchase limits, reviewed

**[Superseded 2026-12-01: the premise 'one Arcana is earned per round' is wrong; the real bound is the point balance. See the requirements baseline.]** The earlier controller allowed three clicks per whole session. One Arcana is earned per round and a session spans many rounds, so that cap would have ended valid farming after three purchases (a test now buys 60 times in a row). **Replaced by limits that match the mechanics:**

| Limit                                                                                            | Default                | Purpose                                                                                                                         |
|--------------------------------------------------------------------------------------------------|------------------------|---------------------------------------------------------------------------------------------------------------------------------|
| One click outstanding                                                                            | always                 | nothing else is clicked until the click is acknowledged or has timed out                                                        |
| Per transaction                                                                                  | no retry               | an unconfirmed click ends the visit and asks the operator                                                                       |
| **[Superseded 2026-12-01: see docs/research/arcana_requirements_baseline.md]** Per visit         | 1 purchase             | one purchase per store opening (configurable)                                                                                   |
| **[Superseded 2026-12-01: see docs/research/arcana_requirements_baseline.md]** Per earning round | 1 purchase             | when the runtime supplies a round identifier (configurable); one Arcana is earned per round                                     |
| Failure breaker                                                                                  | 3 unconfirmed in a row | stops until the operator resets it; **one confirmed purchase resets the count**, so it never stops a session that keeps working |
| Runaway ceiling                                                                                  | 1000 clicks            | a guard far above any plausible session, not an operative limit                                                                 |

The right operative numbers still depend on the real UI and economics: whether purchases can be deferred, whether several can be made in one visit, and what a "round" is for the runtime.

### 7.6 What is deliberately not assumed

No card price (the catalog has none; the screen price always wins, and a test shows a catalog cost is never used for affordability or acknowledgement); no purchase acknowledgement (the currency-falls-by-the-price rule is still an unverified proposal); no save-for-later; no per-stack numbers; no use of the overview screenshots as purchase-screen templates; no input of any kind.

### 7.7 Evidence still needed from the live store

1. **The live three-offer screen** (1920x1080): all three offers visible, where the name, effect text and any price are, and how the three tiles are laid out.
2. **[Answered 2026-12-01: every card costs one; the balance is the REMAINING line and the HUD badge.]** **Cost and balance:** whether each card has a price, whether it is always one Arcana, and where the balance is shown (the HUD tag number is still a hypothesis).
3. **The purchase action and its acknowledgement:** how a card is chosen (click, key), whether there is a confirmation, what the screen shows afterwards, and what a failed or declined purchase looks like.
4. **Opening and closing:** the key (G is a hypothesis), whether the store opens by itself before a boss, whether it can be deferred and whether unspent Arcana accumulate.
5. **[Answered 2026-12-01: yes.]** **Several purchases in one visit?** Does a selection stay open if more than one Arcana is unspent.
6. **[Not required 2026-12-01; the ACQUIRED counter is loot, not Arcana.]** **What an owned-cards or "my Arcana" panel shows**, if one exists: it would be the verified source of stack counts.
7. **Whether the same card can appear twice in one set**, and how often repeats occur.
8. **[Obsolete 2026-12-01: there is no per-round allowance; points are the bound.]** **What a "round" is** for the bot (a wave, a phase or a match), to define the per-round allowance.
9. **Owner-approved, sanitized fixtures** if the project wants recognition tests on real frames (the raw screenshots stay private).
