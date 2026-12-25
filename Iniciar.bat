@echo off
chcp 65001 >nul
title SalvaChats
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && python -c "import sys" >nul 2>nul && set "PY=python")
if not defined PY (
  echo Python was not found. Installing it...
  echo No se ha encontrado Python. Se va a instalar...
  winget install -e --id Python.Python.3.13 --accept-source-agreements --accept-package-agreements
  echo.
  echo When it finishes, close this window and open Iniciar.bat again
  echo Cuando termine, cierra esta ventana y vuelve a abrir Iniciar.bat
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Preparing SalvaChats. First time only...
  echo Preparando SalvaChats. Solo la primera vez...
  %PY% -m venv .venv
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -c "import PySide6.QtWidgets, PySide6.QtSvg, PySide6.QtMultimedia, iphone_backup_decrypt, win32com.client" >nul 2>nul
if errorlevel 1 (
  echo Downloading the components, about 140 MB. First time only, it may take a few minutes...
  echo Descargando los componentes, unos 140 MB. Solo la primera vez, puede tardar unos minutos...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
  if errorlevel 1 goto error
)
start "" ".venv\Scripts\pythonw.exe" "%~dp0salvachats.py"
exit /b 0

:error
echo.
echo Something went wrong. See the text above.
echo No se ha podido preparar. El motivo está en el texto de arriba.
pause
exit /b 1
