# Manual de usuario de SMR WinUtil

Esta guía explica la preparación y el uso de las funciones principales de SMR WinUtil v0.2.9. Instalar la aplicación no instala automáticamente todos los motores, modelos, clientes o agentes externos.

Ejecuta SMR WinUtil como administrador para permitir operaciones de sistema. El administrador puede rechazar una operación cancelando su confirmación.

## Inicio general

La ventana contiene siete pestañas:

1. **Despliegue de Aula**
2. **Red y Servicios**
3. **Mantenimiento**
4. **Hardware e Informe**
5. **IA Local**
6. **Claude Code**
7. **Agentes Locales**

La consola inferior registra las tareas, advertencias y resultados. Si cierras la aplicación mientras hay una tarea activa, se solicitará confirmación.

## 1. Despliegue de Aula

Selecciona los programas que quieras instalar y pulsa **Instalar Seleccionados**. Las instalaciones se realizan mediante WinGet. Usa **Marcar todo** o **Ninguno** para cambiar la selección rápidamente.

Otros controles:

- **Actualizar Todo:** ejecuta la actualización de los paquetes detectados por WinGet.
- **Actualizar VirtualBox:** intenta actualizar solo VirtualBox.
- **Exportar Script (.ps1):** genera un script PowerShell con los paquetes seleccionados.
- **Cancelar:** interrumpe una tarea en curso.
- **Abrir carpeta:** abre la carpeta `instaladores` usada por Cisco Packet Tracer.
- **Instalar Packet Tracer (Asistido):** busca un instalador `.exe` local y lo ejecuta con opciones silenciosas.
- **Abrir Packet Tracer:** abre una instalación existente detectada en el registro o en rutas habituales.

Coloca el instalador de Packet Tracer en `instaladores/`. La aplicación busca nombres que contengan “Packet” y “Tracer”.

## 2. Red y Servicios

La pestaña dispone de cuatro áreas:

### Inventario

Muestra adaptadores activos, direcciones IPv4/MAC, puerta de enlace, tabla ARP, rutas y conexiones locales.

Puedes abrir la puerta de enlace predeterminada en el navegador, actualizar el inventario y consultar puertos locales con `netstat`.

### Wi-Fi / Wardriving

Permite consultar redes visibles y perfiles Wi-Fi conocidos mediante `netsh`. El botón **Exportar JSON** guarda el resultado. Esta función muestra información local y no realiza ataques ni descifra contraseñas.

### Escáner

Introduce una red en formato CIDR y el timeout de cada prueba. El escáner solo acepta redes privadas y limita automáticamente las redes demasiado grandes.

Ejemplo seguro:

```text
Red/CIDR: 192.168.1.0/24
Timeout ms: 350
```

La prueba realiza ping y consulta puertos habituales. No escanee una red que no administres. Puedes cancelar el proceso.

### Tráfico

Permite consultar conexiones actuales, estadísticas por proceso e iniciar una captura de 30 segundos con `pktmon`. El archivo capturado puede abrirse con herramientas como Wireshark o TShark si están instaladas.

Los resultados se pueden exportar como JSON desde **Exportar informe**. **Abrir panel web** inicia un panel local en `http://127.0.0.1:8766`.

## 3. Mantenimiento

Las operaciones disponibles solicitan confirmación:

- Limpiar temporales del usuario.
- Comprobar archivos de Windows con `sfc /scannow`.
- Reparar la imagen de Windows con DISM.
- Reiniciar la cola de impresión.
- Analizar el disco del sistema.
- Ejecutar un análisis rápido de Microsoft Defender.
- Vaciar la caché DNS.

Los switches permiten mostrar u ocultar extensiones y archivos ocultos en el Explorador. El plan **Alto rendimiento** puede aumentar el consumo eléctrico. **Reiniciar Explorador** vuelve a iniciar la barra de tareas y el Explorador.

Algunos controles dependen de las herramientas incluidas en Windows y pueden tardar varios minutos.

## 4. Hardware e Informe

**Actualizar** recopila uso de CPU, frecuencia, RAM, GPU, placa base, BIOS, discos, particiones, adaptadores y tiempo de actividad.

Recomendaciones:

- Usa **Actualizar** después de cambiar una pieza o una configuración.
- Usa **Exportar HTML** para guardar el inventario completo.
- Revisa los datos WMI/CIM si aparece “N/D” o un error de recopilación.

El informe HTML incluye un resumen visual y secciones detalladas. No cambia la configuración del equipo.

## JARVISBuild e IA Local

JARVIS combina una interfaz local, Ollama y el servidor OpenJarvis.

### Preparación

1. Extrae el ZIP completo y conserva `jarvis.exe` junto a `SMR_WinUtil_v0.2.9.exe`.
2. Abre **IA Local**.
3. Selecciona uno o varios modelos en **MODELOS LIVIANOS**.
4. Pulsa **Descargar seleccionados** o usa **Instalar JARVISBuild**.
5. Espera a que Ollama responda y termine la descarga.
6. Pulsa **Abrir chat web** para usar JARVIS en el navegador.

