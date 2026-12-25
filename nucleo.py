# -*- coding: utf-8 -*-
"""Estado de la app y trabajo en segundo plano.

La interfaz nunca toca la copia ni el móvil: deja encargos aquí y recibe los resultados por la señal
'mensaje' (tipo, datos). Hay un hilo para el visor y otro para el móvil Android, porque ni sqlite ni los
objetos COM de Windows se pueden compartir entre hilos.
"""
import itertools
import os
import queue
import sys
import threading
import time
import traceback

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QImageReader

import motor
from idioma import T
from motor import L

TIPOS = ("Fotos", "Videos", "Audios", "Documentos", "Stickers")
PAGINA = 150


def leer_imagen(ruta, w, h, cubrir=True):
    """Imagen reducida para que llene (cubrir) o quepa en w×h. Los JPEG se decodifican ya reducidos."""
    r = QImageReader(ruta)
    r.setDecideFormatFromContent(True)
    r.setAutoTransform(True)
    t = r.size()
    if t.isValid():
        girada = bool(r.transformation().value & 4)      # 90° o 270°
        caja = QSize(h, w) if girada else QSize(w, h)
        modo = Qt.AspectRatioMode.KeepAspectRatioByExpanding if cubrir else Qt.AspectRatioMode.KeepAspectRatio
        nuevo = t.scaled(caja, modo)
        if nuevo.width() < t.width():
            r.setScaledSize(nuevo)
    im = r.read()
    return im if not im.isNull() else None


def medida_imagen(ruta):
    r = QImageReader(ruta)
    r.setDecideFormatFromContent(True)
    t = r.size()
    if not t.isValid() or t.isEmpty():
        return None
    return (t.height(), t.width()) if r.transformation().value & 4 else (t.width(), t.height())


