import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core import config_store as utils


class UtilsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_config_file = utils.CONFIG_FILE
        self.old_legacy_file = utils.LEGACY_CONFIG_FILE
        utils.CONFIG_FILE = os.path.join(self.tmp.name, "config.json")
        utils.LEGACY_CONFIG_FILE = os.path.join(self.tmp.name, "legacy_config.json")

    def tearDown(self):
        utils.CONFIG_FILE = self.old_config_file
        utils.LEGACY_CONFIG_FILE = self.old_legacy_file
        self.tmp.cleanup()

    def test_save_and_load_config_roundtrip(self):
        payload = {"last_user": "demo", "remember": True}
        utils.save_config(payload)
        loaded = utils.load_config()
        self.assertEqual(loaded["last_user"], "demo")
        self.assertTrue(loaded["remember"])
        self.assertEqual(loaded.get("schema_version"), utils.CONFIG_SCHEMA_VERSION)

    def test_load_config_invalid_json_returns_default_schema(self):
        with open(utils.CONFIG_FILE, "w", encoding="utf-8") as f:
            f.write("{invalid-json")
        cfg = utils.load_config()
        self.assertIsInstance(cfg, dict)
        self.assertEqual(cfg.get("schema_version"), utils.CONFIG_SCHEMA_VERSION)

    def test_migrate_legacy_config(self):
        legacy = {"last_user": "legacy_user", "remember": False}
        with open(utils.LEGACY_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(legacy, f)

        loaded = utils.load_config()
        self.assertEqual(loaded["last_user"], "legacy_user")
        self.assertFalse(loaded["remember"])

    def test_save_uploaded_file_still_writes_config_when_keyring_fails(self):
        with patch.object(utils.keyring, "set_password", side_effect=RuntimeError("keyring down")):
            utils.save_uploaded_file("C:/tmp/sample.pdf")
        cfg = utils.load_config()
        self.assertEqual(cfg.get("uploaded_file_path"), "C:/tmp/sample.pdf")

    def test_load_uploaded_file_falls_back_to_config(self):
        utils.save_config({"uploaded_file_path": "C:/tmp/from-config.pdf"})
        with patch.object(utils.keyring, "get_password", return_value=""):
            path = utils.load_uploaded_file()
        self.assertEqual(path, "C:/tmp/from-config.pdf")

    def test_save_creds_fallback_when_keyring_is_null(self):
        with patch.object(utils, "_is_null_keyring", return_value=True):
            utils.save_creds("demo_user", "demo_pass")
        cfg = utils.load_config()
        self.assertEqual(cfg.get("last_user"), "demo_user")
        self.assertEqual(cfg.get("last_pass"), "")
        self.assertTrue(cfg.get("last_pass_enc"))
        with patch.object(utils, "_is_null_keyring", return_value=True):
            user, pwd = utils.load_creds()
        self.assertEqual(user, "demo_user")
        self.assertEqual(pwd, "demo_pass")

    def test_schema_migration_encrypts_plain_password(self):
        legacy_cfg = {
            "schema_version": 2,
            "last_user": "legacy",
            "last_pass": "legacy-pass",
            "feature_flags": {"secure_credential_fallback": True},
        }
        with open(utils.CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(legacy_cfg, f)

        cfg = utils.load_config()
        self.assertEqual(cfg.get("schema_version"), utils.CONFIG_SCHEMA_VERSION)
        self.assertEqual(cfg.get("last_pass"), "")
        self.assertTrue(cfg.get("last_pass_enc"))

    def test_schema_migration_drops_task_profiles(self):
        legacy_cfg = {
            "schema_version": 3,
            "last_user": "legacy",
            "task_profiles": {"demo": {"direct": {"fullname": "A"}}},
        }
        with open(utils.CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(legacy_cfg, f)

        cfg = utils.load_config()
        self.assertNotIn("task_profiles", cfg)

    def test_export_import_config_roundtrip(self):
        utils.save_config(
            {"last_user": "before", "remember": True, "uploaded_file_path": "C:/tmp/a.pdf"}
        )
        export_path = os.path.join(self.tmp.name, "export_config.json")
        utils.export_config(export_path)

        utils.save_config({"last_user": "changed", "remember": False})
        imported = utils.import_config(export_path)
        self.assertEqual(imported.get("last_user"), "before")
        self.assertTrue(imported.get("remember"))
        self.assertEqual(imported.get("uploaded_file_path"), "C:/tmp/a.pdf")

    def test_backup_and_restore_latest(self):
        backup_dir = os.path.join(self.tmp.name, "backups")
        os.makedirs(backup_dir, exist_ok=True)
        with patch.object(utils, "_backup_dir", return_value=Path(backup_dir)):
            utils.save_config({"last_user": "u1", "remember": True})
            backup_path = utils.create_backup()
            self.assertTrue(os.path.exists(backup_path))

            utils.save_config({"last_user": "u2", "remember": False})
            restored = utils.restore_latest_backup()
            self.assertTrue(restored)
            cfg = utils.load_config()
            self.assertEqual(cfg.get("last_user"), "u1")
            self.assertTrue(cfg.get("remember"))


if __name__ == "__main__":
    unittest.main()
