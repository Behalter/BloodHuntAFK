"""Which candidate this is, read from the metadata installed beside it (A13). Pure: it reads text, decides nothing.

A packaged build ships `<NAME>_MANIFEST.txt` (A12_MANIFEST.txt, ...). Nothing here is hardcoded to a candidate: the
name, source commit, branch, workflow run and build time all come from that file. A source checkout has no manifest,
and says so instead of guessing.
"""
import re
from dataclasses import dataclass
from pathlib import Path

_FIELDS = {"source commit": "commit", "built from": "branch", "workflow run": "run", "built (utc)": "built"}


@dataclass
class InstallInfo:
    found: bool = False
    candidate: str = ""        # "A12" (from the manifest's file name)
    commit: str = ""
    branch: str = ""
    run: str = ""
    built: str = ""
    manifest: str = ""         # the manifest's file name
    note: str = ""             # why not found / what is missing

    @property
    def short_commit(self):
        return self.commit[:7]

    def headline(self):
        if not self.found:
            return self.note or "Candidate: not identified"
        parts = [self.candidate or "candidate"]
        if self.commit:
            parts.append(f"source {self.short_commit}")
        if self.branch:
            parts.append(self.branch)
        if self.built:
            parts.append(f"built {self.built}")
        return "Candidate: " + ", ".join(parts)

    def detail(self):
        if not self.found:
            return self.note
        rows = [("Candidate", self.candidate), ("Source commit", self.commit), ("Built from", self.branch),
                ("Workflow run", self.run), ("Built (UTC)", self.built), ("Manifest", self.manifest)]
        return "\n".join(f"{k}: {v}" for k, v in rows if v)


def parse_manifest(text, name=""):
    """Manifest text -> InstallInfo. Missing lines leave their field empty; nothing is invented."""
    info = InstallInfo(found=True, manifest=name)
    m = re.match(r"([A-Za-z0-9]+)_MANIFEST\.txt$", name, re.I)
    if m:
        info.candidate = m.group(1).upper()
    for line in text.splitlines()[:40]:
        key, sep, value = line.partition(":")
        attr = _FIELDS.get(key.strip().lower())
        if sep and attr and not getattr(info, attr):
            setattr(info, attr, value.strip())
    if info.run:
        info.run = info.run.split(" (")[0].split(" ")[0] or info.run
    if not (info.commit or info.branch):
        info.note = "the manifest has no source commit or branch line"
    return info


def read(folder):
    """The identity of the build installed in `folder`. Never raises."""
    try:
        files = sorted(Path(folder).glob("*_MANIFEST.txt"))
        if not files:
            return InstallInfo(note="Running from source or without a manifest: the candidate is not identified")
        path = files[-1]
        info = parse_manifest(path.read_bytes().decode("utf-8-sig", errors="replace"), path.name)
        if len(files) > 1:
            info.note = f"{len(files)} manifests found; showing {path.name}"
        return info
    except OSError as exc:
        return InstallInfo(note=f"the manifest can't be read ({type(exc).__name__})")
