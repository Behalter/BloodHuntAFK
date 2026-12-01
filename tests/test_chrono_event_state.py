"""Optional Chrono event-state model (offline design): active, inactive, unknown. Pure; not wired into the runtime.

Principles under test: unknown is not inactive; a missing icon is not evidence; fast to active, slow to inactive; a
latched reward always keeps collection priority; the existing Chrono boolean setting is not touched.
"""
import re
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as NS

from scripts import chrono_event_state as ces
from scripts import startup_adoption as ad
from scripts import startup_classifier as sc
from scripts.chrono_event_state import ACTIVE, INACTIVE, UNKNOWN, EventModel, Schedule

try:
    from tests import chrono_event_sim as sim
    from tests.test_startup_adoption import Driver
except ImportError:
    import chrono_event_sim as sim
    from test_startup_adoption import Driver

ROOT = Path(__file__).resolve().parent.parent
MON = datetime(2026, 12, 7, 12, 0)          # Monday noon: outside the Friday-to-Sunday window
SAT = datetime(2026, 12, 12, 12, 0)         # Saturday noon: inside it
SCHEDULE = Schedule()


def minutes(n):
    return timedelta(minutes=n)


def absences(model, start, count=6, step=3):
    for i in range(count):
        model.observe(start + minutes(i * step), ces.ICON_ABSENT)
    return start + minutes((count - 1) * step)


class ModeTests(unittest.TestCase):
    def test_mode_on_never_concludes_inactive(self):
        m = EventModel("on", SCHEDULE)
        self.assertEqual(m.state(MON).state, UNKNOWN)
        absences(m, MON, 40, 2)
        self.assertEqual(m.state(MON + minutes(80)).state, UNKNOWN)

    def test_mode_off_is_the_users_declaration(self):
        m = EventModel("off")
        self.assertEqual(m.state(MON).state, INACTIVE)
        m.observe(MON, ces.REWARD_CARD)
        self.assertEqual(m.state(MON).state, INACTIVE)               # declared; a latched reward is handled by `collecting`

    def test_unknown_modes_and_evidence_are_rejected(self):
        with self.assertRaises(ValueError):
            EventModel("sometimes")
        with self.assertRaises(ValueError):
            EventModel("auto").observe(MON, "a_guess")

    def test_the_default_is_the_current_behavior(self):
        self.assertEqual(EventModel().mode, "on")
        self.assertEqual(ces.MODES, ("on", "off", "auto"))


class StrongEvidenceTests(unittest.TestCase):
    def test_each_strong_sign_makes_the_event_active_at_once(self):
        for kind in ces.STRONG_ACTIVE:
            m = EventModel("auto", SCHEDULE)
            m.observe(MON, kind)
            with self.subTest(kind):
                self.assertEqual(m.state(MON).state, ACTIVE)

    def test_the_icon_absence_is_not_a_strong_sign(self):
        self.assertNotIn(ces.ICON_ABSENT, ces.STRONG_ACTIVE)

    def test_active_lasts_exactly_the_ttl_then_becomes_unknown_never_inactive(self):
        m = EventModel("auto", SCHEDULE)
        m.observe(MON, ces.REWARD_CARD)
        self.assertEqual(m.state(MON + ces.ACTIVE_TTL).state, ACTIVE)
        after = m.state(MON + ces.ACTIVE_TTL + timedelta(seconds=1))
        self.assertEqual(after.state, UNKNOWN)

    def test_absence_seen_before_a_sign_cannot_be_reused_once_the_ttl_has_run_out(self):
        m = EventModel("auto", SCHEDULE)
        absences(m, MON)
        sign = MON + minutes(30)
        m.observe(sign, ces.REWARD_CARD)
        after = sign + ces.ACTIVE_TTL + minutes(1)
        m.observe(after, ces.ICON_ABSENT)                    # one fresh absence: not enough on its own
        self.assertEqual(m.state(after).state, UNKNOWN)

    def test_a_new_sign_refreshes_the_ttl(self):
        m = EventModel("auto", SCHEDULE)
        m.observe(MON, ces.ICON_PRESENT)
        m.observe(MON + timedelta(hours=2), ces.REWARD_CARD)
        self.assertEqual(m.state(MON + timedelta(hours=4, minutes=30)).state, ACTIVE)

    def test_a_sign_wipes_all_absence_evidence(self):
        m = EventModel("auto", SCHEDULE)
        last = absences(m, MON)
        self.assertEqual(m.state(last).state, INACTIVE)
        m.observe(last, ces.EVENT_PAGE)
        self.assertEqual(m.state(last).state, ACTIVE)
        later = last + ces.ACTIVE_TTL + minutes(1)
        self.assertEqual(m.state(later).state, UNKNOWN)               # the old absence does not come back


