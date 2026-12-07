"""A13 configuration tools, session records and install identity. Offline, temporary files only; no game, no input.

Pins: imports are parsed as data and never run; a plan is previewed before anything is written; the whole proposed
file is validated first; a failed backup cancels the replacement; 20 backups are kept and only our own files are
pruned; restore uses the installed candidate's built-in copy; session and manifest readers tolerate missing,
incomplete and older records without inventing status.
"""
import csv
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from bloodhunt import config_tools as ct
from bloodhunt import install_info, session_info, settings_file
from bloodhunt import settings as cfg

SHIPPED = Path(cfg.__file__).read_bytes()


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)
        self.path = self.root / "settings.py"
        self.path.write_bytes(SHIPPED)

    def edited(self, **values):
        """A copy of the saved file with some values changed (by the same writer the window uses)."""
        other = self.root / "other.py"
        other.write_bytes(SHIPPED)
        settings_file.save(values, other)
        return other


class DifferenceTests(Base):
    def test_shipped_file_has_no_differences_and_no_problems(self):
        values = ct.flatten(settings_file.read(self.path)[1])
        self.assertEqual(ct.differing(values, values), set())
        self.assertEqual(ct.problems_for(ct.shipped_values()), {})

    def test_a_changed_value_is_flagged_and_bool_is_not_confused_with_int(self):
        shipped = {"A": 1, "B": True, "C": 2.5}
        self.assertEqual(ct.differing({"A": True, "B": 1, "C": 2.5, "D": 9}, shipped), {"A", "B"})


class RuleTests(unittest.TestCase):
    def test_advisories_name_what_an_experiment_needs_and_say_nothing_when_met(self):
        on = {"WAVE_ARCANA_PLAN": True, "WAVE_AWARE": True, "WAVE_ARCANA_OBSERVE": False}
        self.assertEqual(ct.advisories(on), [("WAVE_ARCANA_PLAN", "WAVE_ARCANA_OBSERVE")])
        self.assertEqual(ct.advisories({**on, "WAVE_ARCANA_OBSERVE": True}), [])
        self.assertEqual(ct.advisories({"WAVE_ARCANA_PLAN": False}), [])

    def test_cross_checks_match_the_window(self):
        labels = {"PAUSE_KEY": "Pause / resume"}
        bad = ct.problems_for({"PAUSE_KEY": 0x77, "QUIT_KEY": 0x77, "UNDO_KEY": 0x31, "F_DURATION": 0, "F_COOLDOWN": 0}, labels)
        self.assertEqual(bad["QUIT_KEY"], "already used for pause / resume")
        self.assertEqual(bad["UNDO_KEY"], "the bot presses this key itself")
        self.assertEqual(bad["F_COOLDOWN"], "lasts + cooldown must be more than 0")
        self.assertIn("WAVE_AUTHORIZED_TEST", ct.problems_for({"WAVE_AWARE": True, "WAVE_AUTHORIZED_TEST": False}))
        self.assertEqual(ct.problems_for({"SMELT_RATING": 5.5})["SMELT_RATING"], "a whole number")


