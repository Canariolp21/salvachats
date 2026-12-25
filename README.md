<p align="center">
  <b>English</b> &nbsp;·&nbsp; <a href="README.es.md">Español</a> &nbsp;·&nbsp; <a href="README.pt.md">Português</a>
</p>

<p align="center">
  <img src="docs/img/en/banner.png" alt="SalvaChats: WhatsApp backup from iPhone and Android to your PC" width="100%">
</p>

<p align="center">
  <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0B5F73?logo=windows&logoColor=white">
  <img alt="Linux" src="https://img.shields.io/badge/Linux-AppImage%20%7C%20tar.gz-0B5F73?logo=linux&logoColor=white">
  <img alt="Python 3" src="https://img.shields.io/badge/Python-3-14A3A8?logo=python&logoColor=white">
  <img alt="English, Spanish and Portuguese" src="https://img.shields.io/badge/languages-EN%20%7C%20ES%20%7C%20PT-2B62A8">
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-17714B">
  <img alt="100% local" src="https://img.shields.io/badge/data-100%25%20local-555">
</p>

<p align="center">
  <b>Save your WhatsApp photos, videos, voice notes, documents and chats in regular folders on your PC.</b><br>
  Nothing is uploaded, nothing on your phone is changed, and it is free.
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇️ Download SalvaChats for Windows or Linux</b></a>
  &nbsp;·&nbsp; <a href="#how-to-use-it">How to use it</a>
  &nbsp;·&nbsp; <a href="Manual_SalvaChats_EN.pdf">PDF manual</a>
  &nbsp;·&nbsp; <a href="CHANGELOG.md">What's new</a>
  &nbsp;·&nbsp; <a href="#faq">FAQ</a>
</p>

> [!NOTE]
> SalvaChats is an independent project. **It is not affiliated with, sponsored or endorsed by WhatsApp LLC, Meta Platforms or Apple Inc.** “WhatsApp”, “iPhone” and “iOS” are trademarks of their respective owners and are used here only to explain what the app works with.

---

## Contents

