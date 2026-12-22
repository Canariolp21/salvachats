@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Creando SalvaChats.exe (opcional, para no depender de Python)...
py -3 -m pip install --user --quiet pyinstaller iphone_backup_decrypt pillow imageio-ffmpeg pywin32
py -3 -m PyInstaller --noconfirm --onefile --windowed --name SalvaChats --icon icono.ico --splash splash.png ^
  --add-data "icono.ico;." --add-data "icono.png;." --add-data "splash.png;." --add-data "splash@2x.png;." --add-data "libimobiledevice;libimobiledevice" --add-data "Imagenes\ios;Imagenes\ios" ^
  --collect-all iphone_backup_decrypt --collect-all imageio_ffmpeg --hidden-import win32com.client --hidden-import win32com.shell.shell --hidden-import pythoncom whatsapp_iphone.py
echo.
echo Listo: el programa esta en la carpeta "dist\SalvaChats.exe"
pause