class ImportTests(Base):
    def test_a_file_is_parsed_not_executed(self):
        marker = self.root / "ran.txt"
        evil = self.root / "evil.py"
        evil.write_bytes(SHIPPED + f"\nopen({str(marker)!r}, 'w').write('x')\n".encode())
        plan = ct.plan_import(evil, self.path)
        self.assertFalse(plan.ok)
        self.assertFalse(marker.exists())
        self.assertTrue(any("only NAME = value" in e for e in plan.errors))

    def test_preview_lists_changes_without_writing(self):
        other = self.edited(F_COOLDOWN=cfg.F_COOLDOWN + 3, WAVE_HEAL=not cfg.WAVE_HEAL)
        before = self.path.read_bytes()
        plan = ct.plan_import(other, self.path)
        self.assertTrue(plan.ok)
        self.assertEqual(set(plan.changes), {"F_COOLDOWN", "WAVE_HEAL"})
        self.assertEqual(plan.changes["F_COOLDOWN"], (cfg.F_COOLDOWN, cfg.F_COOLDOWN + 3))
        self.assertEqual(self.path.read_bytes(), before)

    def test_wrong_kind_is_rejected_naming_the_line(self):
        bad = self.root / "bad.py"
        bad.write_bytes(SHIPPED.replace(b"F_COOLDOWN         = 9 ", b"F_COOLDOWN         = 'soon' ", 1))
        plan = ct.plan_import(bad, self.path)
        self.assertFalse(plan.ok)
        self.assertRegex(plan.errors[0], r"line \d+")

    def test_unknown_names_are_listed_and_ignored(self):
        other = self.root / "extra.py"
        other.write_bytes(SHIPPED + b"\nNOT_A_SETTING_AT_ALL = 3\n")
        plan = ct.plan_import(other, self.path)
        self.assertTrue(plan.ok)
        self.assertEqual(plan.unknown, ["NOT_A_SETTING_AT_ALL"])
        self.assertEqual(plan.changes, {})

    def test_a_proposed_configuration_that_fails_the_cross_checks_is_refused(self):
        other = self.edited(HEAL_KEY=cfg.ABILITY_KEY)
        plan = ct.plan_import(other, self.path)
        self.assertFalse(plan.ok)
        self.assertTrue(any("HEAL_KEY" in e for e in plan.errors))
        with self.assertRaises(settings_file.SettingsError):
            ct.apply_changes(plan, "import", self.path)
        self.assertEqual(self.path.read_bytes(), SHIPPED)
        self.assertEqual(ct.list_backups(self.path), [])

    def test_apply_backs_up_first_then_writes_only_the_changes(self):
        other = self.edited(F_COOLDOWN=cfg.F_COOLDOWN + 3)
        plan = ct.plan_import(other, self.path)
        backup = ct.apply_changes(plan, "import", self.path)
        self.assertEqual(backup.read_bytes(), SHIPPED)
        now = ct.flatten(settings_file.read(self.path)[1])
        self.assertEqual(now["F_COOLDOWN"], cfg.F_COOLDOWN + 3)
        self.assertEqual(sum(1 for _ in ct.differing(now, ct.shipped_values())), 1)

    def test_a_failed_backup_cancels_the_replacement(self):
        other = self.edited(F_COOLDOWN=cfg.F_COOLDOWN + 3)
        plan = ct.plan_import(other, self.path)
        with patch.object(ct, "make_backup", side_effect=ct.BackupError("disk full")):
            with self.assertRaises(ct.BackupError):
                ct.apply_changes(plan, "import", self.path)
        self.assertEqual(self.path.read_bytes(), SHIPPED)

    def test_bom_and_crlf_survive_an_import(self):
        crlf = b"\xef\xbb\xbf" + SHIPPED.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        self.path.write_bytes(crlf)
        plan = ct.plan_import(self.edited(F_COOLDOWN=cfg.F_COOLDOWN + 1), self.path)
        ct.apply_changes(plan, "import", self.path)
        data = self.path.read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))


class BackupTests(Base):
    def test_names_and_retention_keep_only_the_newest_twenty(self):
        for i in range(25):
            ct.make_backup("save", self.path, now=datetime(2026, 12, 7, 10, 0, i))
        files = ct.list_backups(self.path)
        self.assertEqual(len(files), 20)
        self.assertEqual(files[0].name, "settings_20261207_100024_save.py")
        self.assertEqual(files[-1].name, "settings_20261207_100005_save.py")

    def test_pruning_never_touches_other_files(self):
        folder = ct.backup_dir(self.path)
        folder.mkdir()
        mine = folder / "notes.txt"
        mine.write_text("keep me")
        lookalike = folder / "settings_hand_made.py"
        lookalike.write_text("keep me too")
        for i in range(23):
            ct.make_backup("save", self.path, now=datetime(2026, 12, 7, 10, 0, i))
        self.assertTrue(mine.exists() and lookalike.exists())

    def test_two_backups_in_one_second_do_not_overwrite(self):
        stamp = datetime(2026, 12, 7, 10, 0, 0)
        a, b = (ct.make_backup("save", self.path, now=stamp) for _ in range(2))
        self.assertNotEqual(a, b)
        self.assertEqual(len(ct.list_backups(self.path)), 2)

    def test_unwritable_backup_folder_raises_backup_error_and_leaves_no_temp_files(self):
        (self.root / ct.BACKUP_DIR).write_text("a file where the folder should be")
        with self.assertRaises(ct.BackupError):
            ct.make_backup("save", self.path)
        self.assertEqual([p.name for p in self.root.iterdir() if p.suffix == ".tmp"], [])


