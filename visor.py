# -*- coding: utf-8 -*-
"""Pestaña «Ver conversaciones».

Para no gastar memoria ni procesador en chats de miles de mensajes:
  * los mensajes se piden a la copia por páginas y se sueltan los que quedan muy lejos;
  * solo existen como widgets las burbujas que están en pantalla o cerca;
  * las fotos se preparan reducidas, en segundo plano, y solo las que se ven;
  * hay un único reproductor para todos los audios y vídeos, que se crea la primera vez que hace falta.
"""
import array
import math
import os
import time
from bisect import bisect_left
from collections import OrderedDict, deque

from PySide6.QtCore import (QAbstractListModel, QEvent, QModelIndex, QObject, QPointF, QRect, QRectF, QSize, Qt,
                            QTimer, QUrl, Signal)
from PySide6.QtGui import (QColor, QGuiApplication, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap,
                           QShortcut, QTextLayout, QTextOption)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListView, QMenu, QScrollArea, QStyle, QStyledItemDelegate,
                               QVBoxLayout, QWidget)

from base import BOLD, C, F, SEMI, Buscador, boton, etiqueta, marco, pintar_icono, preguntar, recurso, tema
from idioma import N, T, decimal, fecha_larga, miles
from motor import LINUX, L, KIND_LABEL
from nucleo import PAGINA
from pantallas import UNO_VARIOS, abrir_ruta

COLORES = ("#C2410C", "#2B62A8", "#6A45B5", "#B4307F", "#17714B", "#8A4B00", "#4A5650", "#0E7C8A")
FALTA = {"foto": N("Foto no incluida en la copia"), "video": N("Vídeo no incluido en la copia"),
         "audio": N("Audio no incluido en la copia"), "doc": N("Documento no incluido en la copia"),
         "sticker": N("Sticker no incluido en la copia")}
TIPO_CAT = (("foto", "Fotos"), ("video", "Videos"), ("audio", "Audios"), ("doc", "Documentos"))
# Archivos que el sistema puede ejecutar al abrirlos: se pregunta antes
PELIGROSOS = {".exe", ".bat", ".cmd", ".com", ".scr", ".msi", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".ps1", ".lnk",
              ".hta", ".reg", ".pif", ".jar", ".cpl", ".msc", ".url", ".appref-ms", ".sh",
              ".desktop", ".run", ".appimage", ".deb", ".rpm", ".py"}
IZQ = Qt.MouseButton.LeftButton
PAGINAS_MAX = 8          # páginas de mensajes en memoria (8 × 150)
FOTOS_MAX = 40           # fotos reducidas en memoria
MARGEN = 700             # píxeles por encima y por debajo de la vista que se preparan
BARRAS = 48              # barras de la onda de un audio


def mmss(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}" if s < 3600 else f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def color_de(nombre):
    return QColor(COLORES[sum(map(ord, nombre or "?")) % len(COLORES)])


def pintar_avatar(p, r, nombre):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color_de(nombre))
    p.drawEllipse(r)
    p.setPen(QColor("#FFFFFF"))
    p.setFont(F(int(r.height() * .42), SEMI))
    p.drawText(r, Qt.AlignmentFlag.AlignCenter, (nombre or "?").strip()[:1].upper() or "?")


# ---------------------------------------------------------------- lista de chats
class Modelo(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.chats, self.filas, self.texto, self.hallados = [], [], "", {}

    def poner(self, chats=None, texto=None, hallados=None):
        self.chats = self.chats if chats is None else chats
        self.texto = self.texto if texto is None else texto.strip().lower()
        self.hallados = hallados or {}
        q = self.texto
        self.beginResetModel()
        self.filas = [(c, self.hallados.get(c["pk"])) for c in self.chats
                      if not q or q in (c["name"] or "").lower() or c["pk"] in self.hallados]
        self.endResetModel()

    def fila_de(self, pk):
        return next((i for i, (c, _h) in enumerate(self.filas) if c["pk"] == pk), -1)

    def rowCount(self, _p=QModelIndex()):
        return len(self.filas)

    def data(self, i, rol=Qt.ItemDataRole.DisplayRole):
        if rol == Qt.ItemDataRole.UserRole:
            return self.filas[i.row()]
        if rol == Qt.ItemDataRole.DisplayRole:
            return self.filas[i.row()][0]["name"]
        return None


class Delegado(QStyledItemDelegate):
    def sizeHint(self, _o, _i):
        return QSize(200, 74)

    def paint(self, p, o, i):
        chat, hallado = i.data(Qt.ItemDataRole.UserRole)
        d = hallado or chat
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(o.rect)
        if o.state & (QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_MouseOver):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C("tint" if o.state & QStyle.StateFlag.State_Selected else "soft"))
            p.drawRoundedRect(r.adjusted(6, 3, -6, -3), 11, 11)
        pintar_avatar(p, QRectF(r.x() + 16, r.y() + 14, 46, 46), chat["name"])
        x, w = r.x() + 74, r.width() - 92
        f = d["date"].strftime("%d/%m/%y") if d["date"] else ""
        p.setFont(F(12))
        fw = p.fontMetrics().horizontalAdvance(f)
        p.setPen(C("muted"))
        p.drawText(QRectF(x + w - fw, r.y() + 16, fw + 2, 20), Qt.AlignmentFlag.AlignVCenter, f)
        p.setFont(F(15, SEMI))
        p.setPen(C("ink"))
        p.drawText(QRectF(x, r.y() + 14, w - fw - 8, 23), Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(chat["name"], Qt.TextElideMode.ElideRight, int(w - fw - 8)))
        p.setFont(F(13))
        p.setPen(C("accent" if hallado else "muted"))
        p.drawText(QRectF(x, r.y() + 38, w, 21), Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(d["preview"][:200], Qt.TextElideMode.ElideRight, int(w)))
        p.restore()


