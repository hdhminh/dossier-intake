import argparse
import sys
from pathlib import Path


def _ensure_project_root() -> None:
    root_dir = Path(__file__).resolve().parents[1]
    root_path = str(root_dir)
    if root_path not in sys.path:
        sys.path.insert(0, root_path)


def main() -> int:
    _ensure_project_root()
    from app.core.integrity import verify_manifest_signature

    parser = argparse.ArgumentParser(description="Verify integrity manifest RSA signature.")
    parser.add_argument(
        "--manifest",
        default="integrity_manifest.json",
        help="Path to manifest JSON file",
    )
    parser.add_argument(
        "--signature",
        default="integrity_manifest.json.sig",
        help="Path to signature file",
    )
    parser.add_argument(
        "--public-key",
        default="keys/integrity_public.pem",
        help="Path to RSA public key PEM",
    )
    args = parser.parse_args()

    ok, detail = verify_manifest_signature(args.manifest, args.signature, args.public_key)
    if not ok:
        print(f"Signature verify failed: {detail}")
        return 1
    print("Signature verify OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
