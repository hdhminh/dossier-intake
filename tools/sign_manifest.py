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
    from app.core.integrity import sign_manifest

    parser = argparse.ArgumentParser(description="Sign integrity manifest with RSA private key.")
    parser.add_argument(
        "--manifest",
        default="integrity_manifest.json",
        help="Path to manifest JSON file",
    )
    parser.add_argument(
        "--private-key",
        default="keys/integrity_private.pem",
        help="Path to RSA private key PEM",
    )
    parser.add_argument(
        "--signature",
        default="integrity_manifest.json.sig",
        help="Output signature file",
    )
    args = parser.parse_args()

    out = sign_manifest(args.manifest, args.private_key, args.signature)
    print(f"Signed manifest -> {Path(out).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
