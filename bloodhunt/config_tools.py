"""Configuration management for the window (A13): differences from the shipped settings, backups, validated
import, export and restore. Pure file logic: no Tk, no game, no runtime. Everything goes through settings_file,
so a settings file is only ever PARSED (ast.literal_eval), never run, and a value is written by the same
changed-values-only `save`, which keeps comments, spacing, BOM and line endings.

Rules held here (the A13 requirements):
  * an import is parsed as data, previewed (plan_import) and only then applied (apply_changes);
  * the whole proposed configuration is checked before anything is written (problems_for, then a dry run of the
    write on a temporary copy);
  * a backup of the current file comes first, and if it can't be made the replacement does not happen;
  * the backups beside the settings file are pruned to the newest KEEP, touching only files named like ours.
"""
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import settings_file
from .settings_file import SettingsError

KEEP = 20
BACKUP_DIR = "settings_backups"
_BACKUP = re.compile(r"settings_\d{8}_\d{6}(?:_\d+)?_[a-z-]+\.py$")

RULES = {                                     # numbers are "0 or more" unless listed here (the window's field rules)
    "ABILITY_PRESSES": {"whole": True, "low": 1},
    "NO_EFFECT_AFTER": {"whole": True},
    "STUCK_SHOTS_MAX": {"whole": True},
    "BACKUP_ROUTINE_AFTER": {"whole": True},
    "MATCH_THRESHOLD": {"high": 1},
    "MATCH_THRESHOLD_SCALED": {"high": 1},
    "CLICK_MIN_CONTRAST": {"high": 1},
    "SCAN_EVERY": {"above": 0},
    "SEARCH_MARGIN": {"whole": True},
    "SMELT_RATING": {"whole": True},
}
HOTKEYS = ("PAUSE_KEY", "QUIT_KEY", "UNDO_KEY")


class BackupError(Exception):
    """A required backup could not be made; the replacement it protects must not happen."""


# ── values ───────────────────────────────────────────────────────────────────
def flatten(settings):
    """{name: Setting} -> {target: value}; a {...} contributes one (name, key) target per entry."""
    out = {}
    for name, s in settings.items():
        if isinstance(s.value, dict):
            for key, (value, _) in s.entries.items():
                out[(name, key)] = value
        else:
            out[name] = s.value
    return out


def shipped_values():
    """The values of the settings this installed candidate ships: its built-in copy of settings.py (the exe's own
    copy when frozen), else the defaults of the code. Parsed as data."""
    if settings_file.BUILT_IN.exists():
        try:
            return flatten(settings_file.read(settings_file.BUILT_IN)[1])
        except SettingsError:
            pass
    out = {}
    for name, value in settings_file.DEFAULTS.items():
        if isinstance(value, dict):
            out.update({(name, k): v for k, v in value.items()})
        else:
            out[name] = value
    return out


def same(a, b):
    return a == b and (type(a) is bool) == (type(b) is bool)


def differing(values, shipped):
    """Targets whose value differs from the shipped one. A setting the shipped copy doesn't have is not a difference
    (an older or newer file: nothing to compare)."""
    return {t for t, v in values.items() if t in shipped and not same(v, shipped[t])}


def problems_for(values, labels=None):
    """Whole-configuration checks that don't need the screen: {target: text}. The same rules the window applies to a
    field (RULES, hotkey clashes, ability/heal key, F timing, Chrono needs wave-aware)."""
    bad = {}
    for target, v in values.items():
        name = target[0] if isinstance(target, tuple) else target
        r = RULES.get(name)
        if r and isinstance(v, (int, float)) and not isinstance(v, bool):
            if r.get("whole") and not float(v).is_integer():
                bad[target] = "a whole number"
            elif v < r.get("low", 0):
                bad[target] = f"{r.get('low', 0)} or more"
            elif "above" in r and v <= r["above"]:
                bad[target] = f"more than {r['above']}"
            elif "high" in r and v > r["high"]:
                bad[target] = f"{r['high']} at most"
        elif r is None and isinstance(v, (int, float)) and not isinstance(v, bool) and v < 0:
            bad[target] = "0 or more"
    f = values.get
    if isinstance(f("F_DURATION"), (int, float)) and isinstance(f("F_COOLDOWN"), (int, float)) \
            and f("F_DURATION") + f("F_COOLDOWN") <= 0:
        bad["F_COOLDOWN"] = "lasts + cooldown must be more than 0"
    if f("ABILITY_KEY") and f("ABILITY_KEY") == f("HEAL_KEY"):
        bad["HEAL_KEY"] = "the same key as the ability"
    if f("WAVE_CHRONO") and not f("WAVE_AWARE"):
        bad["WAVE_CHRONO"] = "requires wave-aware mode"
    if f("WAVE_AWARE") and not f("WAVE_AUTHORIZED_TEST"):
        bad["WAVE_AUTHORIZED_TEST"] = "authorization required"
    from . import winapi
    pressed = {winapi.NAME_VKS.get(f(k) or "") for k in ("ABILITY_KEY", "HEAL_KEY")} | {0x20} | set(range(0x30, 0x3A))
    seen = {}
    for k in HOTKEYS:
        vk = f(k)
        if isinstance(vk, int) and not isinstance(vk, bool):
            if f("WAVE_CHRONO") and vk == 0x1B:
                bad[k] = "Chrono Rush uses Escape"
            if vk in pressed:
                bad.setdefault(k, "the bot presses this key itself")
            elif vk in seen:
                bad.setdefault(k, f"already used for {(labels or {}).get(seen[vk], seen[vk]).lower()}")
            seen.setdefault(vk, k)
    return bad


