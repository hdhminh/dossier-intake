import logging
import os
import tempfile
import unittest
from pathlib import Path

from app.core.feature_flags import is_feature_enabled, load_feature_flags
from app.core.integrity import sign_manifest, verify_manifest_signature, write_manifest
from app.core.logging import _SensitiveDataFilter
from app.core.secure_store import decrypt_local_secret, encrypt_local_secret, is_encrypted_token


class SecurityDataTests(unittest.TestCase):
    def test_secure_store_roundtrip(self):
        token = encrypt_local_secret("p@ssw0rd", purpose="credential")
        self.assertTrue(is_encrypted_token(token))
        plain = decrypt_local_secret(token, purpose="credential")
        self.assertEqual(plain, "p@ssw0rd")

    def test_secure_store_invalid_token(self):
        self.assertEqual(decrypt_local_secret("aesgcm:v1:not-base64", purpose="credential"), "")

    def test_feature_flags_env_override(self):
        cfg = {"feature_flags": {"auto_reconnect": False}}
        with unittest.mock.patch.dict(
            os.environ, {"DOSSIERFLOW_FLAG_AUTO_RECONNECT": "true"}, clear=False
        ):
            flags = load_feature_flags(cfg)
            enabled = is_feature_enabled("auto_reconnect", cfg, default=False)
        self.assertTrue(flags["auto_reconnect"])
        self.assertTrue(enabled)

    def test_logging_filter_masks_sensitive_values(self):
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="login password=abc123 cccd=012345678901",
            args=(),
            exc_info=None,
        )
        filter_obj = _SensitiveDataFilter()
        self.assertTrue(filter_obj.filter(record))
        text = str(record.msg)
        self.assertIn("password=***", text)
        self.assertIn("cccd=***", text)
        self.assertNotIn("012345678901", text)

    def test_integrity_sign_and_verify(self):
        private_key = Path("keys/integrity_private.pem")
        public_key = Path("keys/integrity_public.pem")
        if not private_key.exists() or not public_key.exists():
            self.skipTest("missing integrity keys")

        with tempfile.TemporaryDirectory() as tmp_dir:
            manifest_path = Path(tmp_dir) / "integrity_manifest.json"
            sig_path = Path(tmp_dir) / "integrity_manifest.json.sig"
            write_manifest(manifest_path, {"a.py": "123"})
            sign_manifest(manifest_path, private_key, sig_path)
            ok, detail = verify_manifest_signature(manifest_path, sig_path, public_key)
            self.assertTrue(ok, detail)


if __name__ == "__main__":
    unittest.main()
