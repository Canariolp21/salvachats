#!/bin/bash
# Crea dist/SalvaChats-x86_64.AppImage y dist/SalvaChats-VERSION-linux-x86_64.tar.gz:   bash Crear_AppImage.sh
# Hazlo en Ubuntu 22.04 (o en un contenedor ubuntu:22.04): el AppImage funciona en esa versión y en las posteriores,
# no en las anteriores. Paquetes que hacen falta:
#   sudo apt install python3-venv binutils build-essential pkg-config curl file patchelf libssl-dev \
#     libcurl4-openssl-dev libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 \
#     libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxkbcommon-x11-0 libegl1 libgl1 libpulse0 libdbus-1-3 libfontconfig1
# Con PYTHON=/ruta/python3 se usa otra versión de Python.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
mkdir -p build dist
OBRA="$PWD/build/linux"
rm -rf "$OBRA"
mkdir -p "$OBRA"

"${PYTHON:-python3}" -m venv "$OBRA/venv"
"$OBRA/venv/bin/python" -m pip install --disable-pip-version-check --quiet pyinstaller -r requirements.txt

[ -x build/libimobiledevice/bin/idevicebackup2 ] || bash compilar_libimobiledevice.sh build/libimobiledevice

"$OBRA/venv/bin/python" -m PyInstaller --noconfirm --clean --onedir --windowed --name SalvaChats \
  --distpath "$OBRA/dist" --workpath "$OBRA/work" --specpath "$OBRA" \
  --add-data "$PWD/icono.ico:." --add-data "$PWD/icono.png:." --add-data "$PWD/splash@2x.png:." \
  --add-data "$PWD/idiomas:idiomas" --add-data "$PWD/Imagenes/ios:Imagenes/ios" \
  --add-data "$PWD/LICENSE:." --add-data "$PWD/THIRD_PARTY_NOTICES.md:." --add-data "$PWD/licenses:licenses" \
  --collect-all iphone_backup_decrypt --exclude-module PIL --exclude-module tkinter --exclude-module pyi_splash salvachats.py

APP="$OBRA/SalvaChats.AppDir"
mkdir -p "$APP"
cp -a "$OBRA/dist/SalvaChats/." "$APP/"
cp -a build/libimobiledevice "$APP/_internal/libimobiledevice"
cp icono.png "$APP/salvachats.png"
ln -s SalvaChats "$APP/AppRun"
cat >"$APP/salvachats.desktop" <<'FIN'
[Desktop Entry]
Type=Application
Name=SalvaChats
Comment=WhatsApp backup from iPhone and Android to your PC
Comment[es]=Backup de WhatsApp de iPhone y Android a tu PC
Comment[pt]=Cópia do WhatsApp do iPhone e do Android para o seu PC
Exec=SalvaChats
Icon=salvachats
Categories=Utility;
Terminal=false
FIN

HERRAMIENTA=build/appimagetool
if [ ! -x "$HERRAMIENTA" ]; then
  curl -fsSL -o "$HERRAMIENTA" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$HERRAMIENTA"
fi
ARCH=x86_64 "$HERRAMIENTA" --appimage-extract-and-run --no-appstream "$APP" dist/SalvaChats-x86_64.AppImage
chmod +x dist/SalvaChats-x86_64.AppImage

# El mismo programa en una carpeta normal, comprimida en .tar.gz
VERSION=$(sed -n 's/^VERSION = "\(.*\)".*/\1/p' motor.py)
[ -n "$VERSION" ]
CARPETA="$OBRA/SalvaChats-$VERSION"
cp -a "$APP" "$CARPETA"
rm -f "$CARPETA/AppRun" "$CARPETA/.DirIcon" "$CARPETA/salvachats.desktop"
cp READ_ME.txt LEEME.txt LEIA-ME.txt LICENSE THIRD_PARTY_NOTICES.md "$CARPETA/"
cp -r licenses "$CARPETA/"
TAR="dist/SalvaChats-$VERSION-linux-x86_64.tar.gz"
tar --owner=0 --group=0 --numeric-owner -C "$OBRA" -cf - "SalvaChats-$VERSION" | gzip -9 >"$TAR"
echo
echo "Listo / Done: dist/SalvaChats-x86_64.AppImage, $TAR"
