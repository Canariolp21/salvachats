**English** · [Español](CHANGELOG.es.md) · [Português](CHANGELOG.pt.md)

# Changelog

What changes in each version of SalvaChats. The newest one is at the top.

## [2.0.0] - 2026-12-24

New interface, built from scratch with PySide6 (Qt).

### Added

- **Three languages:** English, Spanish and Portuguese. The first time, the app follows the Windows language; you can change it at the top right without restarting.
- **Dark mode**, with a button to switch. The Windows title bar follows it and the app remembers your choice.
- **Videos inside the chat:** they play in the conversation itself, without opening another program.
- **Full-size photos** when you click them.
- **Voice notes** with the real sound waveform and 1×, 1.5× and 2× speed.
- **Animation while chats open:** the logo moves while the backup is being read.
- **Right-click on messages:** copy the text or open the file with Windows. You can also select part of the text with the mouse.
- **Show the password** of an encrypted backup while you type it.
- New help topic about the language and dark mode.

### Changed

- New design on every screen: export, view chats, progress, help and diagnostics.
- Search shows results as you type, without pressing Enter, and choosing one opens the chat at that message.
- Earlier messages load by themselves as you scroll up.
- The diagnostics window (Ctrl+Shift+W) and the log viewer are now a single window.
- Long chats load in parts. Only what is close to what you are viewing stays in memory, photos and videos included.
- The code is split into several files. The program starts with `salvachats.py` instead of `whatsapp_iphone.py`.
- `Iniciar.bat` installs the components in its own folder (`.venv`), without touching the rest of Python. `Crear_EXE.bat` uses that same folder.
- README, PDF user manual, changelog and license notices in English, Spanish and Portuguese, with screenshots in each language.

### Removed

- Tkinter, Pillow, imageio-ffmpeg and the GPL-licensed FFmpeg program are no longer needed. Qt plays the audio and video.

### Unchanged

- Exported folders and files have the same names as in 1.0.0, in all three languages.
- The command-line options are the same.

## [1.0.0] - 2026-12-22

First published version.

- iPhone: saves photos, videos, audio, documents, stickers and chats as text from a local backup, encrypted or not, sorted by chat and date.
- iPhone: chat viewer with search, thumbnails and voice notes, and an option to export a single chat.
- Android: copies WhatsApp media over a USB cable, sorted by type, year and month, with a date range and without repeating what was already copied.
- Built-in help (F1).
