SalvaChats - WhatsApp backup from iPhone and Android to your PC
===============================================================

What it does
------------
It extracts everything from WhatsApp out of an iPhone backup (made on this PC)
and saves it in regular folders on your Desktop (the real one, even if it is on another drive):

  WhatsApp_iPhone\
     Mum\
        Fotos\    2025-12-21_085500_xxxx.jpg   (photos, with the message date)
        Videos\
        chat.txt  (the chat as text)
     Family\ ...
     _base_de_datos\ChatStorage.sqlite   (full copy of the chat database)

Type and month folders always have Spanish names, whatever the app language.
It changes nothing on the iPhone or in the backup: it only reads.

Step 1 - Make the iPhone backup (once, or whenever you want to update)
----------------------------------------------------------------------
1. Install "Apple Devices" from the Microsoft Store, or iTunes.
   (If you don't have it, the app offers to install it when it starts.)
2. Connect the iPhone with a cable, unlock it and tap "Trust".
3. In "General" > "Backups" choose
   "Back up all of the data on your iPhone to this computer".
   If you turn on "Encrypt local backup", write down the password: the app will ask for it.
4. Click "Back Up Now" and wait for it to finish.

Step 2 - Extract the WhatsApp photos and videos
-----------------------------------------------
1. Double-click Iniciar.bat ("Start")
   (the first time it downloads the components, about 140 MB, and takes a few minutes;
   if you don't have Python it installs it, and then you have to open it again).
2. Choose the backup in the list (the latest one is at the top).
3. If it says "Encrypted", enter the password.
4. Select what you want to save (Photos and Videos by default) and click
   "Export selected data".

View the chats
--------------
In "View chats" you can read the chats, search messages, listen to voice notes and see
the photos and videos without leaving the app.

Language and dark mode
----------------------
At the top right: English, Spanish or Portuguese, and the moon button.

On Linux
--------
The screens and options are the same. This is what changes:
1. Open SalvaChats-x86_64.AppImage (first allow it to run). If you downloaded the .tar.gz,
   extract it and open SalvaChats inside the folder. From the source code, type in a
   terminal:  bash Iniciar.sh
2. The app makes the iPhone backup itself: connect the iPhone, click "Back up the iPhone",
   choose where to save it and click "Start". On the iPhone, tap "Trust" and enter the passcode.
   No Apple program is needed.
3. If a component needed to connect the phone is missing, the app gives you the command to install it.
It runs on Ubuntu 22.04, Linux Mint 21 and distributions from that time or later (64-bit).

Notes
-----
- Only what the iPhone has downloaded is included. If some old photos look blurry
  in WhatsApp (not downloaded), they will not be in the backup.
- WhatsApp Business is included too, if you have it.
- Crear_EXE.bat (optional; open Iniciar.bat once first) builds a SalvaChats.exe (in the dist folder) that works without Python.

Android phones
--------------
At the top right choose "Android".
1. Connect the phone with a USB cable, unlock it and, in the USB notification,
   choose "File transfer". The app detects it by itself (no backup needed).
2. Select what to save, a date range if you like, and click "Export selected data".
Files are saved like this, with WhatsApp's original name and date:
  WhatsApp_Android\
     Fotos\2026\12 - Diciembre\IMG-20261215-WA0003.jpg
     Fotos\2026\12 - Diciembre\Enviados\...   (sent; only if you select "Include what I sent")
     Vídeos\ ...   Audios\ ...   Documentos\ ...   Stickers\ ...
- With "Skip files already copied", next time only what is new is copied.
- On Android, files cannot be separated by chat and chats cannot be viewed.
- If your phone shows up as a drive (E:, F:...), use "Choose folder...".
