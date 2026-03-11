import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _run(cmd: list[str], *, cwd: str | None = None) -> None:
    print(">", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=cwd)


def _sign_executable(exe_path: Path, *, allow_unsigned: bool = False) -> None:
    if os.name != "nt":
        print("Skip exe signing: non-Windows environment.")
        return

    signtool = shutil.which("signtool")
    if not signtool:
        if allow_unsigned:
            print("Skip exe signing: signtool not found.")
            return
        raise SystemExit("signtool not found. Install Windows SDK or use --allow-unsigned.")

    thumbprint = (os.getenv("SIGN_THUMBPRINT") or "").strip().replace(" ", "")
    sign_pfx = (os.getenv("SIGN_PFX") or "").strip()
    sign_pfx_pass = (os.getenv("SIGN_PFX_PASS") or "").strip()
    timestamp = "http://timestamp.digicert.com"

    if thumbprint:
        _run(
            [
                signtool,
                "sign",
                "/fd",
                "SHA256",
                "/tr",
                timestamp,
                "/td",
                "SHA256",
                "/sha1",
                thumbprint,
                str(exe_path),
            ]
        )
    elif sign_pfx:
        cmd = [
            signtool,
            "sign",
            "/fd",
            "SHA256",
            "/tr",
            timestamp,
            "/td",
            "SHA256",
            "/f",
            sign_pfx,
        ]
        if sign_pfx_pass:
            cmd.extend(["/p", sign_pfx_pass])
        cmd.append(str(exe_path))
        _run(cmd)
    elif allow_unsigned:
        print("Skip exe signing: no SIGN_THUMBPRINT or SIGN_PFX configured.")
        return
    else:
        raise SystemExit("Missing SIGN_THUMBPRINT or SIGN_PFX for executable signing.")

    _run([signtool, "verify", "/pa", "/v", "/tw", str(exe_path)])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="One-command release pipeline: test -> manifest -> package -> sign."
    )
    parser.add_argument("--python", default=sys.executable, help="Python executable path")
    parser.add_argument(
        "--allow-unsigned",
        action="store_true",
        help="Allow pipeline to continue if executable signing is unavailable.",
    )
    parser.add_argument(
        "--skip-package",
        action="store_true",
        help="Skip PyInstaller packaging step.",
    )
    args = parser.parse_args()

    py = args.python
    _run([py, "-m", "compileall", "-q", "__main__.py", "app", "tests"])
    _run([py, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"])
    _run([py, "tools/make_manifest.py", "app"])
    _run([py, "tools/sign_manifest.py"])
    _run([py, "tools/verify_manifest_signature.py"])

    if not args.skip_package:
        _run(
            [
                py,
                "-m",
                "PyInstaller",
                "--clean",
                "--noconfirm",
                "--onefile",
                "--windowed",
                "--noupx",
                "--name",
                "DossierFlowAutomation",
                "--version-file",
                "version_info.txt",
                "--collect-submodules",
                "playwright",
                "--collect-data",
                "playwright",
                "--collect-binaries",
                "playwright",
                "--add-data",
                "integrity_manifest.json;data",
                "--add-data",
                "integrity_manifest.json.sig;data",
                "--add-data",
                "keys/integrity_public.pem;data",
                "__main__.py",
            ]
        )
        exe_path = Path("dist") / "DossierFlowAutomation.exe"
        if exe_path.exists():
            _sign_executable(exe_path, allow_unsigned=args.allow_unsigned)
        else:
            raise SystemExit(f"Packaged executable not found: {exe_path}")

    print("Release pipeline finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
