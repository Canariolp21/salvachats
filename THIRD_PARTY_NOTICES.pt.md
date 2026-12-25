[English](THIRD_PARTY_NOTICES.md) · [Español](THIRD_PARTY_NOTICES.es.md) · **Português**

# Componentes de terceiros

O código do SalvaChats é MIT (ver [LICENSE](LICENSE)). Este ficheiro reúne os componentes de outros autores que usa ou inclui, a sua licença e onde está o seu código-fonte.

## 1. Incluídos neste repositório

### libimobiledevice (pasta `libimobiledevice/`)

O `ideviceinfo.exe` e as suas DLL só são usados para ler a capacidade do iPhone ligado. O SalvaChats executa-os como um programa à parte (não faz ligação a eles).

- Origem: pacote NuGet **imobiledevice-net 1.3.17** (Quamotion): <https://www.nuget.org/packages/imobiledevice-net/1.3.17> · <https://github.com/libimobiledevice-win32/imobiledevice-net>
- Código-fonte das bibliotecas: <https://github.com/libimobiledevice/libimobiledevice>, <https://github.com/libimobiledevice/libplist>, <https://github.com/libimobiledevice/libusbmuxd>

| Ficheiro | Projeto | Licença |
|---|---|---|
| `ideviceinfo.exe`, `imobiledevice.dll` | libimobiledevice | LGPL-2.1 ([texto](licenses/LGPL-2.1.txt)) |
| `plist.dll` | libplist | LGPL-2.1 |
| `usbmuxd.dll` | libusbmuxd | LGPL-2.1 |
| `getopt.dll` | getopt para Windows (incluído no imobiledevice-net) | ver o pacote de origem |
| `libcrypto-1_1-x64.dll`, `libssl-1_1-x64.dll` | OpenSSL 1.1 | OpenSSL / SSLeay ([texto](licenses/OpenSSL-1.1.txt)) |
| `vcruntime140.dll` | Microsoft Visual C++ Runtime | redistribuível da Microsoft |

**LGPL-2.1:** pode substituir estas DLL por outra versão compatível da libimobiledevice; o SalvaChats continuará a funcionar porque só chama o `ideviceinfo.exe`. O código-fonte da versão usada está nas ligações acima.

