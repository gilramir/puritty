@echo off
rem Adds puritty to the Start menu: double-click this file, or run it with
rem -Desktop to add the icons to the desktop too, or -Remove to take them
rem away. install-shortcuts.ps1, beside it, does the work.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-shortcuts.ps1" %*
if "%~1"=="" pause
