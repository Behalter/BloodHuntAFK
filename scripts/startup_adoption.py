"""Feature #7 Phase D (offline design): deterministic adoption state machine. PURE; NOT connected to the runtime.

Given the settled startup assessment (scripts.startup_classifier) and a few values the runtime already computes, it
says what a future startup routine would do, what it must NOT do, what identity the match carries and when it must
stop. It sends no input and nothing in the runtime imports it. Every Decision has `sends_input=False`: the
"future" actions are symbolic names a later, separately approved phase could wire up one at a time.

Determinism: `step(t, inputs)` depends only on the machine's own fields and its arguments. No clock, no randomness,
no I/O. Replaying the same inputs gives the same decisions (tested).

Identity of a match
  fully_managed     the bot armed at preparation and saw the match from the start
  adopted_partial   the bot joined a match already under way; its earlier Rune history is UNKNOWN, forever
A VERIFIED VICTORY is recorded separately (`victory_verified`, from the runtime's own two-frame rule). An adopted
match can end in a verified victory and is then `adopted_partial_verified_victory`, never `fully_managed`.

Chrono reward-window coverage (`full`, `partial`, `unobserved`, or `n/a` before any post-match screen) comes from the
classifier's WindowTracker, never from the first post-match screen alone.

Difficulty: the game keeps whatever Nightmare difficulty the user selected. Nothing here selects, resets or changes
it, nothing requires a particular one (Nightmare 1 is the current acceptance configuration, not a restriction), and
`Decision.difficulty` is `not_read` unless a reader actually recognized a value (none exists today). The machine's
decisions are identical whatever value is passed.

Chrono Rush is an intermittent event (Friday to Sunday) and the core bot must work whether or not it is running. The
reward workflow takes priority only when a reward could be collected:
  collecting = the Chrono setting is on AND (the event is not known to be inactive OR a reward is already latched)
`chrono_event` is `active`, `inactive` or `unknown`. UNKNOWN IS NEVER TREATED AS INACTIVE. `inactive` currently comes
only from the user (the Chrono setting off); lobby evidence can show `active` (the event icon) but its absence
proves nothing. Coverage counts only if the runtime's latch feed was actually running (`latch_feed_active`).

Unattended post-match adoption needs defeat and draw handling (`defeat_handling_available`, default False): until it
exists an adopted closeout may observe (latch feed) but offers no navigation action.

Timers mirror the runtime (design notes: docs/research/startup_adoption_design.md):
  120 s  no match adopted since the start or the last resume   (`arm_since`, reset on resume)
  120 s  next-match wait                                       (`next_since`, reset on resume)
   90 s  closeout, UNCONDITIONAL                               (`closeout_since`, reset on resume)
Offline-design additions (not in the runtime): 10 s of CONTINUOUS conflicting evidence, 20 s of a Chrono-protected
results screen that does not advance, 10 s for a hero Confirm acknowledgement.
"""
from dataclasses import dataclass, field

from scripts import startup_classifier as sc

# -- modes -----------------------------------------------------------------------------------------------------------
OBSERVE = "observe"                      # not settled yet, or nothing safe to adopt yet
ARM_NORMAL = "arm_normal"                # preparation: the existing arm rule; fully managed
ADOPT_COMBAT = "adopt_combat"            # join a running match; Rune acts only per rune_policy
ADOPT_CLOSEOUT = "adopt_closeout"        # join the post-match flow; latch feed first, navigation gated
MANAGED = "managed"                      # a fully managed match: the existing runtime flow applies unchanged
CHRONO_FLOW = "chrono_flow"              # the runtime's ChronoFlow owns input exclusively
NEXT_MATCH_WAIT = "next_match_wait"      # loading or hero selection: no match to adopt
HOLD = "hold"                            # nothing safe to do; wait
HOLD_OPERATOR = "hold_for_operator"      # a human decides
PROTECTIVE_HOLD = "protective_hold"      # evidence is wrong or conflicting; wait, bounded
PROTECTIVE_STOP = "protective_stop"      # terminal for this machine
MODES = (OBSERVE, ARM_NORMAL, ADOPT_COMBAT, ADOPT_CLOSEOUT, MANAGED, CHRONO_FLOW, NEXT_MATCH_WAIT, HOLD, HOLD_OPERATOR,
         PROTECTIVE_HOLD, PROTECTIVE_STOP)

