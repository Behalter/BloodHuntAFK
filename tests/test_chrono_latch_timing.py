"""Chrono Rush reward latch versus post-match navigation (BUG-001): characterization only; no runtime change.

Source ordering inside the closeout block of bloodhunt/wave_runtime.py, per tick:
  1. the reward LATCH is fed (only while `closeout_since` is set, the latch is not yet set, and the frame is an
     "eligible card" frame: screen progression or results, victory_header marker, phase not preparation/combat);
  2. the final-summary streak is updated;
  3. replay is considered (needs two final-summary samples and an active One More Round button); with the latch set
     it starts the Chrono claim sequence instead of clicking replay;
  4. SPACE advancement is considered (two consecutive eligible samples with the SPACE template visible, at least
     3 s since the previous SPACE, at most 5 presses).
The latch needs TWO CONSECUTIVE eligible samples (0.5 s apart) that each show a claimable card.

Mocked integration testing; the game's reaction to SPACE cannot be modelled, so these show when the BOT can press
SPACE or leave relative to the latch, not what the game would do. Not Windows acceptance.
"""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

try:
    from tests.test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame
except ImportError:
    from test_stun_runtime_integration import ACTIVE, ARM, END, RuntimeFixture, frame

from bloodhunt.wave_state import Phase
from scripts import chrono_detector as cd
from scripts.chrono_flow import RewardLatch


def obs(card):
    return NS(card=card, event="absent", lobby=False, reward_popup=False, scores={}, solo_verified=False)


def post(screen, markers=("victory_header",), card="absent", skip=False, phase=Phase.POST_MATCH):
    f = frame(phase, screen=screen, markers=markers)
    f.chrono, f.skip = obs(card), skip
    return f


VB = post("victory_banner", markers=("victory_banner",), phase=Phase.UNKNOWN)
MVP = post("mvp", markers=("mvp",), phase=Phase.UNKNOWN)
UNK = post("unknown", markers=(), phase=Phase.UNKNOWN)
SUMM = post("final_summary", markers=("victory_header", "summary"))
MATCH_FOUND = frame(Phase.UNKNOWN, screen="match_found")
RES = lambda card="absent", skip=True: post("results", card=card, skip=skip)
PROG = lambda card="absent", skip=True: post("progression", markers=("victory_header", "acquired"), card=card, skip=skip)
CARD = "available"
LEAD = ARM + [ACTIVE] * 4 + [END] + [VB] * 2 + [MVP] * 4


def run(flow, **kw):
    class StandIn:
        classify = staticmethod(lambda image: getattr(image, "chrono", obs("absent")))
    with patch.object(cd.ChronoDetector, "load", classmethod(lambda cls, path: StandIn())):
        return RuntimeFixture(LEAD + flow, chrono=True, replay=True, trace=False, **kw).run()


def t_of(f, intent=None, status=None, text=None):
    for r in f.events:
        if ((intent is None or r["intent"] == intent) and (status is None or r["status"] == status)
                and (text is None or text in r["details"])):
            return float(r["seconds"])
    return None


def space_times(f):
    return [float(r["seconds"]) for r in f.events if r["intent"] == "space" and r["status"] == "attempt"]


def first_eligible(f):
    return t_of(f, status="closeout", text="results")


class LatchUnitTests(unittest.TestCase):
    def test_two_consecutive_claimable_observations_latch(self):
        latch = RewardLatch()
        self.assertFalse(latch.observe(CARD, True))
        self.assertTrue(latch.observe(CARD, True))

    def test_any_interruption_resets_the_streak(self):
        for interrupter in (("absent", True), ("not_confirmed", True), (CARD, False)):
            with self.subTest(interrupter=interrupter):
                latch = RewardLatch()
                latch.observe(CARD, True)
                latch.observe(*interrupter)
                self.assertFalse(latch.observe(CARD, True))        # streak restarted: only one positive again
                self.assertTrue(latch.observe(CARD, True))

    def test_a_progress_only_card_never_latches(self):
        latch = RewardLatch()
        for _ in range(10):
            self.assertFalse(latch.observe("not_confirmed", True))

    def test_once_latched_it_stays(self):
        latch = RewardLatch()
        latch.observe(CARD, True), latch.observe(CARD, True)
        self.assertTrue(latch.observe("absent", False))


