"""Real screenshots of the window, for review (A13). Nothing is sent to the game and no real settings are touched.

The window is built from a temporary copy of the settings, a fake manifest and made-up session folders, rendered
transparent, click-through and lowered, and each state is captured with PrintWindow (off-screen, so nothing flashes
on the user's screen). Usage: python scripts/gui_screenshots.py OUTPUT_FOLDER
"""
import csv
import ctypes
import sys
import tempfile
import tkinter as tk
from ctypes import wintypes
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from bloodhunt import config_tools, gui, install_info, settings_file  # noqa: E402
from bloodhunt import settings as cfg  # noqa: E402

user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
MANIFEST = ("Blood Hunt AFK - A13 preview\n\nSource commit  : 0123456789abcdef0123456789abcdef01234567\n"
            "Built from     : feature/wave-aware-rune (local preview, not a build)\nWorkflow run   : none\n"
            "Built (UTC)    : 2026-12-07 12:00\n")


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def capture(widget, path):
    """PrintWindow of a Tk toplevel -> PNG."""
    widget.update()
    hwnd = user32.GetAncestor(widget.winfo_id(), 2)
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    hdc = user32.GetDC(0)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 2)                       # PW_RENDERFULLCONTENT
    header = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(header), 0)
    cv2.imwrite(str(path), np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, :3])
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(0, hdc)


def ghost(window):
    """Invisible and click-through, but still painted for PrintWindow."""
    window.attributes("-alpha", 0.0)
    window.update()
    hwnd = user32.GetAncestor(window.winfo_id(), 2)
    style = user32.GetWindowLongW(hwnd, -20)
    user32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20 | 0x80)     # layered, transparent, toolwindow
    user32.SetWindowPos(hwnd, 1, 0, 0, 0, 0, 0x2 | 0x1 | 0x10)         # HWND_BOTTOM, no move/size/activate


