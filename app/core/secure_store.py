import base64
import getpass
import hashlib
import os
import platform
import uuid

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .version import APP_NAME

_TOKEN_PREFIX = "aesgcm:v1:"
_KDF_SALT = b"DossierFlowAutomation|secure_store|v1"
_LEGACY_KDF_SALT = b"TiepNhanHoSo|secure_store|v1"
_LEGACY_APP_NAME = "TiepNhanHoSo"
_PBKDF2_ROUNDS = 220_000


def _identity_material() -> bytes:
    user = getpass.getuser()
    host = platform.node()
    machine = platform.machine()
    mac = str(uuid.getnode())
    payload = f"{APP_NAME}|{user}|{host}|{machine}|{mac}"
    return payload.encode("utf-8", errors="ignore")


def _derive_key(*, salt: bytes | None = None) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        _identity_material(),
        salt or _KDF_SALT,
        _PBKDF2_ROUNDS,
        dklen=32,
    )


def is_encrypted_token(token: str) -> bool:
    return str(token or "").startswith(_TOKEN_PREFIX)


def encrypt_local_secret(secret: str, *, purpose: str = "credential") -> str:
    raw = str(secret or "")
    if not raw:
        return ""

    key = _derive_key()
    nonce = os.urandom(12)
    aad = f"{APP_NAME}:{purpose}:v1".encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, raw.encode("utf-8"), aad)
    blob = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
    return f"{_TOKEN_PREFIX}{blob}"


def decrypt_local_secret(token: str, *, purpose: str = "credential") -> str:
    value = str(token or "")
    if not value:
        return ""
    if not value.startswith(_TOKEN_PREFIX):
        # Backward compatibility for old plain-text values.
        return value

    encoded = value[len(_TOKEN_PREFIX) :]
    try:
        blob = base64.urlsafe_b64decode(encoded.encode("ascii"))
    except Exception:
        return ""
    if len(blob) <= 12:
        return ""

    nonce, ciphertext = blob[:12], blob[12:]
    decrypt_attempts = (
        (_KDF_SALT, APP_NAME),
        (_LEGACY_KDF_SALT, APP_NAME),
        (_LEGACY_KDF_SALT, _LEGACY_APP_NAME),
    )
    for salt, app_name in decrypt_attempts:
        key = _derive_key(salt=salt)
        aad = f"{app_name}:{purpose}:v1".encode("utf-8")
        try:
            plain = AESGCM(key).decrypt(nonce, ciphertext, aad)
            return plain.decode("utf-8", errors="replace")
        except Exception:
            continue
    return ""
