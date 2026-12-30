@echo off
rem GASPAR PDF DATA TRIANGULATOR 1.2.4
setlocal
cd /d "%~dp0"
set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe"
if exist "%PYTHON_EXE%" goto direct
where py >nul 2>nul
if errorlevel 1 goto try_python
py -3.13 -c "import sys; sys.exit(sys.version_info[:2] != (3, 13))" >nul 2>nul
if not errorlevel 1 goto launcher
:try_python
where python >nul 2>nul
if errorlevel 1 goto missing
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 13))" >nul 2>nul
if errorlevel 1 goto missing
if /i "%~1"=="--check" goto check_python
python triangulator.py
goto finish
:direct
if /i "%~1"=="--check" goto check_direct
"%PYTHON_EXE%" triangulator.py
goto finish
:launcher
if /i "%~1"=="--check" goto check_launcher
py -3.13 triangulator.py
goto finish
:check_direct
"%PYTHON_EXE%" -c "import sys, tkinter, customtkinter, fitz, PIL, pytesseract, openpyxl; print(sys.version); print('Dependencias OK')"
goto finish
:check_launcher
py -3.13 -c "import sys, tkinter, customtkinter, fitz, PIL, pytesseract, openpyxl; print(sys.version); print('Dependencias OK')"
goto finish
:check_python
python -c "import sys, tkinter, customtkinter, fitz, PIL, pytesseract, openpyxl; print(sys.version); print('Dependencias OK')"
goto finish
:missing
echo No se encontro Python 3.13. Consulta README.md.
set "EXITCODE=1"
goto end
:finish
set "EXITCODE=%ERRORLEVEL%"
if not "%EXITCODE%"=="0" (
  echo Revisa las dependencias e instrucciones en README.md.
  if /i not "%~1"=="--check" pause
)
:end
exit /b %EXITCODE%
