import hashlib
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, RSAPublicKey


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_app_manifest(app_root: str | Path) -> dict[str, str]:
    root = Path(app_root)
    manifest: dict[str, str] = {}
    for current_root, _, files in os.walk(root):
        for name in files:
            if not name.endswith(".py"):
                continue
            full_path = Path(current_root) / name
            rel = full_path.relative_to(root).as_posix()
            manifest[rel] = sha256_file(full_path)
    return manifest


def write_manifest(path: str | Path, manifest: dict[str, str]) -> None:
    ordered = {k: manifest[k] for k in sorted(manifest.keys())}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(ordered, f, indent=2, ensure_ascii=False)


def read_manifest(path: str | Path) -> dict[str, str]:
    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    if not isinstance(payload, dict):
        raise ValueError("Manifest must be a JSON object")
    result: dict[str, str] = {}
    for key, value in payload.items():
        result[str(key)] = str(value)
    return result


def sign_manifest(
    manifest_path: str | Path,
    private_key_path: str | Path,
    signature_path: str | Path,
) -> Path:
    with open(private_key_path, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)
    if not isinstance(private_key, RSAPrivateKey):
        raise ValueError("Private key must be RSA")
    with open(manifest_path, "rb") as f:
        manifest_bytes = f.read()

    signature = private_key.sign(
        manifest_bytes,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=padding.PSS.MAX_LENGTH,
        ),
        hashes.SHA256(),
    )

    out = Path(signature_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        f.write(signature)
    return out


def verify_manifest_signature(
    manifest_path: str | Path,
    signature_path: str | Path,
    public_key_path: str | Path,
) -> tuple[bool, str]:
    man = Path(manifest_path)
    sig = Path(signature_path)
    pub = Path(public_key_path)

    if not man.exists():
        return False, f"missing manifest: {man}"
    if not sig.exists():
        return False, f"missing signature: {sig}"
    if not pub.exists():
        return False, f"missing public key: {pub}"

    try:
        with open(pub, "rb") as f:
            public_key = serialization.load_pem_public_key(f.read())
        if not isinstance(public_key, RSAPublicKey):
            return False, "public key is not RSA"
        with open(man, "rb") as f:
            manifest_bytes = f.read()
        with open(sig, "rb") as f:
            signature = f.read()

        public_key.verify(
            signature,
            manifest_bytes,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH,
            ),
            hashes.SHA256(),
        )
    except Exception as exc:
        return False, str(exc)
    return True, "ok"
