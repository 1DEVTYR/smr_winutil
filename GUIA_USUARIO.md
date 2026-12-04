# Guía práctica de JARVIS y Claude Code

SMR WinUtil incluye interfaces para asistentes locales, pero **instalar SMR WinUtil no instala automáticamente todos sus motores, modelos ni clientes**. Completa los pasos de preparación antes de usar cada herramienta.

> **Importante:** JARVIS y el chat local de código se ejecutan en tu equipo. `127.0.0.1` significa “este equipo”; no es una página pública alojada en Internet.

## JARVISBuild

JARVIS combina el chat de SMR WinUtil, el servidor local de OpenJarvis y modelos de Ollama.

### Instalar y preparar

1. Extrae el ZIP completo y deja `jarvis.exe` en la misma carpeta que `SMR_WinUtil_v0.2.6.exe`; OpenJarvis ya viene incluido y no requiere instalar Python.
2. Abre SMR WinUtil y entra en **IA Local**.
3. Selecciona un modelo ligero. `qwen2.5:0.5b` es el modelo inicial; los modelos más grandes suelen necesitar más memoria y espacio.
4. Pulsa **Instalar JARVISBuild** y espera a que termine. La preparación instala Ollama si hace falta, descarga el primer modelo e inicia la API OpenJarvis en `127.0.0.1:8000`.
5. El navegador no se abre automáticamente. Pulsa **Abrir chat web** cuando quieras abrir la interfaz local; el indicador superior muestra el motor y el modelo activo.

La aplicación instala Ollama automáticamente. Si prefieres comprobarla o prepararla desde PowerShell, usa:

```powershell
winget install --id Ollama.Ollama -e
ollama --version
ollama pull qwen2.5:0.5b
ollama list
```

Si `ollama` no se reconoce después de instalarla, cierra y vuelve a abrir PowerShell. No es necesario instalar Ollama de nuevo si ya funciona.

