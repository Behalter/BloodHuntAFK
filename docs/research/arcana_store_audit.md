# Feature #6: Weighted Arcana Store (audit, offline design and test preparation)

Status: **offline only.** Five pure modules with tests: `arcana_catalog`, `arcana_ranking`, `arcana_recognition`, `arcana_controller` and `input_arbiter`. **Nothing in the runtime imports them** (a test pins this), there is no setting yet, and **no input of any kind exists**. Frozen RC3 is untouched. Purchases stay disabled until the store's real UI, currency mechanics and purchase acknowledgement have been verified on the gaming PC.

Evidence labels: **source** (code read), **frames** (individual frames I looked at in the two Nov 28 recordings), **dev-test** (offline tests), **hypothesis** (not demonstrated), **needed** (gaming-PC evidence).

## 1. What the repository already knows about the store

| Fact                                                                                                         | Evidence |
|--------------------------------------------------------------------------------------------------------------|----------|
| The store is recognized as the `blessing_shop` screen: the title "BLESSING SHOP" (a 140x30 px marker at 1920x1080, `post_shop`), score 0.999 on the original reference clip | source, `WAVE_AWARE_PLAN.md` |
| While it is open the Rune HUD is hidden: all 45 `blessing_shop` rows of one session have a visible Rune of `unknown` | source, `WAVE_AWARE_PLAN.md` |
| A pending Rune action aborts under the overlay (RC3 finding A); P0 diagnostics are accepted, P1 (a fix) is not approved | source, `overlay_pending_acknowledgement.md` |
| The store appeared by itself before a boss in the original reference clip ("with different cards") but **zero times in 805 s** of RC3 session 2, and in session 1 only when the owner opened it by hand | source |
| The owner opens it by hand; the in-game HUD carries an "ARCANA STORE" tag with a number and what looks like a **G** key cap, and an "ACQUIRED xNN" counter | frames (3 frames; the meaning of the number and the key are **hypotheses**) |
| The wave phase detector, the post-match classifier and `combine()` already label an open store; nothing reads what is inside it | source |
| The input path is the runtime's guarded click (`click_local`, `safe_input`, focus and geometry checks) and the guarded routine pattern used for smelting | source |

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
- **Controller** (`arcana_controller.py`): default OFF, and a **dry run until the UI is verified** (it records what it would have bought and returns no action). With both gates on: one click outstanding at a time; acknowledged by the currency falling by exactly the price (**an unverified proposal**); bounded to one purchase per visit and three clicks per session; never retried after an unconfirmed click; a closed store, a focus loss or a pause with a click outstanding is **unconfirmed**, never assumed to have worked; an unconfirmed purchase blocks later visits until the operator clears it.
- **Input arbiter** (`input_arbiter.py`, shared with Feature #7): one lease at a time, never preempted (the longest any controller waits is the holder's ttl); a higher-priority owner in progress blocks every lower one. Priority: Chrono flow, pending Rune, closeout, smelting, startup navigation, Arcana purchases.

## 4. Tests and measurements

81 offline tests (60 for the foundation, 21 for the affordable positive-value policy) with synthetic `TEST_*` cards: catalog validation (16 rejection cases), the priority order, determinism and slot-order independence, tie-breaks, unknown and unread handling, affordability, the controller's gates and acknowledgement paths, the arbiter's priority and lease rules, and import purity. **51 deliberate defects are caught** (36 for the foundation, 15 for the policy) (a wrong weight order, unknown cards bought, unread currency treated as zero, a second click while waiting, any currency drop counted as an acknowledgement, no timeout, a store close counted as success, ignored focus loss, no visit or session limit, a cleared operator latch, a lease that is preempted or never expires, reversed priority, and more).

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
