#!/usr/bin/env python3
"""Standalone, read-only diagnostic collector for BloodHuntAFK session records. Standard library only.

It copies NOTHING into the game, the install or the session: it reads an existing session folder and writes one ZIP
archive (plus a SHA-256 checksum file) somewhere else. It starts nothing, sends no input, reads no screen and needs no
administrator rights.

  py -3 scripts\\collect_diagnostics.py --session "C:\\!Games\\BloodHuntAFK-S1b\\debug\\wave_session_20261202_150000_000"
        --install "C:\\!Games\\BloodHuntAFK-S1b" --out "C:\\!Transfer"

Leave out --session to pick the folder in a window (or by typing it). `--latest-in <debug folder>` takes the newest
wave_session_* folder. Add --install to record which candidate produced the session (manifest identifiers, the SHA-256
of its program files and its WAVE_* settings); the install is only read.

What it collects: .csv, .txt, .log and .json files inside the session folder (subfolders included).
What it never collects by default: screenshots and other images, video, archives, programs, anything whose name looks like
a credential or secret (password, token, key, cookie, .env ...), links, files over the size limits, and anything outside
the session folder. It filters by NAME and TYPE; it does not read inside files looking for secrets, so keep the archive
private like the session folder itself.

The archive holds the files under `session/`, plus COLLECTION_MANIFEST.json (what was collected with SHA-256 and size,
what was excluded and why, which expected files are missing, the candidate identifiers) and COLLECTED_README.txt. A
missing expected file is only LISTED; nothing is created to fill the gap. Exit codes: 0 done, 2 bad input, 3 nothing to
collect."""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

VERSION = 1
ALLOWED_SUFFIXES = (".csv", ".txt", ".log", ".json")
REQUIRED = ("samples.csv", "actions.csv")                      # written by every wave-aware session
CONDITIONAL = ("detector_trace.csv", "storage_trace.csv")      # written only when their trigger occurs
SECRET_WORDS = ("password", "passwd", "secret", "token", "credential", "apikey", "api_key", "api-key", "cookie",
                "id_rsa", "private_key", "privatekey", "keychain", "wallet", "session_key", ".env", ".pem", ".pfx", ".ppk")
IMAGE_OR_VIDEO = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff", ".mp4", ".mkv", ".avi", ".webm", ".mov")
ARCHIVES = (".zip", ".7z", ".rar", ".gz", ".tar")
MAX_FILE = 100 * 1024 * 1024
MAX_TOTAL = 250 * 1024 * 1024
_MANIFEST_KEYS = {"source commit": "source_commit", "built from": "built_from", "workflow run": "workflow_run",
                  "built (utc)": "built_utc"}
_SETTING = re.compile(r"^(WAVE_[A-Z0-9_]+)\s*=\s*([^#\r\n]*?)\s*(?:#.*)?$")


class CollectError(Exception):
    pass


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def exclusion_reason(name, suffix, size):
    """Why a file is not collected, or "" when it is. Name and type only; the content is never inspected."""
    lowered = name.lower()
    if any(word in lowered for word in SECRET_WORDS):
        return "credential-like name"
    if suffix in IMAGE_OR_VIDEO:
        return "image or video"
    if suffix in ARCHIVES:
        return "archive"
    if suffix not in ALLOWED_SUFFIXES:
        return "not a log, csv, text or json file"
    if size > MAX_FILE:
        return "over the single-file size limit"
    return ""


def scan(session):
    """(collected, excluded): lists of (relative posix path, size); excluded also carries the reason. Links are skipped."""
    collected, excluded = [], []
    root = str(session)
    for folder, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not os.path.islink(os.path.join(folder, d))
                         and not getattr(os.path, "isjunction", lambda p: False)(os.path.join(folder, d)))
        for name in sorted(files):
            full = os.path.join(folder, name)
            rel = Path(os.path.relpath(full, root)).as_posix()
            if os.path.islink(full):
                excluded.append((rel, 0, "link"))
                continue
            size = os.path.getsize(full)
            reason = exclusion_reason(name, Path(name).suffix.lower(), size)
            (excluded.append((rel, size, reason)) if reason else collected.append((rel, size)))
    return collected, excluded


def candidate_info(install):
    """Identifiers of the candidate that produced the session, read-only. Anything absent is listed under `absent`."""
    info = {"manifest": {}, "file_sha256": {}, "wave_settings": {}, "absent": []}
    if install is None:
        info["absent"].append("no install folder given")
        return info
    install = Path(install)
    manifests = sorted(install.glob("*MANIFEST*.txt"))
    if manifests:
        info["manifest_file"] = manifests[0].name
        for line in manifests[0].read_text(encoding="utf-8", errors="replace").splitlines():
            key, _, value = line.partition(":")
            if key.strip().lower() in _MANIFEST_KEYS and value.strip():
                info["manifest"][_MANIFEST_KEYS[key.strip().lower()]] = value.strip()
    else:
        info["absent"].append("no manifest file in the install (an RC3 install has none)")
    for name in ("BloodHuntAFK.exe", "BloodHuntAFK-console.exe", "settings.py"):
        path = install / name
        if path.is_file():
            info["file_sha256"][name] = sha256_of(path)
        else:
            info["absent"].append(f"{name} not found in the install")
    settings = install / "settings.py"
    if settings.is_file():
        for line in settings.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            found = _SETTING.match(line)
            if found:
                info["wave_settings"][found.group(1)] = found.group(2)
    return info


