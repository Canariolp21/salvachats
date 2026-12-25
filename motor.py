# -*- coding: utf-8 -*-
"""Motor de SalvaChats: todo lo que no es interfaz.

Lee copias locales del iPhone (con o sin cifrar) y la carpeta de WhatsApp de un Android, exporta, y lleva el
registro (log). Aquí no se importa Qt.
"""
import datetime as dt
import json
import logging
import logging.handlers
import os
import plistlib
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import traceback

from idioma import N, T, decimal

APP_NAME = "SalvaChats"
VERSION = "2.1.0"
LINUX = sys.platform.startswith("linux")
# True cuando se ejecuta el .exe o el AppImage (PyInstaller): todo viene incluido y no hay nada que instalar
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
    if LINUX:
        import linux
        return linux.carpetas_copias()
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
    if LINUX:
        import linux
        return linux.escritorio()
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
    "iPhone12,8": N("iPhone SE (2.ª gen.)"),
    "iPhone13,1": "iPhone 12 mini", "iPhone13,2": "iPhone 12", "iPhone13,3": "iPhone 12 Pro",
    "iPhone13,4": "iPhone 12 Pro Max",
    "iPhone14,4": "iPhone 13 mini", "iPhone14,5": "iPhone 13", "iPhone14,2": "iPhone 13 Pro",
    "iPhone14,3": "iPhone 13 Pro Max", "iPhone14,6": N("iPhone SE (3.ª gen.)"),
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
    if LINUX:
        import linux
        exe = linux.herramienta("ideviceinfo")
    else:
        exe = shutil.which("ideviceinfo")
    if not exe and not LINUX:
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
    26: ("#5FA8DD", "#CFE6F6", "#FFFFFF"),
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


IOS_LOGO_VERSIONS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 26, 27)


def app_dir():
    try:
        return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


def log_path():
    """log\\app.log junto a la app: junto al .exe si es el .exe, junto al .py si no.
    En Linux, en ~/.local/share/SalvaChats/log: el AppImage no se puede escribir por dentro.
    Si esa carpeta no se puede escribir, en la carpeta temporal del sistema."""
    if LINUX:
        base = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share"),
                            "SalvaChats")
    elif FROZEN:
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
    p = _settings_path()
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError, TypeError):
        return {}


def _save_settings(data):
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

    def path_of(self, domain, rel):
        row = self.conn.execute("SELECT fileID FROM Files WHERE domain = ? AND relativePath = ?",
                                (domain, rel)).fetchone()
        p = self._blob(row[0]) if row else None
        return p if p and os.path.isfile(p) else None

    def close(self):
        self.conn.close()


class EncryptedSource:
    def __init__(self, backup_dir, password):
        try:
            from iphone_backup_decrypt import EncryptedBackup
        except ImportError:
            raise RuntimeError(
                T("La copia está cifrada y falta el componente «iphone_backup_decrypt».") + "\n" +
                (T("Vuelve a generar el .exe con Crear_EXE.bat.") if FROZEN else
                 T("Ábrelo con Iniciar.sh: lo instala solo." if LINUX else "Ábrelo con Iniciar.bat: lo instala solo.")))
        if not password:
            raise RuntimeError(T("La copia está cifrada: escribe la contraseña de la copia de seguridad."))
        self.eb = EncryptedBackup(backup_directory=backup_dir, passphrase=password)
        try:
            self.eb.test_decryption()
        except Exception:
            raise RuntimeError(T("No se pudo descifrar la copia. ¿La contraseña es correcta?"))
        self._tmpdir = tempfile.mkdtemp(prefix="wa_manifest_")
        mpath = os.path.join(self._tmpdir, "Manifest.db")
        try:
            self.eb.save_manifest_file(mpath)
            self.conn = sqlite3.connect(mpath)
        except BaseException:
            shutil.rmtree(self._tmpdir, ignore_errors=True)
            raise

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
                    who = T("Yo")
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
                    parts.append("<" + T("adjunto: {archivo}", archivo=shown) + ">")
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


KIND_LABEL = {"foto": N("Foto"), "video": N("Vídeo"), "audio": N("Audio"), "doc": N("Documento"),
              "sticker": N("Sticker")}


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
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else decimal(f"{n:.1f} {unit}")
        n /= 1024