# Experimental settings that need others switched on (advisory only: the window never blocks on these).
EXPERIMENT_NEEDS = {
    "WAVE_STARTUP_ADOPT": ("WAVE_AWARE",), "WAVE_DEFEAT": ("WAVE_AWARE",),
    "WAVE_STARTUP_ADVANCE": ("WAVE_AWARE", "WAVE_STARTUP_ADOPT"), "WAVE_STARTUP_HERO": ("WAVE_AWARE", "WAVE_STARTUP_ADOPT"),
    "WAVE_ARCANA_OBSERVE": ("WAVE_AWARE",), "WAVE_ARCANA_PLAN": ("WAVE_AWARE", "WAVE_ARCANA_OBSERVE"),
    "WAVE_ARCANA_BUY": ("WAVE_AWARE", "WAVE_ARCANA_OBSERVE"), "WAVE_BOSS_PHASE": ("WAVE_AWARE",),
    "WAVE_CHRONO_LOBBY_SMELT": ("WAVE_CHRONO", "RUN_ROUTINES"),
}


def advisories(values):
    """[(flag, needed setting)] for every experimental flag that is on while something it needs is off. Advice only."""
    return [(flag, need) for flag, needs in EXPERIMENT_NEEDS.items() if values.get(flag)
            for need in needs if not values.get(need)]


# ── backups ──────────────────────────────────────────────────────────────────
def backup_dir(path=None):
    return Path(path or settings_file.PATH).parent / BACKUP_DIR


def list_backups(path=None):
    """Our backup files, newest first."""
    folder = backup_dir(path)
    try:
        files = [p for p in folder.iterdir() if p.is_file() and _BACKUP.fullmatch(p.name)]
    except OSError:
        return []
    return sorted(files, key=lambda p: p.name, reverse=True)


def make_backup(reason, path=None, keep=KEEP, now=None):
    """Copy the settings file into settings_backups/ and prune to the newest `keep`. -> the backup's path.
    Raises BackupError (and leaves nothing half-written) if the copy can't be made and verified."""
    path = Path(path or settings_file.PATH)
    reason = re.sub(r"[^a-z-]+", "-", reason.lower()).strip("-") or "backup"
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    folder = backup_dir(path)
    tmp = None
    try:
        data = path.read_bytes()
        folder.mkdir(exist_ok=True)
        target, n = folder / f"settings_{stamp}_{reason}.py", 1
        while target.exists():
            n += 1
            target = folder / f"settings_{stamp}_{n}_{reason}.py"
        with tempfile.NamedTemporaryFile(dir=folder, suffix=".tmp", delete=False) as handle:
            tmp = Path(handle.name)
            handle.write(data)
        if tmp.read_bytes() != data:
            raise OSError("the copy differs from the original")
        os.replace(tmp, target)
        tmp = None
    except OSError as exc:
        raise BackupError(f"the backup could not be made ({exc})") from None
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    for old in list_backups(path)[keep:]:
        try:
            old.unlink()
        except OSError:
            pass
    return target


# ── import / restore ─────────────────────────────────────────────────────────
@dataclass
class Plan:
    """What applying a settings file would do. `errors` non-empty means it can't be applied at all."""
    source: str = ""
    changes: dict = field(default_factory=dict)       # target -> (old value, new value)
    same_count: int = 0
    unknown: list = field(default_factory=list)       # names/keys in the file that this build doesn't have
    missing: list = field(default_factory=list)       # settings this file doesn't mention (kept as they are)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors

    @property
    def values(self):
        return {t: new for t, (_, new) in self.changes.items()}


