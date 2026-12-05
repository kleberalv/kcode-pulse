@echo off
rem Liga o KCode Pulse junto com o Windows (o mesmo que a chave na tela de Configuracoes).
cd /d "%~dp0\.."
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
%PY% iniciar.pyw --iniciar-com-windows
pause