# ---------------------------------------------------------------- reproducción
class Reproductor(QObject):
    """Un único QMediaPlayer que cambia de archivo (crear y destruir uno por burbuja bloqueaba la ventana).
    'm' es el mensaje que suena; su burbuja puede no existir si se ha desplazado fuera de la vista."""
    cambio = Signal(object)          # mensaje cuyo aspecto ha cambiado
    fallo = Signal(object)

    def __init__(self, padre):
        super().__init__(padre)
        self.pl = self.m = None
        self.cuadro, self.pos, self.vel, self._salto = QImage(), 0.0, 1.0, None

    def _crear(self):
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
        self.MP = QMediaPlayer
        self.pl, self.salida = QMediaPlayer(self), QAudioOutput(self)
        self.pl.setAudioOutput(self.salida)
        self.sink = QVideoSink(self)
        self.pl.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._cuadro)
        self.pl.positionChanged.connect(self._avance)
        self.pl.playbackStateChanged.connect(lambda _s: self.m and self.cambio.emit(self.m))
        self.pl.mediaStatusChanged.connect(self._estado)
        self.pl.errorOccurred.connect(self._error)

    def iniciar(self, m, ruta, desde=0.0):
        self.parar()
        if self.pl is None:
            self._crear()
        self.m, self.vel, self._salto = m, m.get("_vel", 1.0), desde or None
        self.pl.setSource(QUrl.fromLocalFile(ruta))
        self.pl.setPlaybackRate(self.vel)
        self.pl.play()
        self.cambio.emit(m)

    def dura(self):
        return (self.pl.duration() / 1000 if self.pl and self.pl.duration() > 0 else 0) or self.m["secs"] or 1

    def _avance(self, ms):
        if self.m:
            self.pos = min(1.0, ms / 1000 / self.dura())
            self.cambio.emit(self.m)

    def _cuadro(self, f):
        if self.m and self.m["kind"] == "video" and f.isValid():
            self.cuadro = f.toImage()
            self.cambio.emit(self.m)

    def _estado(self, s):
        E = self.MP.MediaStatus
        if s in (E.LoadedMedia, E.BufferedMedia) and self._salto:
            salto, self._salto = self._salto, None
            self.pl.setPosition(int(salto * self.dura() * 1000))
        if s == E.EndOfMedia and self.m:
            QTimer.singleShot(0, self, self._fin)

    def _fin(self):
        if self.m and self.pl.mediaStatus() == self.MP.MediaStatus.EndOfMedia:
            self.parar()

    def _error(self, _e, texto):
        m = self.m
        if m:
            L("visor").warning(f"No se puede reproducir {os.path.basename(m['mpath'])}: {texto}")
            QTimer.singleShot(0, self, lambda: (self.parar(), self.fallo.emit(m)))

    def suena(self, m):
        return self.es(m) and self.pl.playbackState() == self.MP.PlaybackState.PlayingState

    def es(self, m):
        return self.m is not None and self.m["pk"] == m["pk"]

    def alternar(self):
        if self.suena(self.m):
            self.pl.pause()
        else:
            self.pl.play()

    def pausar(self):
        if self.m and self.suena(self.m):
            self.pl.pause()

    def ir(self, frac):
        self.pos = min(1.0, max(0.0, frac))
        self.pl.setPosition(int(self.pos * self.dura() * 1000))
        self.cambio.emit(self.m)

    def velocidad(self, v):
        self.pl.setPlaybackRate(v)

    def parar(self):
        m, self.m = self.m, None
        if m:
            self.pl.stop()
            self.pl.setSource(QUrl())        # suelta el archivo de la copia
            self.cuadro, self.pos = QImage(), 0.0
            self.cambio.emit(m)