- [What is SalvaChats?](#what-is-salvachats)
- [Screenshots](#screenshots)
- [What it can do](#what-it-can-do)
- [How to use it](#how-to-use-it)
- [What is saved and where](#what-is-saved-and-where)
- [Privacy](#privacy)
- [Limitations](#limitations)
- [FAQ](#faq)
- [For developers](#for-developers)
- [Credits and third-party components](#credits-and-third-party-components)
- [License](#license)

## What is SalvaChats?

WhatsApp has no button to download all your photos and chats to your computer. SalvaChats does it for you:

- **iPhone:** it reads the backup you make on your PC with *Apple Devices* (or iTunes; on Linux the app makes it itself) and extracts everything from WhatsApp, **sorted by chat** and with the **real date** of each message in the file name.
- **Android:** connect the phone with a cable and it copies the WhatsApp folder to your PC, sorted by type, year and month.

You can also **read your iPhone chats** inside the app, just like on the phone, with photos, videos and voice notes that play without leaving the window.

## Screenshots

<p align="center">
  <img src="docs/img/en/01_principal.png" alt="Main screen: choose the iPhone backup and what to save" width="85%">
  <br><sub>Main screen: choose the backup, select what to save and click one button.</sub>
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/img/en/03_ver_conversaciones.png" alt="Chat viewer"><br><sub><b>View chats:</b> search, photos, and videos and voice notes that play inside the chat.</sub></td>
    <td width="50%"><img src="docs/img/en/02_varias_copias.png" alt="Several backups from different iPhones"><br><sub><b>Several backups:</b> it finds every backup on the PC and shows the model, iOS version and date.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/en/04_android.png" alt="Android mode"><br><sub><b>Android:</b> over USB, with a date range and without copying the same file twice.</sub></td>
    <td><img src="docs/img/en/05_terminado.png" alt="Copy finished"><br><sub><b>Done!</b> It tells you how much was saved and opens the folder for you.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/en/06_ayuda.png" alt="Built-in help"><br><sub><b>Built-in help</b> (F1 key) with the most common problems.</sub></td>
    <td><img src="docs/img/en/07_modelos.png" alt="iPhone card"><br><sub><b>iPhone card:</b> model, iOS version, capacity and serial number (hidden until you click “Show”).</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/en/08_modo_oscuro.png" alt="Dark mode"><br><sub><b>Dark mode</b>, one click away.</sub></td>
    <td><img src="docs/img/en/09_otro_idioma.png" alt="The app in Portuguese"><br><sub><b>Three languages:</b> English, Spanish and Portuguese.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/en/10_linux_copia.png" alt="Linux"><br><sub><b>Linux:</b> the iPhone backup is made from the app itself.</sub></td>
    <td><img src="docs/img/en/11_linux.png" alt="The same app on Linux"><br><sub><b>The same app on Linux:</b> same screens and options as on Windows.</sub></td>
  </tr>
</table>

## What it can do

| | iPhone | Android |
|---|:---:|:---:|
| Photos, videos, audio, documents and stickers | ✅ | ✅ |
| One folder per chat | ✅ | — |
| Message date in the file name | ✅ | ✅ (WhatsApp's original name) |
| Chats as text (`chat.txt`) | ✅ | — |
| View chats inside the app, with videos and voice notes | ✅ | — |
| Export a single chat | ✅ | — |
| Encrypted backups (with your password) | ✅ | not needed |
| WhatsApp Business | ✅ | ✅ |
| Date range and “Skip files already copied” | — | ✅ |
| Separate what you sent | — | ✅ |

It also:

- Is available in **English, Spanish and Portuguese**, with **light and dark mode**.
- Searches your messages and opens the chat at the one you choose.
- Stays light with very long chats: it only loads what you are looking at.
- Runs on **Windows and Linux**.
- On Windows, detects whether *Apple Devices* is missing and offers to install it from the Microsoft Store. On Linux, it makes the iPhone backup itself.
- Shows the iPhone's capacity when it is connected by cable.
- Saves to your real Desktop, even if you moved it to another drive.
- **Only reads.** It changes nothing on the phone or in the backup.

## How to use it

> 📘 There is also a full [**user manual (PDF)**](Manual_SalvaChats_EN.pdf) with screenshots. Also available in [Spanish](Manual_SalvaChats.pdf) and [Portuguese](Manual_SalvaChats_PT.pdf).

### Option A: the ready-made program (recommended)

**Windows**

1. Download `SalvaChats.exe` from [Releases](../../releases/latest).
2. Double-click it. There is nothing else to install.

> Windows may say “Windows protected your PC” because the program is not signed. Click **More info → Run anyway**.

**Linux**

1. Download `SalvaChats-x86_64.AppImage` from [Releases](../../releases/latest).
2. Allow it to run: right-click → **Properties** → allow executing as a program. Or in a terminal: `chmod +x SalvaChats-x86_64.AppImage`
3. Double-click it. There is nothing to install.

If you prefer a normal folder to an AppImage, download `SalvaChats-2.1.0-linux-x86_64.tar.gz` instead. Extract it and open `SalvaChats` inside the folder (or type `./SalvaChats` in a terminal). It is the same program.

> It needs a 64-bit PC (x86_64) with Ubuntu 22.04, Linux Mint 21 or a distribution from that time or later (glibc 2.35 or newer). If a component needed to connect the phone is missing, the app gives you the command to install it.

The app starts in your system language. You can change it at the top right.

### Option B: from the source code (with Python)

1. Download the project (green button **Code → Download ZIP**) and unzip it.
2. **On Windows**, double-click **`Iniciar.bat`** (“Start”). The first time, it downloads the components (about 140 MB). If you don't have Python, it installs it and you have to open the file again.
   **On Linux**, open a terminal in the folder and type `bash Iniciar.sh`.

### iPhone on Windows, step by step

1. Install **Apple Devices** from the Microsoft Store (or iTunes).
2. Connect the iPhone with a cable, unlock it and tap **Trust**.
3. In *General → Backups*, choose **“Back up all of the data on your iPhone to this computer”** and click **Back Up Now**.
   If you turn on *Encrypt local backup*, write down the password: SalvaChats will ask for it.
4. Open SalvaChats, choose the backup (the latest one is at the top), select what to save and click **Export selected data**.

### iPhone on Linux, step by step

1. Connect the iPhone with a cable and unlock it.
2. In SalvaChats, click **Back up the iPhone**, choose where to save the backup and click **Start**.
3. On the iPhone, tap **Trust** and enter the passcode when asked.
4. Wait without unplugging the cable. The first backup can take an hour or more; later ones only add what is new.
5. Select what to save and click **Export selected data**.

> The whole iPhone is backed up, not just WhatsApp, so you need enough disk space. If the iPhone already encrypted its backups, this one will be encrypted too, with the same password.

### Android, step by step

1. At the top right, choose **Android**.
2. Connect the phone by USB, unlock it and, in the USB notification, choose **File transfer**.
3. Select what to save (and a date range, if you like) and click **Export selected data**.

## What is saved and where

The type and month folders always have Spanish names, whatever language the app is in. That way, changing the language never splits your files across two sets of folders: `Fotos` = photos, `Videos` / `Vídeos` = videos, `Audios` = audio, `Documentos` = documents, `Enviados` = sent.

**iPhone** (on your Desktop, folder `WhatsApp_iPhone`):

```
WhatsApp_iPhone\
├── Mum\
│   ├── Fotos\     2026-12-19_085500_xxxx.jpg
│   ├── Videos\
│   ├── Audios\
│   └── chat.txt   (the chat as text)
├── Family\ ...
└── _base_de_datos\ChatStorage.sqlite   (full copy of the chat database)
```

**Android** (folder `WhatsApp_Android`):

```
WhatsApp_Android\
├── Fotos\2026\12 - Diciembre\IMG-20261215-WA0003.jpg
│                         └── Enviados\...   (if you select “Include what I sent”)
├── Vídeos\ ...  Audios\ ...  Documentos\ ...  Stickers\ ...
```

## Privacy

- Everything happens **on your PC**. SalvaChats has no servers, sends no data anywhere and needs no account.
- The password of an encrypted backup is only used to open it at that moment; it is not saved.
- The iPhone serial number stays hidden until you click “Show”.

## Limitations

- Only what the phone has **downloaded** is included. If an old photo looks blurry in WhatsApp (not downloaded), it will not be in the backup.
- On **Android**, files cannot be separated by chat and chats cannot be read: WhatsApp does not record which chat each file belongs to, and messages are encrypted on the phone.
- It runs on **Windows 10 and 11** and on 64-bit **Linux** (Ubuntu 22.04 or later and equivalents). There is no Mac version.
- On Linux, the Android phone is read through GVfs, which GNOME, Cinnamon, MATE and Xfce already include. On KDE you may have to install it, or copy the folder with the file manager and use “Choose folder…”.
- iCloud backups do not work: you need a **local** backup on the PC.

## FAQ

<details>
<summary><b>My iPhone backup does not show up</b></summary>

On Windows, check in Apple Devices that the backup finished. On Linux, click “Back up the iPhone”. If you saved it in another folder, use “Choose folder…” and pick the folder that contains `Manifest.db`.
</details>

<details>
<summary><b>It says “Wrong password”</b></summary>

It is the password you set when you turned on “Encrypt local backup” in Apple Devices or iTunes, not the iPhone passcode or your Apple ID password.
</details>

<details>
<summary><b>It does not detect my Android phone</b></summary>

Unlock the phone, pull down the notification bar and choose “File transfer” in the USB options. If the phone shows up as a drive (E:, F:…), use “Choose folder…”.
</details>

<details>
<summary><b>On Linux, the AppImage does not open</b></summary>

Check that it is allowed to run (`chmod +x`). If it still does not open, run it in a terminal to see why. If the message mentions FUSE, open it with `./SalvaChats-x86_64.AppImage --appimage-extract-and-run`, or download the `.tar.gz` version, which does not need FUSE.
</details>

<details>
<summary><b>Is it safe? Can it delete anything?</b></summary>

It is safe and deletes nothing. SalvaChats only reads the backup and the phone's folder; it never writes to them. The code is here for anyone to review.
</details>

## For developers

Built with **Python 3 + PySide6 (Qt)**. The entry point is [`salvachats.py`](salvachats.py). The code and its comments are in Spanish.

```bat
:: Install the dependencies (this is what Iniciar.bat does)
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

:: Open the window
.venv\Scripts\python salvachats.py

:: Command line
.venv\Scripts\python salvachats.py --listar
.venv\Scripts\python salvachats.py --backup "BACKUP_FOLDER" --out "OUTPUT_FOLDER" [--password PASSWORD] [--incluir Fotos,Videos,Audios,Documentos,Stickers] [--sin-chats] [--plano]
```

On Linux it is the same with `python3 -m venv .venv` and `.venv/bin/python`, or simply `bash Iniciar.sh`, which also accepts the command-line options. The iPhone backup needs the `usbmuxd` and `libimobiledevice-utils` packages (the AppImage and the `.tar.gz` only need `usbmuxd`).

**Build the `.exe`:** double-click [`Crear_EXE.bat`](Crear_EXE.bat) after opening `Iniciar.bat` once. It uses PyInstaller and leaves the program in `dist\SalvaChats.exe`.

**Build the Linux files:** `bash Crear_AppImage.sh` on Ubuntu 22.04. The packages it needs are listed at the top of the file. It compiles libimobiledevice and leaves the AppImage and the `.tar.gz` in `dist/`.

**Windows and Linux share the same code.** What changes on Linux is in `linux.py` and `copia.py`, and is used automatically depending on the system.

**Translate:** the Spanish texts are the keys in `idiomas/en.json` and `idiomas/pt.json`. After changing a text, run `comprobar_idiomas.py`.

**Structure:**

```
salvachats.py          startup, main window and command line
motor.py               reading backups, exporting and Android (no interface)
nucleo.py              app state and background tasks
base.py                light and dark theme, icons and shared widgets
pantallas.py           export, progress and help
visor.py               chat viewer
linux.py               Linux: iPhone backup, Android by cable and components
copia.py               Linux: “Back up the iPhone” window
diagnostico.py         diagnostics window (Ctrl+Shift+W)
textos_ayuda.py        help texts
idioma.py, idiomas/    translations (English and Portuguese)
comprobar_idiomas.py   warns if a translation is missing
Iniciar.bat            easy start (prepares .venv with the dependencies)
Crear_EXE.bat          builds the .exe with PyInstaller
Iniciar.sh             easy start on Linux
Crear_AppImage.sh      builds the Linux AppImage and .tar.gz
compilar_libimobiledevice.sh   compiles libimobiledevice for the AppImage
requirements.txt       Python dependencies
icono.ico / icono.png  app icon
logo_salvachats.svg    vector logo
Imagenes/ios/          our own icons with the iOS version number
libimobiledevice/      ideviceinfo.exe and its DLLs (iPhone capacity, Windows only)
licenses/              third-party license texts
Manual_SalvaChats*.pdf user manual (_EN English, _PT Portuguese, no suffix Spanish)
READ_ME.txt            short instructions (LEEME.txt in Spanish, LEIA-ME.txt in Portuguese)
CHANGELOG.md           changes in each version
docs/img/              images for these READMEs, by language
```

## Credits and third-party components

SalvaChats relies on these free projects. Thanks to their authors!

| Component | Used for | License |
|---|---|---|
| [Python](https://www.python.org/) | language | PSF |
| [Qt](https://www.qt.io/) and [PySide6](https://doc.qt.io/qtforpython-6/) | interface, sound and video | LGPL-3.0 |
| [iphone_backup_decrypt](https://github.com/jsharkey13/iphone_backup_decrypt) | opening encrypted backups | MIT |
| [PyCryptodome](https://www.pycryptodome.org/) | encryption (dependency of the above) | BSD / public domain |
| [FFmpeg](https://ffmpeg.org/) (libraries included in Qt) | reading audio and video | LGPL-2.1 or later |
| [pywin32](https://github.com/mhammond/pywin32) | access to Windows and Android (MTP) | PSF |
| [libimobiledevice](https://libimobiledevice.org/) via [imobiledevice-net](https://github.com/libimobiledevice-win32/imobiledevice-net) | reading the iPhone's capacity and, on Linux, making the backup | LGPL-2.1 |
| [OpenSSL 1.1](https://www.openssl.org/) (libimobiledevice DLLs) | secure connection to the iPhone | OpenSSL / SSLeay |
| [OpenSSL 3](https://www.openssl.org/) (Linux) | secure connection to the iPhone | Apache-2.0 |
| [PyInstaller](https://pyinstaller.org/) | building the Windows and Linux programs | GPL-2.0 with exception |
| [AppImage](https://appimage.org/) | format of the Linux program | MIT |
| [Inter](https://rsms.me/inter/) font (screenshots, iOS icons and manual) | — | OFL-1.1 |

Details and obligations of each license are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

The SalvaChats code is released under the **MIT** license (see [LICENSE](LICENSE)): you may use, copy and modify it freely, giving credit to the author.
Third-party components keep their own licenses.
