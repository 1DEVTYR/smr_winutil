"""Utilidades para trabajar con winget (Windows Package Manager)."""

import subprocess
from typing import List, Optional

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_ALREADY_INSTALLED = 0x8A150061
_NO_UPDATE_APPLICABLE = 0x8A15002B
_NO_PACKAGE_FOUND = 0x8A150014


def get_winget_version(timeout: int = 20) -> Optional[str]:
    """Devuelve la versión de winget (p. ej. 'v1.9.25200') o None si no está disponible."""
    try:
        result = subprocess.run(
            ["winget", "--version"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return (result.stdout or "").strip() or "desconocida"


def install_command(winget_id: str) -> List[str]:
    """Comando de instalación silenciosa, tal como pide el proyecto."""
    return [
        "winget", "install",
        "--id", winget_id,
        "-e",
        "--silent",
        "--accept-package-agreements",
        "--accept-source-agreements",
    ]


def upgrade_all_command() -> List[str]:
    """Actualiza todos los paquetes administrados por winget."""
    return [
        "winget", "upgrade", "--all",
        "--silent",
        "--accept-package-agreements",
        "--accept-source-agreements",
        "--include-unknown",
    ]


def classify_exit_code(rc: int) -> str:
    """'ok' | 'already' | 'fail' según el código de salida de winget."""
    code = rc & 0xFFFFFFFF
    if code == 0:
        return "ok"
    if code in (_ALREADY_INSTALLED, _NO_UPDATE_APPLICABLE):
        return "already"
    return "fail"


def describe_exit_code(rc: int) -> str:
    """Texto corto para el log: código en hexadecimal y, si se conoce, su significado."""
    code = rc & 0xFFFFFFFF
    hint = " (no se encontró ese ID en winget)" if code == _NO_PACKAGE_FOUND else ""
    return f"código 0x{code:08X}{hint}"
