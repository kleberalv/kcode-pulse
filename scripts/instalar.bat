@echo off
rem Instala as bibliotecas do KCode Pulse (uma vez so).
cd /d "%~dp0\.."

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    set "PY=python"
)

echo Instalando as bibliotecas (Pillow, pystray, websocket-client, pywebview, HardwareMonitor)...
%PY% -m pip install --user --upgrade -r requirements.txt
if errorlevel 1 (
    echo.
    echo Nao deu certo. Confira se o Python esta instalado e no PATH.
    pause
    exit /b 1
)

echo.
echo Pronto! Agora de dois cliques em iniciar.pyw para abrir o app.
pause
