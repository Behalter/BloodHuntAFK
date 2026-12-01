"""Feature #7 (screen-aware startup): READ-ONLY classifier and dry-run policy. Offline prototype.

Nothing here captures the screen, sends input, or is imported by the runtime. It turns values the runtime
already computes (the `combine()` TimelineRow, optionally the Chrono Observation) into:

  1. a per-frame startup state with its evidence and any conflict,
  2. a stability verdict over a short window of samples,
  3. a DRY-RUN proposal: what a future startup routine would do, what must hold first, and what would
     acknowledge it. Proposals are symbolic strings. No state maps to an input in this phase.
  4. an adoption plan: the counters an already-running match would start with. Nothing is invented: no prior
     Rune acknowledgement, no completed match, no Chrono latch.

Design notes: docs/research/startup_screen_design.md
"""
from dataclasses import dataclass, field

# -- states ----------------------------------------------------------------------------------------------------------
PREPARATION = "preparation"
COMBAT = "combat"
MATCH_ENDING = "match_ending"
POST_MATCH = "post_match"            # post-match phase with no screen marker (between victory screens)
VICTORY_BANNER = "victory_banner"
MVP = "mvp"
PROGRESSION = "progression"
RESULTS = "results"
FINAL_SUMMARY = "final_summary"      # the screen that carries the One More Round button
MATCH_FOUND = "match_found"
MAP_LOADING = "map_loading"
HERO_SELECTION = "hero_selection"
BLESSING_SHOP = "blessing_shop"
LOBBY = "lobby"                      # the Chrono-calibrated game lobby only (see missing evidence)
CHRONO_EVENT = "chrono_event"        # the Chrono Rush event page (claim candidate / empty / uncertain)
UNKNOWN = "unknown"
CONFLICT = "conflict"

POST_MATCH_SCREENS = (MATCH_ENDING, POST_MATCH, VICTORY_BANNER, MVP, PROGRESSION, RESULTS, FINAL_SUMMARY)
# Screens before the final summary: the Chrono card can still appear on these.
CHRONO_WINDOW = (MATCH_ENDING, POST_MATCH, VICTORY_BANNER, MVP, PROGRESSION, RESULTS)
EARLY_WINDOW = (MATCH_ENDING, POST_MATCH, VICTORY_BANNER, MVP)     # before the card can appear
CARD_SCREENS = (PROGRESSION, RESULTS)                              # the screens that feed the reward latch
TRANSITION_SCREENS = (MATCH_FOUND, MAP_LOADING, HERO_SELECTION)
ALL_STATES = (PREPARATION, COMBAT, MATCH_ENDING, POST_MATCH, VICTORY_BANNER, MVP, PROGRESSION, RESULTS,
              FINAL_SUMMARY, MATCH_FOUND, MAP_LOADING, HERO_SELECTION, BLESSING_SHOP, LOBBY, CHRONO_EVENT,
              UNKNOWN, CONFLICT)

FAMILY = {PREPARATION: "in_match", COMBAT: "in_match", MATCH_ENDING: "post_match", POST_MATCH: "post_match",
          VICTORY_BANNER: "post_match", MVP: "post_match", PROGRESSION: "post_match", RESULTS: "post_match",
          FINAL_SUMMARY: "post_match", MATCH_FOUND: "transition", MAP_LOADING: "transition",
          HERO_SELECTION: "transition", BLESSING_SHOP: "overlay", LOBBY: "menu", CHRONO_EVENT: "menu",
          UNKNOWN: "unknown", CONFLICT: "conflict"}

# The game keeps whatever Nightmare difficulty the user selected. Startup never selects, resets or changes it and
# never requires a particular one; a difficulty is reported as verified only if a reader actually recognized it
# (none exists today). Nightmare 1 is the current ACCEPTANCE configuration, not a restriction.
DIFFICULTY_POLICY = ("preserve the selected Nightmare difficulty: never select, reset or change it, never require a "
                     "particular one, and do not claim one was verified unless it was actually recognized")