class RestoreExportTests(Base):
    def setUp(self):
        super().setUp()
        self.built_in = self.root / "built_in.py"
        self.built_in.write_bytes(SHIPPED)
        patcher = patch.object(settings_file, "BUILT_IN", self.built_in)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_restore_puts_the_built_in_copy_back_after_a_backup(self):
        settings_file.save({"F_COOLDOWN": cfg.F_COOLDOWN + 5, "WAVE_HEAL": not cfg.WAVE_HEAL}, self.path)
        plan = ct.plan_restore_shipped(self.path)
        self.assertEqual(set(plan.changes), {"F_COOLDOWN", "WAVE_HEAL"})
        backup = ct.restore_shipped(path=self.path)
        self.assertEqual(self.path.read_bytes(), SHIPPED)
        self.assertNotEqual(backup.read_bytes(), SHIPPED)

    def test_restore_is_cancelled_if_the_backup_fails_or_the_copy_is_unreadable(self):
        settings_file.save({"F_COOLDOWN": cfg.F_COOLDOWN + 5}, self.path)
        changed = self.path.read_bytes()
        with patch.object(ct, "make_backup", side_effect=ct.BackupError("no")):
            with self.assertRaises(ct.BackupError):
                ct.restore_shipped(path=self.path)
        self.assertEqual(self.path.read_bytes(), changed)
        self.built_in.write_text("this is ( not python")
        with self.assertRaises(settings_file.SettingsError):
            ct.restore_shipped(path=self.path)
        self.assertEqual(self.path.read_bytes(), changed)
        self.assertEqual(ct.list_backups(self.path), [])

    def test_export_is_a_validated_exact_copy_and_refuses_an_unreadable_file(self):
        dest = self.root / "out.py"
        ct.export_to(dest, self.path)
        self.assertEqual(dest.read_bytes(), self.path.read_bytes())
        self.path.write_text("X = (")
        with self.assertRaises(settings_file.SettingsError):
            ct.export_to(self.root / "out2.py", self.path)
        self.assertFalse((self.root / "out2.py").exists())


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.debug = Path(self.dir.name)

    def session(self, name, rows=(), timing=None):
        folder = self.debug / name
        folder.mkdir()
        if rows is not None:
            with (folder / "actions.csv").open("w", newline="") as h:
                w = csv.writer(h)
                w.writerow(["seconds", "match", "intent", "status", "details"])
                w.writerows(rows)
        if timing is not None:
            (folder / "timing_record.txt").write_text(timing, encoding="utf-8")
        return folder

    def test_latest_is_chosen_by_name_and_other_folders_are_ignored(self):
        self.session("wave_session_20261206_100000_000")
        newer = self.session("wave_session_20261207_090000_000")
        (self.debug / "zzz_other").mkdir()
        self.assertEqual(session_info.find_latest(self.debug), newer)
        self.assertIsNone(session_info.find_latest(self.debug / "missing"))

    def test_a_complete_a12_session(self):
        timing = ("gap_diagnostic [s] 5.00s: measured gap 3.60s between ticks; the cause is not determined by this record\n"
                  "timing_summary [s] 90.00s: loop timing: ticks=180; intervals=170; restarts=2; mean=0.512s; "
                  "histogram <=0.55s:150 <=0.75s:15 <=1.0s:3 <=1.5s:1 <=2.0s:0 <=2.5s:0 >2.5s:1; "
                  "longest 3.61s@5s, 0.90s@40s; measured over intervals not following a clock restart; "
                  "detector_trace cap not reached; arcana_trace cap reached; recent file holds 10 rows, 4 older rows dropped after the cap\n")
        folder = self.session("wave_session_20261207_090000_000",
                              [("0.1", "1", "", "start", ""), ("89.9", "1", "", "terminated", "ABORTED: operator stop.")], timing)
        info = session_info.read(folder)
        self.assertTrue(info.ended)
        self.assertEqual(info.end_text, "ABORTED: operator stop.")
        self.assertEqual(info.timing["ticks"], 180)
        self.assertEqual(info.timing["longest"][0], (3.61, 5))
        self.assertEqual(len(info.gaps), 1)
        self.assertEqual(len(info.retention), 2)
        self.assertEqual(info.notes, [])
        text = dict(session_info.summary_lines(info))
        self.assertIn("no cause determined", text["Observation gaps"])
        self.assertEqual(info.started, "2026-12-07 09:00:00")

    def test_an_older_session_without_a_timing_record_says_so(self):
        info = session_info.read(self.session("wave_session_20261206_100000_000",
                                              [("0.1", "1", "", "start", ""), ("9.0", "1", "", "terminated", "ABORTED: Ctrl+C.")]))
        self.assertTrue(info.ended)
        self.assertEqual(info.timing, {})
        self.assertTrue(any("No timing record" in n for n in info.notes))

    def test_an_abruptly_ended_session_has_no_end_record_and_none_is_invented(self):
        info = session_info.read(self.session("wave_session_20261207_090000_000", [("0.1", "1", "", "start", "")],
                                              "gap_diagnostic [s] 5.00s: measured gap 3.00s\n"))
        self.assertFalse(info.ended)
        self.assertEqual(dict(session_info.summary_lines(info))["How it ended"], "not recorded")
        self.assertTrue(any("No end record" in n for n in info.notes))
        self.assertTrue(any("no end-of-session summary" in n for n in info.notes))
        self.assertEqual(info.timing, {})

    def test_empty_and_damaged_folders_do_not_raise(self):
        empty = session_info.read(self.session("wave_session_20261207_100000_000", rows=None))
        self.assertFalse(empty.has_actions)
        self.assertTrue(empty.notes)
        folder = self.session("wave_session_20261207_110000_000", rows=None, timing="timing_summary [s] 1s: ticks=oops")
        (folder / "actions.csv").write_bytes(b"\xff\xfe garbage \x00\n\x00")
        session_info.read(folder)
        self.assertEqual(session_info.parse_timing("loop timing: unavailable"), {})


