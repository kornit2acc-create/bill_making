@echo off
rem Installs the program IN THIS FOLDER (nothing is written anywhere else) and cleans up older versions.
rem Your data stays in billing\backup of this folder; data from older copies is moved in first.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 (echo. & echo Setup did not finish - see the message above.)
pause
