# -*- coding: utf-8 -*-
"""
SalvaChats - Backup de WhatsApp de iPhone y Android a tu PC
===========================================================

Lee una copia de seguridad local del iPhone (hecha con la app "Dispositivos
Apple" o iTunes en Windows) y guarda en una carpeta normal:

  * las fotos, vídeos, audios y documentos de WhatsApp, ordenados por chat
  * cada conversación exportada a un archivo de texto
  * una copia de la base de datos de WhatsApp (ChatStorage.sqlite)

Funciona con copias sin cifrar y con copias cifradas (pide la contraseña).
Para las cifradas necesita el paquete "iphone_backup_decrypt"
(Iniciar.bat lo instala solo).

Uso con ventana:   python whatsapp_iphone.py
Uso por consola:   python whatsapp_iphone.py --backup CARPETA --out CARPETA [--password CLAVE]
"""

import argparse
import datetime as dt
import os
import plistlib
import queue
import re
import shutil
import sys
import sqlite3
import tempfile
import time
import threading
import traceback

APP_NAME = "SalvaChats"
# True cuando se ejecuta el .exe (PyInstaller): todo viene incluido y no hay nada que instalar
FROZEN = bool(getattr(sys, "frozen", False))
APPLE_EPOCH = 978307200  # 2001-01-01 en segundos Unix

WA_DOMAIN_LIKE = "%net.whatsapp.%"
WA_SHARED_DOMAINS = (
    "AppDomainGroup-group.net.whatsapp.WhatsApp.shared",      # WhatsApp
    "AppDomainGroup-group.net.whatsapp.WhatsAppSMB.shared",   # WhatsApp Business
)

CATEGORIES = {
    "Fotos": {".jpg", ".jpeg", ".png", ".heic", ".heif", ".gif", ".bmp", ".tif", ".tiff"},
    "Videos": {".mp4", ".mov", ".m4v", ".3gp", ".avi", ".mkv", ".webm"},
    "Audios": {".opus", ".m4a", ".aac", ".mp3", ".ogg", ".wav", ".amr", ".caf"},
    "Stickers": {".webp", ".was"},
}
SKIP_EXT = {".thumb", ".tmp"}


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------

def default_backup_roots():
    roots = []
    home = os.path.expanduser("~")
    appdata = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    for p in (
        os.path.join(home, "Apple", "MobileSync", "Backup"),               # Dispositivos Apple / iTunes Store
        os.path.join(appdata, "Apple Computer", "MobileSync", "Backup"),   # iTunes clásico
        os.path.join(home, "Library", "Application Support", "MobileSync", "Backup"),  # macOS
    ):
        if os.path.isdir(p):
            roots.append(p)
    return roots


def windows_desktop():
    """Escritorio real de Windows (puede estar movido a otra unidad)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            val, _ = winreg.QueryValueEx(k, "Desktop")
        path = os.path.expandvars(val)
        return path if os.path.isdir(path) else None
    except Exception:
        return None


def default_output_dir():
    desk = windows_desktop()
    if desk:
        return os.path.join(desk, "WhatsApp_iPhone")
    home = os.path.expanduser("~")
    for d in ("Desktop", "Escritorio", os.path.join("OneDrive", "Desktop"), os.path.join("OneDrive", "Escritorio")):
        p = os.path.join(home, d)
        if os.path.isdir(p):
            return os.path.join(p, "WhatsApp_iPhone")
    return os.path.join(home, "WhatsApp_iPhone")


def _read_plist(path):
    try:
        with open(path, "rb") as f:
            return plistlib.load(f)
    except Exception:
        return {}


IPHONE_MODELS = {
    "iPhone8,1": "iPhone 6s", "iPhone8,2": "iPhone 6s Plus", "iPhone8,4": "iPhone SE",
    "iPhone9,1": "iPhone 7", "iPhone9,3": "iPhone 7", "iPhone9,2": "iPhone 7 Plus", "iPhone9,4": "iPhone 7 Plus",
    "iPhone10,1": "iPhone 8", "iPhone10,4": "iPhone 8", "iPhone10,2": "iPhone 8 Plus", "iPhone10,5": "iPhone 8 Plus",
    "iPhone10,3": "iPhone X", "iPhone10,6": "iPhone X",
    "iPhone11,2": "iPhone XS", "iPhone11,4": "iPhone XS Max", "iPhone11,6": "iPhone XS Max", "iPhone11,8": "iPhone XR",
    "iPhone12,1": "iPhone 11", "iPhone12,3": "iPhone 11 Pro", "iPhone12,5": "iPhone 11 Pro Max",
    "iPhone12,8": "iPhone SE (2.ª gen.)",
    "iPhone13,1": "iPhone 12 mini", "iPhone13,2": "iPhone 12", "iPhone13,3": "iPhone 12 Pro",
    "iPhone13,4": "iPhone 12 Pro Max",
    "iPhone14,4": "iPhone 13 mini", "iPhone14,5": "iPhone 13", "iPhone14,2": "iPhone 13 Pro",
    "iPhone14,3": "iPhone 13 Pro Max", "iPhone14,6": "iPhone SE (3.ª gen.)",
    "iPhone14,7": "iPhone 14", "iPhone14,8": "iPhone 14 Plus", "iPhone15,2": "iPhone 14 Pro",
    "iPhone15,3": "iPhone 14 Pro Max",
    "iPhone15,4": "iPhone 15", "iPhone15,5": "iPhone 15 Plus", "iPhone16,1": "iPhone 15 Pro",
    "iPhone16,2": "iPhone 15 Pro Max",
    "iPhone17,3": "iPhone 16", "iPhone17,4": "iPhone 16 Plus", "iPhone17,1": "iPhone 16 Pro",
    "iPhone17,2": "iPhone 16 Pro Max", "iPhone17,5": "iPhone 16e",
    "iPhone18,3": "iPhone 17", "iPhone18,4": "iPhone Air", "iPhone18,1": "iPhone 17 Pro",
    "iPhone18,2": "iPhone 17 Pro Max",
}


def model_name(product_type):
    if not product_type:
        return "iPhone"
    return IPHONE_MODELS.get(product_type, product_type)


def connected_capacity(udid):
    """Capacidad en GB del iPhone si está conectado por cable y hay 'ideviceinfo'
    (libimobiledevice) disponible. Si no, None."""
    exe = shutil.which("ideviceinfo")
    if not exe:
        try:
            here = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
        except NameError:
            here = os.getcwd()
        for cand in (os.path.join(here, "libimobiledevice", "ideviceinfo.exe"),
                     os.path.join(here, "ideviceinfo.exe")):
            if os.path.isfile(cand):
                exe = cand
                break
    if not exe or not udid:
        return None
    try:
        r = _run_hidden([exe, "-u", udid, "-q", "com.apple.disk_usage", "-k", "TotalDiskCapacity"], timeout=10)
        total = int(r.stdout.strip())
    except Exception:
        return None
    # redondear a la capacidad comercial (64, 128, 256...)
    gb = total / 1e9
    for size in (16, 32, 64, 128, 256, 512, 1024, 2048):
        if gb <= size * 1.02:
            return "1 TB" if size == 1024 else ("2 TB" if size == 2048 else f"{size} GB")
    return f"{round(gb)} GB"


def phone_style(model):
    """Forma del dibujo según la familia del modelo: (frontal, tamaño, color del marco)."""
    m = model or ""
    nums = re.findall(r"\d+", m)
    gen = int(nums[0]) if nums else 99
    if "SE" in m or m.startswith(("iPhone 6", "iPhone 7", "iPhone 8")):
        front = "home"
    elif m in ("iPhone X", "iPhone XS", "iPhone XS Max", "iPhone XR", "iPhone 16e") or \
            (gen in (11, 12, 13)) or m in ("iPhone 14", "iPhone 14 Plus"):
        front = "notch"
    else:
        front = "island"
    if m == "iPhone SE":
        size = "small"
    elif "Plus" in m or "Max" in m or "Air" in m:
        size = "big"
    elif "mini" in m:
        size = "mini"
    else:
        size = "std"
    if front == "home":
        frame = "#C5C8CC"
    elif "Pro" in m and gen >= 15:
        frame = "#8E8A85"   # titanio
    elif "Pro" in m or m in ("iPhone X", "iPhone XS", "iPhone XS Max"):
        frame = "#A7A9AC"   # acero
    else:
        frame = "#5E6266"
    return front, size, frame


# Fondos originales (no son los de Apple), uno por versión de iOS
IOS_WALLPAPERS = {
    12: ("#1D3B70", "#3E8EDE", "#7FC8F8"),
    13: ("#0F2027", "#2C5364", "#47B5A6"),
    14: ("#14213D", "#3A6EA5", "#9AD1D4"),
    15: ("#1B1446", "#4B3FA8", "#8E7CF0"),
    16: ("#3A0F1E", "#C2410C", "#FDBA74"),
    17: ("#2A0A3D", "#B83280", "#F6AD55"),
    18: ("#05070F", "#3B2A8C", "#22D3EE"),
    26: ("#9CC9EC", "#E4F1FB", "#5FA8DD"),
}


def ios_wallpaper(ios):
    try:
        major = int(str(ios).split(".")[0])
    except (ValueError, TypeError):
        major = 18
    if major >= 26:
        return IOS_WALLPAPERS[26]
    if major <= 12:
        return IOS_WALLPAPERS[12]
    return IOS_WALLPAPERS.get(major, IOS_WALLPAPERS[18])


def wallpaper_rows(w, h, ios, radius=0, bezel="#0E1011"):
    """Filas de píxeles '#rrggbb' para un tk.PhotoImage, con esquinas redondeadas."""
    import math

    def hx(c):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    c1, c2, c3 = (hx(c) for c in ios_wallpaper(ios))
    try:
        major = int(str(ios).split(".")[0])
    except (ValueError, TypeError):
        major = 18
    phase = major * 0.9
    rows = []
    for y in range(h):
        t = y / max(h - 1, 1)
        row = []
        for x in range(w):
            u = x / max(w - 1, 1)
            if radius:
                cx = radius if x < radius else (w - 1 - radius if x > w - 1 - radius else x)
                cy = radius if y < radius else (h - 1 - radius if y > h - 1 - radius else y)
                if (x - cx) ** 2 + (y - cy) ** 2 > radius ** 2:
                    row.append(bezel)
                    continue
            base = [c1[i] + (c2[i] - c1[i]) * t for i in range(3)]
            s = math.sin(u * 3.2 + t * 5.5 + phase)
            k = max(0.0, (s - 0.35) / 0.65) ** 1.5 * 0.85
            s2 = math.sin(u * 2.1 - t * 4.0 + phase * 1.7)
            k2 = max(0.0, (s2 - 0.6) / 0.4) * 0.45
            col = [base[i] + (c3[i] - base[i]) * k for i in range(3)]
            col = [col[i] + (255 - col[i]) * k2 * 0.5 for i in range(3)]
            row.append("#%02x%02x%02x" % tuple(int(max(0, min(255, v))) for v in col))
        rows.append("{" + " ".join(row) + "}")
    return " ".join(rows)


IOS_LOGO_VERSIONS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 26, 27)


def app_dir():
    try:
        return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


class Splash:
    """Pantalla de carga con barra de progreso real: avanza a medida que se monta cada parte
    de la app. En el .exe, PyInstaller enseña antes la misma imagen (sin barra) mientras se
    descomprime; en cuanto Python arranca, esta ventana la sustituye."""

    def __init__(self, root):
        import tkinter as tk
        self.top = None
        self.frac = 0.0
        try:
            scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
            here = app_dir()
            img = None
            hi = os.path.join(here, "splash@2x.png")
            if scale > 1.05 and os.path.isfile(hi):
                try:
                    from PIL import Image, ImageTk
                    with Image.open(hi) as im:
                        im = im.convert("RGB").resize((int(560 * scale), int(320 * scale)), Image.LANCZOS)
                        img = ImageTk.PhotoImage(im, master=root)
                except Exception:
                    img = None
            if img is None:
                path = os.path.join(here, "splash.png")
                if not os.path.isfile(path):
                    raise FileNotFoundError(path)
                img = tk.PhotoImage(file=path, master=root)
                scale = 1.0
            self.s = scale
            w, h = img.width(), img.height()
            top = tk.Toplevel(root)
            top.overrideredirect(True)
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            top.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")
            cv = tk.Canvas(top, width=w, height=h, highlightthickness=0, bd=0)
            cv.pack()
            cv.create_image(0, 0, image=img, anchor="nw")
            self.bx0, self.bx1, self.by = w / 2 - 110 * scale, w / 2 + 110 * scale, 264 * scale
            bh = 4 * scale
            cv.create_rectangle(self.bx0, self.by, self.bx1, self.by + bh, fill="#D8E9EA", width=0)
            self.bar = cv.create_rectangle(self.bx0, self.by, self.bx0, self.by + bh, fill="#0E7C8A", width=0)
            self.txt = cv.create_text(w / 2, self.by + 20 * scale, text="Iniciando…", fill="#7A857F",
                                      font=("Segoe UI", 9))
            self.cv, self.img, self.top = cv, img, top
            top.attributes("-topmost", True)
            top.update()
        except Exception:
            self.top = None
        try:   # quitar la imagen de PyInstaller ahora que ya se ve la nuestra
            import pyi_splash
            pyi_splash.close()
        except Exception:
            pass

    def step(self, frac, text=None):
        if self.top is None:
            return
        try:
            self.frac = max(self.frac, min(1.0, frac))
            self.cv.coords(self.bar, self.bx0, self.by, self.bx0 + (self.bx1 - self.bx0) * self.frac,
                           self.by + 4 * self.s)
            if text:
                self.cv.itemconfigure(self.txt, text=text)
            self.top.update()
        except Exception:
            pass

    def close(self):
        if self.top is not None:
            try:
                self.top.destroy()
            except Exception:
                pass
            self.top = None


def log_path():
    """log\\app.log junto a la app: junto al .exe si es el .exe, junto al .py si no.
    Si esa carpeta no se puede escribir, en la carpeta temporal de Windows."""
    if FROZEN:
        base = os.path.dirname(os.path.abspath(sys.executable))
    else:
        try:
            base = os.path.dirname(os.path.abspath(__file__))
        except NameError:
            base = os.getcwd()
    for folder in (os.path.join(base, "log"), tempfile.gettempdir()):
        try:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "app.log")
            with open(path, "a", encoding="utf-8"):
                pass
            return path
        except OSError:
            continue
    return None


# ---------------------------------------------------------------------------
# Registro (log\app.log). Siempre: arranque y errores. Con «log completo» (Ctrl+Shift+W): todo.
# Nunca se apuntan contraseñas, números de serie ni el texto de los mensajes.
# ---------------------------------------------------------------------------
import logging
import logging.handlers

LOG_MAX_BYTES = 10 * 1024 * 1024
_LOGSTATE = {"ready": False, "full": False, "handler": None, "since": None, "path": None}
LOG_LINE = re.compile(r"^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d\.\d{3})\s+(INFO|AVISO|ERROR)\s+\[([^\]]*)\]\s?(.*)$")


class _LogFormatter(logging.Formatter):
    def format(self, record):
        area = record.name[3:] if record.name.startswith("wa.") else "app"
        t = dt.datetime.fromtimestamp(record.created)
        msg = record.getMessage()
        if record.exc_info:
            msg += "\n" + "".join(traceback.format_exception(*record.exc_info)).rstrip()
        lvl = {"WARNING": "AVISO", "CRITICAL": "ERROR"}.get(record.levelname, record.levelname)
        return f"{t:%Y-%m-%d %H:%M:%S}.{int(record.msecs):03d}  {lvl:<5} [{area}] {msg}"


def L(area):
    """Registro de una zona de la app: L("visor").info("...")."""
    return logging.getLogger("wa." + area)


def _settings_path():
    p = _LOGSTATE.get("path") or log_path()
    return os.path.join(os.path.dirname(p), "ajustes.json") if p else None


def _load_settings():
    import json
    p = _settings_path()
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError, TypeError):
        return {}


def _save_settings(data):
    import json
    p = _settings_path()
    if not p:
        return
    try:
        cur = _load_settings()
        cur.update(data)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(cur, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass


def setup_logging():
    if _LOGSTATE["ready"]:
        return
    _LOGSTATE["ready"] = True
    path = log_path()
    _LOGSTATE["path"] = path
    lg = logging.getLogger("wa")
    lg.propagate = False
    if not path:
        lg.addHandler(logging.NullHandler())
        return
    try:
        h = logging.handlers.RotatingFileHandler(path, maxBytes=LOG_MAX_BYTES, backupCount=1, encoding="utf-8")
        h.namer = lambda name: os.path.join(os.path.dirname(name), "app.1.log")
        h.setFormatter(_LogFormatter())
        lg.addHandler(h)
        _LOGSTATE["handler"] = h
    except OSError:
        lg.addHandler(logging.NullHandler())
    s = _load_settings()
    set_full_log(bool(s.get("log_completo")), save=False)
    _LOGSTATE["since"] = s.get("log_desde")

    def hook(exc, val, tb):
        L("error").error("Error no controlado", exc_info=(exc, val, tb))
    sys.excepthook = hook

    def thook(args):
        if args.exc_type is not SystemExit:
            L("error").error(f"Error no controlado en el hilo {getattr(args.thread, 'name', '?')}",
                             exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
    threading.excepthook = thook


def full_log():
    return _LOGSTATE["full"]


def set_full_log(on, save=True):
    _LOGSTATE["full"] = bool(on)
    logging.getLogger("wa").setLevel(logging.INFO if on else logging.WARNING)
    if save:
        since = dt.datetime.now().strftime("%d/%m/%Y %H:%M") if on else None
        _LOGSTATE["since"] = since
        _save_settings({"log_completo": bool(on), "log_desde": since})
        log_always("diagnostico", "Log completo " + ("ACTIVADO" if on else "desactivado"))


def log_always(area, msg):
    """Se apunta aunque el log completo esté desactivado (arranque, cambios del propio log)."""
    lg = L(area)
    rec = lg.makeRecord(lg.name, logging.INFO, __file__ if "__file__" in globals() else "", 0, msg, (), None)
    lg.handle(rec)


def app_log(txt):
    """Compatibilidad: apunta siempre una línea."""
    log_always("app", txt.rstrip())


def clear_log():
    h = _LOGSTATE.get("handler")
    if not h:
        return
    h.acquire()
    try:
        if h.stream:
            h.stream.seek(0)
            h.stream.truncate()
            h.stream.flush()
    finally:
        h.release()
    log_always("diagnostico", "Log vaciado")


def process_ram_mb():
    """RAM que usa la app (MB), o None si no se puede saber."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            c = PMC()
            c.cb = ctypes.sizeof(PMC)
            k = ctypes.windll.kernel32
            psapi = ctypes.windll.psapi
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            if psapi.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb):
                return c.WorkingSetSize / 1048576
            return None
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except Exception:
        return None
    return None


def ios_logo_path(ios, size):
    """Logo de la versión de iOS (Imagenes/ios/ios_<v>_<size>.png); la versión más cercana por debajo."""
    try:
        major = int(str(ios).split(".")[0])
    except (ValueError, TypeError):
        return None
    cands = [v for v in IOS_LOGO_VERSIONS if v <= major]
    if not cands:
        return None
    p = os.path.join(app_dir(), "Imagenes", "ios", f"ios_{cands[-1]}_{size}.png")
    return p if os.path.isfile(p) else None


class BackupInfo:
    def __init__(self, path):
        self.path = path
        info = _read_plist(os.path.join(path, "Info.plist"))
        manifest = _read_plist(os.path.join(path, "Manifest.plist"))
        self.device = info.get("Device Name") or info.get("Display Name") or os.path.basename(path)
        lock = manifest.get("Lockdown", {}) if isinstance(manifest.get("Lockdown"), dict) else {}
        self.product = info.get("Product Type") or lock.get("ProductType", "")
        self.model = model_name(self.product)
        self.ios = info.get("Product Version") or lock.get("ProductVersion", "")
        self.serial = info.get("Serial Number") or lock.get("SerialNumber", "")
        self.udid = info.get("Unique Identifier") or info.get("Target Identifier") or lock.get("UniqueDeviceID", "")
        self.capacity = None  # se rellena solo si el iPhone está conectado
        date = info.get("Last Backup Date")
        if not isinstance(date, dt.datetime):
            try:
                date = dt.datetime.fromtimestamp(os.path.getmtime(os.path.join(path, "Manifest.db")))
            except OSError:
                date = None
        self.date = date
        self.encrypted = bool(manifest.get("IsEncrypted", False))

    @property
    def date_str(self):
        return self.date.strftime("%d/%m/%Y %H:%M") if self.date else "?"


def find_backups(extra_roots=()):
    found = []
    lg = L("copias")
    t0 = time.time()
    for root in list(default_backup_roots()) + list(extra_roots):
        lg.info(f"Buscando en {root} ({'existe' if os.path.isdir(root) else 'no existe'})")
        candidates = [root] + [os.path.join(root, d) for d in sorted(os.listdir(root))] if os.path.isdir(root) else []
        for c in candidates:
            if os.path.isfile(os.path.join(c, "Manifest.db")) and os.path.isfile(os.path.join(c, "Manifest.plist")):
                if all(b.path != c for b in found):
                    found.append(BackupInfo(c))
                    b = found[-1]
                    lg.info(f"Copia encontrada: {os.path.basename(c)[:8]}… · {b.device} · iOS {b.ios} · "
                            f"{b.date_str} · {'cifrada' if b.encrypted else 'sin cifrar'}")
    found.sort(key=lambda b: b.date or dt.datetime.min, reverse=True)
    lg.info(f"{len(found)} copias encontradas en {time.time() - t0:.2f} s")
    return found


_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(name, maxlen=60):
    name = _BAD_CHARS.sub("_", str(name or "")).strip().strip(".")
    name = re.sub(r"\s+", " ", name)
    return (name[:maxlen].rstrip() or "Sin nombre")


def apple_ts(value):
    try:
        if value is None:
            return None
        return dt.datetime.fromtimestamp(float(value) + APPLE_EPOCH)
    except (ValueError, OverflowError, OSError):
        return None


def media_key(path):
    """Clave común para casar rutas del Manifest y de ChatStorage: desde 'Media/'."""
    if not path:
        return None
    path = path.replace("\\", "/")
    i = path.find("Media/")
    return path[i:] if i >= 0 else path.lstrip("/")


def category_for(ext):
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return "Documentos"


def unique_path(path):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 2
    while os.path.exists(f"{base}_{i}{ext}"):
        i += 1
    return f"{base}_{i}{ext}"


# --------------------------------------------------------------------------
# Fuentes de datos (copia sin cifrar / cifrada)
# --------------------------------------------------------------------------

