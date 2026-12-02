# Guía de uso de SMR WinUtil

Esta guía explica los flujos básicos de **JARVISBuild** y **Claude Code**. Ambos usan Ollama y modelos descargados en el equipo, pero son herramientas distintas.

> **Importante:** instalar SMR WinUtil no instala ni configura todos los componentes de JARVIS. Hay que completar los pasos de preparación de esta guía antes de usarlo.

> **Capturas pendientes:** se indican en cada sección. Cuando estén disponibles, se pueden guardar en `capturas/` y sustituir cada aviso por la imagen correspondiente.

## JARVISBuild

JARVIS es el asistente local de la pestaña **IA Local**. Necesita Ollama, un modelo y el servidor de OpenJarvis.

### Preparar JARVIS

1. Abre la pestaña **IA Local**.
2. En la lista **Modelos ligeros**, deja marcado el modelo que quieras usar. La selección inicial es `qwen2.5:0.5b`; los tamaños indicados en la lista sirven para elegir según el espacio disponible.
3. Pulsa **Instalar JARVISBuild** y espera a que termine. La aplicación instala Ollama si hace falta, prepara OpenJarvis y descarga el primer modelo seleccionado. Hasta que este proceso termine correctamente, JARVIS no estará listo para conversar.
   - La versión descargada de SMR WinUtil necesita Python 3 instalado en el equipo para instalar el servidor de OpenJarvis.
   - Hace falta conexión a Internet y espacio libre para las descargas; el tiempo depende del modelo y de la conexión.
   - Si Ollama ya está instalada, no hace falta pulsar **Instalar Ollama** otra vez.
4. Cuando la configuración termina, se abre el chat web local. También puedes pulsar **Abrir chat web** para volver a abrirlo.

> **Captura pendiente:** pestaña IA Local con los botones, la selección de modelos y el panel de chat. Archivo sugerido: `capturas/jarvis-panel.png`.

### Conversar y descargar modelos

- En el chat de la aplicación, selecciona un modelo en el desplegable, escribe el mensaje y pulsa **Enviar**.
- Pulsa **Nueva conversación** para empezar otro chat.
- Para descargar modelos adicionales, marca los que quieras en **Modelos ligeros** y pulsa **Descargar seleccionados**. Las descargas pueden ser grandes y tardar, según la conexión y el equipo.
- **Iniciar motor** inicia el servidor local de OpenJarvis cuando no está activo.
- El chat web se sirve localmente en el equipo. Si usas la función de voz, el navegador puede solicitar permiso para el micrófono; el reconocimiento de voz puede depender de los servicios del navegador.

> **Captura pendiente:** conversación de ejemplo en el chat web de JARVIS, sin datos personales. Archivo sugerido: `capturas/jarvis-chat.png`.

## Claude Code con Ollama

La pestaña **Claude Code** conecta el cliente oficial Claude Code con el modelo local `qwen2.5-coder:1.5b`. El cliente Claude Code es externo y se instala aparte; SMR WinUtil no lo incluye.

### Preparar los requisitos

1. Instala el cliente Claude Code desde su [guía oficial](https://code.claude.com/docs/en/overview).
2. Abre la pestaña **Claude Code** y pulsa **Comprobar requisitos**.
3. Si Ollama no está instalada, pulsa **Instalar Ollama** y espera a que termine. Si ya está instalada o ejecutándose, no vuelvas a instalarla.
4. Pulsa **Descargar modelo de código** para descargar `qwen2.5-coder:1.5b`.
5. Vuelve a pulsar **Comprobar requisitos**. El cliente, Ollama y el modelo deben aparecer disponibles para habilitar el chat web.

> **Captura pendiente:** pestaña Claude Code con los tres requisitos y sus estados. Archivo sugerido: `capturas/claude-requisitos.png`.

### Abrir Claude Code o el chat web

- **Iniciar Claude Code con Ollama** abre el cliente en una terminal propia. Antes de continuar, SMR WinUtil muestra una confirmación: Claude Code puede leer y editar archivos y ejecutar herramientas. Revisa los permisos que solicite antes de aprobarlos.
- **Abrir interfaz web de chat** abre el chat local en el navegador cuando los requisitos están listos. Es una interfaz distinta del cliente Claude Code.
- El lanzador de Claude Code usa la carpeta de SMR WinUtil como directorio de trabajo; esta versión no permite elegir otra carpeta desde la interfaz.

> **Captura pendiente:** confirmación de seguridad antes de iniciar Claude Code. Archivo sugerido: `capturas/claude-confirmacion.png`.

> **Captura pendiente:** terminal del cliente Claude Code ya iniciado, sin conversaciones ni rutas personales visibles. Archivo sugerido: `capturas/claude-terminal.png`.

## Problemas frecuentes

- **Ollama no está instalada:** instálala desde el botón de la pestaña correspondiente y vuelve a comprobar los requisitos.
- **Ollama está instalada, pero no responde:** pulsa **Iniciar motor** en IA Local o cierra y vuelve a abrir SMR WinUtil.
- **Winget muestra `0x80070020`:** Windows no pudo acceder a un archivo porque otro proceso lo está usando. Cierra Ollama y otros instaladores; si sigue fallando, reinicia Windows y vuelve a intentarlo una sola vez. El aviso sobre licencias de paquetes de terceros es informativo y no es el error.
- **No aparece el modelo de código:** pulsa **Descargar modelo de código** y espera a que termine antes de iniciar Claude Code.
- **No se encuentra Claude Code:** instálalo desde la guía oficial y vuelve a pulsar **Comprobar requisitos**.

## Privacidad y permisos

Los modelos se descargan y ejecutan mediante Ollama en el equipo. JARVIS usa el servidor local de OpenJarvis; las funciones de voz dependen del navegador. Antes de usar Claude Code, revisa los permisos para acceder a archivos y ejecutar herramientas.
