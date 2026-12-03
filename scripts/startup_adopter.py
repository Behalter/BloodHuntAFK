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

Defeat (WAVE_DEFEAT, v1.4): Blood Hunt has no draw screen. With the option on, the POSITIVE DEFEAT header
(scripts/defeat_marker.py, seen on two consecutive frames, no victory header) unlocks the same navigation and the same
guarded replay as a victory, and it is counted separately: an adopted defeat replay is `adopted defeat replays`, never
a victory. With the option off the protection is POSITIVE victory evidence only (the S1b rule).

Screen advance (WAVE_STARTUP_ADVANCE, v1.4): on progression or results with a verified outcome, and only when the
machine allows `space_advance` (so never while a Chrono reward is at risk), it asks the runtime to press SPACE under
the runtime's own bounded rule (the SPACE template on screen on two consecutive samples, at most 5 presses, 3 s apart).

Hero selection (WAVE_STARTUP_HERO, v1.4): with a verified Thor portrait and an active Confirm button, it hands over
to the runtime's existing next-match wait, which performs its own single guarded Confirm and then waits for the
acknowledgement and the preparation screen. It never clicks itself.

Reports: an adopted replay is counted as `adopted replays`, never as a match or a victory, and the replay row says
`adopted_partial`. Rows go to actions.csv as intent `startup`, no commas.
"""
from dataclasses import dataclass

from scripts import startup_adoption as ad
from scripts import startup_classifier as sc

MAX_ROWS = 40
SUMMARY_SAMPLES = 3          # consecutive final-summary samples required (S1b)
SUMMARY_SPAN = 1.0           # ... spanning at least this many seconds
MAX_SPACE = 5                # the runtime's bounded SPACE advancement limit
SPACE_GAP = 3.0              # seconds between SPACE presses (the runtime's next_nav_at)
SPACE_STREAK = 2             # consecutive samples with the SPACE template before a press


@dataclass(frozen=True)
class AdoptStep:
    decision: object
    rows: tuple = ()
    action: str = ""            # "", "guarded_replay", "advance_space" or "hero_handoff"
    replay_hit: object = None   # the template hit the runtime clicks
    skip_hit: object = None     # the SPACE template hit that allowed an advance_space press


def _clean(text):
    return " ".join(str(text).replace(",", " /").replace(";", ":").split())


class StartupAdopter:
    def __init__(self, chrono_enabled, chrono_event="unknown", defeat=False, advance=False, hero=False):
        self.chrono_enabled = bool(chrono_enabled)
        self.chrono_event = chrono_event
        self.defeat = bool(defeat)           # WAVE_DEFEAT: a positively recognised defeat is a verified outcome
        self.advance = bool(advance)         # WAVE_STARTUP_ADVANCE: SPACE on progression and results
        self.hero = bool(hero)               # WAVE_STARTUP_HERO: hand a verified hero selection to the runtime
        self.defeat_streak = 0
        self.outcome = ""                    # "victory" or "defeat": the outcome the adopted closeout is built on
        self.space_streak = 0
        self.space_presses = 0
        self.next_space_at = 0.0
        self.handed_off = False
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

    @staticmethod
    def defeat_frame(row):
        """The defeat counterpart of `victory_frame`: a positive defeat header and no victory header."""
        markers = row.markers.split(";")
        return row.screen in ("progression", "results", "final_summary") and "defeat_header" in markers \
            and "victory_header" not in markers

    def _summary_run(self, now, state, focus_ok):
        """The exact-state streak: only consecutive final-summary samples count; everything else restarts it."""
        if not focus_ok or state != sc.FINAL_SUMMARY:
            self.summary_run = []
        else:
            if self.summary_run and (now - self.summary_run[-1] > sc.MAX_SAMPLE_GAP or now < self.summary_run[-1]):
                self.summary_run = []                  # a sampling gap or a clock reset
            self.summary_run.append(now)
        return len(self.summary_run) >= SUMMARY_SAMPLES and now - self.summary_run[0] >= SUMMARY_SPAN

    def step(self, now, row, replay_provider, focus_ok=True, chrono_obs=None, cue=None,
             skip_provider=None, hero_provider=None):
        """`replay_provider()` returns the One More Round template hit or None; it is called only on a stable final
        summary with a verified outcome, so it costs nothing elsewhere. `skip_provider()` (the SPACE template) and
        `hero_provider()` (thor, confirm, cancel) are likewise called only where the option asks for them."""
        self.victory_streak = self.victory_streak + 1 if self.victory_frame(row) else 0
        self.defeat_streak = self.defeat_streak + 1 if (self.defeat and self.defeat_frame(row)) else 0
        if chrono_obs is not None:
            self.card_frames += 1
        assessment = self.observer.feed(now, row, chrono_obs, cue)
        exact = self._summary_run(now, assessment.state, focus_ok)
        verified = self.victory_streak >= 2
        defeated = self.defeat_streak >= 2
        if verified or defeated:
            self.outcome = "victory" if verified else "defeat"
        hit = None
        if self.clicked_at is None and exact and (verified or defeated):
            hit = replay_provider()
        hero_seen = (False, False, False)
        if self.hero and not self.handed_off and assessment.state == sc.HERO_SELECTION and hero_provider is not None:
            hero_seen = tuple(bool(v) for v in hero_provider())
        decision = self.machine.step(now, ad.Inputs(
            assessment, self.observer.rune_run, focus_ok=focus_ok, chrono_enabled=self.chrono_enabled,
            chrono_event=self.chrono_event, latch_available=False, latch_feed_active=False,
            victory_verified=verified, defeat_verified=defeated and not verified,
            replay_button_active=hit is not None, defeat_handling_available=True,
            proceed_if_unobserved=True,
            hero_thor=hero_seen[0], hero_confirm_active=hero_seen[1], hero_cancel_visible=hero_seen[2]))
        self.last_coverage = decision.coverage
        action = ""
        skip = None
        if (self.clicked_at is None and hit is not None and decision.mode == ad.ADOPT_CLOSEOUT
                and decision.future == ("guarded_replay",)):
            action = "guarded_replay"
        elif (self.advance and skip_provider is not None and self.clicked_at is None and focus_ok
                and decision.mode == ad.ADOPT_CLOSEOUT and "space_advance" in decision.future
                and assessment.state in (sc.PROGRESSION, sc.RESULTS) and self.space_presses < MAX_SPACE):
            skip = skip_provider()
            self.space_streak = self.space_streak + 1 if skip else 0
            if skip and self.space_streak >= SPACE_STREAK and now >= self.next_space_at:
                action = "advance_space"
            else:
                skip = None
        else:
            self.space_streak = 0
        if (action == "" and self.hero and not self.handed_off and decision.mode == ad.NEXT_MATCH_WAIT
                and decision.future == ("hero_confirm",)):
            action = "hero_handoff"
        return AdoptStep(decision, self._rows(decision, assessment), action, hit if action == "guarded_replay" else None,
                         skip if action == "advance_space" else None)

    def _rows(self, d, a):
        key = (d.mode, d.future, d.reason[:40], d.coverage, a.stable, len(self.summary_run) >= SUMMARY_SAMPLES)
        if key == self.last_key or self.rows >= MAX_ROWS:
            return ()
        self.last_key = key
        self.rows += 1
        return (("adopt_decision", "; ".join([
            f"mode={d.mode}", f"status={d.status or 'none'}", f"state={a.state}", f"stable={'yes' if a.stable else 'no'}",
            f"reason={_clean(d.reason)}", f"victory_frames={min(self.victory_streak, 9)}",
            *([f"defeat_frames={min(self.defeat_streak, 9)}"] if self.defeat else []),
            f"summary_samples={min(len(self.summary_run), 9)}", f"card_frames_evaluated={min(self.card_frames, 99)}",
            f"chrono={'on' if self.chrono_enabled else 'off'}", f"chrono_event={self.chrono_event}",
            f"collecting={'yes' if d.collecting else 'no'}", f"chrono_window={d.coverage}",
            f"future={'|'.join(d.future) or 'none'}", f"gates={'|'.join(d.gates) or 'none'}",
            "decision_only=yes"])),)

    def note_space(self, now):
        """The runtime pressed SPACE: count it and space the next press."""
        self.space_presses += 1
        self.space_streak = 0
        self.next_space_at = now + SPACE_GAP

    def note_handoff(self):
        """The runtime took over the hero selection: one hand-over per session."""
        self.handed_off = True

    def note_click(self, now):
        """The runtime clicked: one bounded click per session."""
        self.clicked_at = now

    def note_pause(self, now):
        """The runtime paused and resumed: discard the settling window, the victory streak and the timers' origins."""
        self.observer.note_pause()
        self.machine.resume(now)
        self.victory_streak = 0
        self.defeat_streak = 0
        self.space_streak = 0
        self.summary_run = []

    def replay_text(self):
        outcome = "; outcome=defeat" if self.outcome == "defeat" else ""
        return (f"[adopted_partial; startup adoption{outcome}; victory_frames={min(self.victory_streak, 9)}; "
                f"chrono={'on' if self.chrono_enabled else 'off'}; chrono_event={self.chrono_event}; chrono_window={self.last_coverage}; card_frames_evaluated={min(self.card_frames, 99)}]")
