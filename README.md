# SMR WinUtil

Utilidades de mantenimiento, hardware, redes e IA local para Windows. Versión: **0.2.5**.

## Descarga e instalación

GitHub no puede previsualizar el ejecutable porque está almacenado con Git LFS; eso no impide descargarlo. Actualmente no hay una Release publicada, así que los enlaces `releases/latest/download/...` devuelven 404. Descarga el ZIP de la versión actual desde [dist/SMR_WinUtil_v0.2.5.zip](https://github.com/1DEVTYR/smr_winutil/raw/refs/heads/main/dist/SMR_WinUtil_v0.2.5.zip).

Para descargarlo, extraerlo y abrir la aplicación, ejecuta este bloque en PowerShell:

```powershell
$url = "https://github.com/1DEVTYR/smr_winutil/raw/refs/heads/main/dist/SMR_WinUtil_v0.2.5.zip"
$zip = Join-Path $env:USERPROFILE "Downloads\SMR_WinUtil_v0.2.5.zip"
$destino = Join-Path $env:USERPROFILE "Downloads\SMR_WinUtil"
try {
    Invoke-WebRequest -Uri $url -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath $destino -Force
    Start-Process -FilePath (Join-Path $destino "SMR_WinUtil_v0.2.5.exe")
} catch {
    Write-Error "No se pudo descargar o iniciar SMR WinUtil: $($_.Exception.Message)"
}
```

Al iniciar la aplicación, Windows solicitará permisos de administrador.

La licencia actual **no permite publicar, vender ni redistribuir** el código o el ejecutable sin autorización expresa por escrito del titular. Antes de compartir el ZIP o el ejecutable, consulta [LICENSE.txt](LICENSE.txt) y obtén el permiso correspondiente.

## Ejecutable

Ejecuta `build_exe.bat` en Windows para generar el ejecutable y el ZIP local en `dist`. El ZIP contiene únicamente el ejecutable, este README y la licencia; no incluye instaladores de terceros.

El ZIP generado es para uso propio autorizado; no lo subas a Releases ni lo compartas públicamente sin obtener antes ese permiso.

## Ejecutar desde el código fuente

Requiere Python 3.13 y Windows:

```powershell
git clone https://github.com/1DEVTYR/smr_winutil.git
Set-Location smr_winutil
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Start-Process -FilePath '.\.venv\Scripts\pythonw.exe' -ArgumentList 'main.py' -WorkingDirectory (Get-Location).Path
```

`pythonw.exe` abre la interfaz sin mostrar una consola de Python. La aplicación solicita elevación de administrador al iniciarse. Para depuración desde una terminal se puede usar `python main.py --no-admin`.

## IA local y OpenJarvis

En **IA Local · JARVISBuild**, instala Ollama y un modelo desde la aplicación. La primera instalación del servidor API oficial OpenJarvis usa `openjarvis[server]`; en el ejecutable distribuido se necesita Python 3 y el lanzador `py` o `python` para preparar ese componente. El chat se sirve solo en `127.0.0.1`.

El panel web ofrece las voces que tenga disponibles el navegador, puede escuchar de forma continua hasta pulsar **Detener micrófono** y lee en voz alta sus respuestas. El micrófono solicita permiso explícito; el reconocimiento de voz puede depender de servicios del navegador, mientras que el chat permanece en local. JARVIS puede dirigirse a ti como «Amo» (preferencia configurable). El **Taller neuronal** genera una propuesta de arquitectura y código Python con PyTorch; no ejecuta ni entrena ese código. Las acciones locales se limitan a abrir Calculadora, Bloc de notas, Explorador o Ajustes de red, y cada una exige confirmación; no se ejecutan comandos arbitrarios.

La esfera central muestra una visualización animada de neuronas y conexiones con mayor contraste, y responde a los estados de escucha, procesamiento y voz. La animación es visual; no representa entrenamiento ni cambios en los pesos del modelo.

### Memoria opcional con Obsidian

Obsidian es completamente opcional: JARVIS funciona normalmente si no conectas una bóveda y no leerá ni guardará notas. Si quieres usar esta memoria, conecta en la interfaz web una bóveda local que contenga la carpeta `.obsidian`. JARVIS solo lee la nota `JARVISBuild/Memoria.md` (hasta 8 KB recientes) como contexto local; no recorre el resto de la bóveda. Para guardar una conversación, pulsa **Guardar último intercambio en Obsidian**. La nota se crea o amplía sin reemplazar su contenido y nunca se guarda nada automáticamente. Si una bóveda deja de estar disponible, la memoria se omite para que el chat siga respondiendo; desde el panel puedes desconectarla o conectarla otra vez. Desconectar elimina únicamente la configuración local de la ruta, nunca las notas. El contexto permanece en el equipo y se envía al motor local OpenJarvis.

JARVIS también dispone de historial y recuerdos locales independientes de Obsidian. Las conversaciones se guardan automáticamente; los recuerdos solo se guardan cuando los escribes y confirmas. Puedes consultar o eliminar ambos desde la interfaz web.

## Auditoría local y rate limiting

El panel **Centro de red** incluye una comprobación pasiva de cabeceras web OWASP y de indicadores de rate limiting. Solo permite consultar `127.0.0.1`, una vez por ejecución, sobre la raíz o `/api/data`; no escanea puertos, no acepta hosts externos y no genera tráfico de carga. El propio panel limita `/api/data` a 30 solicitudes y `/api/owasp` a 6 solicitudes por minuto por cliente, devuelve `429` y `Retry-After`, y aplica cabeceras de seguridad HTTP. La lista es una comprobación de configuración, no una certificación OWASP completa.

## Pruebas

Con Python 3.13 instalado, ejecuta las pruebas desde la raíz del proyecto:

```powershell
py -3.13 -m unittest discover -s tests -v
```

Las pruebas cubren la ventana de rate limiting, el límite concurrente, la auditoría contra un servidor loopback de prueba, las cabeceras/estado `429` del panel, el almacenamiento separado de conversaciones y recuerdos de JARVIS y Claude, y la integración opcional de Obsidian.

Claude Code tiene una pestaña independiente, **6 Claude Code**, separada del chat JARVIS. Cuando Ollama y **Qwen 2.5 Coder 1.5B** están listos, el panel habilita **Abrir interfaz web de chat**: una página local de estilo ChatGPT para conversar con el modelo de código. El modelo se ejecuta en Ollama en este equipo; esta interfaz no es la API de Anthropic ni ejecuta herramientas de Claude Code. El panel también puede iniciar el cliente oficial en su propia terminal, después de confirmar la acción; revisa sus permisos antes de aprobar cambios o comandos. El historial y los recuerdos de Claude se guardan en local, separados de JARVIS.

## Conversaciones y recuerdos locales

El historial y los recuerdos de ambas interfaces se guardan en `%LOCALAPPDATA%\SMR WinUtil\assistant_data.sqlite3` (o en `~/.local/share/SMR WinUtil/assistant_data.sqlite3` si `LOCALAPPDATA` no está definido). Se almacenan en este equipo y cada asistente solo consulta sus propios datos. El usuario puede borrar conversaciones o recuerdos desde su panel.

## Packet Tracer

El instalador de Cisco Packet Tracer no se distribuye con el repositorio público. Descárgalo desde Cisco/NetAcad si tienes derecho a usarlo y colócalo en la carpeta `instaladores` localmente. No lo subas a GitHub: el instalador está sujeto a la licencia de Cisco.

## Licencia

Consulta [LICENSE.txt](LICENSE.txt). Las licencias de dependencias y aplicaciones externas se aplican por separado.

## Lenguajes

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![HTML5](https://img.shields.io/badge/HTML5-E34F26?logo=html5&logoColor=white)
![CSS3](https://img.shields.io/badge/CSS3-1572B6?logo=css3&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)

Python es el lenguaje principal. HTML, CSS y JavaScript se usan en las interfaces web locales. GitHub calcula su barra de lenguajes automáticamente a partir de los archivos fuente; como esas interfaces están integradas en archivos Python, es posible que la barra automática muestre principalmente Python.
