@echo off
rem Builds the Godzilla: Save the Earth monsters from your own ISO into the mods folder (tools/ste_mods.py).
rem It asks for the ISO and for the mods folder; both can also be given:  godzilla_ste.bat "C:\path\game.iso" "C:\path\mods"
setlocal enableextensions
title Godzilla: Save the Earth monsters
set "EXE=%~dp0ste_mods\WotM_SteMods.exe"
if exist "%EXE%" (
    "%EXE%" %*
) else if exist "%~dp0tools\ste_mods.py" (
    python "%~dp0tools\ste_mods.py" %*
) else (
    echo ste_mods\WotM_SteMods.exe is missing: unzip the whole package again.
)
echo.
pause
