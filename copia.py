# -*- coding: utf-8 -*-
"""Ventana «Hacer copia del iPhone». Solo se usa en Linux, donde no existe Dispositivos Apple."""
import os
import shutil

from PySide6.QtWidgets import QDialog, QFileDialog, QLineEdit, QVBoxLayout

import linux
from base import Barra, Paso, boton, etiqueta, fila, linea, marco, preguntar
from idioma import N, T
from motor import fmt_bytes

ESTADOS = {
    "conectar": N("Conecta el iPhone por cable y desbloquéalo."),
    "varios": N("Hay más de un iPhone conectado. Deja solo uno."),
    "desbloquear": N("Desbloquea el iPhone con su código."),
    "confiar": N("Pulsa «Confiar» en el iPhone y escribe su código."),
    "codigo": N("Escribe el código en el iPhone para empezar la copia."),
}


class HacerCopia(QDialog):
    PASOS = (N("Conecta el iPhone por cable y desbloquéalo."),
             N("Pulsa «Empezar» y, en el iPhone, «Confiar». Puede pedirte el código dos veces."),
             N("Espera sin desconectar el cable. La primera copia puede tardar una hora o más; las siguientes solo "
               "añaden lo nuevo."))

    def __init__(self, padre, nucleo):
        super().__init__(padre)
        self.nu, self.hecha = nucleo, None
        self.setWindowTitle(T("Hacer copia del iPhone"))
        self.setMinimumWidth(640)
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 22, 26, 20)
        v.setSpacing(12)
        v.addWidget(etiqueta(T("Hacer copia del iPhone"), "titulo"))
        for i, t in enumerate(self.PASOS, 1):
            f = fila(Paso(i, "hecho", 26), etiqueta(T(t), "", True), sp=12)
            f.setStretch(1, 1)
            v.addLayout(f)
        v.addWidget(linea())
        self.dest = QLineEdit(linux.carpetas_copias()[0])
        self.dest.textChanged.connect(self._espacio)
        self.cambiar = boton(T("Cambiar…"), self._cambiar)
        v.addLayout(fila(etiqueta(T("Guardar la copia en")), self.dest, self.cambiar, sp=12))
        self.libre = etiqueta("", "suave", True)
        v.addWidget(self.libre)
        nota, nl = marco("nota", (12, 10, 12, 10))
        nl.addWidget(etiqueta(T("Se copia el iPhone entero, no solo WhatsApp. Si el iPhone ya cifraba sus copias, esta "
                                "también saldrá cifrada, con la misma contraseña."), "mini", True))
        v.addWidget(nota)
        self.estado = etiqueta("", "fuerte", True)
        self.barra = Barra()
        v.addWidget(self.estado)
        v.addWidget(self.barra)
        self.estado.hide()
        self.barra.hide()
        self.no = boton(T("Cerrar"), self.reject)
        self.si = boton(T("Empezar"), self._empezar, "primario")
        for b in (self.no, self.cambiar):
            b.setAutoDefault(False)
        v.addLayout(fila(None, self.no, self.si, sp=10))
        nucleo.mensaje.connect(self._recibe)
        self._espacio()

    def _espacio(self, *_):
        """Espacio libre en el disco elegido, aunque la carpeta todavía no exista."""
        d = os.path.abspath(os.path.expanduser(self.dest.text().strip() or "~"))
        while not os.path.isdir(d):
            d = os.path.dirname(d)
        try:
            self.libre.setText(T("{espacio} libres en ese disco. La copia puede ocupar casi tanto como lo que tienes "
                                 "usado en el iPhone.", espacio=fmt_bytes(shutil.disk_usage(d).free)))
        except OSError:
            self.libre.setText("")

    def _cambiar(self):
        d = QFileDialog.getExistingDirectory(self, T("Elige dónde guardar"), os.path.dirname(self.dest.text()))
        if d:
            self.dest.setText(os.path.join(os.path.normpath(d), "Copias_iPhone"))

    def _decir(self, texto, t="fuerte"):
        self.estado.setProperty("t", t)
        self.estado.style().unpolish(self.estado)
        self.estado.style().polish(self.estado)
        self.estado.setText(texto)
        self.estado.show()

    def _ocupado(self, si):
        for w in (self.dest, self.cambiar):
            w.setEnabled(not si)
        self.si.setVisible(not si)
        self.barra.setVisible(si)
        self.barra.poner(0)
        self.no.setEnabled(True)
        self.no.setText(T("Cancelar") if si else T("Cerrar"))

    def _empezar(self):
        if not self.dest.text().strip():
            self.dest.setFocus()
            return
        d = os.path.abspath(os.path.expanduser(self.dest.text().strip()))
        self.dest.setText(d)
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            self._decir(T("No se puede escribir en esa carpeta. Elige otra."), "error")
            return
        linux.recordar_carpeta(d)
        self._ocupado(True)
        self._decir(T(ESTADOS["conectar"]))
        self.nu.hacer_copia(d)

    def _recibe(self, tipo, datos):
        if tipo != "copia":
            return
        estado, dato = datos
        if estado == "hecha":
            self.hecha = dato
            self.accept()
        elif estado == "fallo":
            self._ocupado(False)
            self._decir(dato, "error")
        elif estado == "cancelada":
            self._ocupado(False)
            self._decir(T("Copia cancelada."))
        elif self.nu.copiando and self.nu.copiando.is_set():
            return
        elif estado == "copiando":
            self.barra.poner(dato / 100)
            self._decir(T("Copiando el iPhone… {pct} %", pct=dato))
        elif estado == "preparando":
            self._decir(T("Preparando la copia de «{nombre}»…", nombre=dato))
        else:
            self._decir(T(ESTADOS[estado]))

    def reject(self):
        """Cerrar la ventana; si se está copiando, primero hay que cancelar."""
        ev = self.nu.copiando
        if ev is None:
            super().reject()
        elif not ev.is_set() and preguntar(self, "SalvaChats", T("¿Cancelar la copia del iPhone?"), T("Sí"), T("No")):
            if self.nu.copiando is ev:       # puede haber terminado mientras se preguntaba
                ev.set()
                self.no.setEnabled(False)
                self._decir(T("Cancelando…"))
