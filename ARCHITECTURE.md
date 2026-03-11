# Architecture

This project is organized by responsibility so each layer is easier to extend and maintain.

## Package Layout

```text
app/
  core/
    logging.py          # Logging setup and logger factory
    config_store.py     # Config/keyring/persistence
  domain/
    parsers.py          # Parser + money normalization logic
  automation/
    browser.py          # Playwright browser lifecycle
    selectors.py        # XPath/CSS selectors/constants
    actions.py          # Safe interaction helpers
    flows.py            # Intake/online/return flow orchestration
  ui/
    main_window.py      # Tkinter UI (AppGUI)
```

## Dependency Direction

1. `ui` can call `automation`, `domain`, `core`.
2. `automation` can call `domain`, `core`.
3. `domain` can call `core` only when necessary (e.g., logging).
4. `core` should stay independent of feature-specific modules.

## Refactor Rules

1. Add new features inside canonical modules above.
2. Keep parser/business logic in `domain`, not in UI.
3. Keep browser interactions in `automation`.
4. Keep storage/logging concerns in `core`.
