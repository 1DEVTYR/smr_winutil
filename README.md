# SMR WinUtil v0.2.9

Herramienta técnica para Windows destinada a aulas, laboratorios y equipos administrados. Reúne despliegue de software, diagnóstico de red, mantenimiento, inventario de hardware, inteligencia artificial local y agentes de automatización.

## Descargar e instalar

[**Descargar SMR WinUtil v0.2.9 para Windows**](https://github.com/1DEVTYR/smr_winutil/raw/refs/heads/main/dist/SMR_WinUtil_v0.2.9.zip)

1. Descarga y extrae el ZIP completo.
2. Conserva `SMR_WinUtil_v0.2.9.exe` junto a `jarvis.exe`, `OPENJARVIS-LICENSE.txt`, `README.md`, `GUIA_USUARIO.md`, `LICENSE.txt` y la carpeta `assets`.
3. Ejecuta `SMR_WinUtil_v0.2.9.exe`.
4. Acepta el aviso UAC: la aplicación solicita permisos de administrador para ejecutar instalaciones y tareas de mantenimiento.

La aplicación es portable y no crea por sí sola una entrada de desinstalación.

Instalación por PowerShell:

```powershell
$ErrorActionPreference = 'Stop'
$zip = Join-Path $env:TEMP 'SMR_WinUtil_v0.2.9.zip'
$installPath = Join-Path $env:LOCALAPPDATA 'Programs\SMR_WinUtil'

Invoke-WebRequest `
  -Uri 'https://github.com/1DEVTYR/smr_winutil/raw/refs/heads/main/dist/SMR_WinUtil_v0.2.9.zip' `
  -OutFile $zip

New-Item -ItemType Directory -Path $installPath -Force | Out-Null
Expand-Archive -Path $zip -DestinationPath $installPath -Force
& (Join-Path $installPath 'SMR_WinUtil_v0.2.9.exe')
```

## Pestañas disponibles

| Pestaña | Funciones principales |
|---|---|
| **Despliegue de Aula** | Instala o actualiza software con WinGet, exporta scripts `.ps1`, cancela tareas y gestiona un instalador local asistido de Cisco Packet Tracer. |
| **Red y Servicios** | Inventario de adaptadores, tabla ARP y rutas, puertos locales, redes Wi-Fi, escaneo limitado a redes privadas, tráfico, `pktmon`, auditoría y panel web local. |
| **Mantenimiento** | Limpia temporales, ejecuta SFC, DISM, análisis de disco, Defender, DNS y Spooler; configura extensiones y archivos ocultos y activa el plan de alto rendimiento. |
| **Hardware e Informe** | Consulta CPU, memoria, GPU, placa, BIOS, discos, adaptadores y uso actual; permite actualizar datos y exportar un informe HTML. |
| **IA Local** | Prepara Ollama y OpenJarvis, descarga modelos ligeros, chatea localmente y abre JARVIS en `127.0.0.1:8765`, con integración Obsidian. |
| **Claude Code** | Comprueba e instala Ollama, descarga `qwen2.5-coder:1.5b`, inicia Claude Code con el proveedor local y abre el chat web en `127.0.0.1:8767`, compatible con la misma bóveda Obsidian. |
| **Agentes Locales** | Prepara OpenClaw, Hermes, Codex CLI y n8n; ofrece chats web Ollama independientes para OpenClaw, Hermes y Codex, con historial y memoria Obsidian propios. |

## Preparación de IA

Las funciones de IA son opcionales. Instalar SMR WinUtil no descarga automáticamente Ollama ni todos los modelos.

- En **IA Local**, usa **Instalar JARVISBuild** para instalar Ollama si hace falta, descargar el modelo seleccionado e iniciar OpenJarvis en `127.0.0.1:8000`.
- En **Claude Code**, instala primero el cliente oficial de Claude Code y pulsa **Comprobar requisitos**.
- En **Agentes Locales**, instala Node.js LTS para Codex CLI y n8n.
- En las tarjetas **OpenClaw**, **Hermes Agent** y **Codex Local**, pulsa **Abrir chat web** para abrir su panel Ollama independiente. Cada uno conserva historial y preferencia de memoria Obsidian por separado.

La primera descarga de modelos puede tardar y necesita Internet.

## Seguridad y permisos

SMR WinUtil ejecuta operaciones administrativas y puede iniciar procesos que lean, modifiquen o ejecuten acciones en el equipo. Los agentes iniciados desde la aplicación heredan sus permisos de administrador.

- Revisa cada confirmación antes de continuar.
- Usa carpetas de trabajo conocidas y confiables.
- No expongas los puertos locales a Internet.
- El escáner de red solo acepta redes privadas.
- OpenClaw, Hermes y otros agentes externos pueden conectar servicios o canales solo si los configuras.

## Privacidad y almacenamiento

Ollama, OpenJarvis, JARVIS y los chats locales funcionan en el equipo mediante direcciones `127.0.0.1`. El historial y los datos locales se conservan en el equipo. Cada chat mantiene conversaciones y memoria contextual independientes; todos pueden consultar la misma bóveda Obsidian cuando se activa esa opción.

Direcciones principales:

- JARVIS web: `http://127.0.0.1:8765`
- OpenJarvis API: `http://127.0.0.1:8000`
- Ollama: `http://127.0.0.1:11434`
- Chat local de Claude Code: `http://127.0.0.1:8767`
- Chat web de OpenClaw: `http://127.0.0.1:8768`
- Chat web de Hermes: `http://127.0.0.1:8769`
- Chat web de Codex: `http://127.0.0.1:8770`
- Panel local de red: `http://127.0.0.1:8766`
- n8n: `http://127.0.0.1:5678`

## Documentación y soporte

Consulta [GUIA_USUARIO.md](GUIA_USUARIO.md) para instrucciones detalladas de JARVIS, Claude Code y los agentes locales.

- [Repositorio del proyecto](https://github.com/1DEVTYR/smr_winutil)
- [Reportar un problema](https://github.com/1DEVTYR/smr_winutil/issues)

## Licencia

El uso se rige por [LICENSE.txt](LICENSE.txt). La licencia permite instalar y utilizar SMR WinUtil en equipos propios, laboratorios docentes y entornos gestionados por un usuario autorizado. No permite redistribuir, vender, sublicenciar, modificar ni distribuir el código fuente sin autorización escrita del titular. Ollama, OpenJarvis, Claude Code y las aplicaciones externas tienen sus propias licencias.
