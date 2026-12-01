"""Generador del script PowerShell (.ps1) para llevar el despliegue en un pendrive."""

import re
from datetime import datetime
from typing import Optional, Sequence

from .catalog import Package
from .config import APP_NAME, APP_VERSION

_TEMPLATE = r"""#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Despliegue de software de aula (generado por __APP__ v__VERSION__).

.DESCRIPTION
    Instala con winget los __COUNT__ programas seleccionados.
    Generado el __DATE__ en el equipo __HOST__.

.EXAMPLE
    Abre PowerShell como Administrador y ejecuta:
    powershell -ExecutionPolicy Bypass -File .\nombre_de_este_script.ps1

    Sin pausa final (para automatizar):  ... -File .\script.ps1 -SinPausa
#>
[CmdletBinding()]
param(
    [switch]$SinPausa
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host '[ERROR] winget no está disponible en este equipo.' -ForegroundColor Red
    Write-Host 'Instala o actualiza "Instalador de aplicación" desde Microsoft Store.' -ForegroundColor Yellow
    if (-not $SinPausa) { Read-Host 'Pulsa Enter para salir' }
    exit 1
}

$programas = @(
__PROGRAMS__
)

$correctos = @()
$fallidos  = @()
$total     = $programas.Count
$i         = 0

foreach ($p in $programas) {
    $i++
    Write-Host ''
    Write-Host "[$i/$total] Instalando $($p.Nombre) ($($p.Id))..." -ForegroundColor Cyan
    winget install --id $p.Id -e --silent --accept-package-agreements --accept-source-agreements

    # 0 = OK | -1978335135 = ya instalado | -1978335189 = ya está en la última versión
    if ($LASTEXITCODE -in 0, -1978335135, -1978335189) {
        Write-Host "    OK: $($p.Nombre)" -ForegroundColor Green
        $correctos += $p.Nombre
    } else {
        Write-Host "    ERROR ($LASTEXITCODE): $($p.Nombre)" -ForegroundColor Red
        $fallidos += $p.Nombre
    }
}

Write-Host ''
Write-Host '================ RESUMEN ================' -ForegroundColor Yellow
Write-Host "Correctos: $($correctos.Count) de $total" -ForegroundColor Green
if ($fallidos.Count -gt 0) {
    Write-Host "Con errores: $($fallidos -join ', ')" -ForegroundColor Red
}
if (-not $SinPausa) { Read-Host 'Pulsa Enter para salir' }
"""


def _ps_quote(text: str) -> str:
    """Literal de cadena de PowerShell entre comillas simples (se duplican las internas)."""
    return "'" + text.replace("'", "''") + "'"


def build_winget_script(
    packages: Sequence[Package],
    hostname: str = "",
    generated_at: Optional[datetime] = None,
) -> str:
    """Devuelve el texto completo del .ps1 para los paquetes indicados."""
    when = (generated_at or datetime.now()).strftime("%d/%m/%Y %H:%M")
    safe_host = re.sub(r"[^\w.\-]", "_", hostname) or "desconocido"
    lines = [
        f"    @{{ Nombre = {_ps_quote(p.name)}; Id = {_ps_quote(p.winget_id)} }}"
        for p in packages
    ]
    programs = ",\n".join(lines)

    text = _TEMPLATE
    for key, value in {
        "__APP__": APP_NAME,
        "__VERSION__": APP_VERSION,
        "__COUNT__": str(len(packages)),
        "__DATE__": when,
        "__HOST__": safe_host,
        "__PROGRAMS__": programs,
    }.items():
        text = text.replace(key, value)
    return text


def save_script(path: str, content: str) -> None:
    """Guarda el script en UTF-8 con BOM y saltos CRLF.

    Windows PowerShell 5.1 lee como ANSI los .ps1 sin BOM y estropearía las tildes.
    """
    text = content.replace("\r\n", "\n").replace("\n", "\r\n")
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        handle.write(text)
