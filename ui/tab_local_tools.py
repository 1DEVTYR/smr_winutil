"""Paneles para agentes locales y automatización con n8n."""

import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import webbrowser
from tkinter import filedialog

import customtkinter as ctk

from core.config import APP_DIR, COLORS
from .base_tab import BaseTab
from .local_agents_web import (
    open_local_agent_chat_web,
    stop_local_agent_chat_web_servers,
)
from .tab_ai import (
    ensure_web_ollama_service,
    find_ollama_executable,
    find_winget_executable,
    install_ollama_and_start,
    ollama_request,
    open_local_chat_web,
    stop_local_chat_web_server,
)


CODE_MODEL = "qwen3.5:4b"
N8N_URL = "http://127.0.0.1:5678"
OPENCLAW_INSTALLER = "iwr -useb https://openclaw.ai/install.ps1 | iex"
HERMES_INSTALLER = "iex (irm https://hermes-agent.nousresearch.com/install.ps1)"


def _find_cli(name, candidates=()):
    executable = shutil.which(name)
    if executable:
        return executable
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    return ""


def find_node_executable():
    return _find_cli("node", (
        os.path.join(os.environ.get("ProgramFiles", ""), "nodejs", "node.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "nodejs", "node.exe"),
    ))


def find_npm_executable():
    return _find_cli("npm", (
        os.path.join(os.environ.get("ProgramFiles", ""), "nodejs", "npm.cmd"),
        os.path.join(os.environ.get("APPDATA", ""), "npm", "npm.cmd"),
    ))


def find_openclaw_executable():
    return _find_cli("openclaw", (
        os.path.join(os.environ.get("APPDATA", ""), "npm", "openclaw.cmd"),
    ))


def find_hermes_executable():
    return _find_cli("hermes", (
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "hermes", "bin", "hermes.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "hermes", "bin", "hermes.cmd"),
    ))


def find_codex_executable():
    return _find_cli("codex", (
        os.path.join(os.environ.get("APPDATA", ""), "npm", "codex.cmd"),
    ))


def find_n8n_executable():
    return _find_cli("n8n", (
        os.path.join(os.environ.get("APPDATA", ""), "npm", "n8n.cmd"),
    ))


def install_nodejs():
    winget = find_winget_executable()
    if not winget:
        raise RuntimeError(
            "WinGet no está disponible. Instala Node.js LTS desde https://nodejs.org/ "
            "y reinicia SMR WinUtil."
        )
    try:
        result = subprocess.run(
            [
                winget, "install", "--id", "OpenJS.NodeJS.LTS", "-e", "--silent",
                "--accept-package-agreements", "--accept-source-agreements",
            ],
            capture_output=True, text=True, errors="replace", timeout=900,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("WinGet tardó demasiado instalando Node.js LTS.") from exc
    if result.returncode != 0 and not find_node_executable():
        details = (result.stderr or result.stdout).strip()
        raise RuntimeError(details or f"WinGet terminó con código {result.returncode}.")
    if not find_node_executable() or not find_npm_executable():
        raise RuntimeError(
            "Node.js se instaló, pero esta sesión aún no encuentra node/npm. "
            "Cierra y vuelve a abrir SMR WinUtil."
        )
    return find_node_executable()


def install_npm_package(package):
    npm = find_npm_executable()
    if not npm:
        raise RuntimeError("Instala Node.js LTS antes de instalar esta herramienta.")
    args = [npm, "install", "--global", package]
    try:
        if npm.lower().endswith((".cmd", ".bat")):
            result = subprocess.run(
                subprocess.list2cmdline(args), shell=True,
                capture_output=True, text=True, errors="replace", timeout=1800,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        else:
            result = subprocess.run(
                args, capture_output=True, text=True, errors="replace", timeout=1800,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Se agotó el tiempo instalando {package} con npm.") from exc
    if result.returncode != 0:
        details = (result.stderr or result.stdout).strip()
        raise RuntimeError(details or f"npm terminó con código {result.returncode}.")
    return package


def start_local_cli(executable, args, cwd=APP_DIR, env=None):
    command = subprocess.list2cmdline([executable, *args])
    return subprocess.Popen(
        command, shell=True, cwd=cwd, env=env,
        creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
    )


def is_n8n_available(timeout=0.5):
    try:
        with urllib.request.urlopen(N8N_URL + "/healthz", timeout=timeout) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def build_n8n_environment(source=None):
    env = dict(os.environ if source is None else source)
    env.update({
        "N8N_HOST": "127.0.0.1",
        "N8N_LISTEN_ADDRESS": "127.0.0.1",
        "N8N_PORT": "5678",
        "N8N_PROTOCOL": "http",
    })
    return env


def start_n8n_local():
    if is_n8n_available():
        return None
    executable = find_n8n_executable()
    if not executable:
        raise RuntimeError("Instala n8n antes de iniciarlo.")
    process = start_local_cli(
        executable, ["start"], env=build_n8n_environment(),
    )
    for _attempt in range(30):
        if process.poll() is not None:
            raise RuntimeError(
                "n8n se cerró durante el inicio. Revisa la ventana de consola de n8n."
            )
        if is_n8n_available():
            return process
        time.sleep(1)
    stop_local_process(process)
    raise RuntimeError("n8n no respondió en http://127.0.0.1:5678.")


def stop_local_process(process):
    if process is None or process.poll() is not None:
        return
    if os.name == "nt":
        result = subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True, text=True, timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode != 0 and process.poll() is None:
            details = (result.stderr or result.stdout).strip()
            raise RuntimeError(details or f"taskkill terminó con código {result.returncode}.")
    else:
        process.terminate()


def launch_official_installer(script):
    return subprocess.Popen(
        [
            "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-NoExit", "-Command", script,
        ],
        creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
    )


class LocalToolsTab(BaseTab):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._busy = False
        self._status_checking = False
        self._n8n_process = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.make_header(
            "Agentes locales y automatización",
            "OpenClaw, Hermes, Codex y n8n en este equipo; los paneles web se limitan a localhost.",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 10))

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.grid_columnconfigure((0, 1), weight=1)
        self._build_runtime_card(scroll)
        self._build_openclaw_card(scroll)
        self._build_hermes_card(scroll)
        self._build_codex_card(scroll)
        self._build_n8n_card(scroll)
        self.refresh_status()

    def _card(self, parent, row, column, title, description, color, columnspan=1):
        card = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=12)
        card.grid(
            row=row, column=column, sticky="nsew",
            columnspan=columnspan,
            padx=(0, 6) if column == 0 else (6, 0), pady=6,
        )
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            card, text=title, anchor="w",
            font=ctk.CTkFont(size=17, weight="bold"), text_color=color,
        ).grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 4))
        ctk.CTkLabel(
            card, text=description, anchor="w", justify="left", wraplength=360,
            font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"],
        ).grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))
        status = ctk.CTkLabel(
            card, text="Comprobando…", anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"), text_color=COLORS["text_dim"],
        )
        status.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))
        controls = ctk.CTkFrame(card, fg_color="transparent")
        controls.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 12))
        return card, status, controls

    def _build_runtime_card(self, parent):
        _card, self._runtime_status, controls = self._card(
            parent, 0, 0, "BASE LOCAL · OLLAMA + NODE.JS",
            "Ollama sirve modelos en 127.0.0.1:11434. Node.js LTS es necesario para Codex y n8n. "
            "Abre el chat web JARVIS con modelos Ollama y memoria Obsidian. "
            "Los agentes lanzados heredan permisos de administrador.",
            COLORS["accent"], columnspan=2,
        )
        ctk.CTkButton(
            controls, text="Instalar Ollama", command=self._install_ollama,
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Instalar Node.js LTS", command=self._install_node,
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Descargar modelo Codex", command=self._download_code_model,
            fg_color=COLORS["accent"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Abrir JARVIS web", command=self._open_chat_web,
            fg_color=COLORS["accent"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Actualizar estado", command=self.refresh_status,
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="right", padx=3)

    def _build_openclaw_card(self, parent):
        _card, self._openclaw_status, controls = self._card(
            parent, 1, 0, "OPENCLAW",
            "Asistente local con Gateway y dashboard. El instalador oficial abre una consola visible para completar el alta.",
            "#ff9f43",
        )
        ctk.CTkButton(
            controls, text="Instalar / configurar", command=self._install_openclaw,
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Abrir dashboard", command=self._open_openclaw,
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Abrir chat web",
            command=lambda: self._open_agent_chat_web("openclaw"),
            fg_color=COLORS["accent"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Guía oficial",
            command=lambda: webbrowser.open("https://docs.openclaw.ai/platforms/windows"),
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="right", padx=3)

    def _build_hermes_card(self, parent):
        _card, self._hermes_status, controls = self._card(
            parent, 1, 1, "HERMES AGENT",
            "Agente local de Nous Research. Tras instalarlo, configura el proveedor Ollama con `hermes model`.",
            "#d6b4fc",
        )
        ctk.CTkButton(
            controls, text="Instalar Hermes", command=self._install_hermes,
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Abrir Hermes", command=self._open_hermes,
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Abrir chat web",
            command=lambda: self._open_agent_chat_web("hermes"),
            fg_color=COLORS["accent"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Guía de Ollama",
            command=lambda: webbrowser.open(
                "https://hermes-agent.nousresearch.com/docs/integrations/providers"
            ),
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="right", padx=3)

    def _build_codex_card(self, parent):
        _card, self._codex_status, controls = self._card(
            parent, 2, 0, "CODEX LOCAL",
            f"Codex CLI con el runtime local de Ollama y el modelo {CODE_MODEL}. Elige una carpeta de trabajo al iniciar.",
            "#74c0fc",
        )
        ctk.CTkButton(
            controls, text="Instalar Codex CLI", command=self._install_codex,
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Iniciar local", command=self._open_codex,
            fg_color=COLORS["accent"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Abrir chat web",
            command=lambda: self._open_agent_chat_web("codex"),
            fg_color=COLORS["accent"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Guía oficial",
            command=lambda: webbrowser.open("https://docs.ollama.com/integrations/codex"),
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="right", padx=3)

    def _build_n8n_card(self, parent):
        _card, self._n8n_status, controls = self._card(
            parent, 2, 1, "N8N · AUTOMATIZACIONES",
            "Instancia local para crear flujos. El servidor escucha solo en 127.0.0.1:5678 y no publica webhooks.",
            "#f7b955",
        )
        ctk.CTkButton(
            controls, text="Instalar n8n", command=self._install_n8n,
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Iniciar local", command=self._start_n8n,
            fg_color=COLORS["accent"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Abrir editor", command=self._open_n8n,
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            controls, text="Detener", command=self._stop_n8n,
            fg_color=COLORS["bg_card_hover"],
        ).pack(side="right", padx=3)

    def on_show(self):
        self.refresh_status()

    def refresh_status(self):
        if self._busy or self._status_checking:
            return
        self._status_checking = True
        self.app.tasks.run_bg(
            self._read_status,
            on_done=self._show_status,
            on_error=self._on_status_error,
            name="local-tools-status",
        )

    @staticmethod
    def _read_status():
        ollama_ready = False
        model_ready = False
        try:
            models = ollama_request("/api/tags", timeout=1).get("models", [])
            ollama_ready = True
            model_ready = any(
                isinstance(model, dict) and model.get("name") == CODE_MODEL
                for model in models
            )
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        n8n_ready = is_n8n_available()
        codex_installed = bool(find_codex_executable())
        return {
            "ollama_ready": ollama_ready,
            "model_ready": model_ready,
            "ollama_installed": bool(find_ollama_executable()),
            "node_ready": bool(find_node_executable() and find_npm_executable()),
            "openclaw_installed": bool(find_openclaw_executable()),
            "hermes_installed": bool(find_hermes_executable()),
            "codex_installed": codex_installed,
            "n8n_ready": n8n_ready,
            "n8n_installed": bool(find_n8n_executable()),
        }

    def _show_status(self, data):
        self._status_checking = False
        ollama_ready = data["ollama_ready"]
        model_ready = data["model_ready"]
        runtime = []
        runtime.append("Ollama activa" if ollama_ready else (
            "Ollama instalada" if data["ollama_installed"] else "Ollama no instalada"
        ))
        runtime.append("Node/npm disponible" if data["node_ready"] else "Node.js no disponible")
        runtime.append(f"{CODE_MODEL} descargado" if model_ready else f"{CODE_MODEL} pendiente")
        self._set_status(
            self._runtime_status, "  ·  ".join(runtime),
            COLORS["ok"] if ollama_ready and data["node_ready"] else COLORS["warn"],
        )
        self._set_status(
            self._openclaw_status,
            "Instalado" if data["openclaw_installed"] else "No instalado",
            COLORS["ok"] if data["openclaw_installed"] else COLORS["warn"],
        )
        self._set_status(
            self._hermes_status,
            "Instalado" if data["hermes_installed"] else "No instalado",
            COLORS["ok"] if data["hermes_installed"] else COLORS["warn"],
        )
        self._set_status(
            self._codex_status,
            "CLI instalado · modelo local listo" if data["codex_installed"] and model_ready else (
                "CLI instalado · falta el modelo local" if data["codex_installed"] else "CLI no instalado"
            ),
            COLORS["ok"] if data["codex_installed"] and model_ready else COLORS["warn"],
        )
        self._set_status(
            self._n8n_status,
            "Activo en localhost:5678" if data["n8n_ready"] else (
                "Instalado · detenido" if data["n8n_installed"] else "No instalado"
            ),
            COLORS["ok"] if data["n8n_ready"] else COLORS["warn"],
        )

    def _on_status_error(self, exc, _traceback):
        self._status_checking = False
        self.app.log(f"No se pudo comprobar el estado de agentes locales: {exc}", "err")
        self._set_status(self._runtime_status, f"Error al comprobar estado: {exc}", COLORS["err"])

    @staticmethod
    def _set_status(label, text, color):
        label.configure(text=text, text_color=color)

    def _run_task(self, worker, name, on_done=None):
        if self._busy:
            return
        self._busy = True
        self.app.tasks.run_bg(
            worker,
            on_done=lambda result: self._on_task_done(result, on_done),
            on_error=self._on_task_error,
            name=name,
        )

    def _on_task_done(self, result, callback):
        self._busy = False
        if callback is not None:
            callback(result)
        self.refresh_status()

    def _on_task_error(self, exc, _traceback):
        self._busy = False
        self.app.log(f"Agentes locales: {exc}", "err")
        self.app.notify("Agentes locales", str(exc), "error")
        self.refresh_status()

    def _confirm_official_installer(self, title, description, script):
        message = (
            f"{description}\n\nSe abrirá PowerShell visible y ejecutará el instalador oficial:\n"
            f"{script}\n\nSMR WinUtil se ejecuta como administrador; el instalador heredará "
            f"esos permisos. ¿Continuar?"
        )
        if not self.app.confirm(title, message):
            return
        try:
            launch_official_installer(script)
        except OSError as exc:
            self.app.notify(title, f"No se pudo abrir PowerShell: {exc}", "error")
            return
        self.app.log(f"Se inició el instalador oficial de {title} en PowerShell.", "info")

    def _install_openclaw(self):
        self._confirm_official_installer(
            "Instalar OpenClaw",
            "El instalador oficial descargará OpenClaw y abrirá su configuración local. "
            "Revisa las opciones de herramientas y permisos antes de habilitarlas.",
            OPENCLAW_INSTALLER,
        )

    def _install_hermes(self):
        self._confirm_official_installer(
            "Instalar Hermes Agent",
            "El instalador oficial de Nous Research instalará Hermes y sus dependencias para Windows.",
            HERMES_INSTALLER,
        )

    def _install_ollama(self):
        self._run_task(
            install_ollama_and_start, "local-tools-install-ollama",
            lambda _result: self.app.log("Ollama está lista en localhost.", "ok"),
        )

    def _install_node(self):
        if not self.app.confirm(
            "Instalar Node.js LTS",
            "Se instalará Node.js LTS para este equipo mediante WinGet.",
        ):
            return
        self._run_task(
            install_nodejs, "local-tools-install-node",
            lambda _result: self.app.log("Node.js LTS está instalado.", "ok"),
        )

    def _download_code_model(self):
        def worker():
            ollama = find_ollama_executable()
            if not ollama:
                raise RuntimeError("Instala Ollama primero desde el panel de base local.")
            ensure_web_ollama_service()
            result = subprocess.run(
                [ollama, "pull", CODE_MODEL],
                capture_output=True, text=True, errors="replace", timeout=1800,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode != 0:
                details = (result.stderr or result.stdout).strip()
                raise RuntimeError(details or f"ollama pull terminó con código {result.returncode}.")
            return CODE_MODEL

        self._run_task(
            worker, "local-tools-download-codex-model",
            lambda model: self.app.log(f"Modelo local {model} descargado.", "ok"),
        )

    def _install_codex(self):
        if not find_node_executable() or not find_npm_executable():
            self.app.notify("Instalar Codex CLI", "Instala primero Node.js LTS desde este panel.", "warn")
            return
        if not self.app.confirm(
            "Instalar Codex CLI",
            "Se instalará el paquete oficial @openai/codex mediante npm. "
            "La instalación heredará los permisos de administrador de SMR WinUtil.",
        ):
            return
        self._run_task(
            lambda: install_npm_package("@openai/codex"),
            "local-tools-install-codex",
            lambda _result: self.app.log("Codex CLI está instalado.", "ok"),
        )

    def _install_n8n(self):
        if not find_node_executable() or not find_npm_executable():
            self.app.notify("Instalar n8n", "Instala primero Node.js LTS desde este panel.", "warn")
            return
        if not self.app.confirm(
            "Instalar n8n local",
            "Se instalará n8n mediante npm. El panel lo configurará para escuchar solo en 127.0.0.1. "
            "La instalación heredará los permisos de administrador de SMR WinUtil.",
        ):
            return
        self._run_task(
            lambda: install_npm_package("n8n"),
            "local-tools-install-n8n",
            lambda _result: self.app.log("n8n está instalado.", "ok"),
        )

    @staticmethod
    def _choose_workspace(title):
        return filedialog.askdirectory(
            title=title, initialdir=APP_DIR, mustexist=True,
        )

    def _open_openclaw(self):
        executable = find_openclaw_executable()
        if not executable:
            self.app.notify("OpenClaw", "Instala OpenClaw primero desde este panel.", "warn")
            return
        if not self.app.confirm(
            "Abrir OpenClaw",
            "El Gateway puede ejecutar herramientas locales y conectar servicios que configures. "
            "Este proceso heredará los permisos de administrador de SMR WinUtil. ¿Continuar?",
        ):
            return
        try:
            start_local_cli(executable, ["dashboard"])
        except OSError as exc:
            self.app.notify("OpenClaw", f"No se pudo abrir el dashboard: {exc}", "error")

    def _open_chat_web(self):
        try:
            url = open_local_chat_web()
        except (OSError, RuntimeError) as exc:
            self.app.notify("Chat web local", f"No se pudo abrir el chat web: {exc}", "error")
            return
        self.app.log(f"Chat web local disponible en {url}.", "ok")

    def _open_agent_chat_web(self, agent_id):
        try:
            url = open_local_agent_chat_web(agent_id)
        except (OSError, RuntimeError, ValueError) as exc:
            self.app.notify(
                "Chat web local",
                f"No se pudo abrir el chat de {agent_id}: {exc}",
                "error",
            )
            return
        self.app.log(f"Chat web de {agent_id} disponible en {url}.", "ok")

    def _open_hermes(self):
        executable = find_hermes_executable()
        if not executable:
            self.app.notify("Hermes Agent", "Instala Hermes primero desde este panel.", "warn")
            return
        workspace = self._choose_workspace("Selecciona una carpeta para Hermes")
        if not workspace:
            return
        if not self.app.confirm(
            "Abrir Hermes Agent",
            "Hermes puede ejecutar herramientas en la carpeta elegida y heredará los permisos "
            "de administrador de SMR WinUtil. ¿Continuar?",
        ):
            return
        try:
            start_local_cli(executable, [], cwd=workspace)
        except OSError as exc:
            self.app.notify("Hermes Agent", f"No se pudo abrir Hermes: {exc}", "error")

    def _open_codex(self):
        executable = find_ollama_executable()
        if not find_codex_executable():
            self.app.notify("Codex local", "Instala Codex CLI primero desde este panel.", "warn")
            return
        if not executable:
            self.app.notify("Codex local", "Instala Ollama primero desde este panel.", "warn")
            return
        if not self._has_code_model():
            self.app.notify(
                "Codex local", f"Descarga primero el modelo {CODE_MODEL} desde este panel.", "warn",
            )
            return
        workspace = self._choose_workspace("Selecciona una carpeta para Codex")
        if not workspace:
            return
        if not self.app.confirm(
            "Iniciar Codex local",
            "Codex podrá leer y editar la carpeta elegida y ejecutar comandos. El proceso heredará "
            "los permisos de administrador de SMR WinUtil. ¿Continuar?",
        ):
            return
        try:
            start_local_cli(executable, ["launch", "codex"], cwd=workspace)
        except OSError as exc:
            self.app.notify("Codex local", f"No se pudo iniciar Codex: {exc}", "error")

    @staticmethod
    def _has_code_model():
        try:
            models = ollama_request("/api/tags", timeout=2).get("models", [])
        except (urllib.error.URLError, TimeoutError, OSError):
            return False
        return any(
            isinstance(model, dict) and model.get("name") == CODE_MODEL
            for model in models
        )

    def _start_n8n(self):
        if self._busy:
            return
        if not find_n8n_executable():
            self.app.notify("n8n", "Instala n8n primero desde este panel.", "warn")
            return
        if not self.app.confirm(
            "Iniciar n8n local",
            "Los flujos de n8n pueden ejecutar acciones y comandos. Este proceso heredará los "
            "permisos de administrador de SMR WinUtil y solo escuchará en 127.0.0.1. ¿Continuar?",
        ):
            return
        self._run_task(
            start_n8n_local, "local-tools-start-n8n",
            self._on_n8n_started,
        )

    def _on_n8n_started(self, process):
        if process is not None:
            self._n8n_process = process
        if not webbrowser.open(N8N_URL):
            self.app.notify("n8n", f"Abre manualmente {N8N_URL}", "warn")
        self.app.log(f"n8n local disponible en {N8N_URL}.", "ok")

    def _open_n8n(self):
        if not is_n8n_available():
            self.app.notify("n8n", "Inicia n8n local primero desde este panel.", "warn")
            return
        if not webbrowser.open(N8N_URL):
            self.app.notify("n8n", f"Abre manualmente {N8N_URL}", "warn")

    def _stop_n8n(self):
        if self._n8n_process is None:
            self.app.notify(
                "n8n",
                "SMR WinUtil no inició este proceso. Detén n8n desde la consola donde lo arrancaste.",
                "warn",
            )
            return
        try:
            stop_local_process(self._n8n_process)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            self.app.notify("n8n", f"No se pudo detener n8n: {exc}", "error")
            return
        self._n8n_process = None
        self.app.log("Se solicitó detener el proceso local de n8n.", "info")
        self.refresh_status()

    def destroy(self):
        try:
            stop_local_process(self._n8n_process)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            self.app.log(f"No se pudo detener n8n al cerrar SMR WinUtil: {exc}", "err")
        self._n8n_process = None
        stop_local_chat_web_server()
        stop_local_agent_chat_web_servers()
        super().destroy()
