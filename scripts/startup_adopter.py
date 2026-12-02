"""Feature #7: guarded startup adoption, the FIRST input-capable transition. EXPERIMENTAL, default OFF
(setting WAVE_STARTUP_ADOPT).

When the bot is started while the game already shows a final summary, and every guard below holds, it may click One
More Round once and hand over to the runtime's existing next-match wait (hero confirmation, preparation, arming).
It decides nothing else: every other proposal of the adoption machine (combat, hero, lobby) stays inert here.

It does not click. The runtime performs the click through its own `click_local`, `safe_input` and focus checks; this
module only says whether, and records that the one bounded click happened. All guards, in the machine and here:

  * the game shows the final summary as ITS OWN state, stably: at least three fresh, CONSECUTIVE final-summary
    samples spanning at least 1.0 s (S1b correction). The classifier's post-match stability groups banner, MVP,
    progression, results and summary into one family, so it alone could be satisfied by earlier screens and let
    the first summary sample click; this guard counts only exact final-summary samples. Any other state
    (results, progression, MVP, unknown, conflict), a sampling gap, a pause or a focus loss restarts the count;
  * the runtime's own victory rule has fired: two consecutive frames with the victory header (kept separate from
    the guard above). A summary without it (a defeat or a draw has none) never adopts;
  * the One More Round button is active (the runtime's template check, evaluated only on such frames);
  * no Chrono reward can be bypassed that was SEEN. This module runs while the bot is UNARMED, when the runtime's
    reward-latch feed is not running, so no screen coverage counts (`latch_feed_active=False`). With the Chrono setting
    ON: a claimable card seen on the card screens, a latched reward, an active flow or partial coverage hold for the
    operator; an UNOBSERVED window with no card seen replays once (S1c: logged `chrono_window_unobserved`, which says only
    that the window was not seen). The S1b candidate held in that case; its rule is `proceed_if_unobserved=False`, set
    below to True for S1c. With the setting OFF it is not collecting and may click;
  * one click per session (`clicked_at`); after it the runtime's own rules for an unacknowledged replay apply;
  * focus, pause, stop, timeout and conflict protections are the runtime's, plus the machine's: a stop, a pause or a
    focus loss ends the offer; the runtime still aborts on its own limits.

Defeat and draw: no detector exists. The protection is POSITIVE victory evidence (the victory header, twice); the
machine's defeat/draw gate is treated as satisfied only on that basis, which is the same protection the normal replay
relies on. This is a judgement for the PM to confirm (docs/research/startup_adoption_design.md section 15).

Reports: an adopted replay is counted as `adopted replays`, never as a match or a victory, and the replay row says
`adopted_partial`. Rows go to actions.csv as intent `startup`, no commas.
"""
from dataclasses import dataclass

from scripts import startup_adoption as ad
from scripts import startup_classifier as sc

MAX_ROWS = 40
SUMMARY_SAMPLES = 3          # consecutive final-summary samples required (S1b)
SUMMARY_SPAN = 1.0           # ... spanning at least this many seconds


@dataclass(frozen=True)
class AdoptStep:
    decision: object
    rows: tuple = ()
    action: str = ""            # "" or "guarded_replay"
    replay_hit: object = None   # the template hit the runtime clicks


def _clean(text):
    return " ".join(str(text).replace(",", " /").replace(";", ":").split())


