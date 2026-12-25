# -*- coding: utf-8 -*-
"""Tema (claro y oscuro), iconos y piezas comunes de la interfaz."""
import math
import os
import sys
from functools import lru_cache

from PySide6.QtCore import QByteArray, QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPalette,
                           QPen, QPixmap)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QLineEdit, QMessageBox, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from motor import app_dir, ios_logo_path, ios_wallpaper, phone_style


def recurso(nombre):
    return os.path.join(app_dir(), nombre)


CLARO = dict(
    bg="#FFFFFF", side="#F3F5F4", panel="#FFFFFF", soft="#F7F9F8", ink="#1B2420", ink2="#3F4B45", muted="#5E6A64",
    line="#E3E7E5", border="#D5DBD8", field="#FFFFFF", accent="#17714B", accent2="#0F5236", onaccent="#FFFFFF",
    tint="#E6F2EC", sel="#F1F9F5", chat="#EFEAE2", mine="#D9FDD3", other="#FFFFFF", mine2="#C5EFBE", other2="#F2F4F3",
    chip="#FFFFFF", wave="#A9B7B0", warnbg="#FFF1DF", warn="#8A4B00", error="#B42318", scroll="#BFC8C3",
    shadow="#14000000", info="#2B62A8")
OSCURO = dict(
    bg="#111916", side="#0D1411", panel="#18221E", soft="#151E1A", ink="#E8EFEB", ink2="#C3CEC8", muted="#93A29A",
    line="#24302B", border="#34423C", field="#18221E", accent="#3DB881", accent2="#58CC98", onaccent="#06251A",
    tint="#17372A", sel="#152A21", chat="#0B1210", mine="#124C38", other="#1E2A25", mine2="#0E3F2E", other2="#283631",
    chip="#1E2A25", wave="#5C6E65", warnbg="#38290F", warn="#F2C274", error="#FF8A7A", scroll="#3A4943",
    shadow="#50000000", info="#7FB2F0")


def barra_de_titulo(ventana, oscuro):
    """Barra de título de Windows clara u oscura en una ventana que ya está abierta."""
    if sys.platform != "win32" or not ventana.isVisible():
        return
    import ctypes
    from ctypes import wintypes
    v = ctypes.c_int(bool(oscuro))
    try:         # 20 = DWMWA_USE_IMMERSIVE_DARK_MODE
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(int(ventana.winId())), wintypes.DWORD(20),
                                                   ctypes.byref(v), ctypes.sizeof(v))
    except (AttributeError, OSError):
        pass


class _Tema(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.oscuro = False
        self.c = CLARO

    def poner(self, oscuro):
        self.oscuro = oscuro
        self.c = OSCURO if oscuro else CLARO
        app = QApplication.instance()
        # Qt pinta la barra de título de Windows oscura si el esquema y la paleta también lo son
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark if oscuro else Qt.ColorScheme.Light)
        p, R = app.palette(), QPalette.ColorRole
        for rol, nombre in ((R.Window, "bg"), (R.WindowText, "ink"), (R.Base, "field"), (R.Text, "ink"),
                            (R.Button, "panel"), (R.ButtonText, "ink")):
            p.setColor(rol, QColor(self.c[nombre]))
        app.setPalette(p)
        app.setStyleSheet(hoja())
        for w in app.topLevelWidgets():
            barra_de_titulo(w, oscuro)
        self.changed.emit()


tema = _Tema()


def C(nombre):
    return QColor(tema.c[nombre])


FAMILIAS = ["Segoe UI", "Inter", "Segoe UI Emoji", "Noto Color Emoji"]


@lru_cache(maxsize=64)
def F(px, peso=QFont.Weight.Normal, cursiva=False):
    """Fuente compartida: no modificar la que devuelve."""
    f = QFont()
    f.setFamilies(FAMILIAS)
    f.setPixelSize(px)
    f.setWeight(peso)
    f.setItalic(cursiva)
    return f


SEMI, BOLD = QFont.Weight.DemiBold, QFont.Weight.Bold


