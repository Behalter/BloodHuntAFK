"""Synthetic validation of scripts/collect_diagnostics.py, the standalone read-only session collector.
Every file here is made in a temporary folder; no game, no real session, no input."""
import hashlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from scripts import collect_diagnostics as cd


# a marker that cannot occur in the archive's own text (the README says "private"), so the check means something
LINK_TARGET = "LINK-TARGET-CONTENT-9c41"


def make(root, files):
    for rel, data in files.items():
        path = Path(root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def snapshot(root):
    return {p.relative_to(root).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in sorted(Path(root).rglob("*")) if p.is_file()}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.session = self.root / "debug" / "wave_session_20261202_150000_000"
        self.out = self.root / "out"
        make(self.session, {"samples.csv": "a,b\n1,2\n", "actions.csv": "x\n", "notes.txt": "note", "run.log": "log",
                            "meta.json": "{}"})

    def collect(self, **kw):
        kw.setdefault("stamp", "20261202_160000")
        return cd.collect(self.session, self.out, **kw)

    def names(self, result):
        return sorted(zipfile.ZipFile(result["zip"]).namelist())

    def archive_bytes(self, result):
        archive = zipfile.ZipFile(result["zip"])
        return b"".join(archive.read(n) for n in archive.namelist())


class WhatIsCollected(Base):
    def test_csv_log_text_and_json_are_collected_under_session(self):
        names = self.names(self.collect())
        for n in ("session/samples.csv", "session/actions.csv", "session/notes.txt", "session/run.log", "session/meta.json",
                  "COLLECTION_MANIFEST.json", "COLLECTED_README.txt"):
            self.assertIn(n, names)

    def test_subfolders_are_included_for_allowed_types(self):
        make(self.session, {"extra/deep/trace.csv": "t\n"})
        self.assertIn("session/extra/deep/trace.csv", self.names(self.collect()))

    def test_images_video_archives_programs_and_credential_like_names_are_excluded_by_default(self):
        make(self.session, {"shot.png": b"\x89PNG", "clip.mp4": b"\x00", "old.zip": b"PK", "tool.exe": b"MZ", "run.py": "x",
                            "api_token.txt": "secret", "my password list.csv": "p", "cookies.json": "{}", ".env": "K=V",
                            "score_crops/0001.png": b"\x89PNG"})
        result = self.collect()
        names = self.names(result)
        for bad in ("shot.png", "clip.mp4", "old.zip", "tool.exe", "run.py", "api_token.txt", "my password list.csv",
                    "cookies.json", ".env", "score_crops/0001.png"):
            self.assertNotIn(f"session/{bad}", names, bad)
        reasons = {e["path"]: e["reason"] for e in result["manifest"]["excluded"]}
        self.assertEqual(reasons["shot.png"], "image or video")
        self.assertEqual(reasons["old.zip"], "archive")
        self.assertEqual(reasons["api_token.txt"], "credential-like name")
        self.assertEqual(reasons["tool.exe"], "not a log, csv, text or json file")

    def test_a_file_over_the_size_limit_is_excluded_and_named(self):
        make(self.session, {"big.csv": "x" * 20})
        original = cd.MAX_FILE
        cd.MAX_FILE = 10
        self.addCleanup(setattr, cd, "MAX_FILE", original)
        result = self.collect()
        self.assertNotIn("session/big.csv", self.names(result))
        self.assertIn({"path": "big.csv", "bytes": 20, "reason": "over the single-file size limit"}, result["manifest"]["excluded"])

    @unittest.skipUnless(hasattr(os, "symlink"), "no symlink support")
    def test_links_are_never_followed(self):
        outside = self.root / "outside.csv"
        outside.write_text(LINK_TARGET)
        try:
            os.symlink(outside, self.session / "link.csv")
        except OSError:
            self.skipTest("symlinks need privileges here")
        result = self.collect()
        self.assertNotIn("session/link.csv", self.names(result))
        self.assertNotIn(LINK_TARGET.encode(), self.archive_bytes(result))


    def test_a_link_is_excluded_even_where_the_platform_cannot_create_one_here(self):
        make(self.session, {"fakelink.csv": LINK_TARGET})
        original = cd.os.path.islink
        cd.os.path.islink = lambda p: str(p).endswith("fakelink.csv")
        self.addCleanup(setattr, cd.os.path, "islink", original)
        result = self.collect()
        self.assertNotIn("session/fakelink.csv", self.names(result))
        self.assertIn("link", [e["reason"] for e in result["manifest"]["excluded"]])
        self.assertNotIn(LINK_TARGET.encode(), self.archive_bytes(result))


class MissingFiles(Base):
    def test_missing_expected_files_are_listed_and_never_created(self):
        (self.session / "actions.csv").unlink()
        result = self.collect()
        self.assertEqual(result["manifest"]["expected_missing"], ["actions.csv"])
        self.assertNotIn("session/actions.csv", self.names(result))
        self.assertFalse((self.session / "actions.csv").exists())

    def test_conditional_files_are_reported_as_not_present_not_as_missing(self):
        result = self.collect()
        self.assertEqual(result["manifest"]["expected_missing"], [])
        self.assertEqual(result["manifest"]["conditional_not_present"], ["detector_trace.csv", "storage_trace.csv"])
        make(self.session, {"detector_trace.csv": "d\n"})
        self.assertEqual(self.collect(stamp="20261202_160001")["manifest"]["conditional_not_present"], ["storage_trace.csv"])

    def test_a_session_with_nothing_collectable_is_refused_and_writes_nothing(self):
        empty = self.root / "empty"
        make(empty, {"shot.png": b"x"})
        with self.assertRaises(cd.CollectError):
            cd.collect(empty, self.out)
        self.assertFalse(self.out.exists())

    def test_a_missing_session_folder_is_refused(self):
        with self.assertRaises(cd.CollectError):
            cd.collect(self.root / "nope", self.out)


class Integrity(Base):
    def test_zip_contents_match_the_manifest_hashes_and_the_originals(self):
        result = self.collect()
        archive = zipfile.ZipFile(result["zip"])
        self.assertIsNone(archive.testzip())
        for entry in result["manifest"]["collected"]:
            data = archive.read(f"session/{entry['path']}")
            self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
            self.assertEqual(data, (self.session / entry["path"]).read_bytes())
        self.assertEqual(json.loads(archive.read("COLLECTION_MANIFEST.json")), json.loads(json.dumps(result["manifest"])))

    def test_the_checksum_file_matches_the_archive_in_the_usual_format(self):
        result = self.collect()
        line = result["sha256_file"].read_text(encoding="utf-8")
        digest, name = line.strip().split("  ")
        self.assertEqual(name, result["zip"].name)
        self.assertEqual(digest, hashlib.sha256(result["zip"].read_bytes()).hexdigest())
        self.assertEqual(digest, result["sha256"])
        # byte-exact: one digest, two spaces, the name, a bare LF (a CRLF would make `sha256sum -c` fail on the name)
        self.assertEqual(result["sha256_file"].read_bytes(), f"{digest}  {result['zip'].name}\n".encode("utf-8"))

    def test_the_originals_are_untouched_and_no_file_appears_in_the_session(self):
        before = snapshot(self.session)
        self.collect(install=None)
        self.assertEqual(snapshot(self.session), before)

    def test_the_output_folder_must_be_outside_the_session_and_the_install(self):
        install = self.root / "install"
        make(install, {"settings.py": "WAVE_AWARE = False\n"})
        for bad in (self.session / "out", self.session, install / "x"):
            with self.subTest(str(bad)):
                with self.assertRaises(cd.CollectError):
                    cd.collect(self.session, bad, install=install)
        self.assertFalse((self.session / "out").exists())
        self.assertEqual(sorted(p.name for p in install.iterdir()), ["settings.py"])

    def test_a_session_file_that_changes_during_collection_discards_the_archive(self):
        original = cd.zipfile.ZipFile.write

        def write_then_change(archive, filename, *a, **k):
            original(archive, filename, *a, **k)
            with open(filename, "ab") as handle:           # the game appends to a log while it is being collected
                handle.write(b"more")
        cd.zipfile.ZipFile.write = write_then_change
        self.addCleanup(setattr, cd.zipfile.ZipFile, "write", original)
        with self.assertRaises(cd.CollectError):
            self.collect()
        self.assertEqual(list(self.out.glob("diag_*")), [])      # no archive and no checksum left behind

    def test_an_existing_archive_is_never_overwritten(self):
        self.collect()
        with self.assertRaises(cd.CollectError):
            self.collect()

    def test_the_manifest_holds_no_absolute_path(self):
        result = self.collect(install=None)
        text = json.dumps(result["manifest"])
        self.assertNotIn(str(self.root), text)
        self.assertNotIn("Users", text)
        self.assertEqual(result["manifest"]["session_folder"], "wave_session_20261202_150000_000")


class CandidateIdentifiers(Base):
    def make_install(self):
        install = self.root / "install"
        make(install, {"S1b_MANIFEST.txt": "Blood Hunt AFK - S1b\nSource commit  : b6f5954bc47b661c549818c0be67f4a72fdbf4be\n"
                                           "Built from     : candidate/s1b\nWorkflow run   : 46667793867 (attempt 1)\n"
                                           "Built (UTC)    : 2026-12-01 14:30\n",
                       "BloodHuntAFK.exe": b"exe-bytes", "BloodHuntAFK-console.exe": b"console-bytes",
                       "settings.py": "RUN_ROUTINES = True  # note\nWAVE_AWARE = True           # x\nWAVE_CHRONO = False\n"
                                      "WAVE_STARTUP_ADOPT = True   # experimental\nSMELT_RATING = 5600\n"})
        return install

    def test_manifest_hashes_and_wave_settings_are_recorded_read_only(self):
        install = self.make_install()
        before = snapshot(install)
        info = self.collect(install=install)["manifest"]["candidate"]
        self.assertEqual(info["manifest"]["source_commit"], "b6f5954bc47b661c549818c0be67f4a72fdbf4be")
        self.assertEqual(info["manifest"]["workflow_run"], "46667793867 (attempt 1)")
        self.assertEqual(info["file_sha256"]["BloodHuntAFK.exe"], hashlib.sha256(b"exe-bytes").hexdigest())
        self.assertEqual(info["wave_settings"], {"WAVE_AWARE": "True", "WAVE_CHRONO": "False", "WAVE_STARTUP_ADOPT": "True"})
        self.assertNotIn("SMELT_RATING", info["wave_settings"])           # only WAVE_* settings are recorded
        self.assertEqual(snapshot(install), before)

    def test_an_install_without_a_manifest_says_so_instead_of_inventing_one(self):
        install = self.root / "rc3"
        make(install, {"settings.py": "WAVE_AWARE = False\n"})
        info = self.collect(install=install)["manifest"]["candidate"]
        self.assertEqual(info["manifest"], {})
        self.assertTrue(any("no manifest" in a for a in info["absent"]))
        self.assertTrue(any("BloodHuntAFK.exe not found" in a for a in info["absent"]))

    def test_no_install_is_recorded_as_absent(self):
        info = self.collect()["manifest"]["candidate"]
        self.assertEqual(info["absent"], ["no install folder given"])


class CommandLine(Base):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cd.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_session_and_out_arguments_produce_an_archive_and_a_summary(self):
        code, out, _ = self.run_main("--session", str(self.session), "--out", str(self.out))
        self.assertEqual(code, 0)
        self.assertIn("SHA-256", out)
        self.assertEqual(len(list(self.out.glob("diag_*.zip"))), 1)
        self.assertEqual(len(list(self.out.glob("diag_*.zip.sha256"))), 1)

    def test_latest_in_takes_the_newest_session_folder(self):
        make(self.root / "debug" / "wave_session_20261201_100000_000", {"samples.csv": "old\n"})
        code, _, _ = self.run_main("--latest-in", str(self.root / "debug"), "--out", str(self.out))
        self.assertEqual(code, 0)
        self.assertIn("wave_session_20261202_150000_000", next(self.out.glob("diag_*.zip")).name)

    def test_bad_input_and_empty_sessions_use_distinct_exit_codes(self):
        self.assertEqual(self.run_main("--session", str(self.root / "nope"), "--out", str(self.out))[0], 2)
        empty = self.root / "empty"
        make(empty, {"a.png": b"x"})
        self.assertEqual(self.run_main("--session", str(empty), "--out", str(self.out))[0], 3)
        self.assertEqual(self.run_main("--session", "x", "--latest-in", "y")[0], 2)


class StaysStandalone(unittest.TestCase):
    def test_the_module_imports_only_the_standard_library_and_nothing_from_the_game(self):
        import ast
        tree = ast.parse((Path(__file__).resolve().parent.parent / "scripts" / "collect_diagnostics.py").read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        self.assertTrue(imported <= {"argparse", "datetime", "hashlib", "json", "os", "re", "sys", "zipfile", "pathlib",
                                     "tkinter"}, imported)
        text = (Path(__file__).resolve().parent.parent / "scripts" / "collect_diagnostics.py").read_text(encoding="utf-8")
        for word in ("pydirectinput", "SendInput", "bloodhunt", "cv2", "mss", "subprocess", "shutil.rmtree"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
