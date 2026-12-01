"""Instaladores locales (.exe) que se guardan en la carpeta /instaladores."""

import os
import re
import winreg
from typing import Optional, Sequence

PT_KEYWORDS = ("packet", "tracer")
PT_SILENT_ARGS = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"]
PT_FALLBACK_ARGS = ["/S"]


def find_local_installer(folder: str, keywords: Sequence[str] = PT_KEYWORDS) -> Optional[str]:
    """Busca en `folder` un .exe cuyo nombre contenga todas las palabras clave.

    Ignora mayúsculas, espacios, guiones y guiones bajos, de modo que encuentra
    'PacketTracer_821_64bit_setup.exe' y 'Cisco Packet Tracer 8.2.2 Windows.exe'.
    Si hay varios, devuelve el más reciente.
    """
    if not os.path.isdir(folder):
        return None
    candidates = []
    for entry in os.scandir(folder):
        if not entry.is_file() or not entry.name.lower().endswith(".exe"):
            continue
        compact = re.sub(r"[\s_\-.]+", "", entry.name.lower())
        if all(word in compact for word in keywords):
            candidates.append((entry.stat().st_mtime, entry.path))
    return max(candidates)[1] if candidates else None


def find_packet_tracer_executable() -> Optional[str]:
    """Find Packet Tracer using its uninstall registry entry and common install paths."""
    roots = [
        r"C:\Program Files\Cisco Packet Tracer",
        r"C:\Program Files (x86)\Cisco Packet Tracer",
    ]
    for parent in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if not parent or not os.path.isdir(parent):
            continue
        try:
            roots.extend(
                entry.path for entry in os.scandir(parent)
                if entry.is_dir() and entry.name.lower().startswith("cisco packet tracer")
            )
        except OSError:
            continue
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for key_path in (
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
            r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
        ):
            try:
                with winreg.OpenKey(hive, key_path) as root:
                    for index in range(winreg.QueryInfoKey(root)[0]):
                        try:
                            subkey_name = winreg.EnumKey(root, index)
                            with winreg.OpenKey(root, subkey_name) as subkey:
                                display_name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                                if "packet tracer" not in display_name.lower():
                                    continue
                                location = winreg.QueryValueEx(subkey, "InstallLocation")[0]
                                if location:
                                    roots.insert(0, location)
                        except OSError:
                            continue
            except OSError:
                continue

    visited = set()
    for root in roots:
        normalized = os.path.normcase(os.path.abspath(root))
        if normalized in visited or not os.path.isdir(root):
            continue
        visited.add(normalized)
        direct_candidates = (
            os.path.join(root, "bin", "PacketTracer.exe"),
            os.path.join(root, "PacketTracer.exe"),
        )
        for candidate in direct_candidates:
            if os.path.isfile(candidate):
                return candidate
        for directory, _subdirs, files in os.walk(root):
            if "PacketTracer.exe" in files:
                return os.path.join(directory, "PacketTracer.exe")
    return None
