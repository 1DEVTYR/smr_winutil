"""Clase base de las pestañas y pestaña "placeholder" para las que aún no existen."""

from typing import Sequence

import customtkinter as ctk

from core.config import COLORS


class BaseTab(ctk.CTkFrame):
    """Todas las pestañas heredan de aquí: reciben `app` (ventana principal)
    y así acceden a app.console, app.runner, app.tasks, app.confirm(...), etc."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

    def on_show(self) -> None:
        """Se llama cada vez que el usuario abre esta pestaña (refrescar datos, etc.)."""

    def make_header(self, title: str, subtitle: str = "") -> ctk.CTkFrame:
        """Cabecera estándar (título + subtítulo). Devuelve el frame por si se añaden botones."""
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            frame, text=title, anchor="w",
            font=ctk.CTkFont(size=22, weight="bold"), text_color=COLORS["text"],
        ).grid(row=0, column=0, sticky="w")
        if subtitle:
            ctk.CTkLabel(
                frame, text=subtitle, anchor="w",
                font=ctk.CTkFont(size=13), text_color=COLORS["text_dim"],
            ).grid(row=1, column=0, sticky="w")
        return frame


class PlaceholderTab(BaseTab):
    """Pestaña vacía con la lista de lo que se implementará en el siguiente paso."""

    def __init__(self, master, app, title: str, step: str, features: Sequence[str]):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.make_header(title, f"En construcción · se completa en {step}").grid(
            row=0, column=0, sticky="ew", pady=(0, 14)
        )

        card = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=10)
        card.grid(row=1, column=0, sticky="nsew")
        ctk.CTkLabel(
            card, text="Pendiente de implementar", anchor="w",
            font=ctk.CTkFont(size=14, weight="bold"), text_color=COLORS["warn"],
        ).pack(fill="x", padx=18, pady=(16, 6))
        for feature in features:
            ctk.CTkLabel(
                card, text=f"•  {feature}", anchor="w", justify="left", wraplength=780,
                font=ctk.CTkFont(size=13), text_color=COLORS["text_dim"],
            ).pack(fill="x", padx=18, pady=2)
        ctk.CTkLabel(card, text="").pack(pady=6)