Si SMR WinUtil indica que WinGet no está disponible, instala **App Installer** desde Microsoft Store o descarga Ollama desde [ollama.com/download](https://ollama.com/download). Después, vuelve a SMR WinUtil y pulsa **Instalar Ollama** o **Instalar JARVISBuild**; la aplicación comprobará que el motor local responde antes de continuar.

![Pantalla principal de JARVIS con el historial, chat y panel Obsidian](assets/jarvis-home.png)

### Conversaciones, ajustes y memoria

- Escribe en el cuadro inferior y pulsa **Enviar**. Usa **Nueva sesión** para empezar otra conversación y selecciona una conversación del panel izquierdo para recuperarla. Los chats se guardan automáticamente en este equipo.
- El selector superior cambia el modelo activo. Los modelos adicionales se descargan desde **Configuración** o desde la lista de modelos de **IA Local**.
- Pulsa **⚙ Configuración** para cambiar idioma, voz, lectura automática y ruta de la bóveda Obsidian. Las preferencias se guardan localmente.
- Activa **Memoria Obsidian** en el cuadro de mensaje para que JARVIS busque notas relevantes de la bóveda y las use como contexto. Con el interruptor apagado, no se añaden notas al contexto.
- Pulsa **Guardar en memoria (Obsidian)** en una respuesta para crear una nota. **Archivar sesión en Obsidian** resume la conversación en `Sesiones`.
- La ruta inicial de la bóveda es `.\obsidian_memory`. También puedes indicar una bóveda existente. Se crean las carpetas `Notas_JARVIS` y `Sesiones`; puedes abrir esa carpeta como bóveda desde Obsidian.

![Configuración de idioma, voz y ruta de la bóveda Obsidian](assets/jarvis-settings.png)

El historial y las preferencias de JARVIS se conservan en este equipo. Las notas guardadas son archivos Markdown locales que puedes consultar desde Obsidian o desde el Explorador.

## Claude Code con Ollama

La pestaña **Claude Code** usa dos componentes diferentes: el cliente de terminal **Claude Code**, que se instala aparte, y Ollama con el modelo local `qwen2.5-coder:1.5b`. El chat web de código incluido en SMR WinUtil es una interfaz local independiente; no es la web oficial de Anthropic.

### 1. Instalar el cliente Claude Code en PowerShell

Abre PowerShell normal (no hace falta ejecutarlo como administrador) y ejecuta el instalador oficial recomendado:

```powershell
irm https://claude.ai/install.ps1 | iex
```

Al terminar, cierra y abre una ventana nueva de PowerShell y comprueba la instalación:

```powershell
claude --version
claude doctor
```

Como alternativa, puedes instalarlo con WinGet:

```powershell
winget install Anthropic.ClaudeCode
```

WinGet no actualiza Claude Code automáticamente. Para buscar actualizaciones, ejecuta `winget upgrade Anthropic.ClaudeCode`. Git for Windows es opcional, pero se recomienda para disponer de Bash.

### 2. Preparar Ollama y el modelo local

En SMR WinUtil, abre **Claude Code**:

1. Pulsa **Instalar Ollama** si aún no la tienes.
2. Pulsa **Descargar modelo de código** y espera a que finalice.
3. Pulsa **Comprobar requisitos**. Deben estar disponibles Claude Code, Ollama y `qwen2.5-coder:1.5b`.

También puedes preparar Ollama desde PowerShell si ya está instalada:

```powershell
ollama --version
ollama pull qwen2.5-coder:1.5b
ollama list
```

### 3. Iniciar y usar

- Pulsa **Iniciar Claude Code con Ollama** para abrir el cliente en otra terminal. Lee la confirmación de permisos antes de continuar: Claude Code puede leer y editar archivos y ejecutar comandos.
- Para trabajar desde VS Code, pulsa **Elegir carpeta de trabajo**, luego **Abrir en VS Code** y **Copiar comando para terminal VS Code**. Pega el comando en la terminal integrada de esa misma carpeta. También puedes iniciar Claude Code desde su botón del panel; se usará la carpeta elegida.
- Para probar la conexión desde PowerShell, sitúate en la carpeta de proyecto deseada y ejecuta:

```powershell
ollama launch claude --model qwen2.5-coder:1.5b
```

Este comando conecta Claude Code con Ollama local; no es lo mismo que ejecutar `claude` sin configurar un proveedor. La primera ejecución puede pedir confirmaciones del cliente. No pegues claves API para usar el modelo local.
- **Abrir interfaz web de chat** abre el chat local de código cuando los tres requisitos están listos. Sus conversaciones y recuerdos se guardan por separado de JARVIS.

![Interfaz local de chat de código con Ollama](assets/claude-chat.png)

Los pasos y comandos de instalación corresponden a Claude Code oficial y Ollama. Consulta también la [guía oficial de instalación de Claude Code](https://code.claude.com/docs/en/setup) y la [guía de Ollama para Claude Code](https://docs.ollama.com/integrations/claude-code) si cambian los requisitos.

## Agentes locales y automatización

La pestaña **Agentes Locales** agrupa cuatro paneles independientes:

- **OpenClaw:** ejecuta su instalador oficial de Windows en una consola PowerShell visible y completa allí la configuración. Selecciona Ollama como proveedor si quieres usar un modelo local; el dashboard se abre con el botón **Abrir dashboard**.
- **Hermes Agent:** instala con el instalador oficial de Nous Research. Para conectarlo al motor local, inicia Hermes y usa `hermes model` para elegir Ollama.
- **Codex local:** instala el CLI oficial con npm, prepara `qwen3.5:4b` con Ollama y ejecuta `ollama launch codex`. El botón **Iniciar local** solicita una carpeta de trabajo.
- **n8n:** instala con npm y arranca el editor local en `http://127.0.0.1:5678`. El servicio se configura para escuchar solo en loopback; el botón **Detener** cierra el proceso iniciado por SMR WinUtil.

Codex y n8n requieren Node.js LTS; el panel puede instalarlo mediante WinGet. SMR WinUtil se ejecuta como administrador, así que los instaladores y agentes iniciados desde sus paneles heredan esos permisos. Lee las confirmaciones, selecciona carpetas adecuadas y revisa las autorizaciones antes de permitir cambios o comandos. OpenClaw y Hermes pueden conectarse a canales o servicios externos solo si los configuras. La instancia local de n8n no publica webhooks por Internet.

## Direcciones locales y privacidad

- JARVIS web: `http://127.0.0.1:8765`
- API local de OpenJarvis: `http://127.0.0.1:8000`
- Ollama: `http://127.0.0.1:11434`
- Editor local de n8n: `http://127.0.0.1:5678`

Estos servicios están pensados para usarse en el mismo equipo. No expongas esos puertos a Internet. El historial, los ajustes y los recuerdos locales permanecen en el equipo; las funciones de reconocimiento de voz pueden depender del navegador.

## Problemas frecuentes

- **El chat aparece deshabilitado o no hay modelos:** termina primero la instalación y descarga al menos un modelo. Después pulsa **Actualizar modelos** o **Comprobar requisitos**.
- **Ollama no responde:** comprueba `ollama list`; reinicia SMR WinUtil o inicia el motor desde la pestaña correspondiente.
- **PowerShell no encuentra `claude` u `ollama`:** abre una ventana nueva de PowerShell tras instalar. Comprueba con `claude --version` u `ollama --version`.
- **Claude Code no se encuentra en SMR WinUtil:** completa su instalación oficial y vuelve a pulsar **Comprobar requisitos**.
- **Winget muestra `0x80070020`:** Windows no pudo acceder a un archivo que otro proceso está usando. Cierra Ollama y otros instaladores; si sigue fallando, reinicia Windows y prueba una vez más.
- **La bóveda no muestra notas:** verifica la ruta en **Configuración**, activa **Memoria Obsidian** y pulsa **Actualizar notas**.
