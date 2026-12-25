@echo off
chcp 65001 >nul
title Crear SalvaChats.exe
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Open Iniciar.bat once first: it prepares the components needed.
  echo Abre antes Iniciar.bat una vez: prepara los componentes que hacen falta.
  pause
  exit /b 1
)
echo Building SalvaChats.exe. It takes a few minutes...
echo Creando SalvaChats.exe. Tarda unos minutos...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --quiet pyinstaller -r requirements.txt
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name SalvaChats --icon icono.ico --splash splash.png ^
  --add-data "icono.ico;." --add-data "icono.png;." --add-data "splash.png;." --add-data "splash@2x.png;." ^
  --add-data "idiomas;idiomas" --add-data "Imagenes\ios;Imagenes\ios" --add-data "libimobiledevice;libimobiledevice" ^
  --add-data "LICENSE;." --add-data "THIRD_PARTY_NOTICES.md;." --add-data "licenses;licenses" ^
  --collect-all iphone_backup_decrypt --hidden-import win32com.client --hidden-import win32com.shell.shell --hidden-import pythoncom ^
  --exclude-module PIL salvachats.py
if errorlevel 1 goto error
echo.
echo Done: the program is in "dist\SalvaChats.exe"
echo Listo: el programa está en "dist\SalvaChats.exe"
pause
exit /b 0

:error
echo.
echo Something went wrong. See the text above.
echo No se ha podido crear. El motivo está en el texto de arriba.
pause
exit /b 1
