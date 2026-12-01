"""Mantenimiento de Windows con operaciones confirmadas y registro de salida."""

import os
import shutil
import subprocess
import winreg
from tkinter import messagebox

import customtkinter as ctk

from core.config import APP_NAME, COLORS
from .base_tab import BaseTab


EXPLORER_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"


class MaintenanceTab(BaseTab):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure((0, 1), weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.make_header(
            "Mantenimiento de Windows",
            "Herramientas de diagnóstico y ajustes reversibles. Las tareas sensibles piden confirmación.",
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        left = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=10)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        right = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=10)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 0))

        self._section(left, "LIMPIEZA Y REPARACIÓN")
        self._button(left, "Limpiar temporales del usuario", self._clean_temp)
        self._button(left, "Comprobar archivos del sistema (SFC)", self._run_sfc)
        self._button(left, "Reparar imagen de Windows (DISM)", self._run_dism)
        self._button(left, "Reiniciar cola de impresión", self._restart_spooler)
        ctk.CTkLabel(
            left, text="DIAGNÓSTICO Y RED", anchor="w",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=COLORS["accent"],
        ).pack(fill="x", padx=16, pady=(18, 5))
        self._button(left, "Analizar disco del sistema", self._run_disk_scan)
        self._button(left, "Análisis rápido de Microsoft Defender", self._run_defender_scan)
        self._button(left, "Vaciar caché DNS", self._flush_dns)

        self._section(right, "AJUSTES DEL EXPLORADOR")
        self._extensions = ctk.CTkSwitch(
            right, text="Mostrar extensiones conocidas",
            command=lambda: self._set_explorer_value(
                "HideFileExt", 0 if self._extensions.get() else 1, "extensiones"
            ),
        )
        self._extensions.pack(anchor="w", padx=16, pady=9)
        self._hidden = ctk.CTkSwitch(
            right, text="Mostrar archivos ocultos",
            command=lambda: self._set_explorer_value(
                "Hidden", 1 if self._hidden.get() else 2, "archivos ocultos"
            ),
        )
        self._hidden.pack(anchor="w", padx=16, pady=9)
        self._button(right, "Activar plan Alto rendimiento", self._high_performance)
        self._button(right, "Reiniciar Explorador", self._restart_explorer)
        ctk.CTkLabel(
            right,
            text="Los cambios del Explorador se aplican al reiniciarlo. "
            "El plan de energía puede aumentar el consumo eléctrico.",
            wraplength=360, justify="left", anchor="w",
            font=ctk.CTkFont(size=11), text_color=COLORS["text_dim"],
        ).pack(fill="x", padx=16, pady=(10, 14))

        self._output = ctk.CTkTextbox(
            self, height=155, fg_color=COLORS["bg_console"], wrap="word",
        )
        self._output.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self._output.insert("end", "Listo. Elige una operación para ver su resultado aquí.\n")
        self._output.configure(state="disabled")
        self._load_explorer_settings()

    def _section(self, parent, text):
        ctk.CTkLabel(
            parent, text=text, anchor="w",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=COLORS["accent"],
        ).pack(fill="x", padx=16, pady=(14, 8))

    def _button(self, parent, text, command):
        ctk.CTkButton(
            parent, text=text, anchor="w", height=38, corner_radius=8,
            fg_color=COLORS["bg_card_hover"], hover_color=COLORS["border"],
            command=command,
        ).pack(fill="x", padx=14, pady=4)

    def _append(self, text):
        self._output.configure(state="normal")
        self._output.insert("end", text.rstrip() + "\n")
        self._output.see("end")
        self._output.configure(state="disabled")
        self.app.log(text, "info")

    def _confirm(self, title, prompt):
        return messagebox.askyesno(APP_NAME, prompt, parent=self)

    def _run_command(self, command, name):
        if not self._confirm(name, f"¿Quieres ejecutar esta operación?\n\n{name}"):
            return
        self._append(f"Iniciando: {name}")
        self.app.runner.reset()
        self.app.tasks.run_bg(
            lambda: self.app.runner.run(command),
            on_done=lambda rc: self._append(
                f"{name}: terminado (código {rc})."
            ),
            on_error=self._on_error,
            name="maintenance-" + name.lower().replace(" ", "-"),
        )

    def _clean_temp(self):
        temp_dir = os.environ.get("TEMP")
        if not temp_dir or not os.path.isdir(temp_dir):
            messagebox.showerror(APP_NAME, "No se encontró la carpeta TEMP del usuario.", parent=self)
            return
        if not self._confirm(
            "Limpiar temporales",
            f"Se eliminarán los elementos accesibles de:\n{temp_dir}\n\n¿Continuar?",
        ):
            return
        self.app.tasks.run_bg(
            self._clean_temp_worker, temp_dir,
            on_done=lambda result: self._append(
                f"Temporales limpiados: {result[0]} elementos eliminados; "
                f"{result[1]} omitidos por estar en uso o protegidos."
            ),
            on_error=self._on_error,
            name="maintenance-temp-clean",
        )

    @staticmethod
    def _clean_temp_worker(temp_dir):
        deleted = skipped = 0
        for entry in os.scandir(temp_dir):
            try:
                if entry.is_dir(follow_symlinks=False):
                    shutil.rmtree(entry.path)
                else:
                    os.remove(entry.path)
                deleted += 1
            except OSError:
                skipped += 1
        return deleted, skipped

    def _run_sfc(self):
        self._run_command(["sfc", "/scannow"], "Comprobación de archivos SFC")

    def _run_dism(self):
        self._run_command(
            ["DISM", "/Online", "/Cleanup-Image", "/RestoreHealth"],
            "Reparación de imagen DISM",
        )

    def _run_disk_scan(self):
        drive = os.environ.get("SystemDrive", "C:")
        self._run_command(
            ["chkdsk", drive, "/scan"],
            f"Análisis en línea del disco {drive}",
        )

    def _run_defender_scan(self):
        self._run_command(
            ["powershell", "-NoProfile", "-Command",
             "Start-MpScan -ScanType QuickScan"],
            "Análisis rápido de Microsoft Defender",
        )

    def _flush_dns(self):
        self._run_command(["ipconfig", "/flushdns"], "Vaciar caché DNS")

    def _restart_spooler(self):
        self._run_command(
            ["powershell", "-NoProfile", "-Command", "Restart-Service -Name Spooler -Force"],
            "Reiniciar cola de impresión",
        )

    def _load_explorer_settings(self):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, EXPLORER_KEY) as key:
                extensions = winreg.QueryValueEx(key, "HideFileExt")[0]
                hidden = winreg.QueryValueEx(key, "Hidden")[0]
            self._extensions.select() if extensions == 0 else self._extensions.deselect()
            self._hidden.select() if hidden == 1 else self._hidden.deselect()
        except OSError as exc:
            self._append(f"No se pudieron leer los ajustes actuales: {exc}")

    def _set_explorer_value(self, name, value, label):
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, EXPLORER_KEY) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)
            self._append(f"Ajuste actualizado: {label}. Reinicia Explorer para aplicarlo.")
        except OSError as exc:
            self._append(f"No se pudo modificar {label}: {exc}")

    def _high_performance(self):
        self._run_command(
            ["powercfg", "/setactive", "SCHEME_MIN"],
            "Activar plan de energía Alto rendimiento",
        )

    def _restart_explorer(self):
        if not self._confirm("Reiniciar Explorer", "La barra de tareas parpadeará brevemente. ¿Continuar?"):
            return
        self.app.tasks.run_bg(
            lambda: subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Stop-Process -Name explorer -Force; Start-Process explorer"],
                capture_output=True, text=True, timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ),
            on_done=lambda _result: self._append("Explorador de Windows reiniciado."),
            on_error=self._on_error,
            name="maintenance-explorer-restart",
        )

    def _on_error(self, exc, _traceback):
        self._append(f"Error durante la operación: {exc}")
