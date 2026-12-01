"""Feature #7 Phase C: shadow-mode startup assessment. OBSERVATION ONLY, default OFF (setting WAVE_STARTUP_SHADOW).

Wraps the read-only startup classifier for the runtime. It sends no input and decides nothing: the runtime hands it
values it ALREADY computed (the combined timeline row, plus optionally a Chrono observation), and the strings it
returns are written to actions.csv as `startup` rows. Nothing it returns feeds a decision.

Rows (columns unchanged, no commas):
  startup assessment  written only when the settled picture changes (state, stable, action, abstention reason or
                      Chrono window coverage), at most MAX_ROWS per session:
                      state, stable, family, settled_for (samples and seconds), evidence, action, ready, abstain,
                      chrono_window (n/a, unobserved, partial or full: evidence so far, final at the summary),
                      chrono_priority, adoption
  startup summary     exactly one per session, when the bot arms or the session ends

The classifier is discrete, so "confidence" is the evidence list plus how long the state has been stable; there is
no invented numeric score.
"""
from scripts import startup_classifier as sc

MAX_ROWS = 60                 # a long unknown startup must not flood actions.csv
BLACK_LEVEL = 12              # mean grey level (0-255) below which an unknown frame is called black
BLACK_STRIDE = 24             # sample every 24th pixel of every 24th row: a few thousand reads, no copy


def _clean(text):
    return " ".join(str(text).replace(",", " /").replace(";", ":").split())


def black_cue(frame):
    """Cheap hint for an otherwise unknown frame: 'black' (loading or transition) or None. Strided read of the
    frame that is already in memory; computed only for unknown frames, and only while the shadow window is open."""
    try:
        sample = frame[::BLACK_STRIDE, ::BLACK_STRIDE]
        return "black" if float(sample.mean()) < BLACK_LEVEL else None
    except Exception:
        return None


class StartupShadow:
    def __init__(self, chrono_enabled):
        self.chrono_enabled = bool(chrono_enabled)
        self.observer = sc.StartupObserver()
        self.rows = 0
        self.last_key = None
        self.first_t = None
        self.first_stable = None          # (state, seconds after the first sample)
        self.last = None                  # (assessment, proposal)
        self.finished = False

    def note_pause(self):
        """The runtime paused and resumed: its observation streaks were discarded, so the shadow's settling
        window and the Chrono window continuity are too (a pause inside the window is not full coverage)."""
        self.observer.note_pause()

    def wants_chrono(self, screen_label):
        """The Chrono detector is only needed to tell a lobby or event page from an unknown frame."""
        return self.chrono_enabled and screen_label == "unknown"

    def feed(self, t, row, chrono_obs=None, cue=None):
        """-> list of (status, details) to log. Never raises into the caller's decisions."""
        if self.first_t is None:
            self.first_t = t
        assessment = self.observer.feed(t, row, chrono_obs, cue)
        proposal = sc.propose(assessment, self.chrono_enabled)
        self.last = (assessment, proposal)
        if assessment.stable and self.first_stable is None:
            self.first_stable = (assessment.state, t - self.first_t)
        key = (assessment.state, assessment.stable, proposal.action, proposal.abstain, assessment.window_coverage)
        if key == self.last_key or self.rows >= MAX_ROWS:
            return []
        self.last_key = key
        self.rows += 1
        plan = sc.adoption_plan(assessment, self.observer.rune_run)
        adoption = (f"adopt:{plan.flags['match_status']}" if plan.adopt else f"no:{_clean(plan.reason)}")
        details = "; ".join([
            f"state={assessment.state}", f"stable={'yes' if assessment.stable else 'no'}", f"family={assessment.family}",
            f"settled_for={assessment.samples}x/{assessment.span:.2f}s",
            "evidence=" + "|".join(_clean(e) for e in assessment.evidence),
            f"action={proposal.action}", f"ready={'yes' if proposal.ready else 'no'}",
            f"abstain={_clean(proposal.abstain) or 'none'}", f"chrono_window={assessment.window_coverage}",
            f"chrono_priority={'yes' if proposal.chrono_priority else 'no'}", f"adoption={adoption}",
            "sends_input=no",
        ])
        return [("assessment", details)]

    def summary(self, ended_by, end_reason=""):
        """-> (status, details) once, else None."""
        if self.finished:
            return None
        self.finished = True
        assessment, proposal = self.last if self.last else (None, None)
        first = "none" if self.first_stable is None else f"{self.first_stable[0]}@{self.first_stable[1]:.2f}s"
        parts = [f"ended_by={ended_by}", f"first_stable={first}",
                 f"last_state={assessment.state if assessment else 'none'}",
                 f"last_action={proposal.action if proposal else 'none'}",
                 f"last_abstain={(_clean(proposal.abstain) or 'none') if proposal else 'none'}",
                 f"chrono_window={assessment.window_coverage if assessment else 'n/a'}",
                 f"rows={self.rows}" + ("+" if self.rows >= MAX_ROWS else ""), "sends_input=no"]
        if end_reason:
            parts.append(f"end_reason={_clean(end_reason)}")
        return ("summary", "; ".join(parts))
