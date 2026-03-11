# dossier-intake Public Stubs

This repository contains sanitized public stubs so reviewers can understand the architecture
without exposing private workflow internals.

## Included Public Files

- `app/automation/selectors_public.py`
- `app/automation/flows_public.py`
- `app/ui/main_window_public.py`

## What Is Intentionally Hidden

- Real UI selectors and button click paths
- Government-specific workflow labels and screen-specific locators
- Production flow orchestration details

## Run Public Demo

```powershell
python -m app.ui.main_window_public
```

## Notes

- Public stubs are for portfolio/repo sharing only.
- Internal production modules remain private and are ignored by `.gitignore`.