class Ondas(QObject):
    """Dibuja la onda real de cada audio que se ve, de uno en uno y a baja resolución."""
    lista = Signal(object)

    def __init__(self, nucleo, padre):
        super().__init__(padre)
        self.nu, self.cola, self.m, self.dec = nucleo, deque(), None, None

    def pedir(self, m):
        if "_onda" in m or m.get("_onda_pedida") or not 0 < m["secs"] < 900:
            return
        m["_onda_pedida"] = True
        self.cola.append(m)
        self._sig()

    def vaciar(self):
        for m in self.cola:
            m["_onda_pedida"] = False
        self.cola.clear()

    def _sig(self):
        while self.m is None and self.cola:
            m = self.cola.pop()
            if m["pk"] in self.nu.vivas:
                self.m = m
                self.nu.pedir("ruta", m, "onda", prio=1)
            else:
                m["_onda_pedida"] = False

    def ruta(self, m, ruta):
        if self.m is not m:
            return
        if not ruta:
            m["_onda_pedida"] = False
            return self._hecho()
        if self.dec is None:
            from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
            f = QAudioFormat()
            f.setSampleRate(8000)
            f.setChannelCount(1)
            f.setSampleFormat(QAudioFormat.SampleFormat.Int16)
            self.dec = QAudioDecoder(self)
            self.dec.setAudioFormat(f)
            self.dec.bufferReady.connect(self._trozo)
            self.dec.finished.connect(self._fin)
            self.dec.error.connect(lambda _e: QTimer.singleShot(0, self, self._mal))
        self.picos, self.n = [0] * BARRAS, 0
        self.por = max(1, int(m["secs"] * 8000 / BARRAS))
        self.dec.setSource(QUrl.fromLocalFile(ruta))
        self.dec.start()
        return None

    def _trozo(self):
        b = self.dec.read()
        if self.m is None or not b.isValid():
            return
        s = array.array("h", bytes(b.constData())[:b.byteCount() // 2 * 2])
        for i in range(0, len(s), 80):
            k = min(BARRAS - 1, (self.n + i) // self.por)
            t = s[i:i + 80:4]
            self.picos[k] = max(self.picos[k], max(t), -min(t))
        self.n += len(s)

    def _fin(self):
        if self.m is not None:
            mx = max(self.picos)
            self.m["_onda"] = [(x / mx) ** .8 for x in self.picos] if mx > 200 else None
            self.lista.emit(self.m)
            self._hecho()

    def _mal(self):
        if self.m is not None:
            self.m["_onda"] = None
            self._hecho()

    def _hecho(self):
        self.m = None
        if self.dec:
            self.dec.stop()
            self.dec.setSource(QUrl())       # suelta el archivo y deja el decodificador a cero
        QTimer.singleShot(0, self, self._sig)


# ---------------------------------------------------------------- piezas de una burbuja
class Medio(QWidget):
    """Base de lo que va dentro de una burbuja (foto, vídeo, audio o documento)."""

    def __init__(self, padre, m, conv):
        super().__init__(padre)
        self.m, self.conv, self.rep = m, conv, conv.rep
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):
        if e.button() == IZQ:
            self.pulsar(e.position())
        else:
            super().mousePressEvent(e)


class Audio(Medio):
    def pulsar(self, pt):
        m, x = self.m, pt.x()
        if x > 288:
            m["_vel"] = {1.0: 1.5, 1.5: 2.0, 2.0: 1.0}[m.get("_vel", 1.0)]
            if self.rep.es(m):
                self.rep.velocidad(m["_vel"])
        elif x >= 50:
            f = min(1.0, max(0.0, (x - 54) / 226))
            if self.rep.es(m):
                self.rep.ir(f)
            else:
                self.conv.reproducir(m, f)
        elif self.rep.es(m):
            self.rep.alternar()
        else:
            self.conv.reproducir(m)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        m, onda = self.m, self.m.get("_onda")
        pos = self.rep.pos if self.rep.es(m) else 0.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("accent"))
        p.drawEllipse(QRectF(2, 3, 40, 40))
        pintar_icono(p, "pausa" if self.rep.suena(m) else "play", QRectF(11, 12, 22, 22), C("onaccent"))
        for i in range(BARRAS):
            p.setBrush(C("accent") if i / BARRAS < pos else C("wave"))
            h = max(3.0, onda[i] * 27) if onda else 3.0
            p.drawRoundedRect(QRectF(54 + i * 4.75, 18 - h / 2, 2.9, h), 1.4, 1.4)
        if pos:
            p.setBrush(C("accent"))
            p.drawEllipse(QPointF(54 + pos * 226, 18), 5.5, 5.5)
        p.setPen(C("muted"))
        p.setFont(F(12))
        s = m["secs"] or (self.rep.dura() if self.rep.es(m) else 0)
        p.drawText(QRectF(54, 34, 150, 16), Qt.AlignmentFlag.AlignVCenter,
                   f"{mmss(pos * s)} / {mmss(s)}" if pos else mmss(s) if s else "")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("mine2" if m["me"] else "other2"))
        p.drawRoundedRect(QRectF(290, 8, 38, 22), 11, 11)
        p.setPen(C("ink2"))
        p.setFont(F(12, SEMI))
        p.drawText(QRectF(290, 8, 38, 22), Qt.AlignmentFlag.AlignCenter, decimal(f"{m.get('_vel', 1.0):g}×"))


def pintar_imagen(p, r, im, cubrir=True):
    """Dibuja la imagen llenando el hueco (recorta lo que sobra) o entera."""
    if not cubrir:
        s = QSize(im.size()).scaled(r.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
        d = QRectF(0, 0, s.width(), s.height())
        d.moveCenter(r.center())
        p.drawImage(d, im)
        return
    k = max(r.width() / im.width(), r.height() / im.height())
    w, h = r.width() / k, r.height() / k
    p.drawImage(r, im, QRectF((im.width() - w) / 2, (im.height() - h) / 2, w, h))


class Imagen(Medio):
    """Foto, sticker o vídeo con esquinas redondeadas. El vídeo se ve aquí mismo."""

    def pulsar(self, pt):
        m = self.m
        if m["kind"] != "video":
            self.conv.ampliar.emit(m)
        elif not self.rep.es(m):
            self.conv.reproducir(m)
        elif pt.y() > self.height() - 26:
            self.rep.ir((pt.x() - 10) / (self.width() - 20))
        else:
            self.rep.alternar()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r, m = QRectF(self.rect()), self.m
        video, sticker = m["kind"] == "video", m["kind"] == "sticker"
        mio = video and self.rep.es(m)
        im = self.rep.cuadro if mio and not self.rep.cuadro.isNull() else self.conv.fotos.get(m["pk"])
        if not sticker:
            cam = QPainterPath()
            cam.addRoundedRect(r, 9, 9)
            p.setClipPath(cam)
            p.fillRect(r, QColor("#1C2622") if video else C("mine2" if m["me"] else "other2"))
        if im:
            pintar_imagen(p, r, im, not sticker and not (mio and im is self.rep.cuadro))
        elif not video:
            c = r.center()
            pintar_icono(p, "Stickers" if sticker else "Fotos", QRectF(c.x() - 18, c.y() - 18, 36, 36), C("muted"))
        if not video:
            return
        p.setPen(Qt.PenStyle.NoPen)
        if not self.rep.suena(m):
            c = r.center()
            p.setBrush(QColor(0, 0, 0, 140))
            p.drawEllipse(c, 29, 29)
            pintar_icono(p, "play", QRectF(c.x() - 17, c.y() - 17, 34, 34), "#FFFFFF")
        if mio:
            p.setBrush(QColor(255, 255, 255, 110))
            p.drawRoundedRect(QRectF(10, r.height() - 14, r.width() - 20, 4), 2, 2)
            p.setBrush(QColor("#FFFFFF"))
            p.drawRoundedRect(QRectF(10, r.height() - 14, (r.width() - 20) * self.rep.pos, 4), 2, 2)
        elif m["secs"]:
            t = mmss(m["secs"])
            p.setFont(F(12, SEMI))
            w = p.fontMetrics().horizontalAdvance(t)
            p.setBrush(QColor(0, 0, 0, 140))
            p.drawRoundedRect(QRectF(8, r.height() - 30, w + 36, 22), 11, 11)
            pintar_icono(p, "Videos", QRectF(15, r.height() - 27, 16, 16), "#FFFFFF")
            p.setPen(QColor("#FFFFFF"))
            p.drawText(QRectF(35, r.height() - 30, w + 4, 22), Qt.AlignmentFlag.AlignVCenter, t)


class Documento(Medio):
    def pulsar(self, _pt):
        self.conv.abrir.emit(self.m)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        m = self.m
        ext = os.path.splitext(m["mpath"])[1].upper().lstrip(".")[:4] or "DOC"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("mine2" if m["me"] else "other2"))
        p.drawRoundedRect(self.rect(), 9, 9)
        p.setBrush(QColor("#C0392B" if ext == "PDF" else "#2B62A8"))
        p.drawRoundedRect(QRectF(10, 9, 38, 40), 6, 6)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(F(11, BOLD))
        p.drawText(QRectF(10, 9, 38, 40), Qt.AlignmentFlag.AlignCenter, ext)
        p.setFont(F(14, SEMI))
        t = T("Abrir")
        w = p.fontMetrics().horizontalAdvance(t)
        p.setPen(C("accent"))
        p.drawText(QRectF(308 - w, 0, w + 2, 58), Qt.AlignmentFlag.AlignVCenter, t)
        p.setPen(C("ink"))
        p.drawText(QRectF(58, 9 if m["size"] else 18, 240 - w, 22), Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(m["title"] or T("Documento"), Qt.TextElideMode.ElideMiddle, 240 - w))
        p.setPen(C("muted"))
        p.setFont(F(12))
        p.drawText(QRectF(58, 31, 190, 17), Qt.AlignmentFlag.AlignVCenter, m["size"])