# -- tunables (documented, not magic) ---------------------------------------------------------------------------------
STABLE_SAMPLES = 3          # consecutive samples of one state/family before any proposal other than "wait"
STABLE_SPAN = 1.0           # ... spanning at least this many seconds (the runtime ticks every 0.5 s)
MAX_SAMPLE_GAP = 2.5        # a gap longer than this restarts the window (same limit as the runtime's gap abort)
RUNE_READY_SAMPLES = 2      # consecutive combat samples with a visible Rune state before adoption may act
WINDOW_MIN_ELIGIBLE = 2     # card-screen samples needed for full coverage (the latch needs two in a row)

# Chrono reward-window coverage values. Evidence so far, final at the summary:
COVERAGE_NA = "n/a"                # no post-match screen has been seen
COVERAGE_UNOBSERVED = "unobserved"  # no card screen (progression, results) was observed
COVERAGE_PARTIAL = "partial"        # some card screens observed, but not provably all of them
COVERAGE_FULL = "full"              # the run watched the window from its start to its end without a gap


@dataclass(frozen=True)
class FrameState:
    state: str
    evidence: tuple = ()
    conflicts: tuple = ()
    chrono_card: bool = False        # a claimable card on a screen that feeds the latch
    lobby_solo: bool = False         # the Chrono detector verified the solo Blood Hunt lobby


def classify_frame(row, chrono=None, cue=None):
    """`row` is a lifecycle_timeline.TimelineRow; `chrono` an optional chrono_detector.Observation (or None when
    the detector was not run). `cue` is an optional cheap hint for an otherwise unknown frame (for example
    "black"); it is recorded as evidence and never changes the state. Conservative: anything that does not fit
    one state is a conflict or unknown."""
    label, reason = row.screen, row.reason
    evidence = [f"label={label}", f"reason={reason}"]
    conflicts = []
    if reason in ("classifier_disagreement", "unresolved_screen_markers"):
        return FrameState(CONFLICT, tuple(evidence), (reason,))
    lobby = bool(chrono is not None and chrono.lobby)
    event = getattr(chrono, "event", "absent") if chrono is not None else "absent"
    popup = bool(chrono is not None and getattr(chrono, "reward_popup", False))
    if label == "unknown":
        if lobby and event != "absent":
            return FrameState(CONFLICT, tuple(evidence + ["lobby", f"event={event}"]), ("lobby_and_event_page",))
        if lobby:
            return FrameState(LOBBY, tuple(evidence + ["lobby"] + (["solo_verified"] if chrono.solo_verified else [])),
                              (), False, bool(chrono.solo_verified))
        if event != "absent" or popup:
            return FrameState(CHRONO_EVENT, tuple(evidence + [f"event={event}"] + (["reward_popup"] if popup else [])))
        return FrameState(UNKNOWN, tuple(evidence + ([f"cue={cue}"] if cue else [])))
    state = {"post_match": POST_MATCH}.get(label, label)
    if state not in ALL_STATES or state in (UNKNOWN, CONFLICT, LOBBY, CHRONO_EVENT):
        return FrameState(CONFLICT, tuple(evidence), ("unrecognized_label",))
    if lobby or event != "absent":
        conflicts.append("menu_evidence_during_" + state)
    card = bool(chrono is not None and getattr(chrono, "card", "absent") == "available" and state in (PROGRESSION, RESULTS))
    if card:
        evidence.append("chrono_card_available")
    if conflicts:
        return FrameState(CONFLICT, tuple(evidence), tuple(conflicts))
    return FrameState(state, tuple(evidence), (), card)


@dataclass(frozen=True)
class Assessment:
    state: str                  # the settled state, or UNKNOWN / CONFLICT while not settled
    family: str
    stable: bool
    samples: int                # length of the current agreeing run
    span: float                 # seconds covered by that run
    reason: str
    chrono_card_seen: bool = False       # a claimable card was seen at any point in the run or earlier in the window
    visible_rune: str = "unknown"        # last Rune state seen in preparation or combat
    window_coverage: str = COVERAGE_NA   # n/a, unobserved, partial or full (see WindowTracker)
    evidence: tuple = ()                 # evidence of the latest sample
    lobby_solo: bool = False
    window_began: str = ""               # how window observation started: from_match, early, late or summary


