"""Ventana principal: navegación lateral, contenedor de pestañas y consola inferior."""

import ctypes
import getpass
import os
import platform
import sys
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from core.admin import is_admin
from core.config import APP_DIR, APP_NAME, APP_VERSION, COLORS, IS_WINDOWS, windows_label
from core.runner import CommandRunner
from core.tasks import TaskManager

from .console import ConsolePanel
from .tab_deploy import DeployTab
from .tab_hardware import HardwareTab
from .tab_maintenance import MaintenanceTab
from .tab_network import NetworkTab
from .tab_ai import AILocalTab
from .tab_claude import ClaudeCodeTab
from .tab_local_tools import LocalToolsTab

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def _set_app_user_model_id() -> None:
    if not IS_WINDOWS:
        return
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    set_app_id = shell32.SetCurrentProcessExplicitAppUserModelID
    set_app_id.argtypes = [ctypes.c_wchar_p]
    set_app_id.restype = ctypes.c_long
    result = set_app_id("SMR.WinUtil")
    if result < 0:
        error_code = result & 0xFFFFFFFF
        raise OSError(
            f"Could not set the SMR taskbar identity (HRESULT 0x{error_code:08X})."
        )


class App(ctk.CTk):
    WIDTH, HEIGHT = 1150, 750

    TABS = (
        ("deploy", "1   Despliegue de Aula", DeployTab),
        ("network", "2   Red y Servicios", NetworkTab),
        ("maintenance", "3   Mantenimiento", MaintenanceTab),
        ("hardware", "4   Hardware e Informe", HardwareTab),
        ("ai", "5   IA Local", AILocalTab),
        ("claude", "6   Claude Code", ClaudeCodeTab),
        ("local-tools", "7   Agentes Locales", LocalToolsTab),
    )

    def __init__(self) -> None:
        _set_app_user_model_id()
        super().__init__(fg_color=COLORS["bg_main"])
        self.title(f"{APP_NAME}  v{APP_VERSION}")
        self._window_icon = self._make_window_icon()
        self.iconphoto(True, self._window_icon)
        icon_root = getattr(sys, "_MEIPASS", APP_DIR)
        icon_path = os.path.join(icon_root, "assets", "smr_winutil.ico")
        if os.path.isfile(icon_path):
            self.iconbitmap(default=icon_path)
        self.geometry(f"{self.WIDTH}x{self.HEIGHT}")
        self.minsize(1000, 700)

        self.tasks = TaskManager(self, on_unhandled=self._on_unhandled_error)
        self.console = ConsolePanel(self, self.tasks)
        self.log = self.console.log
        self.runner = CommandRunner(self.console.log)

        self._tabs: dict[str, ctk.CTkFrame] = {}
        self._loaded_tabs: set[str] = set()
        self._nav: dict[str, ctk.CTkButton] = {}
        self._current = None

        self._build_layout()
        self.show_tab(self.TABS[0][0])
        self._print_banner()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    @staticmethod
    def _make_window_icon() -> tk.PhotoImage:
        icon = tk.PhotoImage(width=32, height=32)
        icon.put("#0d1117", to=(0, 0, 32, 32))
        icon.put("#2f81f7", to=(1, 1, 31, 31))
        icon.put("#0d1117", to=(4, 4, 28, 28))
        for rectangle in (
            (8, 7, 24, 12),
            (8, 7, 13, 18),
            (8, 14, 24, 19),
            (19, 14, 24, 25),
            (8, 21, 24, 26),
        ):
            icon.put("#59d9ff", to=rectangle)
        return icon

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        body = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        body.grid(row=0, column=0, sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self._build_sidebar(body)

        self.content = ctk.CTkFrame(body, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=18, pady=(16, 10))
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        for _key, _label, _tab_class in self.TABS:
            placeholder = ctk.CTkFrame(self.content, fg_color="transparent")
            placeholder.grid(row=0, column=0, sticky="nsew")
            placeholder.grid_remove()
            self._tabs[_key] = placeholder

        self.console.grid(row=1, column=0, sticky="ew")

    def _build_sidebar(self, parent) -> None:
        sidebar = ctk.CTkFrame(parent, width=220, corner_radius=0, fg_color=COLORS["bg_sidebar"])
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        spacer_row = len(self.TABS) + 2
        sidebar.grid_rowconfigure(spacer_row, weight=1)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=16, pady=(20, 6))
        brand.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            brand, text="S", width=42, height=42, corner_radius=12,
            fg_color=COLORS["accent_soft"], text_color="#59d9ff",
            font=ctk.CTkFont(size=23, weight="bold"),
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            brand, text="SMR WinUtil", anchor="w",
            font=ctk.CTkFont(size=18, weight="bold"), text_color=COLORS["text"],
        ).grid(row=0, column=1, sticky="ew", padx=(10, 0))
        ctk.CTkLabel(
            sidebar, text="Utilidad técnica de aula", anchor="w",
            font=ctk.CTkFont(size=12), text_color=COLORS["accent"],
        ).grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 18))

        for row, (key, label, _cls) in enumerate(self.TABS, start=2):
            button = ctk.CTkButton(
                sidebar, text=label, anchor="w", height=42, corner_radius=8,
                font=ctk.CTkFont(size=14), fg_color="transparent",
                hover_color=COLORS["bg_card"], text_color=COLORS["text_dim"],
                command=lambda k=key: self.show_tab(k),
            )
            button.grid(row=row, column=0, sticky="ew", padx=12, pady=3)
            self._nav[key] = button

        admin = is_admin()
        status = ctk.CTkFrame(sidebar, fg_color=COLORS["bg_card"], corner_radius=8)
        status.grid(row=spacer_row + 1, column=0, sticky="ew", padx=12, pady=14)
        ctk.CTkLabel(
            status,
            text="●  Administrador" if admin else "●  Sin privilegios de admin",
            anchor="w", font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLORS["ok"] if admin else COLORS["warn"],
        ).pack(fill="x", padx=12, pady=(10, 0))
        ctk.CTkLabel(
            status, text=windows_label(), anchor="w", justify="left", wraplength=170,
            font=ctk.CTkFont(size=11), text_color=COLORS["text_dim"],
        ).pack(fill="x", padx=12, pady=(2, 0))
        ctk.CTkLabel(
            status, text=f"Versión {APP_VERSION}", anchor="w",
            font=ctk.CTkFont(size=11), text_color=COLORS["text_dim"],
        ).pack(fill="x", padx=12, pady=(0, 10))

    def show_tab(self, key: str) -> None:
        if key == self._current:
            return
        if self._current is not None:
            self._tabs[self._current].grid_remove()
            self._nav[self._current].configure(fg_color="transparent", text_color=COLORS["text_dim"])

        tab = self._tabs[key]
        if key not in self._loaded_tabs:
            tab_class = next(tab_info[2] for tab_info in self.TABS if tab_info[0] == key)
            tab.destroy()
            tab = tab_class(self.content, self)
            tab.grid(row=0, column=0, sticky="nsew")
            tab.grid_remove()
            self._tabs[key] = tab
            self._loaded_tabs.add(key)

        tab.grid()
        self._nav[key].configure(fg_color=COLORS["accent_soft"], text_color=COLORS["text"])
        self._current = key
        tab.on_show()

    def confirm(self, title: str, message: str) -> bool:
        """Diálogo Sí/No (para acciones delicadas de mantenimiento)."""
        return messagebox.askyesno(title, message, parent=self)

    def notify(self, title: str, message: str, kind: str = "info") -> None:
        show = {"info": messagebox.showinfo, "warn": messagebox.showwarning, "error": messagebox.showerror}
        show.get(kind, messagebox.showinfo)(title, message, parent=self)

    def _print_banner(self) -> None:
        self.log(f"{APP_NAME} v{APP_VERSION} iniciado.", "info")
        self.log(f"Equipo: {platform.node()}  ·  Usuario: {getpass.getuser()}  ·  {windows_label()}", "dim")
        if not IS_WINDOWS:
            self.log("Modo desarrollo: no es Windows, winget y los comandos de sistema no funcionarán.", "warn")
        elif not is_admin():
            self.log("Sin privilegios de Administrador: las instalaciones y tweaks pueden fallar.", "warn")
        else:
            self.log("Ejecutando como Administrador.", "ok")

    def _on_unhandled_error(self, exc: Exception, tb: str) -> None:
        self.log(f"Error inesperado: {exc}", "err")
        for line in tb.strip().splitlines():
            self.log(line, "dim")

    def _on_close(self) -> None:
        if self.tasks.active > 0:
            if not self.confirm(
                "Tarea en curso",
                "Hay una tarea ejecutándose. Si cierras ahora se cancelará.\n\n¿Salir de todas formas?",
            ):
                return
            self.runner.cancel()
        self.tasks.stop()
        self.destroy()