def hoja():
    c = tema.c
    return """
    QWidget {{ color:{ink}; font-size:14px; }}
    QWidget#raiz, QWidget#pagina, QStackedWidget#paginas, QDialog {{ background:{bg}; }}
    QWidget#lateral {{ background:{side}; }}
    QWidget#gris {{ background:{side}; }}
    QFrame#barra {{ background:{panel}; border:none; border-bottom:1px solid {line}; }}
    QFrame#cabecera {{ background:{soft}; border:none; border-bottom:1px solid {line}; }}
    QFrame#linea {{ background:{line}; border:none; }}
    QFrame#tarjeta {{ background:{panel}; border:1px solid {line}; border-radius:14px; }}
    QFrame#suave {{ background:{soft}; border:1px solid {line}; border-radius:12px; }}
    QFrame#nota {{ background:{tint}; border:none; border-radius:10px; }}
    QFrame#aviso {{ background:{warnbg}; border:none; border-radius:10px; }}
    QFrame#aviso QLabel, QFrame#fallo QLabel {{ color:{warn}; }}
    QFrame#fallo {{ background:{warnbg}; border:1px solid {error}; border-radius:10px; }}
    QLabel[t="error"] {{ color:{error}; }}
    QPlainTextEdit {{ background:{soft}; border:1px solid {line}; border-radius:10px; padding:6px; }}
    QLabel {{ background:transparent; }}
    QLabel[t="titulo"] {{ font-size:21px; font-weight:700; }}
    QLabel[t="grande"] {{ font-size:26px; font-weight:700; }}
    QLabel[t="fuerte"] {{ font-weight:600; }}
    QLabel[t="intro"] {{ font-size:15px; color:{ink2}; }}
    QLabel[t="suave"] {{ font-size:13px; color:{muted}; }}
    QLabel[t="mini"] {{ font-size:12px; color:{muted}; }}
    QLabel[t="rotulo"] {{ font-size:11px; font-weight:700; color:{muted}; }}
    QLabel[t="verde"] {{ font-weight:600; color:{accent}; }}
    QPushButton {{ background:{panel}; border:1px solid {border}; border-radius:9px; padding:8px 15px;
        font-weight:500; }}
    QPushButton:hover {{ background:{tint}; border-color:{accent}; }}
    QPushButton:focus {{ border-color:{accent}; }}
    QPushButton:checked {{ background:{tint}; border-color:{accent}; color:{accent}; font-weight:600; }}
    QPushButton:disabled {{ color:{muted}; }}
    QPushButton[t="primario"] {{ background:{accent}; border:1px solid {accent}; color:{onaccent}; font-weight:600; }}
    QPushButton[t="primario"]:hover, QPushButton[t="primario"]:focus {{ background:{accent2}; border-color:{accent2}; }}
    QPushButton[t="enlace"] {{ background:transparent; border:none; color:{accent}; padding:4px 2px;
        text-decoration:underline; }}
    QPushButton[t="enlace"]:hover {{ color:{accent2}; }}
    QPushButton[t="pestana"] {{ background:transparent; border:none; border-bottom:3px solid transparent;
        border-radius:0; padding:17px 14px 14px 14px; }}
    QPushButton[t="pestana"]:hover {{ color:{accent}; }}
    QPushButton[t="pestana"]:checked {{ color:{accent}; border-bottom:3px solid {accent}; font-weight:600; }}
    QFrame#segmento {{ background:{side}; border:1px solid {line}; border-radius:10px; }}
    QPushButton[t="seg"] {{ background:transparent; border:none; border-radius:7px; padding:6px 13px; }}
    QPushButton[t="seg"]:hover {{ color:{accent}; }}
    QPushButton[t="seg"]:checked {{ background:{panel}; color:{accent}; font-weight:600; }}
    QPushButton[t="tema"] {{ background:transparent; border:none; border-radius:9px; }}
    QPushButton[t="indice"] {{ background:transparent; border:none; border-radius:9px; text-align:left;
        padding:10px 12px; }}
    QPushButton[t="indice"]:hover {{ background:{tint}; }}
    QPushButton[t="indice"]:checked {{ background:{panel}; color:{accent}; font-weight:600; }}
    QLabel[t="faq"] {{ font-weight:600; }}
    QLabel[t="faq"]:focus {{ color:{accent}; }}
    QLineEdit {{ background:{field}; border:1px solid {border}; border-radius:9px; padding:9px 11px;
        selection-background-color:{accent}; selection-color:{onaccent}; }}
    QLineEdit:focus {{ border:1px solid {accent}; }}
    QTableWidget {{ background:{panel}; border:1px solid {line}; border-radius:10px; gridline-color:transparent; }}
    QListView {{ background:{panel}; border:none; outline:0; }}
    QScrollArea {{ background:transparent; border:none; }}
    QScrollBar:vertical {{ background:transparent; width:12px; margin:2px; }}
    QScrollBar::handle:vertical {{ background:{scroll}; border-radius:4px; min-height:36px; }}
    QScrollBar::handle:vertical:hover {{ background:{muted}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}
    QScrollBar:horizontal {{ height:0; }}
    QToolTip {{ background:{panel}; color:{ink}; border:1px solid {border}; padding:4px; }}
    QMenu {{ background:{panel}; border:1px solid {border}; padding:5px; }}
    QMenu::item {{ padding:7px 24px; border-radius:6px; }}
    QMenu::item:selected {{ background:{tint}; }}
    """.format(**c)