class WindowTracker:
    """How much of the Chrono reward-card window this run actually saw.

    The card appears only on progression and results frames, and the reward latch needs two consecutive claimable
    samples there. Starting at an early post-match screen is NECESSARY for full coverage but not sufficient: full
    is declared only after the run has watched the window without a gap and then seen it end.

      unobserved  no card screen was observed (for example a start at the summary, or an early start that
                  jumped to the summary without a card screen)
      partial     some card screens were observed but not provably all: the run began at progression or results,
                  or a sampling gap, a pause, or an unknown or conflicting frame fell inside the window
      full        the run began at the start of the window (an early screen, or it watched the match end from
                  combat), saw at least WINDOW_MIN_ELIGIBLE card-screen samples, nothing broke the continuity,
                  and it then saw the window end (the summary, or any other known state)

    Unknown frames before the first card-screen sample do not break continuity (the card cannot be hidden there);
    after it they do. The value is evidence so far: it is final at the summary.
    """

    def __init__(self):
        self.began = ""
        self.broken = False
        self.eligible = 0
        self.exited = False
        self.prev_state = None
        self.prev_t = None

    def feed(self, t, state):
        contiguous = self.prev_t is not None and 0 <= t - self.prev_t <= MAX_SAMPLE_GAP
        if state in (PREPARATION, COMBAT):
            if self.began:
                self.__init__()                                  # a new match
            self.prev_state, self.prev_t = state, t
            return
        if state in POST_MATCH_SCREENS:
            if not self.began:
                if contiguous and self.prev_state in (PREPARATION, COMBAT):
                    self.began = "from_match"
                elif state in EARLY_WINDOW:
                    self.began = "early"
                elif state in CARD_SCREENS:
                    self.began = "late"
                else:
                    self.began = "summary"
            elif not contiguous and not self.exited:
                self.broken = True                               # a sampling gap inside the window
            if state in CARD_SCREENS:
                self.eligible += 1
                self.exited = False
            elif self.eligible:
                self.exited = True                               # left the card screens after seeing them
        elif self.began and not self.exited:
            if state in (UNKNOWN, CONFLICT, BLESSING_SHOP):
                if self.eligible:
                    self.broken = True                           # could have hidden card frames
            elif self.eligible:
                self.exited = True                               # a known state after the card screens
        self.prev_state, self.prev_t = state, t

    def pause(self):
        """A pause discards the runtime's observation streaks. Inside the window it breaks continuity."""
        if self.began and not self.exited:
            self.broken = True
        self.prev_t = None

    def coverage(self):
        if not self.began:
            return COVERAGE_NA
        if self.eligible == 0:
            return COVERAGE_UNOBSERVED
        if (self.began in ("from_match", "early") and not self.broken and self.exited
                and self.eligible >= WINDOW_MIN_ELIGIBLE):
            return COVERAGE_FULL
        return COVERAGE_PARTIAL