# ---------------------------------------------------------------- burbujas
_AJUSTE = QTextOption()
_AJUSTE.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)


def medir(texto, fuente, maxw):
    """Ancho, alto y ancho de la última línea del texto ajustado."""
    w = h = ult = 0.0
    for parrafo in texto.split("\n"):
        q = QTextLayout(parrafo or " ", fuente)
        q.setTextOption(_AJUSTE)
        q.beginLayout()
        while (ln := q.createLine()).isValid():
            ln.setLineWidth(maxw)
            ult = ln.naturalTextWidth()
            w = max(w, ult)
            h += ln.height()
        q.endLayout()
    return int(w + 3), int(h + 2), ult


PAD, COLA = 10, 8


def medida_medio(m, dentro):
    if m["kind"] == "audio":
        return 330, 50
    if m["kind"] == "doc":
        return 320, 58
    if m["kind"] == "sticker":
        return 150, 150
    a, b = m.get("wh") or (4, 3)
    w = min(340, dentro)
    h = w * b / a
    if h > 400:
        w, h = max(190, 400 * a / b), 400
    return round(w), round(max(120, h))


class Fila:
    """Un mensaje o una fecha, con su sitio en la conversación. No es un widget."""
    __slots__ = ("m", "dia", "primera", "maxw", "w", "h", "y", "medio", "txt", "texto")

    def __init__(self, m=None, dia=None, primera=False):
        self.m, self.dia, self.primera, self.maxw = m, dia, primera, None
        self.medio = self.txt = None
        self.texto = ""
        if dia:
            self.texto = fecha_larga(dia)
            self.w, self.h = medir(self.texto, F(12, SEMI), 500)[0] + 28, 28

    @property
    def clave(self):
        return self.m["pk"] if self.m else self.dia

    def falta(self):
        return bool(self.m["kind"]) and not self.m["available"]

    def ajustar(self, maxw):
        if self.dia or self.maxw == maxw:
            return
        self.maxw = maxw
        m = self.m
        x0 = PAD + (0 if m["me"] else COLA)
        dentro = maxw - 2 * PAD - COLA
        y, w = 7, 0
        hora = 58 if m["me"] else 38
        if self.primera and m["who"]:
            w = min(dentro, medir(m["who"], F(13, SEMI), 400)[0])
            y += 20
        self.medio = self.txt = None
        self.texto = m["text"]
        if self.falta():
            self.texto = T(FALTA[m["kind"]]) + ("\n" + m["text"] if m["text"] else "")
        elif m["kind"]:
            mw, mh = medida_medio(m, dentro)
            self.medio = QRect(x0, y + 2, mw, mh)
            w = max(w, mw)
            y += mh + 6
        if self.texto:
            tw, th, ult = medir(self.texto, F(15, cursiva=self.falta()), dentro if not self.medio else w)
            self.txt = QRect(x0, y, tw + 2, th)
            y += th
            w = max(w, tw + 2)
            if ult + hora + 8 <= w:
                y -= 13
            elif not self.medio and ult + hora + 8 <= dentro:
                w = max(w, int(ult + hora + 8))
                y -= 13
        elif m["kind"] == "audio":
            y -= 14
        w = max(w, hora)
        self.w, self.h = w + 2 * PAD + COLA, y + 22


