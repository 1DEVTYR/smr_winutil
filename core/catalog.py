"""Catálogo de software de la Pestaña 1 (Despliegue de Aula).

Para añadir un programa basta con una línea nueva en CATALOG.
Los IDs se buscan en un terminal con:  winget search <nombre>
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class Package:
    name: str
    winget_id: str


CATALOG: Dict[str, Tuple[Package, ...]] = {
    "Virtualización y Redes": (
        Package("VirtualBox", "Oracle.VirtualBox"),
        Package("VMware Workstation Player", "VMware.WorkstationPlayer"),
        Package("Wireshark", "WiresharkFoundation.Wireshark"),
        Package("Nmap", "Insecure.Nmap"),
        Package("PuTTY", "PuTTY.PuTTY"),
        Package("WinSCP", "WinSCP.WinSCP"),
        Package("FileZilla", "TimKosse.FileZilla.Client"),
        Package("Advanced IP Scanner", "Famatech.AdvancedIPScanner"),
        Package("Tailscale", "Tailscale.Tailscale"),
        Package("ZeroTier", "ZeroTier.ZeroTierOne"),
    ),
    "Desarrollo y Git": (
        Package("Git", "Git.Git"),
        Package("GitHub Desktop", "GitHub.GitHubDesktop"),
        Package("Visual Studio Code", "Microsoft.VisualStudioCode"),
        Package("Python 3", "Python.Python.3.12"),
        Package("Python 3.13", "Python.Python.3.13"),
        Package("Node.js LTS", "OpenJS.NodeJS.LTS"),
        Package("Eclipse Temurin JDK 21", "EclipseAdoptium.Temurin.21.JDK"),
        Package("Notepad++", "Notepad++.Notepad++"),
        Package("Postman", "Postman.Postman"),
        Package("DBeaver", "DBeaver.DBeaver.Community"),
    ),
    "Utilidades Aula": (
        Package("7-Zip", "7zip.7zip"),
        Package("VLC", "VideoLAN.VLC"),
        Package("Google Chrome", "Google.Chrome"),
        Package("LibreOffice", "TheDocumentFoundation.LibreOffice"),
        Package("Mozilla Firefox", "Mozilla.Firefox"),
        Package("Adobe Acrobat Reader", "Adobe.Acrobat.Reader.64-bit"),
    ),
    "DAM / DAW": (
        Package("Android Studio", "Google.AndroidStudio"),
        Package("IntelliJ IDEA Community", "JetBrains.IntelliJIDEA.Community"),
        Package("Visual Studio Community", "Microsoft.VisualStudio.2022.Community"),
        Package("Docker Desktop", "Docker.DockerDesktop"),
        Package("Ollama", "Ollama.Ollama"),
        Package("LM Studio", "ElementLabs.LMStudio"),
        Package("MySQL Workbench", "Oracle.MySQLWorkbench"),
        Package("MongoDB Compass", "MongoDB.Compass.Full"),
        Package("PowerToys", "Microsoft.PowerToys"),
    ),
    "ASIR / Seguridad": (
        Package("Remote Desktop Manager", "Devolutions.RemoteDesktopManager"),
        Package("MobaXterm", "Mobatek.MobaXterm"),
        Package("OpenVPN", "OpenVPNTechnologies.OpenVPN"),
        Package("Sysinternals Suite", "Microsoft.Sysinternals.Suite"),
        Package("PowerShell 7", "Microsoft.PowerShell"),
        Package("Windows Terminal", "Microsoft.WindowsTerminal"),
        Package("Visual Studio Build Tools", "Microsoft.VisualStudio.2022.BuildTools"),
    ),
}


def all_packages() -> List[Package]:
    return [pkg for group in CATALOG.values() for pkg in group]