# -- limits ----------------------------------------------------------------------------------------------------------
UNKNOWN_STOP_AFTER = 120.0               # runtime: no stable preparation/ready state (arm_since)
NEXT_MATCH_LIMIT = 120.0                 # runtime: replay/hero/preparation not confirmed (next_since)
CLOSEOUT_LIMIT = 90.0                    # runtime: closeout timeout, unconditional (closeout_since)
CONFLICT_STOP_AFTER = 10.0               # offline design only: CONTINUOUS conflicting evidence
PROTECTED_WINDOW_LIMIT = 20.0            # offline design only: a Chrono-protected card screen that does not advance
HERO_ACK_LIMIT = 10.0                    # offline design only: hero Confirm acknowledgement (Thor + Cancel)
RUNE_STABLE_SAMPLES = sc.RUNE_READY_SAMPLES

# Every symbolic future action the machine can ever name. None of them selects or changes a difficulty.
FUTURE_ACTIONS = ("arm_when_ready", "rune_press", "latch_feed", "space_advance", "chrono_flow", "guarded_replay",
                  "existing_next_match_wait", "hero_confirm", "lobby_start (phase E)", "chrono_flow (owns input)")


# -- Rune policy for adopting ongoing combat -------------------------------------------------------------------------------
@dataclass(frozen=True)
class RuneDecision:
    action: str          # "observe" or "may_press"
    reason: str
    counts_as_acknowledged: bool = False      # never true when adopting: nothing was pressed by this run


def rune_policy(rune, run, ability):
    """What the Rune key may do when joining combat. `rune` is the visible Rune state, `run` the number of
    consecutive combat samples with a visible Rune state, `ability` the ability detector state (clear, blocked,
    unknown). The history before adoption is unknown, so a Rune that is already active or cooling down is NOT
    treated as something this run pressed or had acknowledged: it is observed until it is ready again."""
    if rune not in ("ready", "active", "cooldown"):
        return RuneDecision("observe", "rune_state_unknown: never press on an unknown Rune state")
    if run < RUNE_STABLE_SAMPLES:
        return RuneDecision("observe", f"rune_state_not_stable ({run}/{RUNE_STABLE_SAMPLES} samples)")
    if rune == "active":
        return RuneDecision("observe", "rune_active: pressed earlier by an unknown cause; no press, no acknowledgement claimed")
    if rune == "cooldown":
        return RuneDecision("observe", "rune_cooldown: wait until ready; the first press after that is attempt 1")
    if ability == "blocked":
        return RuneDecision("observe", "ability_blocked: stunned or disabled; the existing recovery rules apply")
    if ability != "clear":
        return RuneDecision("observe", "ability_state_unknown: not positive evidence that a press would register")
    return RuneDecision("may_press", "rune_ready_and_ability_clear: the first press is attempt 1 under the normal acknowledgement rule")


# -- inputs and decisions --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Inputs:
    assessment: object                    # sc.Assessment
    rune_run: int = 0
    ability: str = "unknown"              # clear | blocked | unknown
    focus_ok: bool = True
    chrono_enabled: bool = False
    latch_available: bool = False         # the runtime's reward latch is set
    chrono_flow_active: bool = False      # the runtime's ChronoFlow object exists (it owns input)
    chrono_event: str = "unknown"         # active | inactive | unknown; unknown is never treated as inactive
    latch_feed_active: bool = True        # the runtime's latch feed ran on the card screens (False while unarmed)
    victory_verified: bool = False        # the runtime's two-victory-frame rule has fired
    # Feature #7 (defeat handling): the same two-frame rule has fired for the positive DEFEAT header. It unlocks the
    # same navigation as a victory but is NEVER counted as a victory (`victory_verified` alone feeds the counters).
    defeat_verified: bool = False
    replay_button_active: bool = False    # the runtime's One More Round check
    defeat_seen: bool = False             # placeholder: no detector exists yet (evidence needed)
    defeat_handling_available: bool = False   # a defeat/draw detector and its handling exist (none does yet)
    difficulty_recognized: str = ""       # a difficulty a reader actually recognized (none exists); information only
    # hero selection (a future guarded Confirm): the runtime's existing hero_score checks, Thor portrait and
    # Confirm/Cancel button. No difficulty evidence is required or read: the selected difficulty is preserved.
    hero_thor: bool = False
    hero_confirm_active: bool = False
    hero_cancel_visible: bool = False
    hero_confirm_sent_at: object = None   # time of the one Confirm click, once it has happened
    hero_ack_seen: bool = False           # Thor + Cancel observed after the click
    # S1c policy (default False = the S1/S1b behavior, an operator decides): with the Chrono setting on, a final
    # summary whose reward window was NOT observed proceeds to the guarded replay instead of holding (owner
    # policy: continuous farming is not blocked by an unobserved window). The window being unobserved is all that
    # is known: it does not show that a reward existed or that one was lost. A card that WAS seen, a latched
    # reward and an active ChronoFlow still block.
    proceed_if_unobserved: bool = False