class ViewerData:
    """Abre una copia para consultar los chats. Úsala siempre desde el mismo hilo."""

    def __init__(self, backup_dir, password=None):
        self.backup_dir = backup_dir
        self.src = open_source(backup_dir, password)
        self.tmp = tempfile.mkdtemp(prefix="wa_visor_")
        try:
            self._abrir()
        except Exception:
            self.close()
            raise

    def _abrir(self):
        files = self.src.list_files()
        self.index = {}
        for domain, rel in files:
            if "Media/" in rel.replace("\\", "/"):
                self.index[media_key(rel)] = (domain, rel)
        fset = set(files)
        db = next(((d, r) for d, r in files if r == "ChatStorage.sqlite" and d in WA_SHARED_DOMAINS), None) \
            or next(((d, r) for d, r in files if r == "ChatStorage.sqlite"), None)
        if not db:
            raise RuntimeError(T("Esta copia no contiene la base de datos de WhatsApp."))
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

    @staticmethod
    def _resumen(text, kind, me):
        return ((T("Tú:") + " ") if me else "") + (str(text).replace("\n", " ") if text
                                                   else T(KIND_LABEL[kind]) if kind in KIND_LABEL else "")

    def chats(self):
        last = {}
        q = ("SELECT m.ZCHATSESSION, m.ZMESSAGEDATE, m.ZTEXT, " + self._col(self.mcols, "m", "ZMESSAGETYPE") +
             ", m.ZISFROMME, i.ZMEDIALOCALPATH, " + self._col(self.mcols, "m", "ZGROUPMEMBER") +
             " FROM ZWAMESSAGE m JOIN (SELECT ZCHATSESSION c, MAX(Z_PK) pk FROM ZWAMESSAGE GROUP BY ZCHATSESSION) t "
             "ON m.Z_PK = t.pk LEFT JOIN ZWAMEDIAITEM i ON i.ZMESSAGE = m.Z_PK")
        for chat, date, text, mtype, me, mpath, member in self.conn.execute(q):
            quien = "" if me or member not in self.db.members else self.db.members[member] + ": "
            last[chat] = (apple_ts(date), quien + self._resumen(text, media_kind(mpath, mtype), me))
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
        """{chat: {pk, date, preview}} con el mensaje más reciente de cada chat que contiene el texto."""
        like = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        out = {}
        # Con MAX(), SQLite devuelve las demás columnas de esa misma fila
        for chat, date, pk, txt, me in self.conn.execute(
                "SELECT ZCHATSESSION, MAX(ZMESSAGEDATE), Z_PK, ZTEXT, ZISFROMME FROM ZWAMESSAGE "
                "WHERE ZTEXT LIKE ? ESCAPE '\\' GROUP BY ZCHATSESSION", (like,)):
            i = (txt or "").lower().find(text.lower())
            corto = ("…" + txt[i - 15:]) if i > 25 else (txt or "")
            out[chat] = {"pk": pk, "date": apple_ts(date), "preview": self._resumen(corto, None, me)}
        return out

    def stats(self, pk):
        total = self.conn.execute("SELECT COUNT(*) FROM ZWAMESSAGE WHERE ZCHATSESSION = ?", (pk,)).fetchone()[0]
        counts = {}
        for (mpath,) in self.conn.execute(
                "SELECT i.ZMEDIALOCALPATH FROM ZWAMEDIAITEM i JOIN ZWAMESSAGE m ON i.ZMESSAGE = m.Z_PK "
                "WHERE m.ZCHATSESSION = ? AND i.ZMEDIALOCALPATH IS NOT NULL AND i.ZMEDIALOCALPATH <> ''", (pk,)):
            k = media_kind(mpath)
            counts[k] = counts.get(k, 0) + 1
        return total, counts

    @staticmethod
    def _filtro(only_media):
        return " AND i.ZMEDIALOCALPATH IS NOT NULL AND i.ZMEDIALOCALPATH <> ''" if only_media else ""

    def position(self, chat, msg_pk, only_media=False):
        """Cuántos mensajes del chat son más nuevos que ese."""
        r = self.conn.execute("SELECT ZMESSAGEDATE FROM ZWAMESSAGE WHERE Z_PK = ?", (msg_pk,)).fetchone()
        if not r or r[0] is None:
            return 0
        return self.conn.execute(
            "SELECT COUNT(*) FROM ZWAMESSAGE m LEFT JOIN ZWAMEDIAITEM i ON i.ZMESSAGE = m.Z_PK "
            "WHERE m.ZCHATSESSION = ? AND (m.ZMESSAGEDATE > ? OR (m.ZMESSAGEDATE = ? AND m.Z_PK > ?))" +
            self._filtro(only_media), (chat, r[0], r[0], msg_pk)).fetchone()[0]

    def messages(self, pk, limit=150, only_media=False, skip=0):
        """Mensajes de más antiguo a más nuevo, saltando los 'skip' más nuevos. Devuelve
        (mensajes, filas leídas, si quedan más antiguos)."""
        mc, ic = self.mcols, self.icols
        sel = ", ".join([
            "m.Z_PK", "m.ZMESSAGEDATE", "m.ZISFROMME", "m.ZTEXT", self._col(mc, "m", "ZMESSAGETYPE"),
            self._col(mc, "m", "ZGROUPMEMBER"), self._col(mc, "m", "ZPUSHNAME"),
            "i.ZMEDIALOCALPATH", self._col(ic, "i", "ZTITLE"), self._col(ic, "i", "ZMOVIEDURATION"),
            self._col(ic, "i", "ZFILESIZE")])
        q = (f"SELECT {sel} FROM ZWAMESSAGE m LEFT JOIN ZWAMEDIAITEM i ON i.ZMESSAGE = m.Z_PK "
             f"WHERE m.ZCHATSESSION = ?{self._filtro(only_media)} "
             "ORDER BY m.ZMESSAGEDATE DESC, m.Z_PK DESC LIMIT ? OFFSET ?")
        rows = self.conn.execute(q, (pk, limit + 1, skip)).fetchall()
        has_more = len(rows) > limit
        rows = rows[:limit][::-1]
        n = len(rows)
        partner, jid = self.db.sessions.get(pk, ("", ""))
        group = jid.endswith("@g.us")
        out = []
        for (mpk, date, me, text, mtype, member, push, mpath, title, dur, size) in rows:
            kind = media_kind(mpath, mtype)
            if not text and not kind:
                continue
            if me or not group:
                who = ""
            elif member and member in self.db.members:
                who = self.db.members[member]
            elif isinstance(push, bytes):
                who = push.decode("utf-8", "ignore") or partner
            else:
                who = str(push) if push else partner
            out.append({"pk": mpk, "date": apple_ts(date), "me": bool(me), "who": who,
                        "text": str(text) if text else "",
                        "kind": kind, "mpath": mpath, "available": bool(mpath) and media_key(mpath) in self.index,
                        "title": title or (os.path.basename(mpath) if mpath else ""),
                        "secs": float(dur or 0), "size": fmt_size(size)})
        return out, n, has_more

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

    def read_path(self, mpath):
        """Ruta para leer el archivo: en copias sin cifrar, el original (sin duplicarlo en el disco)."""
        ent = self.index.get(media_key(mpath))
        if ent and isinstance(self.src, PlainSource):
            return self.src.path_of(*ent)
        return self.local_file(mpath) if ent else None

    def image_paths(self, m):
        """Archivos con los que se puede pintar una foto, un vídeo o un sticker, del mejor al peor."""
        if m["kind"] != "video":
            yield self.read_path(m["mpath"])
        for thumb in (os.path.splitext(m["mpath"])[0] + ".thumb", m["mpath"] + ".thumb"):
            if media_key(thumb) in self.index:
                yield self.read_path(thumb)

    def close(self):
        for cosa in (getattr(self, "db", None), self.src):
            try:
                if cosa:
                    cosa.close()
            except Exception:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)


