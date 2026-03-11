"""
Public UI stub (sanitized).

This Tkinter screen is a lightweight showcase for repository visitors.
It demonstrates input contracts without exposing private automation logic.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..automation.flows_public import AutomationServicePublic, DossierInput


class PublicDemoGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("dossier-intake - Public Demo")
        root.geometry("560x420")

        self.status_var = tk.StringVar(value="Ready")
        self.var_name = tk.StringVar()
        self.var_identity = tk.StringVar()
        self.var_doc = tk.StringVar(value="Certified Copy")
        self.var_qty = tk.StringVar(value="1")
        self.var_price = tk.StringVar(value="10000")

        self.svc = AutomationServicePublic(self._set_status)
        self._build_layout()

    def _build_layout(self) -> None:
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Public Contract Demo", font=("Segoe UI", 12, "bold")).pack(
            anchor="w", pady=(0, 8)
        )
        ttk.Label(
            frame,
            text="This screen uses public stubs only. No private selectors/flows are included.",
            wraplength=520,
        ).pack(anchor="w", pady=(0, 10))

        self._entry(frame, "Full name", self.var_name)
        self._entry(frame, "Identity value", self.var_identity)
        self._entry(frame, "Document type", self.var_doc)
        self._entry(frame, "Quantity", self.var_qty)
        self._entry(frame, "Unit price", self.var_price)

        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(10, 8))
        ttk.Button(row, text="Run Direct (Stub)", command=self.on_run_direct).pack(side="left")
        ttk.Button(row, text="Run Online (Stub)", command=self.on_run_online).pack(side="left", padx=8)
        ttk.Button(row, text="Run Return (Stub)", command=self.on_run_return).pack(side="left")

        ttk.Separator(frame).pack(fill="x", pady=10)
        ttk.Label(frame, textvariable=self.status_var, foreground="#1f5f2a").pack(anchor="w")

    @staticmethod
    def _entry(parent: ttk.Frame, label: str, var: tk.StringVar) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=f"{label}:", width=16).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)

    def _payload(self) -> DossierInput:
        try:
            qty = int(self.var_qty.get().strip())
        except Exception:
            qty = 0
        try:
            price = int(self.var_price.get().strip())
        except Exception:
            price = 0
        return DossierInput(
            fullname=self.var_name.get().strip(),
            identity_value=self.var_identity.get().strip(),
            document_type=self.var_doc.get().strip(),
            quantity=qty,
            unit_price=price,
        )

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)

    def on_run_direct(self) -> None:
        result = self.svc.run_direct_intake(self._payload())
        self._set_status(result.message)

    def on_run_online(self) -> None:
        result = self.svc.run_online_intake(self._payload())
        self._set_status(result.message)

    def on_run_return(self) -> None:
        result = self.svc.run_return_flow(self._payload())
        self._set_status(result.message)


def main() -> None:
    root = tk.Tk()
    PublicDemoGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
