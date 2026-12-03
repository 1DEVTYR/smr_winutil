@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist "main.py" goto :error

echo [1/4] Instalando dependencias...
python -m pip install -r requirements.txt || goto :error

echo [2/4] Limpiando archivos temporales de compilacion...
if exist "build\SMR_WinUtil_v0.2.5" rmdir /s /q "build\SMR_WinUtil_v0.2.5"

echo [3/4] Compilando SMR_WinUtil_v0.2.5.exe...
python -m PyInstaller --noconfirm --clean "SMR_WinUtil_v0.2.5.spec" || goto :error

echo [4/4] Preparando paquete local para uso autorizado...
copy /y "LICENSE.txt" "dist\LICENSE.txt" >nul
copy /y "README.md" "dist\README.md" >nul
copy /y "GUIA_USUARIO.md" "dist\GUIA_USUARIO.md" >nul
if not exist "dist\assets" mkdir "dist\assets"
copy /y "assets\jarvis-home.png" "dist\assets\jarvis-home.png" >nul
copy /y "assets\jarvis-settings.png" "dist\assets\jarvis-settings.png" >nul
copy /y "assets\claude-chat.png" "dist\assets\claude-chat.png" >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -LiteralPath 'dist\SMR_WinUtil_v0.2.5.exe','dist\README.md','dist\LICENSE.txt','dist\GUIA_USUARIO.md','dist\assets' -DestinationPath 'dist\SMR_WinUtil_v0.2.5.zip' -Force" || goto :error

if exist "build\SMR_WinUtil_v0.2.5" rmdir /s /q "build\SMR_WinUtil_v0.2.5"

echo.
echo Listo:
echo   dist\SMR_WinUtil_v0.2.5.exe
echo   dist\SMR_WinUtil_v0.2.5.zip
echo   dist\LICENSE.txt
echo El ZIP no incluye instaladores de terceros.
echo No redistribuyas el programa sin permiso escrito del titular.
pause
exit /b 0

:error
echo.
echo ERROR: la compilacion ha fallado.
pause
exit /b 1
