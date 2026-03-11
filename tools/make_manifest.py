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
    from app.core.integrity import collect_app_manifest, write_manifest

    parser = argparse.ArgumentParser(
        description="Generate integrity manifest for app/ source tree."
    )
    parser.add_argument(
        "app_root", nargs="?", default="app", help="Path to app root (default: app)"
    )
    parser.add_argument(
        "--out",
        default="integrity_manifest.json",
        help="Output manifest path (default: integrity_manifest.json)",
    )
    args = parser.parse_args()

    app_root = Path(args.app_root)
    if not app_root.is_dir():
        raise SystemExit(f"App root not found: {app_root}")

    manifest = collect_app_manifest(app_root)
    write_manifest(args.out, manifest)
    print(f"Updated {args.out} ({len(manifest)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
