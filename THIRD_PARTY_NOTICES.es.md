[English](THIRD_PARTY_NOTICES.md) · **Español** · [Português](THIRD_PARTY_NOTICES.pt.md)

# Componentes de terceros

El código de SalvaChats es MIT (ver [LICENSE](LICENSE)). Este archivo recoge los componentes de otros autores que usa o incluye, su licencia y dónde está su código fuente.

## 1. Incluidos en este repositorio

### libimobiledevice (carpeta `libimobiledevice/`)

`ideviceinfo.exe` y sus DLL se usan solo para leer la capacidad del iPhone conectado. SalvaChats los ejecuta como un programa aparte (no los enlaza).

- Origen: paquete NuGet **imobiledevice-net 1.3.17** (Quamotion): <https://www.nuget.org/packages/imobiledevice-net/1.3.17> · <https://github.com/libimobiledevice-win32/imobiledevice-net>
- Código fuente de las bibliotecas: <https://github.com/libimobiledevice/libimobiledevice>, <https://github.com/libimobiledevice/libplist>, <https://github.com/libimobiledevice/libusbmuxd>

| Archivo | Proyecto | Licencia |
|---|---|---|
| `ideviceinfo.exe`, `imobiledevice.dll` | libimobiledevice | LGPL-2.1 ([texto](licenses/LGPL-2.1.txt)) |
| `plist.dll` | libplist | LGPL-2.1 |
| `usbmuxd.dll` | libusbmuxd | LGPL-2.1 |
| `getopt.dll` | getopt para Windows (incluido en imobiledevice-net) | ver el paquete de origen |
| `libcrypto-1_1-x64.dll`, `libssl-1_1-x64.dll` | OpenSSL 1.1 | OpenSSL / SSLeay ([texto](licenses/OpenSSL-1.1.txt)) |
| `vcruntime140.dll` | Microsoft Visual C++ Runtime | redistribuible de Microsoft |

**LGPL-2.1:** puedes sustituir estas DLL por otra versión compatible de libimobiledevice; SalvaChats seguirá funcionando porque solo llama a `ideviceinfo.exe`. El código fuente de la versión usada está en los enlaces de arriba.