# ---------------------------------------------------------------- iconos (dibujo propio)
_T = '<g fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
ICONOS = {
    "Fotos": '<rect x="3" y="4.5" width="18" height="15" rx="3"/><circle cx="8.5" cy="9.7" r="1.6"/>'
             '<path d="M4 17l5-4.5 3.5 3 3.5-4 4.5 5"/>',
    "Videos": '<rect x="2.5" y="6" width="13" height="12" rx="3"/><path d="M15.5 10.7l6-3.2v9l-6-3.2z"/>',
    "Audios": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0013 0M12 18v3"/>',
    "Documentos": '<path d="M6 3h8l4.5 4.5V21H6z"/><path d="M14 3v5h4.5M9 13h6M9 16.5h6"/>',
    "Stickers": '<path d="M20.5 13.5A8.6 8.6 0 1113 3.6c.3 4 3.200 8.500 7.500 9.900z"/>'
                '<path d="M8 13.500a4 4 0 005 2.500M8.500 9.500v.2"/>',
    "buscar": '<circle cx="10.5" cy="10.500" r="6"/><path d="M15 15l5.500 5.500"/>',
    "luna": '<path d="M20 14.500A8.500 8.500 0 019.500 4a8.500 8.500 0 1010.500 10.500z"/>',
    "sol": '<circle cx="12" cy="12" r="4"/><path d="M12 2.500v2M12 19.500v2M2.500 12h2M19.500 12h2M5.300 5.300l1.400 1.400'
           'M17.300 17.300l1.400 1.400M5.300 18.700l1.400-1.400M17.300 6.700l1.400-1.400"/>',
    "check": '<path d="M5 12.500l4.500 4.500L19 7.500"/>',
    "cerrar": '<path d="M6 6l12 12M18 6L6 18"/>',
    "carpeta": '<path d="M3 6.500h6.500l2 2.500H21v10H3z"/>',
    "candado": '<rect x="5" y="10.500" width="14" height="10" rx="2.500"/><path d="M8 10.500V7.500a4 4 0 018 0v3"/>',
    "escudo": '<path d="M12 3l8 3v5.500c0 5-3.500 8-8 9.500-4.500-1.500-8-4.500-8-9.500V6z"/>',
    "alerta": '<path d="M12 4l9 16H3z"/><path d="M12 10v4.500M12 17.300v.1"/>',
    "play": '<path fill="{c}" d="M8 5.500l10.500 6.500L8 18.500z"/>',
    "pausa": '<path fill="{c}" d="M7.500 6h2.500v12H7.500zM14 6h2.500v12H14z"/>',
    "leido": '<path d="M2 12.500l4 4L14.500 8M10.500 15.500l1 1L20 8"/>',
}
_cache = {}


def pintar_icono(p, nombre, rect, color):
    col = QColor(color).name()
    r = _cache.get((nombre, col))
    if r is None:
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{_T}{ICONOS[nombre]}</g></svg>'
        r = _cache[(nombre, col)] = QSvgRenderer(QByteArray(svg.replace("{c}", col).encode()))
    r.render(p, QRectF(rect))


class Icono(QWidget):
    def __init__(self, nombre, px=20, color="accent"):
        super().__init__()
        self.n, self.col = nombre, color
        self.setFixedSize(px, px)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintar_icono(p, self.n, self.rect(), C(self.col))


def etiqueta(texto, t="", wrap=False):
    w = QLabel(texto)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if t:
        w.setProperty("t", t)
    if wrap:
        w.setWordWrap(True)
        w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
    return w


class Boton(QPushButton):
    """Botón con sitio para su texto en seminegrita: así no se corta ni cambia de ancho al quedar elegido."""

    def sizeHint(self):
        h = super().sizeHint()
        f = QFont(self.font())
        f.setWeight(SEMI)
        ancho = QFontMetrics(f).horizontalAdvance(self.text()) - self.fontMetrics().horizontalAdvance(self.text())
        return QSize(h.width() + max(0, ancho) + 2, h.height())


