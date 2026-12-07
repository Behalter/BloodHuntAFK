"""The window: start, pause and stop the bot, see what it's doing, and change every setting.

Start, Key test and Check screen run the same code as the commands, in a worker thread. Start is bot.run
with the window's Hotkeys (so the Pause/Stop buttons and F8/F10 flip the same switches) and a bot.Status
that the window shows. The setup tools (snap, crop, routine record/check, check SHOT) open as the command
in their own console window, because they're driven from the keyboard and OpenCV windows. Everything the
code prints (log lines, check's scores) lands in the log box through a stdout stand-in. Tk is only touched
from the main thread: the worker reaches it through a queue and the Status object, read every POLL_MS.

Settings come from settings.py (settings_file). The Settings tab holds the ones every player sets, laid out
in MAIN; every other setting is on the Advanced tab, under the file's sections, so a setting added to the
file shows up there by itself. A setting's help is its comment in the file. Fields lock while the bot runs
and apply on the next Start (Start saves first).
"""
import io
import math
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
import tkinter as tk
from pathlib import Path
from typing import Any
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont
from tkinter.scrolledtext import ScrolledText

import pydirectinput

from . import bot, commands, config_tools, inputs, install_info, profiles, session_info, settings_file, winapi
from . import settings as cfg
from .common import DEBUG, FROZEN, HERE, log

POLL_MS = 200
TITLE = "Blood Hunt AFK"            # must not contain GAME_TITLE, or the window would count as the game
ROUTINE = "storage_full"
RED, GREY = "#c42b1c", "#5f5f5f"
BLUE, AMBER = "#0063b1", "#9d5d00"      # differs-from-shipped marker, unsaved-edit marker
MARK_SHIPPED, MARK_EDIT = "●", "✎"
LOG_LINES = 4000                    # the log box keeps this many lines (bot.log keeps everything)

# The Settings tab: (box title, [(setting, label, unit)]). Everything else goes on the Advanced tab.
MAIN = [
    ("Wave-aware combat", [
        ("WAVE_AWARE", "Use wave-aware mode", ""),
        ("WAVE_HEAL", "Enable experimental healing", ""),
    ]),
    ("Ability (Thor's Awakening Rune)", [
        ("ABILITY_KEY", "Key", ""),
        ("F_DURATION", "Lasts", "seconds"),
        ("F_COOLDOWN", "Cooldown", "seconds"),
        ("FIRST_PRESS_DELAY", "First press after the HUD shows", "seconds"),
        ("ABILITY_PRESSES", "Presses each time", "presses"),
    ]),
    ("Heal", [
        ("HEAL_KEY", "Key", ""),
        ("HEAL_DELAY_POST_F", "First heal into the cooldown", "seconds"),
        ("HEAL_EVERY", "Then heal every", "seconds (0 = never)"),
    ]),
    ("When gear storage is full", [
        ("RUN_ROUTINES", "Smelt, then play on", ""),
        ("SMELT_RATING", "Smelt unlocked gear rated at or below", ""),
        ("BACKUP_ROUTINE_AFTER", "Smelt anyway after One more round", "clicks in a row (0 = never)"),
    ]),
    ("Chrono Rush (wave-aware mode)", [
        ("WAVE_CHRONO", "Automatically claim available tokens", ""),
    ]),
    ("Run", [
        ("MAX_HOURS", "Stop after", "hours (0 = never)"),
    ]),
    ("Hotkeys (they work in any window)", [
        ("PAUSE_KEY", "Pause / resume", ""),
        ("QUIT_KEY", "Stop", ""),
        ("UNDO_KEY", "Undo a click (routine record)", ""),
    ]),
]
# The Experimental tab: (box title, [(setting, label)]). Anything else named WAVE_* / ARCANA_* lands in "More experiments".
EXPERIMENTAL = [
    ("Authorization", [("WAVE_AUTHORIZED_TEST", "Authorized environment (saved confirmation)")]),
    ("Starting in the middle of a screen", [
        ("WAVE_STARTUP_SHADOW", "Log what startup would conclude (sends no input)"),
        ("WAVE_STARTUP_ADOPT", "Click One more round from a final summary"),
        ("WAVE_STARTUP_ADVANCE", "Press SPACE through result screens"),
        ("WAVE_STARTUP_HERO", "Confirm Thor on character select"),
        ("WAVE_DEFEAT", "Treat a defeat like a victory"),
    ]),
    ("Arcana Store", [
        ("WAVE_ARCANA_OBSERVE", "Watch the shop (sends no input)"),
        ("WAVE_ARCANA_PLAN", "Plan purchases (sends no input)"),
        ("WAVE_ARCANA_BUY", "Buy cards"),
        ("ARCANA_KEY", "Key that opens the store"),
    ]),
    ("More experiments", [
        ("WAVE_BOSS_PHASE", "Recognise boss fights"),
        ("WAVE_CHRONO_LOBBY_SMELT", "Smelt from the lobby after a Chrono claim"),
    ]),
]
MAIN_NAMES = tuple(n for _, items in MAIN for n, _, _ in items)
HIDDEN = {"MATCH_SCALE", "WAVE_REFERENCE", "WAVE_SCREEN_REFERENCE"}  # retain legacy values without showing unused fields
GAME_KEYS = {"ABILITY_KEY", "HEAL_KEY"}       # keys the bot presses in the game (pydirectinput names)
RULES = config_tools.RULES                # the field rules live with the configuration tools (imports are checked by them)
SMELT_FIELDS = {"RUN_ROUTINES", "SMELT_RATING", "BACKUP_ROUTINE_AFTER"}   # greyed out without a routine
UNITS = {"SEARCH_MARGIN": "pixels (empty = all)"}   # notes beside Advanced fields (the help says more)
WARNING = ("Automation is against Marvel Rivals' rules: using this bot can get your account banned. "
           "It makes no attempt to hide from anti-cheat.")


def pretty(name):
    return name.replace("_", " ").capitalize()


def _kind(v):
    """What kind of field a value gets (1 -> 1.5 or 80 -> None is still the same field)."""
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)) or v is None:
        return "number"
    return type(v).__name__


