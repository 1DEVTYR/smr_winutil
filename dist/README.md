# SMR WinUtil

Herramientas de mantenimiento, hardware, redes e inteligencia artificial local para Windows.

## Descargar e instalar

[**Descargar SMR WinUtil v0.2.6 para Windows**](https://github.com/1DEVTYR/smr_winutil/raw/refs/heads/main/dist/SMR_WinUtil_v0.2.6.zip)

1. Descarga y extrae el archivo ZIP.
2. Ejecuta `SMR_WinUtil_v0.2.6.exe`.
3. Acepta el aviso de Windows: la aplicación solicita permisos de administrador al iniciarse.

También puedes descargarlo, extraerlo y ejecutarlo desde PowerShell:

```powershell
$ErrorActionPreference = 'Stop'
$zip = Join-Path $env:TEMP 'SMR_WinUtil_v0.2.6.zip'
$installPath = Join-Path $env:LOCALAPPDATA 'Programs\SMR_WinUtil'

Invoke-WebRequest `
  -Uri 'https://github.com/1DEVTYR/smr_winutil/raw/refs/heads/main/dist/SMR_WinUtil_v0.2.6.zip' `
  -OutFile $zip

New-Item -ItemType Directory -Path $installPath -Force | Out-Null
Expand-Archive -Path $zip -DestinationPath $installPath -Force
& (Join-Path $installPath 'SMR_WinUtil_v0.2.6.exe')
```

La aplicación es portable: este método extrae los archivos, pero no crea una entrada de desinstalación. Para ver el logo ASCII, la autoría y los mensajes en la misma ventana, abre PowerShell con **Ejecutar como administrador** antes de pegar el bloque. Si PowerShell no está elevado, Windows muestra el aviso UAC y abre una consola separada para la aplicación.

## Funciones

- Mantenimiento del sistema e información de hardware.
- Herramientas para revisar la configuración de red.
- Asistente JARVIS con modelos locales de Ollama.
- Chat local de código con Ollama, separado del cliente oficial de Claude Code.
- Paneles para OpenClaw, Hermes Agent, Codex con Ollama y automatizaciones locales con n8n.
- Uso de Claude Code local desde VS Code con el modelo de Ollama.

[Consulta la guía de usuario de JARVIS y Claude Code](GUIA_USUARIO.md).

La interfaz web de JARVIS viene dentro de SMR WinUtil y se abre en el propio equipo (`127.0.0.1`); no es un sitio web público independiente. Para recibir una interfaz actualizada, descarga la versión más reciente del ZIP de arriba y vuelve a abrir la aplicación.

> **Importante:** extrae el ZIP completo y conserva `jarvis.exe` junto a `SMR_WinUtil_v0.2.6.exe`. OpenJarvis ya viene incluido, sin necesitar Python. En **IA Local**, pulsa **Instalar JARVISBuild** para instalar Ollama si hace falta, descargar el modelo e iniciar la API local; esta preparación inicial necesita Internet y puede tardar. Al terminar, JARVIS no abrirá el navegador automáticamente: pulsa **Abrir chat web** cuando quieras.

La pestaña **Agentes Locales** ofrece instaladores oficiales de OpenClaw y Hermes, Codex CLI conectado al modelo local de Ollama y n8n limitado a `127.0.0.1:5678`. Node.js LTS se puede preparar desde el mismo panel. Los agentes iniciados heredan los permisos de administrador de SMR WinUtil: trabaja en carpetas confiables y revisa sus autorizaciones antes de permitirles ejecutar herramientas o conectar canales externos.

Las funciones de inteligencia artificial son opcionales. Algunas funciones de voz dependen de los servicios disponibles en el navegador.

## Privacidad

El historial y los recuerdos de los asistentes se guardan en el equipo. JARVIS y el chat local se comunican con el modelo local configurado. El reconocimiento de voz puede depender del navegador y de sus servicios.

## Licencia

La descarga y el uso se rigen por [LICENSE.txt](LICENSE.txt). La licencia permite instalar y utilizar SMR WinUtil en equipos propios, laboratorios docentes y entornos gestionados por un usuario autorizado. No permite redistribuir, vender, sublicenciar, modificar ni distribuir el código fuente sin autorización expresa por escrito del titular. Las dependencias y aplicaciones externas tienen sus propias licencias.

## Proyecto y soporte

- [Repositorio del proyecto](https://github.com/1DEVTYR/smr_winutil)
- [Reportar un problema](https://github.com/1DEVTYR/smr_winutil/issues)
