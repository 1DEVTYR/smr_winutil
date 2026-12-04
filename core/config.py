"""Configuración global, rutas y paleta de colores de SMR WinUtil."""

import os
import platform
import sys

APP_NAME = "SMR WinUtil"
APP_VERSION = "0.2.7"

IS_WINDOWS = platform.system() == "Windows"
FROZEN = getattr(sys, "frozen", False)


def get_app_dir() -> str:
    """Carpeta "junto al programa".

    - Compilado (.exe): la carpeta donde está el .exe (NO la carpeta temporal _MEIPASS).
    - Desarrollo: la carpeta raíz del proyecto (donde está main.py).

    Importante: nunca usar os.getcwd(). Al elevar con UAC, Windows arranca el
    proceso en C:\\Windows\\System32 y las rutas relativas dejarían de funcionar.
    """
    if FROZEN:
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


APP_DIR = get_app_dir()
INSTALLERS_DIR = os.path.join(APP_DIR, "instaladores")
SERVICES_FILE = os.path.join(APP_DIR, "servicios.json")

COLORS = {
    "bg_main": "#12161c",
    "bg_sidebar": "#0d1117",
    "bg_card": "#1a2029",
    "bg_card_hover": "#222b37",
    "bg_console": "#0a0d12",
    "border": "#2a3340",
    "accent": "#2f81f7",
    "accent_hover": "#1f6feb",
    "accent_soft": "#1b3a63",
    "text": "#e6edf3",
    "text_dim": "#8b949e",
    "ok": "#3fb950",
    "warn": "#d4a72c",
    "err": "#f85149",
    "danger": "#b62324",
    "danger_hover": "#d03030",
}


def windows_label() -> str:
    """Devuelve algo como 'Windows 11 (build 22631)'. Fuera de Windows, el nombre del SO."""
    if not IS_WINDOWS:
        return f"{platform.system()} {platform.release()}"
    try:
        build = sys.getwindowsversion().build  # type: ignore[attr-defined]
    except Exception:
        return f"Windows {platform.release()}"
    name = "Windows 11" if build >= 22000 else "Windows 10"
    return f"{name} (build {build})"
