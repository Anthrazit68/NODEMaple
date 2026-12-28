@echo off
rem Double-click to install the NODEMaple components in Grasshopper.
rem Run "Install NODELibrary.mw" in Maple first.
title NODEMaple - Grasshopper components
if not exist "%~dp0Grasshopper\Install-Userobjects.ps1" (
  echo The installation files were not found.
  echo Unpack the complete ZIP file first, then start this file from the unpacked folder.
  echo.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Grasshopper\Install-Userobjects.ps1"
set result=%errorlevel%
echo.
pause
exit /b %result%
