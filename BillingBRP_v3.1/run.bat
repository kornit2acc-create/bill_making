@echo off
rem Starts the bill/accounting program and opens the browser.
rem If an older copy is still running (e.g. a previous install), it is stopped and this version is started instead.
if not exist "%~dp0.venv\Scripts\pythonw.exe" (
  echo Not installed yet - run install.bat first.
  pause & exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0billing\start.ps1"
