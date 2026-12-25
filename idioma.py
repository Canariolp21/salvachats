# -*- coding: utf-8 -*-
"""Idiomas de la app.

Los textos se escriben en español dentro del código: T("Buscar copias"). Las traducciones están en
idiomas/<código>.json, como {"texto en español": "traducción"}. Si falta alguna, sale en español.
Para añadir un idioma: crear su .json y apuntarlo en IDIOMAS.
Los nombres de las carpetas exportadas (Fotos, Videos, Enviados...) son iguales en todos los idiomas.
"""
import json
import os
import sys

IDIOMAS = {"es": "Español", "en": "English", "pt": "Português"}
_estado = {"codigo": "es", "textos": {}}


def _carpeta():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "idiomas")


def poner_idioma(codigo):
    if codigo not in IDIOMAS:
        codigo = "es"
    textos = {}
    if codigo != "es":
        try:
            with open(os.path.join(_carpeta(), codigo + ".json"), encoding="utf-8") as fh:
                textos = json.load(fh)
        except (OSError, ValueError):
            textos = {}
    _estado["codigo"], _estado["textos"] = codigo, textos


def idioma():
    return _estado["codigo"]


def elegir_por_sistema(etiquetas):
    """Idioma de la app según los de Windows ('es-ES', 'pt-BR'...)."""
    for e in etiquetas:
        c = e.replace("_", "-").split("-")[0].lower()
        if c in IDIOMAS:
            return c
        if c in ("ca", "gl", "eu"):
            return "es"
    return "en"


def T(texto, **datos):
    t = _estado["textos"].get(texto, texto)
    return t.format(**datos) if datos else t


def N(texto):
    """Marca un texto para traducir que se mostrará más tarde con T()."""
    return texto


def miles(n):
    s = f"{n:,}"
    return s if _estado["codigo"] == "en" else s.replace(",", ".")


def decimal(texto):
    """'1.5 MB' con la coma decimal del idioma."""
    return texto if _estado["codigo"] == "en" else texto.replace(".", ",")


def lista(cosas):
    """fotos, vídeos y audios"""
    cosas = list(cosas)
    if len(cosas) < 2:
        return "".join(cosas)
    return T("{varios} y {ultimo}", varios=", ".join(cosas[:-1]), ultimo=cosas[-1])


MESES = (N("enero"), N("febrero"), N("marzo"), N("abril"), N("mayo"), N("junio"), N("julio"), N("agosto"),
         N("septiembre"), N("octubre"), N("noviembre"), N("diciembre"))


def fecha_larga(d):
    return T("{dia} de {mes} de {anyo}", dia=d.day, mes=T(MESES[d.month - 1]), anyo=d.year)
