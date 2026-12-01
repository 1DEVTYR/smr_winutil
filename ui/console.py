"""Consola integrada (parte inferior fija de la ventana)."""

from datetime import datetime

import customtkinter as ctk

from core.config import COLORS
from core.tasks import TaskManager

_LEVELS = {
    "info": (COLORS["accent"], True),
    "ok": (COLORS["ok"], True),
    "warn": (COLORS["warn"], True),
    "err": (COLORS["err"], True),
    "cmd": ("#79c0ff", True),
    "out": (COLORS["text"], False),
    "dim": (COLORS["text_dim"], False),
}


class ConsolePanel(ctk.CTkFrame):
    """Cuadro de texto monoespaciado con colores. `log()` es seguro desde cualquier hilo."""

    HEIGHT = 150
    MAX_LINES = 5000

    def __init__(self, master, tasks: TaskManager):
        super().__init__(master, height=self.HEIGHT, corner_radius=0, fg_color=COLORS["bg_console"])
        self._tasks = tasks
        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, height=28, corner_radius=0, fg_color=COLORS["bg_sidebar"])
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        header.grid_propagate(False)

        ctk.CTkLabel(
            header, text="  TERMINAL", anchor="w",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=COLORS["text_dim"],
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            header, text="Limpiar log", width=90, height=20, corner_radius=4,
            font=ctk.CTkFont(size=11), fg_color="transparent", border_width=1,
            border_color=COLORS["border"], hover_color=COLORS["bg_card"],
            text_color=COLORS["text_dim"], command=self.clear,
        ).grid(row=0, column=1, padx=8, pady=3, sticky="e")

        self.text = ctk.CTkTextbox(
            self, font=ctk.CTkFont(family="Consolas", size=12), wrap="word",
            fg_color=COLORS["bg_console"], text_color=COLORS["text"],
            corner_radius=0, border_width=0,
        )
        self.text.grid(row=1, column=0, sticky="nsew", padx=(8, 0), pady=(2, 4))
        for level, (color, _) in _LEVELS.items():
            self.text.tag_config(level, foreground=color)
        self.text.tag_config("stamp", foreground=COLORS["text_dim"])
        self.text.configure(state="disabled")

    def log(self, message: str, level: str = "info") -> None:
        """Añade una línea al log. Se puede llamar desde cualquier hilo."""
        self._tasks.call_soon(self._append, message, level)

    def info(self, message: str) -> None:
        self.log(message, "info")

    def ok(self, message: str) -> None:
        self.log(message, "ok")

    def warn(self, message: str) -> None:
        self.log(message, "warn")

    def error(self, message: str) -> None:
        self.log(message, "err")

    def clear(self) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def _append(self, message: str, level: str) -> None:
        _, with_stamp = _LEVELS.get(level, _LEVELS["out"])
        at_bottom = self.text.yview()[1] >= 0.999

        self.text.configure(state="normal")
        if with_stamp:
            self.text.insert("end", f"[{datetime.now():%H:%M:%S}] ", "stamp")
        else:
            self.text.insert("end", "  ")
        self.text.insert("end", message + "\n", level if level in _LEVELS else "out")

        total = int(self.text.index("end-1c").split(".")[0])
        if total > self.MAX_LINES:
            self.text.delete("1.0", f"{total - self.MAX_LINES}.0")
        self.text.configure(state="disabled")

        if at_bottom:
            self.text.see("end")
