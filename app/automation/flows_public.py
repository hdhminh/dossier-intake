"""
Public automation contracts (sanitized).

This module documents interfaces and high-level behavior only.
Real Playwright flows remain private.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


StatusCallback = Callable[[str], None]


@dataclass(slots=True)
class DossierInput:
    fullname: str
    identity_value: str
    document_type: str
    quantity: int
    unit_price: int
    attachment_path: str = ""
    payment_transfer: bool = False


@dataclass(slots=True)
class AutomationResult:
    success: bool
    message: str
    reference_id: str = ""


class AutomationServicePublic:
    """
    Public-facing service abstraction.

    Methods here are intentionally generic and do not expose internal selectors,
    government-specific screen names, or detailed click sequences.
    """

    def __init__(self, status_callback: StatusCallback | None = None) -> None:
        self._status = status_callback or (lambda _msg: None)

    def run_direct_intake(self, payload: DossierInput) -> AutomationResult:
        self._status("Starting direct intake flow...")
        return self._simulate_result(payload, mode="direct")

    def run_online_intake(self, payload: DossierInput) -> AutomationResult:
        self._status("Starting online intake flow...")
        return self._simulate_result(payload, mode="online")

    def run_return_flow(self, payload: DossierInput) -> AutomationResult:
        self._status("Starting return flow...")
        return self._simulate_result(payload, mode="return")

    @staticmethod
    def _simulate_result(payload: DossierInput, *, mode: str) -> AutomationResult:
        if not payload.fullname.strip():
            return AutomationResult(False, "Validation failed: fullname is required.")
        if payload.quantity <= 0 or payload.unit_price <= 0:
            return AutomationResult(False, "Validation failed: quantity/price must be positive.")
        return AutomationResult(
            success=True,
            message=f"{mode} flow contract executed (public stub).",
            reference_id=f"stub-{mode}-001",
        )
