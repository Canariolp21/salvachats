@echo off
chcp 65001 >nul
title SalvaChats
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3" && set "PYW=pyw -3"
if not defined PY (where python >nul 2>nul && python -c "import sys" >nul 2>nul && set "PY=python" && set "PYW=pythonw")

if not defined PY (
  echo No se ha encontrado Python en este ordenador. Se va a instalar ahora...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo.
  echo Python instalado. Cierra esta ventana y vuelve a abrir Iniciar.bat
  pause
  exit /b
)

%PY% -c "import iphone_backup_decrypt, PIL, imageio_ffmpeg, win32com.client" >nul 2>nul
if errorlevel 1 (
  echo Instalando el componente de copias cifradas, miniaturas, audios y Android (solo la primera vez, puede tardar un poco^)...
  %PY% -m pip install --user --quiet iphone_backup_decrypt pillow imageio-ffmpeg pywin32
)

start "" %PYW% "%~dp0whatsapp_iphone.py"