class AutoInactiveTests(unittest.TestCase):
    def test_without_a_schedule_auto_can_never_conclude_inactive(self):
        m = EventModel("auto")
        last = absences(m, MON, 30, 2)
        self.assertEqual(m.state(last).state, UNKNOWN)

    def test_inside_the_schedule_window_absence_never_concludes_inactive(self):
        m = EventModel("auto", SCHEDULE)
        last = absences(m, SAT, 30, 2)
        self.assertEqual(m.state(last).state, UNKNOWN)

    def test_the_schedule_margin_still_counts_as_the_window(self):
        thursday_evening = datetime(2026, 12, 10, 20, 0)               # 6 h margin before Friday
        m = EventModel("auto", SCHEDULE)
        last = absences(m, thursday_evening, 8, 2)
        self.assertEqual(m.state(last).state, UNKNOWN)

    def test_outside_the_window_with_corroborated_absence_is_inactive(self):
        m = EventModel("auto", SCHEDULE)
        last = absences(m, MON)
        report = m.state(last)
        self.assertEqual(report.state, INACTIVE)
        self.assertIn("outside the schedule", report.reason)

    def test_each_condition_is_necessary(self):
        # too few observations
        m = EventModel("auto", SCHEDULE)
        last = absences(m, MON, 4, 4)
        self.assertEqual(m.state(last).state, UNKNOWN)
        # enough observations but too short a span
        m = EventModel("auto", SCHEDULE)
        last = absences(m, MON, 6, 1)
        self.assertEqual(m.state(last).state, UNKNOWN)
        # enough and long enough, but stale
        m = EventModel("auto", SCHEDULE)
        last = absences(m, MON)
        self.assertEqual(m.state(last + ces.ABSENCE_FRESH).state, INACTIVE)
        self.assertEqual(m.state(last + ces.ABSENCE_FRESH + minutes(1)).state, UNKNOWN)

    def test_a_single_fade_in_absence_is_nothing(self):
        m = EventModel("auto", SCHEDULE)
        m.observe(MON, ces.ICON_ABSENT)
        self.assertEqual(m.state(MON).state, UNKNOWN)

    def test_observations_closer_than_the_gap_count_once(self):
        m = EventModel("auto", SCHEDULE)
        for i in range(50):
            m.observe(MON + timedelta(seconds=i), ces.ICON_ABSENT)
        self.assertLess(len(m.absence), ces.ABSENCE_COUNT)
        self.assertEqual(m.state(MON + minutes(1)).state, UNKNOWN)

    def test_an_icon_seen_between_absences_restarts_the_count(self):
        m = EventModel("auto", SCHEDULE)
        absences(m, MON, 4, 3)
        m.observe(MON + minutes(13), ces.ICON_PRESENT)
        last = absences(m, MON + minutes(14), 3, 3)
        self.assertEqual(m.state(last + ces.ACTIVE_TTL + minutes(1)).state, UNKNOWN)

    def test_a_recent_sign_beats_the_schedule_and_the_absence(self):
        m = EventModel("auto", SCHEDULE)
        last = absences(m, MON)
        m.observe(last, ces.LATCHED)
        self.assertEqual(m.state(last).state, ACTIVE)


class CollectingTests(unittest.TestCase):
    def test_the_machine_rule(self):
        for state in (ACTIVE, INACTIVE, UNKNOWN):
            for enabled in (False, True):
                for latch in (False, True):
                    expected = enabled and (latch or state != INACTIVE)
                    with self.subTest((state, enabled, latch)):
                        self.assertEqual(EventModel.collecting(state, enabled, latch), expected)

    def test_a_latched_reward_is_always_collected_even_when_inactive(self):
        self.assertTrue(EventModel.collecting(INACTIVE, True, True))

    def test_the_rule_matches_the_adoption_machine(self):
        for state in (ACTIVE, INACTIVE, UNKNOWN):
            for latch in (False, True):
                machine = ad.AdoptionMachine._collecting(ad.Inputs(None, chrono_enabled=True, chrono_event=state,
                                                                  latch_available=latch))
                self.assertEqual(machine, EventModel.collecting(state, True, latch), (state, latch))


