# Arcana planner and runner (Feature #6): plan only, and the buying mode

Experimental, off by default, not published. **Buying mode (stages B2 to B4):** with `WAVE_ARCANA_BUY` also on (it needs `WAVE_ARCANA_OBSERVE`, replaces `WAVE_ARCANA_PLAN`, and refuses to start if the card references, the order or the store key `ARCANA_KEY` are unusable or the key is one of the bot's own), the bot itself presses the store key to open the shop, clicks the best-ranked card and closes it again, spending every point. It sends only through two guarded callbacks in the runtime (the same focus, stop, pause and tick-age guards as every other input, the key refused while physically held, the card click refused while a mouse button is held, the mouse parked in the middle of the game afterwards), starts a visit only with a settled Rune HUD, no Rune tap pending and the last Rune tap at least five seconds old, and samples faster (about 8 Hz) only while a visit is in progress. Each key and click is written as a `sent` row. The staged procedure and stop conditions are in `docs/ARCANA_BUY_SUPERVISED_TEST.md`; none of it is authorized yet.

Plan only: with `WAVE_ARCANA_OBSERVE` and `WAVE_ARCANA_PLAN` both on, the bot watches the Arcana shop the owner opens by hand and writes `arcana_plan.csv` next to the session's other files: which card it WOULD buy from each offer set, by the owner's card order (`data/arcana/thor_preference_order.json`). It sends no key and no click and buys nothing. There is no setting that buys.

## What it reads (1920x1080 only)

- The shop title (the production marker) says the shop is open.
- The HUD badge beside ARCANA STORE (a red card icon). It is shown only while at least one point is available and is hidden while the shop is open.
- The three card names, by template correlation against `profiles/16x9/arcana_cards.npz`. A name is accepted only above fixed score and margin gates; a slot that is not accepted is "unread" and the plan holds (it never picks the best of a partial read).
- The in-shop balance, with the observer's digit reader (balance 3 has no reference and reads as unread).

## The file

`seconds, match, attribution, event, detail, slot, card, balance, badge`. Events: `would_open` (once per window with a point available), `visit_seen`, `would_click` (the buyer's decision) and `plan` (the same with the slot and card), `plan_followed`, `card_not_in_order`, `cards_unread`, `visit_end`, `session_summary`. The match and its attribution are the observer's, so a plan sits next to the visit it belongs to in `arcana_trace.csv`.

## How to use it (stage B1; each live stage needs the owner's separate approval)

Play as usual and open and use the shop by hand. Afterwards the plan can be compared with what was actually chosen. Nothing the planner writes reaches a decision of the bot. A failure inside it disables it once and the run carries on.

## Badge gate (defect D-A3-1)

The point badge starts a visit, so it is accepted only when it is the real one: `badge_visible` needs the white ARCANA STORE label beside the red card icon (a red scene with no HUD, such as the boss arena, fills the icon box for seconds), and the buyer counts the badge as a point only after it has read present without a gap for `badge_hold` (1.0 s; a red or orange combat effect crossed the box for about 0.2 s on the B2 recording and opened an empty shop). A present badge that has not yet persisted is unknown, not "no point" and not "a point"; a read in-shop balance still decides first, and a read zero still blocks a click. `python -m scripts.arcana_badge_scan RECORDING...` lists every run of the badge on a recording with its length and label share. The cost is that the bot opens the store about one second after the badge appears. The bot's own first click also waits up to `balance_wait` (1.2 s) for the settled in-shop balance, so a read zero is seen before the click, not after it. When the balance never reads (balance 3 has no reference digit) the click goes ahead on the persisted badge alone and a `balance_unread` row says so.

## Limits

One resolution; one machine; card references come from two recordings (five cards have a single recording's worth of references); the runtime samples at about 2 Hz, so an owner-visit shorter than two samples may be missed; the confirmation of a purchase is a proposal, not a validated indicator, and in plan mode it is never evaluated against a click of the bot's own.