class PostMatchSequenceTests(unittest.TestCase):
    def test_rc2_success_shape_latches_after_the_first_space_and_before_the_second(self):
        """Mirrors the RC2 live claim: SPACE at the 2nd eligible sample, card latched, second SPACE 3 s after the first."""
        f = run([RES(), PROG(), RES(), RES(CARD), RES(CARD), RES(CARD), RES(CARD), RES(), RES(), SUMM, SUMM, SUMM, MATCH_FOUND])
        t0 = first_eligible(f)
        spaces = space_times(f)
        latched = t_of(f, intent="chrono", status="available")
        self.assertEqual(round(spaces[0] - t0, 2), .5)                    # 2nd eligible sample
        self.assertLess(spaces[0], latched)
        self.assertGreaterEqual(spaces[1] - spaces[0], 3.0)               # next_nav_at = +3 s
        self.assertLess(latched, spaces[1])
        self.assertIsNotNone(t_of(f, intent="chrono", status="begin"))
        self.assertEqual(f.count("attempt", "replay"), 0)                 # the claim sequence replaces the replay click

    def test_card_first_seen_at_the_second_eligible_sample_lets_space_fire_before_the_latch(self):
        """HAZARD (bot side): SPACE is sent in the same tick as the first claimable observation."""
        f = run([RES(), RES(CARD), RES(CARD), RES(CARD), RES(), RES(), SUMM, SUMM, SUMM, MATCH_FOUND])
        space, latched = space_times(f)[0], t_of(f, intent="chrono", status="available")
        self.assertLess(space, latched)
        self.assertEqual(round(latched - space, 2), .5)                   # latch completes one sample after SPACE

    def test_a_single_sighting_cannot_latch_and_is_now_recorded_only_in_the_match_summary(self):
        """If SPACE removes the card after one sample the reward is still missed (behavior unchanged), but D1 now
        records it: no available/begin row, exactly one match_summary saying the card was seen once."""
        f = run([RES(), RES(CARD), RES(skip=False), RES(skip=False), RES(skip=False), SUMM, SUMM, SUMM, MATCH_FOUND])
        self.assertIsNone(t_of(f, intent="chrono", status="available"))
        rows = [r for r in f.events if r["intent"] == "chrono"]
        self.assertEqual([r["status"] for r in rows], ["match_summary"])
        self.assertIn("evidence=claimable_seen_once", rows[0]["details"])
        self.assertIn("outcome=not_latched", rows[0]["details"])
        self.assertEqual(f.count("attempt", "replay"), 1)                 # the bot replays and the card is gone
        self.assertEqual(f.count("match_complete"), 1)

    def test_a_flicker_between_two_sightings_resets_the_streak(self):
        for gap in (MVP, UNK, RES("absent")):
            with self.subTest(gap=gap.p.screen):
                f = run([RES(), RES(CARD), gap, RES(CARD), gap, RES(), SUMM, SUMM, SUMM, MATCH_FOUND])
                self.assertIsNone(t_of(f, intent="chrono", status="available"))


class EligibleScreenTests(unittest.TestCase):
    def test_a_card_on_any_screen_but_progression_or_results_is_never_latched(self):
        """The detector is not even asked: only these two screens feed the latch."""
        # each carries the victory_header marker, so only the SCREEN rule can exclude it
        for screen_frame in (post("mvp", markers=("victory_header", "mvp"), card=CARD, phase=Phase.UNKNOWN),
                             post("victory_banner", markers=("victory_header", "victory_banner"), card=CARD,
                                  phase=Phase.UNKNOWN),
                             post("final_summary", markers=("victory_header", "summary"), card=CARD)):
            with self.subTest(screen=screen_frame.p.screen):
                f = run([RES(), RES(), screen_frame, screen_frame, screen_frame, SUMM, SUMM, SUMM, MATCH_FOUND])
                self.assertIsNone(t_of(f, intent="chrono", status="available"))

    def test_results_without_the_victory_header_marker_are_not_eligible(self):
        no_header = post("results", markers=("acquired",), card=CARD)
        f = run([RES(), RES(), no_header, no_header, no_header, SUMM, SUMM, SUMM, MATCH_FOUND])
        self.assertIsNone(t_of(f, intent="chrono", status="available"))

    def test_progression_and_results_both_feed_the_latch(self):
        f = run([RES(), PROG(CARD), RES(CARD), RES(), SUMM, SUMM, SUMM, MATCH_FOUND])
        self.assertIsNotNone(t_of(f, intent="chrono", status="available"))


class LeavingTheScreenTests(unittest.TestCase):
    def test_replay_without_a_latch_leaves_the_card_behind_and_only_the_summary_row_says_so(self):
        f = run([RES(), PROG(), RES(), SUMM, SUMM, SUMM, MATCH_FOUND])
        self.assertEqual(f.count("attempt", "replay"), 1)
        self.assertEqual([r["status"] for r in f.events if r["intent"] == "chrono"], ["match_summary"])

    def test_space_is_bounded_and_spaced(self):
        f = run([RES()] * 40 + [SUMM, SUMM, SUMM])
        spaces = space_times(f)
        self.assertLessEqual(len(spaces), 5)
        self.assertTrue(all(b - a >= 3.0 for a, b in zip(spaces, spaces[1:])))
        self.assertIn("bounded SPACE advancement limit", f.termination())

    def test_space_needs_the_template_and_two_consecutive_eligible_samples(self):
        f = run([RES(skip=False), RES(skip=False), RES(skip=False), SUMM, SUMM, SUMM, MATCH_FOUND])
        self.assertEqual(space_times(f), [])
        f = run([RES(), SUMM, SUMM, SUMM, MATCH_FOUND])
        self.assertEqual(space_times(f), [])

    def test_the_latch_is_fed_before_space_in_the_same_tick(self):
        """Two positives at the same samples that satisfy SPACE: the latch is already set when SPACE is pressed."""
        f = run([RES(CARD), RES(CARD), RES(), RES(), SUMM, SUMM, SUMM, MATCH_FOUND])
        self.assertLessEqual(t_of(f, intent="chrono", status="available"), space_times(f)[0])


if __name__ == "__main__":
    unittest.main()
