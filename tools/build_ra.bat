@echo off
rem Compila o RetroAchievements (native/ra/wotm_ra.cpp + rcheevos): wotm_ra.dll e wotm_ra_login.exe, ao lado do wotm.exe do build_dev.
rem O rcheevos (https://github.com/RetroAchievements/rcheevos, tag v12.5.0, MIT) fica clonado em <runtime>\rcheevos.
setlocal enableextensions
for %%I in ("%~dp0..") do set "REPO=%%~fI"
set /p RT=<"%REPO%\.wotm_recomp_dir"
if "%RT:~-1%"==" " set "RT=%RT:~0,-1%"
if not exist "%RT%\rcheevos\include\rc_client.h" (
    echo Falta "%RT%\rcheevos": git clone -b v12.5.0 https://github.com/RetroAchievements/rcheevos
    exit /b 1
)
call "%RT%\msvc_env.bat"
set "OUT=%RT%\build_dev\ps2xRuntime"
if not exist "%RT%\build_ra" mkdir "%RT%\build_ra"
cd /d "%RT%\build_ra" || exit /b 1
set "R=%RT%\rcheevos"
set "D=/nologo /O2 /MT /utf-8 /D_CRT_SECURE_NO_WARNINGS /DRC_DISABLE_LUA /DRC_CLIENT_SUPPORTS_HASH /I%R%\include /I%R%\src"
cl %D% /c /MP "%R%\src\rc_client.c" "%R%\src\rc_compat.c" "%R%\src\rc_util.c" "%R%\src\rc_version.c" "%R%\src\rapi\*.c" "%R%\src\rcheevos\*.c" "%R%\src\rhash\*.c" >rc.log || (type rc.log & exit /b 1)
lib /nologo /out:rcheevos.lib *.obj >nul || exit /b 1
if not exist w mkdir w
cl %D% /std:c++20 /EHsc /LD /Fow\ "%REPO%\native\ra\wotm_ra.cpp" rcheevos.lib winhttp.lib /Fe:"%OUT%\wotm_ra.dll" /link /implib:w\wotm_ra.lib || exit /b 1
cl %D% /std:c++20 /EHsc /DWOTM_RA_LOGIN /Fow\ "%REPO%\native\ra\wotm_ra.cpp" rcheevos.lib winhttp.lib /Fe:"%OUT%\wotm_ra_login.exe" || exit /b 1
echo OK
