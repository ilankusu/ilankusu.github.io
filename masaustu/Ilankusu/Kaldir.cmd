@echo off
title Ilankusu kaldirma
set "BETIK=%LOCALAPPDATA%\Ilankusu\kaldir.ps1"
if not exist "%BETIK%" set "BETIK=%~dp0kurulum\kaldir.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%BETIK%"
