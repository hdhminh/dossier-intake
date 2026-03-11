# dossier-intake

Desktop automation tool for dossier intake/return workflows (Tkinter + Playwright).

## Recruiter Quick View

- Public-safe architecture and stubs: `PUBLIC_STUBS.md`
- Run sanitized demo UI: `python -m app.ui.main_window_public`

## Deployment Context

This project is actively used in a real public-service workflow for a ward office in Go Vap
(Ho Chi Minh City) via freelance collaboration. This repository is a sanitized public version
and excludes sensitive operational data, private selectors, and government-specific credentials.

## Core Features

- Login automation + browser reconnect fallback.
- Direct intake / online intake / return dossier flows.
- Batch processing with pause/resume/retry and progress state.
- Persistent checkpoints and idempotency guard for safer reruns.
- Local config backup/restore and encrypted credential fallback.
- Integrity manifest verification at startup.

## Prerequisites

- Python 3.11+ (3.12 recommended)
- Google Chrome or Microsoft Edge installed
- Windows environment for `.bat` build/sign pipeline

## Quick Start (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python __main__.py
```

## Runtime Profile (Required for Real Environments)

This repository no longer hard-codes government-specific procedure data.

1. Copy the example file:

```powershell
Copy-Item runtime_profile.example.json runtime_profile.json
```

2. Fill values in `runtime_profile.json`:
- `base_url`
- `procedure_code`
- `procedure_search_keyword`
- `procedure_option_label_contains`
- `invoice_book_option`

3. Optional: point to a custom profile path:

```powershell
$env:DOSSIERFLOW_PROFILE_PATH="C:\path\to\runtime_profile.json"
```

Legacy env var is still accepted: `TIEPNHAN_PROFILE_PATH`.

## Tests

```powershell
.venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p "test_*.py" -v
```

## Quality Checks

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
ruff check app tests
black --check app tests
mypy
coverage run --rcfile=.coveragerc -m unittest discover -s tests -p "test_*.py" -v
coverage report --rcfile=.coveragerc
```

## Build and Release

```powershell
# Version bump + changelog note
python tools/release_version.py --bump patch --note "Release notes"

# Full release pipeline: test -> manifest -> package -> sign
python tools/release_build.py --allow-unsigned
```

Windows batch release pipeline:

```powershell
build.bat
```

## Project Structure

See `ARCHITECTURE.md`.

## Runtime Data Location

- Config: `%APPDATA%\DossierFlowAutomation\config.json`
- Logs: `%APPDATA%\DossierFlowAutomation\logs\app.log`
- Crash reports: `%APPDATA%\DossierFlowAutomation\logs\crashes`

## Security Notes

- `config.json`, `runtime_profile.json`, keys, build outputs, and local logs are ignored by `.gitignore`.
- Runtime credentials use encrypted local fallback when keyring is unavailable.
- Startup integrity checks are enabled (manifest + optional signature verification).
- `keys/integrity_private.pem` is intentionally excluded from repository.
- Release signing keys and code-signing cert settings must be provided locally.
- See `keys/README.md` for local key generation.

## Legacy Compatibility

To avoid breaking existing machines, old env vars are still supported as fallback:
- `TIEPNHAN_APP_VERSION`
- `TIEPNHAN_DEBUG`
- `TIEPNHAN_LOG_LEVEL`
- `TIEPNHAN_PERF_MODE`
- `TIEPNHAN_FLAG_*`
- `TIEPNHAN_PROFILE_PATH`

