@echo off
rem Abre o kit de mods (tools/modkit_gui.py) numa aba do navegador. Se ja houver um kit aberto, so abre a aba dele.
rem Esta janela de console fica aberta enquanto o kit roda; fecha-la encerra o kit.
rem Uso:  modkit.bat [--no-browser] [--port N] [--conf ARQ]   (os argumentos vao direto para o modkit_web.py)
setlocal enableextensions
set "REPO=%~dp0"
if "%REPO:~-1%"=="\" set "REPO=%REPO:~0,-1%"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo Python 3 nao achado ^(py ou python no PATH^).
    pause
    exit /b 1
)

title WotM Mod kit
%PY% "%REPO%\tools\modkit_gui.py" %*
set "RC=%errorlevel%"
if not "%RC%"=="0" pause
exit /b %RC%