class InstallTests(unittest.TestCase):
    MANIFEST = ("Blood Hunt AFK - A12 candidate (observation-only)\n\nSource commit  : c488b1919c5ff74ada0b718e43c8298a15e6a1c2\n"
                "Built from     : candidate/a12\nWorkflow run   : 47730494487 (attempt 1), https://github.com/x/y\n"
                "Built (UTC)    : 2026-12-07 01:42\nA11           : source 0c141c8\n")

    def test_identity_comes_from_the_manifest_and_nothing_is_hardcoded(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "A12_MANIFEST.txt").write_text(self.MANIFEST, encoding="utf-8")
            info = install_info.read(d)
            self.assertEqual((info.candidate, info.short_commit, info.branch, info.run),
                             ("A12", "c488b19", "candidate/a12", "47730494487"))
            self.assertIn("A12", info.headline())
            (Path(d) / "A12_MANIFEST.txt").unlink()
            (Path(d) / "B7_MANIFEST.txt").write_text(self.MANIFEST.replace("c488b19", "1234567"), encoding="utf-8")
            self.assertEqual(install_info.read(d).candidate, "B7")

    def test_no_manifest_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            info = install_info.read(d)
            self.assertFalse(info.found)
            self.assertIn("not identified", info.headline())

    def test_a_manifest_without_the_lines_leaves_fields_empty(self):
        info = install_info.parse_manifest("just a title\n", "A99_MANIFEST.txt")
        self.assertEqual((info.candidate, info.commit, info.branch), ("A99", "", ""))
        self.assertTrue(info.note)


if __name__ == "__main__":
    unittest.main()
