"""Pestaña 1: Despliegue de Aula (instalador tipo Ninite / Chris Titus con winget)."""

import os
import socket
import subprocess
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk

from core import winget
from core.catalog import CATALOG, Package
from core.config import APP_DIR, APP_NAME, COLORS, INSTALLERS_DIR
from core.installers import find_local_installer, find_packet_tracer_executable
from core.scriptgen import build_winget_script, save_script

from .base_tab import BaseTab

_STATUS = {
    "": ("", COLORS["text_dim"]),
    "wait": ("○", COLORS["text_dim"]),
    "run": ("◐", COLORS["warn"]),
    "ok": ("✔", COLORS["ok"]),
    "already": ("✔", COLORS["accent"]),
    "fail": ("✖", COLORS["err"]),
    "skip": ("–", COLORS["text_dim"]),
}


class DeployTab(BaseTab):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._packages: dict[str, Package] = {}
        self._vars: dict[str, tk.IntVar] = {}
        self._status_labels: dict[str, ctk.CTkLabel] = {}
        self._busy = False
        self._pt_process = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._build_columns()
        self._build_packet_tracer()
        self._build_footer()
        self._refresh_counter()

    def _build_header(self) -> None:
        header = self.make_header(
            "Despliegue de Aula",
            "Marca el software y pulsa «Instalar Seleccionados». Se instala con winget, uno tras otro.",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        tools = ctk.CTkFrame(header, fg_color="transparent")
        tools.grid(row=0, column=1, rowspan=2, sticky="e")
        self._counter = ctk.CTkLabel(tools, text="", text_color=COLORS["text_dim"])
        self._counter.pack(side="left", padx=(0, 10))
        for text, value in (("Marcar todo", 1), ("Ninguno", 0)):
            ctk.CTkButton(
                tools, text=text, width=92, height=28, fg_color="transparent",
                border_width=1, border_color=COLORS["border"], hover_color=COLORS["bg_card"],
                text_color=COLORS["text"], command=lambda v=value: self._set_all(v),
            ).pack(side="left", padx=3)

    def _build_columns(self) -> None:
        columns = ctk.CTkFrame(self, fg_color="transparent")
        columns.grid(row=1, column=0, sticky="nsew")
        columns.grid_rowconfigure(0, weight=1)

        last = len(CATALOG) - 1
        for index, (group, packages) in enumerate(CATALOG.items()):
            columns.grid_columnconfigure(index, weight=1, uniform="cols")
            card = ctk.CTkFrame(columns, fg_color=COLORS["bg_card"], corner_radius=10)
            card.grid(
                row=0, column=index, sticky="nsew",
                padx=(0 if index == 0 else 6, 0 if index == last else 6),
            )
            ctk.CTkLabel(
                card, text=group.upper(), anchor="w",
                font=ctk.CTkFont(size=12, weight="bold"), text_color=COLORS["accent"],
            ).pack(fill="x", padx=16, pady=(14, 8))
            for package in packages:
                self._add_package_row(card, package)

    def _add_package_row(self, card: ctk.CTkFrame, package: Package) -> None:
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=1)
        row.grid_columnconfigure(0, weight=1)

        var = tk.IntVar(master=self, value=0)
        ctk.CTkCheckBox(
            row, text=package.name, variable=var, command=self._refresh_counter,
            font=ctk.CTkFont(size=13), checkbox_width=20, checkbox_height=20,
            corner_radius=5, border_width=2,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
        ).grid(row=0, column=0, sticky="w", pady=5)

        status = ctk.CTkLabel(row, text="", width=22, font=ctk.CTkFont(size=14, weight="bold"))
        status.grid(row=0, column=1, sticky="e")

        self._packages[package.winget_id] = package
        self._vars[package.winget_id] = var
        self._status_labels[package.winget_id] = status

    def _build_packet_tracer(self) -> None:
        card = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=10)
        card.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card, text="Cisco Packet Tracer (instalador local)", anchor="w",
            font=ctk.CTkFont(size=14, weight="bold"), text_color=COLORS["text"],
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 0))
        ctk.CTkLabel(
            card, text=f"Busca un .exe de Packet Tracer en:  {INSTALLERS_DIR}",
            anchor="w", justify="left", wraplength=500,
            font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"],
        ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 12))

        buttons = ctk.CTkFrame(card, fg_color="transparent")
        buttons.grid(row=0, column=1, rowspan=2, padx=14, pady=10)
        ctk.CTkButton(
            buttons, text="Abrir carpeta", width=110, height=34, fg_color="transparent",
            border_width=1, border_color=COLORS["border"], hover_color=COLORS["bg_card_hover"],
            text_color=COLORS["text"], command=self._open_installers_dir,
        ).pack(side="left", padx=(0, 8))
        self._btn_pt = ctk.CTkButton(
            buttons, text="Instalar Packet Tracer (Asistido)", width=230, height=34,
            command=self._on_packet_tracer,
        )
        self._btn_pt.pack(side="left")
        self._btn_open_pt = ctk.CTkButton(
            buttons, text="Abrir Packet Tracer", width=150, height=34,
            fg_color=COLORS["bg_card_hover"], command=self._open_packet_tracer,
        )
        self._btn_open_pt.pack(side="left", padx=(8, 0))

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        footer.grid_columnconfigure(0, weight=1)

        self._progress_label = ctk.CTkLabel(
            footer, text="Listo.", anchor="w", font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"],
        )
        self._progress_label.grid(row=0, column=0, sticky="w")
        self._progress = ctk.CTkProgressBar(
            footer, height=8, progress_color=COLORS["accent"], fg_color=COLORS["border"],
        )
        self._progress.set(0)
        self._progress.grid(row=1, column=0, sticky="ew", pady=(4, 10))

        actions = ctk.CTkFrame(footer, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="ew")
        self._btn_install = ctk.CTkButton(
            actions, text="Instalar Seleccionados", width=230, height=40,
            font=ctk.CTkFont(size=14, weight="bold"), command=self._on_install,
        )
        self._btn_install.pack(side="left")
        ctk.CTkButton(
            actions, text="Exportar Script (.ps1)", width=200, height=40,
            font=ctk.CTkFont(size=14), fg_color=COLORS["bg_card_hover"],
            hover_color=COLORS["border"], command=self._on_export,
        ).pack(side="left", padx=10)
        ctk.CTkButton(
            actions, text="Actualizar Todo", width=150, height=40,
            font=ctk.CTkFont(size=14), fg_color=COLORS["bg_card_hover"],
            hover_color=COLORS["border"], command=self._on_upgrade_all,
        ).pack(side="left", padx=(0, 10))
        ctk.CTkButton(
            actions, text="Actualizar VirtualBox", width=180, height=40,
            font=ctk.CTkFont(size=14), fg_color=COLORS["bg_card_hover"],
            hover_color=COLORS["border"], command=self._on_update_virtualbox,
        ).pack(side="left", padx=(0, 10))
        self._btn_cancel = ctk.CTkButton(
            actions, text="Cancelar", width=110, height=40, state="disabled",
            font=ctk.CTkFont(size=14), fg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"], command=self._on_cancel,
        )
        self._btn_cancel.pack(side="left")

    def _selected_packages(self) -> list[Package]:
        return [pkg for pid, pkg in self._packages.items() if self._vars[pid].get()]

    def _refresh_counter(self) -> None:
        count = len(self._selected_packages())
        self._counter.configure(text=f"{count} de {len(self._packages)} seleccionados")

    def _set_all(self, value: int) -> None:
        for var in self._vars.values():
            var.set(value)
        self._refresh_counter()

    def _set_status(self, winget_id: str, state: str) -> None:
        symbol, color = _STATUS[state]
        self._status_labels[winget_id].configure(text=symbol, text_color=color)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        idle_state = "disabled" if busy else "normal"
        self._btn_install.configure(state=idle_state)
        self._btn_pt.configure(state=idle_state)
        self._btn_open_pt.configure(state=idle_state)
        self._btn_cancel.configure(state="normal" if busy else "disabled")

    def _progress_set(self, fraction: float, text: str) -> None:
        self._progress.stop()
        self._progress.configure(mode="determinate")
        self._progress.set(fraction)
        self._progress_label.configure(text=text)

    def _progress_busy(self, text: str) -> None:
        """Barra sin porcentaje, para tareas de duración desconocida."""
        self._progress.configure(mode="indeterminate")
        self._progress.start()
        self._progress_label.configure(text=text)

    def _open_installers_dir(self) -> None:
        try:
            os.makedirs(INSTALLERS_DIR, exist_ok=True)
            os.startfile(INSTALLERS_DIR)  # type: ignore[attr-defined]
        except (AttributeError, OSError):
            self.app.log(f"Carpeta de instaladores: {INSTALLERS_DIR}", "info")

    def _on_install(self) -> None:
        if self._busy:
            return
        selected = self._selected_packages()
        if not selected:
            messagebox.showinfo(APP_NAME, "Marca al menos un programa para instalar.", parent=self)
            return

        for winget_id in self._status_labels:
            self._set_status(winget_id, "")
        for package in selected:
            self._set_status(package.winget_id, "wait")

        self._set_busy(True)
        self.app.runner.reset()
        self._progress_set(0, f"Preparando la instalación de {len(selected)} programa(s)…")
        self.app.tasks.run_bg(
            self._install_worker, selected,
            on_done=self._on_install_done, on_error=self._on_worker_error, name="winget-install",
        )

    def _install_worker(self, packages: list[Package]) -> dict:
        """HILO SECUNDARIO. Aquí no se toca ningún widget: todo va por `ui(...)` y `log(...)`."""
        log, runner, ui = self.app.log, self.app.runner, self.app.tasks.call_soon
        total = len(packages)
        results: dict[str, list[Package]] = {"ok": [], "already": [], "fail": [], "skip": []}

        log(f"=== Instalación con winget: {total} programa(s) ===", "info")
        version = winget.get_winget_version()
        if version is None:
            log("winget no está disponible en este equipo.", "err")
            log("Instala o actualiza «Instalador de aplicación» (App Installer) desde Microsoft Store.", "warn")
            for package in packages:
                ui(self._set_status, package.winget_id, "skip")
            results["skip"] = list(packages)
            return results
        log(f"winget {version} detectado.", "ok")

        for index, package in enumerate(packages, start=1):
            if runner.cancelled:
                self._skip_rest(packages[index - 1:], results)
                break

            ui(self._set_status, package.winget_id, "run")
            ui(self._progress_set, (index - 1) / total, f"Instalando {index}/{total}: {package.name}")
            log(f"[{index}/{total}] {package.name}  ({package.winget_id})", "info")

            rc = runner.run(winget.install_command(package.winget_id))

            if runner.cancelled:
                self._skip_rest(packages[index - 1:], results)
                break

            kind = winget.classify_exit_code(rc)
            results[kind].append(package)
            ui(self._set_status, package.winget_id, kind)
            if kind == "ok":
                log(f"✔ {package.name}: instalado correctamente.", "ok")
            elif kind == "already":
                log(f"✔ {package.name}: ya estaba instalado (sin cambios).", "ok")
            else:
                log(f"✖ {package.name}: ha fallado ({winget.describe_exit_code(rc)}).", "err")

        correct = len(results["ok"]) + len(results["already"])
        clean = not results["fail"] and not results["skip"]
        log(
            f"=== Resumen: {correct} correcto(s), {len(results['fail'])} con error, "
            f"{len(results['skip'])} sin instalar ===",
            "ok" if clean else "warn",
        )
        if results["fail"]:
            log("Con error: " + ", ".join(p.name for p in results["fail"]), "err")
        return results

    def _skip_rest(self, packages: list[Package], results: dict) -> None:
        """HILO SECUNDARIO: marca como «sin instalar» lo que quedó pendiente al cancelar."""
        for package in packages:
            results["skip"].append(package)
            self.app.tasks.call_soon(self._set_status, package.winget_id, "skip")
        self.app.log("Instalación cancelada por el usuario.", "warn")

    def _on_install_done(self, results: dict) -> None:
        self._set_busy(False)
        total = sum(len(v) for v in results.values())
        done = len(results["ok"]) + len(results["already"]) + len(results["fail"])
        correct = len(results["ok"]) + len(results["already"])
        fraction = done / total if total else 0
        if results["skip"]:
            self._progress_set(fraction, f"Detenido: {correct} correcto(s), {len(results['skip'])} sin instalar.")
        else:
            self._progress_set(1.0, f"Terminado: {correct} correcto(s), {len(results['fail'])} con error.")

    def _on_packet_tracer(self) -> None:
        if self._busy:
            return
        installed = find_packet_tracer_executable()
        if installed:
            if self.app.confirm(
                "Packet Tracer ya está instalado",
                "Se ha encontrado PacketTracer.exe en este equipo.\n\n¿Quieres abrirlo?",
            ):
                self._launch_packet_tracer(installed)
            return
        try:
            os.makedirs(INSTALLERS_DIR, exist_ok=True)
        except OSError:
            pass
        installer = find_local_installer(INSTALLERS_DIR)
        if installer is None:
            self.app.log("No se encontró el instalador de Packet Tracer.", "err")
            self.app.log(
                f"Copia el .exe de Cisco (su nombre debe contener «PacketTracer») en: {INSTALLERS_DIR}",
                "warn",
            )
            messagebox.showwarning(
                APP_NAME,
                "No se encontró ningún instalador de Packet Tracer.\n\n"
                f"Copia el .exe en:\n{INSTALLERS_DIR}\n\n"
                "El nombre del archivo debe contener «PacketTracer».",
                parent=self,
            )
            return

        self._set_busy(True)
        self.app.runner.reset()
        self._progress_busy("Abriendo el instalador de Packet Tracer...")
        self.app.tasks.run_bg(
            self._packet_tracer_worker, installer,
            on_done=self._on_packet_tracer_done, on_error=self._on_worker_error, name="packet-tracer",
        )

    def _packet_tracer_worker(self, installer: str) -> dict:
        """Lanza el instalador interactivo y verifica el binario resultante."""
        self.app.log(f"=== Packet Tracer: {os.path.basename(installer)} ===", "info")
        installed = find_packet_tracer_executable()
        if installed:
            self.app.log(f"Packet Tracer ya está instalado: {installed}", "info")
            return {"status": "already", "executable": installed, "returncode": 0}

        self.app.log(
            "Se abrirá el asistente oficial de Cisco. Completa sus pasos para finalizar.",
            "warn",
        )
        try:
            self._pt_process = subprocess.Popen([installer], cwd=os.path.dirname(installer))
            returncode = self._pt_process.wait()
        except OSError as exc:
            self.app.log(f"No se pudo iniciar el instalador: {exc}", "err")
            return {"status": "fail", "executable": "", "returncode": -1}
        finally:
            self._pt_process = None

        installed = find_packet_tracer_executable()
        if installed:
            self.app.log(f"✔ Instalación verificada: {installed}", "ok")
            return {"status": "ok", "executable": installed, "returncode": returncode}
        self.app.log(
            f"El instalador terminó con código {returncode}, pero no se encontró "
            "PacketTracer.exe. No se marcará como instalado.",
            "err",
        )
        return {"status": "not_verified", "executable": "", "returncode": returncode}

    def _on_packet_tracer_done(self, result: dict) -> None:
        self._set_busy(False)
        text = {
            "ok": "Packet Tracer instalado y verificado.",
            "already": "Packet Tracer ya estaba instalado.",
            "not_verified": "No se pudo verificar Packet Tracer; revisa el asistente.",
            "fail": "No se pudo abrir el instalador de Packet Tracer.",
        }[result["status"]]
        success = result["status"] in ("ok", "already")
        self._progress_set(1.0 if success else 0.0, text)
        if success and self.app.confirm(
            "Packet Tracer disponible",
            "La instalación está verificada. ¿Quieres abrir Packet Tracer ahora?",
        ):
            self._launch_packet_tracer(result["executable"])

    def _open_packet_tracer(self) -> None:
        executable = find_packet_tracer_executable()
        if not executable:
            self.app.notify(
                APP_NAME,
                "No se encontró PacketTracer.exe. Vuelve a ejecutar el instalador oficial.",
                "warn",
            )
            return
        self._launch_packet_tracer(executable)

    def _launch_packet_tracer(self, executable: str) -> None:
        try:
            subprocess.Popen([executable], cwd=os.path.dirname(executable))
            self.app.log(f"Abriendo Packet Tracer: {executable}", "ok")
        except OSError as exc:
            self.app.notify(APP_NAME, f"No se pudo abrir Packet Tracer:\n{exc}", "error")

    def _on_export(self) -> None:
        selected = self._selected_packages()
        if not selected:
            messagebox.showinfo(APP_NAME, "Marca al menos un programa para exportar el script.", parent=self)
            return

        path = filedialog.asksaveasfilename(
            parent=self,
            title="Exportar script de PowerShell",
            initialdir=APP_DIR,
            initialfile=f"SMR_Despliegue_{datetime.now():%Y%m%d_%H%M}.ps1",
            defaultextension=".ps1",
            filetypes=[("Script de PowerShell", "*.ps1"), ("Todos los archivos", "*.*")],
        )
        if not path:
            return

        try:
            save_script(path, build_winget_script(selected, hostname=socket.gethostname()))
        except OSError as exc:
            self.app.log(f"No se pudo guardar el script: {exc}", "err")
            messagebox.showerror(APP_NAME, f"No se pudo guardar el script:\n{exc}", parent=self)
            return

        self.app.log(f"✔ Script exportado con {len(selected)} programa(s): {path}", "ok")
        self.app.log(
            f'Ejecútalo como Administrador:  powershell -ExecutionPolicy Bypass -File "{path}"',
            "dim",
        )

    def _on_cancel(self) -> None:
        self.app.log("Cancelando…", "warn")
        self._btn_cancel.configure(state="disabled")
        if self._pt_process is not None and self._pt_process.poll() is None:
            self._pt_process.terminate()
        self.app.runner.cancel()

    def _on_upgrade_all(self) -> None:
        if self._busy:
            return
        if not self.app.confirm(
            "Actualizar software",
            "Se actualizaran todos los paquetes que tenga winget registrados.\n\n¿Continuar?",
        ):
            return
        self._set_busy(True)
        self.app.runner.reset()
        self._progress_busy("Comprobando y actualizando paquetes con winget...")
        self.app.tasks.run_bg(
            self._upgrade_all_worker,
            on_done=self._on_upgrade_done,
            on_error=self._on_worker_error,
            name="winget-upgrade-all",
        )

    def _upgrade_all_worker(self) -> str:
        rc = self.app.runner.run(winget.upgrade_all_command())
        if self.app.runner.cancelled:
            return "cancel"
        return "ok" if rc == 0 else f"fail:{rc}"

    def _on_update_virtualbox(self) -> None:
        if self._busy:
            return
        if not self.app.confirm(
            "Actualizar VirtualBox",
            "Se comprobara si VirtualBox tiene una version nueva y se actualizara cuando winget lo permita.",
        ):
            return
        self._set_busy(True)
        self.app.runner.reset()
        self._progress_busy("Comprobando la ultima version de VirtualBox...")
        self.app.tasks.run_bg(
            lambda: self.app.runner.run([
                "winget", "upgrade",
                "--id", "Oracle.VirtualBox",
                "-e",
                "--silent",
                "--accept-package-agreements",
                "--accept-source-agreements",
            ]),
            on_done=lambda rc: self._on_single_upgrade_done("VirtualBox", rc),
            on_error=self._on_worker_error,
            name="virtualbox-upgrade",
        )

    def _on_upgrade_done(self, result: str) -> None:
        self._set_busy(False)
        if result == "cancel":
            text = "Actualizacion cancelada."
        elif result == "ok":
            text = "Actualizacion masiva completada."
        else:
            text = f"Actualizacion masiva finalizada con {result.replace('fail:', 'codigo ')}."
        self._progress_set(1.0 if result == "ok" else 0.0, text)

    def _on_single_upgrade_done(self, name: str, rc: int) -> None:
        self._set_busy(False)
        if rc == 0:
            self.app.log(f"✔ {name}: actualizado a la ultima version disponible.", "ok")
            self._progress_set(1.0, f"{name} actualizado.")
        else:
            self.app.log(f"{name}: no habia actualizacion o winget termino con codigo {rc}.", "warn")
            self._progress_set(0.0, f"{name}: sin cambios o no disponible.")

    def _on_worker_error(self, exc: Exception, tb: str) -> None:
        self._set_busy(False)
        self._progress_set(0, "Error inesperado (ver consola).")
        self.app.log(f"Error inesperado: {exc}", "err")
        for line in tb.strip().splitlines():
            self.app.log(line, "dim")
