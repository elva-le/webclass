@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "PYTHON=python"
if exist "%USERPROFILE%\anaconda3\python.exe" set "PYTHON=%USERPROFILE%\anaconda3\python.exe"
if not exist ".local\venv\Scripts\python.exe" (
    echo [1/3] Preparing Python for Aura Villa...
    "%PYTHON%" -m venv .local\venv
    if errorlevel 1 goto failed
)
set "PYTHON=.local\venv\Scripts\python.exe"
fc /b requirements.txt .local\installed.txt >nul 2>&1
if errorlevel 1 (
    echo [2/3] Installing the required packages for the first run...
    "%PYTHON%" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto failed
    copy /Y requirements.txt .local\installed.txt >nul
)
echo [3/3] Preparing PostgreSQL and opening Aura Villa...
"%PYTHON%" local_demo.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo Unable to start. Check Python, PostgreSQL and the instructions in README.md.
pause
exit /b 1