def run_export(backup_dir, out_dir, password=None, categories=("Fotos", "Videos"),
               by_chat=True, export_chats=True, log=print, progress=None, stage=None, chats=None):
    categories = set(categories)
    stage = stage or (lambda n: None)
    nchats = 0
    log(T("Copia de seguridad: {ruta}", ruta=backup_dir))
    info = BackupInfo(backup_dir)
    log(T("Dispositivo: {nombre}", nombre=info.device) + f"  ·  iOS {info.ios}  ·  {info.date_str}  ·  " +
        (T("Cifrada") if info.encrypted else T("Sin cifrar")))
    if info.encrypted:
        log(T("Descifrando la lista de archivos (puede tardar un minuto)…"))
    L("exportar").info(f"Exportar · tipos {sorted(categories)} · por chat {by_chat} · chats {export_chats} · "
                       f"selección {len(chats) if chats else 'todos'} · contraseña {'sí' if password else 'no'}")
    src = open_source(backup_dir, password)
    stage(1)
    tmp = tempfile.mkdtemp(prefix="wa_db_")
    try:
        files = src.list_files()
        if not files:
            raise RuntimeError(
                T("Esta copia no contiene datos de WhatsApp.\n"
                  "Asegúrate de que WhatsApp está instalado en el iPhone y de hacer una copia "
                  "de seguridad completa en «este ordenador» (no en iCloud)."))
        log(T("Archivos de WhatsApp en la copia: {n}", n=len(files)))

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
                log(T("Chats encontrados: {n}", n=len(chatdb.sessions)))
            except sqlite3.Error as e:
                log(T("Aviso: no se pudo leer la base de chats ({error}). Se copiará el multimedia sin ordenar.", error=e))
        else:
            log(T("Aviso: no se encontró ChatStorage.sqlite. Se copiará el multimedia sin ordenar por chat."))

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

        log(T("Multimedia a guardar: {lista}", lista=", ".join(f"{T(CAT_FOLDER[k])}: {v}" for k, v in sorted(counts.items()))
              or T("nada")))

        # 3) Copia
        copied = 0
        if wanted:
            log(T("Copiando archivos…"))
            copied = src.extract_many(wanted, progress=progress)
            for p, when in dates.items():
                try:
                    ts = when.timestamp()
                    os.utime(p, (ts, ts))
                except OSError:
                    pass
        log(T("Archivos guardados: {n}", n=copied))

        # 4) Chats en texto
        stage(3)
        if chatdb and export_chats:
            log(T("Exportando conversaciones a texto…"))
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
            log(T("Conversaciones exportadas: {n}", n=nchats))

        # 5) Copia de la base de datos
        if db_entry:
            ddir = os.path.join(out_dir, "_base_de_datos")
            os.makedirs(ddir, exist_ok=True)
            for fn in os.listdir(tmp):
                if fn.startswith("ChatStorage.sqlite"):
                    shutil.copyfile(os.path.join(tmp, fn), os.path.join(ddir, fn))
        if chatdb:
            chatdb.close()
        log("\n" + T("Listo. Todo está en: {ruta}", ruta=out_dir))
        stage(4)
        return {"copied": copied, "counts": counts, "chats": nchats, "out": out_dir}
    finally:
        src.close()
        shutil.rmtree(tmp, ignore_errors=True)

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
        return decimal(f"{n / 1e9:.1f} GB")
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
    Devuelve una lista de dicts. En Windows necesita pywin32 y llamarse desde un hilo con COM."""
    if LINUX:
        import linux
        return linux.moviles_android()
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
            raise RuntimeError(T("No se encuentra la carpeta de WhatsApp en el móvil. "
                                 "Comprueba que está desbloqueado y en «Transferencia de archivos»."))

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
            raise IOError(T("No se ha podido copiar {archivo}", archivo=entry.name))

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
    log(T("{n} archivos que cumplen lo elegido (de {total} en el móvil)", n=len(todo), total=len(entries)))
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
                log(T("No se ha podido copiar {archivo}", archivo=e.key) + f": {ex}")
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
    log(T("Copiados: {n}, ya estaban: {ya}, errores: {mal}", n=sum(counts.values()), ya=skipped, mal=errors))
    return {"out": out_dir, "counts": counts, "skipped": skipped, "errors": errors,
            "bytes": copied_bytes, "android": True}


def _run_hidden(cmd, timeout=60):
    import subprocess
    env = None
    if LINUX:
        import linux
        env = linux.entorno()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env,
                          creationflags=flags, encoding="utf-8", errors="replace")


def detect_apple_app():
    """Devuelve {'found': bool, 'name': str, 'appid': str|None, 'exe': str|None}.
    En Linux, found indica si están los componentes para conectar el iPhone."""
    if LINUX:
        import linux
        return {"found": linux.hay_iphone(), "name": "", "appid": None, "exe": None}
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
    return False, tail or T("winget terminó con código {codigo}", codigo=r.returncode)


class Cancelled(Exception):
    pass