class StartupObserver:
    """Feed it one sample per tick; it never decides anything it is not told, and sends nothing."""

    def __init__(self):
        self.run = []                # [(t, FrameState, visible_rune)] of the current agreeing run
        self.card_seen = False
        self.rune_run = 0
        self.last_t = None
        self.last_rune = "unknown"
        self.window = WindowTracker()

    def note_pause(self):
        """The runtime paused: like the runtime, discard the settling window and the Rune run; the coverage
        tracker records that a pause fell inside the window."""
        self.run, self.rune_run, self.last_t = [], 0, None
        self.window.pause()

    def feed(self, t, row, chrono=None, cue=None):
        frame = classify_frame(row, chrono, cue)
        if self.last_t is not None and (t - self.last_t > MAX_SAMPLE_GAP or t < self.last_t):
            self.run, self.rune_run = [], 0              # a gap or clock reset invalidates the window
        self.last_t = t
        if frame.chrono_card:
            self.card_seen = True
        self.window.feed(t, frame.state)
        if self.run and not self._agrees(self.run[-1][1].state, frame.state):
            self.run = []
        self.run.append((t, frame, row.visible_rune))
        in_match = frame.state in (PREPARATION, COMBAT)
        self.rune_run = self.rune_run + 1 if (frame.state == COMBAT and row.visible_rune in ("ready", "active", "cooldown")) else 0
        if in_match:
            self.last_rune = row.visible_rune
        return self.assess()

    @staticmethod
    def _agrees(a, b):
        # Post-match screens advance by themselves (banner, MVP, progression, results): the family is the unit.
        if a in POST_MATCH_SCREENS and b in POST_MATCH_SCREENS:
            return True
        return a == b

    def assess(self):
        if not self.run:
            return Assessment(UNKNOWN, FAMILY[UNKNOWN], False, 0, 0., "no samples", self.card_seen, self.last_rune,
                              self.window.coverage(), (), False, self.window.began)
        t0, last = self.run[0][0], self.run[-1]
        state = last[1].state
        span = last[0] - t0
        if state == CONFLICT:
            return Assessment(CONFLICT, "conflict", False, len(self.run), span,
                              "conflicting evidence: " + ",".join(last[1].conflicts), self.card_seen, self.last_rune,
                              self.window.coverage(), last[1].evidence, False, self.window.began)
        stable = len(self.run) >= STABLE_SAMPLES and span >= STABLE_SPAN
        reason = "stable" if stable else f"settling ({len(self.run)}/{STABLE_SAMPLES} samples, {span:.1f}/{STABLE_SPAN:.1f} s)"
        return Assessment(state, FAMILY[state], stable, len(self.run), span, reason, self.card_seen, self.last_rune,
                          self.window.coverage(), last[1].evidence, last[1].lobby_solo, self.window.began)


# -- dry-run policy ----------------------------------------------------------------------------------------------
# Every action is symbolic. `sends_input` is False for every entry in this phase; the future live phase would
# change a state's entry only with PM approval and the acknowledgement named here.
@dataclass(frozen=True)
class Policy:
    action: str
    sends_input: bool
    requires: str
    acknowledged_by: str
    on_failure: str


POLICY = {
    PREPARATION: Policy("arm_when_ready", False, "stable preparation with the Rune visible as ready (two samples; the existing arm rule)",
                        "armed row; first Rune action only after combat is observed", "keep waiting; existing 120 s limit stops with a diagnostic"),
    COMBAT: Policy("adopt_running_match", False, "stable combat and a visible Rune state for two samples; Rune input only when it shows ready",
                   "first Rune action is acknowledged exactly as in a normal match", "observe only; never send Rune input on an unknown Rune state"),
    MATCH_ENDING: Policy("adopt_closeout", False, "post-match family stable; latch feed active before any navigation",
                         "victory observed twice (existing rule)", "stop with diagnostic if no summary within the existing 90 s closeout limit"),
    POST_MATCH: Policy("adopt_closeout", False, "as MATCH_ENDING", "as MATCH_ENDING", "as MATCH_ENDING"),
    VICTORY_BANNER: Policy("adopt_closeout", False, "as MATCH_ENDING", "as MATCH_ENDING", "as MATCH_ENDING"),
    MVP: Policy("adopt_closeout", False, "as MATCH_ENDING", "as MATCH_ENDING", "as MATCH_ENDING"),
    PROGRESSION: Policy("adopt_closeout", False, "as MATCH_ENDING; Chrono card still possible", "as MATCH_ENDING", "as MATCH_ENDING"),
    RESULTS: Policy("adopt_closeout", False, "as MATCH_ENDING; Chrono card still possible", "as MATCH_ENDING", "as MATCH_ENDING"),
    FINAL_SUMMARY: Policy("adopt_closeout_summary", False,
                          "Chrono on: full window coverage, else hold for the operator; Chrono off: guarded replay after two final-summary samples and an active One More Round button",
                          "match_found / map_loading / hero_selection observed after the click", "existing replay retry rules"),
    MATCH_FOUND: Policy("adopt_transition", False, "transition family stable", "hero_selection then preparation observed", "existing 120 s limit"),
    MAP_LOADING: Policy("adopt_transition", False, "transition family stable", "hero_selection then preparation observed", "existing 120 s limit"),
    HERO_SELECTION: Policy("adopt_transition", False, "future guarded Confirm (phase E+): verified Thor portrait, active Confirm button with no Cancel, safe focus, one bounded click; the selected difficulty is preserved, never required",
                           "Thor + CANCEL observed, then preparation; never repeat the click", "existing 120 s limit"),
    BLESSING_SHOP: Policy("hold", False, "overlay behavior at startup is not characterized", "none", "wait for the overlay to clear; operator decides"),
    LOBBY: Policy("hold", False, "future Start click (phase E): verified Blood Hunt mode, actionable Start control, appropriate party and matchmaking state, safe focus and input, one bounded click; the selected difficulty is preserved, never required",
                  "match_found or map_loading within a bounded time after the one Start click", "stop; never repeat the click"),
    CHRONO_EVENT: Policy("hold", False, "an event page at startup means unknown claim state; the claim flow starts only from a latched summary",
                         "none", "operator decides"),
    UNKNOWN: Policy("hold", False, "any state not positively recognized", "none", "bounded wait, then stop with a diagnostic"),
    CONFLICT: Policy("hold", False, "conflicting evidence is never acted on", "none", "bounded wait, then stop with a diagnostic"),
}