**OpenSSL:** *This product includes software developed by the OpenSSL Project for use in the OpenSSL Toolkit (http://www.openssl.org/). This product includes cryptographic software written by Eric Young (eay@cryptsoft.com).*

## 2. Dependencias de Python (se instalan con pip, no están en el repositorio)

| Paquete | Uso | Licencia | Código |
|---|---|---|---|
| iphone_backup_decrypt | abrir copias cifradas | MIT (© James Sharkey) | <https://github.com/jsharkey13/iphone_backup_decrypt> |
| pycryptodome | cifrado (dependencia) | BSD-2-Clause / Unlicense | <https://github.com/Legrandin/pycryptodome> |
| PySide6 (Qt for Python) y shiboken6 | interfaz, sonido y vídeo | LGPL-3.0 ([texto](licenses/LGPL-3.0.txt)) | <https://code.qt.io/cgit/pyside/pyside-setup.git/> |
| Qt 6 (dentro de PySide6) | interfaz, sonido y vídeo | LGPL-3.0 | <https://download.qt.io/official_releases/qt/> |
| FFmpeg (bibliotecas dentro de PySide6) | leer audios y vídeos | LGPL-2.1 o posterior ([texto](licenses/LGPL-2.1.txt)) | <https://github.com/FFmpeg/FFmpeg> |
| pywin32 | Windows / MTP | PSF | <https://github.com/mhammond/pywin32> |
| PyInstaller (solo para crear el .exe) | empaquetar | GPL-2.0 con excepción del bootloader | <https://github.com/pyinstaller/pyinstaller> |
| Python | lenguaje | PSF | <https://www.python.org/> |

## 3. Incluidos solo en el `.exe` de Releases

El `.exe` hecho con PyInstaller lleva dentro Python, los paquetes de arriba (menos PyInstaller, del que solo lleva el arranque) y la carpeta `libimobiledevice/`. Mientras se abre, PyInstaller muestra la imagen de carga con Tcl/Tk (licencia Tcl/Tk, tipo BSD: <https://www.tcl-lang.org/software/tcltk/license.html>).

### Qt, PySide6 y FFmpeg (LGPL)

- SalvaChats usa Qt y PySide6 sin modificar, bajo la **LGPL-3.0** ([texto](licenses/LGPL-3.0.txt), que se apoya en la [GPL-3.0](licenses/GPL-3.0.txt)). Qt es una marca de The Qt Company Ltd.
- Las bibliotecas de FFmpeg que trae Qt se distribuyen bajo la **LGPL-2.1 o posterior**. Información de Qt: <https://doc.qt.io/qt-6/qtmultimedia-attribution-ffmpeg.html>.
- **Puedes cambiar estas bibliotecas por otra versión:** instala la que quieras en `.venv` y ejecuta `Iniciar.bat`, o crea tu propio `.exe` con `Crear_EXE.bat`. Todo el código de SalvaChats necesario está en este repositorio.

## 4. Incluidos solo en los programas de Linux de Releases (AppImage y .tar.gz)

Los dos llevan dentro Python y los paquetes de la sección 2 (menos pywin32 y, de PyInstaller, solo el arranque), sin modificar. Además incluyen:

| Componente | Uso | Licencia | Código |
|---|---|---|---|
| libimobiledevice 1.4.0, libplist 2.7.0, libusbmuxd 2.1.1, libimobiledevice-glue 1.3.2 | copia y capacidad del iPhone | LGPL-2.1 ([texto](licenses/LGPL-2.1.txt)) | <https://github.com/libimobiledevice/libimobiledevice/releases/tag/1.4.0>, <https://github.com/libimobiledevice/libplist/releases/tag/2.7.0>, <https://github.com/libimobiledevice/libusbmuxd/releases/tag/2.1.1>, <https://github.com/libimobiledevice/libimobiledevice-glue/releases/tag/1.3.2> |
| OpenSSL 3.0 (de Ubuntu 22.04) | conexión segura con el iPhone | Apache-2.0 ([texto](licenses/Apache-2.0.txt)) | <https://packages.ubuntu.com/source/jammy/openssl> |
| Bibliotecas del sistema de Ubuntu 22.04 que necesita Qt (GLib, XCB, libxkbcommon, D-Bus, libstdc++ y otras) | interfaz | las suyas (LGPL, MIT, GPL con excepción…) | <https://packages.ubuntu.com/jammy/> |
| Arranque de AppImage (type2-runtime), solo en el AppImage | abrir el archivo | MIT | <https://github.com/AppImage/type2-runtime> |

SalvaChats ejecuta las herramientas de libimobiledevice como programas aparte (no las enlaza). Las compila sin cambios `compilar_libimobiledevice.sh`. **Puedes cambiar cualquiera de estas bibliotecas:** sustituye el archivo en la carpeta `_internal` del `.tar.gz` (o del AppImage, extraído con `--appimage-extract`), o crea el tuyo con `Crear_AppImage.sh`. Lo dicho arriba sobre Qt, PySide6 y FFmpeg también vale para los programas de Linux.

## 5. Recursos gráficos

- Icono y logo de SalvaChats (`icono.*`, `logo_salvachats.svg`): propios del proyecto, MIT.
- Dibujos de los iPhone y fondos de pantalla de la ficha: dibujados por código, propios del proyecto.
- Iconos de versión de iOS (`Imagenes/ios/`): dibujos propios del proyecto (un escudo con el número de versión), MIT. No usan imágenes ni logotipos de Apple.
- Fuente Inter (en las imágenes de `docs/img/`, los números de los iconos de `Imagenes/ios/` y los manuales en PDF): SIL Open Font License 1.1, <https://rsms.me/inter/>.

## Marcas

WhatsApp es una marca de WhatsApp LLC / Meta Platforms, Inc. iPhone, iOS e iTunes son marcas de Apple Inc. Android es una marca de Google LLC. SalvaChats no está afiliado a ninguna de estas empresas.
