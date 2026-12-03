"""Feature #6 observation-only milestone through the real wave runtime loop (synthetic frames, fake devices).

With WAVE_ARCANA_OBSERVE off the runtime must be exactly as before; with it on the observer must change no decision, press nothing
and click nothing, and a failure inside it must not disturb the run.
"""
import unittest

from bloodhunt.wave_state import Phase, Rune

from tests.test_stun_runtime_integration import ARM, ACTIVE, CLEAR, END, RuntimeFixture, combat, frame


def shop(strip=0., bal=None):
    f = frame(Phase.COMBAT, Rune.UNKNOWN, CLEAR, screen="blessing_shop", markers=("shop",))
    f.strip, f.bal = strip, bal
    return f


ONE = {"1": .98, "2": .2, "4": .1}
# a match with two shop visits: the second shows a big picture change (a selection animation) before it closes
FLOW = (ARM + [ACTIVE] * 2 + [shop(5., ONE)] * 4 + [shop(70., ONE)] * 2 + [ACTIVE] * 3
        + [shop(5., ONE)] * 4 + [ACTIVE] * 3 + [END] * 2)


SUMMARY = frame(Phase.POST_MATCH, screen="final_summary", markers=("victory_header", "summary"))
FOUND = frame(Phase.UNKNOWN, screen="match_found")
# a match, its summary, then the next match loading while the owner opens the shop (before the runtime counts the new match)
BOUNDARY_FLOW = (ARM + [ACTIVE] * 2 + [shop(5., ONE)] * 3 + [ACTIVE] * 2 + [END] + [SUMMARY] * 3 + [FOUND] * 3
                 + [shop(5., ONE)] * 3 + [FOUND] * 2)


def run(flow, **kw):
    return RuntimeFixture(flow, trace=False, **kw).run()


def comparable(f):
    return ([(r["seconds"], r["match"], r["intent"], r["status"], r["details"]) for r in f.events],
            [tuple(sorted(r.items())) for r in f.samples], f.presses, f.clicks)


class ArcanaRuntimeTests(unittest.TestCase):
    def test_off_by_default_writes_nothing_and_says_nothing(self):
        f = run(FLOW)
        self.assertIsNone(f.arcana_rows)
        self.assertFalse([line for line in f.app_logs if "Arcana" in line or "arcana" in line])

    def test_explicitly_off_is_the_same_as_unset(self):
        self.assertEqual(comparable(run(FLOW, arcana=False)), comparable(run(FLOW)))

    def test_on_changes_no_decision_and_sends_no_input(self):
        off, on = run(FLOW, arcana=False), run(FLOW, arcana=True)
        self.assertEqual(comparable(on), comparable(off))
        self.assertTrue(on.arcana_rows)

    def test_on_writes_the_visits_and_a_summary_and_announces_itself(self):
        f = run(FLOW, arcana=True)
        opens = [r for r in f.arcana_rows if r["event"] == "visit_open"]
        closes = [r for r in f.arcana_rows if r["event"] == "visit_close"]
        self.assertEqual(len(opens), 2)
        self.assertEqual(len(closes), 2)
        self.assertIn("picture_changed=1", closes[0]["detail"])
        self.assertIn("picture_changed=0", closes[1]["detail"])
        summary = [r for r in f.arcana_rows if r["event"] == "session_summary"]
        self.assertEqual(len(summary), 1)
        self.assertIn("visits=2;per_match=1:2", summary[0]["detail"])
        self.assertTrue([line for line in f.app_logs if "Arcana observation is ON" in line and "no purchases" in line])
        self.assertTrue([line for line in f.app_logs if "No reference digits found" in line])   # none in the synthetic install

    def test_a_visit_still_open_when_the_session_ends_is_closed_and_summarised(self):
        f = run(ARM + [ACTIVE] * 2 + [shop(5., ONE)] * 5, arcana=True)
        closes = [r for r in f.arcana_rows if r["event"] == "visit_close"]
        self.assertEqual(len(closes), 1)
        self.assertIn("session_end", closes[0]["detail"])
        self.assertEqual(sum(r["event"] == "session_summary" for r in f.arcana_rows), 1)

    def test_a_failing_observer_cannot_disturb_the_run(self):
        off = run(FLOW, arcana=False)
        broken = run(FLOW, arcana=True, arcana_reader=lambda image, digits: 1 / 0)
        self.assertEqual(comparable(broken), comparable(off))
        self.assertEqual([line for line in broken.app_logs if "arcana observer disabled" in line],
                         ["arcana observer disabled: ZeroDivisionError"])

    def test_a_visit_made_while_the_next_match_loads_is_filed_under_the_next_match_and_not_verified(self):
        off, on = run(BOUNDARY_FLOW, arcana=False, replay=True), run(BOUNDARY_FLOW, arcana=True, replay=True)
        self.assertEqual(comparable(on), comparable(off))                  # the runtime's own counter and decisions are untouched
        opens = [(r["match"], r["visit_in_match"], r["runtime_match"], r["attribution"])
                 for r in on.arcana_rows if r["event"] == "visit_open"]
        self.assertEqual(opens, [("1", "1", "1", "session_start"), ("2", "1", "1", "screen_only")])
        change = [r for r in on.arcana_rows if r["event"] == "match_change"]
        self.assertEqual(len(change), 1)
        self.assertIn("source=screen:match_found", change[0]["detail"])

    def test_a_pause_inside_a_visit_closes_it_and_the_run_carries_on(self):
        index = len(ARM) + 2 + 2
        f = run(FLOW, arcana=True, pause_after=index)
        off = run(FLOW, arcana=False, pause_after=index)
        self.assertEqual(comparable(f), comparable(off))
        self.assertTrue(any("paused" in r["detail"] for r in f.arcana_rows if r["event"] == "visit_close"))

    def test_the_observer_file_is_closed_when_the_session_ends(self):
        import scripts.arcana_observer as module              # imported first so the runtime reuses this module object
        from unittest.mock import patch
        with patch.object(module.ArcanaObserver, "close", autospec=True, side_effect=module.ArcanaObserver.close) as closing:
            run(FLOW, arcana=True)
        self.assertGreaterEqual(closing.call_count, 1)

    def test_the_observer_is_not_imported_while_the_setting_is_off(self):
        import subprocess
        import sys
        code = ("import sys, bloodhunt.wave_runtime;"
                "sys.exit(0 if 'scripts.arcana_observer' not in sys.modules else 1)")
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True).returncode, 0)


