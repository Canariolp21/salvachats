# -*- coding: utf-8 -*-
"""
SalvaChats - Backup de WhatsApp de iPhone y Android a tu PC
===========================================================

Uso con ventana:   python salvachats.py
Uso por consola:   python salvachats.py --listar
                   python salvachats.py --backup CARPETA --out CARPETA [--password CLAVE]

motor.py        leer copias y móviles, exportar y registro (sin interfaz)
nucleo.py       estado de la app y trabajo en segundo plano
idioma.py       español, inglés y portugués (idiomas/*.json)
base.py         tema y piezas comunes de la interfaz
pantallas.py    exportar, progreso y ayuda        visor.py    ver conversaciones
"""
import argparse
import sys

import motor
from idioma import IDIOMAS, T, elegir_por_sistema, idioma, poner_idioma


def ventana():
    from PySide6.QtCore import QEventLoop, QLibraryInfo, QLocale, QRectF, QSize, Qt, QTimer, QTranslator
    from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
    from PySide6.QtWidgets import (QApplication, QLabel, QMenu, QPushButton, QSplashScreen, QStackedWidget, QVBoxLayout,
                                   QWidget)

    from base import C, F, Aviso, Segmento, boton, etiqueta, marco, pintar_icono, preguntar, recurso, tema

    class BotonTema(QPushButton):
        def __init__(self):
            super().__init__()
            self.setProperty("t", "tema")
            self.setFixedSize(40, 40)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setAccessibleName(T("Modo claro / oscuro"))
            self.setToolTip(T("Modo claro / oscuro"))

        def paintEvent(self, e):
            super().paintEvent(e)
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pintar_icono(p, "sol" if tema.oscuro else "luna", QRectF(9, 9, 22, 22), C("ink2"))

    class Carga(QSplashScreen):
        def __init__(self):
            pm = QPixmap(recurso("splash@2x.png"))
            pm.setDevicePixelRatio(pm.width() / 560)
            super().__init__(pm)
            self.f, self.t = 0.0, T("Iniciando…")

        def drawContents(self, p):
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#D8E9EA"))
            p.drawRoundedRect(QRectF(170, 264, 220, 5), 2.5, 2.5)
            p.setBrush(QColor("#0E7C8A"))
            p.drawRoundedRect(QRectF(170, 264, max(5, 220 * self.f), 5), 2.5, 2.5)
            p.setPen(QColor("#5F6663"))
            p.setFont(F(14))
            p.drawText(QRectF(0, 214, 560, 24), Qt.AlignmentFlag.AlignCenter,
                       T("Backup para iPhone y Android de WhatsApp a tu PC"))
            p.setPen(QColor("#5E6A64"))
            p.setFont(F(12))
            p.drawText(QRectF(0, 274, 560, 22), Qt.AlignmentFlag.AlignCenter, self.t)

        def paso(self, f, t):
            self.f, self.t = f, t
            self.repaint()
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    class Ventana(QWidget):
        def __init__(self, nucleo, paso=lambda f, t: None):
            super().__init__()
            self.nu, self.dentro, self.pestana, self.diag = nucleo, None, "exportar", None
            self.setObjectName("raiz")
            self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
            self.setWindowIcon(QIcon(recurso("icono.ico")))
            self.setMinimumSize(1040, 640)
            v = QVBoxLayout(self)
            v.setContentsMargins(0, 0, 0, 0)
            self.aviso = Aviso(self)
            self.montar(paso)
            nucleo.mensaje.connect(self.recibe)
            QShortcut(QKeySequence("F1"), self, activated=lambda: self.ir("ayuda"))
            QShortcut(QKeySequence("Ctrl+Shift+W"), self, activated=self.diagnostico)
            # Sondeos: solo con la ventana a la vista
            for ms, fn in ((5000, self._mirar_iphone), (4000, self._mirar_android), (30000, self._memoria)):
                t = QTimer(self, interval=ms)
                t.timeout.connect(fn)
                t.start()

        def montar(self, paso=lambda f, t: None):
            """Construye todas las pantallas en el idioma actual (también al cambiar de idioma)."""
            nu = self.nu
            paso(.2, T("Preparando las pantallas…"))
            import pantallas
            import visor
            fuera, d = self.dentro, QWidget()
            v = QVBoxLayout(d)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(0)
            barra, b = marco("barra", (18, 0, 14, 0), 2, True)
            barra.setFixedHeight(58)
            logo = QLabel()
            pm = QPixmap(recurso("icono.png")).scaled(QSize(60, 60), Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation)
            pm.setDevicePixelRatio(2)
            logo.setPixmap(pm)
            b.addWidget(logo)
            b.addSpacing(10)
            self.tabs = {}
            for k, t in (("exportar", T("Exportar")), ("visor", T("Ver conversaciones")),
                         ("ayuda", T("Qué se puede hacer"))):
                x = boton(t, lambda k=k: self.ir(k), "pestana")
                x.setCheckable(True)
                x.setFixedHeight(57)
                b.addWidget(x)
                self.tabs[k] = x
            b.addStretch(1)
            self.info = etiqueta("", "mini")
            b.addWidget(self.info)
            b.addSpacing(14)
            self.seg = Segmento([("iphone", "iPhone"), ("android", "Android")])
            self.seg.elegir(nu.modo, False)
            self.seg.elegido.connect(self.modo)
            b.addWidget(self.seg)
            b.addSpacing(6)
            self.idi = boton(idioma().upper(), self._menu_idioma)
            self.idi.setToolTip(T("Idioma"))
            self.idi.setAccessibleName(T("Idioma"))
            b.addWidget(self.idi)
            tm = BotonTema()
            tm.clicked.connect(self._tema)
            b.addWidget(tm)
            v.addWidget(barra)
            self.pila = QStackedWidget()
            self.pila.setObjectName("paginas")
            v.addWidget(self.pila, 1)
            paso(.45, T("Preparando la exportación…"))
            self.iph, self.andr = pantallas.ExportarIPhone(nu), pantallas.ExportarAndroid(nu)
            self.prog = pantallas.Progreso(nu)
            paso(.7, T("Preparando el visor de conversaciones…"))
            self.visor = visor.Visor(nu)
            paso(.9, T("Cargando la ayuda…"))
            self.ayuda = pantallas.Ayuda()
            for w in (self.iph, self.andr, self.prog, self.visor, self.ayuda):
                self.pila.addWidget(w)
            for w in (self.iph, self.andr, self.prog, self.visor):
                w.aviso.connect(self.aviso.decir)
            for w in (self.iph, self.andr):
                w.ayuda.connect(self.abrir_ayuda)
                w.empezar.connect(self.empezar)
            self.iph.copia_elegida.connect(self._info)
            self.visor.exportar.connect(self.exportar_chat)
            self.prog.volver.connect(self._volver)
            self.ayuda.accion.connect(self.accion)
            self.en_progreso = False
            self.dentro = d
            self.layout().addWidget(d)
            if fuera:
                self.layout().removeWidget(fuera)
                fuera.hide()
                fuera.deleteLater()
            self._info()
            self._poner_modo()
            self.ir(self.pestana)

        # --- barra de arriba
        def _info(self):
            b = self.nu.copia
            self.info.setText(f"{b.device} · iOS {b.ios}" if b else "")

        def _tema(self):
            tema.poner(not tema.oscuro)
            motor._save_settings({"oscuro": tema.oscuro})

        def _menu_idioma(self):
            m = QMenu(self)
            for c, n in IDIOMAS.items():
                a = m.addAction(n, lambda c=c: self.cambiar_idioma(c))
                a.setCheckable(True)
                a.setChecked(c == idioma())
            m.exec(self.idi.mapToGlobal(self.idi.rect().bottomLeft()))
            m.deleteLater()

        def cambiar_idioma(self, c):
            if c == idioma():
                return
            if self.nu.ejecutando:
                self.aviso.decir(T("Espera a que termine la copia para cambiar de idioma."))
                return
            poner_idioma(c)
            motor._save_settings({"idioma": c})
            traducir_qt()
            if self.diag:
                self.diag.close()
            nu = self.nu
            if nu.v_estado == "listo":        # los resúmenes de la lista también llevan texto
                nu.v_estado = "abriendo"
                nu.pedir("chats")
            self.montar()

        def ir(self, k):
            if k == "visor" and self.nu.modo == "android":
                k = "exportar"
            self.pestana = k
            for n, x in self.tabs.items():
                x.setChecked(n == k)
            if k == "visor":
                antes = (self.nu.v_estado, self.nu.v_ruta)
                self.nu.abrir_visor()
                if (self.nu.v_estado, self.nu.v_ruta) != antes:
                    self.visor.estado()
            exportar = self.prog if self.en_progreso else self.andr if self.nu.modo == "android" else self.iph
            self.pila.setCurrentWidget({"visor": self.visor, "ayuda": self.ayuda}.get(k, exportar))

        def _poner_modo(self):
            android = self.nu.modo == "android"
            self.setWindowTitle("SalvaChats · " + ("Android" if android else "iPhone"))
            self.tabs["visor"].setVisible(not android)
            self.info.setVisible(not android)
            self.ayuda.poner_modo(android)

        def modo(self, m):
            if self.nu.ejecutando:
                self.seg.elegir(self.nu.modo, False)
                self.aviso.decir(T("Espera a que termine la copia."))
                return
            self.nu.modo, self.en_progreso = m, False
            self._poner_modo()
            self.ir("ayuda" if self.pestana == "ayuda" else "exportar")
            self._mirar_android()

        # --- exportar
        def empezar(self, chat=None):
            nu = self.nu
            if nu.ejecutando:
                self.aviso.decir(T("Espera a que termine la copia."))
                return
            android = nu.modo == "android"
            self.prog.empezar(android, nu.en_texto, chat["name"] if chat else None)
            self.en_progreso = True
            if android:
                nu.exportar_android(*self.andr.fechas())
            else:
                self.iph.paso(3)
                nu.exportar({chat["pk"]} if chat else None)
            self.ir("exportar")

        def exportar_chat(self, chat):
            if not self.nu.tipos and not self.nu.en_texto:
                self.aviso.decir(T("Marca al menos una cosa que guardar."))
                self.ir("exportar")
            elif self.iph.listo():
                self.empezar(chat)
            else:
                self.ir("exportar")

        def _volver(self):
            self.en_progreso = False
            self.iph.paso(2 if self.nu.copia else 1)
            self.ir("exportar")

        # --- ayuda y diagnóstico
        def abrir_ayuda(self, clave):
            self.ayuda.abrir(clave)
            self.ir("ayuda")

        def accion(self, a):
            if a == "viewer":
                self.ir("visor")
            elif a == "apple":
                self.iph.abrir_apple()
            else:
                self.ir("exportar")
                if a == "refresh" and not self.en_progreso:
                    self.iph.buscar()

        def diagnostico(self):
            from diagnostico import Diagnostico
            if self.diag is None:
                self.diag = Diagnostico(self, self.nu)
                self.diag.destroyed.connect(lambda: setattr(self, "diag", None))
                self.diag.show()
            else:
                self.diag.raise_()
                self.diag.activateWindow()

        # --- mensajes del trabajo en segundo plano
        def recibe(self, tipo, datos):
            if tipo.startswith("v_"):
                self.visor.recibe(tipo, datos)
            elif tipo == "a_moviles":
                self.andr.moviles(datos)
            elif tipo == "a_contado":
                self.andr.contado(datos)
            elif tipo == "cap":
                self.iph.capacidad(datos)
            elif tipo == "apple":
                self.nu.apple = datos
                self.iph.pintar_apple()
            elif tipo == "apple_instalado":
                self.iph.instalado(datos)
            elif tipo == "log":
                self.prog.log(datos)
                if not str(datos).startswith("Traceback"):
                    motor.L("proceso").info(str(datos).strip())
            elif tipo == "etapa":
                self.prog.poner_etapa(datos)
            elif tipo == "prog":
                self.prog.avance(datos)
            elif tipo in ("fin", "fallo"):
                self.nu.ejecutando = False
                (self.prog.fin if tipo == "fin" else self.prog.fallo)(datos)

        # --- sondeos
        def _a_la_vista(self):
            return self.isVisible() and not self.isMinimized() and not self.nu.ejecutando

        def _mirar_iphone(self):
            if self._a_la_vista() and self.pila.currentWidget() is self.iph:
                self.nu.mirar_capacidad()

        def _mirar_android(self):
            if self._a_la_vista() and self.pila.currentWidget() is self.andr and not self.nu.a_carpeta:
                self.nu.buscar_movil()

        def _memoria(self):
            if motor.full_log():
                ram = motor.process_ram_mb()
                c = self.visor.conv
                motor.L("memoria").info(f"RAM {ram or 0:.0f} MB · {len(c.vivos)} burbujas · {len(c.fotos)} fotos · "
                                        f"{len(c.filas)} filas · pestaña {self.pestana}")

        def closeEvent(self, e):
            if self.nu.ejecutando and not preguntar(
                    self, "SalvaChats", T("Todavía se está copiando. ¿Seguro que quieres salir?"), T("Sí"), T("No")):
                e.ignore()
                return
            self.visor.conv.rep.parar()
            self.hide()
            self.nu.cerrar()
            e.accept()

    traductor = QTranslator()

    def traducir_qt():
        """Menús propios de Qt (copiar, pegar...)."""
        app = QApplication.instance()
        app.removeTranslator(traductor)
        QLocale.setDefault(QLocale({"es": "es_ES", "en": "en_GB", "pt": "pt_PT"}[idioma()]))
        if idioma() != "en" and traductor.load("qtbase_" + {"pt": "pt_BR"}.get(idioma(), idioma()),
                                               QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(traductor)

    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SalvaChats.App")
    motor.setup_logging()
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("SalvaChats")
    app.setStyle("Fusion")
    app.setFont(F(14))
    poner_idioma(motor._load_settings().get("idioma") or elegir_por_sistema(QLocale.system().uiLanguages()))
    traducir_qt()
    from PySide6 import __version__ as pv
    motor.app_log(f"=== Inicio · SalvaChats {motor.VERSION} · {'exe' if motor.FROZEN else 'python'} · "
                  f"Python {sys.version.split()[0]} · PySide6 {pv} · {sys.platform} · idioma {idioma()}")
    s = Carga()
    s.show()
    s.paso(.05, T("Iniciando…"))
    try:         # quitar la imagen con la que PyInstaller tapa la descompresión
        import pyi_splash
        pyi_splash.close()
    except Exception:
        pass
    from nucleo import Nucleo
    nu = Nucleo()
    tema.poner(nu.oscuro)
    s.paso(.12, T("Buscando copias de seguridad…"))
    nu.buscar_copias()
    v = Ventana(nu, s.paso)
    s.paso(1, T("Listo"))
    g = app.primaryScreen().availableGeometry()
    v.resize(min(1240, g.width() - 40), min(900, g.height() - 60))
    v.move(g.center() - v.rect().center())
    v.show()
    s.finish(v)
    if motor.full_log():
        from diagnostico import detalles_de_arranque
        detalles_de_arranque(v, nu)
    QTimer.singleShot(300, nu.mirar_apple)
    return app, v, nu


def main():
    ap = argparse.ArgumentParser(description=motor.APP_NAME)
    ap.add_argument("--backup", help="Carpeta de la copia del iPhone (si no, abre la ventana)")
    ap.add_argument("--out", default=motor.default_output_dir())
    ap.add_argument("--password")
    ap.add_argument("--incluir", default="Fotos,Videos", help="Fotos,Videos,Audios,Documentos,Stickers")
    ap.add_argument("--sin-chats", action="store_true")
    ap.add_argument("--plano", action="store_true", help="No ordenar por chat")
    ap.add_argument("--listar", action="store_true", help="Listar copias encontradas")
    a = ap.parse_args()
    if a.listar:
        for b in motor.find_backups():
            print(f"{b.date_str}  {b.device}  iOS {b.ios}  {'cifrada' if b.encrypted else 'sin cifrar'}  {b.path}")
    elif a.backup:
        motor.run_export(a.backup, a.out, a.password, [c.strip() for c in a.incluir.split(",") if c.strip()],
                         by_chat=not a.plano, export_chats=not a.sin_chats)
    else:
        app, _v, _nu = ventana()
        sys.exit(app.exec())


if __name__ == "__main__":
    main()
