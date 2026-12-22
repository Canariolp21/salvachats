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
| Pillow | miniaturas | MIT-CMU | <https://github.com/python-pillow/Pillow> |
| imageio-ffmpeg | lanza FFmpeg para convertir audios | BSD-2-Clause | <https://github.com/imageio/imageio-ffmpeg> |
| pywin32 | Windows / MTP | PSF | <https://github.com/mhammond/pywin32> |
| PyInstaller (solo para crear el .exe) | empaquetar | GPL-2.0 con excepción del bootloader | <https://github.com/pyinstaller/pyinstaller> |
| Python + Tkinter (Tcl/Tk) | lenguaje e interfaz | PSF / licencia Tcl/Tk (BSD) | <https://www.python.org/> |

## 3. Incluidos solo en el `.exe` de Releases

El `.exe` hecho con PyInstaller lleva dentro Python, Tkinter, los paquetes de arriba, la carpeta `libimobiledevice/` y **FFmpeg**.

### FFmpeg

- Viene dentro de `imageio-ffmpeg` (archivo `ffmpeg-win-x86_64-v9.0.2.exe` en la versión 0.8.2). SalvaChats lo ejecuta como un programa aparte para convertir las notas de voz `.opus` a WAV.
- Esa compilación está hecha con `--enable-gpl --enable-version3`, así que su licencia es **GPL-3.0** ([texto](licenses/GPL-3.0.txt)).
- Código fuente de FFmpeg: <https://ffmpeg.org/download.html#get-sources> · <https://github.com/FFmpeg/FFmpeg>. Script de compilación de imageio-ffmpeg: <https://github.com/imageio/imageio-ffmpeg>.
- FFmpeg es un programa independiente: su licencia GPL no se extiende al código de SalvaChats.

## 4. Recursos gráficos

- Icono y logo de SalvaChats (`icono.*`, `logo_salvachats.svg`): propios del proyecto, MIT.
- Dibujos de los iPhone y fondos de pantalla de la ficha: dibujados por código, propios del proyecto.
- Iconos de versión de iOS (`Imagenes/ios/`): dibujos propios del proyecto (un escudo con el número de versión), MIT. No usan imágenes ni logotipos de Apple.
- Fuente Inter (en las imágenes de `docs/img/`, los números de los iconos de `Imagenes/ios/` y `Manual_SalvaChats.pdf`): SIL Open Font License 1.1, <https://rsms.me/inter/>.

## Marcas

WhatsApp es una marca de WhatsApp LLC / Meta Platforms, Inc. iPhone, iOS e iTunes son marcas de Apple Inc. Android es una marca de Google LLC. SalvaChats no está afiliado a ninguna de estas empresas.