class Burbuja(QWidget):
    CLASES = {"foto": Imagen, "video": Imagen, "sticker": Imagen, "audio": Audio, "doc": Documento}

    def __init__(self, padre, f, conv):
        super().__init__(padre)
        self.f, self.conv, self.medio = f, conv, None
        m = f.m
        if f.medio:
            self.medio = self.CLASES[m["kind"]](self, m, conv)
        self.txt = None
        if f.texto:
            self.txt = QLabel(f.texto, self)
            self.txt.setTextFormat(Qt.TextFormat.PlainText)
            self.txt.setWordWrap(True)
            self.txt.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.txt.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            self.txt.setStyleSheet(f"font-size:15px; font-style:{'italic' if f.falta() else 'normal'};")
        self.colocar()

    def colocar(self):
        f = self.f
        if self.medio:
            self.medio.setGeometry(f.medio)
        if self.txt:
            self.txt.setGeometry(f.txt)
        self.setFixedSize(f.w, f.h)

    def contextMenuEvent(self, e):
        m, menu = self.f.m, QMenu(self)
        sel = self.txt.selectedText() if self.txt else ""
        if sel or m["text"]:
            menu.addAction(T("Copiar lo seleccionado") if sel else T("Copiar el texto"),
                           lambda: QGuiApplication.clipboard().setText(sel or m["text"]))
        if self.medio:
            menu.addAction(T("Abrir con otro programa" if LINUX else "Abrir con Windows"), lambda: self.conv.abrir.emit(m))
        if not menu.isEmpty():
            menu.exec(e.globalPos())
        menu.deleteLater()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        m = self.f.m
        yo, W, H = m["me"], self.width(), self.height() - 1
        r = QRectF(0 if yo else COLA, 0, W - COLA, H - 1)
        f = QPainterPath()
        f.addRoundedRect(r, 12, 12)
        if self.f.primera:
            c = QPainterPath()
            if yo:
                c.moveTo(r.right() - 14, 0)
                c.lineTo(W - 1, 0)
                c.lineTo(r.right(), 11)
                c.lineTo(r.right() - 14, 15)
            else:
                c.moveTo(COLA + 14, 0)
                c.lineTo(1, 0)
                c.lineTo(COLA, 11)
                c.lineTo(COLA + 14, 15)
            c.closeSubpath()
            f = f.united(c)
        p.fillPath(f.translated(0, 1), C("shadow") if not tema.oscuro else QColor(0, 0, 0, 60))
        p.fillPath(f, C("mine" if yo else "other"))
        if self.conv.brillo == m["pk"]:
            p.setPen(QPen(C("accent"), 2))
            p.drawPath(f)
        if self.f.primera and m["who"]:
            col = color_de(m["who"])
            p.setPen(col.lighter(170) if tema.oscuro else col)
            p.setFont(F(13, SEMI))
            ancho = r.width() - 2 * PAD
            p.drawText(QRectF(r.x() + PAD, 6, ancho + 2, 20), Qt.AlignmentFlag.AlignVCenter,
                       p.fontMetrics().elidedText(m["who"], Qt.TextElideMode.ElideRight, int(ancho + 2)))
        p.setPen(C("muted"))
        p.setFont(F(11))
        der = r.right() - PAD
        if yo:
            pintar_icono(p, "leido", QRectF(der - 16, H - 21, 17, 17), C("info"))
            der -= 20
        if m["date"]:
            p.drawText(QRectF(der - 60, H - 22, 60, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       m["date"].strftime("%H:%M"))


class Fecha(QWidget):
    medio = None

    def __init__(self, padre, f):
        super().__init__(padre)
        self.f = f
        self.setFixedSize(f.w, f.h)

    def colocar(self):
        pass

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("chip"))
        p.drawRoundedRect(self.rect(), 9, 9)
        p.setPen(C("muted"))
        p.setFont(F(12, SEMI))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.f.texto)


class Lienzo(QWidget):
    nota, color = "", "muted"

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(e.rect(), C("chat"))
        if self.nota:
            p.setPen(C(self.color))
            p.setFont(F(15))
            p.drawText(self.rect().adjusted(40, 40, -40, -40),
                       Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.nota)


