"""Observation-only Chrono Rush diagnostics (BUG-001, changes D1 and D2).

Pure bookkeeping; it decides nothing and sends no input. The runtime hands it values it ALREADY computed (the
detector's Observation from the single existing classify call, the latch streak, the SPACE press time); it
never calls the detector, never touches an image, and nothing it returns feeds a decision.

D1  one `chrono match_summary` row per Chrono-enabled match, written to actions.csv (columns unchanged):
    `outcome` (what became of the reward) and `evidence` (what the detector established) are kept apart, and
    "not evaluated", "not recognized" and "recognized but not claimable" are distinct.
D2  a suffix on each SPACE attempt, after the unchanged legacy phrase: `[latch_streak=1/2; latched=no; card=...]`.

All times are the loop's sample clock (the same clock as samples.csv `seconds`), so they line up with the
samples. A SPACE row's own `seconds` in actions.csv is logged a few milliseconds after its tick.
The text contains no commas, so the details column is not re-quoted.
"""
REQUIRED_STREAK = 2
HEADING_THRESHOLD = .80      # documented for the text only; the detector owns the real thresholds
MESSAGE_THRESHOLD = .70

EVIDENCE_NOT_EVALUATED = "not_evaluated"
EVIDENCE_NOT_RECOGNIZED = "not_recognized"
EVIDENCE_NOT_CLAIMABLE = "recognized_not_claimable"
EVIDENCE_SEEN_ONCE = "claimable_seen_once"
EVIDENCE_LATCHED = "claimable_latched"


def _t(value):
    return "none" if value is None else f"{value:.2f}"


def _clean(text):
    """Keep the details column free of commas and field separators."""
    return " ".join(str(text).replace(",", " /").replace(";", ":").split())


def _rel(value, origin):
    return "none" if value is None or origin is None else f"{value - origin:+.2f}"


class ChronoMatchDiagnostics:
    def __init__(self, match):
        self.match = match
        self.emitted = False
        self.eligible = 0
        self.evaluated = 0
        self.first_eligible = self.last_eligible = None
        self.states = {"absent": 0, "not_confirmed": 0, "available": 0}
        self.heading_best = None
        self.message_best = None
        self.first_recognized = None          # first sample whose heading was recognized (not_confirmed or available)
        self.first_claimable = None
        self.longest_streak = 0
        self.latched_at = self.began_at = self.verified_at = None
        self.deferred = 0
        self.spaces = []
        self.card_now = "not_evaluated:no_tick_yet"
        self.streak_now = 0
        self.latched_now = False

    # -- inputs (all values already computed by the runtime) -------------------------------------------------------
    def tick(self, now, eligible, observation, latch_streak, latched):
        """One closeout tick with Chrono enabled. `observation` is the detector Observation if (and only if) the
        runtime classified this frame, else None."""
        self.streak_now, self.latched_now = latch_streak, bool(latched)
        if eligible:
            self.eligible += 1
            self.first_eligible = now if self.first_eligible is None else self.first_eligible
            self.last_eligible = now
        if observation is not None:
            self.evaluated += 1
            state = observation.card if observation.card in self.states else "absent"
            self.states[state] += 1
            self.card_now = state
            scores = getattr(observation, "scores", None) or {}
            heading = scores.get("card")
            if heading is not None and (self.heading_best is None or heading > self.heading_best):
                self.heading_best = heading
            message = scores.get("available")
            if message is not None and (self.message_best is None or message > self.message_best):
                self.message_best = message
            if state in ("not_confirmed", "available") and self.first_recognized is None:
                self.first_recognized = now
            if state == "available" and self.first_claimable is None:
                self.first_claimable = now
        else:
            self.card_now = "not_evaluated:latched" if latched else "not_evaluated:ineligible_frame"
        self.longest_streak = max(self.longest_streak, latch_streak)

    def note_latched(self, now):
        self.latched_at = self.latched_at if self.latched_at is not None else now

    def note_deferred(self, now):
        self.deferred += 1
        self.latched_now = False

    def note_begin(self, now):
        self.began_at = self.began_at if self.began_at is not None else now

    def note_claim_verified(self, now):
        self.verified_at = self.verified_at if self.verified_at is not None else now

    def note_space(self, now):
        self.spaces.append(now)

    # -- outputs ---------------------------------------------------------------------------------------------------
    def space_text(self):
        """D2: appended after the legacy SPACE phrase."""
        return (f"[latch_streak={self.streak_now}/{REQUIRED_STREAK}; latched={'yes' if self.latched_now else 'no'}; "
                f"card={self.card_now}]")

    def evidence(self):
        if self.latched_at is not None:
            return EVIDENCE_LATCHED
        if self.eligible == 0 or self.evaluated == 0:
            return EVIDENCE_NOT_EVALUATED
        if self.states["available"]:
            return EVIDENCE_SEEN_ONCE if self.longest_streak < REQUIRED_STREAK else EVIDENCE_LATCHED
        if self.states["not_confirmed"]:
            return EVIDENCE_NOT_CLAIMABLE
        return EVIDENCE_NOT_RECOGNIZED

    def outcome(self):
        if self.verified_at is not None:
            return "claim_verified"
        if self.began_at is not None:
            return "collection_incomplete"
        if self.latched_at is not None:
            return "latched_not_collected"
        return "not_latched"

    def summary(self, ended_by, end_reason=""):
        completed = ended_by in ("replay", "chrono_flow_done")
        rel = self.first_eligible
        space = "|".join(_rel(s, rel) for s in self.spaces) or "none"
        vs_sighting = ("|".join(_rel(s, self.first_recognized) for s in self.spaces)
                       if self.spaces and self.first_recognized is not None else "none")
        message = "not_evaluated" if self.message_best is None else f"{self.message_best:.3f}"
        heading = "not_evaluated" if self.heading_best is None else f"{self.heading_best:.3f}"
        window = "none" if self.first_eligible is None else f"{self.first_eligible:.2f}-{self.last_eligible:.2f}"
        reason = [f"end_reason={_clean(end_reason)}"] if end_reason else []
        return "; ".join([
            f"outcome={self.outcome()}", f"evidence={self.evidence()}",
            f"status={'completed' if completed else 'interrupted'}", f"ended_by={ended_by}",
            f"eligible={self.eligible}", f"evaluated={self.evaluated}", f"window={window}",
            f"heading_best={heading}", f"message_best={message}",
            f"states=absent:{self.states['absent']}/not_confirmed:{self.states['not_confirmed']}/available:{self.states['available']}",
            f"longest_streak={self.longest_streak}",
            f"first_recognized={_t(self.first_recognized)}", f"first_recognized_rel={_rel(self.first_recognized, rel)}",
            f"first_claimable={_t(self.first_claimable)}",
            f"space={space}", f"space_vs_first_sighting={vs_sighting}",
            f"latched={_t(self.latched_at)}", f"collection_began={_t(self.began_at)}",
            f"claim_verified={_t(self.verified_at)}", f"deferred={self.deferred}",
        ] + reason)