@dataclass(frozen=True)
class Proposal:
    state: str
    action: str
    sends_input: bool
    ready: bool
    reason: str
    abstain: str = ""                # why the routine would not act now ("" when it would)
    chrono_priority: bool = False
    chrono_note: str = ""
    requires: str = ""
    acknowledged_by: str = ""
    on_failure: str = ""
    start_candidate: bool = False    # lobby only: verified solo Blood Hunt seen (the other Start conditions are listed)


LOBBY_START_REQUIREMENTS = ("verified Blood Hunt mode; an actionable Start control; an appropriate party and matchmaking "
                            "state (solo, auto-fill off); safe focus and input conditions; exactly one bounded click; "
                            "match_found or map_loading observed as acknowledgement; " + DIFFICULTY_POLICY)


def propose(assessment, chrono_enabled=False):
    """What a future startup routine would do now. Dry run: `sends_input` is always False in this phase, and every
    abstention carries its reason."""
    pol = POLICY[assessment.state]
    action, ready, reason = pol.action, assessment.stable, assessment.reason
    priority, note, abstain, candidate = False, "", "", False
    state = assessment.state
    if state in CHRONO_WINDOW and chrono_enabled:
        priority = True
        note = ("hold SPACE and replay until the latch window has been observed: latch feed first, as in a normal "
                "closeout; a card seen before startup cannot be recovered")
    elif state == FINAL_SUMMARY:
        if chrono_enabled and assessment.window_coverage != COVERAGE_FULL:
            # PM decision 1 (refined): Chrono collection on and the card window not FULLY observed -> operator input.
            label = ("chrono_window_partial" if assessment.window_coverage == COVERAGE_PARTIAL
                     else "chrono_window_unobserved")
            priority, action = True, "hold_for_operator"
            note = (f"{label}: the reward-card window was not seen in full, so the claim state is unknown; "
                    "an operator decides (a normal replay could leave a reward behind)")
            abstain = f"{label}: hold for operator"
        elif chrono_enabled:
            priority = True
            note = "card window observed in full; the normal closeout (latch, then claim or replay) applies"
            action = "adopt_closeout_summary"
        else:
            action = "guarded_replay_future"                 # Chrono off: replay after positive confirmation only
    elif state == HERO_SELECTION:
        note = ("a future guarded Confirm needs a verified Thor portrait and an active Confirm button with no Cancel "
                "(none of them is read at startup); " + DIFFICULTY_POLICY)
        abstain = "hero_confirm_evidence_not_read_at_startup"
    elif state == LOBBY:
        candidate = assessment.lobby_solo
        note = "future start (phase E) requires: " + LOBBY_START_REQUIREMENTS
        abstain = "lobby_start_not_implemented (phase E)" + ("" if candidate else "; solo Blood Hunt not verified")
    if not assessment.stable and state not in (UNKNOWN, CONFLICT):
        action, ready = "wait", False
        abstain = abstain or "settling"
    if state == COMBAT and assessment.stable and assessment.visible_rune == "unknown":
        action, ready, reason, abstain = "wait", False, "combat is stable but no Rune state is visible", "no_visible_rune_state"
    if action in ("hold", "hold_for_operator", "wait"):
        ready = False
        if not abstain:
            abstain = {UNKNOWN: "state_not_recognized", CONFLICT: "conflicting_evidence"}.get(state, "no_safe_action_defined")
    if state == UNKNOWN and any(e == "cue=black" for e in assessment.evidence):
        abstain = "transition_black_frame_wait"
    return Proposal(state, action, False, ready, reason, abstain, priority, note,
                    pol.requires, pol.acknowledged_by, pol.on_failure, candidate)


