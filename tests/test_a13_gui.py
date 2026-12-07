"""A13 window tests: the five tabs, marks, backups on Save, import/restore flows, locking while the bot runs, the
Session tab with populated / incomplete / missing records, and the layout rule. The window is built hidden; the game,
the bot, message boxes, file dialogs and the shell are stubbed; the settings file is a temporary copy, so the real one
is never touched. No game, no input."""
import csv
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from bloodhunt import config_tools, gui, install_info, settings_file
from bloodhunt import settings as cfg

SHIPPED = Path(cfg.__file__).read_bytes()
D = dict(settings_file.DEFAULTS)      # the built-in values, taken before any test loads a file
MANIFEST = ("Blood Hunt AFK - TEST candidate\n\nSource commit  : abcdef0123456789abcdef0123456789abcdef01\n"
            "Built from     : candidate/test\nWorkflow run   : 123456 (attempt 1)\nBuilt (UTC)    : 2026-12-07 01:42\n")
TABS = ["Settings", "Experimental", "Advanced", "Configuration", "Session"]


def tk_available():
    try:
        root = tk.Tk()
        root.destroy()
        return True
    except tk.TclError:
        return False


class FakeDialog:
    """Stands in for PlanDialog: records what it was shown and answers as the test says."""
    answer = True
    shown = []

    def __init__(self, app, title, intro, plan, ok_text, name_of):
        self.result = FakeDialog.answer and plan.ok and bool(plan.changes)
        FakeDialog.shown.append((title, intro, plan))

    def destroy(self):
        pass


@unittest.skipUnless(tk_available(), "no display for Tk")
class WindowCase(unittest.TestCase):
    debug_sessions = ()

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root_dir = Path(self.dir.name)
        saved = {k: getattr(cfg, k) for k in dir(cfg) if k.isupper()}      # load() writes into the settings module
        self.addCleanup(lambda: [setattr(cfg, k, v) for k, v in saved.items()])
        self.path = self.root_dir / "settings.py"
        self.path.write_bytes(SHIPPED)
        self.built_in = self.root_dir / "built_in.py"
        self.built_in.write_bytes(SHIPPED)
        (self.root_dir / "A99_MANIFEST.txt").write_text(MANIFEST, encoding="utf-8")
        self.debug = self.root_dir / "debug"
        self.debug.mkdir()
        for target, value in ((settings_file, ("PATH", self.path)), (settings_file, ("BUILT_IN", self.built_in))):
            p = patch.object(target, *value)
            p.start()
            self.addCleanup(p.stop)
        for target in ("log",):
            p = patch.object(gui, target)
            p.start()
            self.addCleanup(p.stop)
        self.messages = []
        for name in ("showinfo", "showerror"):
            p = patch.object(gui.messagebox, name, side_effect=lambda *a, _n=name, **k: self.messages.append((_n, a)))
            p.start()
            self.addCleanup(p.stop)
        self.ask = {"askyesnocancel": True, "askyesno": True}
        for name in self.ask:
            p = patch.object(gui.messagebox, name, side_effect=lambda *a, _n=name, **k: self.ask[_n])
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(install_info, "read", lambda folder: install_info.parse_manifest(MANIFEST, "A99_MANIFEST.txt"))
        p.start()
        self.addCleanup(p.stop)
        out, err = sys.stdout, sys.stderr
        self.addCleanup(lambda: (setattr(sys, "stdout", out), setattr(sys, "stderr", err)))
        p = patch.object(tk.Misc, "wait_window", lambda self, window: None)     # the dialogs are fakes in these tests
        p.start()
        self.addCleanup(p.stop)
        self.tk = tk.Tk()
        self.tk.withdraw()
        self.addCleanup(self.tk.destroy)
        self.addCleanup(lambda: [self.tk.after_cancel(i) for i in self.tk.tk.splitlist(self.tk.tk.call("after", "info"))])
        with patch.object(gui, "DEBUG", self.debug):
            self.app = gui.App(self.tk)
        self.app.debug_dir = self.debug
        self.app.tabs.update_idletasks()

    def set_field(self, name, value):
        f = self.app.fields[name]
        if f.kind == "bool":
            f.var.set(value)
        else:
            f.var.set(str(value))
        self.app.on_edit()
        return f

    def backups(self):
        return config_tools.list_backups(self.path)


