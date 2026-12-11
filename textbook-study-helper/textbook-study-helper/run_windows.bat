@echo off
REM Double-click this file on Windows to start the app.
setlocal
cd /d "%~dp0"

REM ---- 1. Find a real Python 3.10+ (the Microsoft Store "python" stub does not count)
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto :have_python
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=python"
if not defined PY goto :no_python

:have_python
echo [1/4] Python found:
%PY% --version

REM ---- 2. Create the virtual environment (rebuild it if a previous attempt broke it)
if exist ".venv\Scripts\python.exe" goto :venv_ok
if exist ".venv" rmdir /s /q ".venv"
echo [2/4] Creating virtual environment...
%PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto :venv_fail
:venv_ok
set "VPY=%~dp0.venv\Scripts\python.exe"

REM ---- 3. Install packages only when requirements.txt has changed
fc /b requirements.txt .venv\requirements.installed >nul 2>nul
if not errorlevel 1 goto :run
echo [3/4] Installing packages. The first run can take several minutes...
"%VPY%" -m pip install --upgrade pip
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 goto :pip_fail
copy /y requirements.txt .venv\requirements.installed >nul

:run
if not exist ".env" copy ".env.example" ".env" >nul
echo [4/4] Starting the app. If no browser opens, go to http://localhost:8501  (close this window to stop)
"%VPY%" -m streamlit run app.py
pause
exit /b 0

:no_python
echo.
echo ERROR: Python 3.10 or newer was not found.
echo   1. Install Python from https://www.python.org/downloads/
echo      and CHECK "Add python.exe to PATH" on the first installer screen.
echo   2. If it still fails: Settings - Apps - Advanced app settings - App execution aliases
echo      and turn OFF "python.exe" and "python3.exe" (the Microsoft Store shortcuts).
echo   3. Close this window and double-click run_windows.bat again.
echo.
pause
exit /b 1

:venv_fail
echo.
echo ERROR: Could not create the virtual environment in:
echo   %~dp0.venv
echo   Try moving this folder to a simple path such as C:\study-helper and run again.
echo.
pause
exit /b 1

:pip_fail
echo.
echo ERROR: Package installation failed. Check your internet connection and run again.
echo   The messages above show which package failed.
echo.
pause
exit /b 1