def boton(texto, fn=None, t=""):
    b = Boton(texto)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if t:
        b.setProperty("t", t)
    if fn:
        b.clicked.connect(lambda *_: fn())
    return b


def linea():
    f = QFrame()
    f.setObjectName("linea")
    f.setFixedHeight(1)
    return f


def marco(nombre, m=(16, 16, 16, 16), sp=8, horizontal=False):
    f = QFrame()
    f.setObjectName(nombre)
    lay = (QHBoxLayout if horizontal else QVBoxLayout)(f)
    lay.setContentsMargins(*m)
    lay.setSpacing(sp)
    return f, lay


def fila(*items, sp=8):
    lay = QHBoxLayout()
    lay.setSpacing(sp)
    for i in items:
        if i is None:
            lay.addStretch(1)
        elif isinstance(i, QWidget):
            lay.addWidget(i)
        else:
            lay.addLayout(i)
    return lay


def desplazable(widget):
    a = QScrollArea()
    a.setWidgetResizable(True)
    a.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    a.setFrameShape(QFrame.Shape.NoFrame)
    a.setWidget(widget)
    return a


def vaciar(lay):
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():
            vaciar(it.layout())


class Casilla(QCheckBox):
    """Casilla dibujada: esquinas suaves y del color de la app."""

    def __init__(self, texto, marcada=False):
        super().__init__(texto)
        self.setChecked(marcada)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 34, 26)

    minimumSizeHint = sizeHint

    def hitButton(self, _pos):
        return True

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1, self.height() / 2 - 9, 18, 18)
        on = self.isChecked()
        p.setPen(QPen(C("accent" if on or self.hasFocus() else "muted"), 1.4))
        p.setBrush(C("accent") if on else C("field"))
        p.drawRoundedRect(r, 5, 5)
        if on:
            pintar_icono(p, "check", r.adjusted(1, 1, -1, -1), C("onaccent"))
        p.setPen(C("ink"))
        p.drawText(self.rect().adjusted(28, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.text())


class Segmento(QFrame):
    elegido = Signal(str)

    def __init__(self, opciones):
        super().__init__()
        self.setObjectName("segmento")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self.b = {}
        for o, texto in opciones:
            b = boton(texto, lambda o=o: self.elegir(o), "seg")
            b.setCheckable(True)
            lay.addWidget(b)
            self.b[o] = b
        self.valor = opciones[0][0]
        self.b[self.valor].setChecked(True)

    def elegir(self, o, avisar=True):
        for k, b in self.b.items():
            b.setChecked(k == o)
        if o != self.valor:
            self.valor = o
            if avisar:
                self.elegido.emit(o)


class Paso(QWidget):
    """Círculo numerado: pendiente, activo o hecho."""

    def __init__(self, n, estado="hecho", px=26):
        super().__init__()
        self.n, self.estado = n, estado
        self.setFixedSize(px, px)

    def poner(self, estado):
        self.estado = estado
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        lleno = self.estado in ("hecho", "ok")
        p.setPen(QPen(C("muted" if self.estado == "pendiente" else "accent"), 1.8))
        p.setBrush(C("accent") if lleno else Qt.BrushStyle.NoBrush)
        p.drawEllipse(r)
        if self.estado == "ok":
            pintar_icono(p, "check", r.adjusted(3, 3, -3, -3), C("onaccent"))
        elif self.n:
            p.setPen(C("onaccent" if lleno else "muted"))
            p.setFont(F(13, BOLD))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, str(self.n))


class Barra(QWidget):
    def __init__(self):
        super().__init__()
        self.v = 0.0
        self.setFixedHeight(10)

    def poner(self, v):
        self.v = max(0.0, min(1.0, v))
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("line"))
        p.drawRoundedRect(self.rect(), 5, 5)
        if self.v > 0:
            p.setBrush(C("accent"))
            p.drawRoundedRect(QRectF(0, 0, max(10, self.width() * self.v), self.height()), 5, 5)