def number_text(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


class Field:
    """One setting in the window: its label, widget and unit/error note, and the value as loaded."""

    def __init__(self, app, parent, row, target, label, kind, unit="", rules=None):
        self.app, self.target, self.kind, self.unit = app, target, kind, unit
        self.rules = rules or {}
        self.loaded = None
        self.value = None                  # key fields keep their value here
        self.tab: Any = None               # the Scrolled tab it's on
        self.label = ttk.Label(parent, text=label)
        self.label.grid(row=row, column=0, sticky="w", padx=(0, app.pad), pady=2)
        self.var: Any = None               # BooleanVar or StringVar; key fields use self.value instead
        self.widget: Any = None            # Checkbutton, Button (key fields) or Entry
        if kind == "bool":
            self.var = tk.BooleanVar()
            self.widget = ttk.Checkbutton(parent, variable=self.var, command=app.on_edit)
        elif kind in ("gamekey", "hotkey"):
            self.widget = ttk.Button(parent, width=14, command=self.capture)
        else:
            self.var = tk.StringVar()
            self.widget = ttk.Entry(parent, textvariable=self.var, width=26 if kind == "text" else 9)
            self.var.trace_add("write", lambda *_: app.on_edit())
        self.widget.grid(row=row, column=1, sticky="w", pady=2)
        self.note = ttk.Label(parent, text=unit, foreground=GREY)
        self.note.grid(row=row, column=2, sticky="w", padx=(app.pad // 2, 0))
        # two fixed-width marks (the layout rule: their size never depends on their text)
        self.mark_shipped = ttk.Label(parent, text="", width=2, foreground=BLUE, anchor="center")
        self.mark_edit = ttk.Label(parent, text="", width=2, foreground=AMBER, anchor="center")
        self.mark_shipped.grid(row=row, column=3, sticky="e")
        self.mark_edit.grid(row=row, column=4, sticky="e")
        self._marks = (False, False)
        for w in (self.label, self.widget, self.note, self.mark_shipped, self.mark_edit):
            w.bind("<Enter>", lambda _e: app.show_help(self), add="+")
        self.widget.bind("<FocusIn>", lambda _e: app.show_help(self), add="+")

    @property
    def name(self):
        return self.target[0] if isinstance(self.target, tuple) else self.target

    def set(self, value):
        self.loaded = value
        if self.kind == "bool":
            self.var.set(bool(value))
        elif self.kind in ("gamekey", "hotkey"):
            self.value = value
            self.widget.configure(text=self.shown())
        else:
            self.var.set(value if self.kind == "text" else number_text(value))
        self.clear_error()

    def shown(self):
        if self.value is None:
            return "-"
        return winapi.pretty_key(self.value) if self.kind == "gamekey" else winapi.key_name(self.value)

    def get(self):
        """The value in the widget, checked -> value, or ValueError with what's wrong."""
        if self.kind == "bool":
            return bool(self.var.get())
        if self.kind in ("gamekey", "hotkey"):
            return self.value
        text = self.var.get().strip()
        if self.kind == "text":
            return text
        if not text and (self.rules.get("none_ok") or self.loaded is None):
            return None
        try:
            v = float(text.replace(",", "."))
        except ValueError:
            raise ValueError("type a number") from None
        if not math.isfinite(v):
            raise ValueError("type a number")
        r = self.rules
        if r.get("whole") and not v.is_integer():
            raise ValueError("a whole number")
        if v < r.get("low", 0):
            raise ValueError(f"{r.get('low', 0)} or more")
        if "above" in r and v <= r["above"]:
            raise ValueError(f"more than {r['above']}")
        if "high" in r and v > r["high"]:
            raise ValueError(f"{r['high']} at most")
        return int(v) if v.is_integer() else v

    def changed(self):
        try:
            return self.get() != self.loaded
        except ValueError:
            return True

    def set_marks(self, differs, edited):
        """differs: the value shown is not the shipped one. edited: it is not the saved one (or isn't valid yet)."""
        if (differs, edited) != self._marks:
            self._marks = (differs, edited)
            self.mark_shipped.configure(text=MARK_SHIPPED if differs else "")
            self.mark_edit.configure(text=MARK_EDIT if edited else "")

    def show_error(self, text):
        self.note.configure(text=text, foreground=RED)

    def clear_error(self):
        self.note.configure(text=self.unit, foreground=GREY)

    def enable(self, on):
        self.widget.state(["!disabled"] if on else ["disabled"])

    # ── key fields: click, then press the key ──
    def capture(self):
        self.app.cancel_capture()
        self.app.capturing = self
        self.widget.configure(text="press a key...")
        self.widget.focus_set()
        self.widget.bind("<KeyPress>", self._key)
        self.widget.bind("<FocusOut>", lambda _e: self.stop_capture())

    def _key(self, event):
        vk = event.keycode                 # on Windows, Tk's keycode is the virtual-key code
        if vk == 0x1B:                     # Esc: keep the old key
            self.stop_capture()
            return "break"
        name = winapi.VK_NAMES.get(vk)
        if self.kind == "gamekey" and name not in pydirectinput.KEYBOARD_MAPPING:
            self.stop_capture()
            self.show_error("the bot can't press that key")
            return "break"
        self.value = name if self.kind == "gamekey" else vk
        self.stop_capture()
        self.app.on_edit()
        return "break"

    def stop_capture(self):
        self.widget.unbind("<KeyPress>")
        self.widget.unbind("<FocusOut>")
        self.widget.configure(text=self.shown())
        if self.app.capturing is self:
            self.app.capturing = None


class Scrolled(ttk.Frame):
    """A frame whose contents scroll up and down (the settings tabs)."""

    def __init__(self, parent):
        super().__init__(parent)
        bg = ttk.Style().lookup("TFrame", "background") or "SystemButtonFace"
        self.canvas = tk.Canvas(self, width=1, height=1, highlightthickness=0, borderwidth=0, background=bg)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        item = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(item, width=e.width))
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")

    def wheel(self, event):
        if self.canvas.yview() != (0.0, 1.0):
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0)


class _Output(io.TextIOBase):
    """Stands in for stdout/stderr: everything printed also goes to the log box (through the queue)."""

    def __init__(self, events, original):
        self.events, self.original = events, original

    def writable(self):
        return True

    def write(self, s):
        if s:
            self.events.put(("text", s))
            if self.original:
                try:
                    self.original.write(s)
                except (OSError, ValueError):
                    pass
        return len(s)

    def flush(self):
        if self.original:
            try:
                self.original.flush()
            except (OSError, ValueError):
                pass


class PlanDialog(tk.Toplevel):
    """Preview of what applying a settings file would change; OK applies, Cancel leaves everything as it is.
    `result` is True only if OK was pressed on a plan without errors."""

    def __init__(self, app, title, intro, plan, ok_text, name_of):
        super().__init__(app.root)
        self.result = False
        self.title(title)
        self.transient(app.root)
        pad = app.pad
        frame = ttk.Frame(self, padding=pad)
        frame.pack(fill="both", expand=True)
        intro_label = ttk.Label(frame, text=intro, justify="left", width=1)
        intro_label.pack(fill="x")
        App._wrap(intro_label)
        cols = ttk.Frame(frame)
        cols.pack(fill="both", expand=True, pady=(pad, 0))
        self.tree = ttk.Treeview(cols, columns=("now", "new"), height=10)
        self.tree.heading("#0", text="Setting")
        self.tree.heading("now", text="Now")
        self.tree.heading("new", text="Would become")
        self.tree.column("#0", width=round(260 * app.px), stretch=True)
        self.tree.column("now", width=round(90 * app.px), stretch=False)
        self.tree.column("new", width=round(110 * app.px), stretch=False)
        bar = ttk.Scrollbar(cols, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        for target, (old, new) in plan.changes.items():
            self.tree.insert("", "end", text=name_of(target), values=(app.show_value(target, old), app.show_value(target, new)))
        notes = []
        if plan.same_count:
            notes.append(f"{plan.same_count} setting(s) already have these values.")
        if plan.unknown:
            notes.append("Ignored (this build has no such setting): " + ", ".join(plan.unknown))
        notes += plan.warnings
        if plan.missing:
            notes.append(f"{len(plan.missing)} setting(s) are not in that file and stay as they are.")
        for text, color in ((("\n".join(notes)), GREY), ("\n".join(plan.errors), RED)):
            if text:
                label = ttk.Label(frame, text=text, foreground=color, justify="left", width=1)
                label.pack(fill="x", pady=(pad // 2, 0))
                App._wrap(label)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(pad, 0))
        self.ok_button = ttk.Button(row, text=ok_text, command=self._ok)
        self.cancel_button = ttk.Button(row, text="Cancel", command=self.destroy)
        self.cancel_button.pack(side="right")
        self.ok_button.pack(side="right", padx=(0, pad // 2))
        self.ok_button.state(["!disabled"] if plan.ok and plan.changes else ["disabled"])
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.geometry(f"{round(680 * app.px)}x{round(460 * app.px)}")
        self.minsize(round(420 * app.px), round(340 * app.px))

    def _ok(self):
        self.result = True
        self.destroy()


class App:
    def __init__(self, root, profile_name=None):
        self.root, self.profile_name = root, profile_name
        self.events = queue.Queue()
        self.job = None                    # "run", "keytest" or "check" while one is going
        self.keys = self.status = None
        self.child = None                  # a setup tool's console process
        self.child_what = ""
        self.capturing = None
        self.fields, self.labels, self._boxes = {}, {}, {}
        self.settings, self.sections = {}, []
        self.settings_error = None
        self.loaded_mtime = None
        self.layout_key = None
        self.profile = None
        self.profile_size = None
        self.profile_text = ""
        self.has_routine = False
        self.disk_warned = False
        self.last_slow = 0.0
        self.closing = False
        self._polling = False
        self._quiet = False
        self.shipped = {}                  # target -> the shipped value (this candidate's built-in settings)
        self.install = install_info.read(HERE)
        self.debug_dir = DEBUG
        self.backed_up = False             # the first changed Save of this window has made its backup
        self.lbl_advice = None
        self.session_sig = None            # what the Session tab last read, so an unchanged folder isn't re-read
        self._last_error = None            # the last error poll() logged, so a repeating one isn't logged 5x a second
        self._shown = {}                 # widget -> text last set, so poll() only changes what changed
        self._build()
        sys.stdout = _Output(self.events, sys.stdout)
        sys.stderr = _Output(self.events, sys.stderr)
        self._say(f"{TITLE}. Settings are in {settings_file.PATH}.\n"
                  "Set the ability and heal timings for your gear on the Settings tab, then Start. "
                  "Point at a setting to see what it does.\n")
        self.reload_settings()
        self._refresh_profile(force=True)
        self._game_line()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(POLL_MS, self.poll)

    # ── building the window ─────────────────────────────────────────────────
    def _build(self):
        root = self.root
        root.title(TITLE)
        self.px = root.winfo_fpixels("1i") / 96            # Windows' display scale (1.0 at 100%)
        self.pad = pad = max(4, round(8 * self.px))
        try:
            ttk.Style().theme_use("vista")
        except tk.TclError:
            pass
        self.bold = tkfont.nametofont("TkDefaultFont").copy()
        self.bold.configure(weight="bold")
        style = ttk.Style()                                 # one consistent look: bold box titles, roomier tabs
        style.configure("TLabelframe.Label", font=self.bold)
        style.configure("TNotebook.Tab", padding=(round(12 * self.px), round(5 * self.px)))
        style.configure("Accent.TButton", font=self.bold)
        sw, sh = root.winfo_screenwidth() - 40, root.winfo_screenheight() - 80
        root.geometry(f"{min(round(1180 * self.px), sw)}x{min(round(800 * self.px), sh)}")
        root.minsize(min(round(1000 * self.px), sw), min(round(600 * self.px), sh))

        # Layout rule: no widget's size may depend on its text. Grid sizes a column by what its widgets ask
        # for, so a label asking for the width of its current text made the columns jump whenever the text
        # changed (the help box, while pointing at fields), and a label wrapping at its box's width fed back
        # into that width on every step of a window resize. So the two columns share the width in a fixed
        # proportion (uniform), and text widgets ask for no width of their own (width=1) and fill what
        # they're given; wrapped ones wrap at their own width (_wrap).
        outer = ttk.Frame(root, padding=pad)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=5, uniform="side")
        outer.columnconfigure(1, weight=4, uniform="side")
        outer.rowconfigure(0, weight=1)
        left = ttk.Frame(outer)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, pad))
        right = ttk.Frame(outer)
        right.grid(row=0, column=1, sticky="nsew")

        box = ttk.LabelFrame(left, text="Status", padding=pad)
        box.pack(fill="x")
        self.lbl_bot = ttk.Label(box, font=self.bold, width=1)
        self.lbl_profile = ttk.Label(box, width=1)
        self.lbl_game = ttk.Label(box, width=1)
        self.lbl_counts = ttk.Label(box, foreground=GREY, width=1)
        self.lbl_candidate = self._wrap(ttk.Label(box, foreground=GREY, width=1, justify="left", text=self.install.headline()))
        for lbl in (self.lbl_bot, self.lbl_profile, self.lbl_game, self.lbl_counts, self.lbl_candidate):
            lbl.pack(fill="x")
        if not winapi.is_admin():
            self._wrap(ttk.Label(box, foreground=RED, justify="left", width=1,
                                 text="Not running as administrator: the game ignores key presses and clicks from "
                                      "programs with lower rights. Close this and start it again as administrator.")
                       ).pack(fill="x")

        row = ttk.Frame(left)
        row.pack(fill="x", pady=(pad, 0))
        self.btn_start = ttk.Button(row, text="Start", command=self.start, style="Accent.TButton")
        self.btn_pause = ttk.Button(row, text="Pause", command=self.pause, width=16)
        self.btn_stop = ttk.Button(row, text="Stop", command=self.stop, width=14)
        for b in (self.btn_start, self.btn_pause, self.btn_stop):
            b.pack(side="left", padx=(0, pad // 2))
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(pad // 2, 0))
        self.btn_keytest = ttk.Button(row, text="Key test", command=self.keytest)
        self.btn_check = ttk.Button(row, text="Check screen", command=self.check)
        self.btn_setup = ttk.Menubutton(row, text="Setup tools")
        menu = tk.Menu(self.btn_setup, tearoff=False)
        menu.add_command(label="Snap screenshots (snap)", command=lambda: self.launch("snap"))
        menu.add_command(label="Crop images from them (crop)", command=lambda: self.launch("crop"))
        menu.add_command(label="Score the images on a screenshot (check)", command=self.check_shot)
        menu.add_separator()
        menu.add_command(label="Record the storage-full routine (routine record)",
                         command=lambda: self.launch("routine", "record"))
        menu.add_command(label="Draw the routine's clicks (routine check)",
                         command=lambda: self.launch("routine", "check"))
        self.btn_setup["menu"] = menu
        self.btn_folders = ttk.Menubutton(row, text="Folders")
        fmenu = tk.Menu(self.btn_folders, tearoff=False)
        for text, where in (("Settings folder (settings.py)", lambda: settings_file.PATH.parent),
                            ("Session folders (debug)", lambda: self.debug_dir),
                            ("Latest session", self.latest_folder),
                            ("Settings backups", lambda: config_tools.backup_dir()),
                            ("The bot's folder", lambda: HERE)):
            fmenu.add_command(label=text, command=lambda w=where: self.open_folder(w))
        self.btn_folders["menu"] = fmenu
        for b in (self.btn_keytest, self.btn_check, self.btn_setup, self.btn_folders):
            b.pack(side="left", padx=(0, pad // 2))
        for widget, text in ((self.btn_keytest, "Presses the ability key 5 s from now: switch to the game (in a "
                                                "match, somewhere safe) and see that it fires."),
                             (self.btn_check, "Scores every image on the screen 5 s from now (switch to the game "
                                              "first) and saves debug\\check.png."),
                             (self.btn_setup, "For a screen shape that has no profile yet, or to record the "
                                              "storage-full routine. Each opens in its own console window. "
                                              "README.md, Other screen sizes, has the steps."),
                             (self.btn_folders, "Opens the settings file's folder, the session folders (debug), the "
                                                "latest session, the settings backups, or the bot's folder in Explorer.")):
            widget.bind("<Enter>", lambda _e, t=text: self._help(t), add="+")

        ttk.Label(left, text="Log").pack(anchor="w", pady=(pad, 0))
        self.logbox = ScrolledText(left, width=1, height=1, wrap="word", font=("Consolas", 9), state="disabled",
                                   relief="solid", borderwidth=1)
        self.logbox.pack(fill="both", expand=True)
        self._wrap(ttk.Label(left, text=WARNING, foreground=GREY, justify="left", width=1)).pack(
            fill="x", pady=(pad // 2, 0))

        self.tabs = ttk.Notebook(right)
        self.tabs.pack(fill="both", expand=True)
        self.main_tab, self.exp_tab, self.adv_tab = Scrolled(self.tabs), Scrolled(self.tabs), Scrolled(self.tabs)
        self.cfg_tab, self.ses_tab = Scrolled(self.tabs), Scrolled(self.tabs)
        for tab, name in ((self.main_tab, "Settings"), (self.exp_tab, "Experimental"), (self.adv_tab, "Advanced"),
                          (self.cfg_tab, "Configuration"), (self.ses_tab, "Session")):
            self.tabs.add(tab, text=name)
        self._build_config_tab()
        self._build_session_tab()
        self.tabs.bind("<<NotebookTabChanged>>", lambda _e: self.refresh_session())
        helpbox = ttk.LabelFrame(right, text="What it does", padding=pad)
        helpbox.pack(fill="x", pady=(pad, 0))
        self.help_default = "Point at a setting to see what it does."
        # A text area, not a label: the longest help is longer than 7 lines, so it scrolls instead of being cut off.
        bg = ttk.Style().lookup("TFrame", "background") or "SystemButtonFace"
        holder = ttk.Frame(helpbox)
        holder.pack(fill="x")
        self.lbl_help = tk.Text(holder, width=1, height=7, wrap="word", relief="flat", borderwidth=0, background=bg,
                                highlightthickness=0, font=tkfont.nametofont("TkDefaultFont"), state="disabled", cursor="arrow")
        help_bar = ttk.Scrollbar(holder, orient="vertical", command=self.lbl_help.yview)
        self.lbl_help.configure(yscrollcommand=help_bar.set)
        self.lbl_help.pack(side="left", fill="x", expand=True)
        help_bar.pack(side="right", fill="y")
        self.help_shown = ""
        self._help(self.help_default)
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(pad // 2, 0))
        self.btn_save = ttk.Button(row, text="Save", command=self.save)
        self.btn_undo = ttk.Button(row, text="Undo changes", command=self.undo)
        self.lbl_saved = ttk.Label(row, foreground=GREY, width=1)
        self.btn_save.pack(side="left", padx=(0, pad // 2))
        self.btn_undo.pack(side="left", padx=(0, pad))
        self.lbl_saved.pack(side="left", fill="x", expand=True)
        root.bind_all("<MouseWheel>", self._wheel, add="+")

    @staticmethod
    def _wrap(label):
        """A label (made with width=1) whose text wraps at the width it's given, so its text never changes
        the layout. Only its height follows the text (or not even that, with a fixed height)."""
        last = [0]

        def fit(event):
            w = max(40, event.width - 6)
            if abs(w - last[0]) > 2:       # only when it really changed: each change re-lays the label out
                last[0] = w
                label.configure(wraplength=w)

        label.bind("<Configure>", fit, add="+")
        return label

    def _wheel(self, event):
        """The mouse wheel scrolls the settings tab it's over, wherever in it the pointer is."""
        w = self.root.winfo_containing(event.x_root, event.y_root)
        while w is not None:
            if isinstance(w, Scrolled):
                w.wheel(event)
                return
            w = w.master

    def _box(self, tab, title):
        box = ttk.LabelFrame(tab.inner, text=title, padding=self.pad)
        box.pack(fill="x", padx=(0, self.pad), pady=(0, self.pad))
        box.columnconfigure(2, weight=1)
        self._boxes.setdefault(tab, []).append(box)
        return box

    def _line_up(self):
        """The same label column width in every box of a tab, so the fields line up down the tab."""
        self.root.update_idletasks()
        for tab, boxes in self._boxes.items():
            width = max((f.label.winfo_reqwidth() for f in self.fields.values() if f.tab is tab), default=0)
            for box in boxes:
                box.columnconfigure(0, minsize=width + self.pad)

    def _field(self, tab, box, row, s, label, unit=""):
        name = s.name
        if name in GAME_KEYS:
            kind = "gamekey"
        elif name.endswith("_KEY") and isinstance(s.value, int) and not isinstance(s.value, bool):
            kind = "hotkey"
        elif isinstance(s.value, bool):
            kind = "bool"
        elif isinstance(s.value, str):
            kind = "text"
        elif isinstance(s.value, (int, float)) or s.value is None:
            kind = "number"
        else:
            return None
        rules = dict(RULES.get(name, {}))
        if name in settings_file.NONE_OK:
            rules["none_ok"] = True
        f = Field(self, box, row, name, label, kind, unit, rules)
        f.tab = tab
        f.set(s.value)
        self.fields[name] = f
        self.labels.setdefault(name, label)
        return f

    def _build_settings(self):
        """Lay out both tabs for the settings in the file (again when the file gains or loses one)."""
        self.fields, self.labels, self._boxes = {}, {}, {}
        for tab in (self.main_tab, self.exp_tab, self.adv_tab):
            tab.clear()
        if self.settings_error:
            self._wrap(ttk.Label(self.main_tab.inner, foreground=RED, justify="left", width=1,
                                 text=f"{settings_file.PATH.name} can't be read: {self.settings_error}\n\nFix it in a "
                                      f"text editor ({settings_file.PATH}). This window reads it again as soon as "
                                      "it changes.")).pack(fill="x", padx=(0, self.pad), pady=self.pad)
            return
        used = set()
        self._legend(self.main_tab)
        for title, items in MAIN:
            box = self._box(self.main_tab, title)
            row = 0
            for name, label, unit in items:
                if name in self.settings and self._field(self.main_tab, box, row, self.settings[name], label, unit):
                    used.add(name)
                    row += 1
            if title.startswith("When gear storage"):
                self.lbl_smelt = self._wrap(ttk.Label(box, foreground=GREY, justify="left", width=1))
                self.lbl_smelt.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(self.pad // 2, 0))
        self._build_experimental(used)
        self._wrap(ttk.Label(self.adv_tab.inner, justify="left", foreground=GREY, width=1,
                             text=f"Every other setting. All of them live in {settings_file.PATH}: Save changes just "
                                  "the value on each line. You can also edit that file in a text editor; this window "
                                  "reads it again when it changes.")).pack(fill="x", padx=(0, self.pad),
                                                                           pady=(0, self.pad))
        self._legend(self.adv_tab)
        for sec in self.sections:
            names = [n for n in sec.settings if n not in used and n not in HIDDEN]
            if not names:
                continue
            box = self._box(self.adv_tab, sec.name)
            row = 0
            if sec.about:
                self._wrap(ttk.Label(box, text=sec.about[:1].upper() + sec.about[1:], foreground=GREY, width=1,
                                     justify="left")).grid(row=row, column=0, columnspan=3, sticky="ew",
                                                           pady=(0, self.pad // 2))
                row += 1
            for n in names:
                s = self.settings[n]
                if isinstance(s.value, dict):
                    for key, (v, _) in s.entries.items():
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            f = Field(self, box, row, (n, key), f"{pretty(n)}: {key}", "number")
                            f.tab = self.adv_tab
                            f.set(v)
                            self.fields[(n, key)] = f
                            row += 1
                    self.labels.setdefault(n, pretty(n))
                elif self._field(self.adv_tab, box, row, s, pretty(n), UNITS.get(n, "")):
                    row += 1
        self._line_up()

    def _legend(self, tab):
        self._wrap(ttk.Label(tab.inner, justify="left", foreground=GREY, width=1,
                             text=f"{MARK_SHIPPED} differs from the value this candidate ships.   "
                                  f"{MARK_EDIT} edited, not saved yet.")).pack(fill="x", padx=(0, self.pad),
                                                                              pady=(0, self.pad // 2))

    def _build_experimental(self, used):
        """The Experimental tab: every opt-in test flag, with a note when one is on but what it needs is off."""
        tab = self.exp_tab
        self._wrap(ttk.Label(tab.inner, justify="left", foreground=GREY, width=1,
                             text="Test features for supervised use only. Every one is off in the shipped settings. "
                                  "A feature that needs another one switched on is marked below; "
                                  "nothing here blocks Save.")).pack(fill="x", padx=(0, self.pad), pady=(0, self.pad // 2))
        self.lbl_advice = self._wrap(ttk.Label(tab.inner, justify="left", foreground=AMBER, width=1))
        self.lbl_advice.pack(fill="x", padx=(0, self.pad), pady=(0, self.pad // 2))
        self._legend(tab)
        listed = {n for _, items in EXPERIMENTAL for n, _ in items} | set(MAIN_NAMES)
        extra = [n for n in self.settings if n.startswith(("WAVE_", "ARCANA_")) and n not in listed and n not in HIDDEN]
        for title, items in EXPERIMENTAL:
            items = list(items) + ([(n, pretty(n)) for n in extra] if title == "More experiments" else [])
            box, row = self._box(tab, title), 0
            for name, label in items:
                if name in self.settings and self._field(tab, box, row, self.settings[name], label):
                    used.add(name)
                    row += 1
            if row == 0:
                box.destroy()
                self._boxes[tab].remove(box)

    # ── settings: loading, help, saving ─────────────────────────────────────
    def reload_settings(self):
        """Read settings.py again and show it (into the settings module too: the bot isn't running when this
        is called, and the window's own key names and game detection read it)."""
        try:
            if settings_file.ensure_file():
                self._say(f"{settings_file.PATH.name} was missing, so the built-in one was put back.\n")
            if settings_file.migrate_chrono_setting():
                self._say("Added the optional Chrono Rush setting; existing settings preserved.\n")
            if settings_file.migrate_boss_phase_setting():
                self._say("Added the experimental boss-phase setting (off); existing settings preserved.\n")
            self.sections, self.settings = settings_file.load()
            self.settings_error = None
        except settings_file.SettingsError as e:
            self.settings_error, self.settings, self.sections = str(e), {}, []
        self.loaded_mtime = settings_file.mtime()
        self.disk_warned = False
        self.shipped = config_tools.shipped_values()
        self._quiet = True                 # setting each field would otherwise re-check every field (on_edit)
        try:
            layout = (self.settings_error,
                      tuple((n, _kind(s.value), tuple(s.entries)) for n, s in self.settings.items()))
            if layout != self.layout_key:
                self.layout_key = layout
                self._build_settings()
            else:
                for target, f in self.fields.items():
                    name, key = target if isinstance(target, tuple) else (target, None)
                    s = self.settings[name]
                    f.set(s.value if key is None else s.entries[key][0])
            self._refresh_smelt()
        finally:
            self._quiet = False
        self.on_edit()
        self.refresh_config()
        self._controls(force=True)

    def show_help(self, f):
        s = self.settings.get(f.name)
        if s is None:
            return
        group = s.group if len(s.group) > 1 else [s]
        heading = "" if len(group) > 1 else f"{self.labels.get(s.name, pretty(s.name))}\n"
        text = "\n".join(f"{self.labels.get(m.name, pretty(m.name))}: {m.help}" if len(group) > 1 else m.help
                         for m in group)
        extra = f"Setting: {f.name} in {settings_file.PATH.name}"
        if f.target in self.shipped:
            shipped = self.shipped[f.target]
            extra += f". Shipped value: {number_text(shipped) if not isinstance(shipped, str) else repr(shipped)}"
            if f._marks[0]:
                extra += " (this one differs)"
        self._help(f"{heading}{text}\n\n{extra}")

    def _help(self, text):
        self.help_shown = text
        self._fill(self.lbl_help, text)

    def on_edit(self):
        """Refresh the marks (differs from shipped / edited, not saved) and the saved-or-unsaved line."""
        if self._quiet:
            return
        if self.settings_error:
            self.lbl_saved.configure(text="", foreground=GREY)
            return
        edited = differs = 0
        values = {}
        for target, f in self.fields.items():
            try:
                value = f.get()
                values[target] = value
                bad = False
            except ValueError:
                value, bad = None, True
            is_edit = bad or f.changed()
            is_diff = (not bad) and target in self.shipped and not config_tools.same(value, self.shipped[target])
            f.set_marks(is_diff, is_edit)
            edited += is_edit
            differs += is_diff
        if edited:
            self.lbl_saved.configure(text=f"{MARK_EDIT} {edited} edited, not saved yet (Start saves them too)",
                                     foreground=AMBER)
        elif differs:
            self.lbl_saved.configure(text=f"Saved. {differs} setting{'s' if differs != 1 else ''} differ from "
                                          "the shipped values", foreground=GREY)
        else:
            self.lbl_saved.configure(text="Saved. Same as the shipped values", foreground=GREY)
        self._advise(values)

    def _advise(self, values):
        """Experimental flags that are on while what they need is off (advice, never a block)."""
        if self.lbl_advice is None or not self.lbl_advice.winfo_exists():
            return
        names = self.labels
        lines = [f"{names.get(flag, pretty(flag))} needs {names.get(need, pretty(need))}, which is off."
                 for flag, need in config_tools.advisories(values)]
        self._set(self.lbl_advice, "\n".join(lines))

    def cancel_capture(self):
        if self.capturing:
            self.capturing.stop_capture()

    def _check_fields(self):
        """Every field's value -> {target: value}, or None after marking what's wrong in red."""
        values, bad = {}, []
        for target, f in self.fields.items():
            f.clear_error()
            try:
                values[target] = f.get()
            except ValueError as e:
                f.show_error(str(e))
                bad.append(f)

        def wrong(target, text):
            if target in self.fields and target in values:
                self.fields[target].show_error(text)
                bad.append(self.fields[target])

        if values.get("WAVE_AWARE"):
            from scripts.wave_templates import BUNDLE_RELATIVE
            if not (HERE / BUNDLE_RELATIVE).is_file():
                wrong("WAVE_AWARE", f"missing {BUNDLE_RELATIVE}")
        if values.get("WAVE_CHRONO") and not (HERE / "profiles" / "16x9" / "chrono_templates.npz").is_file():
            wrong("WAVE_CHRONO", "missing Chrono Rush recognition bundle")
        for target, text in config_tools.problems_for(values, self.labels).items():
            wrong(target, text)
        if bad:
            self.tabs.select(bad[0].tab)
            self.lbl_saved.configure(text="Fix the fields marked in red", foreground=RED)
            return None
        return values

    def save(self):
        """Write the changed fields to settings.py -> True if all is saved."""
        self.cancel_capture()
        if self.settings_error:
            messagebox.showerror(TITLE, f"{settings_file.PATH.name} can't be read, so nothing can be saved:\n\n"
                                        f"{self.settings_error}")
            return False
        values = self._check_fields()
        if values is None:
            return False
        changes = {t: v for t, v in values.items() if v != self.fields[t].loaded}
        if changes and not self.backed_up:         # the first changed Save of this window keeps the file as it was
            try:
                kept = config_tools.make_backup("save")
            except config_tools.BackupError as e:
                messagebox.showerror(TITLE, f"Nothing was saved: {e}.\n\nThe settings file is unchanged.")
                return False
            self.backed_up = True
            self._say(f"Backed up the settings before the first change: {kept.name}\n")
        try:
            if changes:
                if settings_file.mtime() != self.loaded_mtime:
                    self._say(f"{settings_file.PATH.name} had been changed outside the window: those changes "
                              "are kept too.\n")
                settings_file.save(changes)
                log("settings saved: " + ", ".join(
                    f"{t[0]}[{t[1]!r}]" if isinstance(t, tuple) else t for t in changes) + " changed")
        except (settings_file.SettingsError, OSError) as e:
            messagebox.showerror(TITLE, f"Couldn't save: {e}")
            return False
        self.reload_settings()
        return not self.settings_error

    def undo(self):
        self.cancel_capture()
        self.layout_key = None             # rebuild from the file as it is
        self.reload_settings()

    # ── the Configuration tab ───────────────────────────────────────────────
    def _text_box(self, parent, height):
        """A read-only text area that asks for no width of its own (the layout rule) and a fixed height."""
        box = tk.Text(parent, width=1, height=height, wrap="word", relief="solid", borderwidth=1, state="disabled",
                      font=("Segoe UI", 9), background=ttk.Style().lookup("TEntry", "fieldbackground") or "white")
        return box

    @staticmethod
    def _fill(box, text):
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("end", text)
        box.configure(state="disabled")

    def _build_config_tab(self):
        tab, pad = self.cfg_tab.inner, self.pad
        box = self._box(self.cfg_tab, "This candidate")
        self.lbl_identity = self._wrap(ttk.Label(box, justify="left", width=1, text=self.install.detail() or self.install.headline()))
        self.lbl_identity.grid(row=0, column=0, columnspan=3, sticky="ew")
        box = self._box(self.cfg_tab, "Settings file")
        self.lbl_cfg_state = self._wrap(ttk.Label(box, justify="left", width=1))
        self.lbl_cfg_state.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.cfg_diff = self._text_box(box, 9)
        self.cfg_diff.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(pad // 2, 0))
        box = self._box(self.cfg_tab, "Manage")
        self.cfg_buttons = []
        for i, (text, command, tip) in enumerate((
                ("Export...", self.export_settings, "Saves a copy of your saved settings.py wherever you choose."),
                ("Import...", self.import_settings, "Reads a settings.py someone gave you (as data, it is never run), "
                                                    "shows what would change, and applies it only if you agree."),
                ("Restore shipped...", self.restore_shipped, "Puts back the settings this candidate ships, after showing "
                                                             "what changes and keeping a backup."),
                ("Restore a backup...", self.restore_backup, "Chooses one of the automatic backups and applies it the "
                                                            "same way as an import."))):
            b = ttk.Button(box, text=text, command=command)
            b.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, pad // 2), pady=(0, pad // 2))
            b.bind("<Enter>", lambda _e, t=tip: self._help(t), add="+")
            self.cfg_buttons.append(b)
        self.lbl_backups = self._wrap(ttk.Label(box, justify="left", foreground=GREY, width=1))
        self.lbl_backups.grid(row=2, column=0, columnspan=3, sticky="ew")
        ttk.Button(box, text="Open the backups folder",
                   command=lambda: self.open_folder(lambda: config_tools.backup_dir())).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(pad // 2, 0))

    def show_value(self, target, value):
        name = target[0] if isinstance(target, tuple) else target
        if isinstance(value, bool) or value is None:
            return {True: "on", False: "off", None: "-"}[value]
        if name in GAME_KEYS:
            return winapi.pretty_key(value)
        if name.endswith("_KEY") and isinstance(value, int):
            return winapi.key_name(value)
        return value if isinstance(value, str) else number_text(value)

    def name_of(self, target):
        name, key = target if isinstance(target, tuple) else (target, None)
        base = self.labels.get(name) or pretty(name)
        return f"{base}: {key}" if key is not None else base

    def name_with_id(self, target):
        """The readable name and the exact setting identifier, for lists where two settings share a label (Key)."""
        name = target[0] if isinstance(target, tuple) else target
        return f"{self.name_of(target)} ({name})"

    def refresh_config(self):
        """The effective configuration: what is saved, and how it differs from the shipped values."""
        if not hasattr(self, "cfg_diff"):
            return
        if self.settings_error:
            self._set(self.lbl_cfg_state, f"{settings_file.PATH} can't be read: {self.settings_error}")
            self._fill(self.cfg_diff, "")
        else:
            saved = config_tools.flatten(self.settings)
            diff = sorted(config_tools.differing({t: v for t, v in saved.items()
                                                   if (t[0] if isinstance(t, tuple) else t) not in HIDDEN}, self.shipped),
                          key=lambda t: self.name_with_id(t).lower())
            head = (f"Saved settings: {settings_file.PATH}" + "\n" +
                    (f"{len(diff)} of {len(saved)} differ from the values this candidate ships:" if diff else
                     "Every saved setting has the value this candidate ships."))
            self._set(self.lbl_cfg_state, head)
            self._fill(self.cfg_diff, "\n".join(f"{self.name_with_id(t)}: {self.show_value(t, saved[t])}   "
                                              f"(shipped {self.show_value(t, self.shipped[t])})" for t in diff))
        n = len(config_tools.list_backups())
        self._set(self.lbl_backups, f"{n} backup{'s' if n != 1 else ''} kept in {config_tools.backup_dir()} "
                                    f"(the newest {config_tools.KEEP} are kept). A backup is made before the first "
                                    "changed Save of each window session, and before every import or restore.")

    def _locked(self):
        if self.busy():
            messagebox.showinfo(TITLE, "Stop the bot (and close any setup tool) before changing the configuration.")
            return True
        return False

    def _settle_edits(self, what):
        """Unsaved edits are about to be lost or left out: save them, discard them, or stop -> True to go on."""
        if self.settings_error or not any(f.changed() for f in self.fields.values()):
            return True
        answer = messagebox.askyesnocancel(TITLE, f"You have edits that are not saved yet.\n\nYes: save them first."
                                                  f"\nNo: {what} without them (they are discarded).\nCancel: stop.")
        if answer is None:
            return False
        return self.save() if answer else True

    def export_settings(self):
        if self._locked() or not self._settle_edits("export the saved settings"):
            return
        dest = filedialog.asksaveasfilename(title="Export the settings to", parent=self.root, defaultextension=".py",
                                            initialfile="settings_export.py", filetypes=[("settings.py", "*.py")])
        if not dest:
            return
        try:
            config_tools.export_to(dest)
        except settings_file.SettingsError as e:
            messagebox.showerror(TITLE, f"Couldn't export: {e}")
            return
        self._say(f"Exported the saved settings to {dest}.\n")

    def _apply_plan(self, plan, reason, title, intro, ok_text):
        dialog = PlanDialog(self, title, intro, plan, ok_text, self.name_with_id)
        self.root.wait_window(dialog)
        if not dialog.result:
            return False
        try:
            backup = config_tools.apply_changes(plan, reason)
        except config_tools.BackupError as e:
            messagebox.showerror(TITLE, f"Nothing was changed: {e}.\n\nA backup is required before settings are replaced.")
            return False
        except (settings_file.SettingsError, OSError) as e:
            messagebox.showerror(TITLE, f"Nothing was changed: {e}")
            return False
        self.layout_key = None
        self.reload_settings()
        self._say(f"{title}: {len(plan.changes)} setting(s) changed. The previous file is kept as {backup.name}.\n")
        log(f"settings {reason}: {len(plan.changes)} changed; backup {backup.name}")
        return True

    def _import_from(self, path, reason, title, ok_text):
        plan = config_tools.plan_import(path)
        if plan.ok and not plan.changes:
            messagebox.showinfo(TITLE, "Nothing would change: every setting in that file already has this value.")
            return False
        return self._apply_plan(plan, reason, title, f"{path}\n\nThis is what applying it would change in your "
                                f"saved settings. A backup of the current file is made first. Nothing is written "
                                f"until you press {ok_text}.", ok_text)

    def import_settings(self):
        if self._locked() or not self._settle_edits("import"):
            return
        path = filedialog.askopenfilename(title="A settings.py to import", parent=self.root,
                                          filetypes=[("settings.py", "*.py"), ("All files", "*.*")])
        if path:
            self._import_from(path, "import", "Import settings", "Import")

    def restore_backup(self):
        if self._locked() or not self._settle_edits("restore"):
            return
        folder = config_tools.backup_dir()
        if not config_tools.list_backups():
            messagebox.showinfo(TITLE, f"There are no backups yet in {folder}.")
            return
        path = filedialog.askopenfilename(title="A backup to restore", parent=self.root, initialdir=str(folder),
                                          filetypes=[("Backups", "*.py")])
        if path:
            self._import_from(path, "restore-backup", "Restore a backup", "Restore")

    def restore_shipped(self):
        if self._locked() or not self._settle_edits("restore"):
            return
        plan = config_tools.plan_restore_shipped()
        if plan.ok and not plan.changes:
            messagebox.showinfo(TITLE, "Your saved settings already match the shipped ones.")
            return
        if not plan.ok:
            messagebox.showerror(TITLE, "Can't restore: " + "; ".join(plan.errors))
            return
        who = self.install.candidate or "this build"
        dialog = PlanDialog(self, "Restore shipped settings",
                            f"This puts back the settings {who} ships. {len(plan.changes)} setting(s) change; "
                            f"the file is replaced by the shipped copy (your own comments in it go too). "
                            f"A backup of the current file is made first.", plan, "Restore", self.name_with_id)
        self.root.wait_window(dialog)
        if not dialog.result:
            return
        try:
            backup = config_tools.restore_shipped()
        except config_tools.BackupError as e:
            messagebox.showerror(TITLE, f"Nothing was changed: {e}.\n\nA backup is required before settings are replaced.")
            return
        except (settings_file.SettingsError, OSError) as e:
            messagebox.showerror(TITLE, f"Nothing was changed: {e}")
            return
        self.layout_key = None
        self.reload_settings()
        self._say(f"Shipped settings restored ({len(plan.changes)} changed). The previous file is kept as {backup.name}.\n")
        log(f"settings restore-shipped: {len(plan.changes)} changed; backup {backup.name}")

    # ── folders ─────────────────────────────────────────────────────────────
    def latest_folder(self):
        return session_info.find_latest(self.debug_dir)

    def open_folder(self, where):
        path = where()
        if path is None or not Path(path).exists():
            messagebox.showinfo(TITLE, "That folder doesn't exist yet." if path else "There is no session yet.")
            return
        try:
            os.startfile(path)
        except OSError as e:
            messagebox.showerror(TITLE, f"Couldn't open {path}: {e}")

    # ── the Session tab ─────────────────────────────────────────────────────
    def _build_session_tab(self):
        pad = self.pad
        row = ttk.Frame(self.ses_tab.inner)
        row.pack(fill="x", pady=(0, pad // 2))
        ttk.Button(row, text="Refresh", command=lambda: self.refresh_session(force=True)).pack(side="left")
        ttk.Button(row, text="Open this session's folder",
                   command=lambda: self.open_folder(self.latest_folder)).pack(side="left", padx=(pad // 2, 0))
        self.ses_box = ttk.LabelFrame(self.ses_tab.inner, text="Latest session", padding=pad)
        self.ses_box.pack(fill="x", padx=(0, pad), pady=(0, pad))
        self.ses_box.columnconfigure(1, weight=1)
        self.ses_extra = ttk.LabelFrame(self.ses_tab.inner, text="Timing and retention", padding=pad)
        self.ses_extra.pack(fill="x", padx=(0, pad), pady=(0, pad))
        self.ses_extra.columnconfigure(0, weight=1)

    def refresh_session(self, force=False):
        if not hasattr(self, "ses_box"):
            return
        if not force and self.tabs.select() != str(self.ses_tab):
            return
        folder = self.latest_folder()
        sig = (folder.name if folder else None, self.job == "run")
        if folder:
            for name in ("actions.csv", "timing_record.txt"):
                try:
                    st = (folder / name).stat()
                    sig += (name, st.st_mtime_ns, st.st_size)
                except OSError:
                    sig += (name, None)
        if not force and sig == self.session_sig:
            return
        self.session_sig = sig
        for frame in (self.ses_box, self.ses_extra):
            for w in frame.winfo_children():
                w.destroy()
        pad = self.pad
        self.ses_extra.pack_forget()
        if folder is not None:
            self.ses_extra.pack(fill="x", padx=(0, pad), pady=(0, pad))
        if folder is None:
            self._wrap(ttk.Label(self.ses_box, justify="left", width=1,
                                 text="No session yet: there is no wave_session folder in " + str(self.debug_dir) + ". "
                                      "One is made each time the bot runs.")).grid(row=0, column=0, columnspan=2, sticky="ew")
            return
        info = session_info.read(folder)
        rows = session_info.summary_lines(info)
        for i, (head, text) in enumerate(rows):
            ttk.Label(self.ses_box, text=head, foreground=GREY).grid(row=i, column=0, sticky="nw", padx=(0, pad))
            lbl = ttk.Label(self.ses_box, text=text, justify="left", width=1)
            lbl.grid(row=i, column=1, sticky="ew")
            self._wrap(lbl)
        notes = list(info.notes)
        if self.job == "run":
            notes.insert(0, "The bot is running now: this reads the newest folder as it is. Press Refresh to read it again.")
        if notes:
            lbl = ttk.Label(self.ses_box, text="\n".join("- " + n for n in notes), foreground=AMBER, justify="left", width=1)
            lbl.grid(row=len(rows) + 1, column=0, columnspan=2,
                     sticky="ew", pady=(pad // 2, 0))
            self._wrap(lbl)
        t = info.timing
        if t.get("histogram"):
            top = max(n for _, n in t["histogram"]) or 1
            lines = [f"{label:>8}  {n:>6}  " + "#" * round(24 * n / top) for label, n in t["histogram"]]
            hist = tk.Label(self.ses_extra, text="\n".join(["Time between loop ticks (count):"] + lines), justify="left",
                            anchor="w", font=("Consolas", 9), width=1,
                            background=ttk.Style().lookup("TFrame", "background") or "SystemButtonFace")
            hist.grid(row=0, column=0, sticky="ew")
        elif t:
            self._wrap(ttk.Label(self.ses_extra, text=info.timing_raw, justify="left", width=1)).grid(row=0, column=0, sticky="ew")
        else:
            self._wrap(ttk.Label(self.ses_extra, justify="left", width=1, foreground=GREY,
                                 text="No end-of-session timing summary for this session.")).grid(row=0, column=0, sticky="ew")
        if info.gaps:
            box = self._text_box(self.ses_extra, min(12, 4 * len(info.gaps)))
            box.grid(row=1, column=0, sticky="ew", pady=(pad // 2, 0))
            self._fill(box, "\n".join(info.gaps))

    # ── profile, game and the smelt group ───────────────────────────────────
    def _refresh_profile(self, force=False, area=None):
        """The profile the bot would use now (by the game window's size, else the main monitor's). area: the
        game window's, if just looked up (looking it up walks every window while the game isn't running)."""
        area = area if area is not None else winapi.game_area()
        size = tuple(area[2:]) if area else winapi.screen_metrics()
        if not force and size == self.profile_size:
            return
        self.profile_size = size
        try:
            self.profile = profiles.choose(self.profile_name, size).fit(size)
            self.profile_text = f"Profile: {self.profile}"
        except SystemExit as e:
            self.profile = None
            first = str(e.code).split("\n")[0]
            self.profile_text = f"Profile: none for this {size[0]}x{size[1]} screen. {first}"
        self._refresh_smelt()

    def _refresh_smelt(self):
        """The smelt group: greyed out, with a note saying why, when the profile in use has no storage-full
        routine (read from its profile.json as it is now: a routine may have just been recorded). A routine
        that types a rating of its own instead of {SMELT_RATING} (an older profile) gets a note too."""
        p = None
        if self.profile:
            try:
                p = profiles.Profile(self.profile.name)
            except SystemExit:             # profile.json can't be read right now: keep what was read before
                p = self.profile.original
        steps = p.routines.get(ROUTINE) if p else None
        self.has_routine = bool(steps)
        own = next((s["type"] for s in steps or [] if "type" in s and "{SMELT_RATING}" not in s["type"]), None)
        lbl = getattr(self, "lbl_smelt", None)
        if lbl is not None and lbl.winfo_exists():
            if not p:
                text = "There's no profile for this screen yet, so nothing is smelted."
            elif not steps:
                text = (f"Profile {p.name} has no storage-full routine yet, so full gear storage isn't handled on "
                        "this screen: One more round just keeps being clicked. Record it with Setup tools, "
                        "Record the storage-full routine.")
            elif own:
                text = (f"Profile {p.name}'s routine types {own} itself, so the rating above isn't used on this "
                        "screen. To use it, put {SMELT_RATING} in that step of its profile.json.")
            else:
                text = ""
            lbl.configure(text=text)
            if text:
                lbl.grid()
            else:
                lbl.grid_remove()          # no empty row under the fields
        self._controls(force=True)

    def _game_line(self, area=None):
        if not (cfg.GAME_TITLE or cfg.GAME_CLASS):
            text = "Game: not looked for (GAME_TITLE and GAME_CLASS are empty), so the main monitor is watched"
        else:
            area = area if area is not None else winapi.game_area()
            if area:
                text = f"Game: found, {area[2]}x{area[3]}, " + (
                    "the front window" if winapi.game_in_front() else "not the front window")
            else:
                text = "Game: not found (not running, or minimised)"
        self._set(self.lbl_game, text)

    # ── jobs: run, key test, check ──────────────────────────────────────────
    def busy(self):
        return self.job is not None or self.child_open()

    def child_open(self):
        return self.child is not None and self.child.poll() is None

    def _apply(self):
        """Save, and make sure the settings module holds the file's values -> True to go ahead."""
        if self.busy():
            return False
        return self.save()

    def _work(self, job, fn):
        self.job = job
        self._controls(force=True)

        def go():
            try:
                fn()
            except SystemExit as e:
                if e.code not in (None, 0):
                    log(str(e.code))
                    self.events.put(("error", str(e.code)))
            except inputs.FailSafeException:
                log("stopped: the mouse was pushed into the top-left corner (failsafe)")
            except Exception:
                log("something went wrong:\n" + traceback.format_exc())
                self.events.put(("error", "Something went wrong: " + traceback.format_exc().strip().splitlines()[-1]
                                 + "\n\nThe details are in the log and bot.log."))
            finally:
                self.events.put(("done", job))

        threading.Thread(target=go, name=job, daemon=True).start()

    def start(self):
        if not self._apply():
            return
        self.keys, self.status = winapi.Hotkeys(), bot.Status()
        self._say("Starting. Switch to the game: nothing is pressed or clicked while another window is in front.\n")
        self._work("run", lambda: commands.run(self.profile_name, keys=self.keys, status=self.status,
                                               start_delay=0))

    def pause(self):
        if self.job == "run" and self.keys:
            self.keys.toggle_pause()

    def stop(self):
        if self.job == "run" and self.keys and not self.keys.quit:
            self.keys.quit = True
            log("stopping (Stop pressed)")

    def keytest(self):
        if self._apply():
            self._work("keytest", commands.keytest)

    def check(self):
        if self._apply():
            self._work("check", lambda: commands.check(None, self.profile_name))

    def check_shot(self):
        start = self.profile.original.shots_dir if self.profile else HERE
        path = filedialog.askopenfilename(title="A screenshot to score the images on", parent=self.root,
                                          initialdir=str(start if start.exists() else HERE),
                                          filetypes=[("Screenshots", "*.png"), ("All files", "*.*")])
        if path:
            self.launch("check", path)

    def launch(self, *args):
        """A setup tool: the command in its own console window, which waits for Enter at the end (--hold)."""
        if not self._apply():
            if self.child_open():
                messagebox.showinfo(TITLE, "A setup tool is already open. Close its window first.")
            return
        if FROZEN:
            cmd = [str(HERE / "BloodHuntAFK-console.exe")]
        else:
            py = Path(sys.executable)
            if py.name.lower() == "pythonw.exe":
                py = py.with_name("python.exe")
            cmd = [str(py), str(HERE / "BloodHuntAFK.py")]
        cmd += list(args) + (["--profile", self.profile_name] if self.profile_name else []) + ["--hold"]
        try:
            self.child = subprocess.Popen(cmd, cwd=str(HERE), creationflags=subprocess.CREATE_NEW_CONSOLE)
        except OSError as e:
            messagebox.showerror(TITLE, f"Couldn't open it: {e}")
            return
        self.child_what = " ".join(args[:2]) if args[0] == "routine" else args[0]
        self._say(f"Opened {self.child_what} in its own window. The bot's buttons wait until it's closed.\n")
        self._controls(force=True)

    # ── the regular update ──────────────────────────────────────────────────
    def poll(self):
        if self._polling:                  # called again from inside an error box's own loop: the outer
            return                         # call carries on (and schedules the next one) when it closes
        self._polling = True
        try:
            self._drain()
            if self.closing and not self.job:
                self.root.destroy()        # the run has stopped: now the window can close
                return
            now = time.monotonic()
            if now - self.last_slow >= 1.0:
                self.last_slow = now
                self._slow()
            self._status_lines()
            self._controls()
            self.root.after(POLL_MS, self.poll)
        except Exception:
            error = traceback.format_exc()
            if error != self._last_error:  # log it once, not on every poll while it keeps happening
                self._last_error = error
                log("window error:\n" + error)
            self.root.after(POLL_MS, self.poll)
        finally:
            self._polling = False

    def _drain(self):
        text, errors = [], []
        while True:
            try:
                kind, data = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "text":
                text.append(data)
            elif kind == "error":
                errors.append(data)
            elif kind == "done":
                self.job = None
                if not self.closing:
                    self._refresh_profile(force=True)
                    self._controls(force=True)
                    self.refresh_session(force=True)
        if text:
            self._say("".join(text))
        for e in errors:
            if not self.closing:
                messagebox.showerror(TITLE, e)

    def _slow(self):
        """Once a second: the game, the profile, a child window closing, settings.py changed by hand."""
        area = winapi.game_area() or ()    # () = looked, not found (None would mean "look it up")
        self._game_line(area)
        if self.child is not None and not self.child_open():
            self.child = None
            self._say(f"The {self.child_what} window is closed.\n")
            self._refresh_profile(force=True, area=area)
            self._controls(force=True)
        if self.busy():
            return
        self._refresh_profile(area=area)
        if settings_file.mtime() != self.loaded_mtime:
            if any(f.changed() for f in self.fields.values()):
                if not self.disk_warned:
                    self.disk_warned = True
                    self.lbl_saved.configure(text=f"{settings_file.PATH.name} was changed outside the window. "
                                                  "Save keeps those changes and yours.", foreground=RED)
            else:
                self.reload_settings()
                self._say(f"{settings_file.PATH.name} was changed outside the window, so it was read again.\n")

    def _set(self, widget, text, **kw):
        if self._shown.get(widget) != (text, kw):
            self._shown[widget] = (text, kw)
            widget.configure(text=text, **kw)

    def _status_lines(self):
        if self.job == "run" and self.status and self.keys:
            st, keys = self.status, self.keys
            if keys.paused:
                text = f"Paused. {winapi.key_name(cfg.PAUSE_KEY)} or Resume carries on."
            else:
                text = f"Running: {st.state}"
                if st.next_f is not None:
                    text += f". Next {winapi.pretty_key(cfg.ABILITY_KEY)} in {max(0, st.next_f - time.monotonic()):.0f} s"
            self._set(self.lbl_bot, text, foreground="")
            self._set(self.lbl_profile, f"Profile: {st.profile}" if st.profile else self.profile_text)
            s = dict(st.stats)             # a copy: the bot's thread may add a key meanwhile
            clicks = sum(v for k, v in s.items() if k.startswith("click"))
            routines = sum(v for k, v in s.items() if k.endswith(" routines"))
            mins = int((time.monotonic() - st.started) // 60) if st.started else 0
            self._set(self.lbl_counts, f"Matches {s.get('matches', 0)}   "
                                       f"{winapi.pretty_key(cfg.ABILITY_KEY)} {s.get('F presses', 0)}   "
                                       f"{winapi.pretty_key(cfg.HEAL_KEY)} {s.get('X presses', 0)}   Clicks {clicks}   "
                                       f"Smelts {routines}   Chrono claims {s.get('chrono claims', 0)}   "
                                       f"Running for {mins // 60} h {mins % 60:02d} min")
            return
        if self.job == "keytest":
            text = "Key test: switch to the game now (in a match, somewhere safe)."
        elif self.job == "check":
            text = "Checking the screen: switch to the game now."
        elif self.child_open():
            text = f"Setup tool open ({self.child_what}). Close its window to use the bot again."
        elif self.settings_error:
            text = f"Can't start: {settings_file.PATH.name} can't be read."
        else:
            text = "Stopped"
        self._set(self.lbl_bot, text, foreground=RED if self.settings_error else "")
        self._set(self.lbl_profile, self.profile_text)
        if not self.job:
            self._set(self.lbl_counts, "")

    def _controls(self, force=False):
        running = self.job == "run"
        busy = self.busy()
        paused = bool(running and self.keys and self.keys.paused)
        sig = (running, busy, paused, bool(self.settings_error), self.has_routine, len(self.fields),
               cfg.PAUSE_KEY, cfg.QUIT_KEY)
        if not force and sig == getattr(self, "_ctl_sig", None):
            return
        self._ctl_sig = sig

        def on(widget, ok):
            widget.state(["!disabled"] if ok else ["disabled"])

        on(self.btn_start, not busy and not self.settings_error)
        on(self.btn_pause, running)
        on(self.btn_stop, running)
        self.btn_pause.configure(text=f"{'Resume' if paused else 'Pause'} ({winapi.key_name(cfg.PAUSE_KEY)})")
        self.btn_stop.configure(text=f"Stop ({winapi.key_name(cfg.QUIT_KEY)})")
        for b in (self.btn_keytest, self.btn_check, self.btn_setup):
            on(b, not busy and not self.settings_error)
        on(self.btn_folders, True)
        on(self.btn_save, not busy)
        on(self.btn_undo, not busy)
        for b in self.cfg_buttons:
            on(b, not busy)
        for target, f in self.fields.items():
            f.enable(not busy and (self.has_routine or target not in SMELT_FIELDS))

    def _say(self, text):
        """Add text to the log box (not to bot.log: log() does both)."""
        box = self.logbox
        at_end = box.yview()[1] >= 0.999
        box.configure(state="normal")
        box.insert("end", text)
        lines = int(box.index("end-1c").split(".")[0])
        if lines > LOG_LINES:
            box.delete("1.0", f"{lines - LOG_LINES}.0")
        box.configure(state="disabled")
        if at_end:
            box.see("end")

    def on_close(self):
        self.cancel_capture()
        if self.job == "run":
            if not messagebox.askyesno(TITLE, "The bot is running. Stop it and close the window?"):
                return
            self.stop()
        elif self.job:
            self._say("Closing when the key test / check is done.\n")   # it takes a few seconds
        elif any(f.changed() for f in self.fields.values()):
            answer = messagebox.askyesnocancel(TITLE, "Save your changes to the settings first?")
            if answer is None or (answer and not self.save()):
                return
        self.closing = True
        if not self.job:
            self.root.destroy()
        # else: poll() closes the window once the run has stopped

    def selftest(self):
        """For build checks (BLOODHUNT_GUI_SELFTEST): what the window built -> a line of text. Raises if the
        configuration tools, the session reader or the candidate identity don't work in this build."""
        tabs = [self.tabs.tab(i, "text") for i in range(self.tabs.index("end"))]
        if tabs != ["Settings", "Experimental", "Advanced", "Configuration", "Session"]:
            raise RuntimeError(f"unexpected tabs {tabs}")
        return (f"OK: {len(self.fields)} fields, tabs {'/'.join(tabs)}, settings from {settings_file.PATH}, "
                f"{self.profile_text}; {self._shown.get(self.lbl_game, ('', {}))[0]}; "
                f"{self.install.headline()}; {config_selfcheck()}")


def config_selfcheck():
    """Exercise the configuration tools on temporary copies (never the real settings): backup, validated import,
    restore of the shipped copy, export, a file that must be parsed and not run, and the session reader."""
    import csv
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        source = settings_file.BUILT_IN if settings_file.BUILT_IN.exists() else settings_file.PATH
        current = root / "settings.py"
        shutil.copyfile(source, current)
        original = current.read_bytes()
        config_tools.make_backup("selfcheck", current)
        other = root / "other.py"
        other.write_bytes(original)
        wanted = (config_tools.flatten(settings_file.read(current)[1])["F_COOLDOWN"] or 0) + 1
        settings_file.save({"F_COOLDOWN": wanted}, other)
        plan = config_tools.plan_import(other, current)
        if not plan.ok or set(plan.changes) != {"F_COOLDOWN"}:
            raise RuntimeError(f"import plan wrong: {plan.errors} {list(plan.changes)}")
        config_tools.apply_changes(plan, "import", current)
        if config_tools.flatten(settings_file.read(current)[1])["F_COOLDOWN"] != wanted or len(config_tools.list_backups(current)) < 2:
            raise RuntimeError("import did not apply or did not back up")
        marker = root / "ran.txt"
        evil = root / "evil.py"
        evil.write_bytes(original + f"{chr(10)}open({str(marker)!r}, 'w').write('x'){chr(10)}".encode())
        if config_tools.plan_import(evil, current).ok or marker.exists():
            raise RuntimeError("a file with code was not refused")
        if settings_file.BUILT_IN.exists():
            config_tools.restore_shipped(path=current)
            if current.read_bytes() != settings_file.BUILT_IN.read_bytes():
                raise RuntimeError("restore did not put the shipped copy back")
        exported = config_tools.export_to(root / "out.py", current)
        if exported.read_bytes() != current.read_bytes():
            raise RuntimeError("export differs")
        debug = root / "debug" / "wave_session_20260101_000000_000"
        debug.mkdir(parents=True)
        with (debug / "actions.csv").open("w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["seconds", "match", "intent", "status", "details"])
            writer.writerow(["1", "1", "", "terminated", "ABORTED: operator stop."])
        info = session_info.read(session_info.find_latest(root / "debug"))
        if info.end_text != "ABORTED: operator stop.":
            raise RuntimeError("session reader failed")
    return "configuration tools OK (backup, import, restore, export, refusal, session reader)"


def main(profile_name=None):
    """Open the window. --profile NAME from the command line picks the profile, as for the commands.
    BLOODHUNT_GUI_SELFTEST=<file>: build the window hidden, write what it built (or the error) to the file,
    and close. Used to check a built exe, which has no console to print to."""
    selftest = os.environ.get("BLOODHUNT_GUI_SELFTEST")
    try:
        root = tk.Tk()
        if selftest:
            root.withdraw()
        root.report_callback_exception = lambda *exc: log(
            "window error:\n" + "".join(traceback.format_exception(*exc)))
        app = App(root, profile_name)
    except Exception:
        if selftest:
            Path(selftest).write_text("FAIL\n" + traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
        raise
    if selftest:
        def finish():
            try:
                app.poll()
                Path(selftest).write_text(app.selftest(), encoding="utf-8")
            except Exception:
                Path(selftest).write_text("FAIL\n" + traceback.format_exc(), encoding="utf-8")
            root.destroy()
        root.after(1500, finish)
    root.mainloop()