class PersistenceTests(unittest.TestCase):
    def inactive_model(self):
        m = EventModel("auto", SCHEDULE)
        return m, absences(m, MON)

    def test_only_a_corroborated_inactive_is_exported(self):
        m = EventModel("auto", SCHEDULE)
        self.assertIsNone(m.export(MON))
        m.observe(MON, ces.REWARD_CARD)
        self.assertIsNone(m.export(MON))
        for mode in ("on", "off"):
            self.assertIsNone(EventModel(mode, SCHEDULE).export(MON))
        m, last = self.inactive_model()
        self.assertIn("inactive_until", m.export(last))

    def test_a_restored_inactive_is_valid_until_the_expiry(self):
        m, last = self.inactive_model()
        blob = m.export(last, timedelta(hours=12))
        n = EventModel("auto", SCHEDULE)
        self.assertTrue(n.restore(blob, last + minutes(30)))
        self.assertEqual(n.state(last + minutes(30)).state, INACTIVE)
        self.assertEqual(n.state(last + timedelta(hours=11)).state, INACTIVE)
        self.assertEqual(n.state(last + timedelta(hours=12)).state, UNKNOWN)

    def test_it_expires_at_the_next_schedule_window_whatever_persist_for_says(self):
        thursday_morning = datetime(2026, 12, 10, 9, 0)                # the window starts at 18:00 with its margin
        m = EventModel("auto", SCHEDULE)
        last = absences(m, thursday_morning)
        blob = m.export(last, timedelta(days=3))
        self.assertEqual(datetime.fromisoformat(blob["inactive_until"]), datetime(2026, 12, 10, 18, 0))

    def test_an_expired_blob_is_refused_and_leaves_nothing_behind(self):
        m, last = self.inactive_model()
        blob = m.export(last, timedelta(hours=1))
        n = EventModel("auto", SCHEDULE)
        self.assertFalse(n.restore(blob, last + timedelta(hours=1)))
        self.assertFalse(n.restore(blob, last + timedelta(hours=5)))
        self.assertIsNone(n.persisted_until)

    def test_a_blob_made_under_a_different_schedule_is_refused_inside_the_current_window(self):
        forged = {"inactive_until": (SAT + timedelta(days=1)).isoformat()}      # far in the future, but SAT is inside the window
        n = EventModel("auto", SCHEDULE)
        self.assertFalse(n.restore(forged, SAT))
        self.assertIsNone(n.persisted_until)
        self.assertTrue(EventModel("auto", Schedule(days=(0,))).restore(forged, SAT - timedelta(days=5)) is False)

    def test_it_is_refused_inside_the_schedule_in_other_modes_and_without_a_schedule(self):
        m, last = self.inactive_model()
        blob = m.export(last)
        self.assertFalse(EventModel("auto", SCHEDULE).restore(blob, SAT))
        self.assertFalse(EventModel("on", SCHEDULE).restore(blob, last))
        self.assertFalse(EventModel("off", SCHEDULE).restore(blob, last))
        self.assertFalse(EventModel("auto").restore(blob, last))

    def test_garbage_and_missing_data_are_refused(self):
        n = EventModel("auto", SCHEDULE)
        for bad in (None, {}, {"inactive_until": "not a date"}, {"inactive_until": 5}, {"other": 1}):
            self.assertFalse(n.restore(bad, MON), bad)
        self.assertEqual(n.state(MON).state, UNKNOWN)

    def test_any_strong_sign_cancels_a_restored_inactive(self):
        m, last = self.inactive_model()
        n = EventModel("auto", SCHEDULE)
        n.restore(m.export(last), last + minutes(30))
        n.observe(last + minutes(31), ces.ICON_PRESENT)
        self.assertEqual(n.state(last + minutes(31)).state, ACTIVE)
        self.assertIsNone(n.persisted_until)
        self.assertEqual(n.state(last + ces.ACTIVE_TTL + minutes(40)).state, UNKNOWN)


class EvidenceMappingTests(unittest.TestCase):
    def test_lobby_observations(self):
        self.assertIsNone(ces.evidence_from_lobby(NS(lobby=False, event_icon=True)))
        self.assertEqual(ces.evidence_from_lobby(NS(lobby=True, event_icon=True)), ces.ICON_PRESENT)
        self.assertEqual(ces.evidence_from_lobby(NS(lobby=True, event_icon=False)), ces.ICON_ABSENT)
        self.assertIsNone(ces.evidence_from_lobby(NS()))

    def test_chrono_observations(self):
        self.assertEqual(ces.evidence_from_chrono(NS(event="claim_candidate", reward_popup=False, card="absent")), ces.EVENT_PAGE)
        self.assertEqual(ces.evidence_from_chrono(NS(event="absent", reward_popup=True, card="absent")), ces.EVENT_PAGE)
        self.assertEqual(ces.evidence_from_chrono(NS(event="absent", reward_popup=False, card="available")), ces.REWARD_CARD)
        self.assertEqual(ces.evidence_from_chrono(NS(event="absent", reward_popup=False, card="not_confirmed")), ces.REWARD_CARD)
        self.assertIsNone(ces.evidence_from_chrono(NS(event="absent", reward_popup=False, card="absent")))

    def test_an_absent_icon_maps_only_to_the_weak_kind(self):
        self.assertNotIn(ces.evidence_from_lobby(NS(lobby=True, event_icon=False)), ces.STRONG_ACTIVE)