class TabTests(WindowCase):
    def test_five_tabs_with_the_agreed_names_in_order(self):
        names = [self.app.tabs.tab(i, "text") for i in range(self.app.tabs.index("end"))]
        self.assertEqual(names, TABS)

    def test_every_setting_still_has_exactly_one_field_and_experiments_moved(self):
        fields = self.app.fields
        for name in settings_file.read(self.path)[1]:
            if name in gui.HIDDEN:
                continue
            value = settings_file.read(self.path)[1][name].value
            if isinstance(value, dict):
                self.assertTrue(any(isinstance(t, tuple) and t[0] == name for t in fields), name)
            else:
                self.assertIn(name, fields)
        tabs = {n: f.tab for n, f in fields.items() if isinstance(n, str)}
        self.assertIs(tabs["WAVE_AWARE"], self.app.main_tab)
        for name in ("WAVE_ARCANA_BUY", "WAVE_ARCANA_OBSERVE", "WAVE_STARTUP_ADOPT", "WAVE_BOSS_PHASE",
                     "WAVE_CHRONO_LOBBY_SMELT", "WAVE_AUTHORIZED_TEST", "ARCANA_KEY"):
            self.assertIs(tabs[name], self.app.exp_tab, name)
        self.assertIs(tabs["MATCH_THRESHOLD"], self.app.adv_tab)
        self.assertEqual(sum(1 for f in fields.values()), len(set(map(id, fields.values()))))

    def test_candidate_identity_is_read_from_the_manifest(self):
        self.assertIn("A99", self.app._shown[self.app.lbl_candidate] if self.app.lbl_candidate in self.app._shown
                      else self.app.lbl_candidate.cget("text"))
        self.assertIn("abcdef0", self.app.lbl_candidate.cget("text"))
        self.assertIn("candidate/test", self.app.lbl_identity.cget("text"))


class SelftestTests(WindowCase):
    def test_the_build_self_test_exercises_the_configuration_tools_on_copies(self):
        text = self.app.selftest()
        self.assertIn("tabs Settings/Experimental/Advanced/Configuration/Session", text)
        self.assertIn("A99", text)                              # identity from the (fake) manifest
        self.assertIn("configuration tools OK", text)
        self.assertEqual(self.path.read_bytes(), SHIPPED)       # the real (here: temporary) settings untouched
        self.assertEqual(self.backups(), [])