def latest_session(debug_dir):
    folders = [p for p in Path(debug_dir).glob("wave_session_*") if p.is_dir()]
    if not folders:
        raise CollectError(f"no wave_session_* folder in {debug_dir}")
    return max(folders, key=lambda p: p.name)          # the names start with the date and time


def pick_session():
    """Ask for a session folder: a window when one can be shown, otherwise a typed path."""
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        chosen = filedialog.askdirectory(title="Choose the session folder (wave_session_...)")
        root.destroy()
        if chosen:
            return Path(chosen)
    except Exception:
        pass
    typed = input("Session folder (wave_session_...): ").strip().strip('"')
    if not typed:
        raise CollectError("no session folder chosen")
    return Path(typed)


def _inside(child, parent):
    child, parent = Path(os.path.abspath(child)), Path(os.path.abspath(parent))
    return parent == child or parent in child.parents


def collect(session, out_dir, install=None, expected=REQUIRED, conditional=CONDITIONAL, stamp=None):
    session = Path(session)
    if not session.is_dir():
        raise CollectError(f"not a folder: {session}")
    out_dir = Path(out_dir)
    for guarded in (session, install):
        if guarded is not None and _inside(out_dir, guarded):
            raise CollectError("the output folder must be outside the session and install folders (they are never written to)")
    collected, excluded = scan(session)
    if not collected:
        raise CollectError("nothing to collect: no .csv, .txt, .log or .json file in the session folder")
    total = sum(size for _, size in collected)
    if total > MAX_TOTAL:
        raise CollectError(f"the collectable files total {total} bytes, over the {MAX_TOTAL} limit")
    present = {Path(rel).as_posix() for rel, _ in collected}
    top = {rel for rel in present if "/" not in rel}
    before = {rel: sha256_of(session / rel) for rel, _ in collected}
    stamp = stamp or datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    name = f"diag_{session.name}_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"{name}.zip"
    if zip_path.exists():
        raise CollectError(f"{zip_path.name} already exists; nothing was overwritten")
    manifest = {
        "tool": "collect_diagnostics", "version": VERSION, "created_utc": stamp, "session_folder": session.name,
        "candidate": candidate_info(install),
        "collected": [{"path": rel, "bytes": size, "sha256": before[rel]} for rel, size in collected],
        "excluded": [{"path": rel, "bytes": size, "reason": reason} for rel, size, reason in excluded],
        "expected_missing": [n for n in expected if n not in top],
        "conditional_not_present": [n for n in conditional if n not in top],
    }
    readme = ("Diagnostic files copied read-only from one BloodHuntAFK session folder.\n"
              "COLLECTION_MANIFEST.json lists every file with its SHA-256, what was left out and why, and which expected\n"
              "files were missing (missing files are listed, never created). Images, video, archives and credential-like\n"
              "names are excluded by default. Keep this archive private.\n")
    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for rel, _ in collected:
                archive.write(session / rel, f"session/{rel}")
            archive.writestr("COLLECTION_MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True))
            archive.writestr("COLLECTED_README.txt", readme)
    except Exception:
        zip_path.unlink(missing_ok=True)
        raise
    after = {rel: sha256_of(session / rel) for rel, _ in collected}
    if after != before:
        zip_path.unlink(missing_ok=True)
        raise CollectError("a session file changed while it was being collected; the archive was discarded")
    digest = sha256_of(zip_path)
    sidecar = out_dir / f"{zip_path.name}.sha256"
    with open(sidecar, "w", encoding="utf-8", newline="\n") as handle:      # LF only, so sha256sum -c accepts it too
        handle.write(f"{digest}  {zip_path.name}\n")
    return {"zip": zip_path, "sha256_file": sidecar, "sha256": digest, "manifest": manifest}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Collect a BloodHuntAFK session's logs into a ZIP (read-only).")
    parser.add_argument("--session", help="the session folder (wave_session_...); omit to choose it in a window")
    parser.add_argument("--latest-in", metavar="DEBUG_FOLDER", help="use the newest wave_session_* folder in this debug folder")
    parser.add_argument("--install", help="the candidate's install folder, read to record its identifiers")
    parser.add_argument("--out", default="collected", help="where to write the archive (never inside the session or install)")
    args = parser.parse_args(argv)
    try:
        if args.session and args.latest_in:
            raise CollectError("give --session or --latest-in, not both")
        session = Path(args.session) if args.session else latest_session(args.latest_in) if args.latest_in else pick_session()
        result = collect(session, args.out, install=args.install)
    except CollectError as exc:
        print(f"collect_diagnostics: {exc}", file=sys.stderr)
        return 3 if str(exc).startswith("nothing to collect") else 2
    manifest = result["manifest"]
    print(f"Archive : {result['zip']}")
    print(f"SHA-256 : {result['sha256']}  (also in {result['sha256_file'].name})")
    print(f"Collected {len(manifest['collected'])} file(s); left out {len(manifest['excluded'])}.")
    if manifest["expected_missing"]:
        print("Expected but missing (not created):", ", ".join(manifest["expected_missing"]))
    if manifest["conditional_not_present"]:
        print("Not present (written only when their trigger occurs):", ", ".join(manifest["conditional_not_present"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
