# -*- coding: utf-8 -*-
"""Pantallas de exportar (iPhone y Android), progreso y ayuda."""
import datetime as dt
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontDatabase, QGuiApplication
from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout, QWidget

import motor
from base import (Barra, Buscador, Casilla, Copia, Ficha, Icono, Paso, Telefono, boton, desplazable, etiqueta, fila,
                  linea, logo_ios, marco, preguntar, telefono_android, telefono_iphone, vaciar)
from idioma import N, T, lista, miles
from motor import LINUX, L, fmt_bytes
from nucleo import TIPOS
from textos_ayuda import HELP_FAQ, HELP_TOPICS

NOMBRES = {"Fotos": N("Fotos"), "Videos": N("Vídeos"), "Audios": N("Audios"), "Documentos": N("Documentos"),
           "Stickers": N("Stickers")}
UNO_VARIOS = {"Fotos": (N("{n} foto"), N("{n} fotos")), "Videos": (N("{n} vídeo"), N("{n} vídeos")),
              "Audios": (N("{n} audio"), N("{n} audios")), "Documentos": (N("{n} documento"), N("{n} documentos")),
              "Stickers": (N("{n} sticker"), N("{n} stickers"))}
OCULTO = "••••••••••"
CUANTAS = 4


def version():
    """Línea pequeña con la versión, para el pie de los paneles laterales."""
    return etiqueta(T("Versión {v}", v=motor.VERSION), "mini")


def cuenta(tipo, n):
    uno, varios = UNO_VARIOS[tipo]
    return T(uno if n == 1 else varios, n=miles(n))


def abrir_ruta(ruta):
    """Abre un archivo o una carpeta con el programa del sistema que toque."""
    if LINUX:
        import linux
        return linux.abrir(ruta)
    try:
        if hasattr(os, "startfile"):
            os.startfile(ruta)
        else:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(ruta))
        return True
    except OSError:
        return False


def leer_fecha(texto):
    """Fecha escrita a mano, o None si está vacía. ValueError si no se entiende."""
    texto = texto.strip()
    if not texto:
        return None
    for f in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(texto, f).date()
        except ValueError:
            pass
    raise ValueError(texto)


class Exportar(QWidget):
    """Parte común de las dos pantallas de exportar."""
    empezar = Signal()
    ayuda = Signal(str)
    aviso = Signal(str)
    PASOS, NOTA, ROTULO, CAMPOS = (), "", "", ()

    def __init__(self, nucleo):
        super().__init__()
        self.nu = nucleo
        self.setObjectName("pagina")
        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(self._lateral())
        cuerpo = QWidget()
        cuerpo.setObjectName("pagina")
        self.v = v = QVBoxLayout(cuerpo)
        v.setContentsMargins(32, 24, 32, 20)
        v.setSpacing(12)
        self._origen(v)
        v.addWidget(linea())
        v.addSpacing(4)
        v.addWidget(etiqueta(T("2 · Qué guardar"), "titulo"))
        self.fichas, fl = {}, QHBoxLayout()
        fl.setSpacing(12)
        for t in TIPOS:
            f = Ficha(t, T(NOMBRES[t]), t in self._tipos())
            f.toggled.connect(self._cambia_tipos)
            fl.addWidget(f)
            self.fichas[t] = f
        v.addLayout(fl)
        self._opciones(v)
        v.addStretch(1)
        der = QVBoxLayout()
        der.setSpacing(0)
        der.addWidget(desplazable(cuerpo), 1)
        pie = QWidget()
        pie.setObjectName("pagina")
        pv = QVBoxLayout(pie)
        pv.setContentsMargins(32, 0, 32, 20)
        pv.setSpacing(16)
        pv.addWidget(linea())
        self.res = etiqueta("", "suave", True)
        self.go = boton(T("Exportar datos seleccionados"), self._empezar, "primario")
        self.go.setMinimumHeight(46)
        h = QHBoxLayout()
        h.addWidget(self.res, 1)
        h.addSpacing(20)
        h.addWidget(self.go)
        pv.addLayout(h)
        der.addWidget(pie)
        raiz.addLayout(der, 1)

    def _lateral(self):
        w = QWidget()
        w.setObjectName("lateral")
        w.setFixedWidth(250)
        v = QVBoxLayout(w)
        v.setContentsMargins(18, 24, 18, 18)
        v.setSpacing(16)
        v.addWidget(etiqueta(T("PASOS"), "rotulo"))
        self.pasos = []
        for i, (a, b) in enumerate(self.PASOS, 1):
            t = QVBoxLayout()
            t.setSpacing(0)
            t.addWidget(etiqueta(T(a), "fuerte"))
            t.addWidget(etiqueta(T(b), "suave"))
            p = Paso(i, "pendiente")
            self.pasos.append(p)
            v.addLayout(fila(p, t, None, sp=12))
        v.addSpacing(4)
        self.tarjeta, tl = marco("tarjeta", (16, 14, 16, 14), 3)
        tl.addWidget(etiqueta(T(self.ROTULO), "rotulo"))
        tl.addSpacing(6)
        self.tel = Telefono()
        tl.addWidget(self.tel)
        tl.addSpacing(4)
        self.campos = {}
        for k, nombre in self.CAMPOS:
            caja = QWidget()
            cv = QVBoxLayout(caja)
            cv.setContentsMargins(0, 0, 0, 5)
            cv.setSpacing(3)
            cv.addWidget(etiqueta(T(nombre), "mini"))
            e = etiqueta("", "verde" if k == "estado" else "fuerte", k in ("estado", "modelo", "espacio"))
            if k == "serie":
                self.ver_serie = boton(T("Mostrar"), self._serie, "enlace")
                cv.addLayout(fila(e, None, self.ver_serie))
            else:
                cv.addWidget(e)
            tl.addWidget(caja)
            self.campos[k] = (caja, e)
        v.addWidget(self.tarjeta)
        v.addStretch(1)
        nota, nl = marco("nota", (12, 10, 12, 10), 9, True)
        nl.addWidget(Icono("escudo", 20))
        nl.addWidget(etiqueta(T(self.NOTA), "mini", True), 1)
        v.addWidget(nota)
        v.addWidget(version())
        a = desplazable(w)
        a.setFixedWidth(250)
        return a

    def campo(self, k, texto):
        caja, e = self.campos[k]
        e.setText(texto or "")
        caja.setVisible(bool(texto))

    def paso(self, activo):
        for i, p in enumerate(self.pasos, 1):
            p.poner("hecho" if i <= activo else "pendiente")

    def _destino(self, v, texto, guardar, cambiar):
        self.dest = QLineEdit(texto)
        self.dest.textChanged.connect(guardar)
        v.addLayout(fila(etiqueta(T("Guardar en")), self.dest, boton(T("Cambiar…"), cambiar), sp=12))

    def _cambia_tipos(self, *_):
        t = self._tipos()
        t.clear()
        t.update(k for k, f in self.fichas.items() if f.isChecked())
        self.resumen()

    def decir(self, texto, vale=True):
        self.res.setText(texto[:1].upper() + texto[1:])
        t = "suave" if vale else "error"
        if self.res.property("t") != t:
            self.res.setProperty("t", t)
            self.res.style().unpolish(self.res)
            self.res.style().polish(self.res)
        self.go.setEnabled(vale)


