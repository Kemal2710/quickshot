@echo off
title QuickShot v19 - Skydive Edition
cd /d "%~dp0"
color 0F

echo.
echo   QuickShot v19  ^|  Skydive Edition
echo   ----------------------------------------
echo   Einrichtung wird vorbereitet...
echo.

where python >nul 2>nul
if errorlevel 1 (
    color 0C
    echo   [Hinweis] Python wurde nicht gefunden.
    echo   Bitte installiere Python 3.10+ von https://www.python.org/downloads/
    echo   Wichtig: "Add Python to PATH" aktivieren.
    echo.
    pause
    exit /b 1
)

if not exist ".venv" (
    echo   [1/3] Erstelle Umgebung...
    python -m venv .venv >nul 2>nul
) else (
    echo   [1/3] Umgebung bereit.
)

call ".venv\Scripts\activate.bat"

echo   [2/3] Installiere Komponenten...
python -m pip install --upgrade pip -q
pip install -r requirements.txt -q

echo   [3/3] Starte QuickShot v19 (Skydive)...
start "" pythonw main.py
if errorlevel 1 (
    python main.py
)
exit /b 0