class Nucleo(QObject):
    mensaje = Signal(str, object)

    def __init__(self):
        super().__init__()
        s = motor._load_settings()
        self.modo = "iphone"
        self.copias, self.sel, self.extra = [], None, []
        self.clave = ""
        self.salida = motor.default_output_dir()
        self.tipos, self.a_tipos = {"Fotos", "Videos"}, {"Fotos", "Videos"}
        self.por_chat = self.en_texto = self.enviados = self.no_repetir = True
        self.a_salida = os.path.join(os.path.dirname(self.salida), "WhatsApp_Android")
        self.desde = self.hasta = ""
        self.oscuro = bool(s.get("oscuro"))
        self.ejecutando = False
        self.cancelar = threading.Event()
        self.apple = None
        self._cap = False
        self.copiando = None         # Linux: para cancelar la copia del iPhone que se está haciendo
        # visor
        self.v_ruta, self.v_estado, self.v_error, self.chats, self.v_chat = None, "nada", "", [], None
        self.vivas = set()           # mensajes en pantalla: solo se preparan sus fotos
        self._vq, self._n = queue.PriorityQueue(), itertools.count()
        # android
        self.a_movil = self.a_carpeta = self.a_origen = self.a_archivos = self.a_cuenta = None
        self.a_contando = self.a_buscando = False
        self._aq = queue.Queue()
        self._hilos = [threading.Thread(target=f, daemon=True, name=n)
                       for f, n in ((self._hilo_visor, "visor"), (self._hilo_android, "android"))]
        for h in self._hilos:
            h.start()

    def _di(self, tipo, datos=None):
        try:
            self.mensaje.emit(tipo, datos)
        except RuntimeError:         # la app ya se está cerrando
            pass

    def _suelto(self, fn):
        threading.Thread(target=fn, daemon=True).start()

    # ------------------------------------------------------------ copias
    @property
    def copia(self):
        return self.copias[self.sel] if self.sel is not None and self.sel < len(self.copias) else None

    def buscar_copias(self):
        antes = self.copia.path if self.copia else None
        self.copias = motor.find_backups(self.extra)
        rutas = [b.path for b in self.copias]
        self.sel = rutas.index(antes) if antes in rutas else (0 if rutas else None)

    def anyadir_carpeta(self, d):
        """Busca copias en una carpeta elegida a mano. True si había alguna."""
        self.extra.append(d)
        self.buscar_copias()
        base = os.path.normcase(os.path.normpath(d))
        for i, b in enumerate(self.copias):
            if os.path.normcase(b.path).startswith(base):
                self.sel = i
                return True
        self.extra.remove(d)
        return False

    def anyadir_copia(self, ruta):
        """Vuelve a buscar y elige la copia recién hecha."""
        self.buscar_copias()
        self.sel = next((i for i, b in enumerate(self.copias) if b.path == ruta), self.sel)

    def mirar_capacidad(self):
        b = self.copia
        if b is None or self._cap:
            return
        self._cap = True

        def f():
            try:
                self._di("cap", (b, motor.connected_capacity(
                    b.udid or os.path.basename(os.path.normpath(b.path)))))
            finally:
                self._cap = False
        self._suelto(f)

    # ------------------------------------------------------------ Dispositivos Apple
    def mirar_apple(self):
        def f():
            i = motor.detect_apple_app()
            L("apple").info(f"Dispositivos Apple/iTunes: {'encontrado' if i['found'] else 'no encontrado'}")
            self._di("apple", i)
        self._suelto(f)

    def instalar_apple(self):
        self._suelto(lambda: self._di("apple_instalado", motor.install_apple_devices()))

    # ------------------------------------------------------------ copia del iPhone (Linux)
    def hacer_copia(self, carpeta):
        import linux
        self.copiando = ev = threading.Event()

        def f():
            try:
                fin = ("hecha", linux.hacer_copia(carpeta, lambda e, d: self._di("copia", (e, d)), ev))
            except motor.Cancelled:
                fin = ("cancelada", None)
            except Exception as e:
                L("copia").error("La copia del iPhone falló:\n" + traceback.format_exc().rstrip())
                fin = ("fallo", str(e) or repr(e))
            self.copiando = None
            self._di("copia", fin)
        self._copia = threading.Thread(target=f, daemon=True)
        self._copia.start()

    # ------------------------------------------------------------ exportar
    def _avisos(self):
        """Funciones de progreso que comprueban si se ha pulsado Cancelar y no saturan la ventana."""
        ev, ult = self.cancelar, [0.0]

        def progreso(i, n):
            if ev.is_set():
                raise motor.Cancelled()
            t = time.monotonic()
            if i == n or t - ult[0] > .1:
                ult[0] = t
                self._di("prog", (i, n))

        def etapa(n):
            if ev.is_set():
                raise motor.Cancelled()
            self._di("etapa", n)
        return dict(progress=progreso, stage=etapa, log=lambda m: self._di("log", m))

    def _exportando(self, fn):
        try:
            self._di("fin", fn())
        except motor.Cancelled:
            self._di("fallo", T("Cancelado. Lo que ya se había copiado se queda en la carpeta de destino."))
        except Exception as e:
            L("exportar").error("La exportación falló:\n" + traceback.format_exc().rstrip())
            self._di("log", traceback.format_exc())
            self._di("fallo", str(e) or repr(e))

    def exportar(self, chats=None):
        b, clave, salida = self.copia, self.clave or None, self.salida
        tipos, por_chat, texto = [t for t in TIPOS if t in self.tipos], self.por_chat, self.en_texto
        self.ejecutando, self.cancelar = True, threading.Event()
        av = self._avisos()
        self._suelto(lambda: self._exportando(lambda: motor.run_export(
            b.path, salida, clave, tipos, por_chat, texto, chats=chats, **av)))

    def exportar_android(self, d0, d1):
        self.ejecutando, self.cancelar = True, threading.Event()
        self._aq.put(("export", dict(
            out_dir=self.a_salida, categories=[t for t in TIPOS if t in self.a_tipos], include_sent=self.enviados,
            date_from=d0, date_to=d1, skip_copied=self.no_repetir, entries=self.a_archivos, **self._avisos())))

    # ------------------------------------------------------------ visor
    def pedir(self, tipo, *datos, prio=0):
        """Encargo para el visor. Las fotos (prio=1) van después de lo demás y la última pedida, primero."""
        n = next(self._n)
        self._vq.put((prio, -n if prio else n, (tipo, *datos)))

    def abrir_visor(self):
        """Abre en el visor la copia elegida, si no lo está ya."""
        b = self.copia
        if b is None:
            self.v_estado, self.v_ruta, self.chats = "sin_copia", None, []
        elif self.v_ruta == b.path and self.v_estado in ("abriendo", "listo"):
            return
        elif b.encrypted and not self.clave:
            self.v_estado, self.v_ruta, self.chats = "sin_clave", None, []
        else:
            self.v_estado, self.v_ruta, self.chats, self.v_chat = "abriendo", b.path, [], None
            self.pedir("abrir", b.path, self.clave or None)

    def _hilo_visor(self):
        d, lg = None, L("visor")
        while True:
            _p, _n, (tipo, *a) = self._vq.get()
            t0 = time.time()
            try:
                if tipo == "salir":
                    if d:
                        d.close()
                    return
                if tipo == "abrir":
                    if d:
                        d.close()
                        d = None
                    d = motor.ViewerData(*a)
                    chats = d.chats()
                    lg.info(f"{len(chats)} chats leídos en {time.time() - t0:.2f} s")
                    self._di("v_chats", (a[0], chats))
                elif d is None:
                    continue
                elif tipo == "chats":
                    self._di("v_chats", (d.backup_dir, d.chats()))
                elif tipo == "info":
                    self._di("v_info", (a[0], d.stats(a[0])))
                elif tipo == "msgs":
                    gen, chat, solo, hueco, salto, meta, limite = a
                    if meta is not None:             # abrir el chat por un mensaje encontrado
                        salto = max(0, d.position(chat, meta, solo) - PAGINA // 2)
                    msgs, n, mas = d.messages(chat, limite, solo, salto)
                    if isinstance(d.src, motor.PlainSource):
                        for m in msgs:
                            if m["available"] and m["kind"] in ("foto", "video"):
                                m["wh"] = next((x for r in d.image_paths(m) if r and (x := medida_imagen(r))), None)
                    lg.info(f"Chat {chat}: {len(msgs)} mensajes (salto {salto}) en {time.time() - t0:.2f} s")
                    self._di("v_msgs", (gen, hueco, salto, msgs, n, mas))
                elif tipo == "buscar":
                    r = d.search(a[0])
                    lg.info(f"Búsqueda ({len(a[0])} caracteres): {len(r)} chats en {time.time() - t0:.2f} s")
                    self._di("v_buscar", (a[0], r))
                elif tipo == "foto":
                    m, w, h = a
                    if m["pk"] not in self.vivas:
                        continue                      # ya no está en pantalla
                    im = next((x for r in d.image_paths(m) if r and (x := leer_imagen(r, w, h))), None)
                    self._di("v_foto", (m["pk"], im))
                elif tipo == "grande":
                    m, w, h = a
                    im = next((x for r in d.image_paths(m) if r and (x := leer_imagen(r, w, h, False))), None)
                    self._di("v_grande", (m["pk"], im))
                elif tipo == "ruta":                  # audio o vídeo para reproducir, u onda de un audio
                    m, para = a
                    if para == "onda" and m["pk"] not in self.vivas:
                        self._di("v_ruta", (m, para, None))
                        continue
                    self._di("v_ruta", (m, para, d.read_path(m["mpath"])))
                elif tipo == "archivo":
                    m = a[0]
                    self._di("v_archivo", d.local_file(m["mpath"], m["title"] if m["kind"] == "doc" else None))
            except Exception as e:
                lg.error(f"Visor, tarea «{tipo}» falló:\n" + traceback.format_exc().rstrip())
                if tipo == "abrir":
                    self._di("v_fallo", (a[0], str(e) or repr(e)))
                elif tipo == "archivo":
                    self._di("v_archivo", None)
                elif tipo == "ruta":
                    self._di("v_ruta", (*a, None))
                elif tipo in ("foto", "grande"):
                    self._di("v_" + tipo, (a[0]["pk"], None))

    # ------------------------------------------------------------ Android
    def buscar_movil(self):
        if not self.a_buscando and not self.ejecutando:
            self.a_buscando = True
            self._aq.put(("detect",))

    def contar(self, origen, que):
        self.a_origen, self.a_contando, self.a_cuenta, self.a_archivos = origen, True, None, None
        self._aq.put(("scan", origen, que))

    def _hilo_android(self):
        fuente, ultimo, lg = None, None, L("android")
        while True:
            tipo, *a = self._aq.get()
            try:
                if tipo == "salir":
                    return
                if tipo == "detect":
                    ok = True
                    if sys.platform == "win32":
                        try:
                            import win32com.client  # noqa: F401
                        except Exception:
                            ok = False
                    elif motor.LINUX:
                        import linux
                        ok = linux.hay_android()
                    moviles = motor.find_android_phones() if ok else []
                    firma = (ok, [(p["name"], p["storage"], p["media"], p["locked"]) for p in moviles])
                    if firma != ultimo:
                        ultimo = firma
                        lg.info(f"Detección USB: componentes {'sí' if ok else 'no'} · {len(moviles)} móviles")
                    self._di("a_moviles", (ok, moviles))
                elif tipo == "scan":
                    origen, que = a
                    if fuente:
                        fuente.close()
                    if isinstance(que, str):
                        fuente = motor.FolderAndroidSource(que)
                    elif motor.LINUX:
                        import linux
                        fuente = linux.FuenteMtp(que)
                    else:
                        fuente = motor.MtpAndroidSource(que)
                    if isinstance(que, str) and not fuente.media:
                        self._di("a_contado", (origen, None, T("En esa carpeta no está la carpeta de WhatsApp.")))
                        continue
                    self._di("a_contado", (origen, motor.scan_android(fuente), None))
                elif tipo == "export":
                    self._exportando(lambda: motor.run_android_export(fuente, **a[0]))
            except Exception as e:
                lg.error(f"Tarea «{tipo}» falló:\n" + traceback.format_exc().rstrip())
                if tipo == "scan":
                    self._di("a_contado", (a[0], None, str(e) or repr(e)))
                elif tipo == "detect":
                    self._di("a_moviles", (True, []))

    def cerrar(self):
        self.cancelar.set()
        self.pedir("salir", prio=-1)
        self._aq.put(("salir",))
        for h in self._hilos:
            h.join(3)
        if self.copiando:
            self.copiando.set()
            self._copia.join(25)


