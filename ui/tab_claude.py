"""Panel independiente para Claude Code local."""

import shutil
import subprocess
import urllib.error
import webbrowser
from tkinter import filedialog, messagebox

import customtkinter as ctk

from core.config import APP_DIR, APP_NAME, COLORS
from .base_tab import BaseTab
from .tab_ai import (
    CLAUDE_CODE_INSTALL_URL,
    CLAUDE_CODE_MODEL,
    ensure_web_ollama_service,
    find_claude_code_executable,
    find_ollama_executable,
    install_ollama_and_start,
    ollama_request,
    start_local_claude_code,
)
from .claude_web import ensure_claude_web_server, stop_claude_web_server


class ClaudeCodeTab(BaseTab):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._busy = False
        self._chat_ready = False
        self._workspace = APP_DIR
        self.grid_columnconfigure(0, weight=1)

        header = self.make_header(
            "Claude Code · Panel independiente",
            "Entorno de programación local separado del chat y los modelos de JARVIS.",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        status = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=10)
        status.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        status.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            status, text="REQUISITOS", anchor="w",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=COLORS["accent"],
        ).grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(14, 8))
        self._client_status = self._add_status(status, 1, "Cliente Claude Code")
        self._ollama_status = self._add_status(status, 2, "Motor Ollama")
        self._model_status = self._add_status(status, 3, "Modelo de código")

        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=2, column=0, sticky="ew")
        self._refresh_button = ctk.CTkButton(
            controls, text="Comprobar requisitos", command=self.refresh_status,
        )
        self._refresh_button.pack(side="left", padx=(0, 8))
        self._install_ollama_button = ctk.CTkButton(
            controls, text="Instalar Ollama", fg_color=COLORS["bg_card_hover"],
            command=self.install_ollama,
        )
        self._install_ollama_button.pack(side="left", padx=4)
        self._download_button = ctk.CTkButton(
            controls, text="Descargar modelo de código", fg_color=COLORS["bg_card_hover"],
            command=self.download_model,
        )
        self._download_button.pack(side="left", padx=4)
        ctk.CTkButton(
            controls, text="Guía oficial Claude Code", fg_color=COLORS["bg_card_hover"],
            command=lambda: webbrowser.open(CLAUDE_CODE_INSTALL_URL),
        ).pack(side="left", padx=4)

        workspace_controls = ctk.CTkFrame(self, fg_color="transparent")
        workspace_controls.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ctk.CTkButton(
            workspace_controls, text="Elegir carpeta de trabajo",
            fg_color=COLORS["bg_card_hover"], command=self._choose_workspace,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            workspace_controls, text="Abrir en VS Code",
            fg_color=COLORS["bg_card_hover"], command=self._open_vscode_workspace,
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            workspace_controls, text="Copiar comando para terminal VS Code",
            fg_color=COLORS["bg_card_hover"], command=self._copy_vscode_command,
        ).pack(side="left", padx=4)
        self._workspace_label = ctk.CTkLabel(
            self, text=f"Carpeta: {self._workspace}", anchor="w",
            text_color=COLORS["text_dim"], wraplength=800,
        )
        self._workspace_label.grid(row=4, column=0, sticky="ew", pady=(4, 0))

        self._web_chat_button = ctk.CTkButton(
            self, text="Abrir interfaz web de chat", height=44,
            fg_color=COLORS["accent"], state="disabled",
            command=self.open_web_chat,
        )
        self._web_chat_button.grid(row=5, column=0, sticky="ew", pady=(10, 8))
        self._launch_button = ctk.CTkButton(
            self, text="Iniciar Claude Code con Ollama",
            height=44, fg_color=COLORS["accent_soft"],
            command=self.launch_claude_code,
        )
        self._launch_button.grid(row=6, column=0, sticky="ew", pady=(0, 8))
        self._message = ctk.CTkLabel(
            self,
            text=(
                "Abre la misma carpeta en VS Code y Claude Code. También puedes copiar "
                "el comando local y ejecutarlo en la terminal integrada."
            ),
            anchor="w", justify="left", wraplength=800,
            text_color=COLORS["text_dim"],
        )
        self._message.grid(row=7, column=0, sticky="ew")

    def _choose_workspace(self):
        workspace = filedialog.askdirectory(
            title="Selecciona la carpeta para Claude Code",
            initialdir=self._workspace, mustexist=True,
        )
        if workspace:
            self._workspace = workspace
            self._workspace_label.configure(text=f"Carpeta: {workspace}")

    def _open_vscode_workspace(self):
        code = shutil.which("code")
        if not code:
            self._message.configure(
                text="No se encontró el comando `code`. Instala VS Code y habilita su CLI."
            )
            webbrowser.open("https://code.visualstudio.com/download")
            return
        if not self.app.confirm(
            "Abrir VS Code",
            "VS Code y su terminal integrada heredarán los permisos de administrador de "
            "SMR WinUtil. ¿Quieres abrir esta carpeta?",
        ):
            return
        command = subprocess.list2cmdline([code, "--new-window", self._workspace])
        try:
            subprocess.Popen(
                command, shell=True, cwd=self._workspace,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as exc:
            self._message.configure(text=f"No se pudo abrir VS Code: {exc}")
            self.app.log(f"Claude Code: no se pudo abrir VS Code: {exc}", "err")
            return
        self._message.configure(
            text="Workspace abierto en VS Code. Usa su terminal integrada para iniciar Claude Code local."
        )

    def _copy_vscode_command(self):
        command = f"ollama launch claude --model {CLAUDE_CODE_MODEL}"
        self.clipboard_clear()
        self.clipboard_append(command)
        self._message.configure(
            text="Comando copiado. Pégalo en la terminal integrada de VS Code dentro de la carpeta elegida."
        )

    @staticmethod
    def _add_status(parent, row, label):
        ctk.CTkLabel(
            parent, text=label, anchor="w",
            font=ctk.CTkFont(size=13), text_color=COLORS["text"],
        ).grid(row=row, column=0, sticky="w", padx=16, pady=5)
        value = ctk.CTkLabel(
            parent, text="Sin comprobar", anchor="w",
            font=ctk.CTkFont(size=13), text_color=COLORS["text_dim"],
        )
        value.grid(row=row, column=1, sticky="ew", padx=16, pady=5)
        return value

    def on_show(self):
        self.refresh_status()

    def _set_busy(self, busy):
        self._busy = busy
        state = "disabled" if busy else "normal"
        self._refresh_button.configure(state=state)
        self._install_ollama_button.configure(state=state)
        self._download_button.configure(state=state)
        self._launch_button.configure(state=state)
        self._web_chat_button.configure(
            state="disabled" if busy or not self._chat_ready else "normal",
        )

    def refresh_status(self):
        if self._busy:
            return
        self._set_busy(True)
        self._message.configure(text="Comprobando cliente, Ollama y modelo local…")
        self.app.tasks.run_bg(
            self._read_status,
            on_done=self._show_status,
            on_error=self._on_error,
            name="claude-code-status",
        )

    @staticmethod
    def _read_status():
        claude_path = find_claude_code_executable()
        ollama_path = find_ollama_executable()
        ollama_ready = False
        model_ready = False
        ollama_error = ""
        if ollama_path:
            try:
                models = ollama_request("/api/tags", timeout=3).get("models", [])
                ollama_ready = True
                model_ready = any(
                    item.get("name") == CLAUDE_CODE_MODEL for item in models
                )
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                ollama_error = str(exc)
        return {
            "claude_installed": bool(claude_path),
            "ollama_installed": bool(ollama_path),
            "ollama_ready": ollama_ready,
            "model_ready": model_ready,
            "ollama_error": ollama_error,
        }

    def _show_status(self, data):
        self._set_busy(False)
        self._client_status.configure(
            text="Instalado" if data["claude_installed"] else "No encontrado · instala el cliente oficial",
            text_color=COLORS["ok"] if data["claude_installed"] else COLORS["warn"],
        )
        self._ollama_status.configure(
            text=(
                "Disponible" if data["ollama_ready"] else
                "Instalado, pero no responde" if data["ollama_installed"] else
                "No instalado"
            ),
            text_color=COLORS["ok"] if data["ollama_ready"] else COLORS["warn"],
        )
        if data["model_ready"]:
            model_text = f"{CLAUDE_CODE_MODEL} · descargado"
            model_color = COLORS["ok"]
        elif not data["ollama_installed"]:
            model_text = "Instala Ollama para comprobarlo"
            model_color = COLORS["text_dim"]
        elif data["ollama_error"]:
            model_text = "No comprobado · " + data["ollama_error"]
            model_color = COLORS["warn"]
        else:
            model_text = f"{CLAUDE_CODE_MODEL} · pendiente de descarga"
            model_color = COLORS["warn"]
        self._model_status.configure(text=model_text, text_color=model_color)
        self._chat_ready = bool(
            data["claude_installed"] and data["ollama_ready"] and data["model_ready"]
        )
        self._web_chat_button.configure(
            state="normal" if self._chat_ready and not self._busy else "disabled",
        )
        self._message.configure(
            text=(
                "Todo listo: abre el chat web local de código. Este panel y sus conversaciones "
                "son independientes de JARVIS."
                if self._chat_ready else
                "Instala el cliente Claude Code, inicia Ollama y descarga el modelo de código "
                "para habilitar el chat web."
            )
        )

    def install_ollama(self):
        if self._busy:
            return
        self._set_busy(True)
        self._message.configure(text="Comprobando, instalando y arrancando Ollama…")
        self.app.tasks.run_bg(
            self._install_ollama_worker,
            on_done=self._on_ollama_installed,
            on_error=self._on_error,
            name="claude-install-ollama",
        )

    @staticmethod
    def _install_ollama_worker():
        return install_ollama_and_start()

    def _on_ollama_installed(self, _executable):
        self._set_busy(False)
        self._message.configure(text="Ollama está instalada y responde.")
        self.app.log("Ollama está instalada y responde.", "ok")
        self.refresh_status()

    def download_model(self):
        if self._busy:
            return
        self._set_busy(True)
        self._message.configure(text=f"Descargando {CLAUDE_CODE_MODEL}…")
        self.app.tasks.run_bg(
            self._download_model_worker,
            on_done=self._on_model_downloaded,
            on_error=self._on_error,
            name="claude-download-model",
        )

    @staticmethod
    def _download_model_worker():
        ollama = find_ollama_executable()
        if not ollama:
            raise RuntimeError("Instala Ollama antes de descargar el modelo de código.")
        ensure_web_ollama_service()
        try:
            result = subprocess.run(
                [ollama, "pull", CLAUDE_CODE_MODEL],
                capture_output=True, text=True, timeout=1800,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Se agotó el tiempo de descarga del modelo local.") from exc
        if result.returncode != 0:
            details = (result.stderr or result.stdout).strip()
            raise RuntimeError(details or f"ollama pull terminó con código {result.returncode}.")
        return result

    def _on_model_downloaded(self, result):
        self._set_busy(False)
        self.app.log(
            f"Modelo local {CLAUDE_CODE_MODEL} descargado "
            f"(código {result.returncode}).",
            "ok",
        )
        self.refresh_status()

    def launch_claude_code(self):
        if self._busy:
            return
        if not find_claude_code_executable():
            self._message.configure(
                text="No se encontró el cliente Claude Code. Instálalo desde la guía oficial."
            )
            webbrowser.open(CLAUDE_CODE_INSTALL_URL)
            return
        if not messagebox.askyesno(
            APP_NAME,
            "Claude Code podrá leer y editar archivos y ejecutar herramientas en esta carpeta. "
            "El proceso heredará los permisos de administrador de SMR WinUtil. "
            "Revisa cada solicitud antes de aprobarla. ¿Continuar?",
            parent=self,
        ):
            return
        self._set_busy(True)
        self._message.configure(text="Preparando Ollama y abriendo Claude Code…")
        self.app.tasks.run_bg(
            lambda: start_local_claude_code(self._workspace),
            on_done=self._on_started,
            on_error=self._on_error,
            name="launch-claude-code",
        )

    def open_web_chat(self):
        if not self._chat_ready or self._busy:
            return
        try:
            port = ensure_claude_web_server()
        except OSError as exc:
            self._message.configure(text=f"No se pudo iniciar el chat web local: {exc}")
            self.app.log(f"Panel Claude Code: no se pudo iniciar la interfaz web: {exc}", "err")
            return
        url = f"http://127.0.0.1:{port}"
        if not webbrowser.open(url):
            self._message.configure(text=f"No se pudo abrir el navegador. Abre {url}")
            self.app.log(f"Panel Claude Code: abre manualmente {url}", "warn")
            return
        self._message.configure(text="Interfaz web de chat local abierta en el navegador.")
        self.app.log(f"Chat web local de código abierto en {url}.", "ok")

    def _on_started(self, launch):
        self._set_busy(False)
        state = "ya estaba abierto" if launch["already_running"] else "se inició"
        self._message.configure(
            text=f"Claude Code {state} con {launch['model']} (PID {launch['pid']})."
        )
        self.app.log(self._message.cget("text"), "ok")

    def _on_error(self, exc, _traceback):
        self._set_busy(False)
        self._message.configure(text=f"No se pudo completar la operación: {exc}")
        self.app.log(f"Panel Claude Code: {exc}", "err")

    def destroy(self):
        stop_claude_web_server()
        super().destroy()
