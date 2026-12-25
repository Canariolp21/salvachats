**English** · [Español](THIRD_PARTY_NOTICES.es.md) · [Português](THIRD_PARTY_NOTICES.pt.md)

# Third-party components

The SalvaChats code is MIT (see [LICENSE](LICENSE)). This file lists the components by other authors that it uses or includes, their license and where to find their source code.

## 1. Included in this repository

### libimobiledevice (`libimobiledevice/` folder)

`ideviceinfo.exe` and its DLLs are only used to read the capacity of the connected iPhone. SalvaChats runs them as a separate program (it does not link to them).

- Origin: NuGet package **imobiledevice-net 1.3.17** (Quamotion): <https://www.nuget.org/packages/imobiledevice-net/1.3.17> · <https://github.com/libimobiledevice-win32/imobiledevice-net>
- Source code of the libraries: <https://github.com/libimobiledevice/libimobiledevice>, <https://github.com/libimobiledevice/libplist>, <https://github.com/libimobiledevice/libusbmuxd>

| File | Project | License |
|---|---|---|
| `ideviceinfo.exe`, `imobiledevice.dll` | libimobiledevice | LGPL-2.1 ([text](licenses/LGPL-2.1.txt)) |
| `plist.dll` | libplist | LGPL-2.1 |
| `usbmuxd.dll` | libusbmuxd | LGPL-2.1 |
| `getopt.dll` | getopt for Windows (included in imobiledevice-net) | see the original package |
| `libcrypto-1_1-x64.dll`, `libssl-1_1-x64.dll` | OpenSSL 1.1 | OpenSSL / SSLeay ([text](licenses/OpenSSL-1.1.txt)) |
| `vcruntime140.dll` | Microsoft Visual C++ Runtime | Microsoft redistributable |

**LGPL-2.1:** you may replace these DLLs with another compatible version of libimobiledevice; SalvaChats will keep working because it only calls `ideviceinfo.exe`. The source code of the version used is in the links above.

**OpenSSL:** *This product includes software developed by the OpenSSL Project for use in the OpenSSL Toolkit (http://www.openssl.org/). This product includes cryptographic software written by Eric Young (eay@cryptsoft.com).*

## 2. Python dependencies (installed with pip, not in the repository)

| Package | Used for | License | Source |
|---|---|---|---|
| iphone_backup_decrypt | opening encrypted backups | MIT (© James Sharkey) | <https://github.com/jsharkey13/iphone_backup_decrypt> |
| pycryptodome | encryption (dependency) | BSD-2-Clause / Unlicense | <https://github.com/Legrandin/pycryptodome> |
| PySide6 (Qt for Python) and shiboken6 | interface, sound and video | LGPL-3.0 ([text](licenses/LGPL-3.0.txt)) | <https://code.qt.io/cgit/pyside/pyside-setup.git/> |
| Qt 6 (inside PySide6) | interface, sound and video | LGPL-3.0 | <https://download.qt.io/official_releases/qt/> |
| FFmpeg (libraries inside PySide6) | reading audio and video | LGPL-2.1 or later ([text](licenses/LGPL-2.1.txt)) | <https://github.com/FFmpeg/FFmpeg> |
| pywin32 | Windows / MTP | PSF | <https://github.com/mhammond/pywin32> |
| PyInstaller (only to build the .exe) | packaging | GPL-2.0 with bootloader exception | <https://github.com/pyinstaller/pyinstaller> |
| Python | language | PSF | <https://www.python.org/> |

## 3. Included only in the `.exe` in Releases

The `.exe` built with PyInstaller contains Python, the packages above (except PyInstaller, of which it only carries the bootloader) and the `libimobiledevice/` folder. While it opens, PyInstaller shows the loading image with Tcl/Tk (Tcl/Tk license, BSD-style: <https://www.tcl-lang.org/software/tcltk/license.html>).

### Qt, PySide6 and FFmpeg (LGPL)

- SalvaChats uses unmodified Qt and PySide6 under the **LGPL-3.0** ([text](licenses/LGPL-3.0.txt), which builds on the [GPL-3.0](licenses/GPL-3.0.txt)). Qt is a trademark of The Qt Company Ltd.
- The FFmpeg libraries shipped with Qt are distributed under the **LGPL-2.1 or later**. Information from Qt: <https://doc.qt.io/qt-6/qtmultimedia-attribution-ffmpeg.html>.
- **You may replace these libraries with another version:** install the one you want in `.venv` and run `Iniciar.bat`, or build your own `.exe` with `Crear_EXE.bat`. All the SalvaChats code you need is in this repository.

## 4. Included only in the Linux programs in Releases (AppImage and .tar.gz)

Both contain Python and the packages in section 2 (except pywin32 and, of PyInstaller, only the bootloader), without modifications. They also carry:

| Component | Used for | License | Source |
|---|---|---|---|
| libimobiledevice 1.4.0, libplist 2.7.0, libusbmuxd 2.1.1, libimobiledevice-glue 1.3.2 | iPhone backup and capacity | LGPL-2.1 ([text](licenses/LGPL-2.1.txt)) | <https://github.com/libimobiledevice/libimobiledevice/releases/tag/1.4.0>, <https://github.com/libimobiledevice/libplist/releases/tag/2.7.0>, <https://github.com/libimobiledevice/libusbmuxd/releases/tag/2.1.1>, <https://github.com/libimobiledevice/libimobiledevice-glue/releases/tag/1.3.2> |
| OpenSSL 3.0 (from Ubuntu 22.04) | secure connection to the iPhone | Apache-2.0 ([text](licenses/Apache-2.0.txt)) | <https://packages.ubuntu.com/source/jammy/openssl> |
| System libraries from Ubuntu 22.04 that Qt needs (GLib, XCB, libxkbcommon, D-Bus, libstdc++ and others) | interface | their own (LGPL, MIT, GPL with exception…) | <https://packages.ubuntu.com/jammy/> |
| AppImage runtime (type2-runtime), AppImage only | opening the file | MIT | <https://github.com/AppImage/type2-runtime> |

SalvaChats runs the libimobiledevice tools as separate programs (it does not link to them). They are compiled unmodified by `compilar_libimobiledevice.sh`. **You may replace any of these libraries:** swap the file in the `_internal` folder of the `.tar.gz` (or of the AppImage, extracted with `--appimage-extract`), or build your own with `Crear_AppImage.sh`. The section above on Qt, PySide6 and FFmpeg also applies to the Linux programs.

## 5. Graphics

- SalvaChats icon and logo (`icono.*`, `logo_salvachats.svg`): made for this project, MIT.
- iPhone drawings and wallpapers on the card: drawn by code, made for this project.
- iOS version icons (`Imagenes/ios/`): drawings made for this project (a shield with the version number), MIT. They use no Apple images or logos.
- Inter font (in the images in `docs/img/`, the numbers on the icons in `Imagenes/ios/` and the PDF manuals): SIL Open Font License 1.1, <https://rsms.me/inter/>.

## Trademarks

WhatsApp is a trademark of WhatsApp LLC / Meta Platforms, Inc. iPhone, iOS and iTunes are trademarks of Apple Inc. Android is a trademark of Google LLC. SalvaChats is not affiliated with any of these companies.