class MachineIntegrationTests(unittest.TestCase):
    def decision(self, state, latch=False):
        drv = Driver(chrono_enabled=True, chrono_event=state, defeat_handling_available=True)
        return drv.run(sc.FINAL_SUMMARY, 4, latch_available=latch, victory_verified=True, replay_button_active=True)

    def test_an_inactive_event_lets_an_ordinary_startup_replay_proceed(self):
        m = EventModel("auto", SCHEDULE)
        last = absences(m, MON)
        d = self.decision(m.state(last).state)
        self.assertEqual((d.mode, d.future), (ad.ADOPT_CLOSEOUT, ("guarded_replay",)))

    def test_unknown_and_active_hold_for_the_operator(self):
        for state in (UNKNOWN, ACTIVE):
            self.assertEqual(self.decision(state).mode, ad.HOLD_OPERATOR, state)

    def test_a_latched_reward_is_collected_even_when_the_model_says_inactive(self):
        d = self.decision(INACTIVE, latch=True)
        self.assertEqual(d.future, ("chrono_flow",))


class SimulationTests(unittest.TestCase):
    """Two simulated weeks (tests/chrono_event_sim.py). `missed` is the number that must stay zero."""

    def metrics(self, unannounced=False):
        return dict(sim.table(unannounced))

    def test_with_a_correct_schedule_no_policy_except_a_manual_off_misses_a_reward(self):
        m = self.metrics()
        for name in ("on", "auto_no_schedule", "auto_schedule", "auto_schedule_persist_12h", "auto_schedule_persist_24h"):
            self.assertEqual(m[name]["missed"], 0, name)
        self.assertEqual(m["off"]["missed"], m["off"]["live_decisions"])           # declaring off by hand misses every live one

    def test_auto_reduces_unnecessary_holds_and_persistence_reduces_them_further(self):
        m = self.metrics()
        self.assertEqual(m["on"]["holds"], m["on"]["idle_decisions"])               # on holds every idle decision
        self.assertEqual(m["auto_no_schedule"]["holds"], m["on"]["holds"])
        self.assertLess(m["auto_schedule"]["holds"], m["on"]["holds"])
        self.assertLess(m["auto_schedule_persist_24h"]["holds"], m["auto_schedule"]["holds"])
        self.assertEqual(m["auto_schedule_persist_12h"]["holds"], m["auto_schedule"]["holds"])   # sessions are 14 h apart

    def test_even_a_wrong_schedule_costs_nothing_without_persistence(self):
        m = self.metrics(unannounced=True)
        for name in ("on", "auto_no_schedule", "auto_schedule", "auto_schedule_persist_12h"):
            self.assertEqual(m[name]["missed"], 0, name)

    def test_persistence_is_the_one_place_a_wrong_schedule_can_cost_a_reward(self):
        m = self.metrics(unannounced=True)
        self.assertGreaterEqual(m["auto_schedule_persist_24h"]["missed"], 1)

    def test_the_simulation_is_deterministic(self):
        self.assertEqual(sim.table(), sim.table())


class PurityTests(unittest.TestCase):
    def test_the_module_is_pure_and_not_wired(self):
        src = (ROOT / "scripts" / "chrono_event_state.py").read_text(encoding="utf-8")
        imports = sorted(set(re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M)))
        self.assertEqual(imports, ["dataclasses", "datetime"])
        code = src.split('"""', 2)[2]
        for banned in ("WAVE_CHRONO", "settings", "winapi", "inputs", "time.time", "datetime.now", "utcnow", "random"):
            self.assertNotIn(banned, code, banned)

    def test_nothing_in_the_runtime_imports_it_and_no_setting_exists_yet(self):
        for path in list((ROOT / "bloodhunt").glob("*.py")) + [ROOT / "BloodHuntAFK.py"]:
            self.assertNotIn("chrono_event_state", path.read_text(encoding="utf-8"), path.name)
        import bloodhunt.settings as settings
        self.assertFalse([n for n in dir(settings) if "CHRONO_EVENT" in n.upper()])
        self.assertIs(settings.WAVE_CHRONO, False)                                 # the existing boolean is untouched

    def test_the_model_is_deterministic(self):
        def play():
            m = EventModel("auto", SCHEDULE)
            states = []
            for i in range(12):
                m.observe(MON + minutes(i * 3), ces.ICON_ABSENT)
                states.append(m.state(MON + minutes(i * 3)))
            return states
        self.assertEqual(play(), play())


if __name__ == "__main__":
    unittest.main()
