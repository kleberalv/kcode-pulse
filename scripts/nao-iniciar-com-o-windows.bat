@echo off
rem Desliga o KCode Pulse da inicializacao do Windows.
cd /d "%~dp0\.."
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
%PY% iniciar.pyw --nao-iniciar-com-windows
pause