class ExportarIPhone(Exportar):
    PASOS = ((N("Elegir la copia"), N("del iPhone en este PC")), (N("Qué guardar"), N("fotos, vídeos y más")),
             (N("Guardar"), N("en tu Escritorio")))
    NOTA = N("Solo lee la copia. No cambia nada en tu iPhone.")
    ROTULO = N("COPIA SELECCIONADA")
    CAMPOS = (("modelo", N("Modelo")), ("capacidad", N("Capacidad")), ("ios", N("Versión de iOS")),
              ("serie", N("Nº de serie")))

    def __init__(self, nucleo):
        self.todas = self.instalando = self.recien = False
        super().__init__(nucleo)
        self.pintar_copias()
        self.pintar_apple()
        self.resumen()

    def _tipos(self):
        return self.nu.tipos

    def _origen(self, v):
        self.banda, self.bl = marco("aviso", (14, 10, 14, 10), 12, True)
        self.banda.hide()
        v.addWidget(self.banda)
        v.addLayout(fila(etiqueta(T("1 · Copia de seguridad del iPhone"), "titulo"), None,
                         boton(T("Buscar copias"), self.buscar), boton(T("Elegir carpeta…"), self._otra)))
        self.caja = QVBoxLayout()
        self.caja.setSpacing(12)
        v.addLayout(self.caja)
        self.clave_caja, cl = marco("aviso", (14, 10, 14, 10), 12, True)
        cl.addWidget(Icono("candado", 20, "warn"))
        cl.addWidget(etiqueta(T("Contraseña de la copia")))
        self.clave = QLineEdit(self.nu.clave)
        self.clave.setEchoMode(QLineEdit.EchoMode.Password)
        self.clave.setPlaceholderText(T("La que pusiste al cifrarla"))
        self.clave.textChanged.connect(self._clave)
        cl.addWidget(self.clave, 1)
        ver = boton(T("Ver"))
        ver.setCheckable(True)
        ver.toggled.connect(self._ver_clave)
        cl.addWidget(ver)
        v.addWidget(self.clave_caja)
        hacer = (boton(T("Hacer copia del iPhone"), self.hacer_copia, "primario"),) if LINUX else ()
        v.addLayout(fila(*hacer, None, boton(T("¿No ves tu copia? Cómo crearla"), lambda: self.ayuda.emit("copia"), "enlace")))

    def _opciones(self, v):
        self.op1 = Casilla(T("Una carpeta por chat"), self.nu.por_chat)
        self.op2 = Casilla(T("Guardar las conversaciones en texto"), self.nu.en_texto)
        self.op1.toggled.connect(lambda on: setattr(self.nu, "por_chat", on))
        self.op2.toggled.connect(self._texto)
        v.addLayout(fila(self.op1, self.op2, None, sp=24))
        self._destino(v, self.nu.salida, lambda t: setattr(self.nu, "salida", t), self._cambiar)

    def _texto(self, on):
        self.nu.en_texto = on
        self.resumen()

    def _clave(self, t):
        self.nu.clave = t

    def _ver_clave(self, on):
        self.clave.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password)

    # --- copias
    def pintar_copias(self):
        vaciar(self.caja)
        bs, sel = self.nu.copias, self.nu.sel
        if not bs:
            f, fl = marco("suave", (16, 14, 16, 14), 4)
            fl.addWidget(etiqueta(T("No se ha encontrado ninguna copia del iPhone en este PC."), "fuerte", True))
            fl.addWidget(etiqueta(T("Pulsa «Hacer copia del iPhone», o «Elegir carpeta…» si la tienes en otro sitio."
                                    if LINUX else
                                    "Pulsa «¿No ves tu copia? Cómo crearla» y sigue los pasos, o «Elegir carpeta…» "
                                    "si la tienes en otro sitio."), "suave", True))
            self.caja.addWidget(f)
        ver = range(len(bs)) if self.todas else sorted({*range(min(CUANTAS, len(bs))), *([sel] if bs else [])})
        for i in ver:
            b = bs[i]
            t = T("Última copia: {fecha}" if i == 0 else "Copia: {fecha}", fecha=b.date_str.replace(" ", ", "))
            c = Copia(dict(nombre=f"{b.device} · {T(b.model)}", detalle=(f"iOS {b.ios} · " if b.ios else "") + t,
                           etiqueta=T("Cifrada") if b.encrypted else T("Sin cifrar"), cifrada=b.encrypted,
                           logo=logo_ios(b)))
            c.setChecked(i == sel)
            c.clicked.connect(lambda _=0, i=i: self._elegir(i))
            self.caja.addWidget(c)
        if len(ver) < len(bs):
            self.caja.addLayout(fila(boton(T("Ver todas las copias ({n})", n=len(bs)), self._todas, "enlace"), None))
        self._ficha()

    def _todas(self):
        self.todas = True
        self.pintar_copias()

    def _ficha(self):
        b = self.nu.copia
        self.tarjeta.setVisible(b is not None)
        self.clave_caja.setVisible(b is not None and b.encrypted)
        self.paso(2 if b else 1)
        if b:
            self.tel.poner(telefono_iphone(b))
            self.campo("modelo", T(b.model))
            self.campo("capacidad", b.capacity)      # solo con el iPhone conectado
            self.campo("ios", f"iOS {b.ios}" if b.ios else "")
            self.campo("serie", OCULTO if b.serial else "")
            self.ver_serie.setText(T("Mostrar"))
            self.nu.mirar_capacidad()

    def _elegir(self, i):
        self.nu.sel = i
        self._ficha()

    def capacidad(self, datos):
        b, cap = datos
        if b.capacity != cap:
            b.capacity = cap
            if b is self.nu.copia:
                self.campo("capacidad", cap)

    def _serie(self):
        e = self.campos["serie"][1]
        oculto = e.text() == OCULTO
        e.setText(self.nu.copia.serial if oculto else OCULTO)
        self.ver_serie.setText(T("Ocultar") if oculto else T("Mostrar"))

    def buscar(self):
        L("clic").info("Buscar copias")
        self.nu.buscar_copias()
        self.pintar_copias()
        if LINUX:
            self.nu.mirar_apple()        # por si ya se han instalado los componentes
        n = len(self.nu.copias)
        self.aviso.emit(T("No se ha encontrado ninguna copia") if not n else
                        T("1 copia encontrada") if n == 1 else T("{n} copias encontradas", n=n))

    def _otra(self):
        d = QFileDialog.getExistingDirectory(self, T("Carpeta de la copia (contiene Manifest.db)"))
        if d:
            hay = self.nu.anyadir_carpeta(os.path.normpath(d))
            self.pintar_copias()
            if not hay:
                self.aviso.emit(T("En esa carpeta no hay una copia del iPhone (falta Manifest.db)."))

    def _cambiar(self):
        d = QFileDialog.getExistingDirectory(self, T("Elige dónde guardar"), os.path.dirname(self.nu.salida))
        if d:
            self.dest.setText(os.path.join(os.path.normpath(d), "WhatsApp_iPhone"))

    # --- hacer la copia (Linux)
    def hacer_copia(self):
        from copia import HacerCopia
        L("clic").info("Hacer copia del iPhone")
        if self.nu.apple and not self.nu.apple["found"]:
            self.aviso.emit(T("Primero instala los componentes que faltan para conectar el iPhone."))
            self.nu.mirar_apple()
            return
        d = HacerCopia(self, self.nu)
        d.exec()
        if d.hecha:
            self.nu.anyadir_copia(d.hecha)
            self.pintar_copias()
            self.aviso.emit(T("Copia terminada"))
        d.deleteLater()

    def _copiar_orden(self, orden):
        QGuiApplication.clipboard().setText(orden)
        self.aviso.emit(T("Orden copiada. Pégala en una terminal y, al terminar, pulsa «Buscar copias»."))

    # --- Dispositivos Apple
    def _banda(self, texto, nombre="aviso", bt=None, fn=None):
        vaciar(self.bl)
        self.banda.setObjectName(nombre)
        self.banda.style().unpolish(self.banda)
        self.banda.style().polish(self.banda)
        self.bl.addWidget(etiqueta(texto, "", True), 1)
        if bt:
            self.bl.addWidget(boton(bt, fn, "primario"))
        self.banda.show()

    def pintar_apple(self):
        i = self.nu.apple
        if i is None or self.instalando:
            return
        if LINUX:
            self.banda.hide()
            if not i["found"]:
                import linux
                orden = linux.instalar("iphone")
                self._banda(T("Faltan componentes para conectar el iPhone. Instálalos con esta orden en una terminal: "
                              "{orden}", orden=orden), "aviso", T("Copiar orden"), lambda: self._copiar_orden(orden))
        elif i["found"]:
            self.banda.hide()
            if self.recien:
                self._banda(T("{app} está instalado. Ábrelo, conecta el iPhone y haz una copia en «este ordenador».",
                              app=i["name"] or T("Dispositivos Apple")), "nota", T("Abrir"), self.abrir_apple)
        else:
            self._banda(T("No se ha encontrado «Dispositivos Apple» ni iTunes en este PC. Hace falta para conectar "
                          "el iPhone y crear la copia."), "aviso", T("Instalar ahora"), self.instalar)

    def abrir_apple(self):
        i = self.nu.apple
        if LINUX:
            self.hacer_copia()
        elif i and not i["found"]:
            if preguntar(self, "SalvaChats", T("¿Instalar «Dispositivos Apple» ahora?"), T("Sí"), T("No")):
                self.instalar()
        elif i and (i["appid"] or i["exe"]):
            motor.launch_apple_app(i)
        else:
            motor.open_store_page()

    def instalar(self):
        if not self.instalando:
            self.instalando = True
            self._banda(T("Instalando «Dispositivos Apple» desde Microsoft… puede tardar unos minutos. "
                          "Si Windows te pregunta, acepta."), "nota")
            self.nu.instalar_apple()

    def instalado(self, datos):
        ok, msg = datos
        self.instalando = False
        if ok:
            self.recien = True
            self.nu.mirar_apple()
            return
        if msg != "nowinget":
            L("apple").warning(f"Instalación sin terminar: {msg}")
        self._banda(T("No se ha podido instalar automáticamente en este PC. Ábrelo en la Microsoft Store e "
                      "instálalo desde ahí."), "fallo", T("Abrir Store"), motor.open_store_page)

    # --- exportar
    def resumen(self):
        t = [T(NOMBRES[k]).lower() for k in TIPOS if k in self.nu.tipos]
        if not t and not self.nu.en_texto:
            self.decir(T("Marca al menos una cosa que guardar."), False)
        elif not t:
            self.decir(T("Se guardarán solo las conversaciones en texto."))
        elif self.nu.en_texto:
            self.decir(T("Se guardarán {cosas} de todos los chats y las conversaciones en texto.", cosas=lista(t)))
        else:
            self.decir(T("Se guardarán {cosas} de todos los chats.", cosas=lista(t)))

    def listo(self):
        """Comprueba que se puede exportar; si no, avisa."""
        b = self.nu.copia
        if b is None:
            self.aviso.emit(T("Primero elige una copia de seguridad."))
        elif b.encrypted and not self.nu.clave:
            self.aviso.emit(T("Esta copia está cifrada. Escribe su contraseña."))
            self.clave.setFocus()
        elif not self.nu.salida.strip():
            self.aviso.emit(T("Elige dónde guardar"))
            self.dest.setFocus()
        else:
            return True
        return False

    def _empezar(self):
        if self.listo():
            self.empezar.emit()


