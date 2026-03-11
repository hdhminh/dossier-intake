import tkinter as tk
from tkinter import ttk


def show_friendly_error_dialog(
    root,
    title: str,
    message: str,
    *,
    technical_detail: str = "",
    error_code: str = "",
    step: str = "",
):
    detail_text = technical_detail.strip() or "Khong co chi tiet ky thuat."
    if error_code or step:
        detail_text = f"code={error_code or '-'} step={step or '-'}\n{detail_text}"

    win = tk.Toplevel(root)
    win.title(title)
    win.transient(root)
    win.grab_set()
    win.geometry("560x280")
    win.minsize(520, 240)

    ttk.Label(win, text=message, wraplength=520, foreground="#a33").pack(
        fill="x", padx=12, pady=(12, 8)
    )
    detail_frame = ttk.Frame(win)
    detail_textbox = tk.Text(detail_frame, height=9, wrap="word")
    detail_textbox.insert("1.0", detail_text)
    detail_textbox.configure(state="disabled")
    detail_textbox.pack(side="left", fill="both", expand=True)
    detail_scroll = ttk.Scrollbar(detail_frame, orient="vertical", command=detail_textbox.yview)
    detail_scroll.pack(side="right", fill="y")
    detail_textbox.configure(yscrollcommand=detail_scroll.set)

    controls = ttk.Frame(win)
    controls.pack(fill="x", padx=12, pady=(0, 10))

    def toggle_detail():
        if detail_frame.winfo_manager():
            detail_frame.pack_forget()
            btn_detail.config(text="Xem chi tiet ky thuat")
            win.geometry("560x200")
        else:
            detail_frame.pack(fill="both", expand=True, padx=12, pady=(0, 8))
            btn_detail.config(text="An chi tiet")
            win.geometry("560x320")

    btn_detail = ttk.Button(controls, text="Xem chi tiet ky thuat", command=toggle_detail)
    btn_detail.pack(side="left")
    ttk.Button(controls, text="Dong", command=win.destroy).pack(side="right")
