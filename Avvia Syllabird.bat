@echo off
rem Avvia Syllabird e apre il browser
cd /d "%~dp0"

rem Cerca Python: prima il launcher "py", poi "python" (escludendo l'alias del Microsoft Store)
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"

if not defined PY (
    echo.
    echo  Python non trovato su questo PC.
    echo  Installalo da https://www.python.org/downloads/
    echo  ^(durante l'installazione spunta "Add python.exe to PATH"^)
    echo.
    pause
    exit /b 1
)

rem Se il server si chiude con un errore, la finestra resta aperta per leggerlo
start "Syllabird" /min cmd /c "%PY% server.py || (echo. & echo Il portale si e' chiuso con un errore. & pause)"