class StartupAdopter:
    def __init__(self, chrono_enabled, chrono_event="unknown"):
        self.chrono_enabled = bool(chrono_enabled)
        self.chrono_event = chrono_event
        self.observer = sc.StartupObserver()
        self.machine = ad.AdoptionMachine()
        self.victory_streak = 0
        self.clicked_at = None
        self.rows = 0
        self.last_key = None
        self.summary_run = []            # times of the current run of consecutive exact final-summary samples
        self.last_coverage = "n/a"        # the Chrono reward-window coverage of the latest decision
        self.card_frames = 0             # frames on which the reward-card detector actually ran (diagnostic only)

    @staticmethod
    def victory_frame(row):
        """The runtime's own rule (wave_runtime closeout block)."""
        return row.screen == "victory_banner" or (
            row.screen in ("progression", "results", "final_summary") and "victory_header" in row.markers.split(";"))

    def _summary_run(self, now, state, focus_ok):
        """The exact-state streak: only consecutive final-summary samples count; everything else restarts it."""
        if not focus_ok or state != sc.FINAL_SUMMARY:
            self.summary_run = []
        else:
            if self.summary_run and (now - self.summary_run[-1] > sc.MAX_SAMPLE_GAP or now < self.summary_run[-1]):
                self.summary_run = []                  # a sampling gap or a clock reset
            self.summary_run.append(now)
        return len(self.summary_run) >= SUMMARY_SAMPLES and now - self.summary_run[0] >= SUMMARY_SPAN

    def step(self, now, row, replay_provider, focus_ok=True, chrono_obs=None, cue=None):
        """`replay_provider()` returns the One More Round template hit or None; it is called only on a stable final
        summary with a verified victory, so it costs nothing elsewhere."""
        self.victory_streak = self.victory_streak + 1 if self.victory_frame(row) else 0
        if chrono_obs is not None:
            self.card_frames += 1
        assessment = self.observer.feed(now, row, chrono_obs, cue)
        exact = self._summary_run(now, assessment.state, focus_ok)
        verified = self.victory_streak >= 2
        hit = None
        if self.clicked_at is None and exact and verified:
            hit = replay_provider()
        decision = self.machine.step(now, ad.Inputs(
            assessment, self.observer.rune_run, focus_ok=focus_ok, chrono_enabled=self.chrono_enabled,
            chrono_event=self.chrono_event, latch_available=False, latch_feed_active=False,
            victory_verified=verified, replay_button_active=hit is not None, defeat_handling_available=True,
            proceed_if_unobserved=True))
        self.last_coverage = decision.coverage
        action = ""
        if (self.clicked_at is None and hit is not None and decision.mode == ad.ADOPT_CLOSEOUT
                and decision.future == ("guarded_replay",)):
            action = "guarded_replay"
        return AdoptStep(decision, self._rows(decision, assessment), action, hit if action else None)

    def _rows(self, d, a):
        key = (d.mode, d.future, d.reason[:40], d.coverage, a.stable, len(self.summary_run) >= SUMMARY_SAMPLES)
        if key == self.last_key or self.rows >= MAX_ROWS:
            return ()
        self.last_key = key
        self.rows += 1
        return (("adopt_decision", "; ".join([
            f"mode={d.mode}", f"status={d.status or 'none'}", f"state={a.state}", f"stable={'yes' if a.stable else 'no'}",
            f"reason={_clean(d.reason)}", f"victory_frames={min(self.victory_streak, 9)}",
            f"summary_samples={min(len(self.summary_run), 9)}", f"card_frames_evaluated={min(self.card_frames, 99)}",
            f"chrono={'on' if self.chrono_enabled else 'off'}", f"chrono_event={self.chrono_event}",
            f"collecting={'yes' if d.collecting else 'no'}", f"chrono_window={d.coverage}",
            f"future={'|'.join(d.future) or 'none'}", f"gates={'|'.join(d.gates) or 'none'}",
            "decision_only=yes"])),)

    def note_click(self, now):
        """The runtime clicked: one bounded click per session."""
        self.clicked_at = now

    def note_pause(self, now):
        """The runtime paused and resumed: discard the settling window, the victory streak and the timers' origins."""
        self.observer.note_pause()
        self.machine.resume(now)
        self.victory_streak = 0
        self.summary_run = []

    def replay_text(self):
        return (f"[adopted_partial; startup adoption; victory_frames={min(self.victory_streak, 9)}; "
                f"chrono={'on' if self.chrono_enabled else 'off'}; chrono_event={self.chrono_event}; chrono_window={self.last_coverage}; card_frames_evaluated={min(self.card_frames, 99)}]")
