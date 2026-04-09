from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
from pathlib import Path


def _build_root(topmost: bool = False) -> tk.Tk:
    root = tk.Tk()
    root.withdraw()
    if topmost:
        root.attributes("-topmost", True)
    return root


def ask_for_folder(title: str, initial_dir: str = "") -> str:
    root = _build_root(topmost=True)
    try:
        folder = filedialog.askdirectory(
            title=title, initialdir=initial_dir or str(Path.home())
        )
        return folder or ""
    finally:
        root.destroy()


def ask_for_excel_file(title: str, initial_dir: str = "") -> str:
    root = _build_root(topmost=True)
    try:
        file_path = filedialog.askopenfilename(
            title=title,
            initialdir=initial_dir or str(Path.home()),
            filetypes=[("Excel files", "*.xlsx")],
        )
        return file_path or ""
    finally:
        root.destroy()


def show_info(title: str, message: str) -> None:
    root = _build_root(topmost=False)
    try:
        messagebox.showinfo(title, message, parent=root)
    finally:
        root.destroy()


def show_error(title: str, message: str) -> None:
    root = _build_root(topmost=False)
    try:
        messagebox.showerror(title, message, parent=root)
    finally:
        root.destroy()


def show_warning(title: str, message: str) -> None:
    root = _build_root(topmost=False)
    try:
        messagebox.showwarning(title, message, parent=root)
    finally:
        root.destroy()


def show_text_dialog(
    title: str, message: str, width: int = 100, height: int = 30
) -> None:
    """
    Muestra un cuadro de diálogo amplio y con scroll.
    NO queda fijado por encima de otras ventanas.
    """
    root = tk.Tk()
    root.title(title)
    root.geometry(f"{width * 8}x{height * 18}")
    root.minsize(700, 400)

    frame = tk.Frame(root, padx=10, pady=10)
    frame.pack(fill="both", expand=True)

    label = tk.Label(
        frame,
        text=title,
        font=("Segoe UI", 11, "bold"),
        anchor="w",
        justify="left",
    )
    label.pack(fill="x", pady=(0, 8))

    text_box = ScrolledText(
        frame,
        wrap="word",
        font=("Consolas", 10),
    )
    text_box.pack(fill="both", expand=True)
    text_box.insert("1.0", message)
    text_box.configure(state="disabled")

    button_frame = tk.Frame(frame)
    button_frame.pack(fill="x", pady=(10, 0))

    close_button = tk.Button(
        button_frame, text="Cerrar", width=12, command=root.destroy
    )
    close_button.pack(side="right")

    # Solo la trae al frente al abrir, pero NO la deja siempre encima
    root.lift()
    root.focus_force()

    root.mainloop()
