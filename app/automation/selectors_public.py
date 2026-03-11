"""
Public selector map (sanitized).

This file intentionally contains only semantic keys, not real selectors.
Use it in public demos/docs without exposing production UI internals.
"""

from __future__ import annotations

from typing import Final


SELECTOR_KEYS: Final[dict[str, str]] = {
    # Authentication
    "LOGIN_USERNAME": "login.username.input",
    "LOGIN_PASSWORD": "login.password.input",
    "LOGIN_SUBMIT": "login.submit.button",
    # Navigation
    "NAV_INTAKE": "nav.intake.entry",
    "NAV_ONLINE": "nav.online.entry",
    "NAV_RETURN": "nav.return.entry",
    # Intake form
    "FORM_FULLNAME": "form.fullname.input",
    "FORM_IDENTITY": "form.identity.input",
    "FORM_DOCUMENT_TYPE": "form.document_type.select",
    "FORM_QUANTITY": "form.quantity.input",
    "FORM_PRICE": "form.price.input",
    "FORM_UPLOAD": "form.upload.input",
    # Actions
    "ACTION_VALIDATE": "action.validate.button",
    "ACTION_SAVE": "action.save.button",
    "ACTION_SUBMIT": "action.submit.button",
}


def describe_selector_key(key: str) -> str:
    """Return a human-readable description for public sharing."""
    return SELECTOR_KEYS.get(key, "unknown.selector.key")