class Conversacion(QScrollArea):
    ampliar = Signal(object)
    abrir = Signal(object)

    def __init__(self, nucleo):
        super().__init__()
        self.nu = nucleo
        self.rep = Reproductor(self)
        self.rep.cambio.connect(self._repintar)
        self.rep.fallo.connect(self.abrir)
        self.ondas = Ondas(nucleo, self)
        self.ondas.lista.connect(self._repintar)
        self.lienzo = Lienzo()
        self.setWidget(self.lienzo)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.sb = self.verticalScrollBar()
        self.sb.setSingleStep(28)
        self.sb.valueChanged.connect(self._mover)
        self.gen, self.chat, self.solo, self.meta, self.brillo = 0, None, False, None, None
        self.fotos = OrderedDict()          # pk -> QImage reducida, o None si no se puede ver
        self.pedidas = set()
        self.quiere = None                  # (mensaje, punto) que se va a reproducir
        self._reajuste = QTimer(self, singleShot=True, interval=60)
        self._reajuste.timeout.connect(self._redimensionar)
        self._vacia()

    def _vacia(self):
        self.paginas, self.salto, self.mas, self.cargando = deque(), 0, False, False
        self.filas, self.ys, self.vivos = [], [], {}

    # --- mensajes
    def limpiar(self, nota="", error=False):
        self.rep.parar()
        self.quiere = None
        self.ondas.vaciar()
        for w in self.vivos.values():
            w.hide()
            w.deleteLater()
        self._vacia()
        self.gen += 1
        self.fotos.clear()
        self.pedidas.clear()
        self.nu.vivas = set()
        self.lienzo.nota, self.lienzo.color = nota, "error" if error else "muted"
        self.lienzo.resize(self.viewport().size())
        self.lienzo.update()

    def mostrar(self, chat, solo=False, meta=None):
        self.limpiar(T("Cargando mensajes…"))
        self.chat, self.solo, self.meta = chat, solo, meta
        self.cargando = True
        self.nu.pedir("msgs", self.gen, chat, solo, "nuevo", 0, meta, PAGINA)

    def recibir(self, datos):
        gen, hueco, salto, msgs, n, mas = datos
        if gen != self.gen:
            return
        self.cargando = False
        self.lienzo.nota = ""
        sb = self.sb
        if hueco == "arriba":
            self.paginas.appendleft((msgs, n))
            self.mas = mas
            while len(self.paginas) > PAGINAS_MAX:
                self.salto += self.paginas.pop()[1]
            self._con_ancla()
        elif hueco == "abajo":
            self.salto = salto
            self.paginas.append((msgs, n))
            while len(self.paginas) > PAGINAS_MAX:
                self.paginas.popleft()
                self.mas = True
            self._con_ancla()
        else:
            self.paginas, self.salto, self.mas = deque([(msgs, n)]), salto, mas
            self._montar()
            f = next((f for f in self.filas if f.m and f.m["pk"] == self.meta), None)
            if f:
                self.brillo = self.meta
                QTimer.singleShot(2200, self, self._apagar)
                sb.setValue(f.y - self.viewport().height() // 2)
            else:
                sb.setValue(sb.maximum())
            if not self.filas:
                self.lienzo.nota = T("No hay mensajes que mostrar.")
        self._mover()

    def _con_ancla(self):
        """Rehace las filas sin que se mueva lo que se está leyendo."""
        v = self.sb.value()
        i = max(0, bisect_left(self.ys, v) - 1)
        ancla = next((f for f in self.filas[i:] if f.m and f.y + f.h > v), None)
        clave, dy = (ancla.clave, ancla.y - v) if ancla else (None, 0)
        self._montar()
        f = next((f for f in self.filas if f.m and f.m["pk"] == clave), None)
        if f:
            self.sb.setValue(f.y - dy)

    def _apagar(self):
        w = self.vivos.get(self.brillo)
        self.brillo = None
        if w:
            w.update()

    def _montar(self):
        """Filas (fechas y mensajes) a partir de las páginas cargadas."""
        viejas = {f.clave: f for f in self.filas}
        self.filas, dia, prev = [], None, None
        for msgs, _n in self.paginas:
            for m in msgs:
                d = m["date"].date() if m["date"] else dia
                if d != dia:
                    dia, prev = d, None
                    self.filas.append(viejas.get(d) or Fila(dia=d))
                quien = (m["me"], m["who"])
                f = viejas.get(m["pk"])
                if f is None or f.primera != (quien != prev):
                    f = Fila(m, primera=quien != prev)
                prev = quien
                self.filas.append(f)
        quedan = {f.clave: f for f in self.filas}
        for k in [k for k, w in self.vivos.items() if quedan.get(k) is not w.f]:
            self._quitar(k)
        self.colocar()

    def colocar(self):
        W = self.viewport().width()
        maxw, y = max(260, min(620, int(W * .78))), 14
        self.ys = []
        for f in self.filas:
            f.ajustar(maxw)
            y += 8 if f.dia else 7 if f.primera else 0
            f.y = y
            self.ys.append(y)
            y += f.h + (10 if f.dia else 3)
        for w in self.vivos.values():
            w.colocar()
            w.move(self._x(w.f, W), w.f.y)
        self.lienzo.resize(W, max(y + 14, self.viewport().height()))

    @staticmethod
    def _x(f, W):
        return (W - f.w) // 2 if f.dia else W - f.w - 22 if f.m["me"] else 22

    # --- solo lo que se ve
    def _mover(self, *_):
        if not self.filas:
            return
        alto, v, W = self.viewport().height(), self.sb.value(), self.viewport().width()
        a = max(0, bisect_left(self.ys, v - MARGEN) - 1)
        b = bisect_left(self.ys, v + alto + MARGEN)
        cerca = self.filas[a:b]
        claves = {f.clave for f in cerca}
        for k in [k for k in self.vivos if k not in claves]:
            self._quitar(k)
        self.nu.vivas = {f.m["pk"] for f in cerca if f.medio}
        for f in cerca:
            if f.clave not in self.vivos:
                w = Fecha(self.lienzo, f) if f.dia else Burbuja(self.lienzo, f, self)
                w.move(self._x(f, W), f.y)
                w.show()
                self.vivos[f.clave] = w
            if f.medio:
                self._preparar(f)
        if self.cargando:
            return
        if self.mas and v < 900:
            self._pagina("arriba", self.salto + sum(n for _m, n in self.paginas))
        elif self.salto and self.lienzo.height() - v - alto < 900:
            self._pagina("abajo", max(0, self.salto - PAGINA), min(PAGINA, self.salto))

    def _pagina(self, hueco, salto, limite=PAGINA):
        self.cargando = True
        self.nu.pedir("msgs", self.gen, self.chat, self.solo, hueco, salto, None, limite)

    def _preparar(self, f):
        m = f.m
        if m["kind"] == "audio":
            self.ondas.pedir(m)
        elif m["kind"] != "doc":
            pk = m["pk"]
            if pk in self.fotos:
                self.fotos.move_to_end(pk)
            elif pk not in self.pedidas:
                self.pedidas.add(pk)
                k = self.devicePixelRatioF()
                self.nu.pedir("foto", m, round(f.medio.width() * k), round(f.medio.height() * k), prio=1)

    def _quitar(self, k):
        w = self.vivos.pop(k)
        w.hide()
        w.deleteLater()
        self.pedidas.discard(k)
        if self.rep.m and self.rep.m["pk"] == k and self.rep.m["kind"] == "video":
            self.rep.pausar()

    def foto(self, datos):
        pk, im = datos
        self.pedidas.discard(pk)
        if pk not in self.nu.vivas:
            return
        self.fotos[pk] = im
        while len(self.fotos) > FOTOS_MAX and next(iter(self.fotos)) not in self.nu.vivas:
            self.fotos.popitem(last=False)
        self._repintar({"pk": pk})

    def _repintar(self, m):
        w = self.vivos.get(m["pk"])
        if w and w.medio:
            w.medio.update()

    # --- reproducir
    def reproducir(self, m, desde=0.0):
        self.rep.parar()
        self.quiere = (m, desde)
        self.nu.pedir("ruta", m, "reproducir")

    def ruta(self, datos):
        m, para, ruta = datos
        if para == "onda":
            self.ondas.ruta(m, ruta)
        elif self.quiere and self.quiere[0] is m:
            desde, self.quiere = self.quiere[1], None
            if ruta:
                self.rep.iniciar(m, ruta, desde)
            else:
                self.abrir.emit(m)

    # --- tamaño
    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.filas:
            self._reajuste.start()
        else:
            self.lienzo.resize(self.viewport().size())

    def _redimensionar(self):
        final = self.sb.value() >= self.sb.maximum() - 2
        self._con_ancla()
        if final and not self.salto:
            self.sb.setValue(self.sb.maximum())
        self._mover()


class Ampliada(QWidget):
    """Foto a tamaño grande, por encima de la ventana."""

    def __init__(self, padre, m, previa, abrir):
        super().__init__(padre)
        self.m, self.im = m, previa
        self.setGeometry(padre.rect())
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.b = boton(T("Abrir con otro programa" if LINUX else "Abrir con Windows"), lambda: (abrir(m), self.deleteLater()))
        self.b.setParent(self)
        self.b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.b.adjustSize()
        self.b.move((self.width() - self.b.width()) // 2, self.height() - self.b.height() - 16)
        self.show()
        self.raise_()
        self.setFocus()

    def poner(self, im):
        if im:
            self.im = im
            self.update()

    def mousePressEvent(self, _e):
        self.deleteLater()

    def keyPressEvent(self, _e):
        self.deleteLater()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(8, 12, 10, 225))
        if self.im:
            pintar_imagen(p, QRectF(self.rect()).adjusted(60, 60, -60, -70), self.im, False)
        pintar_icono(p, "cerrar", QRectF(self.width() - 46, 18, 28, 28), "#FFFFFF")


class Avatar(QWidget):
    nombre = "?"

    def __init__(self):
        super().__init__()
        self.setFixedSize(42, 42)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintar_avatar(p, QRectF(self.rect()), self.nombre)


class Cargando(QWidget):
    """Logo que late despacio, con un arco que gira alrededor, mientras se abre la copia.
    El reloj solo corre con el logo a la vista, y en cada paso solo se repinta su cuadro."""
    LADO, LOGO, PASO = 168, 92, 40        # cuadro que se repinta, tamaño del logo, ms por cuadro

    def __init__(self, lugar):
        super().__init__(lugar)
        self.lugar, self.t0, self.logo = lugar, None, QPixmap(recurso("icono.png"))
        self.reloj = QTimer(self, interval=self.PASO)
        self.reloj.timeout.connect(self._paso)
        self.retraso = QTimer(self, singleShot=True, interval=120)      # si abre al instante, no parpadea
        self.retraso.timeout.connect(self.show)
        tema.changed.connect(self.update)
        self.hide()

    def empezar(self):
        if self.isHidden():
            self.lugar.installEventFilter(self)
            self.retraso.start()

    def parar(self):
        self.retraso.stop()
        self.lugar.removeEventFilter(self)
        self.hide()

    def showEvent(self, _e):
        self.setGeometry(self.lugar.rect())
        self.raise_()
        self.t0 = None
        ajustes = QGuiApplication.styleHints()      # con nombre: si se suelta antes, PySide borra lo que devuelve
        if ajustes.accessibility().motionPreference() != Qt.MotionPreference.ReducedMotion:
            self.t0 = time.monotonic()
            self.reloj.start()

    def hideEvent(self, _e):
        self.reloj.stop()

    def eventFilter(self, _o, e):
        if e.type() == QEvent.Type.Resize:
            self.setGeometry(self.lugar.rect())
        return False

    def _cuadro(self):
        return QRect((self.width() - self.LADO) // 2, (self.height() - self.LADO) // 2 - 24, self.LADO, self.LADO)

    def _paso(self):
        if not self.window().isMinimized():
            self.update(self._cuadro())

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(e.rect(), C("chat"))
        t = 0 if self.t0 is None else time.monotonic() - self.t0
        c = QRectF(self._cuadro())
        aro = c.adjusted(6, 6, -6, -6)
        color = C("ink")
        color.setAlphaF(.10)
        p.setPen(QPen(color, 4))
        p.drawEllipse(aro)
        p.setPen(QPen(C("accent"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(aro, round((90 - t * 250) * 16), -80 * 16)
        lado = self.LOGO * (1 + .06 * math.sin(t * 3.4))
        p.drawPixmap(QRectF(c.center().x() - lado / 2, c.center().y() - lado / 2, lado, lado), self.logo,
                     QRectF(self.logo.rect()))
        if e.rect().bottom() > c.bottom():
            p.setPen(C("muted"))
            p.setFont(F(16, SEMI))
            p.drawText(QRectF(0, c.bottom() + 12, self.width(), 30), Qt.AlignmentFlag.AlignCenter, T("Cargando…"))


class Visor(QWidget):
    exportar = Signal(object)
    aviso = Signal(str)

    def __init__(self, nucleo):
        super().__init__()
        self.nu, self.grande = nucleo, None
        self.setObjectName("pagina")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        izq, il = marco("barra", (0, 0, 0, 0), 0)
        izq.setFixedWidth(330)
        caja = QVBoxLayout()
        caja.setContentsMargins(14, 14, 14, 10)
        self.q = Buscador(T("Buscar chat o mensaje"))
        caja.addWidget(self.q)
        il.addLayout(caja)
        self.lista = QListView()
        self.lista.setItemDelegate(Delegado(self.lista))
        self.lista.setMouseTracking(True)
        self.lista.setUniformItemSizes(True)
        self.lista.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.modelo = Modelo()
        self.lista.setModel(self.modelo)
        il.addWidget(self.lista, 1)
        self.nada = etiqueta(T("Ningún chat ni mensaje coincide."), "suave", True)
        self.nada.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.nada.hide()
        il.addWidget(self.nada, 1)
        lay.addWidget(izq)
        der = QVBoxLayout()
        der.setSpacing(0)
        self.cab, cl = marco("cabecera", (18, 11, 18, 11), 12, True)
        self.av, self.nom, self.info = Avatar(), etiqueta("", "fuerte", True), etiqueta("", "mini", True)
        cl.addWidget(self.av)
        tx = QVBoxLayout()
        tx.setSpacing(1)
        tx.addWidget(self.nom)
        tx.addWidget(self.info)
        cl.addLayout(tx, 1)
        self.solo = boton(T("Solo multimedia"))
        self.solo.setCheckable(True)
        self.solo.toggled.connect(lambda on: self.nu.v_chat and self.conv.mostrar(self.nu.v_chat["pk"], on))
        cl.addWidget(self.solo)
        cl.addWidget(boton(T("Exportar este chat"), lambda: self.exportar.emit(self.nu.v_chat), "primario"))
        self.cab.hide()
        der.addWidget(self.cab)
        self.conv = Conversacion(nucleo)
        self.conv.ampliar.connect(self._ampliar)
        self.conv.abrir.connect(self._abrir)
        der.addWidget(self.conv, 1)
        lay.addLayout(der, 1)
        self.cargando = Cargando(self.conv.viewport())
        self.espera = QTimer(self, singleShot=True, interval=350)
        self.espera.timeout.connect(self._buscar)
        self.q.textChanged.connect(self._filtrar)
        self.q.returnPressed.connect(self._buscar)
        self.lista.selectionModel().currentChanged.connect(self._elegir)
        QShortcut(QKeySequence.StandardKey.Find, self, activated=self.q.setFocus)
        tema.changed.connect(self.lista.viewport().update)
        self.estado()

    # --- estado de la copia
    def estado(self):
        nu, e = self.nu, self.nu.v_estado
        if e != "listo":
            self.modelo.poner([], "")
            self.cab.hide()
            self.conv.limpiar({
                "sin_copia": T("Primero elige una copia del iPhone en la pestaña «Exportar»."),
                "sin_clave": T("Esta copia está cifrada.\nEscribe su contraseña en la pestaña «Exportar» y vuelve aquí."),
                "fallo": T("No se ha podido abrir la copia:") + "\n" + nu.v_error}.get(e, ""), e == "fallo")
        if e == "abriendo":
            self.cargando.empezar()
            return
        self.cargando.parar()
        if e != "listo":
            return
        self.modelo.poner(nu.chats, self.q.text())
        if nu.v_chat:
            i = self.modelo.fila_de(nu.v_chat["pk"])
            if i >= 0:
                self.lista.setCurrentIndex(self.modelo.index(i))
        else:
            self.conv.limpiar(T("Elige un chat de la lista para ver la conversación.") if nu.chats else
                              T("No se han encontrado chats en esta copia."))

    def recibe(self, tipo, datos):
        nu = self.nu
        if tipo == "v_chats":
            if datos[0] == nu.v_ruta:
                nu.v_estado, nu.chats = "listo", datos[1]
                self.estado()
        elif tipo == "v_fallo":
            if datos[0] == nu.v_ruta:
                nu.v_estado, nu.v_error = "fallo", datos[1]
                self.estado()
        elif tipo == "v_info":
            self._info(*datos)
        elif tipo == "v_msgs":
            self.conv.recibir(datos)
        elif tipo == "v_foto":
            self.conv.foto(datos)
        elif tipo == "v_ruta":
            self.conv.ruta(datos)
        elif tipo == "v_buscar":
            if datos[0] == self.q.text().strip():
                self._pintar_lista(datos[1])
        elif tipo == "v_grande":
            g = self.grande
            if g and g.m["pk"] == datos[0]:
                g.poner(datos[1])
        elif tipo == "v_archivo":
            if not datos:
                self.aviso.emit(T("No se ha podido sacar ese archivo de la copia."))
            elif os.path.splitext(datos)[1].lower() in PELIGROSOS and not preguntar(
                    self, "SalvaChats", T("«{archivo}» es un programa. Ábrelo solo si te fías de quien te lo envió. "
                                          "¿Abrirlo?", archivo=os.path.basename(datos)), T("Sí"), T("No")):
                return
            elif not abrir_ruta(datos):
                self.aviso.emit(T("No hay ningún programa para abrir ese archivo." if LINUX else
                                  "Windows no tiene ningún programa para abrir ese archivo."))

    # --- lista y buscador
    def _pintar_lista(self, hallados=None):
        self.modelo.poner(None, self.q.text(), hallados)
        hay = bool(self.modelo.filas) or not self.modelo.texto
        self.lista.setVisible(hay)
        self.nada.setVisible(not hay)
        if self.nu.v_chat and not hallados:
            i = self.modelo.fila_de(self.nu.v_chat["pk"])
            if i >= 0:
                self.lista.setCurrentIndex(self.modelo.index(i))

    def _filtrar(self, t):
        self._pintar_lista()
        if len(t.strip()) >= 2:
            self.espera.start()
        else:
            self.espera.stop()

    def _buscar(self):
        self.espera.stop()
        t = self.q.text().strip()
        if t and self.nu.v_estado == "listo":
            self.nu.pedir("buscar", t)

    def _elegir(self, i, _antes=None):
        if not i.isValid():
            return
        chat, hallado = i.data(Qt.ItemDataRole.UserRole)
        if self.conv.chat == chat["pk"] and self.conv.filas and not hallado:
            return
        self.nu.v_chat = chat
        self.solo.blockSignals(True)
        self.solo.setChecked(False)
        self.solo.blockSignals(False)
        self.av.nombre = chat["name"]
        self.av.update()
        self.nom.setText(chat["name"])
        self.info.setText("")
        self.cab.show()
        self.conv.mostrar(chat["pk"], meta=hallado["pk"] if hallado else None)
        self.nu.pedir("info", chat["pk"])

    def _info(self, pk, datos):
        if self.nu.v_chat and self.nu.v_chat["pk"] == pk:
            total, n = datos
            partes = [T("1 mensaje") if total == 1 else T("{n} mensajes", n=miles(total))]
            for k, cat in TIPO_CAT:
                if n.get(k):
                    partes.append(T(UNO_VARIOS[cat][0 if n[k] == 1 else 1], n=miles(n[k])))
            self.info.setText(" · ".join(partes))

    # --- abrir
    def _ampliar(self, m):
        w = self.window()
        self.grande = Ampliada(w, m, self.conv.fotos.get(m["pk"]), self._abrir)
        self.grande.destroyed.connect(lambda: setattr(self, "grande", None))
        k = self.devicePixelRatioF()
        self.nu.pedir("grande", m, round((w.width() - 120) * k), round((w.height() - 130) * k))

    def _abrir(self, m):
        self.rep_pausa()
        L("clic").info(f"Abrir {KIND_LABEL.get(m['kind'], '?')} con el sistema")
        self.nu.pedir("archivo", m)

    def rep_pausa(self):
        self.conv.rep.pausar()

    def hideEvent(self, e):
        self.rep_pausa()
        super().hideEvent(e)