def sessions(debug):
    def make(name, rows, timing=None):
        folder = debug / name
        folder.mkdir(parents=True)
        if rows is not None:
            with (folder / "actions.csv").open("w", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["seconds", "match", "intent", "status", "details"])
                writer.writerows(rows)
        if timing:
            (folder / "timing_record.txt").write_text(timing, encoding="utf-8")
    make("wave_session_20261206_162222_956", [("0.2", "1", "startup", "adopt_decision", ""),
                                              ("9622.8", "39", "", "terminated", "ABORTED: operator stop.")])
    make("wave_session_20261207_090015_120",
         [("0.2", "1", "startup", "adopt_decision", ""), ("5400.5", "12", "", "terminated", "ABORTED: observation gap.")],
         "gap_diagnostic [wave_session_20261207_090015_120] 5400.50s: measured gap 3.60s between ticks; previous "
         "iteration work 0.21s; its final wait asked 0.30s, took 0.31s; unaccounted 3.08s; ticks 10620, longest earlier "
         "interval 0.97s; measured values only; the cause is not determined by this record\n"
         "timing_summary [wave_session_20261207_090015_120] 5400.60s: loop timing: ticks=10621; intervals=10590; "
         "restarts=30; mean=0.508s; histogram <=0.55s:10412 <=0.75s:160 <=1.0s:16 <=1.5s:1 <=2.0s:0 <=2.5s:0 >2.5s:1; "
         "longest 3.61s@5400s, 0.97s@3011s, 0.91s@120s; measured over intervals not following a clock restart; "
         "detector_trace cap reached; recent file holds 1500 rows, 812 older rows dropped after the cap; "
         "arcana_trace cap not reached\n")


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.TemporaryDirectory()
    base = Path(tmp.name)
    shipped_bytes = Path(cfg.__file__).read_bytes()
    path, built_in, debug = base / "settings.py", base / "built_in.py", base / "debug"
    path.write_bytes(shipped_bytes)
    built_in.write_bytes(shipped_bytes)
    saved_cfg = {k: getattr(cfg, k) for k in dir(cfg) if k.isupper()}
    patches = [patch.object(settings_file, "PATH", path), patch.object(settings_file, "BUILT_IN", built_in),
               patch.object(gui, "log"), patch.object(gui.messagebox, "showinfo"), patch.object(gui.messagebox, "showerror"),
               patch.object(install_info, "read", lambda folder: install_info.parse_manifest(MANIFEST, "A13_MANIFEST.txt"))]
    for p in patches:
        p.start()
    root = tk.Tk()
    ghost(root)
    app = gui.App(root)
    app.debug_dir = debug
    root.geometry("1180x800")

    def shot(name, widget=root):
        capture(widget, out / f"{name}.png")
        sys.__stdout__.write(f"saved {name}" + chr(10))

    def select(tab):
        app.tabs.select(tab)
        root.update()

    # populated: a few saved differences, one unsaved edit
    app.fields["F_COOLDOWN"].var.set("11")
    app.fields["HEAL_EVERY"].var.set("2")
    app.fields["WAVE_ARCANA_OBSERVE"].var.set(True)
    app.fields["WAVE_AWARE"].var.set(True)
    app.fields["WAVE_AUTHORIZED_TEST"].var.set(True)
    with patch.object(gui, "HERE", ROOT):
        app.save()
    app.fields["WAVE_ARCANA_PLAN"].var.set(True)
    app.fields["WAVE_STARTUP_ADVANCE"].var.set(True)
    app.fields["F_DURATION"].var.set("14")
    app.on_edit()
    sessions(debug)
    app.refresh_session(force=True)
    app.show_help(app.fields["F_COOLDOWN"])

    select(app.main_tab)
    shot("01_settings")
    select(app.exp_tab)
    shot("02_experimental")
    select(app.adv_tab)
    shot("03_advanced")
    select(app.cfg_tab)
    app.refresh_config()
    shot("04_configuration")
    select(app.ses_tab)
    app.refresh_session(force=True)
    shot("05_session_populated")

    # dialogs: import preview, restore confirmation, errors
    other = base / "other.py"
    other.write_bytes(shipped_bytes)
    settings_file.save({"F_COOLDOWN": 8, "WAVE_HEAL": True, "MAX_HOURS": 6, "HEAL_KEY": cfg.ABILITY_KEY}, other)
    with open(other, "ab") as handle:
        handle.write(b"\nSOME_FUTURE_SETTING = 3\n")
    plan = config_tools.plan_import(other)
    dialog = gui.PlanDialog(app, "Import settings", f"{other}\n\nThis is what applying it would change in your saved "
                            "settings. A backup of the current file is made first. Nothing is written until you press "
                            "Import.", plan, "Import", app.name_with_id)
    dialog.attributes("-alpha", 0.0)
    ghost(dialog)
    shot("06_import_preview_with_error", dialog)
    dialog.destroy()
    fixed = base / "fixed.py"
    fixed.write_bytes(shipped_bytes)
    settings_file.save({"F_COOLDOWN": 8, "WAVE_HEAL": True, "MAX_HOURS": 6}, fixed)
    plan = config_tools.plan_import(fixed)
    dialog = gui.PlanDialog(app, "Import settings", f"{fixed}\n\nThis is what applying it would change in your saved "
                            "settings. A backup of the current file is made first. Nothing is written until you press "
                            "Import.", plan, "Import", app.name_with_id)
    ghost(dialog)
    shot("07_import_preview", dialog)
    dialog.destroy()
    plan = config_tools.plan_restore_shipped()
    dialog = gui.PlanDialog(app, "Restore shipped settings",
                            f"This puts back the settings {app.install.candidate} ships. {len(plan.changes)} setting(s) "
                            "change; the file is replaced by the shipped copy (your own comments in it go too). A backup "
                            "of the current file is made first.", plan, "Restore", app.name_with_id)
    ghost(dialog)
    shot("08_restore_shipped_confirmation", dialog)
    dialog.destroy()

    # compact layout
    root.geometry("1000x600")
    select(app.main_tab)
    shot("09_compact_settings")
    select(app.ses_tab)
    shot("10_compact_session")
    root.geometry("1180x800")

    # session states: incomplete (no end record, no timing record), older (no timing record), none
    import shutil
    shutil.rmtree(debug / "wave_session_20261207_090015_120")
    (debug / "wave_session_20261207_100000_000").mkdir()
    with (debug / "wave_session_20261207_100000_000" / "actions.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["seconds", "match", "intent", "status", "details"])
        writer.writerows([("0.2", "1", "startup", "adopt_decision", ""), ("733.1", "3", "", "match_summary", "")])
    app.refresh_session(force=True)
    shot("11_session_incomplete")
    shutil.rmtree(debug / "wave_session_20261207_100000_000")
    app.refresh_session(force=True)
    shot("12_session_older_no_timing")
    shutil.rmtree(debug)
    debug.mkdir()
    app.refresh_session(force=True)
    shot("13_session_none")

    # locked while the bot runs
    app.job = "run"
    app._controls(force=True)
    select(app.cfg_tab)
    shot("14_configuration_locked_while_running")
    app.job = None
    for p in reversed(patches):
        p.stop()
    for k, v in saved_cfg.items():
        setattr(cfg, k, v)
    root.destroy()
    tmp.cleanup()


if __name__ == "__main__":
    main(sys.argv[1])