@dataclass(frozen=True)
class Decision:
    mode: str
    reason: str
    status: str = ""                      # match identity once decided
    rune: object = None                   # RuneDecision in combat
    blocked: tuple = ()                   # future actions that must not happen now
    future: tuple = ()                    # future actions that would be allowed (symbolic)
    coverage: str = sc.COVERAGE_NA        # Chrono reward-window coverage: full | partial | unobserved | n/a
    report: str = ""
    counters: dict = field(default_factory=dict)
    requires_approval: str = ""
    terminal: bool = False
    sends_input: bool = False
    conflict_seconds: float = 0.0         # CONTINUOUS conflicting evidence so far (separate from unknown frames)
    unknown_seconds: float = 0.0          # continuous unknown or loading frames so far (bounded by other limits)
    difficulty: str = "not_read"          # the recognized difficulty, or `not_read`; never verified by assumption
    collecting: bool = False              # the Chrono reward workflow has priority for this decision
    gates: tuple = ()                     # unmet preconditions that remove navigation actions (defeat/draw handling)


class AdoptionMachine:
    def __init__(self):
        self.mode = OBSERVE
        self.status = ""                  # "" until a match identity is decided
        self.adopted = None               # None undecided, True adopted, False fully managed
        self.coverage = sc.COVERAGE_NA
        self.started_in = None
        self.conflict_since = None        # start of the current CONTINUOUS run of conflicting samples
        self.unknown_since = None         # start of the current run of unknown samples (informational)
        self.first_t = None               # runtime arm_since
        self.next_since = None            # runtime next_since
        self.closeout_since = None        # runtime closeout_since
        self.flow_active = False
        self.stop_reason = ""
        self.trail = []                   # (t, mode) for each mode change

    # -- helpers --------------------------------------------------------------------------------------------------
    def _decide(self, t, mode, reason, inp, **kw):
        if mode != self.mode:
            self.trail.append((t, mode))
        self.mode = mode
        victory = bool(inp.victory_verified)
        report = sc.report_class(bool(self.adopted), victory) if self.adopted is not None else ""
        counters = {"verified_victories": int(victory and self.adopted is not None),
                    "fully_managed_matches": int(victory and self.adopted is False),
                    "matches_completed": 0, "rune_attempts": 0, "rune_acknowledged": 0, "rune_interrupted": 0,
                    "chrono_claims": 0}
        return Decision(mode, reason, self.status, kw.pop("rune", None), kw.pop("blocked", ()), kw.pop("future", ()),
                        self.coverage, report, counters, kw.pop("requires_approval", ""), mode == PROTECTIVE_STOP,
                        False,
                        0.0 if self.conflict_since is None else t - self.conflict_since,
                        0.0 if self.unknown_since is None else t - self.unknown_since,
                        difficulty=inp.difficulty_recognized or "not_read", gates=kw.pop("gates", ()),
                        collecting=self._collecting(inp))

    @staticmethod
    def _collecting(inp):
        """The Chrono reward workflow has priority: the setting is on and either the event is not known to be
        inactive or a reward is already latched (a latched reward is never skipped)."""
        return bool(inp.chrono_enabled and (inp.chrono_event != "inactive" or inp.latch_available))

    def _stop(self, t, reason, inp):
        self.stop_reason = reason
        return self._decide(t, PROTECTIVE_STOP, reason, inp, blocked=("everything",))

    def resume(self, t):
        """Mirror of the runtime's resume block. A pause that finds a ChronoFlow active is a terminal stop (the
        runtime stops: 'Chrono Rush sequence interrupted by pause; inspect current screen'). Otherwise: restart the
        three runtime timers (arm_since always; closeout_since and next_since if set), discard the settling window,
        and keep the match identity, the reward latch and every counter. The caller also calls the observer's
        note_pause() so the window coverage records the interruption."""
        if self.mode == PROTECTIVE_STOP:
            return
        if self.flow_active:
            self.stop_reason = "chrono_flow_interrupted_by_pause: inspect the current screen"
            self.mode = PROTECTIVE_STOP
            self.trail.append((t, PROTECTIVE_STOP))
            return
        self.first_t = t
        if self.closeout_since is not None:
            self.closeout_since = t
        if self.next_since is not None:
            self.next_since = t
        self.conflict_since = None
        self.unknown_since = None
        self.mode = OBSERVE
        self.trail.append((t, OBSERVE))

    # -- the step -------------------------------------------------------------------------------------------------------
    def step(self, t, inp):
        a = inp.assessment
        if self.mode == PROTECTIVE_STOP:
            return Decision(PROTECTIVE_STOP, self.stop_reason, self.status, blocked=("everything",), terminal=True,
                            coverage=self.coverage)
        if self.first_t is None:
            self.first_t = t
        self.coverage = a.window_coverage
        self.flow_active = bool(inp.chrono_flow_active)
        if not inp.focus_ok:
            return self._stop(t, "focus_loss: protective stop; no resume without a fresh assessment", inp)
        if inp.defeat_seen:
            return self._stop(t, "defeat_or_draw_observed: nothing to adopt or navigate", inp)

        # the runtime's ChronoFlow owns input exclusively while it exists
        if inp.chrono_flow_active:
            if a.state in (sc.PREPARATION, sc.COMBAT, sc.BLESSING_SHOP):
                return self._stop(t, "gameplay_returned_during_chrono_flow", inp)
            return self._decide(t, CHRONO_FLOW, "the runtime's ChronoFlow owns input; its own stage limits apply", inp,
                                future=("chrono_flow (owns input)",), blocked=("rune", "space", "replay", "start_click"))

        # unknown and loading frames are accounted separately from conflicts
        self.unknown_since = (t if self.unknown_since is None else self.unknown_since) if a.state == sc.UNKNOWN else None

        # conflicting evidence: CONTINUOUS for the bound; any other sample (unknown and loading included) ends the run
        if a.state == sc.CONFLICT:
            self.conflict_since = t if self.conflict_since is None else self.conflict_since
            if t - self.conflict_since > CONFLICT_STOP_AFTER:
                return self._stop(t, "persistent_conflicting_evidence", inp)
            return self._decide(t, PROTECTIVE_HOLD, "conflicting_evidence: " + a.reason, inp, blocked=("everything",))
        self.conflict_since = None

        # the runtime's timers (unconditional once their origin is set)
        if self.closeout_since is not None and t - self.closeout_since >= CLOSEOUT_LIMIT:
            return self._stop(t, "closeout_timeout: no further input (existing 90 s limit)", inp)
        if self.next_since is not None and t - self.next_since >= NEXT_MATCH_LIMIT:
            return self._stop(t, "next_match_not_confirmed (existing 120 s limit)", inp)
        if self.adopted is None and t - self.first_t > UNKNOWN_STOP_AFTER:
            return self._stop(t, "startup_timeout: nothing adopted within the existing 120 s limit", inp)

        if a.stable and a.state == sc.UNKNOWN:
            return self._decide(t, HOLD, "state_not_recognized", inp, blocked=("everything",))
        if not a.stable:
            return self._decide(t, OBSERVE, "settling: " + a.reason, inp, blocked=("everything",))
        return self._settled(t, inp)

    # -- settled states -------------------------------------------------------------------------------------------------
    def _settled(self, t, inp):
        a = inp.assessment
        s = a.state
        if self.started_in is None:
            self.started_in = s
        if s in sc.TRANSITION_SCREENS:
            if self.next_since is None:
                self.next_since = t
        elif s in (sc.PREPARATION, sc.COMBAT) or s in sc.POST_MATCH_SCREENS:
            self.next_since = None
        if s == sc.PREPARATION:
            if not (self.adopted is False and self.mode == ARM_NORMAL):       # a fresh match, whatever came before
                self.adopted, self.status = False, sc.MATCH_FULLY_MANAGED
                self.closeout_since = None
            return self._decide(t, ARM_NORMAL, "preparation: the existing arm rule (stable, Rune ready)", inp,
                                future=("arm_when_ready",), blocked=("rune_before_combat",))
        if self.adopted is False and (s == sc.COMBAT or s in sc.POST_MATCH_SCREENS or s in sc.TRANSITION_SCREENS):
            return self._decide(t, MANAGED, "fully managed match: the existing runtime flow applies unchanged", inp)
        if s == sc.COMBAT:
            rd = rune_policy(a.visible_rune if inp.rune_run else "unknown", inp.rune_run, inp.ability)
            if self.adopted is None:
                if rd.reason.startswith("rune_state_unknown") or rd.reason.startswith("rune_state_not_stable"):
                    return self._decide(t, OBSERVE, "combat, " + rd.reason, inp, rune=rd, blocked=("rune_press",))
                self.adopted, self.status = True, sc.MATCH_ADOPTED_PARTIAL
            future = ("rune_press",) if rd.action == "may_press" else ()
            blocked = () if rd.action == "may_press" else ("rune_press",)
            return self._decide(t, ADOPT_COMBAT, "adopted running match; " + rd.reason, inp, rune=rd,
                                future=future, blocked=blocked)
        if s in sc.POST_MATCH_SCREENS:
            return self._closeout(t, inp)
        if s == sc.HERO_SELECTION:
            return self._hero(t, inp)
        if s in sc.TRANSITION_SCREENS:
            return self._decide(t, NEXT_MATCH_WAIT, f"{s}: no match to adopt; the existing next-match wait applies", inp,
                                future=("existing_next_match_wait",), blocked=("rune", "replay", "space"))
        if s == sc.LOBBY:
            future = ("lobby_start (phase E)",) if a.lobby_solo else ()
            return self._decide(t, HOLD, "lobby: Start is not implemented (phase E)" +
                                ("" if a.lobby_solo else "; solo Blood Hunt not verified"), inp,
                                blocked=("start_click",), future=future)
        if s == sc.CHRONO_EVENT:
            return self._decide(t, HOLD_OPERATOR, "event page at startup: claim state unknown", inp, blocked=("everything",))
        if s == sc.BLESSING_SHOP:
            return self._decide(t, PROTECTIVE_HOLD, "overlay not characterized at startup", inp, blocked=("everything",))
        return self._decide(t, HOLD, f"{s}: no safe action defined", inp, blocked=("everything",))

    def _hero(self, t, inp):
        """A future guarded hero-selection Confirm: a verified Thor portrait and an active Confirm button with no
        Cancel (the runtime's existing evidence), safe focus (checked for every state), exactly ONE bounded click,
        acknowledged by Thor + Cancel within HERO_ACK_LIMIT, started only after the click. Never repeated. The
        selected difficulty is preserved and not required. Offline model: nothing here clicks."""
        sent = inp.hero_confirm_sent_at
        if sent is not None:
            if inp.hero_ack_seen:
                return self._decide(t, NEXT_MATCH_WAIT, "hero confirm acknowledged (Thor + Cancel observed)", inp,
                                    future=("existing_next_match_wait",), blocked=("hero_confirm", "rune", "replay", "space"))
            if t - sent >= HERO_ACK_LIMIT:
                return self._stop(t, "hero_confirm_not_acknowledged: one click only, never repeated", inp)
            return self._decide(t, NEXT_MATCH_WAIT, "waiting for the hero confirm acknowledgement; the click is never repeated",
                                inp, blocked=("hero_confirm", "rune", "replay", "space"))
        missing = [name for name, ok in (("verified_thor", inp.hero_thor),
                                         ("active_confirm_button_without_cancel",
                                          inp.hero_confirm_active and not inp.hero_cancel_visible)) if not ok]
        if missing:
            return self._decide(t, HOLD_OPERATOR, "hero_confirm_evidence_missing: " + ", ".join(missing), inp,
                                blocked=("hero_confirm", "rune", "replay", "space"))
        return self._decide(t, NEXT_MATCH_WAIT, "hero confirm evidence complete: one bounded Confirm would be allowed",
                            inp, future=("hero_confirm",), blocked=("rune", "replay", "space"),
                            requires_approval="a live hero Confirm click in an unattended start needs PM approval (offline model only)")

    def _gate(self, inp, future, blocked):
        """Unattended post-match adoption needs defeat and draw handling. Until it exists an adopted closeout may
        observe (latch feed) but offers no navigation action; the gate is reported, never silently applied."""
        if inp.defeat_handling_available or not self.adopted:
            return tuple(future), tuple(blocked), ()
        return (tuple(f for f in future if f == "latch_feed"), tuple(blocked) + ("navigation",),
                ("defeat_draw_handling",))

    def _closeout(self, t, inp):
        a = inp.assessment
        s = a.state
        if self.closeout_since is None:
            self.closeout_since = t
        if self.adopted is None:
            self.adopted, self.status = True, sc.MATCH_ADOPTED_PARTIAL
        collecting = self._collecting(inp)
        cov = a.window_coverage
        if cov != sc.COVERAGE_NA and not inp.latch_feed_active:
            cov = sc.COVERAGE_UNOBSERVED                  # no card frame was evaluated, whatever screens were seen
        self.coverage = cov                               # decisions report the effective coverage

        def emit(mode, reason, future, blocked):
            fut, blk, gates = self._gate(inp, future, blocked)
            return self._decide(t, mode, reason + (" [gated: defeat_draw_handling]" if gates and fut != tuple(future) else ""),
                                inp, future=fut, blocked=blk, gates=gates)

        blocked = ["rune"]
        future = []
        if s in sc.CHRONO_WINDOW:
            future.append("latch_feed")                   # observation first, always
            protected = collecting and bool(self.adopted) and not inp.latch_available
            if protected:
                blocked += ["space", "replay"]            # hold navigation until the window is seen or the summary comes
                if t - self.closeout_since > PROTECTED_WINDOW_LIMIT:
                    return emit(HOLD_OPERATOR,
                                "results_not_advancing: SPACE is held to protect the Chrono reward; an operator "
                                "may press SPACE, and the closeout timeout still applies", future, blocked)
            elif inp.victory_verified or inp.defeat_verified:
                future.append("space_advance")
            else:
                blocked.append("space")                   # no navigation before a verified victory
            return emit(ADOPT_CLOSEOUT, f"adopted closeout at {s}: latch feed first; navigation gated", future, blocked)
        # final summary
        if collecting and inp.latch_available:
            return emit(ADOPT_CLOSEOUT, "final summary with the reward latched: the normal Chrono claim flow",
                        ("chrono_flow",), blocked + ["replay"])
        if inp.proceed_if_unobserved and inp.chrono_enabled and a.chrono_card_seen and not inp.latch_available:
            return emit(HOLD_OPERATOR, "chrono_card_seen: a claimable reward card was seen and nothing claimed it; "
                        "an operator decides", (), blocked + ["replay", "space"])
        proceeded_unobserved = False
        if collecting and cov != sc.COVERAGE_FULL:
            label = "chrono_window_partial" if cov == sc.COVERAGE_PARTIAL else "chrono_window_unobserved"
            if (inp.proceed_if_unobserved and cov == sc.COVERAGE_UNOBSERVED and not a.chrono_card_seen
                    and not inp.chrono_flow_active):
                proceeded_unobserved = True               # S1c: logged below, never silent, never a hold
            else:
                return emit(HOLD_OPERATOR, f"{label} (coverage={cov}): an operator decides", (), blocked + ["replay", "space"])
        if not (inp.victory_verified or inp.defeat_verified):
            return emit(PROTECTIVE_HOLD, "victory_not_verified: no navigation before a verified victory", (),
                        blocked + ["replay", "space"])
        if not inp.replay_button_active:
            return emit(ADOPT_CLOSEOUT, "final summary: waiting for an active One More Round button", (),
                        blocked + ["replay"])
        tag = (" [chrono_window_unobserved: the previous match's reward window was not observed, so its reward state "
               "is unknown; replay proceeds under the S1c policy]") if proceeded_unobserved else ""
        outcome = "defeat" if inp.defeat_verified and not inp.victory_verified else "victory"
        return emit(ADOPT_CLOSEOUT, f"final summary: verified {outcome} and active button" + tag, ("guarded_replay",), blocked)
