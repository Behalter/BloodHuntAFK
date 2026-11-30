"""Diagnostic text for a Rune acknowledgement that ends in an abort (RC3 finding A, change P0).

Pure string building; it decides nothing. The runtime evaluates the same abort conditions as before and only
asks this module to describe them, so abort-versus-continue decisions and all input behavior are unchanged.

Compatibility: every message STARTS WITH THE EXACT LEGACY PHRASE it replaces, followed by one space and a
bracketed, semicolon-separated list of key=value fields. Consumers that match the legacy text as a prefix or
a substring keep working. Only a consumer that compared the whole message for equality would notice, and
the repository's own tests were the only such consumers found. The field text contains no commas, so the
details column of actions.csv (schema unchanged) is not re-quoted.

Fields:
  cause   one or more of deadline (the 3 s window passed), overlay (a blessing_shop frame), phase_change
          (a valid HUD in a different phase), joined with +; absent for the other two aborts
  intent  the pending tap (activate, long_wave_activate, cancel)
  streak  consecutive expected observations so far out of the two required
  age     seconds since the tap (includes any pause)
  now     screen/Rune of the frame that ended it
  prev    screen/Rune of the previous frame while the tap was pending (none if this was the first)
  before  the Rune state when the tap was sent
  expect  the Rune states that would have confirmed it
  phase   the phase the tap was sent in
"""

LEGACY_ABORT = "ABORTED: acknowledgement timeout or phase/overlay change."
LEGACY_CONTRADICTORY = "ABORTED: contradictory Rune acknowledgement."
LEGACY_NEW_PROPOSAL = "ABORTED: new proposal while acknowledgement pending."
REQUIRED_STREAK = 2


def abort_causes(*, expired, overlay, phase_changed):
    """The abort conditions that hold, in a fixed order. Empty means none: the run continues."""
    causes = []
    if expired:
        causes.append("deadline")
    if overlay:
        causes.append("overlay")
    if phase_changed:
        causes.append("phase_change")
    return causes


def _obs(observation):
    return "none" if observation is None else f"{observation[0]}/{observation[1]}"


def describe(legacy, *, intent, streak, age, now_obs, prev_obs, before, expected, phase, causes=()):
    fields = []
    if causes:
        fields.append("cause=" + "+".join(causes))
    fields += [f"intent={intent}", f"streak={streak}/{REQUIRED_STREAK}", f"age={age:.2f}s",
               f"now={_obs(now_obs)}", f"prev={_obs(prev_obs)}", f"before={before}",
               "expect=" + "|".join(sorted(expected)), f"phase={phase}"]
    return f"{legacy} [" + "; ".join(fields) + "]"