class MarkTests(WindowCase):
    def test_shipped_values_show_no_marks_and_an_edit_shows_both_kinds(self):
        f = self.app.fields["F_COOLDOWN"]
        self.assertEqual((f.mark_shipped.cget("text"), f.mark_edit.cget("text")), ("", ""))
        self.assertIn("Same as the shipped values", self.app.lbl_saved.cget("text"))
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 4)
        self.assertEqual((f.mark_shipped.cget("text"), f.mark_edit.cget("text")), (gui.MARK_SHIPPED, gui.MARK_EDIT))
        self.assertIn("not saved yet", self.app.lbl_saved.cget("text"))

    def test_saved_value_that_differs_keeps_only_the_shipped_mark(self):
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 4)
        self.assertTrue(self.app.save())
        f = self.app.fields["F_COOLDOWN"]
        self.assertEqual((f.mark_shipped.cget("text"), f.mark_edit.cget("text")), (gui.MARK_SHIPPED, ""))
        self.assertIn("1 setting differ", self.app.lbl_saved.cget("text"))

    def test_help_names_the_exact_setting_and_the_shipped_value(self):
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 4)
        self.app.show_help(self.app.fields["F_COOLDOWN"])
        text = self.app.help_shown
        self.assertIn("Setting: F_COOLDOWN", text)
        self.assertIn(f"Shipped value: {D["F_COOLDOWN"]}", text)
        self.assertIn("differs", text)

    def test_lists_tell_apart_settings_that_share_a_label(self):
        self.assertEqual(self.app.name_of("ABILITY_KEY"), self.app.name_of("HEAL_KEY"))
        self.assertNotEqual(self.app.name_with_id("ABILITY_KEY"), self.app.name_with_id("HEAL_KEY"))
        self.assertIn("(HEAL_KEY)", self.app.name_with_id("HEAL_KEY"))

    def test_a_long_help_scrolls_inside_a_fixed_box(self):
        self.app.show_help(self.app.fields["WAVE_CHRONO_LOBBY_SMELT"])
        self.assertIn("Setting: WAVE_CHRONO_LOBBY_SMELT", self.app.help_shown)
        self.assertIn("At most one per session", self.app.help_shown)
        self.assertEqual(int(self.app.lbl_help.cget("height")), 7)

    def test_experimental_advice_is_shown_and_never_blocks_save(self):
        self.set_field("WAVE_ARCANA_PLAN", True)
        advice = self.app.lbl_advice.cget("text")
        self.assertIn("needs", advice)
        self.assertEqual(self.app._check_fields() is not None, True)


class SaveBackupTests(WindowCase):
    def test_first_changed_save_makes_one_backup_and_later_saves_do_not(self):
        self.assertTrue(self.app.save())                     # nothing changed: no backup
        self.assertEqual(self.backups(), [])
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 1)
        self.assertTrue(self.app.save())
        self.assertEqual(len(self.backups()), 1)
        self.assertEqual(self.backups()[0].read_bytes(), SHIPPED)
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 2)
        self.assertTrue(self.app.save())
        self.assertEqual(len(self.backups()), 1)

    def test_a_failed_backup_cancels_the_save(self):
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 1)
        with patch.object(config_tools, "make_backup", side_effect=config_tools.BackupError("disk full")):
            self.assertFalse(self.app.save())
        self.assertEqual(self.path.read_bytes(), SHIPPED)
        self.assertFalse(self.app.backed_up)
        self.assertEqual(self.messages[-1][0], "showerror")


