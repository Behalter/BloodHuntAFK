"""Diagnostic text for two terminations that previously said nothing about their cause (BUG-003 option B, BUG-005).

Pure string building; it decides nothing. The runtime evaluates the same stop conditions as before and only asks this
module to DESCRIBE what it had already observed, so stop-versus-continue decisions, timeouts and all input behavior are
unchanged (tests/test_stop_diagnostics.py: golden equivalence over 21 mocked-runtime scenarios taken from the runtime
before the change).

Compatibility: every message STARTS WITH THE EXACT LEGACY PHRASE it extends, followed by one space and a bracketed,
semicolon-separated list of key=value fields, the same convention as scripts/ack_diagnostics.py. Consumers that match the
legacy text as a prefix or a substring keep working. Field values contain no commas, semicolons or brackets, so the
details column of actions.csv (schema unchanged) is not re-quoted. Nothing here carries an image, a path or an identifier.

BUG-003, pause and resume (pre-pause tap unresolved; resume state not verified):
  origin    why recovery was running: pause, pause_stun, stun or hud
  pause     seconds the last operator pause lasted, as the runtime measured it from the pause row to the resume
            (0.1 s polling resolution; none if there was none this session)
  waited    seconds from the resume until this stop
  pending   the unresolved tap as intent@phase (none when no tap was pending)
  tap_age   seconds from the tap to this stop, including the pause
  expect    the Rune states that would have confirmed the tap
  before    the Rune state when the tap was sent
  now       screen/Rune of the resumed observation that decided it
  ability   the stun detector's reading on that frame (clear, blocked, unknown, none)
  gate      what the existing resume rule saw: phase_differs, rune_unexpected, matches, not_applicable (nothing pending),
            or not_evaluated (the stop came before three stable observations let the rule run)
  A note on `gate`: it restates the existing rule (same phase AND expected Rune state, else stop); it does not add a test.

BUG-005, closeout timeout:
  closeout       seconds since the closeout began (pauses restart this clock, as before)
  screen         the classifier's screen label on the last frame
  reason         the classifier's reason for that label
  phase          the wave detector's phase on the last frame
  markers        the screen markers on the last frame (none if empty)
  victory        verified (two consecutive victory frames seen) or not_verified, with the current streak
  summary        verified or not_verified, with the current streak
  replay_button  seen/not_seen on the last navigation look, and whether it was ever seen in this closeout
  skip_button    the same for the skip control
  space          SPACE presses sent so far (the existing bound is 5)
  screens        distinct screen labels seen in this closeout, in order (capped)
  markers_seen   distinct markers seen in this closeout (capped)
  chrono         whether a reward card had been latched (off when the Chrono setting is off)
"""

LEGACY_PRE_PAUSE = "STOPPED: pre-pause Rune tap unresolved; no automatic retry."
LEGACY_RESUME_NOT_VERIFIED = "STOPPED: resume state not verified within 30 seconds."
LEGACY_CLOSEOUT_TIMEOUT = "STOPPED: closeout timeout; no further input."

CAP = 8                                    # distinct screens or markers listed; a count follows when more were seen


def clean(value):
    """One field value: plain text without the characters that delimit the field list."""
    text = "none" if value is None else str(value)
    for bad in (",", ";", "[", "]", "\r", "\n", '"'):
        text = text.replace(bad, "_")
    return text.strip() or "none"


def listing(items):
    """An ordered, distinct list as a|b|c, capped, with +N for the remainder."""
    seen = []
    for item in items:
        item = clean(item)
        if item not in seen:
            seen.append(item)
    if not seen:
        return "none"
    text = "|".join(seen[:CAP])
    return text + (f"+{len(seen) - CAP}" if len(seen) > CAP else "")


def _seconds(value):
    return "none" if value is None else f"{value:.2f}s"


def _obs(screen, rune):
    return f"{clean(screen)}/{clean(rune)}"


def gate_reading(*, resumed_screen, resumed_rune, pending_phase, expected):
    """What the existing rule (same phase and an expected Rune state) concludes; a restatement, never a decision."""
    if pending_phase is None:
        return "not_applicable"
    if resumed_screen != pending_phase:
        return "phase_differs"
    if resumed_rune not in expected:
        return "rune_unexpected"
    return "matches"


def pause_text(legacy, *, origin, pause_seconds, waited, pending, tap_age, resumed_screen, resumed_rune, ability_state,
               gate_evaluated=True):
    """`pending` is None or (intent, phase, before, expected) as held by the runtime. `gate_evaluated` is False when the
    stop came before the existing resume rule could run (three stable observations were never obtained)."""
    fields = [f"origin={clean(origin)}", f"pause={_seconds(pause_seconds)}", f"waited={_seconds(waited)}"]
    if pending is None:
        fields += ["pending=none", "tap_age=none", "expect=none", "before=none"]
        gate = "not_applicable"
    else:
        intent, phase, before, expected = pending
        fields += [f"pending={clean(intent)}@{clean(phase)}", f"tap_age={_seconds(tap_age)}",
                   "expect=" + "|".join(sorted(clean(e) for e in expected)), f"before={clean(before)}"]
        gate = (gate_reading(resumed_screen=resumed_screen, resumed_rune=resumed_rune, pending_phase=phase,
                             expected=expected) if gate_evaluated else "not_evaluated")
    fields += [f"now={_obs(resumed_screen, resumed_rune)}", f"ability={clean(ability_state)}", f"gate={gate}"]
    return f"{legacy} [" + "; ".join(fields) + "]"


def safe_text(builder, legacy, **fields):
    """Run a text builder; if it fails for any reason, return the exact legacy phrase. A diagnostic can therefore never
    change a stop into a crash or change which stop happens."""
    try:
        return builder(legacy, **fields)
    except Exception:
        return legacy


def _button(last, ever):
    return ("seen" if last else "not_seen") + ("/ever" if ever else "/never")


def closeout_text(legacy, *, closeout_seconds, screen, reason, phase, markers, victory_verified, victory_streak,
                  summary_verified, summary_streak, replay_last, replay_ever, skip_last, skip_ever, space_presses,
                  screens, markers_seen, chrono_latched):
    fields = [f"closeout={_seconds(closeout_seconds)}", f"screen={clean(screen)}", f"reason={clean(reason)}",
              f"phase={clean(phase)}", f"markers={listing(markers)}",
              f"victory={'verified' if victory_verified else 'not_verified'}/{int(victory_streak)}",
              f"summary={'verified' if summary_verified else 'not_verified'}/{int(summary_streak)}",
              f"replay_button={_button(replay_last, replay_ever)}", f"skip_button={_button(skip_last, skip_ever)}",
              f"space={int(space_presses)}", f"screens={listing(screens)}", f"markers_seen={listing(markers_seen)}",
              f"chrono={'latched' if chrono_latched else 'not_latched'}"]
    return f"{legacy} [" + "; ".join(fields) + "]"
