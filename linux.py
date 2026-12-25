# -*- coding: utf-8 -*-
"""Lo que solo hace falta en Linux: hacer la copia del iPhone, ver qué falta por instalar y leer un Android por cable.

En Linux no existe «Dispositivos Apple». La copia la hace idevicebackup2, de libimobiledevice: va dentro del AppImage
y, si se abre desde el código, se usa la del sistema. El móvil Android se lee por la carpeta que prepara GVfs, la parte
del escritorio que muestra los móviles en el gestor de archivos. Aquí no se importa Qt.
"""
import os
import pty
import re
import select
import shutil
import signal
import subprocess
import time
from urllib.parse import unquote

import motor
from idioma import T
from motor import L

HERRAMIENTAS = ("idevice_id", "idevicepair", "ideviceinfo", "idevicebackup2")
PAQUETES = {        # programa de instalación: (orden, paquetes para el iPhone, paquetes para Android)
    "apt": ("sudo apt install", "usbmuxd libimobiledevice-utils", "gvfs-backends gvfs-fuse"),
    "dnf": ("sudo dnf install", "usbmuxd libimobiledevice-utils", "gvfs-mtp gvfs-fuse"),
    "pacman": ("sudo pacman -S", "usbmuxd libimobiledevice", "gvfs-mtp"),
    "zypper": ("sudo zypper install", "usbmuxd imobiledevice-tools", "gvfs-backends gvfs-fuse"),
}


def entorno():
    """Entorno para llamar a programas del sistema: sin las rutas de bibliotecas que añade el AppImage."""
    e = dict(os.environ)
    antes = e.pop("LD_LIBRARY_PATH_ORIG", None)
    if antes:
        e["LD_LIBRARY_PATH"] = antes
    elif motor.FROZEN:
        e.pop("LD_LIBRARY_PATH", None)
    return e


def _orden(cmd, timeout=15):
    """Ejecuta una orden y devuelve (código, texto), con los mensajes en inglés para poder leerlos."""
    e = entorno()
    e["LC_ALL"] = "C.UTF-8"
    if os.path.isabs(cmd[0]):                 # las nuestras llevan su propio OpenSSL
        e["OPENSSL_CONF"] = "/dev/null"
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           timeout=timeout, env=e)
        return r.returncode, r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired) as ex:
        return -1, str(ex)