def planned_shop(names, balance=1):
    f = shop(5., ONE)
    f.badge, f.balance = False, balance
    f.cards = tuple((n, .95, .4) for n in names)
    return f


def closed_with_badge():
    f = frame(Phase.COMBAT, Rune.UNKNOWN, CLEAR)
    f.badge = True
    return f


PLAN_FLOW = (ARM + [ACTIVE] * 2 + [closed_with_badge()] * 3 + [planned_shop(("iron_body", "first_blood", "ironclad"))] * 5
             + [ACTIVE] * 3 + [END] * 2)


class ArcanaPlannerRuntimeTests(unittest.TestCase):
    def test_off_by_default_writes_nothing(self):
        f = run(PLAN_FLOW, arcana=True)
        self.assertIsNone(f.plan_rows)

    def test_plan_without_the_observer_is_off_and_says_so(self):
        f = run(PLAN_FLOW, arcana=False, arcana_plan=True)
        self.assertIsNone(f.plan_rows)
        self.assertTrue([line for line in f.app_logs if "WAVE_ARCANA_PLAN needs WAVE_ARCANA_OBSERVE" in line])

    def test_plan_changes_no_decision_and_sends_no_input(self):
        off, on = run(PLAN_FLOW, arcana=True), run(PLAN_FLOW, arcana=True, arcana_plan=True)
        self.assertEqual(comparable(on), comparable(off))

    def test_the_plan_names_the_best_ranked_offer_next_to_the_owners_visit(self):
        f = run(PLAN_FLOW, arcana=True, arcana_plan=True)
        plans = [r for r in f.plan_rows if r["event"] == "plan"]
        self.assertEqual([(r["slot"], r["card"]) for r in plans], [("1", "first_blood")])
        self.assertEqual(plans[0]["match"], "1")
        self.assertEqual(plans[0]["attribution"], "session_start")
        self.assertTrue([r for r in f.plan_rows if r["event"] == "would_open"])
        self.assertEqual([r for r in f.plan_rows if r["event"] == "session_summary"][0]["detail"].split(";")[0], "would_click=1")
        self.assertTrue([line for line in f.app_logs if "Arcana planning is ON" in line and "no purchases" in line])

    def test_a_failing_planner_cannot_disturb_the_run(self):
        off = run(PLAN_FLOW, arcana=True)
        from unittest.mock import patch
        import scripts.arcana_planner as planner
        with patch.object(planner.ArcanaPlanner, "_feed", side_effect=ZeroDivisionError):
            broken = run(PLAN_FLOW, arcana=True, arcana_plan=True)
        self.assertEqual(comparable(broken), comparable(off))
        self.assertEqual([line for line in broken.app_logs if "arcana planner disabled" in line], ["arcana planner disabled: ZeroDivisionError"])


if __name__ == "__main__":
    unittest.main()