class ExportarAndroid(Exportar):
    PASOS = ((N("Conectar el móvil"), N("por cable USB")), (N("Qué guardar"), N("tipos y fechas")),
             (N("Guardar"), N("en la carpeta que elijas")))
    NOTA = N("Solo copia archivos. No borra ni cambia nada en el móvil.")
    ROTULO = N("MÓVIL CONECTADO")
    CAMPOS = (("modelo", N("Modelo")), ("espacio", N("Almacenamiento")), ("estado", N("Estado")))

    def __init__(self, nucleo):
        super().__init__(nucleo)
        self.sin_pywin32 = False
        self.pintar()

    def _tipos(self):
        return self.nu.a_tipos

    def _origen(self, v):
        v.addLayout(fila(etiqueta(T("1 · Teléfono Android"), "titulo"), None,
                         boton(T("Buscar de nuevo"), self.buscar), boton(T("Elegir carpeta…"), self._otra)))
        self.caja = QVBoxLayout()
        v.addLayout(self.caja)
        self._puesta = None
        v.addWidget(etiqueta(T("¿No aparece? Desbloquea el móvil, baja la barra de notificaciones y elige "
                               "«Transferencia de archivos» en las opciones del USB."), "suave", True))

    def _opciones(self, v):
        self.f1, self.f2 = self._fecha("desde"), self._fecha("hasta")
        v.addLayout(fila(etiqueta(T("Desde")), self.f1, etiqueta(T("hasta")), self.f2,
                         etiqueta(T("dd/mm/aaaa; vacío = sin límite"), "mini"), None, sp=10))
        op1 = Casilla(T("Incluir lo que yo envié"), self.nu.enviados)
        op2 = Casilla(T("No repetir lo ya copiado"), self.nu.no_repetir)
        op1.toggled.connect(lambda on: (setattr(self.nu, "enviados", on), self.resumen()))
        op2.toggled.connect(lambda on: (setattr(self.nu, "no_repetir", on), self.resumen()))
        v.addLayout(fila(op1, op2, None, sp=24))
        self._destino(v, self.nu.a_salida, lambda t: setattr(self.nu, "a_salida", t), self._cambiar)
        v.addWidget(etiqueta(T("Se ordenará por tipo, año y mes: {ejemplo} (lo enviado, en una subcarpeta «Enviados»)",
                               ejemplo=os.path.join("Fotos", "2026", "12 - Diciembre", "IMG-20261215-WA0003.jpg")),
                             "suave", True))

    def _fecha(self, cual):
        e = QLineEdit(getattr(self.nu, cual))
        e.setFixedWidth(118)
        e.setPlaceholderText(T("dd/mm/aaaa"))
        e.setMaxLength(10)
        e.textChanged.connect(lambda t: setattr(self.nu, cual, t))
        e.editingFinished.connect(self.resumen)
        return e

    def _tarjeta(self, nombre, detalle, etiq="", bien=False):
        """Tarjeta del móvil. No se rehace si no ha cambiado (se mira cada pocos segundos)."""
        nueva = (nombre, detalle, etiq, bien)
        if nueva != self._puesta:
            self._puesta = nueva
            vaciar(self.caja)
            c = Copia(dict(nombre=nombre, detalle=detalle, etiqueta=etiq))
            c.setChecked(bien)
            c.setEnabled(False)
            c.setToolTip(detalle)
            self.caja.addWidget(c)

    def _estado(self, modelo, espacio, estado, bien):
        self.tel.poner(telefono_android(bien))
        self.campo("modelo", modelo)
        self.campo("espacio", espacio)
        self.campo("estado", estado)
        self.paso(2 if bien else 1)

    @staticmethod
    def _espacio(p):
        cap, libre = p.get("capacity"), p.get("free")
        if not cap:
            return ""
        gb = cap / 1e9
        s = next((s for s in (16, 32, 64, 128, 256, 512, 1024) if gb <= s * 1.02), round(gb))
        t = "1 TB" if s == 1024 else f"{s} GB"
        return t + (" · " + T("{espacio} libres", espacio=fmt_bytes(libre)) if libre else "")

    def pintar(self):
        nu, p = self.nu, self.nu.a_movil
        if nu.a_carpeta:
            d = nu.a_carpeta
            nombre = os.path.basename(d) or d
            self._tarjeta(nombre, T("Carpeta elegida: {ruta}", ruta=d), T("Carpeta"), True)
            self._estado(nombre, "", "● " + T("Carpeta del PC"), True)
        elif self.sin_pywin32 and LINUX:
            import linux
            self._tarjeta(T("Falta un componente para leer el móvil"),
                          T("Instálalo en una terminal: {orden}", orden=linux.instalar("android")))
            self._estado("", "", T("Sin conectar"), False)
        elif self.sin_pywin32:
            self._tarjeta(T("Falta un componente de Windows"),
                          T("Vuelve a generar el .exe con Crear_EXE.bat.") if motor.FROZEN else
                          T("Cierra la app y ábrela con Iniciar.bat para instalarlo (pywin32)."))
            self._estado("", "", T("Sin conectar"), False)
        elif not p:
            self._tarjeta(T("No hay ningún móvil Android conectado"),
                          T("Conéctalo con el cable USB y desbloquéalo." if LINUX else
                            "Conéctalo con el cable USB. Si se ve como una unidad (E:), usa «Elegir carpeta…»."))
            self._estado("", "", T("Sin conectar"), False)
        else:
            nombre, esp = T("{movil} · conectado por USB", movil=p["name"]), self._espacio(p)
            if p.get("locked"):
                self._tarjeta(nombre, T("Desbloquéalo y elige «Transferencia de archivos» para ver su contenido."))
                self._estado(p["name"], esp, T("Bloqueado o solo carga"), False)
            elif not p.get("media"):
                self._tarjeta(nombre, T("No se encuentra la carpeta de WhatsApp en este móvil."))
                self._estado(p["name"], esp, T("Sin WhatsApp"), False)
            else:
                self._tarjeta(nombre, " › ".join(p["media"]),
                              "WhatsApp Business" if "w4b" in "/".join(p["media"]) else "WhatsApp", True)
                self._estado(p["name"], esp, "● " + T("Transferencia de archivos"), True)
        for t, f in self.fichas.items():
            n, b = (nu.a_cuenta or {}).get(t, (0, 0))
            f.poner_detalle(T("contando…") if nu.a_contando else "" if nu.a_cuenta is None else
                            f"{miles(n)} · {fmt_bytes(b)}" if n else T("ninguno"))
        self.resumen()

    def moviles(self, datos):
        nu = self.nu
        nu.a_buscando = False
        ok, ms = datos
        self.sin_pywin32 = not ok
        if nu.a_carpeta:
            return
        p = next((m for m in ms if m.get("media")), None) or (ms[0] if ms else None)
        nu.a_movil = p
        if p and p.get("media"):
            if nu.a_origen != ("mtp", p["id"]):
                nu.contar(("mtp", p["id"]), p)
        else:
            nu.a_origen = nu.a_archivos = nu.a_cuenta = None
            nu.a_contando = False
        self.pintar()

    def contado(self, datos):
        nu = self.nu
        origen, r, error = datos
        if origen != nu.a_origen:
            return
        nu.a_contando = False
        nu.a_archivos, nu.a_cuenta = r or (None, None)
        self.pintar()
        if error:
            self.aviso.emit(error)
        elif not nu.a_archivos:
            self.aviso.emit(T("No hay fotos, vídeos ni audios de WhatsApp en esa carpeta."))

    def buscar(self):
        self.nu.a_carpeta = self.nu.a_origen = None
        self.nu.buscar_movil()

    def _otra(self):
        d = QFileDialog.getExistingDirectory(self, T("Carpeta del móvil o carpeta de WhatsApp"))
        if d:
            d = os.path.normpath(d)
            self.nu.a_carpeta = d
            self.nu.contar(("dir", d), d)
            self.pintar()

    def _cambiar(self):
        d = QFileDialog.getExistingDirectory(self, T("Elige dónde guardar"), os.path.dirname(self.nu.a_salida))
        if d:
            self.dest.setText(os.path.normpath(d))

    def fechas(self):
        return leer_fecha(self.nu.desde), leer_fecha(self.nu.hasta)

    def resumen(self):
        nu = self.nu
        if not nu.a_tipos:
            return self.decir(T("Marca al menos una cosa que guardar."), False)
        if nu.a_contando:
            return self.decir(T("Contando los archivos del móvil…"))
        if nu.a_archivos is None:
            return self.decir(T("Conecta el móvil para ver cuántos archivos hay."))
        try:
            d0, d1 = self.fechas()
        except ValueError:
            self.decir(T("Revisa las fechas: escríbelas como 15/12/2026."), False)
            self.go.setEnabled(True)
            return None
        n = b = 0
        for e in nu.a_archivos:
            if e.cat in nu.a_tipos and (nu.enviados or not e.sent) and not (d0 and e.date and e.date < d0) \
                    and not (d1 and e.date and e.date > d1):
                n += 1
                b += e.size
        t = T("Se copiarán hasta {n} archivos ({peso}).", n=miles(n), peso=fmt_bytes(b))
        return self.decir(t + (" " + T("Lo que ya copiaste antes se salta.") if nu.no_repetir else ""))

    def listo(self):
        nu = self.nu
        if nu.a_contando:
            self.aviso.emit(T("Espera un momento: todavía se están contando los archivos."))
        elif nu.a_archivos is None:
            self.aviso.emit(T("Primero conecta el móvil (o elige una carpeta)."))
        elif not nu.a_salida.strip():
            self.aviso.emit(T("Elige dónde guardar"))
        else:
            try:
                d0, d1 = self.fechas()
            except ValueError:
                self.aviso.emit(T("Revisa las fechas: escríbelas como 15/12/2026."))
                return False
            if d0 and d1 and d0 > d1:
                self.aviso.emit(T("«Desde» tiene que ser anterior a «hasta»."))
                return False
            return True
        return False

    def _empezar(self):
        if self.listo():
            self.empezar.emit()