# -- adopting an already-running match -----------------------------------------------------------------------------
MATCH_FULLY_MANAGED = "fully_managed"
MATCH_ADOPTED_PARTIAL = "adopted_partial"
MATCH_ADOPTED_VERIFIED_VICTORY = "adopted_partial_verified_victory"


def report_class(adopted, victory_verified):
    """How a match is reported. An adopted match is never `fully_managed`: its earlier Rune history is unknown.
    A verified victory is recorded separately, so a victory seen at the end of an adopted match is not lost."""
    if not adopted:
        return MATCH_FULLY_MANAGED
    return MATCH_ADOPTED_VERIFIED_VICTORY if victory_verified else MATCH_ADOPTED_PARTIAL


@dataclass(frozen=True)
class AdoptionPlan:
    adopt: bool
    reason: str
    counters: dict = field(default_factory=dict)
    flags: dict = field(default_factory=dict)


def adoption_plan(assessment, rune_run=0):
    """Starting counters for a match already in progress. Never invents history: no Rune acknowledgement, no
    completed match, no fully managed match, no verified victory, no Chrono latch. The adopted match is tagged
    `adopted_partial` so reports cannot mistake it for a fully managed one."""
    zero = {"matches_completed": 0, "fully_managed_matches": 0, "verified_victories": 0, "rune_attempts": 0,
            "rune_acknowledged": 0, "rune_interrupted": 0, "chrono_claims": 0}
    flags = {"adopted": True, "match_status": MATCH_ADOPTED_PARTIAL, "rune_history_known": False,
             "victory_verified": False, "chrono_latched": False, "chrono_window": assessment.window_coverage,
             "started_in": assessment.state}
    if not assessment.stable:
        return AdoptionPlan(False, "state not stable: " + assessment.reason, zero, flags)
    if assessment.state == PREPARATION:
        flags["adopted"] = False                       # a normal arm, not an adoption
        flags["match_status"] = MATCH_FULLY_MANAGED
        return AdoptionPlan(True, "normal arm at preparation (no history to adopt)", zero, flags)
    if assessment.state == COMBAT:
        if rune_run < RUNE_READY_SAMPLES:
            return AdoptionPlan(False, f"no visible Rune state for {RUNE_READY_SAMPLES} samples", zero, flags)
        return AdoptionPlan(True, "mid-match: observe, act only on a visible ready Rune; earlier presses unknown", zero, flags)
    if assessment.state in POST_MATCH_SCREENS:
        # Coverage is evidence so far (full, partial or unobserved), never inferred from the first screen alone.
        return AdoptionPlan(True, "closeout: the runtime's own two-frame rule later verifies the victory; Rune "
                                  "acknowledgements stay unknown", zero, flags)
    if assessment.state in TRANSITION_SCREENS:
        return AdoptionPlan(True, "between matches: no match to adopt; continue the existing next-match wait", zero, flags)
    return AdoptionPlan(False, f"{assessment.state}: nothing to adopt", zero, flags)