class PlainSource:
    def __init__(self, backup_dir):
        self.backup_dir = backup_dir
        self.conn = sqlite3.connect(f"file:{os.path.join(backup_dir, 'Manifest.db')}?mode=ro", uri=True)

    def list_files(self):
        cur = self.conn.execute(
            "SELECT fileID, domain, relativePath FROM Files WHERE domain LIKE ? AND flags=1",
            (WA_DOMAIN_LIKE,))
        return [(r[1], r[2]) for r in cur]

    def _blob(self, file_id):
        p = os.path.join(self.backup_dir, file_id[:2], file_id)
        if not os.path.isfile(p):
            p = os.path.join(self.backup_dir, file_id)  # copias muy antiguas
        return p

    def extract_many(self, wanted, progress=None):
        """wanted: dict {(domain, relativePath): destino}. Devuelve nº copiados."""
        cur = self.conn.execute(
            "SELECT fileID, domain, relativePath FROM Files WHERE domain LIKE ? AND flags=1",
            (WA_DOMAIN_LIKE,))
        rows = [r for r in cur if (r[1], r[2]) in wanted]
        lg = L("extraer")
        lg.info(f"Extraer {len(rows)} de {len(wanted)} pedidos (copia sin cifrar)")
        n = 0
        for i, (fid, domain, rel) in enumerate(rows):
            src = self._blob(fid)
            dst = wanted[(domain, rel)]
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
                n += 1
                lg.info(f"copiado {os.path.basename(rel)} → {dst}")
            else:
                lg.warning(f"falta en la copia: {os.path.basename(rel)} ({fid[:8]}…)")
            if progress:
                progress(i + 1, len(rows))
        return n

    def extract_one(self, domain, rel, dst):
        row = self.conn.execute("SELECT fileID FROM Files WHERE domain = ? AND relativePath = ?",
                                (domain, rel)).fetchone()
        if not row:
            raise FileNotFoundError(rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(self._blob(row[0]), dst)
        return dst

    def close(self):
        self.conn.close()


class EncryptedSource:
    def __init__(self, backup_dir, password):
        try:
            from iphone_backup_decrypt import EncryptedBackup
        except ImportError:
            raise RuntimeError(
                "La copia está cifrada y falta el componente 'iphone_backup_decrypt'.\n" +
                ("Vuelve a generar el .exe con Crear_EXE.bat." if FROZEN else
                 "Ábrelo con Iniciar.bat (lo instala solo) o ejecuta:\n"
                 "    py -m pip install iphone_backup_decrypt"))
        if not password:
            raise RuntimeError("La copia está cifrada: escribe la contraseña de la copia de seguridad.")
        self.eb = EncryptedBackup(backup_directory=backup_dir, passphrase=password)
        try:
            self.eb.test_decryption()
        except Exception:
            raise RuntimeError("No se pudo descifrar la copia. ¿La contraseña es correcta?")
        self._tmpdir = tempfile.mkdtemp(prefix="wa_manifest_")
        mpath = os.path.join(self._tmpdir, "Manifest.db")
        self.eb.save_manifest_file(mpath)
        self.conn = sqlite3.connect(mpath)

    def list_files(self):
        cur = self.conn.execute(
            "SELECT domain, relativePath FROM Files WHERE domain LIKE ? AND flags=1", (WA_DOMAIN_LIKE,))
        return [(r[0], r[1]) for r in cur]

    def extract_many(self, wanted, progress=None):
        total = len(wanted)
        done = [0]

        def cb(*, domain, relative_path, **kwargs):
            dst = wanted.get((domain, relative_path))
            if dst is None:
                return False
            done[0] += 1
            if progress:
                progress(done[0], total)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            L("extraer").info(f"descifrado {os.path.basename(relative_path)} → {dst}")
            return dst

        out = tempfile.mkdtemp(prefix="wa_out_")
        L("extraer").info(f"Extraer {total} archivos (copia cifrada)")
        try:
            return self.eb.extract_files(domain_like=WA_DOMAIN_LIKE, relative_paths_like="%",
                                         output_folder=out, filter_callback=cb)
        finally:
            shutil.rmtree(out, ignore_errors=True)

    def extract_one(self, domain, rel, dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        self.eb.extract_file(relative_path=rel, domain_like=domain, output_filename=dst)
        return dst

    def close(self):
        try:
            self.conn.close()
        finally:
            shutil.rmtree(self._tmpdir, ignore_errors=True)


def open_source(backup_dir, password=None):
    info = BackupInfo(backup_dir)
    return EncryptedSource(backup_dir, password) if info.encrypted else PlainSource(backup_dir)


# --------------------------------------------------------------------------
# Lectura de ChatStorage.sqlite
# --------------------------------------------------------------------------

def _columns(conn, table):
    try:
        return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


class ChatDB:
    def __init__(self, path):
        self.conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.sessions = {}  # pk -> (nombre, jid)
        scols = _columns(self.conn, "ZWACHATSESSION")
        if scols:
            for pk, name, jid in self.conn.execute(
                    "SELECT Z_PK, ZPARTNERNAME, ZCONTACTJID FROM ZWACHATSESSION"):
                self.sessions[pk] = (name or jid or f"chat_{pk}", jid or "")
        self.members = {}
        if _columns(self.conn, "ZWAGROUPMEMBER"):
            mcols = _columns(self.conn, "ZWAGROUPMEMBER")
            name_col = "ZCONTACTNAME" if "ZCONTACTNAME" in mcols else ("ZFIRSTNAME" if "ZFIRSTNAME" in mcols else None)
            jid_col = "ZMEMBERJID" if "ZMEMBERJID" in mcols else None
            if name_col or jid_col:
                sel = ", ".join(c or "NULL" for c in (name_col, jid_col))
                for pk, name, jid in self.conn.execute(f"SELECT Z_PK, {sel} FROM ZWAGROUPMEMBER"):
                    self.members[pk] = name or (jid or "").split("@")[0] or "?"

    def chat_folder_names(self):
        """Nombre de carpeta único por chat."""
        used, out = {}, {}
        for pk, (name, jid) in sorted(self.sessions.items()):
            base = safe_name(name)
            if base in used and used[base] != jid:
                base = safe_name(f"{name} ({jid.split('@')[0]})")
            used[base] = jid
            out[pk] = base
        return out

    def media_map(self):
        """media_key -> (chat_pk, fecha datetime)."""
        res = {}
        if not _columns(self.conn, "ZWAMEDIAITEM"):
            return res
        q = ("SELECT m.ZMEDIALOCALPATH, msg.ZCHATSESSION, msg.ZMESSAGEDATE "
             "FROM ZWAMEDIAITEM m LEFT JOIN ZWAMESSAGE msg ON m.ZMESSAGE = msg.Z_PK "
             "WHERE m.ZMEDIALOCALPATH IS NOT NULL AND m.ZMEDIALOCALPATH <> ''")
        for path, chat, date in self.conn.execute(q):
            res[media_key(path)] = (chat, apple_ts(date))
        return res

    def export_text(self, chat_pk, out_path, media_names):
        mcols = _columns(self.conn, "ZWAMESSAGE")
        has_member = "ZGROUPMEMBER" in mcols
        has_push = "ZPUSHNAME" in mcols
        q = ("SELECT msg.Z_PK, msg.ZMESSAGEDATE, msg.ZISFROMME, msg.ZFROMJID, msg.ZTEXT, "
             f"{'msg.ZGROUPMEMBER' if has_member else 'NULL'}, "
             f"{'msg.ZPUSHNAME' if has_push else 'NULL'}, m.ZMEDIALOCALPATH "
             "FROM ZWAMESSAGE msg LEFT JOIN ZWAMEDIAITEM m ON m.ZMESSAGE = msg.Z_PK "
             "WHERE msg.ZCHATSESSION = ? ORDER BY msg.ZMESSAGEDATE, msg.Z_PK")
        partner = self.sessions.get(chat_pk, ("?", ""))[0]
        n = 0
        with open(out_path, "w", encoding="utf-8-sig", newline="\r\n") as f:
            f.write(f"Chat: {partner}\n\n")
            for _pk, date, from_me, from_jid, text, member, push, mpath in self.conn.execute(q, (chat_pk,)):
                if text is None and mpath is None:
                    continue
                d = apple_ts(date)
                when = d.strftime("%d/%m/%Y %H:%M") if d else "??/??/???? ??:??"
                if from_me:
                    who = "Yo"
                elif member and member in self.members:
                    who = self.members[member]
                elif isinstance(push, bytes):
                    who = push.decode("utf-8", "ignore") or partner
                elif push:
                    who = str(push)
                else:
                    who = partner
                parts = []
                if text:
                    parts.append(str(text))
                if mpath:
                    shown = media_names.get(media_key(mpath)) or os.path.basename(mpath)
                    parts.append(f"<adjunto: {shown}>")
                f.write(f"[{when}] {who}: {' '.join(parts)}\n")
                n += 1
        return n

    def close(self):
        self.conn.close()


# --------------------------------------------------------------------------
# Proceso principal
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# Visor de conversaciones: datos
# --------------------------------------------------------------------------

def media_kind(path, mtype=None):
    """foto | video | audio | doc | sticker | otro, según la extensión (o el tipo de mensaje)."""
    if path:
        ext = os.path.splitext(path)[1].lower()
        cat = category_for(ext)
        return {"Fotos": "foto", "Videos": "video", "Audios": "audio",
                "Stickers": "sticker", "Documentos": "doc"}[cat]
    return {1: "foto", 2: "video", 3: "audio", 8: "doc", 15: "sticker"}.get(mtype)


KIND_LABEL = {"foto": "Foto", "video": "Vídeo", "audio": "Audio", "doc": "Documento", "sticker": "Sticker"}


def fmt_duration(sec):
    try:
        sec = int(round(float(sec)))
    except (TypeError, ValueError):
        return ""
    if sec <= 0:
        return ""
    return f"{sec // 60}:{sec % 60:02d}" if sec < 3600 else f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def fmt_size(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return ""
    if n <= 0:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024


# ---------------------------------------------------------------------------
# Audios: conversión con ffmpeg y reproductor interno
# ---------------------------------------------------------------------------
def find_ffmpeg():
    """Ruta a ffmpeg: junto a la app (carpeta ffmpeg/), en el PATH o del paquete imageio-ffmpeg."""
    for cand in (os.path.join(app_dir(), "ffmpeg", "ffmpeg.exe"), os.path.join(app_dir(), "ffmpeg.exe")):
        if os.path.isfile(cand):
            return cand
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe
    except Exception:
        pass
    return None


PLAYABLE_DIRECT = (".wav",)


def audio_to_wav(src, ffmpeg=None):
    """Convierte un audio de WhatsApp (.opus, .m4a, .aac...) a WAV para poder reproducirlo.
    Devuelve (ruta_wav, duración_en_segundos) o (None, 0)."""
    import wave
    if not src or not os.path.isfile(src):
        return None, 0
    if src.lower().endswith(PLAYABLE_DIRECT):
        wav = src
    else:
        ffmpeg = ffmpeg or find_ffmpeg()
        if not ffmpeg:
            return None, 0
        wav = os.path.splitext(src)[0] + ".play.wav"
        if not os.path.isfile(wav):
            r = _run_hidden([ffmpeg, "-y", "-v", "error", "-i", src, "-ac", "1", "-ar", "24000",
                             "-c:a", "pcm_s16le", wav], timeout=120)
            if r.returncode != 0 or not os.path.isfile(wav):
                return None, 0
    try:
        with wave.open(wav, "rb") as w:
            secs = w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        secs = 0
    return wav, secs


class AudioPlayer:
    """Reproductor muy simple. En Windows usa MCI (winmm, viene con el sistema):
    reproducir, pausar, continuar y saltar a un punto. En otros sistemas simula el avance."""

    _n = 0

    def __init__(self, wav, secs):
        AudioPlayer._n += 1
        self.alias = f"wa_audio_{AudioPlayer._n}"
        self.length = max(0.0, float(secs))
        self.pos = 0.0          # segundos, cuando está en pausa
        self.playing = False
        self._t0 = None         # para el modo simulado
        self.win = sys.platform == "win32"
        if self.win:
            if self._mci(f'open "{wav}" type waveaudio alias {self.alias}', check=True) is None:
                raise RuntimeError("Windows no ha podido abrir el audio")
            self._mci(f"set {self.alias} time format milliseconds")

    def _mci(self, cmd, check=False):
        import ctypes
        buf = ctypes.create_unicode_buffer(256)
        err = ctypes.windll.winmm.mciSendStringW(cmd, buf, 255, 0)
        if check and err:
            return None
        return buf.value

    def play(self, at=None):
        if at is not None:
            self.pos = min(max(0.0, at), self.length)
        if self.pos >= self.length - 0.05:
            self.pos = 0.0
        if self.win:
            self._mci(f"play {self.alias} from {int(self.pos * 1000)}")
        else:
            import time
            self._t0 = time.monotonic() - self.pos
        self.playing = True

    def pause(self):
        self.pos = self.position()
        if self.win:
            self._mci(f"stop {self.alias}")
        self.playing = False

    def seek(self, at):
        if self.playing:
            self.play(at)
        else:
            self.pos = min(max(0.0, at), self.length)

    def position(self):
        if not self.playing:
            return self.pos
        if self.win:
            try:
                p = int(self._mci(f"status {self.alias} position") or 0) / 1000.0
            except ValueError:
                p = self.pos
            if self._mci(f"status {self.alias} mode") != "playing":
                # ha llegado al final: queda listo para empezar de nuevo
                self.playing = False
                self.pos = 0.0
                return self.length
            return p
        import time
        p = time.monotonic() - self._t0
        if p >= self.length:
            self.playing = False
            self.pos = 0.0
            return self.length
        return p

    def close(self):
        if self.win:
            self._mci(f"close {self.alias}")
        self.playing = False


class ViewerData:
    """Abre una copia para consultar los chats. Úsala siempre desde el mismo hilo."""

    def __init__(self, backup_dir, password=None):
        self.backup_dir = backup_dir
        self.src = open_source(backup_dir, password)
        self.tmp = tempfile.mkdtemp(prefix="wa_visor_")
        files = self.src.list_files()
        self.index = {}
        for domain, rel in files:
            if "Media/" in rel.replace("\\", "/"):
                self.index[media_key(rel)] = (domain, rel)
        fset = set(files)
        db = next(((d, r) for d, r in files if r == "ChatStorage.sqlite" and d in WA_SHARED_DOMAINS), None) \
            or next(((d, r) for d, r in files if r == "ChatStorage.sqlite"), None)
        if not db:
            self.close()
            raise RuntimeError("Esta copia no contiene la base de datos de WhatsApp.")
        dbp = os.path.join(self.tmp, "ChatStorage.sqlite")
        self.src.extract_one(db[0], db[1], dbp)
        for suf in ("-wal", "-shm"):
            if (db[0], db[1] + suf) in fset:
                self.src.extract_one(db[0], db[1] + suf, dbp + suf)
        self.db = ChatDB(dbp)
        self.conn = self.db.conn
        self.mcols = _columns(self.conn, "ZWAMESSAGE")
        self.icols = _columns(self.conn, "ZWAMEDIAITEM")
        self._files = {}

    def _col(self, cols, alias, name):
        return f"{alias}.{name}" if name in cols else "NULL"

    def chats(self):
        last = {}
        q = ("SELECT m.ZCHATSESSION, m.ZMESSAGEDATE, m.ZTEXT, " + self._col(self.mcols, "m", "ZMESSAGETYPE") +
             ", m.ZISFROMME, i.ZMEDIALOCALPATH "
             "FROM ZWAMESSAGE m JOIN (SELECT ZCHATSESSION c, MAX(Z_PK) pk FROM ZWAMESSAGE GROUP BY ZCHATSESSION) t "
             "ON m.Z_PK = t.pk LEFT JOIN ZWAMEDIAITEM i ON i.ZMESSAGE = m.Z_PK")
        for chat, date, text, mtype, me, mpath in self.conn.execute(q):
            kind = media_kind(mpath, mtype)
            prev = (str(text) if text else (KIND_LABEL.get(kind, "") if kind else ""))
            prev = prev.replace("\n", " ")
            last[chat] = (apple_ts(date), ("Tú: " if me else "") + prev)
        out = []
        for pk, (name, jid) in self.db.sessions.items():
            if pk not in last:
                continue
            d, prev = last[pk]
            out.append({"pk": pk, "name": name, "jid": jid or "", "date": d, "preview": prev,
                        "group": (jid or "").endswith("@g.us")})
        out.sort(key=lambda c: c["date"] or dt.datetime.min, reverse=True)
        return out

    def search(self, text):
        like = f"%{text}%"
        return {r[0] for r in self.conn.execute(
            "SELECT DISTINCT ZCHATSESSION FROM ZWAMESSAGE WHERE ZTEXT LIKE ?", (like,))}

    def stats(self, pk):
        total = self.conn.execute("SELECT COUNT(*) FROM ZWAMESSAGE WHERE ZCHATSESSION = ?", (pk,)).fetchone()[0]
        counts = {}
        for (mpath,) in self.conn.execute(
                "SELECT i.ZMEDIALOCALPATH FROM ZWAMEDIAITEM i JOIN ZWAMESSAGE m ON i.ZMESSAGE = m.Z_PK "
                "WHERE m.ZCHATSESSION = ? AND i.ZMEDIALOCALPATH IS NOT NULL AND i.ZMEDIALOCALPATH <> ''", (pk,)):
            k = media_kind(mpath)
            counts[k] = counts.get(k, 0) + 1
        return total, counts

    def messages(self, pk, limit=150, only_media=False):
        mc, ic = self.mcols, self.icols
        sel = ", ".join([
            "m.Z_PK", "m.ZMESSAGEDATE", "m.ZISFROMME", "m.ZTEXT", self._col(mc, "m", "ZMESSAGETYPE"),
            self._col(mc, "m", "ZGROUPMEMBER"), self._col(mc, "m", "ZPUSHNAME"),
            "i.ZMEDIALOCALPATH", self._col(ic, "i", "ZTITLE"), self._col(ic, "i", "ZMOVIEDURATION"),
            self._col(ic, "i", "ZFILESIZE")])
        where = "m.ZCHATSESSION = ?"
        if only_media:
            where += " AND i.ZMEDIALOCALPATH IS NOT NULL AND i.ZMEDIALOCALPATH <> ''"
        q = (f"SELECT {sel} FROM ZWAMESSAGE m LEFT JOIN ZWAMEDIAITEM i ON i.ZMESSAGE = m.Z_PK "
             f"WHERE {where} ORDER BY m.ZMESSAGEDATE DESC, m.Z_PK DESC LIMIT ?")
        rows = self.conn.execute(q, (pk, limit + 1)).fetchall()
        has_more = len(rows) > limit
        rows = rows[:limit][::-1]
        partner = self.db.sessions.get(pk, ("", ""))[0]
        out = []
        for (mpk, date, me, text, mtype, member, push, mpath, title, dur, size) in rows:
            kind = media_kind(mpath, mtype)
            if not text and not kind:
                continue
            if me:
                who = "Yo"
            elif member and member in self.db.members:
                who = self.db.members[member]
            elif isinstance(push, bytes):
                who = push.decode("utf-8", "ignore") or partner
            else:
                who = str(push) if push else partner
            available = bool(mpath) and media_key(mpath) in self.index
            out.append({"pk": mpk, "date": apple_ts(date), "me": bool(me), "who": who,
                        "text": str(text) if text else "",
                        "kind": kind, "mpath": mpath, "available": available,
                        "title": title or (os.path.basename(mpath) if mpath else ""),
                        "duration": fmt_duration(dur), "size": fmt_size(size)})
        return out, has_more

    def local_file(self, mpath, nice_name=None):
        """Saca el archivo de la copia a una carpeta temporal y devuelve su ruta (o None)."""
        key = media_key(mpath)
        if key in self._files and os.path.isfile(self._files[key]):
            return self._files[key]
        ent = self.index.get(key)
        if not ent:
            return None
        base = safe_name(nice_name or os.path.basename(ent[1]), 120)
        if not os.path.splitext(base)[1]:
            base += os.path.splitext(ent[1])[1]
        dst = os.path.join(self.tmp, "media", f"{len(self._files):05d}", base)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            self.src.extract_one(ent[0], ent[1], dst)
        except Exception:
            return None
        if not os.path.isfile(dst):
            return None
        self._files[key] = dst
        return dst

    def thumb_file(self, mpath):
        """Miniatura que guarda WhatsApp (.thumb) o, si no hay, el propio archivo."""
        key = media_key(mpath)
        if key and (key + ".thumb") in self.index:
            p = self.local_file(mpath + ".thumb", os.path.basename(mpath) + ".thumb.jpg")
            if p:
                return p
        return self.local_file(mpath)

    def close(self):
        try:
            if getattr(self, "db", None):
                self.db.close()
        except Exception:
            pass
        try:
            self.src.close()
        except Exception:
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)


def run_export(backup_dir, out_dir, password=None, categories=("Fotos", "Videos"),
               by_chat=True, export_chats=True, log=print, progress=None, stage=None, chats=None):
    categories = set(categories)
    stage = stage or (lambda n: None)
    nchats = 0
    log(f"Copia de seguridad: {backup_dir}")
    info = BackupInfo(backup_dir)
    log(f"Dispositivo: {info.device}  ·  iOS {info.ios}  ·  {info.date_str}  ·  "
        f"{'cifrada' if info.encrypted else 'sin cifrar'}")
    if info.encrypted:
        log("Descifrando la lista de archivos (puede tardar un minuto)…")
    L("exportar").info(f"Exportar · tipos {sorted(categories)} · por chat {by_chat} · chats {export_chats} · "
                       f"selección {len(chats) if chats else 'todos'} · contraseña {'sí' if password else 'no'}")
    src = open_source(backup_dir, password)
    stage(1)
    tmp = tempfile.mkdtemp(prefix="wa_db_")
    try:
        files = src.list_files()
        if not files:
            raise RuntimeError(
                "Esta copia no contiene datos de WhatsApp.\n"
                "Asegúrate de que WhatsApp está instalado en el iPhone y de hacer una copia "
                "de seguridad completa en 'este ordenador' (no en iCloud).")
        log(f"Archivos de WhatsApp en la copia: {len(files)}")

        # 1) Base de datos de chats
        db_entry = next(((d, r) for d, r in files if r == "ChatStorage.sqlite" and d in WA_SHARED_DOMAINS), None) \
            or next(((d, r) for d, r in files if r == "ChatStorage.sqlite"), None)
        chatdb = None
        if db_entry:
            db_tmp = os.path.join(tmp, "ChatStorage.sqlite")
            wanted = {db_entry: db_tmp}
            for suf in ("-wal", "-shm"):
                e = (db_entry[0], db_entry[1] + suf)
                if e in set(files):
                    wanted[e] = db_tmp + suf
            src.extract_many(wanted)
            try:
                chatdb = ChatDB(db_tmp)
                log(f"Chats encontrados: {len(chatdb.sessions)}")
            except sqlite3.Error as e:
                log(f"Aviso: no se pudo leer la base de chats ({e}). Se copiará el multimedia sin ordenar.")
        else:
            log("Aviso: no se encontró ChatStorage.sqlite. Se copiará el multimedia sin ordenar por chat.")

        stage(2)
        chat_dirs = chatdb.chat_folder_names() if chatdb else {}
        mmap = chatdb.media_map() if chatdb else {}

        # 2) Plan de copia de multimedia
        wanted = {}
        media_names = {}
        dates = {}
        counts = {}
        os.makedirs(out_dir, exist_ok=True)
        reserved = set()
        for domain, rel in files:
            relu = rel.replace("\\", "/")
            if "Media/" not in relu or "/Profile/" in relu or relu.startswith("Media/Profile"):
                continue
            ext = os.path.splitext(relu)[1].lower()
            if not ext or ext in SKIP_EXT:
                continue
            cat = category_for(ext)
            if cat not in categories:
                continue
            key = media_key(relu)
            chat_pk, when = mmap.get(key, (None, None))
            if chats is not None and chat_pk not in chats:
                continue
            if by_chat:
                if chat_pk in chat_dirs:
                    chat = chat_dirs[chat_pk]
                else:
                    m = re.search(r"Media/([^/]+@[^/]+)/", relu)
                    chat = safe_name("Sin identificar " + (m.group(1).split("@")[0] if m else ""))
                folder = os.path.join(out_dir, chat, cat)
            else:
                folder = os.path.join(out_dir, cat)
            base = os.path.basename(relu)
            name = (when.strftime("%Y-%m-%d_%H%M%S_") if when else "") + base
            dst = os.path.join(folder, name)
            b, e = os.path.splitext(dst)
            i = 2
            while dst in reserved:
                dst = f"{b}_{i}{e}"
                i += 1
            reserved.add(dst)
            wanted[(domain, rel)] = dst
            media_names[key] = os.path.relpath(dst, os.path.join(out_dir, chat) if by_chat else out_dir)
            if when:
                dates[dst] = when
            counts[cat] = counts.get(cat, 0) + 1

        log("Multimedia a guardar: " + (", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "nada"))

        # 3) Copia
        copied = 0
        if wanted:
            log("Copiando archivos…")
            copied = src.extract_many(wanted, progress=progress)
            for p, when in dates.items():
                try:
                    ts = when.timestamp()
                    os.utime(p, (ts, ts))
                except OSError:
                    pass
        log(f"Archivos guardados: {copied}")

        # 4) Chats en texto
        stage(3)
        if chatdb and export_chats:
            log("Exportando conversaciones a texto…")
            for pk, folder in chat_dirs.items():
                if chats is not None and pk not in chats:
                    continue
                cdir = os.path.join(out_dir, folder) if by_chat else os.path.join(out_dir, "Chats")
                os.makedirs(cdir, exist_ok=True)
                fname = "chat.txt" if by_chat else f"{folder}.txt"
                n = chatdb.export_text(pk, os.path.join(cdir, fname), media_names if by_chat else {})
                if n == 0:
                    try:
                        os.remove(os.path.join(cdir, fname))
                        if not os.listdir(cdir):
                            os.rmdir(cdir)
                    except OSError:
                        pass
                else:
                    nchats += 1
            log(f"Conversaciones exportadas: {nchats}")

        # 5) Copia de la base de datos
        if db_entry:
            ddir = os.path.join(out_dir, "_base_de_datos")
            os.makedirs(ddir, exist_ok=True)
            for fn in os.listdir(tmp):
                if fn.startswith("ChatStorage.sqlite"):
                    shutil.copyfile(os.path.join(tmp, fn), os.path.join(ddir, fn))
        if chatdb:
            chatdb.close()
        log(f"\nListo. Todo está en: {out_dir}")
        stage(4)
        return {"copied": copied, "counts": counts, "chats": nchats, "out": out_dir}
    finally:
        src.close()
        shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------------
# Interfaz gráfica (Tkinter)
# --------------------------------------------------------------------------

HOW_TO_BACKUP = (
    "Cómo crear la copia del iPhone en este PC\n\n"
    "1. Abre la app 'Dispositivos Apple' (Apple Devices) o iTunes.\n"
    "   Si no la tienes, este botón abre la Microsoft Store para instalarla gratis.\n"
    "2. Conecta el iPhone por cable USB, desbloquéalo y pulsa 'Confiar' en el iPhone.\n"
    "3. En 'General' > 'Copias de seguridad' elige 'Hacer copia de seguridad de todos los "
    "datos del iPhone en este ordenador'.\n"
    "   (Opcional) Marca 'Cifrar copia local' si quieres que sea con contraseña. "
    "No olvides esa contraseña: esta app la pedirá.\n"
    "4. Pulsa 'Realizar copia ahora' y espera a que termine (puede tardar bastante).\n"
    "5. Vuelve aquí y pulsa 'Buscar copias'.\n\n"
    "¿Abrir la Microsoft Store en la página de 'Dispositivos Apple'?"
)


# --------------------------------------------------------------------------
# "Dispositivos Apple" / iTunes: detectar e instalar
# --------------------------------------------------------------------------

APPLE_DEVICES_STORE_ID = "9NP83LWLPZ9K"


# ---------------------------------------------------------------------------
# Android: copia directa de la carpeta Media de WhatsApp por cable USB
# (el móvil en modo "Transferencia de archivos"). No hace falta copia de seguridad.
# ---------------------------------------------------------------------------
ANDROID_MEDIA_PATHS = (
    ("Android", "media", "com.whatsapp", "WhatsApp", "Media"),
    ("Android", "media", "com.whatsapp.w4b", "WhatsApp Business", "Media"),
    ("WhatsApp", "Media"),               # móviles antiguos (Android 10 o anterior)
    ("WhatsApp Business", "Media"),
)
MESES = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre",
         "Octubre", "Noviembre", "Diciembre")
ANDROID_INDEX = ".copiados_whatsapp_android.json"
_NAME_DATE = re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)")


def android_category(folder_name):
    """Tipo según la carpeta de WhatsApp (WhatsApp Images, WhatsApp Voice Notes...)."""
    n = folder_name.lower()
    if n.startswith("."):          # .Statuses, .Links, .trash...
        return None
    if "voice" in n or "audio" in n:
        return "Audios"
    if "video" in n or "gif" in n:
        return "Videos"
    if "image" in n:
        return "Fotos"
    if "document" in n:
        return "Documentos"
    if "sticker" in n:
        return "Stickers"
    return None                    # fotos de perfil, fondos, etc.


def android_file_date(name, mtime):
    """Fecha del archivo: la del nombre de WhatsApp (IMG-20261215-WA0003.jpg) o, si no tiene, su fecha."""
    m = _NAME_DATE.search(name)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    if mtime:
        try:
            return dt.datetime.fromtimestamp(mtime).date()
        except (OverflowError, OSError, ValueError):
            pass
    return None


def fmt_bytes(n):
    if n >= 1e9:
        return f"{n / 1e9:.1f} GB".replace(".", ",")
    if n >= 1e6:
        return f"{n / 1e6:.0f} MB"
    return f"{max(1, round(n / 1e3))} KB" if n else "0 KB"


class AndroidEntry:
    __slots__ = ("cat", "sent", "name", "size", "mtime", "date", "key", "ref")

    def __init__(self, cat, sent, name, size, mtime, key, ref):
        self.cat, self.sent, self.name, self.size, self.mtime = cat, sent, name, size or 0, mtime
        self.date = android_file_date(name, mtime)
        self.key, self.ref = key, ref


class FolderAndroidSource:
    """Una carpeta del PC con la carpeta de WhatsApp del móvil (o el almacenamiento del móvil
    si Windows lo muestra como unidad). También sirve para probar sin móvil."""

    def __init__(self, root):
        self.root = root
        self.name = os.path.basename(os.path.normpath(root)) or root
        self.media = self._find_media(root)

    @staticmethod
    def _find_media(root):
        found = []
        for parts in ANDROID_MEDIA_PATHS:
            p = os.path.join(root, *parts)
            if os.path.isdir(p):
                found.append(p)
        if not found:
            for cand in (root, os.path.join(root, "Media")):
                try:
                    if any(android_category(d) for d in os.listdir(cand)
                           if os.path.isdir(os.path.join(cand, d))):
                        found.append(cand)
                        break
                except OSError:
                    pass
        return found

    def list_media(self, cats=None):
        for media in self.media:
            for top in sorted(os.listdir(media)):
                cat = android_category(top)
                if not cat or (cats and cat not in cats) or not os.path.isdir(os.path.join(media, top)):
                    continue
                base = os.path.join(media, top)
                for dirpath, dirs, files in os.walk(base):
                    dirs[:] = [d for d in dirs if not d.startswith(".")]
                    rel = os.path.relpath(dirpath, base)
                    sent = rel != "." and rel.split(os.sep)[0].lower() == "sent"
                    for f in files:
                        if f.startswith("."):
                            continue
                        p = os.path.join(dirpath, f)
                        try:
                            s = os.stat(p)
                        except OSError:
                            continue
                        key = os.path.relpath(p, media).replace(os.sep, "/")
                        yield AndroidEntry(cat, sent, f, s.st_size, s.st_mtime, key, p)

    def copy(self, entry, dst):
        shutil.copy2(entry.ref, dst)

    def close(self):
        pass


def _com_init():
    import pythoncom
    pythoncom.CoInitialize()


def _shell_app():
    import win32com.client
    return win32com.client.Dispatch("Shell.Application")


def _item_name(item):
    try:
        n = item.ExtendedProperty("System.FileName")
        if n:
            return str(n)
    except Exception:
        pass
    return str(item.Name)


def _child_folder(folder, name):
    name = name.lower()
    for it in folder.Items():
        try:
            if it.IsFolder and _item_name(it).lower() == name:
                return it.GetFolder
        except Exception:
            continue
    return None


def _is_dir_item(item, name):
    try:
        return bool(item.IsFolder) and not os.path.splitext(name)[1]
    except Exception:
        return False


def find_android_phones():
    """Móviles conectados por USB que Windows ve como dispositivos portátiles (MTP).
    Devuelve una lista de dicts. Solo Windows; necesita pywin32. Llamar desde un hilo con COM."""
    if sys.platform != "win32":
        return []
    try:
        _com_init()
        sh = _shell_app()
        pc = sh.Namespace(17)          # "Este equipo"
    except Exception:
        return []
    phones = []
    for dev in pc.Items():
        try:
            path = str(dev.Path or "")
            if not path.startswith("::") or not dev.IsFolder:
                continue               # unidades normales (C:, D:...)
            name = str(dev.Name)
            folder = dev.GetFolder
            storages = list(folder.Items())
        except Exception:
            continue
        info = {"id": path, "name": name, "storage": None, "media": None, "capacity": None,
                "free": None, "locked": not storages}
        for stg in storages:
            try:
                sf = stg.GetFolder
            except Exception:
                continue
            if info["storage"] is None:
                info["storage"] = str(stg.Name)
                info["capacity"], info["free"] = _storage_space(stg)
            for parts in ANDROID_MEDIA_PATHS:
                f = sf
                for part in parts:
                    f = _child_folder(f, part) if f is not None else None
                if f is not None:
                    info.update(storage=str(stg.Name), media=parts)
                    info["capacity"], info["free"] = _storage_space(stg)
                    break
            if info["media"]:
                break
        if info["media"] or "iphone" not in name.lower():
            phones.append(info)
    return phones


def _storage_space(item):
    vals = []
    for prop in ("System.Capacity", "System.FreeSpace"):
        try:
            v = item.ExtendedProperty(prop)
            vals.append(int(v) if v else None)
        except Exception:
            vals.append(None)
    return tuple(vals)


class MtpAndroidSource:
    """Lee la carpeta Media de WhatsApp de un móvil Android conectado por USB (Windows)."""

    def __init__(self, phone):
        _com_init()
        self.phone = phone
        self.name = phone["name"]
        self.sh = _shell_app()
        self.media_folder = None
        pc = self.sh.Namespace(17)
        for dev in pc.Items():
            if str(dev.Path or "") == phone["id"] or str(dev.Name) == phone["name"]:
                f = dev.GetFolder
                f = _child_folder(f, phone["storage"]) if phone.get("storage") else None
                for part in phone.get("media") or ():
                    f = _child_folder(f, part) if f is not None else None
                self.media_folder = f
                break
        if self.media_folder is None:
            raise RuntimeError("No se encuentra la carpeta de WhatsApp en el móvil. "
                               "Comprueba que está desbloqueado y en «Transferencia de archivos».")

    def list_media(self, cats=None):
        for top in self.media_folder.Items():
            tname = _item_name(top)
            cat = android_category(tname)
            if not cat or (cats and cat not in cats) or not _is_dir_item(top, tname):
                continue
            yield from self._walk(top.GetFolder, cat, tname, False, 0)

    def _walk(self, folder, cat, rel, sent, depth):
        for it in folder.Items():
            name = _item_name(it)
            if name.startswith("."):
                continue
            if _is_dir_item(it, name):
                if depth < 6:
                    yield from self._walk(it.GetFolder, cat, rel + "/" + name,
                                          sent or (depth == 0 and name.lower() == "sent"), depth + 1)
                continue
            try:
                size = int(it.Size or 0)
            except Exception:
                size = 0
            mtime = None
            try:
                md = it.ModifyDate
                if md and md.year >= 1990:
                    mtime = dt.datetime(md.year, md.month, md.day, md.hour, md.minute, md.second).timestamp()
            except Exception:
                pass
            yield AndroidEntry(cat, sent, name, size, mtime, rel + "/" + name, it)

    def copy(self, entry, dst):
        """Copia un archivo del móvil a 'dst' sin ventanas de Windows."""
        folder, name = os.path.split(dst)
        try:
            from win32com.shell import shell
            import pythoncom
            src = shell.SHCreateItemFromParsingName(str(entry.ref.Path), None, shell.IID_IShellItem)
            dstf = shell.SHCreateItemFromParsingName(folder, None, shell.IID_IShellItem)
            op = pythoncom.CoCreateInstance(shell.CLSID_FileOperation, None, pythoncom.CLSCTX_ALL,
                                            shell.IID_IFileOperation)
            op.SetOperationFlags(0x0614)   # sin ventanas ni preguntas
            op.CopyItem(src, dstf, name, None)
            op.PerformOperations()
            if os.path.isfile(dst):
                return
        except Exception:
            pass
        self._copy_here(entry, dst)

    def _copy_here(self, entry, dst):
        """Plan B: copia con el Explorador y espera a que el archivo llegue entero."""
        import time
        folder, name = os.path.split(dst)
        tmpdir = os.path.join(folder, ".copiando")
        os.makedirs(tmpdir, exist_ok=True)
        target = self.sh.Namespace(tmpdir)
        target.CopyHere(entry.ref, 0x0614)
        got = os.path.join(tmpdir, entry.name)
        limit = time.time() + 30 + entry.size / 2e6
        while time.time() < limit:
            try:
                if os.path.getsize(got) >= entry.size:
                    time.sleep(0.2)
                    os.replace(got, dst)
                    break
            except OSError:
                pass
            time.sleep(0.2)
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass
        if not os.path.isfile(dst):
            raise IOError(f"No se ha podido copiar {entry.name}")

    def close(self):
        self.media_folder = None


def android_dest(out_dir, entry):
    """Tipo\\Año\\MM - Mes\\[Enviados\\]nombre original."""
    parts = [out_dir, CAT_FOLDER.get(entry.cat, entry.cat)]
    if entry.date:
        parts += [str(entry.date.year), f"{entry.date.month:02d} - {MESES[entry.date.month - 1]}"]
    else:
        parts.append("Sin fecha")
    if entry.sent:
        parts.append("Enviados")
    return os.path.join(*parts, safe_name(entry.name, 150))


CAT_FOLDER = {"Fotos": "Fotos", "Videos": "Vídeos", "Audios": "Audios", "Documentos": "Documentos",
              "Stickers": "Stickers"}


def scan_android(source, cats=None):
    """Recorre el móvil y devuelve (lista de AndroidEntry, {tipo: (nº, bytes)})."""
    t0 = time.time()
    entries = list(source.list_media(cats))
    stats = {}
    for e in entries:
        n, b = stats.get(e.cat, (0, 0))
        stats[e.cat] = (n + 1, b + e.size)
    L("android").info(f"Escaneo: {len(entries)} archivos en {time.time() - t0:.1f} s · " +
                      ", ".join(f"{k} {v[0]} ({fmt_bytes(v[1])})" for k, v in sorted(stats.items())))
    return entries, stats


def run_android_export(source, out_dir, categories=("Fotos", "Videos"), include_sent=True,
                       date_from=None, date_to=None, skip_copied=True, entries=None,
                       log=print, progress=None, stage=None):
    """Copia la multimedia de WhatsApp del móvil al PC, ordenada por tipo, año y mes."""
    import json
    stage = stage or (lambda n: None)
    progress = progress or (lambda i, n: None)
    stage(0)
    os.makedirs(out_dir, exist_ok=True)
    stage(1)
    if entries is None:
        entries, _ = scan_android(source, categories)
    todo = [e for e in entries
            if e.cat in categories and (include_sent or not e.sent)
            and not (date_from and e.date and e.date < date_from)
            and not (date_to and e.date and e.date > date_to)]
    log(f"{len(todo)} archivos que cumplen lo elegido (de {len(entries)} en el móvil)")
    alg = L("android")
    alg.info(f"Exportar Android → {out_dir} · tipos {sorted(categories)} · enviados {include_sent} · "
             f"desde {date_from} · hasta {date_to} · no repetir {skip_copied}")
    idx_path = os.path.join(out_dir, ANDROID_INDEX)
    done_keys = set()
    if skip_copied:
        try:
            with open(idx_path, encoding="utf-8") as fh:
                done_keys = set(json.load(fh).get("copiados", []))
        except (OSError, ValueError):
            done_keys = set()

    def save_index():
        try:
            with open(idx_path, "w", encoding="utf-8") as fh:
                json.dump({"copiados": sorted(done_keys)}, fh, ensure_ascii=False)
            if sys.platform == "win32":
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(idx_path, 0x2)   # oculto
        except OSError:
            pass

    stage(2)
    counts, skipped, errors, copied_bytes = {}, 0, 0, 0
    try:
        for i, e in enumerate(todo, 1):
            progress(i, len(todo))
            key = f"{e.key}|{e.size}"
            if skip_copied and key in done_keys:
                skipped += 1
                alg.info(f"ya copiado (índice): {e.name}")
                continue
            dst = android_dest(out_dir, e)
            if os.path.isfile(dst):
                if os.path.getsize(dst) == e.size:
                    done_keys.add(key)
                    skipped += 1
                    alg.info(f"ya existe en destino: {e.name}")
                    continue
                dst = unique_path(dst)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                source.copy(e, dst)
            except Exception as ex:
                errors += 1
                log(f"No se pudo copiar {e.key}: {ex}")
                alg.error(f"No se pudo copiar {e.name}: {ex!r}")
                continue
            if e.mtime:
                try:
                    os.utime(dst, (e.mtime, e.mtime))
                except OSError:
                    pass
            done_keys.add(key)
            counts[e.cat] = counts.get(e.cat, 0) + 1
            copied_bytes += e.size
            alg.info(f"copiado {e.name} ({fmt_bytes(e.size)}) → {dst}")
            if i % 50 == 0:
                save_index()
    finally:
        save_index()
    stage(3)
    log(f"Copiados: {sum(counts.values())}, ya estaban: {skipped}, errores: {errors}")
    return {"out": out_dir, "counts": counts, "skipped": skipped, "errors": errors,
            "bytes": copied_bytes, "android": True}


# ---------------------------------------------------------------------------
# Ayuda: "Qué se puede hacer"
# ---------------------------------------------------------------------------
# (grupo, id, título, introducción, pasos, aviso, botones). «Otros·iPhone» = sección Otros, solo iPhone.
# HELP_FAQ: (pregunta, respuesta, grupo)
HELP_TOPICS = [
    ("iPhone", "copia", "Crear la copia del iPhone",
     "La app no lee el iPhone directamente: lee la copia de seguridad que hace Windows. "
     "Hazla una vez, o cada vez que quieras traer lo nuevo.",
     ["Abre «Dispositivos Apple» (o iTunes). Si no lo tienes, la app te ofrece instalarlo al abrirse.",
      "Conecta el iPhone por cable, desbloquéalo y pulsa «Confiar».",
      "En General › Copias de seguridad, elige «Hacer copia de seguridad de todos los datos del iPhone en este "
      "ordenador».",
      "Pulsa «Realizar copia ahora» y espera a que termine. Luego vuelve aquí y pulsa «Buscar copias»."],
     "Si marcas «Cifrar copia local», apunta la contraseña: la app te la pedirá. Sin ella no se puede abrir la copia.",
     [("Abrir Dispositivos Apple", "apple"), ("Buscar copias", "refresh")]),
    ("iPhone", "cifrada", "Copias cifradas y contraseña",
     "Una copia cifrada guarda más datos (contraseñas, salud…) y está protegida con la contraseña que elegiste "
     "en Dispositivos Apple o iTunes.",
     ["En la lista de copias verás la etiqueta «Cifrada».",
      "Escribe la contraseña en «Contraseña de la copia» antes de exportar o de ver las conversaciones.",
      "La contraseña solo se usa en este PC para abrir la copia; no se guarda ni se envía a ningún sitio."],
     "Si no recuerdas la contraseña, no hay forma de abrir esa copia. Puedes quitar el cifrado en el iPhone "
     "(Ajustes › General › Transferir o restablecer › Restablecer ajustes) y hacer una copia nueva.",
     []),
    ("iPhone", "exportar", "Exportar fotos, vídeos y chats",
     "Saca de la copia lo que elijas y lo guarda en carpetas normales en tu Escritorio.",
     ["Elige la copia en la lista (la más reciente sale arriba).",
      "Marca lo que quieres guardar: fotos, vídeos, audios, documentos o stickers.",
      "«Una carpeta por chat» separa todo por conversación (Mamá, Familia…).",
      "«Guardar las conversaciones en texto» crea un chat.txt en cada carpeta.",
      "Pulsa «Exportar datos seleccionados». Cada archivo lleva la fecha del mensaje en el nombre."],
     "Solo está lo que el iPhone tenía descargado. Las fotos antiguas que en WhatsApp salen borrosas no están "
     "en la copia.",
     [("Ir a Exportar", "export")]),
    ("iPhone", "visor", "Ver conversaciones y audios",
     "En la pestaña «Ver conversaciones» puedes leer tus chats como en WhatsApp, sin tocar el iPhone.",
     ["A la izquierda tienes todos los chats. Escribe en el buscador y pulsa Intro para buscar en los mensajes.",
      "Haz clic en una foto o un vídeo para verlo a tamaño completo.",
      "Los audios suenan dentro de la app: ▶ para reproducir, ❚❚ para pausar, y pulsa la barra para saltar.",
      "«Solo multimedia» deja solo fotos, vídeos, audios y documentos.",
      "«Exportar este chat» guarda solo esa conversación.",
      "Al principio se ven los últimos 150 mensajes; «Cargar mensajes anteriores» trae más."],
     None,
     [("Ver conversaciones", "viewer")]),
    ("Android", "usb", "Conectar el móvil Android",
     "En Android no hace falta copia de seguridad: la app copia directamente la carpeta de WhatsApp del móvil.",
     ["Conecta el móvil con el cable USB y desbloquéalo.",
      "Baja la barra de notificaciones, toca la notificación del USB y elige «Transferencia de archivos».",
      "La app lo detecta sola y cuenta cuántas fotos, vídeos y audios hay.",
      "Si tu móvil aparece como una unidad (E:, F:…), usa «Elegir carpeta…»."],
     "En Android no se puede separar por chat ni ver las conversaciones: WhatsApp no guarda de qué chat es "
     "cada archivo y los mensajes están cifrados en el móvil.",
     [("Ir a Exportar", "a_export")]),
    ("Android", "orden", "Cómo se ordenan los archivos",
     "Todo se guarda en la carpeta que elijas, ordenado por tipo, año y mes, con el nombre original de WhatsApp.",
     ["Fotos\\2026\\12 - Diciembre\\IMG-20261215-WA0003.jpg",
      "Lo que enviaste tú va en una subcarpeta «Enviados» (si marcas «Incluir lo que yo envié»).",
      "Con «Desde / hasta» copias solo un rango de fechas (escríbelas como 15/12/2026).",
      "Con «No repetir lo ya copiado» la siguiente vez solo se copia lo nuevo."],
     None, []),
    ("Otros·iPhone", "privacidad", "Privacidad y seguridad",
     "Todo pasa dentro de tu PC.",
     ["La app solo lee: no cambia nada en el iPhone ni en la copia de seguridad.",
      "No envía nada a internet." + ("" if FROZEN else " Solo se conecta para instalar componentes la primera vez."),
      "El número de serie del iPhone está oculto hasta que pulsas «Mostrar»."],
     None, []),
    ("Otros·Android", "a_privacidad", "Privacidad y seguridad",
     "Todo pasa dentro de tu PC.",
     ["La app solo copia archivos del móvil al PC: no borra ni cambia nada en el móvil.",
      "No envía nada a internet." + ("" if FROZEN else " Solo se conecta para instalar componentes la primera vez."),
      "Lo que ya copiaste se apunta en un archivo oculto de la carpeta de destino, para no repetirlo."],
     None, []),
]

HELP_FAQ = [
    ("No aparece mi copia del iPhone",
     "Comprueba que la copia terminó en Dispositivos Apple. Si la guardaste en otra carpeta, usa «Elegir carpeta…» "
     "y elige la carpeta que contiene Manifest.db.", "iPhone"),
    ("«Contraseña incorrecta»",
     "Es la contraseña de la copia (la que pusiste al marcar «Cifrar copia local»), no la del iPhone ni la de "
     "tu Apple ID.", "iPhone"),
    ("Faltan fotos o vídeos antiguos",
     "WhatsApp solo guarda en el iPhone lo que se ha descargado. Lo que en el chat sale borroso no está en la copia.", "iPhone"),
    ("Un audio no suena",
     "Si no se puede reproducir dentro de la app, se abre con el reproductor de Windows." if FROZEN else
     "Cierra la app y ábrela con Iniciar.bat para que instale el componente de audio. Si aun así no suena, "
     "se abrirá con el reproductor de Windows.", "iPhone"),
    ("No detecta mi Android",
     "Desbloquéalo y elige «Transferencia de archivos» (no «Solo carga»). Prueba otro cable o puerto USB y pulsa "
     "«Buscar de nuevo».", "Android"),
    ("La capacidad del iPhone no aparece",
     "Solo se muestra con el iPhone conectado por cable, desbloqueado y con «Confiar» aceptado.", "iPhone"),
    ("La rueda del ratón no desplaza",
     "Pon el ratón encima de la lista de chats o de la conversación que quieres mover.", "iPhone"),
]


def _run_hidden(cmd, timeout=60):
    import subprocess
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          creationflags=flags, encoding="utf-8", errors="replace")


def detect_apple_app():
    """Devuelve {'found': bool, 'name': str, 'appid': str|None, 'exe': str|None}.
    En sistemas que no son Windows devuelve found=True (no aplica)."""
    if os.name != "nt":
        return {"found": True, "name": "", "appid": None, "exe": None}
    # 1) Apps del menú Inicio (Dispositivos Apple o iTunes de la Store)
    try:
        ps = ("Get-StartApps | Where-Object { $_.Name -match 'Apple Devices|Dispositivos Apple|iTunes' } | "
              "ForEach-Object { $_.Name + '|' + $_.AppID }")
        r = _run_hidden(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], timeout=30)
        apps = [line.split("|", 1) for line in r.stdout.splitlines() if "|" in line]
        apps.sort(key=lambda a: 0 if re.search("Devices|Dispositivos", a[0]) else 1)
        if apps:
            return {"found": True, "name": apps[0][0].strip(), "appid": apps[0][1].strip(), "exe": None}
    except Exception:
        pass
    # 2) iTunes clásico
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                 os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        exe = os.path.join(base, "iTunes", "iTunes.exe")
        if os.path.isfile(exe):
            return {"found": True, "name": "iTunes", "appid": None, "exe": exe}
    return {"found": False, "name": "", "appid": None, "exe": None}