class Progreso(QWidget):
    volver = Signal()
    aviso = Signal(str)
    FASES = (N("Abriendo la copia"), N("Leyendo los chats"), N("Copiando los archivos"),
             N("Guardando conversaciones en texto"))
    FASES_A = (N("Conectando con el móvil"), N("Contando los archivos"), N("Copiando al PC"), N("Terminando"))

    def __init__(self, nucleo):
        super().__init__()
        self.nu = nucleo
        self.setObjectName("gris")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(28, 28, 28, 28)
        lay.setSpacing(24)
        a, self.a = marco("tarjeta", (30, 28, 30, 26), 12)
        b, self.b = marco("tarjeta", (30, 28, 30, 26), 12)
        lay.addWidget(a, 1)
        lay.addWidget(b, 1)
        self.lineas, self.detalles, self.resultado = [], None, None

    def empezar(self, android, texto, chat=None):
        self.lineas.clear()
        self.resultado, self.etapa = None, 0
        self.fases = [T(f) for f in (self.FASES_A if android else self.FASES)]
        if not android and not texto:
            self.fases[3] = T("Terminando")
        vaciar(self.a)
        vaciar(self.b)
        self.tit = etiqueta(T("Copiando del móvil al PC…") if android else
                            T("Guardando «{chat}»…", chat=chat) if chat else T("Guardando tu WhatsApp…"),
                            "grande", True)
        self.barra, self.fase, self.pct = Barra(), etiqueta("", "suave"), etiqueta("", "suave")
        self.a.addWidget(etiqueta(T("MIENTRAS COPIA"), "rotulo"))
        self.a.addWidget(self.tit)
        self.a.addSpacing(6)
        self.a.addWidget(self.barra)
        self.a.addLayout(fila(self.fase, None, self.pct))
        self.a.addSpacing(10)
        self.pasos = []
        for f in self.fases:
            c = Paso(0, "pendiente", 24)
            self.a.addLayout(fila(c, etiqueta(f), None, sp=12))
            self.pasos.append(c)
        self.error = etiqueta("", "error", True)
        self.error.hide()
        self.a.addWidget(self.error)
        self.a.addStretch(1)
        self.pie = etiqueta(T("Puede tardar unos minutos. Puedes seguir usando el PC."), "suave", True)
        self.a.addWidget(self.pie)
        self.canc = boton(T("Cancelar"), self._cancelar)
        self.a.addLayout(fila(self.canc, None, boton(T("Ver detalles"), self._detalles, "enlace")))
        self.b.addWidget(etiqueta(T("AL TERMINAR"), "rotulo"))
        self.b.addWidget(etiqueta(T("Cuando termine verás aquí dónde está todo."), "suave", True))
        self.b.addStretch(1)
        self.poner_etapa(0)

    def _cancelar(self):
        if self.nu.ejecutando:
            self.nu.cancelar.set()
            self.canc.setEnabled(False)
            self.canc.setText(T("Cancelando…"))
        else:
            self.volver.emit()

    def poner_etapa(self, n):
        self.etapa = n
        for i, c in enumerate(self.pasos):
            c.poner("ok" if i < n else "activo" if i == n else "pendiente")
        if n < len(self.fases):
            self.fase.setText(self.fases[n])
        if n >= 3:
            self.barra.poner(1)
            self.pct.setText("100 %")

    def avance(self, datos):
        i, n = datos
        self.barra.poner(i / max(n, 1))
        self.pct.setText(T("{pct} %   ({i} de {n})", pct=int(i * 100 / max(n, 1)), i=miles(i), n=miles(n)))

    def log(self, texto):
        self.lineas.append(texto)
        if self.detalles:
            self.detalles.appendPlainText(texto)

    def _detalles(self):
        d = QDialog(self)
        d.setWindowTitle(T("Detalles"))
        d.resize(680, 400)
        v = QVBoxLayout(d)
        self.detalles = QPlainTextEdit("\n".join(self.lineas))
        self.detalles.setReadOnly(True)
        self.detalles.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        v.addWidget(self.detalles)
        d.exec()
        self.detalles = None
        d.deleteLater()

    def fallo(self, texto):
        for i, c in enumerate(self.pasos):
            c.poner("ok" if i < self.etapa else "pendiente")
        self.tit.setText(T("No se ha podido terminar"))
        self.error.setText(texto)
        self.error.show()
        self._parado()

    def _parado(self):
        self.pie.hide()
        self.canc.setEnabled(True)
        self.canc.setText(T("Volver al inicio"))

    def fin(self, r):
        self.resultado = r
        self.poner_etapa(len(self.fases))
        self.tit.setText(T("Copia terminada"))
        self.fase.setText(T("Terminado"))
        self._parado()
        self.canc.hide()
        vaciar(self.b)
        self.b.addWidget(etiqueta(T("AL TERMINAR"), "rotulo"))
        self.b.addLayout(fila(Paso(0, "ok", 44), etiqueta(T("¡Listo!"), "grande"), None, sp=14))
        self.b.addWidget(etiqueta(self._texto(r), "intro", True))
        self.b.addWidget(etiqueta(r["out"], "suave", True))
        self.b.addWidget(self._arbol(r["out"]))
        self.b.addStretch(1)
        self.b.addLayout(fila(boton(T("Abrir carpeta"), self._abrir, "primario"),
                              boton(T("Volver al inicio"), self.volver.emit), None, sp=10))

    def _abrir(self):
        if not abrir_ruta(self.resultado["out"]):
            self.aviso.emit(T("No se ha podido abrir la carpeta"))

    @staticmethod
    def _texto(r):
        cosas = [cuenta(t, r["counts"][t]) for t in TIPOS if r["counts"].get(t)]
        n = r.get("chats")
        if n:
            cosas.append(T("1 conversación") if n == 1 else T("{n} conversaciones", n=miles(n)))
        if cosas:
            t = T("Se han guardado {cosas}.", cosas=lista(cosas))
        else:
            t = T("No había archivos nuevos que copiar.") if r.get("android") else T("No había nada que guardar.")
        if r.get("skipped"):
            t += " " + T("{n} ya estaban copiados de antes y se han saltado.", n=miles(r["skipped"]))
        if r.get("errors"):
            t += " " + T("{n} no se han podido copiar (mira «Ver detalles»).", n=miles(r["errors"]))
        return t

    @staticmethod
    def _arbol(out):
        def dentro(d):
            try:
                return sorted(x for x in os.listdir(d) if not x.startswith((".", "_")))
            except OSError:
                return []
        f, fl = marco("suave", (18, 16, 18, 16), 5)
        fl.addLayout(fila(Icono("carpeta", 20), etiqueta(os.path.basename(out) or out, "fuerte"), None))
        subs = [d for d in dentro(out) if os.path.isdir(os.path.join(out, d))]
        for d in subs[:5]:
            h = fila(Icono("carpeta", 17, "muted"), etiqueta(d),
                     etiqueta(" · ".join(dentro(os.path.join(out, d))[:4]), "mini"), None)
            h.setContentsMargins(26, 2, 0, 2)
            fl.addLayout(h)
        if len(subs) > 5:
            e = etiqueta(T("… y {n} más", n=miles(len(subs) - 5)), "mini")
            e.setContentsMargins(26, 2, 0, 2)
            fl.addWidget(e)
        return f


