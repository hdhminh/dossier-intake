import argparse
import re
from datetime import date
from pathlib import Path

SEMVER_RE = re.compile(r"^\s*(\d+)\.(\d+)\.(\d+)\s*$")
CHANGELOG_FILE = Path("CHANGELOG.md")
VERSION_FILE = Path("VERSION")
VERSION_INFO_FILE = Path("version_info.txt")


def _read_version() -> tuple[int, int, int]:
    if not VERSION_FILE.exists():
        return 0, 1, 0
    raw = VERSION_FILE.read_text(encoding="utf-8").strip()
    match = SEMVER_RE.match(raw)
    if not match:
        raise SystemExit(f"Invalid VERSION format: {raw}")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def _format_version(version: tuple[int, int, int]) -> str:
    major, minor, patch = version
    return f"{major}.{minor}.{patch}"


def _bump(version: tuple[int, int, int], mode: str) -> tuple[int, int, int]:
    major, minor, patch = version
    if mode == "major":
        return major + 1, 0, 0
    if mode == "minor":
        return major, minor + 1, 0
    return major, minor, patch + 1


def _update_version_info(version: str) -> None:
    if not VERSION_INFO_FILE.exists():
        return
    major, minor, patch = [int(part) for part in version.split(".")]
    filevers = f"({major},{minor},{patch},0)"
    four_part = f"{major}.{minor}.{patch}.0"
    content = VERSION_INFO_FILE.read_text(encoding="utf-8")
    content = re.sub(r"filevers=\([^)]+\)", f"filevers={filevers}", content)
    content = re.sub(r"prodvers=\([^)]+\)", f"prodvers={filevers}", content)
    content = re.sub(
        r"StringStruct\('FileVersion',\s*'[^']+'\)",
        f"StringStruct('FileVersion',       '{four_part}')",
        content,
    )
    content = re.sub(
        r"StringStruct\('ProductVersion',\s*'[^']+'\)",
        f"StringStruct('ProductVersion',    '{version}')",
        content,
    )
    VERSION_INFO_FILE.write_text(content, encoding="utf-8")


def _update_changelog(version: str, notes: list[str]) -> None:
    today = date.today().isoformat()
    header = f"## [{version}] - {today}"
    bullets = notes if notes else ["Automated release update."]
    section = "\n".join([header] + [f"- {line}" for line in bullets]) + "\n\n"

    if not CHANGELOG_FILE.exists():
        base = "# Changelog\n\nAll notable changes to this project will be documented in this file.\n\n"
        CHANGELOG_FILE.write_text(base + section, encoding="utf-8")
        return

    old = CHANGELOG_FILE.read_text(encoding="utf-8")
    anchor = "All notable changes to this project will be documented in this file."
    if anchor in old:
        idx = old.index(anchor) + len(anchor)
        new_text = old[:idx] + "\n\n" + section + old[idx + 2 :]
    else:
        new_text = old.rstrip() + "\n\n" + section
    CHANGELOG_FILE.write_text(new_text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Bump semantic version and update changelog.")
    parser.add_argument(
        "--bump",
        choices=["major", "minor", "patch"],
        default="patch",
        help="Semver bump type (default: patch)",
    )
    parser.add_argument(
        "--set-version",
        default="",
        help="Set explicit version (x.y.z) instead of bump",
    )
    parser.add_argument(
        "--note",
        action="append",
        default=[],
        help="Release note bullet (can be repeated)",
    )
    args = parser.parse_args()

    if args.set_version:
        match = SEMVER_RE.match(args.set_version)
        if not match:
            raise SystemExit("Invalid --set-version, expected x.y.z")
        target = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    else:
        target = _bump(_read_version(), args.bump)

    version = _format_version(target)
    VERSION_FILE.write_text(version + "\n", encoding="utf-8")
    _update_version_info(version)
    _update_changelog(version, [str(note).strip() for note in args.note if str(note).strip()])
    print(f"Release version updated: {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
