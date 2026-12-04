@echo off
rem Shows which version is in this folder and which version is running right now.
cd /d "%~dp0"
set /p V=<billing\VERSION.txt
echo.
echo   Version in this folder : %V%
echo   Folder                 : %~dp0
powershell -NoProfile -Command "try { $r = Invoke-RestMethod http://127.0.0.1:5000/api/version -TimeoutSec 3; '  Running program        : ' + $r.version; '  Running from           : ' + $r.folder; if ($r.version -eq '%V%') { ''; '  OK - the running program is this version.' } else { ''; '  DIFFERENT - run run.bat to switch to the version in this folder.' } } catch { '  Running program        : not running, or an old version without a number'; ''; '  Run run.bat to start this version.' }"
echo.
pause