class ConfigFlowTests(WindowCase):
    def setUp(self):
        super().setUp()
        FakeDialog.answer, FakeDialog.shown = True, []
        p = patch.object(gui, "PlanDialog", FakeDialog)
        p.start()
        self.addCleanup(p.stop)
        self.other = self.root_dir / "other.py"
        self.other.write_bytes(SHIPPED)
        settings_file.save({"F_COOLDOWN": D["F_COOLDOWN"] + 3, "WAVE_HEAL": not D["WAVE_HEAL"]}, self.other)

    def dialogs(self, **names):
        stack = []
        for name, value in names.items():
            p = patch.object(gui.filedialog, name, return_value=value)
            p.start()
            stack.append(p)
            self.addCleanup(p.stop)

    def test_import_previews_then_applies_after_a_backup(self):
        self.dialogs(askopenfilename=str(self.other))
        self.app.import_settings()
        self.assertEqual(len(FakeDialog.shown), 1)
        self.assertEqual(set(FakeDialog.shown[0][2].changes), {"F_COOLDOWN", "WAVE_HEAL"})
        self.assertEqual(len(self.backups()), 1)
        self.assertEqual(self.app.fields["F_COOLDOWN"].get(), D["F_COOLDOWN"] + 3)

    def test_declining_the_preview_changes_nothing(self):
        FakeDialog.answer = False
        self.dialogs(askopenfilename=str(self.other))
        self.app.import_settings()
        self.assertEqual(self.path.read_bytes(), SHIPPED)
        self.assertEqual(self.backups(), [])

    def test_a_file_that_is_not_data_is_refused_in_the_preview_and_never_run(self):
        evil = self.root_dir / "evil.py"
        marker = self.root_dir / "ran.txt"
        evil.write_bytes(SHIPPED + f"\nopen({str(marker)!r}, 'w').write('x')\n".encode())
        self.dialogs(askopenfilename=str(evil))
        self.app.import_settings()
        self.assertFalse(marker.exists())
        self.assertEqual(self.path.read_bytes(), SHIPPED)
        self.assertFalse(FakeDialog.shown[0][2].ok)

    def test_a_failed_backup_cancels_an_import(self):
        self.dialogs(askopenfilename=str(self.other))
        with patch.object(config_tools, "make_backup", side_effect=config_tools.BackupError("no space")):
            self.app.import_settings()
        self.assertEqual(self.path.read_bytes(), SHIPPED)
        self.assertEqual(self.messages[-1][0], "showerror")
        self.assertIn("Nothing was changed", self.messages[-1][1][1])

    def test_restore_shipped_uses_the_installed_built_in_copy(self):
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 6)
        self.app.save()
        before = len(self.backups())
        self.app.restore_shipped()
        self.assertEqual(self.path.read_bytes(), SHIPPED)
        self.assertEqual(len(self.backups()), before + 1)
        self.assertIn("A99", FakeDialog.shown[0][1])
        self.assertEqual(self.app.fields["F_COOLDOWN"].get(), D["F_COOLDOWN"])

    def test_restore_a_backup_goes_through_the_same_preview(self):
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 6)
        self.app.save()
        backup = self.backups()[0]
        self.dialogs(askopenfilename=str(backup))
        self.app.restore_backup()
        self.assertEqual(self.app.fields["F_COOLDOWN"].get(), D["F_COOLDOWN"])
        self.assertEqual(len(self.backups()), 2)

    def test_export_writes_a_copy_and_unsaved_edits_are_offered_a_save_first(self):
        dest = self.root_dir / "exported.py"
        self.dialogs(asksaveasfilename=str(dest))
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 2)
        self.ask["askyesnocancel"] = True                      # save first
        self.app.export_settings()
        self.assertEqual(dest.read_bytes(), self.path.read_bytes())
        self.assertEqual(self.app.fields["F_COOLDOWN"].get(), D["F_COOLDOWN"] + 2)
        self.assertEqual(config_tools.flatten(settings_file.read(dest)[1])["F_COOLDOWN"], D["F_COOLDOWN"] + 2)

    def test_cancelling_the_unsaved_edits_prompt_stops_the_operation(self):
        self.dialogs(askopenfilename=str(self.other))
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 2)
        self.ask["askyesnocancel"] = None
        self.app.import_settings()
        self.assertEqual(FakeDialog.shown, [])
        self.assertEqual(self.path.read_bytes(), SHIPPED)

    def test_everything_locks_while_the_bot_runs(self):
        self.dialogs(askopenfilename=str(self.other))
        self.app.job = "run"
        self.app._controls(force=True)
        for b in self.app.cfg_buttons:
            self.assertIn("disabled", b.state())
        self.assertIn("disabled", self.app.fields["F_COOLDOWN"].widget.state())
        self.app.import_settings()
        self.app.restore_shipped()
        self.app.export_settings()
        self.assertEqual(FakeDialog.shown, [])
        self.assertEqual(self.path.read_bytes(), SHIPPED)
        self.app.job = None

    def test_configuration_tab_lists_what_differs_from_shipped(self):
        self.set_field("F_COOLDOWN", D["F_COOLDOWN"] + 6)
        self.app.save()
        text = self.app.cfg_diff.get("1.0", "end")
        self.assertIn("(shipped", text)
        self.assertIn(str(D["F_COOLDOWN"]), text)
        self.assertIn("1 of", self.app.lbl_cfg_state.cget("text"))