class Ficha(QAbstractButton):
    """Botón cuadrado de «Qué guardar», con icono."""

    def __init__(self, icono, nombre, marcada, detalle=""):
        super().__init__()
        self.icono, self.nombre, self.detalle = icono, nombre, detalle
        self.setCheckable(True)
        self.setChecked(marcada)
        self.setText(nombre)
        self.setMinimumSize(96, 104)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def poner_detalle(self, texto):
        if texto != self.detalle:
            self.detalle = texto
            self.update()

    def sizeHint(self):
        return QSize(130, 104)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on, w = self.isChecked(), self.width()
        vivo = on or self.underMouse() or self.hasFocus()
        p.setPen(QPen(C("accent" if vivo else "line"), 2 if on else 1.2))
        p.setBrush(C("sel") if on else C("panel"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 13, 13)
        y = 15 if self.detalle else 22
        pintar_icono(p, self.icono, QRectF(w / 2 - 15, y, 30, 30), C("accent" if on else "muted"))
        p.setPen(C("ink"))
        p.setFont(F(14, SEMI if on else QFont.Weight.Normal))
        p.drawText(QRectF(0, y + 34, w, 22), Qt.AlignmentFlag.AlignCenter, self.nombre)
        if self.detalle:
            p.setPen(C("muted"))
            p.setFont(F(12))
            p.drawText(QRectF(0, y + 55, w, 18), Qt.AlignmentFlag.AlignCenter, self.detalle)
        if on:
            r = QRectF(w - 27, 9, 18, 18)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C("accent"))
            p.drawEllipse(r)
            pintar_icono(p, "check", r.adjusted(3, 3, -3, -3), C("onaccent"))


class Copia(QAbstractButton):
    """Tarjeta de una copia de seguridad o de un móvil conectado."""

    def __init__(self, d):
        super().__init__()
        self.d = d
        self.logo = QPixmap(d["logo"]) if d.get("logo") else None
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setText(f"{d['nombre']}. {d['detalle']}. {d.get('etiqueta') or ''}")
        self.setFixedHeight(76)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):
        return QSize(400, 76)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        on, w, d = self.isChecked(), self.width(), self.d
        vivo = on or self.underMouse() or self.hasFocus()
        p.setPen(QPen(C("accent" if vivo else "line"), 2 if on else 1.2))
        p.setBrush(C("sel") if on else C("panel"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 13, 13)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(C("accent" if on else "muted"), 6 if on else 1.6))
        p.drawEllipse(QPointF(28, 38), 7 if on else 9, 7 if on else 9)
        x = 54
        if self.logo:
            p.drawPixmap(QRectF(x, 18, 40, 40), self.logo, QRectF(self.logo.rect()))
            x += 54
        et = d.get("etiqueta") or ""
        p.setFont(F(12, SEMI))
        ew = p.fontMetrics().horizontalAdvance(et) + (40 if d.get("cifrada") else 22)
        r = QRectF(w - ew - 18, 25, ew, 26)
        if et:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C("warnbg") if d.get("cifrada") else C("tint"))
            p.drawRoundedRect(r, 13, 13)
        col = C("warn") if d.get("cifrada") else C("accent")
        if d.get("cifrada"):
            pintar_icono(p, "candado", QRectF(r.x() + 9, r.y() + 5, 15, 15), col)
        p.setPen(col)
        p.drawText(r.adjusted(18 if d.get("cifrada") else 0, 0, 0, 0), Qt.AlignmentFlag.AlignCenter, et)
        ancho = r.x() - x - 12
        p.setFont(F(15, SEMI))
        p.setPen(C("ink"))
        p.drawText(QRectF(x, 15, ancho, 24), Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(d["nombre"], Qt.TextElideMode.ElideRight, int(ancho)))
        p.setFont(F(13))
        p.setPen(C("muted"))
        p.drawText(QRectF(x, 39, ancho, 20), Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(d["detalle"], Qt.TextElideMode.ElideRight, int(ancho)))