def launch_apple_app(info):
    import subprocess
    if info.get("appid"):
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + info["appid"]])
    elif info.get("exe"):
        subprocess.Popen([info["exe"]])
    else:
        open_store_page()


def open_store_page():
    try:
        os.startfile(f"ms-windows-store://pdp/?productid={APPLE_DEVICES_STORE_ID}")
    except Exception:
        import webbrowser
        webbrowser.open(f"https://apps.microsoft.com/detail/{APPLE_DEVICES_STORE_ID}")


def install_apple_devices():
    """Instala 'Dispositivos Apple' con winget. Devuelve (ok, mensaje)."""
    try:
        r = _run_hidden(["winget", "install", "--id", APPLE_DEVICES_STORE_ID, "--source", "msstore",
                         "--accept-package-agreements", "--accept-source-agreements",
                         "--disable-interactivity"], timeout=45 * 60)
    except FileNotFoundError:
        return False, "nowinget"
    except Exception as e:
        return False, str(e)
    if r.returncode == 0 or detect_apple_app()["found"]:
        return True, ""
    tail = "\n".join((r.stdout or "").strip().splitlines()[-4:])
    return False, tail or f"winget terminó con código {r.returncode}"


class Cancelled(Exception):
    pass


# Colores del diseño
ACCENT = "#17714B"
ACCENT_DARK = "#0F5236"
ACCENT_SOFT = "#F4FAF7"
ACCENT_TINT = "#E6F2EC"
INK = "#1B2420"
INK_2 = "#3F4B45"
MUTED = "#5E6A64"
LINE = "#E3E7E5"
BORDER = "#DCE1DE"
FIELD = "#C9D0CC"
SIDEBAR = "#F3F5F4"
WHITE = "#FFFFFF"
WARN_FG, WARN_BG = "#8A4B00", "#FFF1DF"
ERROR = "#B42318"

ICON_FONT = "Segoe MDL2 Assets"
ICONS = {"Fotos": "\uE91B", "Videos": "\uE714", "Audios": "\uE720",
         "Documentos": "\uE8A5", "Stickers": "\uE76E"}
CAT_LABEL = {"Fotos": "Fotos", "Videos": "Vídeos", "Audios": "Audios",
             "Documentos": "Documentos", "Stickers": "Stickers"}
STAGES = ["Abriendo la copia", "Leyendo los chats", "Copiando fotos y vídeos",
          "Guardando conversaciones en texto"]
A_STAGES = ["Conectando con el móvil", "Contando los archivos", "Copiando al PC", "Terminando"]


