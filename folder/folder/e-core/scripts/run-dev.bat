@echo off
setlocal
set "PROJECT_ROOT=%~dp0.."
for %%I in ("%PROJECT_ROOT%") do set "PROJECT_ROOT=%%~fI"
set "PYTHONW=%USERPROFILE%\AppData\Local\Programs\Python\Python313\pythonw.exe"
if not exist "%PYTHONW%" (
    for /d %%D in ("%USERPROFILE%\AppData\Local\Programs\Python\Python*") do if exist "%%~fD\pythonw.exe" set "PYTHONW=%%~fD\pythonw.exe"
)
if not exist "%PYTHONW%" (
    echo Python for Windows could not be found. Install Python 3.10 or newer.
    pause
    exit /b 1
)
set "PYTHONPATH=%PROJECT_ROOT%\src"
start "" /b "%PYTHONW%" -m emrps
exit /b 0
