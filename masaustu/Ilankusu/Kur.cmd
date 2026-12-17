@echo off
title Ilankusu kurulumu
if not exist "%~dp0kurulum\kur.ps1" (
  echo Kurulum dosyalari bulunamadi. Once zip dosyasini bir klasore cikarin, sonra Kur.cmd dosyasini oradan calistirin.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kurulum\kur.ps1"