class SessionTabTests(WindowCase):
    def make(self, name, rows, timing=None):
        folder = self.debug / name
        folder.mkdir()
        if rows is not None:
            with (folder / "actions.csv").open("w", newline="") as h:
                w = csv.writer(h)
                w.writerow(["seconds", "match", "intent", "status", "details"])
                w.writerows(rows)
        if timing:
            (folder / "timing_record.txt").write_text(timing, encoding="utf-8")
        return folder

    def texts(self):
        out = []
        for frame in (self.app.ses_box, self.app.ses_extra):
            for w in frame.winfo_children():
                try:
                    out.append(str(w.cget("text")))
                except tk.TclError:
                    pass
        return "\n".join(out)

    def test_no_session_says_so(self):
        self.app.refresh_session(force=True)
        self.assertIn("No session yet", self.texts())

    def test_populated_session_shows_end_reason_timing_and_gaps(self):
        self.make("wave_session_20261207_090000_000",
                  [("0.1", "1", "", "start", ""), ("90", "1", "", "terminated", "ABORTED: observation gap.")],
                  "gap_diagnostic [s] 5.00s: measured gap 3.60s between ticks\n"
                  "timing_summary [s] 90s: loop timing: ticks=180; intervals=170; restarts=2; mean=0.512s; "
                  "histogram <=0.55s:150 <=0.75s:15 >2.5s:1; longest 3.61s@5s; measured over intervals\n")
        self.app.refresh_session(force=True)
        text = self.texts()
        self.assertIn("ABORTED: observation gap.", text)
        self.assertIn("180 loop ticks", text)
        self.assertIn("<=0.55s", text)
        self.assertIn("1 recorded", text)

    def test_incomplete_and_older_sessions_do_not_claim_an_end(self):
        self.make("wave_session_20261207_090000_000", [("0.1", "1", "", "start", "")])
        self.app.refresh_session(force=True)
        text = self.texts()
        self.assertIn("not recorded", text)
        self.assertIn("No end record", text)
        self.assertIn("No timing record", text)
        self.assertNotIn("ABORTED", text)

    def test_the_newest_session_is_shown_and_an_unchanged_folder_is_not_reread(self):
        self.make("wave_session_20261206_090000_000", [("1", "1", "", "terminated", "ABORTED: Ctrl+C.")])
        self.make("wave_session_20261207_090000_000", [("1", "1", "", "terminated", "ABORTED: operator stop.")])
        self.app.refresh_session(force=True)
        self.assertIn("operator stop", self.texts())
        with patch.object(gui.session_info, "read", wraps=gui.session_info.read) as read:
            self.app.refresh_session(force=True)
            self.assertTrue(read.called)                       # force always reads
        sig = self.app.session_sig
        with patch.object(gui.session_info, "read", wraps=gui.session_info.read) as read:
            self.app.tabs.select(self.app.ses_tab)
            self.app.refresh_session()
            self.assertEqual(self.app.session_sig, sig)
            self.assertFalse(read.called)


class LayoutTests(WindowCase):
    def test_pointing_at_fields_never_changes_the_layout(self):
        self.tk.deiconify()
        self.tk.update()
        sizes = lambda: (self.app.tabs.winfo_width(), self.app.logbox.winfo_width(), self.app.lbl_help.winfo_width(),
                         self.app.tabs.winfo_height())
        before = sizes()
        for f in list(self.app.fields.values())[:12]:
            self.app.show_help(f)
            self.tk.update()
            self.assertEqual(sizes(), before)

    def test_compact_window_keeps_the_controls_inside(self):
        self.tk.deiconify()
        width, height = self.tk.minsize()
        self.tk.geometry(f"{width}x{height}")
        self.tk.update()
        self.assertGreaterEqual(self.tk.winfo_width(), width)
        right = self.tk.winfo_rootx() + self.tk.winfo_width()
        for w in (self.app.btn_start, self.app.btn_pause, self.app.btn_stop, self.app.btn_keytest, self.app.btn_check,
                  self.app.btn_setup, self.app.btn_folders, self.app.btn_save, self.app.btn_undo):
            self.assertLessEqual(w.winfo_rootx() + w.winfo_width(), right, w)
            self.assertGreater(w.winfo_width(), 20)


if __name__ == "__main__":
    unittest.main()
