@echo off
rem Gera o executavel (dist\KCode Pulse) e, se o Inno Setup estiver instalado, o instalador.
cd /d "%~dp0\.."
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
%PY% -m pip install --user --upgrade -r requirements.txt pyinstaller
%PY% -m PyInstaller packaging\kcode-pulse.spec --noconfirm --distpath dist --workpath build
if errorlevel 1 (echo Falhou ao gerar o executavel. & pause & exit /b 1)
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if defined ISCC (
  "%ISCC%" packaging\installer.iss
) else (
  echo Inno Setup nao encontrado: gerei so a pasta dist\KCode Pulse. Para o instalador: winget install JRSoftware.InnoSetup
)
echo.
echo Pronto. Executavel em dist\KCode Pulse\KCode Pulse.exe
pause