class Telefono(QWidget):
    """Dibujo del móvil según la familia (isla, muesca, botón de inicio o Android)."""

    def __init__(self):
        super().__init__()
        self.d = None
        self.setFixedHeight(156)

    def poner(self, d):
        self.d = d
        self.update()

    def paintEvent(self, _e):
        if not self.d:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, x, y = 76, 152, self.width() / 2 - 38, 2
        frente, marco = self.d["frente"], self.d["marco"]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(marco))
        p.drawRoundedRect(QRectF(x + w - 1, y + 46, 3, 24), 1.5, 1.5)
        if frente != "android":
            p.drawRoundedRect(QRectF(x - 2, y + 34, 3, 11), 1.5, 1.5)
            p.drawRoundedRect(QRectF(x - 2, y + 50, 3, 16), 1.5, 1.5)
        radio = 13 if frente in ("home", "android") else 17
        p.drawRoundedRect(QRectF(x, y, w, h), radio, radio)
        p.setBrush(QColor("#0E1011"))
        p.drawRoundedRect(QRectF(x + 2, y + 2, w - 4, h - 4), radio - 2, radio - 2)
        m = (5, 21) if frente == "home" else (5, 5)
        s = QRectF(x + m[0], y + m[1], w - 2 * m[0], h - 2 * m[1])
        rr = 2 if frente == "home" else radio - 5
        cam = QPainterPath()
        cam.addRoundedRect(s, rr, rr)
        p.save()
        p.setClipPath(cam)
        a, b, c = (QColor(k) for k in self.d["fondo"])
        g = QLinearGradient(s.topLeft(), s.bottomRight())
        g.setColorAt(0, a)
        g.setColorAt(1, b)
        p.fillRect(s, QBrush(g))
        for i, alfa in enumerate((120, 90, 70)):
            onda = QPainterPath(QPointF(s.left(), s.bottom()))
            for k in range(0, 21):
                onda.lineTo(s.left() + s.width() * k / 20,
                            s.top() + s.height() * (.5 + .16 * i) + 11 * math.sin(k / 20 * 4 + i * 1.7))
            onda.lineTo(s.bottomRight())
            c.setAlpha(alfa)
            p.fillPath(onda, c)
        p.restore()
        p.setBrush(QColor("#0E1011"))
        cx = s.center().x()
        if frente == "island":
            p.drawRoundedRect(QRectF(cx - 11, s.top() + 5, 22, 7), 3.5, 3.5)
        elif frente == "notch":
            p.drawRoundedRect(QRectF(cx - 15, s.top() - 5, 30, 12), 5, 5)
        elif frente == "android":
            p.drawEllipse(QPointF(cx, s.top() + 8), 3, 3)
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#5B6166"), 1.4))
            p.drawEllipse(QPointF(cx, y + h - 11), 6, 6)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(F(17, SEMI))
        p.drawText(QRectF(s.left(), s.top() + 20, s.width(), 24), Qt.AlignmentFlag.AlignCenter, "9:41")


def telefono_iphone(copia):
    """Datos del dibujo según el modelo y la versión de iOS de la copia."""
    frente, _t, marco = phone_style(copia.model)
    return dict(frente=frente, marco=marco, fondo=ios_wallpaper(copia.ios))


def telefono_android(conectado):
    return dict(frente="android", marco="#4A4F54",
                fondo=("#16324F", "#3E78B8", "#9AD1D4") if conectado else ("#5E6A64", "#9AA59F", "#C3CBC7"))


def logo_ios(copia):
    return ios_logo_path(copia.ios, 64)


class Interruptor(QAbstractButton):
    def __init__(self, texto, on=False):
        super().__init__()
        self.setText(texto)
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        p.setPen(QPen(C("ink"), 1.4) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(C("accent" if on else "scroll"))
        p.drawRoundedRect(QRectF(1, 1, 44, 24), 12, 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QPointF(33 if on else 13, 13), 9, 9)


class Buscador(QLineEdit):
    def __init__(self, texto):
        super().__init__()
        self.setPlaceholderText(texto)
        self.setClearButtonEnabled(True)
        self.setTextMargins(24, 0, 0, 0)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintar_icono(p, "buscar", QRectF(10, self.height() / 2 - 9, 18, 18), C("muted"))


def preguntar(padre, titulo, texto, si, no):
    d = QMessageBox(QMessageBox.Icon.Question, titulo, texto, QMessageBox.StandardButton.NoButton, padre)
    b = d.addButton(si, QMessageBox.ButtonRole.AcceptRole)
    d.setEscapeButton(d.addButton(no, QMessageBox.ButtonRole.RejectRole))
    d.exec()
    return d.clickedButton() is b


class Aviso(QLabel):
    """Mensaje breve que aparece abajo y se va solo."""

    def __init__(self, padre):
        super().__init__(padre)
        self.hide()
        self.t = QTimer(self, singleShot=True)
        self.t.timeout.connect(self.hide)

    def decir(self, texto):
        self.setStyleSheet("background:#1F2A25; color:#FFFFFF; border:1px solid #3C4A44; border-radius:11px;"
                           "padding:11px 18px;")
        self.setText(texto)
        self.adjustSize()
        pa = self.parentWidget()
        self.move((pa.width() - self.width()) // 2, pa.height() - self.height() - 96)
        self.show()
        self.raise_()
        self.t.start(max(3200, len(texto) * 65))