**OpenSSL:** *This product includes software developed by the OpenSSL Project for use in the OpenSSL Toolkit (http://www.openssl.org/). This product includes cryptographic software written by Eric Young (eay@cryptsoft.com).*

## 2. Dependências de Python (instalam-se com pip, não estão no repositório)

| Pacote | Uso | Licença | Código |
|---|---|---|---|
| iphone_backup_decrypt | abrir cópias cifradas | MIT (© James Sharkey) | <https://github.com/jsharkey13/iphone_backup_decrypt> |
| pycryptodome | cifragem (dependência) | BSD-2-Clause / Unlicense | <https://github.com/Legrandin/pycryptodome> |
| PySide6 (Qt for Python) e shiboken6 | interface, som e vídeo | LGPL-3.0 ([texto](licenses/LGPL-3.0.txt)) | <https://code.qt.io/cgit/pyside/pyside-setup.git/> |
| Qt 6 (dentro do PySide6) | interface, som e vídeo | LGPL-3.0 | <https://download.qt.io/official_releases/qt/> |
| FFmpeg (bibliotecas dentro do PySide6) | ler áudios e vídeos | LGPL-2.1 ou posterior ([texto](licenses/LGPL-2.1.txt)) | <https://github.com/FFmpeg/FFmpeg> |
| pywin32 | Windows / MTP | PSF | <https://github.com/mhammond/pywin32> |
| PyInstaller (só para criar o .exe) | empacotar | GPL-2.0 com exceção do bootloader | <https://github.com/pyinstaller/pyinstaller> |
| Python | linguagem | PSF | <https://www.python.org/> |

## 3. Incluídos apenas no `.exe` de Releases

O `.exe` feito com o PyInstaller leva dentro o Python, os pacotes acima (menos o PyInstaller, do qual só leva o arranque) e a pasta `libimobiledevice/`. Enquanto abre, o PyInstaller mostra a imagem de carregamento com Tcl/Tk (licença Tcl/Tk, tipo BSD: <https://www.tcl-lang.org/software/tcltk/license.html>).

### Qt, PySide6 e FFmpeg (LGPL)

- O SalvaChats usa o Qt e o PySide6 sem modificações, sob a **LGPL-3.0** ([texto](licenses/LGPL-3.0.txt), que se apoia na [GPL-3.0](licenses/GPL-3.0.txt)). Qt é uma marca da The Qt Company Ltd.
- As bibliotecas do FFmpeg que vêm com o Qt são distribuídas sob a **LGPL-2.1 ou posterior**. Informação do Qt: <https://doc.qt.io/qt-6/qtmultimedia-attribution-ffmpeg.html>.
- **Pode trocar estas bibliotecas por outra versão:** instale a que quiser em `.venv` e execute o `Iniciar.bat`, ou crie o seu próprio `.exe` com o `Crear_EXE.bat`. Todo o código do SalvaChats necessário está neste repositório.

## 4. Incluídos apenas nos programas de Linux de Releases (AppImage e .tar.gz)

Os dois levam dentro o Python e os pacotes da secção 2 (menos o pywin32 e, do PyInstaller, só o arranque), sem modificações. Incluem ainda:

| Componente | Uso | Licença | Código |
|---|---|---|---|
| libimobiledevice 1.4.0, libplist 2.7.0, libusbmuxd 2.1.1, libimobiledevice-glue 1.3.2 | cópia e capacidade do iPhone | LGPL-2.1 ([texto](licenses/LGPL-2.1.txt)) | <https://github.com/libimobiledevice/libimobiledevice/releases/tag/1.4.0>, <https://github.com/libimobiledevice/libplist/releases/tag/2.7.0>, <https://github.com/libimobiledevice/libusbmuxd/releases/tag/2.1.1>, <https://github.com/libimobiledevice/libimobiledevice-glue/releases/tag/1.3.2> |
| OpenSSL 3.0 (do Ubuntu 22.04) | ligação segura ao iPhone | Apache-2.0 ([texto](licenses/Apache-2.0.txt)) | <https://packages.ubuntu.com/source/jammy/openssl> |
| Bibliotecas do sistema do Ubuntu 22.04 de que o Qt precisa (GLib, XCB, libxkbcommon, D-Bus, libstdc++ e outras) | interface | as suas (LGPL, MIT, GPL com exceção…) | <https://packages.ubuntu.com/jammy/> |
| Arranque do AppImage (type2-runtime), só no AppImage | abrir o ficheiro | MIT | <https://github.com/AppImage/type2-runtime> |

O SalvaChats executa as ferramentas da libimobiledevice como programas à parte (não se liga a elas). São compiladas sem alterações pelo `compilar_libimobiledevice.sh`. **Pode trocar qualquer uma destas bibliotecas:** substitua o ficheiro na pasta `_internal` do `.tar.gz` (ou do AppImage, extraído com `--appimage-extract`), ou crie o seu com o `Crear_AppImage.sh`. O que se diz acima sobre o Qt, o PySide6 e o FFmpeg também vale para os programas de Linux.

## 5. Recursos gráficos

- Ícone e logótipo do SalvaChats (`icono.*`, `logo_salvachats.svg`): próprios do projeto, MIT.
- Desenhos dos iPhone e fundos de ecrã da ficha: desenhados por código, próprios do projeto.
- Ícones de versão do iOS (`Imagenes/ios/`): desenhos próprios do projeto (um escudo com o número da versão), MIT. Não usam imagens nem logótipos da Apple.
- Tipo de letra Inter (nas imagens de `docs/img/`, nos números dos ícones de `Imagenes/ios/` e nos manuais em PDF): SIL Open Font License 1.1, <https://rsms.me/inter/>.

## Marcas

WhatsApp é uma marca da WhatsApp LLC / Meta Platforms, Inc. iPhone, iOS e iTunes são marcas da Apple Inc. Android é uma marca da Google LLC. O SalvaChats não é afiliado a nenhuma destas empresas.
