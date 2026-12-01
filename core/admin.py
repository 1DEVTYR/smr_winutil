"""Comprobación de privilegios de Administrador y elevación mediante UAC."""

import ctypes
import os
import subprocess
import sys

from .config import APP_DIR, FROZEN, IS_WINDOWS


def is_admin() -> bool:
    """True si el proceso actual ya tiene privilegios de Administrador."""
    if not IS_WINDOWS:
        return hasattr(os, "geteuid") and os.geteuid() == 0
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    """Relanza este mismo programa pidiendo elevación (aparece el aviso UAC).

    Devuelve True si Windows aceptó lanzar el proceso elevado (el llamante debe
    cerrar la instancia actual) y False si el usuario canceló el UAC o falló.
    """
    if not IS_WINDOWS:
        return False

    if FROZEN:
        executable = sys.executable
        args = sys.argv[1:]
    else:
        executable = sys.executable
        args = [os.path.abspath(sys.argv[0])] + sys.argv[1:]

    params = subprocess.list2cmdline(args)
    try:
        result = ctypes.windll.shell32.ShellExecuteW(  # type: ignore[attr-defined]
            None, "runas", executable, params, APP_DIR, 1
        )
    except Exception:
        return False
    return int(result) > 32


def fatal_dialog(title: str, message: str) -> None:
    """Muestra un error aunque todavía no exista la interfaz (sin depender de Tk)."""
    if IS_WINDOWS:
        try:
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
            return
        except Exception:
            pass
    print(f"[{title}] {message}", file=sys.stderr)
