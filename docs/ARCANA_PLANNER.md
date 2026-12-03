# Arcana planner (Feature #6, stage B1): plan only

Experimental, off by default, not published. With `WAVE_ARCANA_OBSERVE` and `WAVE_ARCANA_PLAN` both on, the bot watches the Arcana shop the owner opens by hand and writes `arcana_plan.csv` next to the session's other files: which card it WOULD buy from each offer set, by the owner's card order (`data/arcana/thor_preference_order.json`). It sends no key and no click and buys nothing. There is no setting that buys.

## What it reads (1920x1080 only)

- The shop title (the production marker) says the shop is open.
- The HUD badge beside ARCANA STORE (a red card icon). It is shown only while at least one point is available and is hidden while the shop is open.
- The three card names, by template correlation against `profiles/16x9/arcana_cards.npz`. A name is accepted only above fixed score and margin gates; a slot that is not accepted is "unread" and the plan holds (it never picks the best of a partial read).
- The in-shop balance, with the observer's digit reader (balance 3 has no reference and reads as unread).

## The file

`seconds, match, attribution, event, detail, slot, card, balance, badge`. Events: `would_open` (once per window with a point available), `visit_seen`, `would_click` (the buyer's decision) and `plan` (the same with the slot and card), `plan_followed`, `card_not_in_order`, `cards_unread`, `visit_end`, `session_summary`. The match and its attribution are the observer's, so a plan sits next to the visit it belongs to in `arcana_trace.csv`.

## How to use it (stage B1; each live stage needs the owner's separate approval)

Play as usual and open and use the shop by hand. Afterwards the plan can be compared with what was actually chosen. Nothing the planner writes reaches a decision of the bot. A failure inside it disables it once and the run carries on.

## Limits

One resolution; one machine; card references come from two recordings (five cards have a single recording's worth of references); the runtime samples at about 2 Hz, so an owner-visit shorter than two samples may be missed; the confirmation of a purchase is a proposal, not a validated indicator, and in plan mode it is never evaluated against a click of the bot's own.