def run_gui():
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import ttk, filedialog, messagebox

    try:  # nitidez en pantallas con escalado (Windows)
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root = tk.Tk()
    root.withdraw()            # la ventana se enseña ya montada; mientras, la pantalla de carga
    splash = Splash(root)
    splash.step(0.05, "Iniciando…")
    setup_logging()
    ui = L("clic")
    app_log(f"=== Inicio · {'exe' if FROZEN else 'python'} · Python {sys.version.split()[0]} · "
            f"Tk {root.tk.call('info', 'patchlevel')} · {sys.platform} · log en {log_path()}")
    root.title("SalvaChats · iPhone")
    # tamaño según la escala de pantalla de Windows (125 %, 150 %...)
    scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
    root.minsize(min(int(900 * scale), root.winfo_screenwidth() - 40),
                 min(int(700 * scale), root.winfo_screenheight() - 80))
    root.configure(bg=WHITE)
    try:  # icono de la ventana (también dentro del .exe)
        here = app_dir()
        ico = os.path.join(here, "icono.ico")
        if os.name == "nt" and os.path.isfile(ico):
            root.iconbitmap(default=ico)
        elif os.path.isfile(os.path.join(here, "icono.png")):
            root.iconphoto(True, tk.PhotoImage(file=os.path.join(here, "icono.png")))
    except Exception:
        pass

    fams = set(tkfont.families())
    UI = "Segoe UI" if "Segoe UI" in fams else ("Inter" if "Inter" in fams else "TkDefaultFont")
    has_icons = ICON_FONT in fams

    def F(size, weight="normal"):
        return (UI, size, weight)

    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Wa.Horizontal.TProgressbar", troughcolor=LINE, background=ACCENT,
                    bordercolor=LINE, lightcolor=ACCENT, darkcolor=ACCENT, thickness=10)

    # ---------------- estado ----------------
    st = {"backups": [], "sel": None, "extra": [], "running": False,
          "cancel": threading.Event(), "result": None}
    cat_vars = {c: tk.BooleanVar(value=c in ("Fotos", "Videos")) for c in ICONS}
    by_chat_var = tk.BooleanVar(value=True)
    chats_var = tk.BooleanVar(value=True)
    pwd_var = tk.StringVar()
    out_var = tk.StringVar(value=default_output_dir())
    q = queue.Queue()

    # ---------------- utilidades de widgets ----------------
    def button(parent, text, cmd, primary=False, big=False, **kw):
        b = tk.Button(parent, text=text, command=cmd, cursor="hand2", relief="flat" if primary else "solid",
                      bd=0 if primary else 1,
                      font=F(11 if big else 10, "bold" if primary else "normal"),
                      bg=ACCENT if primary else WHITE, fg=WHITE if primary else INK,
                      activebackground=ACCENT_DARK if primary else SIDEBAR,
                      activeforeground=WHITE if primary else INK,
                      highlightthickness=0,
                      highlightbackground=FIELD, highlightcolor=FIELD,
                      padx=26 if big else 14, pady=10 if big else 5, **kw)
        return b

    def bordered(parent, color=BORDER, width=1, bg=WHITE, **kw):
        return tk.Frame(parent, bg=bg, highlightthickness=width,
                        highlightbackground=color, highlightcolor=color, **kw)

    def set_border(frame, color, width):
        frame.configure(highlightbackground=color, highlightcolor=color, highlightthickness=width)

    def bind_click(widget, fn):
        widget.bind("<Button-1>", lambda e: fn())
        widget.configure(cursor="hand2")
        for c in widget.winfo_children():
            bind_click(c, fn)

    def set_bg(widget, color):
        try:
            widget.configure(bg=color)
        except tk.TclError:
            pass
        for c in widget.winfo_children():
            if getattr(c, "_keep_bg", False):
                continue
            set_bg(c, color)

    def circle(parent, bg, kind, num=None, size=26):
        """kind: active | todo | done | current"""
        c = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0)
        c._keep_bg = False
        draw_circle(c, kind, num, size)
        return c

    def draw_circle(c, kind, num=None, size=26):
        c.delete("all")
        p = 2
        if kind in ("active", "done"):
            c.create_oval(p, p, size - p, size - p, fill=ACCENT, outline=ACCENT)
            if kind == "done":
                m = size / 2
                c.create_line(m - 5, m, m - 1, m + 4, m + 6, m - 4, fill=WHITE, width=2,
                              capstyle="round", joinstyle="round")
            elif num is not None:
                c.create_text(size / 2, size / 2, text=str(num), fill=WHITE, font=F(10, "bold"))
        elif kind == "current":
            c.create_oval(p, p, size - p, size - p, outline=ACCENT, width=2)
        else:
            c.create_oval(p, p, size - p, size - p, outline="#9AA59F", width=1.5)
            if num is not None:
                c.create_text(size / 2, size / 2, text=str(num), fill="#4A5650", font=F(10, "bold"))

    logo_cache = {}

    def ios_logo(ios, px):
        size = min((32, 40, 48, 64), key=lambda s_: abs(s_ - px * scale))
        path = ios_logo_path(ios, size)
        if not path:
            return None
        if path not in logo_cache:
            try:
                logo_cache[path] = tk.PhotoImage(file=path)
            except tk.TclError:
                logo_cache[path] = None
        return logo_cache[path]

    tabbar = tk.Frame(root, bg=WHITE)
    tabbar.pack(fill="x")
    tk.Frame(root, bg=LINE, height=1).pack(fill="x")
    pages = tk.Frame(root, bg=WHITE)
    pages.pack(fill="both", expand=True)

    splash.step(0.15, "Cargando la pantalla principal…")
    # =====================================================================
    # PANTALLA PRINCIPAL
    # =====================================================================
    main = tk.Frame(pages, bg=WHITE)

    side = tk.Frame(main, bg=SIDEBAR, width=int(236 * scale), highlightthickness=0)
    side.pack(side="left", fill="y")
    side.pack_propagate(False)
    tk.Frame(main, bg=LINE, width=1).pack(side="left", fill="y")
    tk.Label(side, text="PASOS", bg=SIDEBAR, fg=MUTED, font=F(8, "bold")).pack(anchor="w", padx=20, pady=(28, 10))

    step_widgets = []
    for i, (t, sub) in enumerate((("Elegir la copia", "del iPhone en este PC"),
                                  ("Qué guardar", "fotos, vídeos y más"),
                                  ("Guardar", "en tu Escritorio")), start=1):
        row = tk.Frame(side, bg=SIDEBAR, padx=12, pady=10)
        row.pack(fill="x", padx=10, pady=2)
        cv = circle(row, SIDEBAR, "todo", i)
        cv.pack(side="left", anchor="n")
        txt = tk.Frame(row, bg=SIDEBAR)
        txt.pack(side="left", padx=(12, 0))
        tk.Label(txt, text=t, bg=SIDEBAR, fg=INK, font=F(10, "bold")).pack(anchor="w")
        tk.Label(txt, text=sub, bg=SIDEBAR, fg=MUTED, font=F(9)).pack(anchor="w")
        step_widgets.append((row, cv, i))

    def set_step(active):
        for row, cv, i in step_widgets:
            bg = WHITE if i == active else SIDEBAR
            set_bg(row, bg)
            draw_circle(cv, "active" if i <= active else "todo", i)

    tip = tk.Label(side, text="Solo lee la copia. No cambia nada en tu iPhone.", bg=ACCENT_TINT,
                   fg="#4A5650", font=F(9), wraplength=int(170 * scale), justify="left", padx=12, pady=10)
    tip.pack(side="bottom", fill="x", padx=20, pady=20)

    dev = bordered(side, LINE, bg=WHITE, padx=14, pady=12)
    tk.Label(dev, text="COPIA SELECCIONADA", bg=WHITE, fg=MUTED, font=F(8, "bold")).pack(anchor="w")
    PW, PH = 80, 136
    phone = tk.Canvas(dev, width=PW, height=PH, bg=WHITE, highlightthickness=0)
    phone.pack(pady=(8, 8))
    phone_img = {}

    def rrect(c, x0, y0, x1, y1, r, **kw):
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
               x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        return c.create_polygon(pts, smooth=True, **kw)

    def draw_phone(b):
        """Dibujo del iPhone según su familia y fondo según su versión de iOS."""
        phone.delete("all")
        front, size, frame = phone_style(b.model)
        w, h = {"small": (50, 104), "mini": (54, 112), "big": (66, 132), "std": (60, 124)}[size]
        if front == "home":
            w, h = w + 2, h + 6
        x0, y0 = (PW - w) // 2, (PH - h) // 2
        x1, y1 = x0 + w, y0 + h
        btn = "#8C9095"
        phone.create_rectangle(x0 - 2, y0 + h * .2, x0, y0 + h * .28, fill=btn, outline="")
        phone.create_rectangle(x0 - 2, y0 + h * .33, x0, y0 + h * .45, fill=btn, outline="")
        phone.create_rectangle(x1, y0 + h * .3, x1 + 2, y0 + h * .46, fill=btn, outline="")
        r = 9 if front == "home" else 13
        rrect(phone, x0, y0, x1, y1, r, fill=frame, outline="")
        bez = "#F2F3F4" if front == "home" else "#0E1011"
        rrect(phone, x0 + 2, y0 + 2, x1 - 2, y1 - 2, r - 2, fill=bez, outline="")
        if front == "home":
            sx0, sy0, sx1, sy1, sr = x0 + 4, y0 + 17, x1 - 4, y1 - 17, 0
        else:
            sx0, sy0, sx1, sy1, sr = x0 + 4, y0 + 4, x1 - 4, y1 - 4, 9
        sw, sh = int(sx1 - sx0), int(sy1 - sy0)
        img = tk.PhotoImage(width=sw, height=sh)
        img.put(wallpaper_rows(sw, sh, b.ios, sr, bez))
        phone_img["img"] = img  # que no lo borre el recolector
        phone.create_image(sx0, sy0, image=img, anchor="nw")
        cx = (x0 + x1) / 2
        if front == "home":
            phone.create_oval(cx - 6, y1 - 14, cx + 6, y1 - 2 - 1, outline="#B9BCC0", width=1.2)
            phone.create_line(cx - 7, y0 + 9, cx + 7, y0 + 9, fill="#B9BCC0", width=2, capstyle="round")
        elif front == "notch":
            nw = sw * .46
            rrect(phone, cx - nw / 2, sy0 - 2, cx + nw / 2, sy0 + 7, 4, fill="#0E1011", outline="")
        else:
            rrect(phone, cx - 9, sy0 + 4, cx + 9, sy0 + 10, 3, fill="#0E1011", outline="")
        # hora como en la pantalla de bloqueo
        light = ios_wallpaper(b.ios)[0].lower() > "#80"
        phone.create_text(cx, sy0 + sh * .24, text="9:41", fill="#1B2420" if light else WHITE,
                          font=(UI, 11, "bold"))

    dev_vals = {}
    dev_rows = {}
    for key, label in (("model", "Modelo"), ("cap", "Capacidad"), ("ios", "Versión de iOS"),
                       ("serial", "Nº de serie")):
        f = tk.Frame(dev, bg=WHITE)
        f.pack(fill="x", pady=(0, 6))
        dev_rows[key] = f
        tk.Label(f, text=label, bg=WHITE, fg=MUTED, font=F(8)).pack(anchor="w")
        line = tk.Frame(f, bg=WHITE)
        line.pack(fill="x")
        if key == "ios":
            ios_icon = tk.Label(line, bg=WHITE, bd=0)
            ios_icon.pack(side="left", padx=(0, 8))
        v = tk.Label(line, text="", bg=WHITE, fg=INK, font=("Consolas", 10, "bold") if key == "serial" else F(10, "bold"),
                     wraplength=int(170 * scale), justify="left")
        v.pack(side="left")
        dev_vals[key] = v
        if key == "serial":
            serial_btn = tk.Label(line, text="Mostrar", bg=WHITE, fg=ACCENT, font=(UI, 9, "underline"),
                                  cursor="hand2")
            serial_btn.pack(side="right")

    def paint_serial():
        b = st.get("dev_b")
        if not b or not b.serial:
            dev_vals["serial"].configure(text="—")
            serial_btn.pack_forget()
            return
        shown = st.get("serial_shown", False)
        dev_vals["serial"].configure(text=b.serial if shown else "•" * min(len(b.serial), 10))
        serial_btn.configure(text="Ocultar" if shown else "Mostrar")
        serial_btn.pack(side="right")

    def toggle_serial(_e=None):
        st["serial_shown"] = not st.get("serial_shown", False)
        paint_serial()
    serial_btn.bind("<Button-1>", toggle_serial)

    def show_device(b):
        if not b:
            dev.pack_forget()
            return
        if st.get("dev_b") is not b:
            st["dev_b"] = b
            st["serial_shown"] = False   # al cambiar de copia, el nº de serie vuelve a ocultarse
            draw_phone(b)
        dev_vals["model"].configure(text=b.model)
        if b.capacity:   # solo con el iPhone conectado
            dev_vals["cap"].configure(text=b.capacity)
            dev_rows["cap"].pack(fill="x", pady=(0, 6), after=dev_rows["model"])
        else:
            dev_rows["cap"].pack_forget()
        dev_vals["ios"].configure(text=f"iOS {b.ios}" if b.ios else "—")
        lg = ios_logo(b.ios, 32)
        if lg:
            ios_icon.configure(image=lg)
            ios_icon.pack(side="left", padx=(0, 8), before=dev_vals["ios"])
        else:
            ios_icon.pack_forget()
        paint_serial()
        dev.pack(fill="x", padx=20, pady=(14, 0))

    def poll_once():
        b = st["backups"][st["sel"]] if st["sel"] is not None and st["backups"] else None
        if b is not None and not st.get("cap_busy"):
            st["cap_busy"] = True
            udid = b.udid or os.path.basename(os.path.normpath(b.path))

            def work():
                try:
                    q.put(("cap", (b, connected_capacity(udid))))
                finally:
                    st["cap_busy"] = False
            threading.Thread(target=work, daemon=True).start()

    def poll_capacity():
        """Cada 5 s mira si el iPhone de la copia elegida está conectado.
        Solo entonces se muestra la capacidad; si se desconecta, se quita."""
        if not st["running"]:
            poll_once()
        root.after(5000, poll_capacity)

    content = tk.Frame(main, bg=WHITE, padx=32, pady=24)
    content.pack(side="left", fill="both", expand=True)

    # --- 1. copia ---
    banner = tk.Frame(content, bg=WARN_BG, padx=14, pady=10)
    h1 = tk.Frame(content, bg=WHITE)
    h1.pack(fill="x")
    tk.Label(h1, text="1 · Copia de seguridad del iPhone", bg=WHITE, fg=INK, font=F(14, "bold")).pack(side="left")
    btn_pick = button(h1, "Elegir carpeta…", lambda: pick_backup())
    btn_pick.pack(side="right")
    button(h1, "Buscar copias", lambda: refresh()).pack(side="right", padx=8)

    cards_box = tk.Frame(content, bg=WHITE)
    cards_box.pack(fill="x", pady=(12, 0))

    pwd_row = tk.Frame(content, bg=WHITE)
    pwd_row.pack(fill="x", pady=(10, 0))
    pwd_inner = tk.Frame(pwd_row, bg=WHITE)
    tk.Label(pwd_inner, text="Contraseña de la copia", bg=WHITE, fg=INK_2, font=F(10)).pack(side="left")
    pwd_entry = tk.Entry(pwd_inner, textvariable=pwd_var, show="•", width=26, relief="flat", font=F(11),
                         highlightthickness=1, highlightbackground=FIELD, highlightcolor=ACCENT)
    pwd_entry.pack(side="left", padx=12, ipady=5)
    howto = tk.Label(pwd_row, text="¿No ves tu copia? Cómo crearla", bg=WHITE, fg=ACCENT,
                     font=(UI, 10, "underline"), cursor="hand2")
    howto.pack(side="right")
    howto.bind("<Button-1>", lambda e: how_to())

    tk.Frame(content, bg=LINE, height=1).pack(fill="x", pady=18)

    # --- 2. qué guardar ---
    tk.Label(content, text="2 · Qué guardar", bg=WHITE, fg=INK, font=F(14, "bold")).pack(anchor="w")
    tiles = tk.Frame(content, bg=WHITE)
    tiles.pack(fill="x", pady=(12, 0))
    tile_widgets = {}
    for i, cat in enumerate(ICONS):
        tiles.columnconfigure(i, weight=1, uniform="t")
        t = bordered(tiles, height=78)
        t.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 5, 0 if i == len(ICONS) - 1 else 5))
        t.pack_propagate(False)
        inner = tk.Frame(t, bg=WHITE)
        inner.place(relx=0.5, rely=0.5, anchor="center")
        ic = tk.Label(inner, text=ICONS[cat] if has_icons else "", bg=WHITE, fg="#6B7771",
                      font=(ICON_FONT, 16) if has_icons else F(4))
        ic.pack()
        lb = tk.Label(inner, text=CAT_LABEL[cat], bg=WHITE, fg=INK_2, font=F(10))
        lb.pack(pady=(4, 0))
        tile_widgets[cat] = (t, ic, lb)
        bind_click(t, lambda c=cat: (cat_vars[c].set(not cat_vars[c].get()), paint_tiles()))

    def paint_tiles():
        for cat, (t, ic, lb) in tile_widgets.items():
            on = cat_vars[cat].get()
            set_border(t, ACCENT if on else BORDER, 2 if on else 1)
            set_bg(t, ACCENT_SOFT if on else WHITE)
            ic.configure(fg=ACCENT if on else "#6B7771")
            lb.configure(text=CAT_LABEL[cat] + (" ✓" if on else ""), fg=INK if on else INK_2,
                         font=F(10, "bold" if on else "normal"))
        update_summary()

    opts = tk.Frame(content, bg=WHITE)
    opts.pack(fill="x", pady=(12, 0))
    for txt, var in (("Una carpeta por chat", by_chat_var), ("Guardar las conversaciones en texto", chats_var)):
        tk.Checkbutton(opts, text=txt, variable=var, bg=WHITE, fg=INK, activebackground=WHITE,
                       selectcolor=WHITE, font=F(10), command=lambda: update_summary(), bd=0, highlightthickness=0,
                       cursor="hand2").pack(side="left", padx=(0, 24))

    dest = tk.Frame(content, bg=WHITE)
    dest.pack(fill="x", pady=(12, 0))
    tk.Label(dest, text="Guardar en", bg=WHITE, fg=INK_2, font=F(10)).pack(side="left")
    tk.Entry(dest, textvariable=out_var, relief="flat", font=F(10), fg=INK_2, highlightthickness=1,
             highlightbackground=FIELD, highlightcolor=ACCENT).pack(side="left", fill="x", expand=True, padx=10, ipady=6)
    button(dest, "Cambiar…", lambda: pick_out()).pack(side="left")

    # --- pie ---
    foot = tk.Frame(content, bg=WHITE)
    foot.pack(side="bottom", fill="x")
    tk.Frame(foot, bg=LINE, height=1).pack(fill="x", pady=(0, 14))
    summary = tk.Label(foot, text="", bg=WHITE, fg="#4A5650", font=F(10), wraplength=380, justify="left")
    summary.pack(side="left")
    go_btn = button(foot, "Exportar datos seleccionados", lambda: start(), primary=True, big=True)
    go_btn.pack(side="right")

    def update_summary():
        cats = [CAT_LABEL[c].lower() for c in ICONS if cat_vars[c].get()]
        if not cats and not chats_var.get():
            summary.configure(text="Marca al menos una cosa que guardar.", fg=ERROR)
            return
        what = (", ".join(cats[:-1]) + " y " + cats[-1]) if len(cats) > 1 else (cats[0] if cats else "")
        if what:
            txt = f"Se guardarán {what} de todos los chats"
            txt += " y las conversaciones en texto." if chats_var.get() else "."
        else:
            txt = "Se guardarán solo las conversaciones en texto."
        summary.configure(text=txt[0].upper() + txt[1:], fg="#4A5650")

    # --- tarjetas de copias ---
    def render_cards():
        for w in cards_box.winfo_children():
            w.destroy()
        bks = st["backups"]
        if not bks:
            box = bordered(cards_box, bg=SIDEBAR, padx=16, pady=14)
            box.pack(fill="x")
            tk.Label(box, text="No se ha encontrado ninguna copia del iPhone en este PC.", bg=SIDEBAR,
                     fg=INK, font=F(10, "bold")).pack(anchor="w")
            tk.Label(box, text="Pulsa «¿No ves tu copia? Cómo crearla» y sigue los pasos, o «Elegir carpeta…» "
                     "si la tienes en otro sitio.", bg=SIDEBAR, fg=MUTED, font=F(9),
                     wraplength=560, justify="left").pack(anchor="w", pady=(2, 0))
            pwd_inner.pack_forget()
            set_step(1)
            show_device(None)
            return
        for idx, b in enumerate(bks[:4]):
            on = idx == st["sel"]
            card = bordered(cards_box, ACCENT if on else BORDER, 2 if on else 1,
                            bg=ACCENT_SOFT if on else WHITE, padx=14, pady=10)
            card.pack(fill="x", pady=(0, 8))
            bg = ACCENT_SOFT if on else WHITE
            rc = tk.Canvas(card, width=20, height=20, bg=bg, highlightthickness=0)
            if on:
                rc.create_oval(2, 2, 18, 18, outline=ACCENT, width=5)
            else:
                rc.create_oval(2, 2, 18, 18, outline="#9AA59F", width=1.5)
            rc.pack(side="left")
            logo = ios_logo(b.ios, 40)
            if logo:
                tk.Label(card, image=logo, bg=bg, bd=0).pack(side="left", padx=(12, 0))
            else:
                ib = bordered(card, BORDER, bg=WHITE if on else SIDEBAR, width=1)
                ib.pack(side="left", padx=(12, 0))
                ic = tk.Canvas(ib, width=36, height=36, bg=WHITE if on else SIDEBAR, highlightthickness=0)
                ic.create_rectangle(12, 6, 24, 30, outline=INK if on else INK_2, width=1.6)
                ic.create_line(16, 9, 20, 9, fill=INK if on else INK_2, width=1.6)
                ic.pack()
            txt = tk.Frame(card, bg=bg)
            txt.pack(side="left", padx=12, fill="x", expand=True)
            name = tk.Frame(txt, bg=bg)
            name.pack(anchor="w")
            tk.Label(name, text=b.device, bg=bg, fg=INK, font=F(10, "bold")).pack(side="left")
            tk.Label(name, text=" · " + b.model, bg=bg, fg=INK_2, font=F(10)).pack(side="left")
            sub = (f"iOS {b.ios} · " if b.ios else "") + ("Última copia: " if idx == 0 else "Copia: ") + \
                b.date_str.replace(" ", ", ")
            tk.Label(txt, text=sub, bg=bg, fg=MUTED, font=F(9)).pack(anchor="w")
            tk.Label(card, text="Cifrada" if b.encrypted else "Sin cifrar",
                     bg=WARN_BG if b.encrypted else "#EEF1EF", fg=WARN_FG if b.encrypted else INK_2,
                     font=F(9), padx=10, pady=2).pack(side="right")
            bind_click(card, lambda i=idx: select(i))
        if len(bks) > 4:
            tk.Label(cards_box, text=f"Hay {len(bks) - 4} copias más antiguas; usa «Elegir carpeta…» para abrir otra.",
                     bg=WHITE, fg=MUTED, font=F(9)).pack(anchor="w")
        sel = bks[st["sel"]] if st["sel"] is not None else None
        if sel and sel.encrypted:
            pwd_inner.pack(side="left")
        else:
            pwd_inner.pack_forget()
        set_step(2 if sel else 1)
        show_device(sel)
        update_tab_info()

    def select(i):
        st["sel"] = i
        render_cards()
        root.after(10, poll_once)

    def refresh():
        ui.info("Buscar copias")
        st["backups"] = find_backups(st["extra"])
        st["sel"] = 0 if st["backups"] else None
        render_cards()

    def pick_backup():
        d = filedialog.askdirectory(title="Carpeta de la copia (contiene Manifest.db)")
        ui.info(f"Elegir carpeta de copia: {d or '(cancelado)'}")
        if d:
            st["extra"].append(d)
            st["backups"] = find_backups(st["extra"])
            match = [i for i, b in enumerate(st["backups"]) if os.path.normcase(b.path).startswith(os.path.normcase(os.path.normpath(d)))]
            if not match:
                messagebox.showwarning("SalvaChats",
                                       "En esa carpeta no hay una copia del iPhone (falta Manifest.db).")
            st["sel"] = match[0] if match else (0 if st["backups"] else None)
            render_cards()

    def pick_out():
        d = filedialog.askdirectory(title="Elige dónde guardar")
        ui.info(f"Cambiar carpeta de salida: {d or '(cancelado)'}")
        if d:
            out_var.set(os.path.join(os.path.normpath(d), "WhatsApp_iPhone"))

    def how_to():
        info = st.get("apple")
        if info and info["found"] and (info.get("appid") or info.get("exe")):
            txt = HOW_TO_BACKUP.rsplit("\n\n", 1)[0] + f"\n\n¿Abrir {info['name']} ahora?"
            if messagebox.askyesno("Crear copia del iPhone", txt):
                launch_apple_app(info)
        elif info and not info["found"]:
            txt = HOW_TO_BACKUP.rsplit("\n\n", 1)[0] + "\n\n¿Instalar 'Dispositivos Apple' ahora?"
            if messagebox.askyesno("Crear copia del iPhone", txt):
                install_apple()
        elif messagebox.askyesno("Crear copia del iPhone", HOW_TO_BACKUP):
            open_store_page()

    # --- aviso "Dispositivos Apple" ---
    def show_banner(kind, text, btn_text=None, btn_cmd=None):
        for w in banner.winfo_children():
            w.destroy()
        if kind is None:
            banner.pack_forget()
            return
        bg, fg = {"warn": (WARN_BG, WARN_FG), "busy": (ACCENT_TINT, INK_2), "ok": (ACCENT_TINT, ACCENT_DARK),
                  "error": ("#FDECEA", ERROR)}[kind]
        banner.configure(bg=bg)
        tk.Label(banner, text=text, bg=bg, fg=fg, font=F(10), wraplength=470, justify="left").pack(side="left")
        if btn_text:
            button(banner, btn_text, btn_cmd, primary=(kind == "warn")).pack(side="right")
        banner.pack(fill="x", pady=(0, 16), before=h1)

    def check_apple():
        def work():
            info = detect_apple_app()
            q.put(("apple", info))
        threading.Thread(target=work, daemon=True).start()

    def on_apple(info):
        L("apple").info(f"Dispositivos Apple/iTunes: {'encontrado' if info.get('found') else 'no encontrado'} · "
                        f"{info.get('name') or '-'} · appid {'sí' if info.get('appid') else 'no'} · "
                        f"exe {'sí' if info.get('exe') else 'no'}")
        st["apple"] = info
        if info["found"]:
            if banner.winfo_ismapped() and st.get("installed_now"):
                show_banner("ok", f"{info['name'] or 'Dispositivos Apple'} está instalado. Ábrelo, conecta el iPhone "
                            "y haz una copia en «este ordenador».", "Abrir", lambda: launch_apple_app(info))
            else:
                show_banner(None, "")
        else:
            show_banner("warn", "No se ha encontrado «Dispositivos Apple» ni iTunes en este PC. Hace falta para "
                        "conectar el iPhone y crear la copia.", "Instalar ahora", install_apple)

    def install_apple():
        if st.get("installing"):
            return
        st["installing"] = True
        show_banner("busy", "Instalando «Dispositivos Apple» desde Microsoft… puede tardar unos minutos. "
                    "Si Windows te pregunta, acepta.")

        def work():
            ok_, msg = install_apple_devices()
            q.put(("apple_installed", (ok_, msg)))
        threading.Thread(target=work, daemon=True).start()

    def on_installed(ok_, msg):
        st["installing"] = False
        if ok_:
            st["installed_now"] = True
            check_apple()
        elif msg == "nowinget":
            show_banner("error", "No se ha podido instalar automáticamente en este PC. "
                        "Ábrelo en la Microsoft Store e instálalo desde ahí.", "Abrir Store", open_store_page)
        else:
            log(msg)
            show_banner("error", "La instalación no ha terminado bien. Puedes reintentarlo o instalarlo "
                        "desde la Microsoft Store.", "Abrir Store", open_store_page)

    splash.step(0.3, "Preparando la exportación…")
    # =====================================================================
    # PANTALLA DE PROGRESO / TERMINADO
    # =====================================================================
    prog = tk.Frame(pages, bg=SIDEBAR, padx=32, pady=32)
    prog.columnconfigure(0, weight=1, uniform="c")
    prog.columnconfigure(1, weight=1, uniform="c")
    prog.rowconfigure(0, weight=1)

    left = bordered(prog, LINE, bg=WHITE, padx=28, pady=26)
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
    right = bordered(prog, LINE, bg=WHITE, padx=28, pady=26)
    right.grid(row=0, column=1, sticky="nsew", padx=(12, 0))

    tk.Label(left, text="MIENTRAS COPIA", bg=WHITE, fg=MUTED, font=F(8, "bold")).pack(anchor="w")
    p_title = tk.Label(left, text="Guardando tu WhatsApp…", bg=WHITE, fg=INK, font=F(16, "bold"))
    p_title.pack(anchor="w", pady=(14, 16))
    pbar = ttk.Progressbar(left, style="Wa.Horizontal.TProgressbar", mode="determinate", maximum=100)
    pbar.pack(fill="x")
    prow = tk.Frame(left, bg=WHITE)
    prow.pack(fill="x", pady=(6, 16))
    p_stage = tk.Label(prow, text="", bg=WHITE, fg="#4A5650", font=F(10))
    p_stage.pack(side="left")
    p_pct = tk.Label(prow, text="", bg=WHITE, fg="#4A5650", font=F(10))
    p_pct.pack(side="right")

    stage_rows = []
    cur_stages = list(STAGES)
    for name in STAGES:
        r = tk.Frame(left, bg=WHITE)
        r.pack(fill="x", pady=5)
        cv = tk.Canvas(r, width=22, height=22, bg=WHITE, highlightthickness=0)
        cv.pack(side="left")
        lb = tk.Label(r, text=name, bg=WHITE, fg=MUTED, font=F(10))
        lb.pack(side="left", padx=10)
        stage_rows.append((cv, lb))

    p_error = tk.Label(left, text="", bg=WHITE, fg=ERROR, font=F(10), wraplength=360, justify="left")
    p_error.pack(anchor="w", pady=(12, 0))

    lbot = tk.Frame(left, bg=WHITE)
    lbot.pack(side="bottom", fill="x")
    p_hint = tk.Label(left, text="Puede tardar unos minutos. Puedes seguir usando el PC.", bg=WHITE,
                      fg="#4A5650", font=F(10), wraplength=380, justify="left")
    p_hint.pack(side="bottom", anchor="w", pady=(0, 12))
    cancel_btn = button(lbot, "Cancelar", lambda: cancel())
    cancel_btn.pack(side="left")
    back_err_btn = button(lbot, "Volver al inicio", lambda: show_main())
    details_lbl = tk.Label(lbot, text="Ver detalles", bg=WHITE, fg=ACCENT, font=(UI, 10, "underline"),
                           cursor="hand2")
    details_lbl.pack(side="right")

    logwin = {"w": None, "lines": []}

    def show_details():
        if logwin["w"] and logwin["w"].winfo_exists():
            logwin["w"].lift()
            return
        w = tk.Toplevel(root)
        w.title("Detalles")
        w.geometry("640x380")
        t = tk.Text(w, wrap="word", font=("Consolas", 9), relief="flat", padx=10, pady=10)
        t.pack(fill="both", expand=True)
        t.insert("end", "\n".join(logwin["lines"]))
        t.see("end")
        logwin["w"], logwin["t"] = w, t
    details_lbl.bind("<Button-1>", lambda e: show_details())

    def log(msg):
        logwin["lines"].append(msg)
        if logwin["w"] and logwin["w"].winfo_exists():
            logwin["t"].insert("end", "\n" + msg)
            logwin["t"].see("end")

    # --- tarjeta derecha ---
    tk.Label(right, text="AL TERMINAR", bg=WHITE, fg=MUTED, font=F(8, "bold")).pack(anchor="w")
    r_wait = tk.Label(right, text="Cuando termine verás aquí dónde está todo.", bg=WHITE, fg=MUTED,
                      font=F(10), wraplength=360, justify="left")
    r_done = tk.Frame(right, bg=WHITE)
    hd = tk.Frame(r_done, bg=WHITE)
    hd.pack(anchor="w", pady=(14, 14))
    ok = tk.Canvas(hd, width=44, height=44, bg=WHITE, highlightthickness=0)
    ok.create_oval(0, 0, 44, 44, fill=ACCENT_TINT, outline=ACCENT_TINT)
    ok.create_line(13, 22, 19, 28, 31, 16, fill=ACCENT, width=3, capstyle="round", joinstyle="round")
    ok.pack(side="left")
    tk.Label(hd, text="¡Listo!", bg=WHITE, fg=INK, font=F(16, "bold")).pack(side="left", padx=14)
    r_desc = tk.Label(r_done, text="", bg=WHITE, fg=INK_2, font=F(10), wraplength=380, justify="left")
    r_desc.pack(anchor="w")
    r_tree = bordered(r_done, LINE, bg="#FAFBFA", padx=16, pady=12)
    r_tree.pack(fill="x", pady=(16, 0))
    rbot = tk.Frame(right, bg=WHITE)
    button(rbot, "Abrir carpeta", lambda: open_out(), primary=True, big=True).pack(side="left")
    button(rbot, "Volver al inicio", lambda: show_main(), big=True).pack(side="left", padx=10)

    def open_out():
        try:
            os.startfile((st.get("result") or {}).get("out") or out_var.get())
        except Exception:
            pass

    def paint_stages(current, failed=False):
        for i, (cv, lb) in enumerate(stage_rows):
            if i < current:
                draw_circle(cv, "done", size=22)
                lb.configure(fg=INK, font=F(10))
            elif i == current and not failed:
                draw_circle(cv, "current", size=22)
                lb.configure(fg=INK, font=F(10, "bold"))
            else:
                draw_circle(cv, "todo", size=22)
                lb.configure(fg=MUTED, font=F(10))
        if current < len(cur_stages):
            p_stage.configure(text=cur_stages[current])

    def fill_result(res):
        for w in r_tree.winfo_children():
            w.destroy()
        out = res["out"]
        counts = res.get("counts", {})
        SING = {"Fotos": "foto", "Videos": "vídeo", "Audios": "audio", "Documentos": "documento", "Stickers": "sticker"}
        parts = [f"{v} {CAT_LABEL.get(k, k).lower() if v != 1 else SING.get(k, k)}" for k, v in sorted(counts.items())]
        txt = ("Se han guardado " + ", ".join(parts) if parts else "No había multimedia que guardar")
        if res.get("chats"):
            txt += f" y {res['chats']} " + ("conversación" if res["chats"] == 1 else "conversaciones")
        if res.get("android"):
            if not parts:
                txt = "No había archivos nuevos que copiar"
            if res.get("skipped"):
                txt += f". {res['skipped']} ya estaban copiados de antes y se han saltado"
            if res.get("errors"):
                txt += f". {res['errors']} no se han podido copiar (mira «Ver detalles»)"
        txt += ".\n" + out
        r_desc.configure(text=txt)
        tk.Label(r_tree, text=os.path.basename(out) or out, bg="#FAFBFA", fg=INK, font=F(10, "bold")).pack(anchor="w")
        try:
            subs = sorted(d for d in os.listdir(out) if os.path.isdir(os.path.join(out, d)) and not d.startswith("_"))
        except OSError:
            subs = []
        for d in subs[:5]:
            tk.Label(r_tree, text=d, bg="#FAFBFA", fg=INK, font=F(10)).pack(anchor="w", padx=(18, 0), pady=(4, 0))
            try:
                inside = sorted(os.listdir(os.path.join(out, d)))
            except OSError:
                inside = []
            if inside:
                tk.Label(r_tree, text=" · ".join(inside[:4]), bg="#FAFBFA", fg="#4A5650",
                         font=F(9)).pack(anchor="w", padx=(36, 0))
        if len(subs) > 5:
            tk.Label(r_tree, text=f"… y {len(subs) - 5} más", bg="#FAFBFA", fg="#4A5650",
                     font=F(9)).pack(anchor="w", padx=(18, 0), pady=(4, 0))

    splash.step(0.4, "Preparando el visor de conversaciones…")
    # =====================================================================
    # VER CONVERSACIONES
    # =====================================================================
    CHAT_BG = "#EFEAE2"
    ME_BG = "#D9FDD3"
    AVATAR_COLORS = ("#C2410C", "#3A6EA5", "#5B3FA8", "#B83280", "#17714B", "#8A4B00", "#4A5650", "#1F5FBF")
    try:
        from PIL import Image, ImageTk  # miniaturas de fotos
    except Exception:
        Image = ImageTk = None

    vjobs = queue.Queue()
    vs = {"data": None, "path": None, "chats": [], "sel": None, "limit": 150, "only_media": False,
          "filter": None, "imgs": {}, "widgets": {}, "wid": 0, "opening": False,
          "audios": {}, "playing": None, "ff_warned": False}

    vlg = L("visor")

    def viewer_worker():
        """Hilo único que habla con la copia (sqlite no se comparte entre hilos)."""
        while True:
            job = vjobs.get()
            if job is None:
                break
            kind = job[0]
            t0 = time.time()
            try:
                if kind == "open":
                    _, path, pwd = job
                    if vs["data"]:
                        vs["data"].close()
                        vs["data"] = None
                    vlg.info(f"Abrir copia para el visor: {os.path.basename(path)[:8]}… · "
                             f"contraseña {'sí' if pwd else 'no'}")
                    d = ViewerData(path, pwd)
                    vs["data"] = d
                    chats_ = d.chats()
                    vlg.info(f"{len(chats_)} chats leídos en {time.time() - t0:.2f} s")
                    q.put(("v_chats", (path, chats_)))
                elif kind == "msgs":
                    _, pk, limit, only = job
                    d = vs["data"]
                    msgs, more = d.messages(pk, limit, only)
                    vlg.info(f"Chat {pk}: {len(msgs)} mensajes (límite {limit}, solo multimedia {only}, "
                             f"hay más {more}) en {time.time() - t0:.2f} s")
                    q.put(("v_msgs", (pk, msgs, more, d.stats(pk))))
                elif kind == "search":
                    res_ = vs["data"].search(job[1])
                    vlg.info(f"Búsqueda: {len(res_) if hasattr(res_, '__len__') else '?'} resultados "
                             f"en {time.time() - t0:.2f} s")
                    q.put(("v_search", (job[1], res_)))
                elif kind == "thumb":
                    _, wid, mpath, tw, th, gen = job
                    if gen != vs.get("gen"):
                        continue          # pedida para un chat que ya no se está viendo
                    img = None
                    p = vs["data"].thumb_file(mpath)
                    if p and Image is not None:
                        try:
                            with Image.open(p) as im:
                                im.draft("RGB", (tw, th))     # JPEG: decodifica ya reducida
                                im.thumbnail((tw, th))
                                img = im.convert("RGB") if im.mode not in ("RGB", "RGBA") else im.copy()
                        except Exception as ex_:
                            vlg.warning(f"Miniatura fallida {os.path.basename(mpath or '')}: {ex_!r}")
                            img = None
                    elif not p:
                        vlg.info(f"Miniatura sin archivo: {os.path.basename(mpath or '')}")
                    vlg.info(f"Miniatura {os.path.basename(mpath or '')} {tw}×{th} en "
                             f"{(time.time() - t0) * 1000:.0f} ms")
                    q.put(("v_thumb", (wid, img, gen)))
                elif kind == "file":
                    _, mpath, name = job
                    lf_ = vs["data"].local_file(mpath, name)
                    vlg.info(f"Archivo listo para abrir: {lf_} ({time.time() - t0:.2f} s)")
                    q.put(("v_file", lf_))
                elif kind == "audio":
                    _, wid, mpath = job
                    src = vs["data"].local_file(mpath)
                    if "ffmpeg" not in vs:
                        vs["ffmpeg"] = find_ffmpeg()
                    wav, secs = audio_to_wav(src, vs["ffmpeg"])
                    vlg.info(f"Audio {os.path.basename(mpath or '')}: {secs:.0f} s, convertido en "
                             f"{time.time() - t0:.2f} s · ffmpeg {'sí' if vs['ffmpeg'] else 'no'} · "
                             f"wav {'sí' if wav else 'no'}")
                    q.put(("v_audio", (wid, wav, secs, src)))
                elif kind == "close":
                    if vs["data"]:
                        vs["data"].close()
                        vs["data"] = None
            except Exception as e:
                vlg.error(f"Visor, tarea «{kind}» falló:\n" + traceback.format_exc().rstrip())
                q.put(("log", traceback.format_exc()))
                if kind == "open":
                    q.put(("v_fail", str(e)))
                elif kind == "file":
                    q.put(("v_file", None))
                elif kind == "audio":
                    q.put(("v_audio", (job[1], None, 0, None)))

    threading.Thread(target=viewer_worker, daemon=True).start()

    viewer = tk.Frame(pages, bg=WHITE)

    def scroll_area(parent, bg, draw=False):
        """Panel con scroll. draw=True: se dibuja directamente en el lienzo (sin marco interior)."""
        outer = tk.Frame(parent, bg=bg)
        cv = tk.Canvas(outer, bg=bg, highlightthickness=0, bd=0, yscrollincrement=max(1, int(20 * scale)))
        sb = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        scrollables[str(outer)] = cv
        inner = None
        if not draw:
            inner = tk.Frame(cv, bg=bg)
            win = cv.create_window(0, 0, window=inner, anchor="nw")
            inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
            cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
            inner.bind("<Configure>", lambda e: root.after_idle(lambda: wheel_bind(outer)), add="+")
        else:
            root.after_idle(lambda: wheel_bind(outer))

        def grab_wheel(_e):
            # En algunos Windows la rueda va al widget que tiene el foco y no al que está bajo el
            # ratón: al entrar en el panel le damos el foco (salvo si estás escribiendo en un campo).
            try:
                f = root.focus_get()
            except (tk.TclError, KeyError):
                f = None
            if not isinstance(f, tk.Entry):
                cv.focus_set()
        outer.bind("<Enter>", grab_wheel, add="+")
        cv.bind("<Enter>", grab_wheel, add="+")
        return outer, cv, inner

    # Rueda del ratón: desplaza el panel que está debajo del puntero, esté donde esté
    # (encima de una burbuja, de una foto, de la lista de chats...).
    # 1) Cada widget de un panel con scroll lleva su propio enlace, que ya sabe qué panel mover
    #    (no depende de averiguar qué hay debajo del ratón).
    # 2) Un enlace general (bind_all) como respaldo, que busca el panel bajo el puntero.
    # Los primeros eventos se apuntan en log\\app.log para poder diagnosticar.
    scrollables = {}
    wheel_log = {"n": 0}

    def wheel_note(txt):
        wheel_log["n"] += 1
        if wheel_log["n"] <= 40 or (full_log() and wheel_log["n"] % 20 == 0):
            L("rueda").info(txt)

    wheel_acc = {}

    def wheel_amount(e, cv):
        """Cuánto hay que mover (en «líneas» de 20 px). Acumula giros pequeños: ratones de alta
        resolución y paneles táctiles (Tk 9) mandan muchos eventos con poco recorrido."""
        num = getattr(e, "num", None)
        if num == 4:
            return -3
        if num == 5:
            return 3
        try:
            d = int(getattr(e, "delta", 0) or 0)
        except (TypeError, ValueError):
            return 0
        if str(getattr(e, "type", "")) in ("TouchpadScroll", "39") or getattr(e, "_touch", False):
            # Tk 9: el delta lleva X en los 16 bits altos e Y en los bajos (con signo)
            d = d & 0xFFFF
            if d >= 0x8000:
                d -= 0x10000
            d *= 4          # recorrido del panel táctil, en píxeles aprox. -> escala de rueda
        key = str(cv)
        acc = wheel_acc.get(key, 0) + d
        lines = int(acc / 40)          # una muesca normal (120) = 3 líneas
        wheel_acc[key] = acc - lines * 40
        return -lines

    def scroll_canvas(cv, e, how):
        steps = wheel_amount(e, cv)
        try:
            first, last = cv.yview()
            region = [float(v) for v in str(cv.cget("scrollregion")).split()] or [0, 0, 0, 0]
        except (tk.TclError, ValueError):
            return None
        total = (region[3] - region[1]) if len(region) == 4 else 0
        moved = (first, last)
        if steps and total > 0 and not (first <= 0.0 and last >= 1.0):
            inc = max(1, int(20 * scale))
            new_first = min(max(0.0, first + steps * inc / total), max(0.0, 1.0 - (last - first)))
            cv.yview_moveto(new_first)      # moveto funciona igual en Tk 8.6 y Tk 9
            moved = cv.yview()
        wheel_note(f"{how} tipo={getattr(e, 'type', '?')} widget={e.widget} delta={getattr(e, 'delta', '?')} "
                   f"lineas={steps} antes=({first:.3f},{last:.3f}) despues=({moved[0]:.3f},{moved[1]:.3f})")
        return "break"

    def on_wheel(e):
        """Respaldo general: busca el panel con scroll debajo del puntero."""
        w = None
        for getxy in (lambda: (e.x_root, e.y_root), root.winfo_pointerxy):
            try:
                x, y = getxy()
                w = root.winfo_containing(x, y)
            except (tk.TclError, KeyError, TypeError, AttributeError):
                w = None
            if w is not None:
                break
        start = w
        while w is not None:
            cv = scrollables.get(str(w))
            if cv is not None:
                return scroll_canvas(cv, e, "general")
            w = getattr(w, "master", None)
        wheel_note(f"general sin panel: widget={e.widget} bajo_puntero={start}")
        return None
    WHEEL_SEQS = ["<MouseWheel>", "<Button-4>", "<Button-5>"]
    try:   # Tk 9: los paneles táctiles mandan <TouchpadScroll> en vez de <MouseWheel>
        root.bind_all("<TouchpadScroll>", on_wheel, add="+")
        WHEEL_SEQS.append("<TouchpadScroll>")
    except tk.TclError:
        pass
    for seq in WHEEL_SEQS[:3]:
        root.bind_all(seq, on_wheel, add="+")

    def wheel_bind(outer):
        """Enlaza la rueda en el panel y en todos sus widgets interiores."""
        cv = scrollables.get(str(outer))
        if cv is None:
            return
        handler = lambda e, c=cv: scroll_canvas(c, e, "directo")  # noqa: E731
        stack = [outer]
        while stack:
            w = stack.pop()
            for seq in WHEEL_SEQS:
                w.bind(seq, handler)
            stack.extend(w.winfo_children())

    def avatar(parent, name, bg, size=42):
        c = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0)
        col = AVATAR_COLORS[sum(map(ord, name or "?")) % len(AVATAR_COLORS)]
        c.create_oval(1, 1, size - 1, size - 1, fill=col, outline=col)
        ini = (name or "?").strip()[:1].upper() or "?"
        c.create_text(size / 2, size / 2, text=ini, fill=WHITE, font=F(12 if size > 36 else 11, "bold"))
        return c

    # --- columna izquierda: chats ---
    vleft = tk.Frame(viewer, bg=WHITE, width=int(320 * scale))
    vleft.pack(side="left", fill="y")
    vleft.pack_propagate(False)
    tk.Frame(viewer, bg=LINE, width=1).pack(side="left", fill="y")
    sbox = tk.Frame(vleft, bg=WHITE, padx=14, pady=12)
    sbox.pack(fill="x")
    search_var = tk.StringVar()
    search_entry = tk.Entry(sbox, textvariable=search_var, relief="flat", font=F(10), bg="#F7F8F7",
                            highlightthickness=1, highlightbackground=FIELD, highlightcolor=ACCENT)
    search_entry.pack(fill="x", ipady=6)
    search_hint = tk.Label(sbox, text="Buscar chat o mensaje (Intro)", bg=WHITE, fg=MUTED, font=F(8))
    search_hint.pack(anchor="w", pady=(4, 0))
    tk.Frame(vleft, bg=LINE, height=1).pack(fill="x")
    clist_outer, clist_cv, _ = scroll_area(vleft, WHITE, draw=True)
    clist_outer.pack(fill="both", expand=True)

    # --- columna derecha: conversación ---
    vright = tk.Frame(viewer, bg=CHAT_BG)
    vright.pack(side="left", fill="both", expand=True)
    vhead = tk.Frame(vright, bg="#F7F8F7", padx=18, pady=10)
    vhead.pack(fill="x")
    tk.Frame(vright, bg=LINE, height=1).pack(fill="x")
    vhead_av = tk.Frame(vhead, bg="#F7F8F7")
    vhead_av.pack(side="left")
    vhead_txt = tk.Frame(vhead, bg="#F7F8F7")
    vhead_txt.pack(side="left", padx=12, fill="x", expand=True)
    vh_name = tk.Label(vhead_txt, text="", bg="#F7F8F7", fg=INK, font=F(12, "bold"))
    vh_name.pack(anchor="w")
    vh_stats = tk.Label(vhead_txt, text="", bg="#F7F8F7", fg=MUTED, font=F(9))
    vh_stats.pack(anchor="w")
    vh_export = button(vhead, "Exportar este chat", lambda: export_chat(), primary=True)
    vh_media = button(vhead, "Solo multimedia", lambda: toggle_media())
    msgs_outer, msgs_cv, _ = scroll_area(vright, CHAT_BG, draw=True)
    msgs_outer.pack(fill="both", expand=True)

    def head_visible(show):
        for w in (vh_export, vh_media):
            w.pack_forget()
        if show:
            vh_export.pack(side="right")
            vh_media.pack(side="right", padx=8)

    def current_backup():
        return st["backups"][st["sel"]] if st["sel"] is not None and st["backups"] else None

    def open_viewer():
        b = current_backup()
        if not b:
            head_visible(False)
            vh_name.configure(text="")
            vh_stats.configure(text="")
            render_chats([])
            center_note("Primero elige una copia del iPhone en la pestaña «Exportar».")
            return
        if vs["path"] == b.path and (vs["data_ready"] if "data_ready" in vs else False):
            return
        if b.encrypted and not pwd_var.get():
            head_visible(False)
            render_chats([])
            center_note("Esta copia está cifrada.\nEscribe su contraseña en la pestaña «Exportar» y vuelve aquí.")
            return
        if vs["opening"] and vs["path"] == b.path:
            return
        vs.update(path=b.path, opening=True, data_ready=False, sel=None, filter=None)
        head_visible(False)
        vh_name.configure(text="")
        vh_stats.configure(text="")
        render_chats([])
        center_note("Abriendo la copia y leyendo los chats…" +
                    ("\n(Las copias cifradas tardan un poco más.)" if b.encrypted else ""))
        vjobs.put(("open", b.path, pwd_var.get() or None))

    def select_chat(pk):
        vs["sel"] = pk
        vs["limit"] = 150
        render_chats(vs["chats"])
        c = next((c for c in vs["chats"] if c["pk"] == pk), None)
        ui.info(f"Abrir chat «{c['name'] if c else pk}»")
        vs["t_msgs"] = time.time()
        for w in vhead_av.winfo_children():
            w.destroy()
        if c:
            avatar(vhead_av, c["name"], "#F7F8F7", 38).pack()
            vh_name.configure(text=c["name"])
        vh_stats.configure(text="Cargando…")
        head_visible(True)
        center_note("Cargando mensajes…")
        vjobs.put(("msgs", pk, vs["limit"], vs["only_media"]))

    def toggle_media():
        vs["only_media"] = not vs["only_media"]
        ui.info(f"Solo multimedia: {vs['only_media']}")
        vh_media.configure(text="Ver todo" if vs["only_media"] else "Solo multimedia")
        if vs["sel"] is not None:
            vjobs.put(("msgs", vs["sel"], vs["limit"], vs["only_media"]))

    def load_older():
        vs["keep_top"] = True
        vs["limit"] += 150
        ui.info(f"Cargar mensajes anteriores (hasta {vs['limit']})")
        vjobs.put(("msgs", vs["sel"], vs["limit"], vs["only_media"]))

    def do_search(_e=None):
        text = search_var.get().strip()
        if not text or not vs.get("data_ready"):
            vs["filter"] = None
            render_chats(vs["chats"])
            return
        ui.info(f"Buscar en chats ({len(text)} caracteres)")
        vjobs.put(("search", text))
    search_entry.bind("<Return>", do_search)
    search_var.trace_add("write", lambda *a: (vs.update(filter=None), render_chats(vs["chats"]))
                         if not search_var.get().strip() else None)

    def open_media(m):
        if not m["available"]:
            return
        name = m["title"] if m["kind"] == "doc" else None
        ui.info(f"Abrir {m['kind']}: {os.path.basename(m['mpath'] or '')}")
        vjobs.put(("file", m["mpath"], name))

    # --- reproductor de audios ---
    def audio_draw(ent, frac):
        cv, bw, bh = ent["cv"], ent["bw"], ent["bh"]
        cv.delete("all")
        r = max(4, int(6 * scale))
        y = bh // 2
        x0, x1 = r, bw - r
        xf = x0 + (x1 - x0) * max(0.0, min(1.0, frac))
        cv.create_line(x0, y, x1, y, fill="#B9C3BE", width=max(2, int(3 * scale)), capstyle="round")
        cv.create_line(x0, y, xf, y, fill=ACCENT, width=max(2, int(3 * scale)), capstyle="round")
        cv.create_oval(xf - r, y - r, xf + r, y + r, fill=ACCENT, outline="")

    def audio_update(ent):
        p = ent["player"]
        if not p:
            return
        pos = p.position()
        frac = pos / p.length if p.length else 0
        audio_draw(ent, frac)
        ent["lbl"].configure(text=f"{fmt_duration(pos) or '0:00'} / {fmt_duration(p.length) or '0:00'}")
        ent["btn"].configure(text="❚❚" if p.playing else "▶")

    def audio_tick():
        wid = vs["playing"]
        ent = vs["audios"].get(wid)
        if not ent or not ent["player"] or not ent["cv"].winfo_exists():
            return
        audio_update(ent)
        if ent["player"].playing:
            root.after(150, audio_tick)
        else:
            vs["playing"] = None
            if ent["player"].pos == 0:
                audio_draw(ent, 0)
                ent["lbl"].configure(text=f"0:00 / {fmt_duration(ent['player'].length) or '0:00'}")

    def audio_pause_current():
        ent = vs["audios"].get(vs["playing"])
        if ent and ent["player"] and ent["player"].playing:
            ent["player"].pause()
            if ent["cv"].winfo_exists():
                audio_update(ent)
        vs["playing"] = None

    def audio_start(wid, at=None):
        ent = vs["audios"][wid]
        if vs["playing"] != wid:
            audio_pause_current()
        ent["player"].play(at)
        vs["playing"] = wid
        audio_update(ent)
        root.after(150, audio_tick)

    def audio_toggle(wid):
        ent = vs["audios"].get(wid)
        if not ent or not ent["m"]["available"]:
            return
        p = ent["player"]
        ui.info(f"Audio {'pausa' if p and p.playing else 'reproducir'}: {os.path.basename(ent['m']['mpath'] or '')}")
        if p:
            if p.playing:
                p.pause()
                vs["playing"] = None
                audio_update(ent)
            else:
                audio_start(wid)
        elif not ent["loading"]:
            ent["loading"] = True
            ent["btn"].configure(text="…")
            vjobs.put(("audio", wid, ent["m"]["mpath"]))

    def audio_seek(wid, x):
        ent = vs["audios"].get(wid)
        if not ent:
            return
        frac = max(0.0, min(1.0, x / float(ent["bw"])))
        p = ent["player"]
        if not p:
            ent["seek"] = frac
            audio_draw(ent, frac)
            audio_toggle(wid)
            return
        p.seek(frac * p.length)
        if not p.playing and vs["playing"] != wid:
            audio_start(wid, frac * p.length)
        else:
            audio_update(ent)

    def on_audio_ready(wid, wav, secs, src):
        ent = vs["audios"].get(wid)
        if not ent or not ent["cv"].winfo_exists():
            return
        ent["loading"] = False
        if not wav or not secs:
            ent["btn"].configure(text="▶")
            if src:
                # sin conversor: se abre con el programa de Windows
                if not vs.get("ffmpeg") and not vs["ff_warned"] and not FROZEN:
                    vs["ff_warned"] = True
                    messagebox.showinfo("SalvaChats",
                                        "Para oír los audios dentro de la app falta el componente ffmpeg.\n"
                                        "Cierra la app y ábrela con Iniciar.bat para instalarlo.\n\n"
                                        "Mientras tanto, el audio se abrirá con el reproductor de Windows.")
                on_viewer_msg("v_file", src)
            else:
                messagebox.showwarning("SalvaChats", "No se ha podido sacar ese audio de la copia.")
            return
        try:
            ent["player"] = AudioPlayer(wav, secs)
        except Exception:
            q.put(("log", traceback.format_exc()))
            on_viewer_msg("v_file", src)
            return
        at = ent["seek"] * secs if ent["seek"] is not None else None
        ent["seek"] = None
        audio_start(wid, at)

    def audio_close_all():
        for ent in vs["audios"].values():
            if ent["player"]:
                try:
                    ent["player"].close()
                except Exception:
                    pass
        vs["audios"].clear()
        vs["playing"] = None

    # --- dibujo directo en el lienzo ---
    # La lista de chats y la conversación se dibujan como elementos del lienzo (textos, rectángulos,
    # imágenes) y no como cientos de widgets: así el desplazamiento no parpadea y se gasta mucha menos RAM.
    from tkinter import font as tkfont
    _fonts = {}

    def fnt(size, weight="normal", slant="roman"):
        k = (size, weight, slant)
        if k not in _fonts:
            _fonts[k] = tkfont.Font(family=UI, size=size, weight=weight, slant=slant)
        return _fonts[k]

    def fit_text(text, f, maxw):
        text = (text or "").replace("\n", " ")
        if f.measure(text) <= maxw:
            return text
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if f.measure(text[:mid] + "…") <= maxw:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo] + "…"

    def render_chats(chats):
        cv = clist_cv
        cv.delete("all")
        shown = [c for c in chats if vs["filter"] is None or c["pk"] in vs["filter"]
                 or search_var.get().strip().lower() in (c["name"] or "").lower()]
        W = cv.winfo_width()
        if W < 100:
            W = int(320 * scale)
        vs["cl_w"] = W
        if chats and not shown:
            cv.create_text(W / 2, int(30 * scale), text="Ningún chat coincide con la búsqueda.", fill=MUTED,
                           font=fnt(9))
        rowh, av = int(64 * scale), int(40 * scale)
        x_av = int(14 * scale)
        tx = x_av + av + int(10 * scale)
        f_name, f_date, f_prev = fnt(10, "bold"), fnt(8), fnt(9)
        y = 0
        for c in shown:
            tag = f"c{c['pk']}"
            on = c["pk"] == vs["sel"]
            cv.create_rectangle(0, y, W, y + rowh, fill=ACCENT_TINT if on else WHITE, outline="", tags=(tag,))
            cy = y + rowh / 2
            name = c["name"] or "?"
            col = AVATAR_COLORS[sum(map(ord, name)) % len(AVATAR_COLORS)]
            cv.create_oval(x_av, cy - av / 2, x_av + av, cy + av / 2, fill=col, outline=col, tags=(tag,))
            cv.create_text(x_av + av / 2, cy, text=name.strip()[:1].upper() or "?", fill=WHITE,
                           font=fnt(12, "bold"), tags=(tag,))
            dw = 0
            if c["date"]:
                ds = c["date"].strftime("%d/%m/%y")
                dw = f_date.measure(ds) + int(8 * scale)
                cv.create_text(W - int(12 * scale), y + rowh * 0.33, text=ds, anchor="e", fill=MUTED,
                               font=f_date, tags=(tag,))
            cv.create_text(tx, y + rowh * 0.33, anchor="w", fill=INK, font=f_name, tags=(tag,),
                           text=fit_text(name, f_name, W - tx - int(12 * scale) - dw))
            cv.create_text(tx, y + rowh * 0.68, anchor="w", fill=MUTED, font=f_prev, tags=(tag,),
                           text=fit_text(c["preview"], f_prev, W - tx - int(12 * scale)))
            cv.create_line(0, y + rowh, W, y + rowh, fill="#F0F2F1")
            cv.tag_bind(tag, "<Button-1>", lambda e, pk=c["pk"]: select_chat(pk))
            y += rowh + 1
        cv.configure(scrollregion=(0, 0, W, max(y, 1)), cursor="hand2")

    def on_clist_resize(e):
        if abs(e.width - vs.get("cl_w", 0)) > 20 and vs["chats"]:
            if vs.get("cl_job"):
                root.after_cancel(vs["cl_job"])
            vs["cl_job"] = root.after(120, lambda: render_chats(vs["chats"]))
    clist_cv.bind("<Configure>", on_clist_resize, add="+")

    def clear_msgs():
        for w in vs.get("embeds", []):
            try:
                w.destroy()
            except tk.TclError:
                pass
        vs["embeds"] = []
        msgs_cv.delete("all")
        vs["widgets"].clear()

    def center_note(text, color=MUTED):
        audio_close_all()
        clear_msgs()
        vs["render"] = None
        W = max(msgs_cv.winfo_width(), int(400 * scale))
        msgs_cv.create_text(W / 2, int(120 * scale), text=text, fill=color, font=fnt(11), justify="center",
                            width=int(520 * scale), anchor="n")
        msgs_cv.configure(scrollregion=(0, 0, W, int(300 * scale)))
        msgs_cv.yview_moveto(0)

    THUMB_W, THUMB_H, STICKER = int(240 * scale), int(180 * scale), int(120 * scale)
    MEDIA_BG = {"foto": "#DCE1DE", "sticker": "#E6E9E7", "video": "#1F2A30"}

    def cv_click(cv, tag, fn):
        cv.tag_bind(tag, "<Button-1>", lambda e: fn())
        cv.tag_bind(tag, "<Enter>", lambda e: cv.configure(cursor="hand2"))
        cv.tag_bind(tag, "<Leave>", lambda e: cv.configure(cursor=""))

    def draw_media(cv, m, x, cy, bg, tag):
        """Dibuja la parte multimedia de un mensaje. Devuelve (y final, x derecha)."""
        kind = m["kind"]
        if not m["available"]:
            t = cv.create_text(x, cy, anchor="nw", fill=MUTED, font=fnt(9, slant="italic"), tags=(tag,),
                               text=f"{KIND_LABEL.get(kind, 'Archivo')} no incluido en la copia")
            b = cv.bbox(t)
            return b[3], b[2]
        if kind in ("foto", "sticker", "video"):
            w, h = (STICKER, STICKER) if kind == "sticker" else (THUMB_W, THUMB_H)
            vs["wid"] += 1
            wid = vs["wid"]
            stag = f"m{wid}"
            r = cv.create_rectangle(x, cy, x + w, cy + h, fill=MEDIA_BG.get(kind, "#DCE1DE"), outline="",
                                    tags=(tag, stag))
            dark = kind == "video"
            cv.create_text(x + w / 2, cy + h / 2, tags=(tag, stag, stag + "t"),
                           text=("▶  Vídeo " + (m["duration"] or "")) if dark else "Foto",
                           fill=WHITE if dark else MUTED, font=fnt(10, "bold") if dark else fnt(9))
            cv_click(cv, stag, lambda m=m: open_media(m))
            vs["widgets"][wid] = {"rect": r, "kind": kind, "m": m, "w": w, "h": h, "state": None,
                                  "img": None, "item": None, "tag": stag, "bg": bg}
            return cy + h, x + w
        if kind == "audio":
            vs["wid"] += 1
            wid = vs["wid"]
            row = tk.Frame(cv, bg=bg)
            pb = tk.Button(row, text="▶", cursor="hand2", relief="flat", bd=0,
                           bg=ACCENT, fg=WHITE, activebackground=ACCENT_DARK, activeforeground=WHITE,
                           font=F(11, "bold"), width=3, command=lambda: audio_toggle(wid))
            pb.pack(side="left")
            bw, bh = int(190 * scale), int(18 * scale)
            acv = tk.Canvas(row, width=bw, height=bh, bg=bg, highlightthickness=0, cursor="hand2")
            acv.pack(side="left", padx=(10, 8))
            tl = tk.Label(row, text=m["duration"] or "0:00", bg=bg, fg=INK_2, font=F(9), width=11, anchor="w")
            tl.pack(side="left")
            ent = {"btn": pb, "cv": acv, "lbl": tl, "m": m, "player": None, "secs": 0, "bw": bw, "bh": bh,
                   "loading": False, "seek": None}
            vs["audios"][wid] = ent
            audio_draw(ent, 0)
            acv.bind("<Button-1>", lambda e: audio_seek(wid, e.x))
            acv.bind("<B1-Motion>", lambda e: audio_seek(wid, e.x))
            vs["embeds"].append(row)
            row.update_idletasks()
            cv.create_window(x, cy + 2, window=row, anchor="nw", tags=(tag,))
            return cy + 4 + row.winfo_reqheight(), x + row.winfo_reqwidth()
        if kind == "doc":
            card_bg = "#EEF1EF" if bg == WHITE else "#C8EEC1"
            dtag = f"d{vs['wid'] + 1}"
            vs["wid"] += 1
            ext = os.path.splitext(m["mpath"] or "")[1].upper().lstrip(".")[:4] or "DOC"
            p8, p10 = int(8 * scale), int(10 * scale)
            ex = cv.create_rectangle(x + p10, cy + p8, x + p10 + int(40 * scale), cy + p8 + int(36 * scale),
                                     fill="#B42318" if ext == "PDF" else "#3A6EA5", outline="", tags=(tag, dtag))
            eb = cv.bbox(ex)
            cv.create_text((eb[0] + eb[2]) / 2, (eb[1] + eb[3]) / 2, text=ext, fill=WHITE, font=fnt(8, "bold"),
                           tags=(tag, dtag))
            tx = eb[2] + p10
            t1 = cv.create_text(tx, eb[1], anchor="nw", text=fit_text(m["title"] or "Documento", fnt(10, "bold"),
                                                                       int(260 * scale)),
                                fill=INK, font=fnt(10, "bold"), tags=(tag, dtag))
            right = cv.bbox(t1)[2]
            bottom = eb[3]
            if m["size"]:
                t2 = cv.create_text(tx, cv.bbox(t1)[3] + 1, anchor="nw", text=m["size"], fill=MUTED, font=fnt(8),
                                    tags=(tag, dtag))
                right = max(right, cv.bbox(t2)[2])
            op = cv.create_text(right + int(18 * scale), (eb[1] + eb[3]) / 2, anchor="w", text="Abrir",
                                fill=ACCENT, font=fnt(10, "bold"), tags=(tag, dtag))
            right = cv.bbox(op)[2] + p10
            card = cv.create_rectangle(x, cy, right, bottom + p8, fill=card_bg, outline="", tags=(tag, dtag))
            cv.tag_lower(card, ex)
            cv_click(cv, dtag, lambda m=m: open_media(m))
            return bottom + p8, right
        return cy, x

    MESES_ES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                "octubre", "noviembre", "diciembre")

    def render_msgs(pk, items, more, stats):
        if pk != vs["sel"]:
            return
        total, counts = stats
        parts = [f"{total:,}".replace(",", ".") + " mensajes"]
        for k, lab in (("foto", "fotos"), ("video", "vídeos"), ("audio", "audios"), ("doc", "documentos")):
            if counts.get(k):
                parts.append(f"{counts[k]} {lab}")
        vh_stats.configure(text=" · ".join(parts))
        vs["render"] = (pk, items, more)
        vs["gen"] = vs.get("gen", 0) + 1       # las miniaturas pedidas para lo anterior se descartan
        layout_msgs(0.0 if vs.get("keep_top") else 1.0)
        vs["keep_top"] = False

    def layout_msgs(pos):
        audio_close_all()
        clear_msgs()
        if not vs.get("render"):
            return
        pk, items, more = vs["render"]
        cv = msgs_cv
        W = cv.winfo_width()
        if W < 100:
            W = int(800 * scale)
        vs["r_w"] = W
        pad, bpx, bpy = int(40 * scale), int(10 * scale), int(6 * scale)
        wrap = max(int(200 * scale), min(int(440 * scale), int(W * 0.62)))
        f_txt, f_time, f_who, f_day = fnt(10), fnt(8), fnt(9, "bold"), fnt(9)
        y = int(12 * scale)
        if more:
            b = button(cv, "Cargar mensajes anteriores", load_older)
            vs["embeds"].append(b)
            b.update_idletasks()
            cv.create_window(W / 2, y, window=b, anchor="n")
            y += b.winfo_reqheight() + int(10 * scale)
        if not items:
            cv.create_text(W / 2, y + int(40 * scale), text="No hay mensajes que mostrar.", fill=MUTED, font=fnt(10))
            y += int(80 * scale)
        c = next((c for c in vs["chats"] if c["pk"] == pk), {})
        group = c.get("group", False)
        last_day = None
        for n, m in enumerate(items):
            d = m["date"]
            if d and d.date() != last_day:
                last_day = d.date()
                t = cv.create_text(W / 2, y + int(10 * scale), anchor="n", fill="#4A5650", font=f_day,
                                   text=f"{d.day} de {MESES_ES[d.month - 1]} de {d.year}")
                b = cv.bbox(t)
                r = cv.create_rectangle(b[0] - 10, b[1] - 3, b[2] + 10, b[3] + 3, fill=WHITE, outline="")
                cv.tag_lower(r, t)
                y = b[3] + 3 + int(8 * scale)
            tag = f"b{n}"
            me = bool(m["me"])
            bg = ME_BG if me else WHITE
            x = pad + bpx
            cy = y + bpy
            right = x
            if group and not me:
                t = cv.create_text(x, cy, anchor="nw", text=m["who"] or "", font=f_who, tags=(tag,),
                                   fill=AVATAR_COLORS[sum(map(ord, m["who"] or "?")) % 8])
                b = cv.bbox(t)
                cy, right = b[3] + 2, max(right, b[2])
            if m["kind"]:
                cy, r_ = draw_media(cv, m, x, cy, bg, tag)
                right = max(right, r_)
            if m["text"]:
                t = cv.create_text(x, cy + (int(4 * scale) if m["kind"] else 0), anchor="nw", text=m["text"],
                                   width=wrap, font=f_txt, fill=INK, tags=(tag,))
                b = cv.bbox(t)
                cy, right = b[3], max(right, b[2])
            tt = cv.create_text(x, cy + 2, anchor="ne", font=f_time, fill=MUTED, tags=(tag,),
                                text=(d.strftime("%H:%M") if d else "") + ("  ✓✓" if me else ""))
            tb = cv.bbox(tt)
            inner_w = max(right - x, tb[2] - tb[0])
            cv.coords(tt, x + inner_w, cy + 2)
            bottom = cy + 2 + (tb[3] - tb[1])
            rect = cv.create_rectangle(x - bpx, y, x + inner_w + bpx, bottom + bpy, fill=bg, outline="",
                                       tags=(tag,))
            cv.tag_lower(rect)
            if me:
                cv.move(tag, (W - pad - bpx - inner_w) - x, 0)
            y = bottom + bpy + int(6 * scale)
        cv.configure(scrollregion=(0, 0, W, y + int(12 * scale)))
        cv.yview_moveto(pos)
        root.after_idle(lambda: wheel_bind(msgs_outer))
        root.after_idle(update_thumbs)

    def on_msgs_resize(e):
        if vs.get("render") and abs(e.width - vs.get("r_w", 0)) > 30:
            if vs.get("rl_job"):
                root.after_cancel(vs["rl_job"])
            vs["rl_job"] = root.after(150, lambda: layout_msgs(msgs_cv.yview()[0]))
    msgs_cv.bind("<Configure>", on_msgs_resize, add="+")

    # Miniaturas: solo se cargan las que están a la vista (o cerca) y se liberan las que quedan
    # lejos, así la RAM no crece aunque el chat tenga miles de fotos.
    def update_thumbs():
        vs["th_job"] = None
        cv = msgs_cv
        try:
            top, h = cv.canvasy(0), max(cv.winfo_height(), 100)
        except tk.TclError:
            return
        near0, near1 = top - h, top + 2 * h
        far0, far1 = top - 3 * h, top + 4 * h
        for wid, s in vs["widgets"].items():
            c = cv.coords(s["rect"])
            if not c:
                continue
            y0, y1 = c[1], c[3]
            if y1 >= near0 and y0 <= near1:
                if s["state"] is None:
                    s["state"] = "req"
                    vjobs.put(("thumb", wid, s["m"]["mpath"], s["w"], s["h"], vs.get("gen", 0)))
            elif (y1 < far0 or y0 > far1) and s["state"] == "ok":
                unload_thumb(s)

    def unload_thumb(s):
        if s["item"]:
            msgs_cv.delete(s["item"])
        s.update(item=None, img=None, state=None)
        if s["kind"] != "video":
            msgs_cv.itemconfigure(s["rect"], fill=MEDIA_BG.get(s["kind"], "#DCE1DE"))
            msgs_cv.itemconfigure(s["tag"] + "t", text="Foto")

    def schedule_thumbs():
        if not vs.get("th_job"):
            vs["th_job"] = root.after(120, update_thumbs)

    _msb = [w for w in msgs_outer.winfo_children() if isinstance(w, ttk.Scrollbar)][0]
    msgs_cv.configure(yscrollcommand=lambda a, b: (_msb.set(a, b), schedule_thumbs()))

    def set_thumb(wid, img, gen=None):
        if gen is not None and gen != vs.get("gen"):
            return
        s = vs["widgets"].get(wid)
        if not s or s["state"] != "req":
            return
        cv = msgs_cv
        if img is None or ImageTk is None:
            s["state"] = "fail"
            if s["kind"] != "video":
                cv.itemconfigure(s["tag"] + "t", text="Foto · clic para verla")
            return
        try:
            ph = ImageTk.PhotoImage(img)
        except Exception:
            s["state"] = "fail"
            return
        c = cv.coords(s["rect"])
        if not c:
            return
        item = cv.create_image((c[0] + c[2]) / 2, (c[1] + c[3]) / 2, image=ph, tags=(s["tag"],))
        cv.tag_raise(s["tag"] + "t", item)
        if s["kind"] == "video":
            cv.itemconfigure(s["tag"] + "t", text="▶", font=fnt(22, "bold"))
        else:
            cv.itemconfigure(s["tag"] + "t", text="")
            cv.itemconfigure(s["rect"], fill=s["bg"])
        s.update(img=ph, item=item, state="ok")

    def export_chat():
        if vs["sel"] is None or st["running"]:
            return
        ui.info("Exportar este chat")
        show_tab("export")
        start(chats={vs["sel"]})

    def on_viewer_msg(kind, val):
        if kind == "v_chats":
            path, chats = val
            if path != vs["path"]:
                return
            vs.update(chats=chats, opening=False, data_ready=True)
            render_chats(chats)
            if chats:
                center_note("Elige un chat de la lista para ver la conversación.")
            else:
                center_note("No se han encontrado chats en esta copia.")
        elif kind == "v_fail":
            vs.update(opening=False, data_ready=False, path=None)
            center_note("No se ha podido abrir la copia:\n" + val, ERROR)
        elif kind == "v_msgs":
            render_msgs(*val)
        elif kind == "v_search":
            text, pks = val
            if text == search_var.get().strip():
                vs["filter"] = pks
                render_chats(vs["chats"])
        elif kind == "v_thumb":
            set_thumb(*val)
        elif kind == "v_audio":
            on_audio_ready(*val)
        elif kind == "v_file":
            if val:
                try:
                    os.startfile(val)
                except Exception:
                    import webbrowser
                    webbrowser.open("file://" + val)
            else:
                messagebox.showwarning("SalvaChats", "No se ha podido sacar ese archivo de la copia.")

    splash.step(0.55, "Preparando el modo Android…")
    # =====================================================================
    # MODO ANDROID (copiar la multimedia de WhatsApp por USB)
    # =====================================================================
    a_out_var = tk.StringVar(value=os.path.join(os.path.dirname(default_output_dir()), "WhatsApp_Android"))
    a_from_var = tk.StringVar()
    a_to_var = tk.StringVar()
    a_sent_var = tk.BooleanVar(value=True)
    a_skip_var = tk.BooleanVar(value=True)
    a_cat_vars = {c: tk.BooleanVar(value=c in ("Fotos", "Videos")) for c in ICONS}
    ast = {"phones": [], "phone": None, "folder": None, "source_key": None, "stats": None,
           "entries": None, "scanning": False, "detecting": False, "pywin32": None}
    ajobs = queue.Queue()

    def android_worker():
        """Hilo único para el móvil (los objetos COM de Windows no se comparten entre hilos)."""
        source = None
        last_det = [None]
        while True:
            job = ajobs.get()
            if job is None:
                break
            kind = job[0]
            try:
                if kind == "detect":
                    ok = True
                    if sys.platform == "win32":
                        try:
                            import importlib
                            importlib.import_module("win32com.client")
                        except Exception:
                            ok = False
                    phones_ = find_android_phones() if ok else []
                    sig_ = (ok, [(p_.get("name"), p_.get("storage"), p_.get("media"), p_.get("locked"))
                                 for p_ in phones_])
                    if sig_ != last_det[0]:
                        last_det[0] = sig_
                        L("android").info(f"Detección USB: pywin32 {'sí' if ok else 'no'} · {len(phones_)} móviles" +
                                          "".join(f" · {n_} (almacén {s_}, WhatsApp {'sí' if m_ else 'no'}"
                                                  f"{', bloqueado' if l_ else ''})" for n_, s_, m_, l_ in sig_[1]))
                    q.put(("a_phones", (ok, phones_)))
                elif kind == "scan":
                    _, key, spec = job
                    if source:
                        source.close()
                    source = FolderAndroidSource(spec) if isinstance(spec, str) else MtpAndroidSource(spec)
                    L("android").info(f"Escanear {'carpeta ' + spec if isinstance(spec, str) else 'móvil por USB'}")
                    if isinstance(spec, str) and not source.media:
                        q.put(("a_scanned", (key, None, "En esa carpeta no está la carpeta de WhatsApp.")))
                        continue
                    entries, stats = scan_android(source)
                    q.put(("a_scanned", (key, (entries, stats), None)))
                elif kind == "export":
                    _, params, cancel_ev = job

                    def progress(i, n):
                        if cancel_ev.is_set():
                            raise Cancelled()
                        if i == n or i % 5 == 0:
                            q.put(("prog", (i, n)))

                    def stage(n):
                        if cancel_ev.is_set():
                            raise Cancelled()
                        q.put(("stage", n))
                    try:
                        res = run_android_export(source, log=lambda m: q.put(("log", m)),
                                                 progress=progress, stage=stage, **params)
                        q.put(("done", res))
                    except Cancelled:
                        q.put(("fail", "Cancelado. Lo que ya se había copiado se queda en la carpeta de destino."))
            except Exception as e:
                L("android").error(f"Tarea «{kind}» falló:\n" + traceback.format_exc().rstrip())
                q.put(("log", traceback.format_exc()))
                if kind == "scan":
                    q.put(("a_scanned", (job[1], None, str(e))))
                elif kind == "export":
                    q.put(("fail", str(e)))
                elif kind == "detect":
                    q.put(("a_phones", (True, [])))

    threading.Thread(target=android_worker, daemon=True).start()

    amain = tk.Frame(pages, bg=WHITE)
    aside = tk.Frame(amain, bg=SIDEBAR, width=int(236 * scale), highlightthickness=0)
    aside.pack(side="left", fill="y")
    aside.pack_propagate(False)
    tk.Frame(amain, bg=LINE, width=1).pack(side="left", fill="y")
    tk.Label(aside, text="PASOS", bg=SIDEBAR, fg=MUTED, font=F(8, "bold")).pack(anchor="w", padx=20, pady=(28, 10))
    a_steps = []
    for i, (t, sub) in enumerate((("Conectar el móvil", "por cable USB"),
                                  ("Qué guardar", "tipos y fechas"),
                                  ("Guardar", "en la carpeta que elijas")), start=1):
        row = tk.Frame(aside, bg=SIDEBAR, padx=12, pady=10)
        row.pack(fill="x", padx=10, pady=2)
        cv = circle(row, SIDEBAR, "todo", i)
        cv.pack(side="left", anchor="n")
        txt = tk.Frame(row, bg=SIDEBAR)
        txt.pack(side="left", padx=(12, 0))
        tk.Label(txt, text=t, bg=SIDEBAR, fg=INK, font=F(10, "bold")).pack(anchor="w")
        tk.Label(txt, text=sub, bg=SIDEBAR, fg=MUTED, font=F(9)).pack(anchor="w")
        a_steps.append((row, cv, i))

    def a_set_step(active):
        for row, cv, i in a_steps:
            set_bg(row, WHITE if i == active else SIDEBAR)
            draw_circle(cv, "active" if i <= active else "todo", i)

    a_tip = tk.Label(aside, text="Solo copia archivos. No borra ni cambia nada en el móvil.", bg=ACCENT_TINT,
                     fg="#4A5650", font=F(9), wraplength=int(170 * scale), justify="left", padx=12, pady=10)
    a_tip.pack(side="bottom", fill="x", padx=20, pady=20)

    adev = bordered(aside, LINE, bg=WHITE, padx=14, pady=12)
    tk.Label(adev, text="MÓVIL CONECTADO", bg=WHITE, fg=MUTED, font=F(8, "bold")).pack(anchor="w")
    APW, APH = 76, 140
    aphone = tk.Canvas(adev, width=int(APW * scale), height=int(APH * scale), bg=WHITE, highlightthickness=0)
    aphone.pack(pady=(8, 8))

    def draw_android(on):
        c = aphone
        c.delete("all")
        k = scale
        w, h = APW * k, APH * k
        rrect(c, 2 * k, 1 * k, w - 4 * k, h - 1 * k, 11 * k, fill="#3A3D41", outline="")
        rrect(c, 4 * k, 3 * k, w - 6 * k, h - 3 * k, 9 * k, fill="#0E1011", outline="")
        top, bot = "#3B6EA8" if on else "#9AA59F", "#162538" if on else "#5E6A64"
        x0, y0, x1, y1 = 6 * k, 5 * k, w - 8 * k, h - 5 * k
        n = 24
        for j in range(n):   # degradado sencillo
            t = j / (n - 1)
            col = "#%02x%02x%02x" % tuple(int(int(top[1 + 2 * m:3 + 2 * m], 16) * (1 - t) +
                                               int(bot[1 + 2 * m:3 + 2 * m], 16) * t) for m in range(3))
            ya = y0 + (y1 - y0) * j / n
            yb = y0 + (y1 - y0) * (j + 1) / n + 1
            c.create_rectangle(x0, ya, x1, yb, fill=col, outline="")
        cx = (x0 + x1) / 2
        c.create_oval(cx - 2.8 * k, 10 * k, cx + 2.8 * k, 15.6 * k, fill="#0E1011", outline="")
        c.create_text(cx, 42 * k, text="9:41", fill=WHITE, font=F(12, "bold"))
        c.create_rectangle(w - 4 * k, 34 * k, w - 2 * k, 52 * k, fill="#8C9095", outline="")
        c.create_rectangle(w - 4 * k, 58 * k, w - 2 * k, 86 * k, fill="#8C9095", outline="")

    a_rows, a_vals = {}, {}
    for key, label in (("model", "Modelo"), ("space", "Almacenamiento"), ("state", "Estado")):
        r = tk.Frame(adev, bg=WHITE)
        r.pack(fill="x", pady=(0, 6))
        tk.Label(r, text=label, bg=WHITE, fg=MUTED, font=F(8)).pack(anchor="w")
        v = tk.Label(r, text="—", bg=WHITE, fg=INK, font=F(10, "bold"), wraplength=int(170 * scale),
                     justify="left")
        v.pack(anchor="w")
        a_rows[key], a_vals[key] = r, v
    adev.pack(fill="x", padx=20, pady=(14, 0))

    acontent = tk.Frame(amain, bg=WHITE, padx=32, pady=24)
    acontent.pack(side="left", fill="both", expand=True)

    ah1 = tk.Frame(acontent, bg=WHITE)
    ah1.pack(fill="x")
    tk.Label(ah1, text="1 · Teléfono Android", bg=WHITE, fg=INK, font=F(14, "bold")).pack(side="left")
    button(ah1, "Elegir carpeta…", lambda: a_pick_folder()).pack(side="right")
    button(ah1, "Buscar de nuevo", lambda: a_detect(force=True)).pack(side="right", padx=8)

    acard = bordered(acontent, BORDER, bg=WHITE, padx=16, pady=12)
    acard.pack(fill="x", pady=(12, 0))
    acard_dot = tk.Canvas(acard, width=18, height=18, bg=WHITE, highlightthickness=0)
    acard_dot.pack(side="left", padx=(0, 14))
    acard_txt = tk.Frame(acard, bg=WHITE)
    acard_txt.pack(side="left", fill="x", expand=True)
    acard_t1 = tk.Label(acard_txt, text="Buscando el móvil…", bg=WHITE, fg=INK, font=F(11, "bold"), anchor="w")
    acard_t1.pack(anchor="w")
    acard_t2 = tk.Label(acard_txt, text="", bg=WHITE, fg=MUTED, font=F(9), anchor="w", justify="left",
                        wraplength=int(560 * scale))
    acard_t2.pack(anchor="w", pady=(2, 0))
    acard_tag = tk.Label(acard, text="", bg="#EEF1EF", fg=INK_2, font=F(9), padx=10, pady=3)

    a_hint = tk.Label(acontent, text="¿No aparece? Desbloquea el móvil, baja la barra de notificaciones y "
                                     "elige «Transferencia de archivos» en las opciones del USB.",
                      bg=WHITE, fg=MUTED, font=F(9), anchor="w", justify="left", wraplength=int(640 * scale))
    a_hint.pack(fill="x", pady=(8, 0))

    tk.Frame(acontent, bg=LINE, height=1).pack(fill="x", pady=16)

    tk.Label(acontent, text="2 · Qué guardar", bg=WHITE, fg=INK, font=F(14, "bold")).pack(anchor="w")
    atiles = tk.Frame(acontent, bg=WHITE)
    atiles.pack(fill="x", pady=(12, 0))
    a_tile_w = {}
    for i, cat in enumerate(ICONS):
        atiles.columnconfigure(i, weight=1, uniform="t")
        t = bordered(atiles)
        t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 5, 0 if i == len(ICONS) - 1 else 5))
        # sin alto fijo: la casilla crece con su contenido (icono, nombre y recuento),
        # así no se come el borde con letra grande o pantallas escaladas
        inner = tk.Frame(t, bg=WHITE)
        inner.pack(expand=True, pady=int(9 * scale))
        ic = tk.Label(inner, text=ICONS[cat] if has_icons else "", bg=WHITE, fg="#6B7771",
                      font=(ICON_FONT, 16) if has_icons else F(4))
        ic.pack()
        lb = tk.Label(inner, text=CAT_LABEL[cat], bg=WHITE, fg=INK_2, font=F(10))
        lb.pack(pady=(3, 0))
        sub = tk.Label(inner, text="", bg=WHITE, fg=MUTED, font=F(8))
        sub.pack()
        a_tile_w[cat] = (t, ic, lb, sub)
        bind_click(t, lambda c=cat: (a_cat_vars[c].set(not a_cat_vars[c].get()), a_paint_tiles()))

    def a_paint_tiles():
        stats = ast["stats"] or {}
        for cat, (t, ic, lb, sub) in a_tile_w.items():
            on = a_cat_vars[cat].get()
            set_border(t, ACCENT if on else BORDER, 2 if on else 1)
            set_bg(t, ACCENT_SOFT if on else WHITE)
            ic.configure(fg=ACCENT if on else "#6B7771")
            lb.configure(text=CAT_LABEL[cat] + (" ✓" if on else ""), fg=INK if on else INK_2,
                         font=F(10, "bold" if on else "normal"))
            if ast["scanning"]:
                sub.configure(text="contando…")
            elif ast["stats"] is not None:
                n, b = stats.get(cat, (0, 0))
                sub.configure(text=f"{n:,}".replace(",", ".") + " · " + fmt_bytes(b) if n else "ninguno")
            else:
                sub.configure(text="")
        a_update_summary()

    aopts = tk.Frame(acontent, bg=WHITE)
    aopts.pack(fill="x", pady=(12, 0))
    tk.Label(aopts, text="Desde", bg=WHITE, fg=INK_2, font=F(10)).pack(side="left")
    for var, w_ in ((a_from_var, 11), (a_to_var, 11)):
        e = tk.Entry(aopts, textvariable=var, width=w_, relief="flat", font=F(10), fg=INK_2, highlightthickness=1,
                     highlightbackground=FIELD, highlightcolor=ACCENT)
        e.pack(side="left", padx=8, ipady=4)
        e.bind("<FocusOut>", lambda ev: a_update_summary())
        e.bind("<Return>", lambda ev: a_update_summary())
        if var is a_from_var:
            tk.Label(aopts, text="hasta", bg=WHITE, fg=INK_2, font=F(10)).pack(side="left")
    tk.Label(aopts, text="(dd/mm/aaaa; vacío = sin límite)", bg=WHITE, fg=MUTED, font=F(8)).pack(side="left")
    aopts2 = tk.Frame(acontent, bg=WHITE)
    aopts2.pack(fill="x", pady=(10, 0))
    for txt, var in (("Incluir lo que yo envié", a_sent_var), ("No repetir lo ya copiado", a_skip_var)):
        tk.Checkbutton(aopts2, text=txt, variable=var, bg=WHITE, fg=INK, activebackground=WHITE,
                       selectcolor=WHITE, font=F(10), command=lambda: a_update_summary(), bd=0,
                       highlightthickness=0, cursor="hand2").pack(side="left", padx=(0, 24))

    adest = tk.Frame(acontent, bg=WHITE)
    adest.pack(fill="x", pady=(12, 0))
    tk.Label(adest, text="Guardar en", bg=WHITE, fg=INK_2, font=F(10)).pack(side="left")
    tk.Entry(adest, textvariable=a_out_var, relief="flat", font=F(10), fg=INK_2, highlightthickness=1,
             highlightbackground=FIELD, highlightcolor=ACCENT).pack(side="left", fill="x", expand=True, padx=10, ipady=6)
    button(adest, "Cambiar…", lambda: a_pick_out()).pack(side="left")
    tk.Label(acontent, text="Se ordenará por tipo, año y mes:  Fotos\\2026\\12 - Diciembre\\IMG-20261215-WA0003.jpg   "
                            "(lo enviado, en una subcarpeta «Enviados»)",
             bg=WHITE, fg=MUTED, font=F(9), anchor="w", justify="left",
             wraplength=int(640 * scale)).pack(fill="x", pady=(8, 0))

    afoot = tk.Frame(acontent, bg=WHITE)
    afoot.pack(side="bottom", fill="x", before=ah1)   # primero el pie: siempre visible
    tk.Frame(afoot, bg=LINE, height=1).pack(fill="x", pady=(0, 14))
    a_summary = tk.Label(afoot, text="", bg=WHITE, fg="#4A5650", font=F(10), wraplength=380, justify="left")
    a_summary.pack(side="left")
    button(afoot, "Exportar datos seleccionados", lambda: a_start(), primary=True, big=True).pack(side="right")

    def a_parse_date(text):
        text = text.strip()
        if not text or text.lower() == "hoy":
            return None if not text else dt.date.today()
        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%Y-%m-%d"):
            try:
                return dt.datetime.strptime(text, fmt).date()
            except ValueError:
                pass
        raise ValueError(text)

    def a_selection():
        """(lista de archivos que se copiarían, bytes) con lo elegido ahora."""
        entries = ast["entries"]
        if entries is None:
            return None
        try:
            d0, d1 = a_parse_date(a_from_var.get()), a_parse_date(a_to_var.get())
        except ValueError:
            return "fecha"
        cats = {c for c in ICONS if a_cat_vars[c].get()}
        sel = [e for e in entries if e.cat in cats and (a_sent_var.get() or not e.sent)
               and not (d0 and e.date and e.date < d0) and not (d1 and e.date and e.date > d1)]
        return sel, sum(e.size for e in sel)

    def a_update_summary():
        if not any(v.get() for v in a_cat_vars.values()):
            a_summary.configure(text="Marca al menos una cosa que guardar.", fg=ERROR)
            return
        if ast["scanning"]:
            a_summary.configure(text="Contando los archivos del móvil…", fg="#4A5650")
            return
        r = a_selection()
        if r is None:
            a_summary.configure(text="Conecta el móvil para ver cuántos archivos hay.", fg="#4A5650")
        elif r == "fecha":
            a_summary.configure(text="Revisa las fechas: escríbelas como 15/12/2026.", fg=ERROR)
        else:
            sel, b = r
            txt = f"Se copiarán hasta {len(sel):,}".replace(",", ".") + f" archivos ({fmt_bytes(b)})."
            if a_skip_var.get():
                txt += " Lo que ya copiaste antes se salta."
            a_summary.configure(text=txt, fg="#4A5650")

    def a_dot(color):
        acard_dot.delete("all")
        if color:
            acard_dot.create_oval(2, 2, 16, 16, outline=color, width=5)
        else:
            acard_dot.create_oval(2, 2, 16, 16, outline="#9AA59F", width=1.5)

    def a_show_card(state, t1, t2="", tag=""):
        on = state == "ok"
        set_border(acard, ACCENT if on else BORDER, 2 if on else 1)
        set_bg(acard, ACCENT_SOFT if on else WHITE)
        a_dot(ACCENT if on else (WARN_FG if state == "warn" else None))
        acard_t1.configure(text=t1)
        acard_t2.configure(text=t2)
        if tag:
            acard_tag.configure(text=tag)
            acard_tag.pack(side="right")
        else:
            acard_tag.pack_forget()

    def a_show_device(name, space, state, on):
        a_vals["model"].configure(text=name or "—")
        a_vals["space"].configure(text=space or "—")
        a_vals["state"].configure(text=state, fg=ACCENT if on else MUTED)
        draw_android(on)

    def a_space_text(p):
        cap, free = p.get("capacity"), p.get("free")
        if not cap:
            return None
        gb = cap / 1e9
        size = next((s for s in (16, 32, 64, 128, 256, 512, 1024) if gb <= s * 1.02), round(gb))
        txt = "1 TB" if size == 1024 else f"{size} GB"
        return txt + (f" · {fmt_bytes(free)} libres" if free else "")

    def a_detect(force=False):
        if ast["detecting"] or st["running"]:
            return
        if force:   # volver a buscar el móvil por USB (deja la carpeta elegida)
            ast["folder"] = None
            ast["source_key"] = None
        ast["detecting"] = True
        ajobs.put(("detect",))

    def a_poll():
        if st.get("mode") == "android" and not st["running"] and ast["folder"] is None:
            a_detect()
        root.after(4000, a_poll)

    def a_scan(key, spec):
        ast.update(source_key=key, scanning=True, stats=None, entries=None)
        a_paint_tiles()
        ajobs.put(("scan", key, spec))

    def on_android_msg(kind, val):
        if kind == "a_phones":
            ast["detecting"] = False
            ok, phones = val
            ast["pywin32"] = ok
            if ast["folder"] is not None:
                return
            ast["phones"] = phones
            p = next((x for x in phones if x.get("media")), None) or (phones[0] if phones else None)
            if not ok:
                a_show_card("warn", "Falta un componente de Windows",
                            "Vuelve a generar el .exe con Crear_EXE.bat." if FROZEN else
                            "Cierra la app y ábrela con Iniciar.bat para instalarlo (pywin32).")
                a_show_device(None, None, "Sin conectar", False)
                a_set_step(1)
                return
            if not p:
                ast.update(phone=None, source_key=None, entries=None, stats=None)
                a_show_card("none", "No hay ningún móvil Android conectado",
                            "Conéctalo con el cable USB. Si tu móvil se ve como una unidad (por ejemplo E:), "
                            "usa «Elegir carpeta…».")
                a_show_device(None, None, "Sin conectar", False)
                a_set_step(1)
                a_paint_tiles()
                return
            space = a_space_text(p)
            if p.get("locked"):
                a_show_card("warn", f"{p['name']} · conectado por USB",
                            "No se puede ver su contenido: desbloquéalo y elige «Transferencia de archivos».")
                a_show_device(p["name"], space, "Bloqueado o solo carga", False)
                ast.update(phone=p, source_key=None, entries=None, stats=None)
                a_paint_tiles()
                return
            if not p.get("media"):
                a_show_card("warn", f"{p['name']} · conectado por USB",
                            "No se encuentra la carpeta de WhatsApp en este móvil.")
                a_show_device(p["name"], space, "Sin WhatsApp", False)
                ast.update(phone=p, source_key=None, entries=None, stats=None)
                a_paint_tiles()
                return
            ast["phone"] = p
            a_show_card("ok", f"{p['name']} · conectado por USB",
                        "Carpeta de WhatsApp encontrada: " + " › ".join(p["media"]),
                        "WhatsApp Business" if "w4b" in "/".join(p["media"]) else "WhatsApp")
            a_show_device(p["name"], space, "● Transferencia de archivos", True)
            a_set_step(2)
            key = ("mtp", p["id"])
            if ast["source_key"] != key:
                a_scan(key, p)
        elif kind == "a_scanned":
            key, data, err = val
            if key != ast["source_key"]:
                return
            ast["scanning"] = False
            if err:
                ast.update(entries=None, stats=None)
                a_show_card("warn", "No se ha podido leer el móvil", err)
            else:
                ast["entries"], ast["stats"] = data
                if ast["folder"] is not None and not ast["entries"]:
                    a_show_card("warn", ast["folder"], "No hay fotos, vídeos ni audios de WhatsApp en esa carpeta.")
            a_paint_tiles()

    def a_pick_folder():
        if st["running"]:
            return
        d = filedialog.askdirectory(title="Carpeta del móvil o carpeta de WhatsApp")
        if not d:
            return
        d = os.path.normpath(d)
        ast["folder"] = d
        a_show_card("ok", os.path.basename(d) or d, "Carpeta elegida: " + d, "Carpeta")
        a_show_device(os.path.basename(d) or d, None, "● Carpeta del PC", True)
        a_set_step(2)
        a_scan(("dir", d), d)

    def a_pick_out():
        d = filedialog.askdirectory(initialdir=os.path.dirname(a_out_var.get()) or None)
        if d:
            a_out_var.set(os.path.normpath(d))

    def a_start():
        if st["running"]:
            return
        if ast["scanning"]:
            messagebox.showinfo("SalvaChats", "Espera un momento: todavía se están contando los archivos.")
            return
        if ast["entries"] is None:
            messagebox.showwarning("SalvaChats", "Primero conecta el móvil (o elige una carpeta).")
            return
        cats = [c for c in ICONS if a_cat_vars[c].get()]
        if not cats:
            messagebox.showwarning("SalvaChats", "Marca al menos una cosa que guardar.")
            return
        try:
            d0, d1 = a_parse_date(a_from_var.get()), a_parse_date(a_to_var.get())
        except ValueError:
            messagebox.showwarning("SalvaChats", "Revisa las fechas: escríbelas como 15/12/2026.")
            return
        a_set_step(3)
        st["running"] = True
        st["cancel"] = threading.Event()
        show_progress(android=True)
        ui.info(f"Exportar Android · tipos {cats} · salida {a_out_var.get()}")
        ajobs.put(("export", {"out_dir": a_out_var.get(), "categories": cats, "include_sent": a_sent_var.get(),
                              "date_from": d0, "date_to": d1, "skip_copied": a_skip_var.get(),
                              "entries": ast["entries"]}, st["cancel"]))

    a_dot(None)
    draw_android(False)
    a_set_step(1)
    a_paint_tiles()

    splash.step(0.65, "Cargando la ayuda…")
    # =====================================================================
    # QUÉ SE PUEDE HACER (ayuda)
    # =====================================================================
    helpf = tk.Frame(pages, bg=WHITE)
    hside = tk.Frame(helpf, bg=SIDEBAR, width=int(260 * scale))
    hside.pack(side="left", fill="y")
    hside.pack_propagate(False)
    tk.Frame(helpf, bg=LINE, width=1).pack(side="left", fill="y")
    hs_var = tk.StringVar()
    hs_entry = tk.Entry(hside, textvariable=hs_var, relief="flat", font=F(10), bg=WHITE, highlightthickness=1,
                        highlightbackground=FIELD, highlightcolor=ACCENT)
    hs_entry.pack(fill="x", padx=18, pady=(20, 2), ipady=6)
    tk.Label(hside, text="Buscar en la ayuda", bg=SIDEBAR, fg=MUTED, font=F(8)).pack(anchor="w", padx=18)
    hindex = tk.Frame(hside, bg=SIDEBAR)
    hindex.pack(fill="both", expand=True, padx=10, pady=(10, 0))

    hfaq = tk.Frame(helpf, bg=WHITE, width=int(320 * scale), padx=20, pady=24)
    hfaq.pack(side="right", fill="y")
    hfaq.pack_propagate(False)
    hbody_outer, hbody_cv, hbody = scroll_area(helpf, WHITE)
    hbody_outer.pack(side="left", fill="both", expand=True)
    hst = {"topic": HELP_TOPICS[0][1], "open_faq": 0}

    def help_action(act):
        if act == "apple":
            how_to()
        elif act == "refresh":
            set_mode("iphone")
            show_tab("export")
            refresh()
        elif act == "export":
            set_mode("iphone")
            show_tab("export")
        elif act == "viewer":
            set_mode("iphone")
            show_tab("viewer")
        elif act == "a_export":
            show_tab("export")

    def help_group_ok(group):
        """Con iPhone elegido solo su ayuda; con Android, la suya (más la común)."""
        phone = "Android" if st.get("mode") == "android" else "iPhone"
        return group.split("·")[-1] == phone   # cada teléfono ve solo su ayuda

    def help_topics():
        return [t for t in HELP_TOPICS if help_group_ok(t[0])]

    def help_matches(t):
        q_ = hs_var.get().strip().lower()
        if not q_:
            return True
        blob = " ".join([t[2], t[3], " ".join(t[4]), t[5] or ""]).lower()
        return all(w in blob for w in q_.split())

    def render_help_index():
        for w in hindex.winfo_children():
            w.destroy()
        group = None
        for t in help_topics():
            if not help_matches(t):
                continue
            if t[0] != group:
                group = t[0]
                tk.Label(hindex, text=group.split("·")[0].upper(), bg=SIDEBAR, fg=MUTED, font=F(8, "bold")).pack(
                    anchor="w", padx=10, pady=(12, 4))
            on = t[1] == hst["topic"]
            lb = tk.Label(hindex, text=t[2], bg=WHITE if on else SIDEBAR, fg=ACCENT if on else INK_2,
                          font=F(10, "bold" if on else "normal"), anchor="w", padx=10, pady=7, cursor="hand2")
            lb.pack(fill="x")
            lb.bind("<Button-1>", lambda e, k=t[1]: show_help_topic(k))
        if not any(help_matches(t) for t in help_topics()):
            tk.Label(hindex, text="No hay temas con esas palabras.", bg=SIDEBAR, fg=MUTED,
                     font=F(9)).pack(anchor="w", padx=10, pady=12)

    def show_help_topic(key):
        hst["topic"] = key
        render_help_index()
        topics = help_topics()
        if not any(x[1] == key for x in topics):
            key = topics[0][1]
            hst["topic"] = key
            render_help_index()
        t = next(x for x in topics if x[1] == key)
        for w in hbody.winfo_children():
            w.destroy()
        box = tk.Frame(hbody, bg=WHITE, padx=36, pady=26)
        box.pack(fill="both", expand=True)
        avail = hbody_cv.winfo_width()
        wrap = min(int(640 * scale), max(int(260 * scale), avail - 2 * 36 - 10)) if avail > 50 else int(520 * scale)
        hst["wrap_w"] = avail
        tk.Label(box, text=f"Qué se puede hacer › {t[0].split('·')[0]}", bg=WHITE, fg=MUTED, font=F(9)).pack(anchor="w")
        tk.Label(box, text=t[2], bg=WHITE, fg=INK, font=F(17, "bold")).pack(anchor="w", pady=(6, 8))
        tk.Label(box, text=t[3], bg=WHITE, fg=INK_2, font=F(11), wraplength=wrap, justify="left").pack(anchor="w")
        steps = tk.Frame(box, bg=WHITE)
        steps.pack(fill="x", pady=(16, 0))
        for i, txt in enumerate(t[4], 1):
            r = tk.Frame(steps, bg=WHITE)
            r.pack(fill="x", pady=5)
            cv = circle(r, WHITE, "active", i)
            cv.pack(side="left", anchor="n")
            tk.Label(r, text=txt, bg=WHITE, fg=INK, font=F(11), wraplength=wrap - int(40 * scale),
                     justify="left").pack(side="left", padx=(12, 0), anchor="w")
        if t[5]:
            tk.Label(box, text="!  " + t[5], bg="#FFF6E8", fg="#6B3D00", font=F(10), wraplength=wrap,
                     justify="left", padx=14, pady=10).pack(anchor="w", fill="x", pady=(18, 0))
        if t[6]:
            bb = tk.Frame(box, bg=WHITE)
            bb.pack(anchor="w", pady=(18, 0))
            for j, (label, act) in enumerate(t[6]):
                button(bb, label, lambda a=act: help_action(a), primary=(j == 0)).pack(side="left", padx=(0, 10))
        # anterior / siguiente
        keys = [x[1] for x in topics]
        i = keys.index(key)
        nav = tk.Frame(box, bg=WHITE)
        nav.pack(fill="x", pady=(28, 0))
        tk.Frame(nav, bg=LINE, height=1).pack(fill="x", pady=(0, 12))
        if i > 0:
            pv = tk.Label(nav, text="‹ Anterior", bg=WHITE, fg=ACCENT, font=(UI, 10, "underline"),
                          cursor="hand2")
            pv.pack(side="left")
            pv.bind("<Button-1>", lambda e: show_help_topic(keys[i - 1]))
        if i < len(keys) - 1:
            nx = tk.Label(nav, text="Siguiente ›", bg=WHITE, fg=ACCENT, font=(UI, 10, "underline"),
                          cursor="hand2")
            nx.pack(side="right")
            nx.bind("<Button-1>", lambda e: show_help_topic(keys[i + 1]))
        hbody_cv.yview_moveto(0)

    def render_faq():
        for w in hfaq.winfo_children():
            w.destroy()
        tk.Label(hfaq, text="PROBLEMAS FRECUENTES", bg=WHITE, fg=MUTED, font=F(8, "bold")).pack(anchor="w",
                                                                                                pady=(0, 10))
        for i, (qq, aa, grp) in enumerate(HELP_FAQ):
            if not help_group_ok(grp):
                continue
            card = bordered(hfaq, LINE, bg=WHITE, padx=12, pady=9)
            card.pack(fill="x", pady=(0, 8))
            hd = tk.Frame(card, bg=WHITE)
            hd.pack(fill="x")
            opened = hst["open_faq"] == i
            tk.Label(hd, text=qq, bg=WHITE, fg=INK, font=F(10, "bold"), wraplength=int(230 * scale),
                     justify="left").pack(side="left")
            tk.Label(hd, text="−" if opened else "+", bg=WHITE, fg=MUTED, font=F(11)).pack(side="right")
            if opened:
                tk.Label(card, text=aa, bg=WHITE, fg="#4A5650", font=F(9), wraplength=int(260 * scale),
                         justify="left").pack(anchor="w", pady=(6, 0))
            bind_click(card, lambda k=i: (hst.update(open_faq=None if hst["open_faq"] == k else k), render_faq()))
        tk.Label(hfaq, text="Consejo: pulsa F1 en cualquier momento para abrir esta ayuda.", bg=ACCENT_TINT,
                 fg="#3F4B45", font=F(9), wraplength=int(260 * scale), justify="left", padx=12,
                 pady=10).pack(side="bottom", fill="x")

    def help_resize(e):
        # al cambiar el ancho, recolocar el texto para que no se corte
        if abs(e.width - hst.get("wrap_w", 0)) > 20:
            if hst.get("rs_job"):
                root.after_cancel(hst["rs_job"])
            hst["rs_job"] = root.after(120, lambda: show_help_topic(hst["topic"]))
    hbody_cv.bind("<Configure>", help_resize, add="+")
    hs_var.trace_add("write", lambda *a: render_help_index())
    show_help_topic(hst["topic"])
    render_faq()

    splash.step(0.72, "Preparando el diagnóstico…")
    # =====================================================================
    # DIAGNÓSTICO (oculto): Ctrl+Shift+W
    # =====================================================================
    diag = {"win": None, "viewer": None}

    def log_file_info():
        p = _LOGSTATE.get("path")
        if not p or not os.path.isfile(p):
            return p, 0, 0
        size = os.path.getsize(p)
        try:
            with open(p, "rb") as fh:
                lines = sum(chunk.count(b"\n") for chunk in iter(lambda: fh.read(1 << 20), b""))
        except OSError:
            lines = 0
        return p, size, lines

    def open_diag(_e=None):
        if diag["win"] is not None and diag["win"].winfo_exists():
            diag["win"].deiconify()
            diag["win"].lift()
            diag["win"].focus_force()
            return
        L("diagnostico").info("Ventana de diagnóstico abierta")
        w = tk.Toplevel(root, bg=WHITE)
        diag["win"] = w
        w.title("Diagnóstico")
        w.resizable(False, False)
        w.transient(root)
        try:
            w.iconbitmap(os.path.join(app_dir(), "icono.ico"))
        except tk.TclError:
            pass
        box = tk.Frame(w, bg=WHITE, padx=22, pady=20)
        box.pack(fill="both", expand=True)
        tk.Label(box, text="Registra con detalle todo lo que hace la app, para encontrar fallos.\n"
                           "Úsalo solo cuando haga falta.", bg=WHITE, fg=INK_2, font=F(10),
                 justify="left").pack(anchor="w")
        sw = bordered(box, BORDER, bg=WHITE, padx=14, pady=12)
        sw.pack(fill="x", pady=(14, 0))
        tg = tk.Canvas(sw, width=int(44 * scale), height=int(24 * scale), bg=WHITE, highlightthickness=0,
                       cursor="hand2")
        tg.pack(side="left")
        st_txt = tk.Frame(sw, bg=WHITE)
        st_txt.pack(side="left", padx=14)
        t1 = tk.Label(st_txt, text="", bg=WHITE, fg=INK, font=F(11, "bold"))
        t1.pack(anchor="w")
        t2 = tk.Label(st_txt, text="", bg=WHITE, fg=MUTED, font=F(9))
        t2.pack(anchor="w")
        tk.Label(box, text="Archivo", bg=WHITE, fg=MUTED, font=F(9)).pack(anchor="w", pady=(14, 2))
        tk.Label(box, text=_LOGSTATE.get("path") or "(no se puede escribir el log)", bg="#F3F5F4", fg=INK_2,
                 font=("Consolas", 9), padx=10, pady=6, anchor="w", justify="left",
                 wraplength=int(420 * scale)).pack(fill="x")
        info = tk.Label(box, text="", bg=WHITE, fg=MUTED, font=F(9), anchor="w")
        info.pack(fill="x", pady=(4, 0))
        bb = tk.Frame(box, bg=WHITE)
        bb.pack(anchor="w", pady=(14, 0))
        button(bb, "Ver log", lambda: open_log_viewer(), primary=True).pack(side="left")
        button(bb, "Abrir carpeta", lambda: open_log_folder()).pack(side="left", padx=8)
        button(bb, "Vaciar log", lambda: do_clear()).pack(side="left")
        tk.Label(box, text="El log puede incluir nombres de chats y de archivos. Nunca guarda contraseñas, "
                           "números de serie ni el texto de los mensajes.", bg="#FFF6E8", fg="#6B3D00",
                 font=F(9), wraplength=int(420 * scale), justify="left", padx=12, pady=8).pack(fill="x", pady=(14, 0))
        tk.Label(box, text="Con el log desactivado solo se apuntan el arranque y los errores.", bg=WHITE, fg=MUTED,
                 font=F(8)).pack(anchor="w", pady=(8, 0))

        def paint():
            on = full_log()
            tg.delete("all")
            k = scale
            col = ACCENT if on else "#B5BDB9"
            tg.create_oval(1, 1, 23 * k, 23 * k, fill=col, outline=col)
            tg.create_oval(21 * k, 1, 43 * k, 23 * k, fill=col, outline=col)
            tg.create_rectangle(12 * k, 1, 32 * k, 23 * k, fill=col, outline=col)
            cx = 32 * k if on else 12 * k
            tg.create_oval(cx - 9 * k, 3 * k, cx + 9 * k, 21 * k, fill=WHITE, outline=WHITE)
            t1.configure(text="Log completo activado" if on else "Log completo desactivado")
            t2.configure(text="Se mantiene al volver a abrir la app" if on else "Pulsa el interruptor para activarlo")
            set_border(sw, ACCENT if on else BORDER, 2 if on else 1)
            set_bg(sw, ACCENT_SOFT if on else WHITE)
            p, size, lines = log_file_info()
            since = f" · Activado desde {_LOGSTATE['since']}" if on and _LOGSTATE.get("since") else ""
            info.configure(text=f"Tamaño: {fmt_bytes(size)} · {lines:,} líneas".replace(",", ".") + since)

        def toggle(_e=None):
            set_full_log(not full_log())
            if full_log():
                log_startup_details()
            paint()

        def do_clear():
            if messagebox.askyesno("Diagnóstico", "¿Vaciar el log? Se borrará todo lo apuntado hasta ahora.",
                                   parent=w):
                clear_log()
                paint()
                if diag["viewer"] is not None and diag["viewer"].winfo_exists():
                    diag["reload"](force=True)
        for wid_ in (tg, sw, st_txt, t1, t2):
            wid_.bind("<Button-1>", toggle)
        paint()
        w.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - w.winfo_reqwidth()) // 2
        y = root.winfo_rooty() + (root.winfo_height() - w.winfo_reqheight()) // 3
        w.geometry(f"+{max(0, x)}+{max(0, y)}")

    def open_log_folder():
        p = _LOGSTATE.get("path")
        if p:
            try:
                os.startfile(os.path.dirname(p))
            except Exception:
                pass

    def open_log_viewer():
        if diag["viewer"] is not None and diag["viewer"].winfo_exists():
            diag["viewer"].deiconify()
            diag["viewer"].lift()
            return
        L("diagnostico").info("Visor del log abierto")
        v = tk.Toplevel(root, bg=WHITE)
        diag["viewer"] = v
        v.title("Log de la aplicación — app.log")
        v.geometry(f"{int(980 * scale)}x{int(620 * scale)}")
        try:
            v.iconbitmap(os.path.join(app_dir(), "icono.ico"))
        except tk.TclError:
            pass
        vst = {"level": "Todo", "mtime": None, "size": None, "lines": [], "updated": None}
        bar = tk.Frame(v, bg=WHITE, padx=12, pady=10)
        bar.pack(fill="x")
        tk.Frame(v, bg=LINE, height=1).pack(fill="x")
        seg = tk.Frame(bar, bg="#EEF1EF", padx=3, pady=3)
        seg.pack(side="left")
        seg_btns = {}
        LVL_COL = {"Todo": ACCENT, "Info": INK_2, "Avisos": "#8A4B00", "Errores": "#B42318"}
        for name in ("Todo", "Info", "Avisos", "Errores"):
            b = tk.Label(seg, text=name, bg="#EEF1EF", fg=LVL_COL[name], font=F(9), padx=10, pady=3, cursor="hand2")
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, n=name: (vst.update(level=n), render()))
            seg_btns[name] = b
        sv = tk.StringVar()
        se = tk.Entry(bar, textvariable=sv, relief="flat", font=F(9), highlightthickness=1,
                      highlightbackground=FIELD, highlightcolor=ACCENT)
        se.pack(side="left", fill="x", expand=True, padx=10, ipady=4)
        live = tk.BooleanVar(value=True)
        tk.Checkbutton(bar, text="Seguir en directo", variable=live, bg=WHITE, activebackground=WHITE,
                       selectcolor=WHITE, font=F(9), bd=0, highlightthickness=0).pack(side="left", padx=(0, 8))
        button(bar, "Copiar", lambda: copy_all()).pack(side="left")
        button(bar, "Guardar como…", lambda: save_as()).pack(side="left", padx=(8, 0))
        foot = tk.Frame(v, bg="#F7F8F7", padx=12, pady=4)
        foot.pack(side="bottom", fill="x")
        f_left = tk.Label(foot, text="", bg="#F7F8F7", fg=MUTED, font=F(8))
        f_left.pack(side="left")
        f_right = tk.Label(foot, text="", bg="#F7F8F7", fg=MUTED, font=F(8))
        f_right.pack(side="right")
        body = tk.Frame(v, bg="#FBFCFB")
        body.pack(fill="both", expand=True)
        sb = ttk.Scrollbar(body, orient="vertical")
        sb.pack(side="right", fill="y")
        txt = tk.Text(body, bg="#FBFCFB", fg=INK_2, font=("Consolas", 9), relief="flat", wrap="none",
                      padx=12, pady=8, yscrollcommand=sb.set, spacing1=2, spacing3=2)
        txt.pack(fill="both", expand=True)
        sb.configure(command=txt.yview)
        txt.tag_configure("time", foreground="#8A948F")
        txt.tag_configure("INFO", foreground="#3A6EA5")
        txt.tag_configure("AVISO", foreground="#8A4B00")
        txt.tag_configure("ERROR", foreground="#B42318", font=("Consolas", 9, "bold"))
        txt.tag_configure("errline", background="#FDECEA")
        txt.tag_configure("area", foreground="#5E6A64")
        txt.tag_configure("cont", foreground="#8A948F")
        txt.tag_configure("hit", background="#FFF1A8")

        def read_records():
            p = _LOGSTATE.get("path")
            recs = []
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        line = line.rstrip("\n")
                        m_ = LOG_LINE.match(line)
                        if m_:
                            recs.append([m_.group(2), m_.group(3), m_.group(4), m_.group(5), []])
                        elif recs:
                            recs[-1][4].append(line)
                        elif line.strip():
                            recs.append(["", "INFO", "app", line, []])
            except (OSError, TypeError):
                pass
            return recs

        def render():
            for n, b in seg_btns.items():
                on = n == vst["level"]
                b.configure(bg=WHITE if on else "#EEF1EF", font=F(9, "bold" if on else "normal"))
            recs = vst["lines"]
            n_av = sum(1 for r in recs if r[1] == "AVISO")
            n_er = sum(1 for r in recs if r[1] == "ERROR")
            seg_btns["Avisos"].configure(text=f"Avisos · {n_av}" if n_av else "Avisos")
            seg_btns["Errores"].configure(text=f"Errores · {n_er}" if n_er else "Errores")
            want = {"Todo": None, "Info": "INFO", "Avisos": "AVISO", "Errores": "ERROR"}[vst["level"]]
            qq = sv.get().strip().lower()
            sel = [r for r in recs if (want is None or r[1] == want)
                   and (not qq or qq in (r[2] + " " + r[3] + " " + " ".join(r[4])).lower())]
            shown = sel[-2000:]
            at_end = txt.yview()[1] >= 0.999
            txt.configure(state="normal")
            txt.delete("1.0", "end")
            for r in shown:
                start = txt.index("end-1c")
                txt.insert("end", r[0] + "  ", "time")
                txt.insert("end", f"{r[1]:<5}", r[1])
                txt.insert("end", f" [{r[2]}] ", "area")
                txt.insert("end", r[3] + "\n")
                for c in r[4]:
                    txt.insert("end", "                    " + c + "\n", "cont")
                if r[1] == "ERROR":
                    txt.tag_add("errline", start, "end-1c")
            if qq:
                idx = "1.0"
                while True:
                    idx = txt.search(qq, idx, nocase=True, stopindex="end")
                    if not idx:
                        break
                    end = f"{idx}+{len(qq)}c"
                    txt.tag_add("hit", idx, end)
                    idx = end
            txt.configure(state="disabled")
            if live.get() or at_end:
                txt.see("end")
            f_left.configure(text=f"{len(recs):,} registros".replace(",", ".") +
                             (" · mostrando los últimos 2.000" if len(sel) > 2000 else
                              f" · mostrando {len(sel):,}".replace(",", ".")))

        def reload(force=False):
            p = _LOGSTATE.get("path")
            try:
                stt = os.stat(p)
                sig = (stt.st_mtime, stt.st_size)
            except (OSError, TypeError):
                sig = None
            if force or sig != (vst["mtime"], vst["size"]):
                vst["mtime"], vst["size"] = sig if sig else (None, None)
                vst["lines"] = read_records()
                vst["updated"] = dt.datetime.now()
                render()

        diag["reload"] = reload

        def tick():
            if not v.winfo_exists():
                return
            if live.get():
                reload()
            if vst["updated"]:
                secs = int((dt.datetime.now() - vst["updated"]).total_seconds())
                f_right.configure(text=f"Actualizado hace {secs} s")
            v.after(1000, tick)

        def copy_all():
            data = txt.get("1.0", "end-1c")
            v.clipboard_clear()
            v.clipboard_append(data)

        def save_as():
            dst = filedialog.asksaveasfilename(parent=v, defaultextension=".log", initialfile="app.log",
                                               filetypes=[("Log", "*.log"), ("Texto", "*.txt")])
            if dst:
                try:
                    shutil.copyfile(_LOGSTATE.get("path"), dst)
                except (OSError, TypeError) as e:
                    messagebox.showwarning("Log", f"No se ha podido guardar: {e}", parent=v)

        sv.trace_add("write", lambda *a: render())
        reload(force=True)
        v.after(1000, tick)

    def log_startup_details():
        """Datos de arranque para el log completo (pantalla, carpetas, versiones)."""
        lg = L("inicio")
        try:
            lg.info(f"Pantalla {root.winfo_screenwidth()}×{root.winfo_screenheight()} · "
                    f"DPI {root.winfo_fpixels('1i'):.0f} · escala {scale:.2f} · "
                    f"ventana {root.winfo_width()}×{root.winfo_height()}")
        except tk.TclError:
            pass
        lg.info(f"Carpeta de la app: {os.path.dirname(os.path.dirname(_LOGSTATE.get('path') or ''))}")
        lg.info("Carpetas de copias: " + "; ".join(default_backup_roots()))
        lg.info(f"Salida iPhone: {out_var.get()} · Salida Android: {a_out_var.get()}")
        mods = []
        for mod in ("iphone_backup_decrypt", "PIL", "imageio_ffmpeg", "win32com"):
            try:
                __import__(mod)
                mods.append(mod + " ✓")
            except Exception:
                mods.append(mod + " ✗")
        lg.info("Componentes: " + ", ".join(mods))

    def mem_tick():
        if full_log():
            ram = process_ram_mb()
            thumbs = sum(1 for s_ in vs["widgets"].values() if s_.get("state") == "ok")
            L("memoria").info((f"RAM {ram:.0f} MB" if ram else "RAM desconocida") +
                              f" · {thumbs} miniaturas en memoria · {len(vs['widgets'])} fotos/vídeos en pantalla"
                              f" · pestaña {st.get('tab')} · modo {st.get('mode')}")
        root.after(30000, mem_tick)

    for seq_ in ("<Control-Shift-W>", "<Control-Shift-w>"):
        root.bind_all(seq_, open_diag)

    # --- pestañas ---
    tabs = {}

    def show_tab(name):
        android = st.get("mode") == "android"
        if st["running"] and name != "export":
            return
        if name == "viewer" and android:
            return
        if st.get("tab") != name:
            ui.info(f"Pestaña: {name}")
        st["tab"] = name
        for n, (lbl, line) in tabs.items():
            on = n == name
            lbl.configure(fg=ACCENT if on else "#4A5650", font=F(10, "bold" if on else "normal"))
            line.configure(bg=ACCENT if on else WHITE)
        if name != "viewer":
            audio_pause_current()
        if name in ("viewer", "help"):
            main.pack_forget()
            amain.pack_forget()
            prog.pack_forget()
            (helpf if name == "viewer" else viewer).pack_forget()
            if name == "viewer":
                viewer.pack(fill="both", expand=True)
                open_viewer()
            else:
                helpf.pack(fill="both", expand=True)
        else:
            viewer.pack_forget()
            helpf.pack_forget()
            if not prog.winfo_ismapped():
                (main if not android else amain).pack(fill="both", expand=True)
                (amain if not android else main).pack_forget()
                if android:
                    a_paint_tiles()

    for key, text in (("export", "Exportar"), ("viewer", "Ver conversaciones"), ("help", "Qué se puede hacer")):
        tf = tk.Frame(tabbar, bg=WHITE)
        tf.pack(side="left", padx=(16 if key == "export" else 0, 0))
        tl = tk.Label(tf, text=text, bg=WHITE, fg="#4A5650", font=F(10), padx=16, pady=10, cursor="hand2")
        tl.pack()
        ln = tk.Frame(tf, bg=WHITE, height=2)
        ln.pack(fill="x")
        tl.bind("<Button-1>", lambda e, k=key: show_tab(k))
        tabs[key] = (tl, ln)
    mode_box = tk.Frame(tabbar, bg=WHITE)
    mode_box.pack(side="right", padx=(0, 18))
    tk.Label(mode_box, text="Teléfono:", bg=WHITE, fg=MUTED, font=F(9)).pack(side="left", padx=(0, 8))
    mode_seg = tk.Frame(mode_box, bg="#EEF1EF", padx=3, pady=3)
    mode_seg.pack(side="left")
    mode_btns = {}
    for key, text in (("iphone", "iPhone"), ("android", "Android")):
        mb = tk.Label(mode_seg, text=text, bg="#EEF1EF", fg=INK_2, font=F(10), padx=14, pady=4, cursor="hand2")
        mb.pack(side="left")
        mb.bind("<Button-1>", lambda e, k=key: set_mode(k))
        mode_btns[key] = mb
    tab_info = tk.Label(tabbar, text="", bg=WHITE, fg=MUTED, font=F(9))
    tab_info.pack(side="right", padx=18)

    def paint_mode():
        m = st.get("mode", "iphone")
        for k, mb in mode_btns.items():
            on = k == m
            mb.configure(bg=WHITE if on else "#EEF1EF", fg=ACCENT if on else INK_2,
                         font=F(10, "bold" if on else "normal"))
        vtab = tabs["viewer"][0].master
        if m == "android":
            vtab.pack_forget()          # en Android no hay conversaciones que ver
            tab_info.pack_forget()
            root.title("SalvaChats · Android")
        else:
            vtab.pack(side="left", after=tabs["export"][0].master)
            tab_info.pack(side="right", padx=18, before=mode_box)
            root.title("SalvaChats · iPhone")

    def set_mode(m):
        if st["running"] or st.get("mode", "iphone") == m:
            return
        ui.info(f"Teléfono: {m}")
        st["mode"] = m
        if prog.winfo_ismapped():
            prog.pack_forget()
        paint_mode()
        hst["open_faq"] = None
        show_help_topic("usb" if m == "android" else "copia")
        render_faq()
        show_tab("help" if st.get("tab") == "help" else "export")
        if m == "android":
            a_paint_tiles()
            if ast["folder"] is None:
                a_detect()

    def update_tab_info():
        b = current_backup()
        tab_info.configure(text=f"Copia: {b.device} · {b.model} · {b.date_str.split(' ')[0]}" if b else "")
        if st.get("tab") == "viewer" and b and vs["path"] not in (None, b.path):
            vs["path"] = None
            vs["data_ready"] = False
            open_viewer()

    splash.step(0.8, "Últimos ajustes…")
    # =====================================================================
    # Navegación y proceso
    # =====================================================================
    def show_main():
        if st["running"]:
            return
        prog.pack_forget()
        show_tab("export")
        render_cards()

    def show_progress(android=False):
        main.pack_forget()
        amain.pack_forget()
        prog.pack(fill="both", expand=True)
        cur_stages[:] = A_STAGES if android else STAGES
        for (cv_, lb_), name_ in zip(stage_rows, cur_stages):
            lb_.configure(text=name_)
        p_title.configure(text="Copiando del móvil al PC…" if android else "Guardando tu WhatsApp…", fg=INK)
        p_error.configure(text="")
        p_hint.configure(text="Puede tardar unos minutos. Puedes seguir usando el PC.")
        pbar.configure(value=0)
        p_pct.configure(text="")
        back_err_btn.pack_forget()
        cancel_btn.configure(state="normal", text="Cancelar")
        cancel_btn.pack(side="left")
        r_done.pack_forget()
        rbot.pack_forget()
        r_wait.pack(anchor="w", pady=(14, 0))
        logwin["lines"].clear()
        st["stage"] = 0
        paint_stages(0)

    def start(chats=None):
        if st["sel"] is None:
            messagebox.showwarning("SalvaChats", "Primero elige una copia de seguridad.")
            return
        b = st["backups"][st["sel"]]
        cats = [c for c in ICONS if cat_vars[c].get()]
        if not cats and not chats_var.get():
            messagebox.showwarning("SalvaChats", "Marca al menos una cosa que guardar.")
            return
        if b.encrypted and not pwd_var.get():
            messagebox.showwarning("SalvaChats", "Esta copia está cifrada. Escribe su contraseña.")
            pwd_entry.focus_set()
            return
        set_step(3)
        st["running"] = True
        st["cancel"] = threading.Event()
        cancel_ev = st["cancel"]
        show_progress()

        def progress(i, n):
            if cancel_ev.is_set():
                raise Cancelled()
            q.put(("prog", (i, n)))

        def stage(n):
            if cancel_ev.is_set():
                raise Cancelled()
            q.put(("stage", n))

        def worker():
            try:
                res = run_export(b.path, out_var.get(), pwd_var.get() or None, cats,
                                 by_chat_var.get(), chats_var.get(),
                                 log=lambda m: q.put(("log", m)), progress=progress, stage=stage,
                                 chats=chats)
                q.put(("done", res))
            except Cancelled:
                q.put(("fail", "Cancelado. Lo que ya se había copiado se queda en la carpeta de destino."))
            except Exception as e:
                q.put(("log", traceback.format_exc()))
                q.put(("fail", str(e)))
        ui.info(f"Exportar datos seleccionados · tipos {cats} · salida {out_var.get()}")
        threading.Thread(target=worker, daemon=True).start()

    def cancel():
        ui.info("Cancelar")
        st["cancel"].set()
        cancel_btn.configure(state="disabled", text="Cancelando…")

    def pump():
        try:
            while True:
                kind, val = q.get_nowait()
                if kind == "log":
                    log(val)
                    if not str(val).startswith("Traceback"):
                        L("proceso").info(str(val).rstrip())
                elif kind.startswith("v_"):
                    on_viewer_msg(kind, val)
                elif kind.startswith("a_"):
                    on_android_msg(kind, val)
                elif kind == "apple":
                    on_apple(val)
                elif kind == "cap":
                    b_, cap_ = val
                    if b_.capacity != cap_:
                        b_.capacity = cap_
                        if st["sel"] is not None and st["backups"][st["sel"]] is b_:
                            show_device(b_)
                elif kind == "apple_installed":
                    on_installed(*val)
                elif kind == "stage":
                    st["stage"] = val
                    paint_stages(val)
                    if val >= 3:
                        pbar.configure(value=100)
                        p_pct.configure(text="100 %")
                elif kind == "prog":
                    i, n = val
                    pct = int(i * 100 / max(n, 1))
                    pbar.configure(value=pct)
                    p_pct.configure(text=f"{pct} %   ({i} de {n})")
                elif kind == "done":
                    st["running"] = False
                    paint_stages(len(cur_stages))
                    p_stage.configure(text="Terminado")
                    pbar.configure(value=100)
                    p_pct.configure(text="100 %")
                    p_title.configure(text="Copia terminada")
                    p_hint.configure(text="")
                    cancel_btn.pack_forget()
                    r_wait.pack_forget()
                    st["result"] = val
                    fill_result(val)
                    r_done.pack(fill="x")
                    rbot.pack(side="bottom", anchor="w")
                elif kind == "fail":
                    st["running"] = False
                    p_title.configure(text="No se ha podido terminar", fg=ERROR)
                    p_error.configure(text=val)
                    p_hint.configure(text="")
                    cancel_btn.pack_forget()
                    back_err_btn.pack(side="left")
                    paint_stages(st.get("stage", 0), failed=True)
        except queue.Empty:
            pass
        root.after(100, pump)

    def on_close():
        if st["running"] and not messagebox.askyesno(
                "SalvaChats", "Todavía se está copiando. ¿Seguro que quieres salir?"):
            return
        audio_close_all()
        vjobs.put(("close",))
        vjobs.put(None)
        ajobs.put(None)
        root.after(400, root.destroy)

    def report_error(exc, val, tb):
        txt = "".join(traceback.format_exception(exc, val, tb))
        q.put(("log", txt))
        L("error").error(txt.rstrip())
    root.report_callback_exception = report_error
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.bind_all("<F1>", lambda e: show_tab("help"))
    st["mode"] = "iphone"
    paint_tiles()
    paint_mode()
    show_tab("export")
    if full_log():
        root.after(1500, log_startup_details)
    root.after(30000, mem_tick)

    def fit_window():
        """Abre la ventana con altura suficiente para ver la ficha completa."""
        root.update_idletasks()
        side_h = sum(c.winfo_reqheight() for c in side.winfo_children() if c.winfo_manager()) + int(110 * scale)
        need_h = max(int(740 * scale), side_h, content.winfo_reqheight() + 10,
                     acontent.winfo_reqheight() + 10) + tabbar.winfo_reqheight()
        need_w = max(int(1000 * scale), main.winfo_reqwidth())
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(need_w, sw - 40), min(need_h, sh - 80)
        root.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")

    def open_main():
        splash.step(0.88, "Buscando copias de seguridad…")
        refresh()
        splash.step(0.97, "Abriendo…")
        fit_window()
        splash.step(1.0, "Listo")
        root.deiconify()
        root.lift()
        root.update_idletasks()
        splash.close()
    root.after(10, open_main)
    root.after(100, pump)
    root.after(300, check_apple)
    root.after(1000, poll_capacity)
    root.after(2000, a_poll)
    root.mainloop()


def main():
    ap = argparse.ArgumentParser(description=APP_NAME)
    ap.add_argument("--backup", help="Carpeta de la copia del iPhone (si no, abre la ventana)")
    ap.add_argument("--out", default=default_output_dir())
    ap.add_argument("--password")
    ap.add_argument("--incluir", default="Fotos,Videos",
                    help="Fotos,Videos,Audios,Documentos,Stickers")
    ap.add_argument("--sin-chats", action="store_true")
    ap.add_argument("--plano", action="store_true", help="No ordenar por chat")
    ap.add_argument("--listar", action="store_true", help="Listar copias encontradas")
    a = ap.parse_args()
    if a.listar:
        for b in find_backups():
            print(f"{b.date_str}  {b.device}  iOS {b.ios}  {'cifrada' if b.encrypted else 'sin cifrar'}  {b.path}")
        return
    if not a.backup:
        run_gui()
        return
    run_export(a.backup, a.out, a.password, [c.strip() for c in a.incluir.split(",") if c.strip()],
               by_chat=not a.plano, export_chats=not a.sin_chats)


if __name__ == "__main__":
    main()
