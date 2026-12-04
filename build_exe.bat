@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist "main.py" goto :error

echo [1/5] Instalando dependencias, incluido OpenJarvis...
python -m pip install -r requirements.txt || goto :error

echo [2/5] Limpiando archivos temporales de compilacion...
if exist "build\SMR_WinUtil_v0.2.7" rmdir /s /q "build\SMR_WinUtil_v0.2.7"
if exist "build\openjarvis" rmdir /s /q "build\openjarvis"

echo [3/5] Compilando SMR_WinUtil_v0.2.7.exe...
python -m PyInstaller --noconfirm --clean "SMR_WinUtil_v0.2.7.spec" || goto :error

echo [4/5] Empaquetando el motor OpenJarvis...
if not exist "build\openjarvis" mkdir "build\openjarvis"
python -m PyInstaller --noconfirm --clean --onefile --name jarvis --distpath "dist" --workpath "build\openjarvis" --specpath "build\openjarvis" --collect-data openjarvis --collect-all fastapi --collect-all pydantic --collect-all starlette --collect-all uvicorn --copy-metadata OpenJarvis "packaging\openjarvis_launcher.py" || goto :error
"dist\jarvis.exe" serve --help >nul || goto :error
python -c "from importlib.metadata import distribution; import shutil; d=distribution('OpenJarvis'); p=next(f for f in d.files if str(f).endswith('licenses/LICENSE')); shutil.copyfile(d.locate_file(p), 'dist/OPENJARVIS-LICENSE.txt')" || goto :error

echo [5/5] Preparando paquete local para uso autorizado...
copy /y "LICENSE.txt" "dist\LICENSE.txt" >nul
copy /y "README.md" "dist\README.md" >nul
copy /y "GUIA_USUARIO.md" "dist\GUIA_USUARIO.md" >nul
if not exist "dist\assets" mkdir "dist\assets"
copy /y "assets\jarvis-home.png" "dist\assets\jarvis-home.png" >nul
copy /y "assets\jarvis-settings.png" "dist\assets\jarvis-settings.png" >nul
copy /y "assets\claude-chat.png" "dist\assets\claude-chat.png" >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -LiteralPath 'dist\SMR_WinUtil_v0.2.7.exe','dist\jarvis.exe','dist\OPENJARVIS-LICENSE.txt','dist\README.md','dist\LICENSE.txt','dist\GUIA_USUARIO.md','dist\assets' -DestinationPath 'dist\SMR_WinUtil_v0.2.7.zip' -Force" || goto :error

if exist "build\SMR_WinUtil_v0.2.7" rmdir /s /q "build\SMR_WinUtil_v0.2.7"
if exist "build\openjarvis" rmdir /s /q "build\openjarvis"

echo.
echo Listo:
echo   dist\SMR_WinUtil_v0.2.7.exe
echo   dist\jarvis.exe
echo   dist\SMR_WinUtil_v0.2.7.zip
echo   dist\LICENSE.txt
echo   dist\OPENJARVIS-LICENSE.txt
echo El ZIP no incluye instaladores de terceros.
echo No redistribuyas el programa sin permiso escrito del titular.
pause
exit /b 0

:error
echo.
echo ERROR: la compilacion ha fallado.
pause
exit /b 1
