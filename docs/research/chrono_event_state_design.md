# Optional Chrono event-state model (Workstream C, offline design)

Status: **offline design only.** `scripts/chrono_event_state.py` is a pure module with tests; **nothing in the runtime imports it and no setting was added.** The existing Chrono boolean (`WAVE_CHRONO`) and every collection decision are unchanged. Frozen RC3 is untouched.

## 1. The problem

Chrono Rush is intermittent (Friday to Sunday). With collection on, the bot cannot tell "no event is running" from "an event is running and I have not seen its reward yet", so a startup on a summary holds for the operator (`chrono_event = unknown`). That is correct during an event and an unnecessary hold outside it. An AUTO mode could allow ordinary startup and replay outside event periods, **but only if it can never mistake "unknown" for "inactive"**.

## 2. States and principles

States: `active`, `inactive`, `unknown`, the machine's `chrono_event` input. Principles, each pinned by tests:

1. **Unknown is not inactive.** Missing evidence never means "no event".
2. **A missing event icon is not evidence.** On the recordings the icon scores 0.000 on the frame where a live-event lobby fades in and 0.796 to 0.805 at its edges. Absence is a corroborating signal at most.
3. **Fast to active, slow to inactive.** One strong sign makes the state `active` at once and wipes every piece of absence evidence; `inactive` needs several independent conditions together.
4. **A latched reward always keeps collection priority**, whatever the state: `collecting = setting on AND (reward latched OR state is not inactive)`, the rule the adoption machine already uses (a test checks the two agree).

## 3. Modes of a proposed optional setting (not implemented)

| Mode            | Meaning                                                                                      |
|-----------------|----------------------------------------------------------------------------------------------|
| `on` (default)  | the event is possibly active whenever Chrono collection is on; never `inactive` (today's behavior) |
| `off`           | the user declares no event is running; `inactive` (a latched reward is still collected)      |
| `auto`          | evidence based, below                                                                        |

## 4. The AUTO rule

**Strong signs that an event is live** (any one): the event icon on a stable lobby, the event page, a reward card on the results screens, a verified claim, a latched reward. The state stays `active` for a ttl (3 h) refreshed by every new sign; after the ttl without a sign it becomes `unknown`, **not** `inactive`.

**`inactive` needs ALL of:**

1. a configured **schedule** (the user's own statement of when events run, for example Friday to Sunday) that says it is **outside** the window, with a 6 h margin on both sides;
2. **corroborated absence** in a stable lobby: at least 5 observations without the icon, at least 1 minute apart, spanning at least 10 minutes, the latest within 30 minutes, with no strong sign among them;
3. no strong sign within the ttl.

Without a schedule AUTO can never conclude `inactive`; a schedule alone is never enough either.

## 5. Optional persistence

A corroborated `inactive` can be exported and restored by the next session, valid until the earliest of: a stated duration, the next schedule window start, a schedule that no longer says outside, or any strong sign. It is what lets the **first** decision of a session be `inactive`: within a session that starts with no evidence (for example on a summary) AUTO correctly says `unknown` and holds as today.

## 6. Simulation (two weeks, synthetic; `docs/research/chrono_event_simulation.py`)

Events run Friday to Sunday each week; the first is extended to Monday 10:00 without the schedule knowing. Two sessions a day alternate between a summary start (no lobby evidence) and a lobby start (the first observation is the fade-in frame, icon 0.000). Two decisions per session. In the second world there is also an event the schedule never announced (Tuesday 06:00 to 23:00).

| Policy                      | Schedule right: missed | holds | allowed of 30 idle | Schedule wrong: missed | holds | allowed of 26 idle |
|-----------------------------|------------------------|-------|--------------------|------------------------|-------|--------------------|
| `on` (today)                | 0                      | 30    | 0                  | 0                      | 26    | 0                  |
| `off` (declared by hand)    | **26**                 | 0     | 30                 | **30**                 | 0     | 26                 |
| `auto`, no schedule         | 0                      | 30    | 0                  | 0                      | 26    | 0                  |
| `auto` with schedule        | 0                      | 24    | 6                  | 0                      | 21    | 5                  |
| `auto`, persist 12 h        | 0                      | 24    | 6                  | 0                      | 21    | 5                  |
| `auto`, persist 24 h        | 0                      | 8     | 22                 | **1**                  | 11    | 15                 |

`missed` is a decision that would have allowed a replay while an event was live (a claimable reward could be bypassed); `holds` is an unnecessary operator hold outside an event.

**Reading it.**

- Declaring `off` by hand is the risky shortcut: it misses every live decision, including an extension or an unannounced event.
- **AUTO without persistence misses nothing in either world** because it needs in-session evidence, but it only relieves the *later* decisions of lobby sessions (6 of 30, 5 of 26). A session that starts on a summary still holds.
- **Persistence is the single lever** that buys real relief (22 of 30) and the single place where a **wrong schedule costs a reward** (1 miss for an event the schedule never announced). A 12 h persistence gave no relief at all here because the sessions are 14 h apart.

## 7. How it would plug in (not built)

A new optional setting (`on` / `off` / `auto`, default `on`) and the schedule would feed `chrono_event` into the existing adopter and machine. Evidence sources already exist or are designed: the reward card and event page come from the Chrono detector the runtime runs on the results screens during an armed closeout; the icon comes from the standalone lobby detector, which needs a stable lobby observed during the session (today only a startup shadow or adoption would see one). Nothing about collection changes: the machine already handles all three states.

## 8. Recommendation and decisions for the PM

1. **Keep `on` as the default.** It is the only mode that is safe against every world, and it costs only startup holds.
2. If AUTO is wanted: **ship it without persistence first.** It is safe by construction, but the relief is small and arrives only after a lobby session has watched for 10 minutes.
3. **Persistence needs a deliberate decision** (duration and whether a wrong schedule is an acceptable risk). A one-line alternative with the same trade-off is for the owner to turn the Chrono setting off on non-event days; the simulation shows what that costs when an event appears unannounced.
4. The schedule must come from the owner (days, and start and end times if known); a calendar can only be a hint.

**Evidence needed from the gaming PC:** a lobby frame outside an event period (does the icon area look like an empty slot, a different icon, or something else?); what the event page shows after the event ends; whether the results screens show any reward-card-like element when no event runs; the exact event days and times of the next two events.

## 9. Tests

44 offline tests: the three modes, the strong signs and the ttl boundary, each AUTO condition shown to be necessary, the weak status of the missing icon, the collecting rule and its agreement with the adoption machine, persistence (only a corroborated `inactive` exports; expiry; next window start; refused in other modes, without a schedule, on garbage, inside a window, for a blob made under another schedule; cancelled by any sign), evidence mapping from the lobby and Chrono detectors, integration with the machine (an inactive event lets an ordinary startup replay proceed; unknown and active hold; a latched reward is collected even when the model says inactive), the simulation's safety facts, and purity (stdlib only, no clock, not imported by the runtime, no setting, `WAVE_CHRONO` untouched). **22 of 22 deliberate defects are caught.**
