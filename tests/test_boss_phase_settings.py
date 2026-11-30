"""Settings upgrade for the experimental boss-phase opt-in. Never touches the installed settings file."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bloodhunt import settings as default_settings
from bloodhunt import settings_file as sf


class BossPhaseMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "settings.py"

    def write(self, data):
        self.path.write_bytes(data)

    def test_shipped_settings_file_declares_it_off(self):
        text = (Path(sf.__file__).parent / "settings.py").read_text(encoding="utf-8")
        _, settings = sf.parse(text.replace("\r\n", "\n"))
        self.assertIs(settings["WAVE_BOSS_PHASE"].value, False)
        self.assertIs(default_settings.WAVE_BOSS_PHASE, False)

    def test_adds_it_disabled_and_preserves_every_existing_value_and_byte(self):
        raw = (b"# User settings\nWAVE_AWARE = True\nWAVE_AUTHORIZED_TEST = True\nWAVE_CHRONO = True\n"
               b"SMELT_RATING = 6500\nMAX_HOURS = 0\nPAUSE_KEY = 0x77\nQUIT_KEY = 0x79")
        self.write(raw)
        self.assertTrue(sf.migrate_boss_phase_setting(self.path))
        self.assertTrue(self.path.read_bytes().startswith(raw + b"\n"))
        _, settings = sf.read(self.path)
        self.assertIs(settings["WAVE_BOSS_PHASE"].value, False)
        for name, value in (("SMELT_RATING", 6500), ("MAX_HOURS", 0), ("PAUSE_KEY", 0x77), ("QUIT_KEY", 0x79),
                            ("WAVE_AWARE", True), ("WAVE_CHRONO", True)):
            self.assertEqual(settings[name].value, value)

    def test_preserves_bom_crlf_and_unicode(self):
        raw = b"\xef\xbb\xbf" + "# réglages\r\nSMELT_RATING = 6500\r\n".encode()
        self.write(raw)
        self.assertTrue(sf.migrate_boss_phase_setting(self.path))
        updated = self.path.read_bytes()
        self.assertTrue(updated.startswith(raw))
        self.assertNotIn(b"\n", updated.replace(b"\r\n", b""))
        self.assertIs(sf.read(self.path)[1]["WAVE_BOSS_PHASE"].value, False)

    def test_idempotent(self):
        self.write(b"WAVE_AWARE = True\n")
        self.assertTrue(sf.migrate_boss_phase_setting(self.path))
        before = self.path.read_bytes()
        self.assertFalse(sf.migrate_boss_phase_setting(self.path))
        self.assertEqual(self.path.read_bytes(), before)

    def test_an_owner_who_enabled_it_keeps_it_enabled(self):
        raw = b"WAVE_BOSS_PHASE = True  # my choice\n"
        self.write(raw)
        self.assertFalse(sf.migrate_boss_phase_setting(self.path))
        self.assertEqual(self.path.read_bytes(), raw)

    def test_invalid_settings_are_left_untouched(self):
        for raw in (b'WAVE_AWARE = "yes"\n', b"WAVE_BOSS_PHASE =\n", b"import os\n", b"\xff"):
            with self.subTest(raw=raw):
                self.write(raw)
                with self.assertRaises(sf.SettingsError):
                    sf.migrate_boss_phase_setting(self.path)
                self.assertEqual(self.path.read_bytes(), raw)

    def test_non_boolean_value_is_rejected(self):
        self.write(b"WAVE_BOSS_PHASE = 1\n")
        with self.assertRaises(sf.SettingsError):
            sf.read(self.path)

    def test_failed_replace_leaves_the_original_and_no_temp_file(self):
        raw = b"WAVE_AWARE = True\n"
        self.write(raw)
        with patch.object(sf.os, "replace", side_effect=OSError("locked")):
            with self.assertRaises(sf.SettingsError):
                sf.migrate_boss_phase_setting(self.path)
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_both_migrations_compose_and_the_new_field_can_be_saved(self):
        self.write(b"WAVE_AWARE = True\n")
        sf.migrate_chrono_setting(self.path)
        sf.migrate_boss_phase_setting(self.path)
        sf.save({"WAVE_BOSS_PHASE": True}, self.path)
        settings = sf.read(self.path)[1]
        self.assertIs(settings["WAVE_BOSS_PHASE"].value, True)
        self.assertIs(settings["WAVE_CHRONO"].value, False)

    def test_load_gives_a_missing_setting_its_built_in_off_value(self):
        self.write(b"WAVE_AWARE = True\n")
        saved = getattr(sf.cfg, "WAVE_BOSS_PHASE", None)
        try:
            sf.cfg.WAVE_BOSS_PHASE = True
            sf.load(self.path)
            self.assertIs(sf.cfg.WAVE_BOSS_PHASE, False)
        finally:
            sf.cfg.WAVE_BOSS_PHASE = saved


if __name__ == "__main__":
    unittest.main()
