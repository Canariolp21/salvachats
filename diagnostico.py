# -*- coding: utf-8 -*-
"""Diagnóstico (Ctrl+Mayús+W): activar el registro completo y verlo."""
import os
import shutil
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFontDatabase, QGuiApplication, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QDialog, QFileDialog, QPlainTextEdit, QVBoxLayout

import motor
from base import Buscador, C, Casilla, Interruptor, Segmento, boton, etiqueta, fila, marco, preguntar, tema
from idioma import T, miles
from motor import L, LOG_LINE, fmt_bytes
from pantallas import abrir_ruta

MAXIMO = 2000
LEER = 2 * 1024 * 1024      # del final del archivo


class Colores(QSyntaxHighlighter):
    def highlightBlock(self, t):
        m = LOG_LINE.match(t)
        f = QTextCharFormat()
        if not m:
            f.setForeground(C("muted"))
            self.setFormat(0, len(t), f)
            return
        f.setForeground(C("muted"))
        self.setFormat(0, m.start(3), f)
        g = QTextCharFormat()
        g.setForeground(QColor(C({"INFO": "info", "AVISO": "warn", "ERROR": "error"}[m.group(3)])))
        self.setFormat(m.start(3), len(m.group(3)), g)


def detalles_de_arranque(ventana, nucleo):
    """Datos útiles para el log completo."""
    lg = L("inicio")
    s = ventana.screen()
    g = s.geometry()
    lg.info(f"Pantalla {g.width()}×{g.height()} · escala {s.devicePixelRatio():.2f} · "
            f"ventana {ventana.width()}×{ventana.height()}")
    lg.info("Carpetas de copias: " + "; ".join(motor.default_backup_roots()))
    lg.info(f"Salida iPhone: {nucleo.salida} · Salida Android: {nucleo.a_salida}")
    mods = []
    for mod in ("iphone_backup_decrypt",) if motor.LINUX else ("iphone_backup_decrypt", "win32com"):
        try:
            __import__(mod)
            mods.append(mod + " ✓")
        except Exception:
            mods.append(mod + " ✗")
    if motor.LINUX:
        import linux
        mods += [f"{n} {'✓' if ok else '✗'}" for n, ok in (("iPhone", linux.hay_iphone()), ("Android", linux.hay_android()))]
    lg.info(f"Componentes: {', '.join(mods)} · Python {sys.version.split()[0]}")


class Diagnostico(QDialog):
    def __init__(self, padre, nucleo):
        super().__init__(padre)
        self.nu, self.firma, self.regs = nucleo, None, []
        self.setWindowTitle(T("Diagnóstico"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(940, 640)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(12)
        caja, cl = marco("suave", (16, 12, 16, 12), 14, True)
        self.sw = Interruptor(T("Log completo"), motor.full_log())
        self.sw.toggled.connect(self._activar)
        tx = QVBoxLayout()
        tx.setSpacing(2)
        self.t1, self.t2 = etiqueta("", "fuerte"), etiqueta("", "suave", True)
        tx.addWidget(self.t1)
        tx.addWidget(self.t2)
        cl.addWidget(self.sw)
        cl.addLayout(tx, 1)
        cl.addWidget(self._b(T("Abrir carpeta"), self._carpeta))
        cl.addWidget(self._b(T("Vaciar log"), self._vaciar))
        v.addWidget(caja)
        self.seg = Segmento([("", T("Todo")), ("INFO", T("Info")), ("AVISO", T("Avisos")), ("ERROR", T("Errores"))])
        self.seg.elegido.connect(self.pintar)
        self.q = Buscador(T("Buscar en el registro"))
        self.q.textChanged.connect(self.pintar)
        self.vivo = Casilla(T("Seguir en directo"), True)
        v.addLayout(fila(self.seg, self.q, self.vivo, self._b(T("Copiar"), self._copiar),
                         self._b(T("Guardar como…"), self._guardar), sp=10))
        self.t = QPlainTextEdit()
        self.t.setReadOnly(True)
        self.t.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.t.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.col = Colores(self.t.document())
        tema.changed.connect(self.col.rehighlight)
        v.addWidget(self.t, 1)
        self.n = etiqueta("", "mini")
        v.addWidget(self.n)
        aviso, al = marco("aviso", (12, 9, 12, 9))
        al.addWidget(etiqueta(T("El log puede incluir nombres de chats y de archivos. Nunca guarda contraseñas, números "
                                "de serie ni el texto de los mensajes."), "mini", True))
        v.addWidget(aviso)
        L("diagnostico").info("Ventana de diagnóstico abierta")
        self.reloj = QTimer(self, interval=1000)
        self.reloj.timeout.connect(self._tic)
        self.reloj.start()
        self._estado()
        self.leer()

    @staticmethod
    def _b(t, fn):
        b = boton(t, fn)
        b.setAutoDefault(False)
        return b

    @property
    def ruta(self):
        return motor._LOGSTATE.get("path")

    def _estado(self):
        on = motor.full_log()
        self.t1.setText(T("Log completo activado") if on else T("Log completo desactivado"))
        desde = motor._LOGSTATE.get("since")
        self.t2.setText((T("Activado desde {fecha}. Se mantiene al volver a abrir la app.", fecha=desde or "?") if on else
                         T("Solo se apuntan el arranque y los errores. Actívalo solo cuando haga falta.")) +
                        "\n" + (self.ruta or T("No se puede escribir el log")))

    def _activar(self, on):
        motor.set_full_log(on)
        if on:
            detalles_de_arranque(self.parentWidget(), self.nu)
        self._estado()
        self.leer()

    def _tic(self):
        if self.vivo.isChecked():
            self.leer()

    def leer(self):
        try:
            s = os.stat(self.ruta)
            firma = (s.st_mtime, s.st_size)
            if firma == self.firma:
                return
            with open(self.ruta, "rb") as fh:
                fh.seek(max(0, s.st_size - LEER))
                texto = fh.read().decode("utf-8", "replace")
        except (OSError, TypeError):
            return
        self.firma, self.regs = firma, []
        for ln in texto.splitlines():
            m = LOG_LINE.match(ln)
            if m:
                self.regs.append([m.group(3), ln])
            elif self.regs:
                self.regs[-1][1] += "\n    " + ln
        self.pintar()

    def pintar(self, *_):
        q, niv = self.q.text().strip().lower(), self.seg.valor
        sel = [t for n, t in self.regs if (not niv or n == niv) and q in t.lower()]
        self.t.setPlainText("\n".join(sel[-MAXIMO:]))
        if self.vivo.isChecked():
            b = self.t.verticalScrollBar()
            b.setValue(b.maximum())
        self.n.setText(T("{n} registros · mostrando {m}", n=miles(len(self.regs)), m=miles(min(len(sel), MAXIMO))) +
                       (f" · {fmt_bytes(self.firma[1])}" if self.firma else ""))

    def _copiar(self):
        QGuiApplication.clipboard().setText(self.t.toPlainText())

    def _guardar(self):
        d, _f = QFileDialog.getSaveFileName(self, T("Guardar como…"), "app.log", "Log (*.log);;Texto (*.txt)")
        if d:
            try:
                shutil.copyfile(self.ruta, d)
            except (OSError, TypeError) as e:
                self.n.setText(T("No se ha podido guardar: {error}", error=e))

    def _carpeta(self):
        if self.ruta:
            abrir_ruta(os.path.dirname(self.ruta))

    def _vaciar(self):
        if preguntar(self, T("Diagnóstico"), T("¿Vaciar el log? Se borrará todo lo apuntado hasta ahora."),
                     T("Sí"), T("No")):
            motor.clear_log()
            self.leer()