El modelo inicial es `qwen2.5:0.5b`. También están disponibles modelos como `qwen3.5:2b`, `llama3.2:1b`, `gemma3:1b`, `phi3:mini` y variantes de Qwen/DeepSeek. Los modelos más grandes necesitan más RAM y espacio.

El panel puede instalar Ollama mediante WinGet, actualizarla e iniciar el motor. Si WinGet no está disponible, instala **App Installer** desde Microsoft Store o Ollama desde [ollama.com/download](https://ollama.com/download).

Comprobación manual:

```powershell
winget install --id Ollama.Ollama -e
ollama --version
ollama pull qwen2.5:0.5b
ollama list
```

### Uso del panel

- Cambia el modelo desde el selector.
- Pulsa **Nueva conversación** para iniciar una conversación nueva.
- Escribe una pregunta y pulsa **Enviar**.
- Pulsa **Iniciar motor** si OpenJarvis no está activo.
- **Actualizar Ollama** intenta actualizar el paquete instalado por WinGet.

La charla dentro del panel usa OpenJarvis en `127.0.0.1:8000`.

### Interfaz web

**Abrir chat web** inicia una interfaz local en `http://127.0.0.1:8765`. Esta página y el servicio API solo escuchan en el equipo.

La interfaz web puede incluir conversaciones, voz, configuración y memoria Obsidian según las funciones disponibles. Para guardarla o recuperarla:

- La ruta predeterminada de la bóveda es `obsidian_memory`.
- Las notas pueden guardarse en `Notas_JARVIS`.
- Las sesiones archivadas pueden guardarse en `Sesiones`.
- Puedes indicar otra bóveda existente desde la configuración web.

El historial y las preferencias se mantienen localmente. No se necesitan claves API para usar Ollama local.

## Claude Code con Ollama

Claude Code usa dos componentes: el cliente oficial instalado aparte y el modelo local `qwen2.5-coder:1.5b`.

### Instalar Claude Code

Ejecuta en PowerShell normal:

```powershell
irm https://claude.ai/install.ps1 | iex
```

Comprueba la instalación:

```powershell
claude --version
claude doctor
```

Alternativa con WinGet:

```powershell
winget install Anthropic.ClaudeCode
winget upgrade Anthropic.ClaudeCode
```

También puedes pulsar **Guía oficial Claude Code** desde la pestaña.

### Preparar Ollama

En **Claude Code**:

1. Pulsa **Instalar Ollama** si no está instalada.
2. Pulsa **Descargar modelo de código**.
3. Pulsa **Comprobar requisitos**.
4. Confirma que aparecen disponibles Claude Code, Ollama y `qwen2.5-coder:1.5b`.

Preparación manual:

```powershell
ollama --version
ollama pull qwen2.5-coder:1.5b
ollama list
```

### Ejecutar

- **Iniciar Claude Code con Ollama** abre Claude Code en una terminal separada.
- **Elegir carpeta de trabajo** selecciona el proyecto que Claude podrá usar.
- **Abrir en VS Code** abre la carpeta elegida.
- **Copiar comando para terminal VS Code** copia el comando de lanzamiento para pegarlo en la terminal integrada.

También puedes usar:

```powershell
ollama launch claude --model qwen2.5-coder:1.5b
```

Al iniciar Claude Code:

- El proceso puede leer y modificar archivos.
- Puede ejecutar comandos de terminal.
- Revisa siempre los permisos o cambios propuestos.
- El asistente utiliza el modelo local y no requiere pegar claves API para esa conexión.

**Abrir interfaz web de chat** inicia el chat local independiente en `http://127.0.0.1:8767` una vez completados los requisitos. Sus conversaciones están separadas de JARVIS.

### Integración con Obsidian

El chat local de Claude Code puede usar la misma bóveda Obsidian configurada por JARVIS:

1. En el panel lateral **Obsidian · Bóveda compartida**, comprueba la ruta detectada o escribe la ruta de una bóveda existente y pulsa **Conectar bóveda**.
2. Activa **Memoria Obsidian** para que el modelo consulte notas relacionadas con cada pregunta. La preferencia se guarda para Claude y no cambia la preferencia independiente de JARVIS.
3. Pulsa **Guardar intercambio en Obsidian** debajo de una respuesta para crear una nota Markdown con la pregunta y la respuesta.
4. Pulsa **Archivar conversación** para guardar un resumen de toda la conversación en `Sesiones`.
5. Selecciona una nota reciente para previsualizarla; desde la vista previa puedes abrirla en el equipo.

La ruta predeterminada es `obsidian_memory`. La conexión es compartida y las notas se guardan en la bóveda configurada, bajo `Notas_JARVIS` y `Sesiones`, con etiquetas que identifican Claude. La memoria contextual de Obsidian solo se añade cuando su interruptor está activado; los recuerdos locales de Claude siguen siendo independientes.

## Agentes Locales

La pestaña contiene una base local y cuatro herramientas. JARVIS conserva su chat web compartido en la tarjeta **BASE LOCAL**. Además, las tarjetas OpenClaw, Hermes Agent y Codex Local tienen cada una su propio botón **Abrir chat web**. Cada página usa Ollama, mantiene conversaciones y preferencia de memoria Obsidian separadas y puede usar modelos locales instalados. Estos chats web no ejecutan las herramientas propias de los CLI: utiliza **Abrir dashboard** para OpenClaw o las consolas para las funciones nativas de cada agente.

### Ollama y Node.js

- **Instalar Ollama** prepara el motor local.
- **Instalar Node.js LTS** prepara npm y Node.js mediante WinGet.
- **Descargar modelo Codex** prepara `qwen3.5:4b`.
- **Actualizar estado** vuelve a detectar las herramientas y servicios.

### OpenClaw

**Instalar / configurar** abre el instalador oficial en una consola PowerShell visible. Completa allí la configuración y revisa los permisos. **Abrir dashboard** abre la interfaz oficial de OpenClaw. **Abrir chat web** abre además el chat local independiente de Ollama y Obsidian.

### Hermes Agent

**Instalar Hermes** ejecuta el instalador oficial. Después usa **Abrir Hermes** y elige una carpeta de trabajo. Para elegir Ollama como proveedor, inicia Hermes y usa `hermes model`. **Abrir chat web** ofrece un chat local independiente con historial y memoria Obsidian propios.

### Codex local

Requisitos:

1. Node.js LTS.
2. Ollama.
3. Modelo `qwen3.5:4b`.
4. Codex CLI instalado mediante npm.

Pulsa **Instalar Codex CLI**, descarga el modelo desde la base local y usa **Iniciar local**. La aplicación solicita una carpeta y abre:

```text
ollama launch codex
```

Codex puede leer y modificar esa carpeta y ejecutar comandos.

**Abrir chat web** ofrece un chat Ollama independiente para Codex. No ejecuta comandos ni herramientas del CLI.

### n8n

Requisitos:

- Node.js LTS.
- Paquete n8n instalado mediante npm.

Usa **Iniciar local** para arrancar el servicio y abrir el editor. n8n escucha únicamente en `127.0.0.1:5678`. **Abrir editor** abre la dirección y **Detener** termina el proceso iniciado por SMR WinUtil.

Los flujos pueden ejecutar acciones, llamadas y comandos. Configura credenciales solo en fuentes confiables.

## Direcciones locales

- JARVIS web: `http://127.0.0.1:8765`
- API OpenJarvis: `http://127.0.0.1:8000`
- Ollama: `http://127.0.0.1:11434`
- Chat de Claude Code: `http://127.0.0.1:8767`
- Chat web de OpenClaw: `http://127.0.0.1:8768`
- Chat web de Hermes: `http://127.0.0.1:8769`
- Chat web de Codex: `http://127.0.0.1:8770`
- Panel de red: `http://127.0.0.1:8766`
- n8n: `http://127.0.0.1:5678`

No publiques estos puertos mediante port forwarding ni reglas de firewall sin una necesidad clara y autorizada.

## Problemas frecuentes

- **WinGet no está disponible:** instala App Installer desde Microsoft Store y vuelve a intentarlo.
- **Ollama no responde:** abre una nueva consola, ejecuta `ollama list` y usa **Iniciar motor** o **Instalar Ollama**.
- **El modelo no aparece:** espera a que termine la descarga o pulsa **Actualizar estado** según la pestaña.
- **Claude Code no se encuentra:** cierra y abre una nueva terminal después de instalarlo y pulsa **Comprobar requisitos**.
- **La terminal no reconoce `claude` u `ollama`:** abre una ventana nueva de PowerShell para actualizar el entorno PATH.
- **WinGet devuelve `0x80070020`:** otro proceso usa el archivo. Cierra instaladores y Ollama, reinicia Windows si persiste y prueba de nuevo.
- **n8n no abre:** pulsa **Iniciar local** antes de **Abrir editor** y confirma que `127.0.0.1:5678` no está ocupado.
- **La bóveda no muestra notas:** usa una ruta válida, activa la memoria desde la interfaz web y revisa las carpetas `Notas_JARVIS` y `Sesiones`.
- **Un escáner no funciona:** verifica que la red sea privada, CIDR válido y que el firewall permita la consulta local.

## Licencia y soporte

Consulta [LICENSE.txt](LICENSE.txt) para conocer las condiciones de uso. Reporta incidencias o solicita mejoras en [GitHub Issues](https://github.com/1DEVTYR/smr_winutil/issues).