def abrir(ruta):
    """Abre un archivo o una carpeta con el programa que tenga puesto el escritorio."""
    try:
        subprocess.Popen(["xdg-open", ruta], env=entorno(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except OSError:
        return False


def escritorio():
    """Carpeta del Escritorio según el sistema (puede tener otro nombre o estar en otro sitio)."""
    home = os.path.expanduser("~")
    conf = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "user-dirs.dirs")
    try:
        with open(conf, encoding="utf-8") as fh:
            m = re.search(r'^\s*XDG_DESKTOP_DIR="(.*)"', fh.read(), re.M)
        d = os.path.normpath(m.group(1).replace("$HOME", home)) if m else ""
        return d if os.path.isdir(d) and d != os.path.normpath(home) else None
    except OSError:
        return None


# --------------------------------------------------------------------------
# Componentes
# --------------------------------------------------------------------------

def herramienta(nombre):
    """Ruta de una herramienta de libimobiledevice: la del AppImage o, si no, la del sistema."""
    p = os.path.join(motor.app_dir(), "libimobiledevice", "bin", nombre)
    return p if os.access(p, os.X_OK) else shutil.which(nombre)


def instalar(que):
    """Orden de la terminal que instala lo que falta ('iphone' o 'android') en esta distribución."""
    for prog, (orden, iphone, android) in PAQUETES.items():
        if shutil.which(prog):
            return f"{orden} {iphone if que == 'iphone' else android}"
    return PAQUETES["apt"][1 if que == "iphone" else 2]


def hay_iphone():
    """¿Está todo lo necesario para hablar con un iPhone? usbmuxd siempre es el del sistema."""
    usbmuxd = shutil.which("usbmuxd", path=os.environ.get("PATH", "") + ":/usr/sbin:/usr/local/sbin:/sbin")
    return bool(usbmuxd or os.path.exists("/var/run/usbmuxd")) and all(herramienta(h) for h in HERRAMIENTAS)


# --------------------------------------------------------------------------
# Copia de seguridad del iPhone
# --------------------------------------------------------------------------

def carpetas_copias():
    """Carpetas donde la app ha guardado copias; la primera es la última que se eligió."""
    d = [c for c in motor._load_settings().get("copias_iphone") or [] if isinstance(c, str)]
    return d or [os.path.join(os.path.expanduser("~"), "SalvaChats", "Copias_iPhone")]


def recordar_carpeta(carpeta):
    motor._save_settings({"copias_iphone": [carpeta] + [c for c in carpetas_copias() if c != carpeta]})


PROGRESO = re.compile(r"\]\s+(\d+)% Finished")
ERROR = re.compile(r"ErrorCode (\d+): (.*)")


def _esperar(cancelar, segundos):
    if cancelar.wait(segundos):
        raise motor.Cancelled()


def _buscar_iphone(avisar, cancelar):
    while True:
        _c, t = _orden([herramienta("idevice_id"), "-l"])
        udids = {x.split()[0] for x in t.splitlines() if re.fullmatch(r"[0-9A-Fa-f-]{25,40}(\s.*)?", x.strip())}
        if len(udids) == 1:
            return udids.pop()
        avisar("varios" if udids else "conectar", None)
        _esperar(cancelar, 2)


def _emparejar(udid, avisar, cancelar):
    """Espera a que el iPhone esté desbloqueado y se haya pulsado «Confiar»."""
    par = herramienta("idevicepair")
    while True:
        _c, t = _orden([par, "-u", udid, "validate"])
        if "SUCCESS" in t:
            return
        if "passcode is set" not in t:
            _c, t = _orden([par, "-u", udid, "pair"], 60)
            if "SUCCESS" in t:
                return
        if "denied the trust" in t:
            raise RuntimeError(T("En el iPhone se ha pulsado «No confiar». Desconecta el cable, vuelve a conectarlo y "
                                 "pulsa «Confiar»."))
        if "No device found" in t:
            raise RuntimeError(T("El iPhone se ha desconectado."))
        L("copia").info("Emparejar: " + t.strip().replace(udid, "…")[:200])
        avisar("desbloquear" if "passcode is set" in t else "confiar", None)
        _esperar(cancelar, 3)


def _motivo(codigo, texto):
    """Explica por qué no ha terminado la copia."""
    m = ERROR.findall(texto)
    n = int(m[-1][0]) if m else 0
    if n == 105:
        return T("No hay espacio suficiente en el disco para la copia. Elige otra carpeta.")
    if n == 208 or "Device locked" in texto:
        return T("El iPhone se ha bloqueado. Desbloquéalo y vuelve a intentarlo.")
    if "cancelled the backup process on the device" in texto:
        return T("La copia se ha cancelado en el iPhone.")
    if "Could not receive from mobilebackup2" in texto or "No device found" in texto:
        return T("El iPhone se ha desconectado.")
    malas = [x.strip() for x in texto.splitlines() if x.startswith(("ERROR", "ErrorCode", "Could not"))]
    return T("No se ha podido hacer la copia.") + " " + (malas[-1] if malas else f"idevicebackup2: {codigo}")


def hacer_copia(carpeta, avisar, cancelar):
    """Hace la copia del iPhone conectado en carpeta/<identificador> y devuelve esa ruta.

    avisar(estado, dato): conectar, varios, desbloquear, confiar, preparando (nombre), codigo o copiando (0-100).
    Si ya había una copia de ese iPhone en la carpeta, solo se añade lo nuevo.
    """
    lg = L("copia")
    udid = _buscar_iphone(avisar, cancelar)
    _emparejar(udid, avisar, cancelar)
    c, nombre = _orden([herramienta("ideviceinfo"), "-u", udid, "-k", "DeviceName"])
    avisar("preparando", nombre.strip() if c == 0 else "iPhone")
    os.makedirs(carpeta, exist_ok=True)
    e = entorno()
    e.update(LC_ALL="C.UTF-8", OPENSSL_CONF="/dev/null")
    # Con una terminal simulada, idevicebackup2 escribe cada línea al momento
    lee, escribe = pty.openpty()
    try:
        p = subprocess.Popen([herramienta("idevicebackup2"), "-u", udid, "backup", carpeta], env=e, close_fds=True,
                             stdin=subprocess.DEVNULL, stdout=escribe, stderr=escribe, start_new_session=True)
    except OSError:
        os.close(lee)
        raise
    finally:
        os.close(escribe)
    lg.info(f"Copia del iPhone en {carpeta}")
    cola, ultimo, parando = "", -1, None      # cola: el final de lo que va escribiendo
    try:
        while True:
            if cancelar.is_set() and parando is None:
                parando = time.monotonic()
                p.send_signal(signal.SIGINT)
            if parando and time.monotonic() - parando > 20:
                p.kill()
            if select.select([lee], [], [], .5)[0]:
                try:
                    b = os.read(lee, 65536)
                except OSError:               # el programa ha terminado
                    b = b""
                if not b:
                    break
                antes = len(cola)
                cola += b.decode("utf-8", "replace").replace("\r", "\n")
                nuevo = cola[max(0, antes - 80):]
                hechos = PROGRESO.findall(nuevo)
                if hechos and int(hechos[-1]) != ultimo:
                    ultimo = int(hechos[-1])
                    avisar("copiando", min(100, ultimo))
                elif ultimo < 0 and "Waiting for passcode" in nuevo:
                    avisar("codigo", None)
                cola = cola[-8000:]
            elif p.poll() is not None:
                break
        codigo = p.wait(30)
    finally:
        os.close(lee)
        if p.poll() is None:
            p.kill()
            p.wait()
    if "Backup Successful" in cola:
        lg.info("Copia del iPhone terminada")
        return os.path.join(carpeta, udid)
    if parando:
        raise motor.Cancelled()
    t = _motivo(codigo, cola)
    lg.error(f"Copia del iPhone sin terminar (código {codigo}): {t}")
    raise RuntimeError(t)


# --------------------------------------------------------------------------
# Android por cable (GVfs)
# --------------------------------------------------------------------------
_intentos = {}      # dirección del móvil: cuándo se intentó abrir por última vez


def _gvfs():
    d = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(d, "gvfs")


def hay_android():
    return bool(shutil.which("gio")) and os.path.isdir(_gvfs()) and \
        any(os.path.exists(os.path.join(d, "gvfs", "mounts", "mtp.mount")) for d in
            (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") + ["/usr/share"])


def _listar(texto):
    """De la salida de «gio mount -li», {dirección mtp: (nombre, ¿abierto?)}."""
    out, nombre = {}, ""
    for ln in texto.splitlines():
        ln = ln.strip()
        if m := re.match(r"(?:Volume|Drive)\(\d+\): (.*)", ln):
            nombre = m.group(1)
        elif m := re.match(r"activation_root=(mtp://\S+)", ln):
            out.setdefault(m.group(1).rstrip("/"), (nombre, False))
        elif m := re.match(r"Mount\(\d+\): (.*) -> (mtp://\S+)", ln):
            out[m.group(2).rstrip("/")] = (m.group(1), True)
    return out


def _carpeta(uri):
    """Carpeta de GVfs de un móvil abierto."""
    quien = unquote(uri[len("mtp://"):])
    try:
        for d in os.listdir(_gvfs()):
            if d.startswith("mtp:") and unquote(d.split("host=", 1)[-1]) == quien:
                return os.path.join(_gvfs(), d)
    except OSError:
        pass
    return None


def moviles_android():
    """Móviles conectados por USB, con los mismos datos que motor.find_android_phones() en Windows."""
    _c, t = _orden(["gio", "mount", "-li"])
    vistos, out = _listar(t), []
    for u in set(_intentos) - set(vistos):
        del _intentos[u]                      # se ha desconectado
    for uri, (nombre, abierto) in vistos.items():
        if not abierto and time.monotonic() - _intentos.get(uri, -99) > 15:
            _intentos[uri] = time.monotonic()
            c, t = _orden(["gio", "mount", uri], 30)
            if c:
                L("android").info("El móvil no se ha podido abrir: " + t.strip()[:200])
        raiz = _carpeta(uri)
        info = {"id": uri, "name": nombre or "Android", "storage": None, "media": None, "capacity": None,
                "free": None, "locked": True, "root": None}
        try:
            discos = sorted(os.listdir(raiz)) if raiz else []
        except OSError:
            discos = []
        info["locked"] = not discos
        for d in discos:
            p = os.path.join(raiz, d)
            media = next((x for x in motor.ANDROID_MEDIA_PATHS if os.path.isdir(os.path.join(p, *x))), None)
            if info["storage"] is None or media:
                info.update(storage=d, media=media, root=p)
                try:
                    s = shutil.disk_usage(p)
                    info["capacity"], info["free"] = s.total or None, s.free or None
                except OSError:
                    pass
            if media:
                break
        out.append(info)
    return out


class FuenteMtp(motor.FolderAndroidSource):
    """Lee la carpeta Media de WhatsApp de un móvil conectado por USB."""

    def __init__(self, movil):
        self.name, self.root = movil["name"], movil["root"]
        p = os.path.join(self.root or "", *(movil["media"] or ()))
        if not self.root or not os.path.isdir(p):
            raise RuntimeError(T("No se encuentra la carpeta de WhatsApp en el móvil. "
                                 "Comprueba que está desbloqueado y en «Transferencia de archivos»."))
        self.media = [p]

    def copy(self, entry, dst):
        try:
            shutil.copyfile(entry.ref, dst)
            if os.path.getsize(dst) == entry.size:
                return
        except OSError:
            pass
        # Plan B: algunos móviles no dejan leer por partes y hay que pedir el archivo entero
        c, t = _orden(["gio", "copy", entry.ref, dst], 60 + entry.size / 1e6)
        if c or not os.path.isfile(dst) or os.path.getsize(dst) != entry.size:
            if os.path.isfile(dst):
                os.remove(dst)
            raise OSError(t.strip()[:200] or T("No se ha podido copiar {archivo}", archivo=entry.name))