def label(target):
    return f"{target[0]}[{target[1]!r}]" if isinstance(target, tuple) else target


def plan_import(source, current=None):
    """Read `source` (a settings file, parsed as data, never run) and work out what it would change in `current`
    (default: the saved settings). Nothing is written. Errors name the line."""
    plan = Plan(source=str(source))
    try:
        _, theirs = settings_file.read(source)
        _, mine = settings_file.read(current)
    except SettingsError as exc:
        plan.errors.append(str(exc))
        return plan
    their_values, my_values = flatten(theirs), flatten(mine)
    for target, value in their_values.items():
        if target not in my_values:
            name = target[0] if isinstance(target, tuple) else target
            if name in settings_file.DEFAULTS:
                plan.warnings.append(f"{label(target)} is not in your saved settings file, so it is skipped")
            else:
                plan.unknown.append(label(target))
            continue
        if same(my_values[target], value):
            plan.same_count += 1
        else:
            plan.changes[target] = (my_values[target], value)
    plan.missing = [label(t) for t in my_values if t not in their_values]
    proposed = {**my_values, **plan.values}
    for target, text in problems_for(proposed).items():
        if target in plan.changes or target in _touching(plan):
            plan.errors.append(f"{label(target)}: {text}")
    return plan


def _touching(plan):
    """Targets whose cross-check involves a changed setting (so a clash the import creates is reported)."""
    names = {t[0] if isinstance(t, tuple) else t for t in plan.changes}
    groups = [{"F_DURATION", "F_COOLDOWN"}, {"ABILITY_KEY", "HEAL_KEY"}, {"WAVE_CHRONO", "WAVE_AWARE"},
              {"WAVE_AWARE", "WAVE_AUTHORIZED_TEST"}, set(HOTKEYS) | {"WAVE_CHRONO"}]
    return {n for g in groups if g & names for n in g}


def apply_changes(plan, reason, path=None):
    """Apply a plan to the saved settings: dry run on a temporary copy, then the required backup, then the write.
    Returns the backup's path. Raises SettingsError (nothing changed) or BackupError (nothing changed)."""
    path = Path(path or settings_file.PATH)
    if not plan.ok:
        raise SettingsError("; ".join(plan.errors))
    values = plan.values
    if not values:
        raise SettingsError("nothing to change")
    with tempfile.TemporaryDirectory() as scratch:
        probe = Path(scratch) / path.name
        shutil.copyfile(path, probe)
        settings_file.save(values, probe)                   # the whole proposed file must write and read back
        settings_file.read(probe)
    backup = make_backup(reason, path)                      # if this fails, nothing below runs
    try:
        settings_file.save(values, path)
    except (SettingsError, OSError):
        shutil.copyfile(backup, path)                       # put the file back as it was
        raise
    return backup


def plan_restore_shipped(current=None):
    """What putting the shipped settings back would change."""
    shipped = settings_file.BUILT_IN if settings_file.BUILT_IN.exists() else None
    if shipped is None:
        plan = Plan(source="the shipped settings")
        plan.errors.append("this build has no built-in copy of settings.py to restore from")
        return plan
    plan = plan_import(shipped, current)
    plan.source = "the shipped settings"
    return plan


def restore_shipped(reason="restore-shipped", path=None):
    """Replace the settings file with the built-in copy (after the required backup) -> the backup's path.
    The copy is parsed first; a file that can't be read is never put in place."""
    path = Path(path or settings_file.PATH)
    source = settings_file.BUILT_IN
    if not source.exists():
        raise SettingsError("this build has no built-in copy of settings.py to restore from")
    settings_file.read(source)
    backup = make_backup(reason, path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        shutil.copyfile(source, tmp)
        os.replace(tmp, path)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise SettingsError(f"couldn't put the shipped settings back ({exc})") from None
    return backup


def export_to(dest, path=None):
    """Write a copy of the saved settings file to `dest`, after checking it reads. Raises SettingsError."""
    path = Path(path or settings_file.PATH)
    settings_file.read(path)
    try:
        data = path.read_bytes()
        Path(dest).write_bytes(data)
        if Path(dest).read_bytes() != data:
            raise OSError("the copy differs from the original")
    except OSError as exc:
        raise SettingsError(f"couldn't write {dest}: {exc}") from None
    return Path(dest)
