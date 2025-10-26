@echo off
setlocal

where python >nul 2>&1 || (echo Python 3.10–3.12 is required. Install Python and try again. & exit /b 1)

REM Create venv if missing
if not exist venv (
  python -m venv venv || (echo Failed to create venv. & exit /b 1)
)

REM Activate venv
call venv\Scripts\activate

REM Install deps
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

REM Optional assets folder for WAV alarm
if not exist assets mkdir assets

REM Run (passes through any extra CLI args, e.g. --stream --no-display)
python anti_sleep_eyes_mesh.py %*