class Pregunta(QLabel):
    """Pregunta que se despliega. Es una etiqueta y no un botón para que los textos largos ocupen dos líneas."""
    pulsada = Signal()

    def __init__(self, texto):
        super().__init__(texto)
        self.setProperty("t", "faq")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.pulsada.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.pulsada.emit()
        else:
            super().keyPressEvent(e)


class Ayuda(QWidget):
    accion = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("pagina")
        self.modo, self.actual, self.abierta = "iPhone", "copia", None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        izq = QWidget()
        izq.setObjectName("lateral")
        izq.setFixedWidth(290)
        iv = QVBoxLayout(izq)
        iv.setContentsMargins(14, 18, 14, 14)
        self.q = Buscador(T("Buscar en la ayuda"))
        self.q.textChanged.connect(self._indice)
        iv.addWidget(self.q)
        self.ind = QVBoxLayout()
        self.ind.setSpacing(3)
        iv.addLayout(self.ind)
        iv.addStretch(1)
        pie = version()
        pie.setContentsMargins(12, 0, 0, 4)
        iv.addWidget(pie)
        lay.addWidget(izq)
        medio = QWidget()
        medio.setObjectName("pagina")
        self.m = QVBoxLayout(medio)
        self.m.setContentsMargins(38, 28, 38, 28)
        self.m.setSpacing(16)
        lay.addWidget(desplazable(medio), 1)
        der = QWidget()
        der.setObjectName("pagina")
        dv = QVBoxLayout(der)
        dv.setContentsMargins(6, 28, 20, 20)
        dv.setSpacing(9)
        dv.addWidget(etiqueta(T("PROBLEMAS FRECUENTES"), "rotulo"))
        self.faq = QVBoxLayout()
        self.faq.setSpacing(9)
        dv.addLayout(self.faq)
        dv.addStretch(1)
        nota, nl = marco("nota", (12, 10, 12, 10))
        nl.addWidget(etiqueta(T("Consejo: pulsa F1 en cualquier momento para abrir esta ayuda."), "mini", True))
        dv.addWidget(nota)
        a = desplazable(der)
        a.setFixedWidth(310)
        lay.addWidget(a)

    def _del_modo(self):
        return [t for t in HELP_TOPICS if t[0] in (self.modo, "Otros·" + self.modo)]

    def temas(self):
        q = self.q.text().strip().lower()
        return [t for t in self._del_modo() if q in " ".join(T(x) for x in (t[2], t[3], *t[4], t[5] or "")).lower()]

    def poner_modo(self, android):
        self.modo, self.abierta = "Android" if android else "iPhone", None
        self.q.clear()
        self.abrir(self._del_modo()[0][1])
        self._faq()

    def abrir(self, clave):
        self.actual = clave
        self._indice()
        ts = self._del_modo()
        k = next((i for i, x in enumerate(ts) if x[1] == clave), 0)
        t = ts[k]
        vaciar(self.m)
        self.m.addWidget(etiqueta(f"{T('Qué se puede hacer')} › {T(t[0].split('·')[0])}", "mini"))
        self.m.addWidget(etiqueta(T(t[2]), "grande", True))
        self.m.addWidget(etiqueta(T(t[3]), "intro", True))
        for i, s in enumerate(t[4], 1):
            h = QHBoxLayout()
            h.setSpacing(14)
            h.addWidget(Paso(i, "hecho", 28), 0, Qt.AlignmentFlag.AlignTop)
            e = etiqueta(T(s), "", True)
            e.setMinimumHeight(28)
            e.setAlignment(Qt.AlignmentFlag.AlignVCenter)
            h.addWidget(e, 1)
            self.m.addLayout(h)
        if t[5]:
            av, al = marco("aviso", (14, 12, 14, 12), 12, True)
            al.addWidget(Icono("alerta", 22, "warn"), 0, Qt.AlignmentFlag.AlignTop)
            al.addWidget(etiqueta(T(t[5]), "", True), 1)
            self.m.addWidget(av)
        if t[6]:
            self.m.addLayout(fila(*[boton(T(n), lambda a=a: self.accion.emit(a), "" if i else "primario")
                                    for i, (n, a) in enumerate(t[6])], None))
        if k + 1 < len(ts):
            self.m.addWidget(linea())
            self.m.addLayout(fila(None, boton(T("Siguiente: {tema} ›", tema=T(ts[k + 1][2])),
                                              lambda: self.abrir(ts[k + 1][1]), "enlace")))
        self.m.addStretch(1)

    def _indice(self, *_):
        vaciar(self.ind)
        grupo = None
        for t in self.temas():
            g = t[0].split("·")[0]
            if g != grupo:
                grupo = g
                e = etiqueta(T(g).upper(), "rotulo")
                e.setContentsMargins(12, 14, 0, 4)
                self.ind.addWidget(e)
            b = boton(T(t[2]), lambda c=t[1]: self.abrir(c), "indice")
            b.setCheckable(True)
            b.setChecked(t[1] == self.actual)
            self.ind.addWidget(b)
        if not grupo:
            e = etiqueta(T("Nada coincide con tu búsqueda."), "suave")
            e.setContentsMargins(12, 14, 0, 4)
            self.ind.addWidget(e)

    def _faq(self):
        vaciar(self.faq)
        for i, (p, r, modo) in enumerate(HELP_FAQ):
            if modo != self.modo:
                continue
            f, lay = marco("tarjeta", (14, 10, 14, 10), 6)
            on = self.abierta == i
            pregunta = Pregunta(("▾  " if on else "▸  ") + T(p))
            pregunta.pulsada.connect(lambda i=i: self._alternar(i))
            lay.addWidget(pregunta)
            if on:
                lay.addWidget(etiqueta(T(r), "suave", True))
            self.faq.addWidget(f)

    def _alternar(self, i):
        self.abierta = None if self.abierta == i else i
        self._faq()
