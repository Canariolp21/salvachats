# -*- coding: utf-8 -*-
"""Comprueba que todos los textos de la app tienen traducción.   python comprobar_idiomas.py

Avisa de los que faltan, los que sobran y los que no llevan los mismos {datos}.
"""
import ast
import glob
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))


def textos():
    """Textos en español que pasan por T() o N(), en el orden en que aparecen."""
    out = {}
    for ruta in sorted(glob.glob(os.path.join(AQUI, "*.py"))):
        with open(ruta, encoding="utf-8") as fh:
            arbol = ast.parse(fh.read())
        for n in ast.walk(arbol):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("T", "N") and n.args:
                a = n.args[0]
                for x in ((a.body, a.orelse) if isinstance(a, ast.IfExp) else (a,)):
                    if isinstance(x, ast.Constant) and isinstance(x.value, str):
                        out[x.value] = 1
    import textos_ayuda as ay
    for t in ay.HELP_TOPICS_WINDOWS + ay.HELP_TOPICS_LINUX:
        for x in (t[0].split("·")[0], t[2], t[3], *t[4], t[5], *(b[0] for b in t[6])):
            if x:
                out[x] = 1
    for p, r, _g in ay.HELP_FAQ_WINDOWS + ay.HELP_FAQ_LINUX:
        out[p] = out[r] = 1
    for x in ("No envía nada a internet.",
              "No envía nada a internet. Solo se conecta para instalar componentes la primera vez."):
        out[x] = 1
    return list(out)


def main():
    todos, mal = textos(), 0
    for ruta in sorted(glob.glob(os.path.join(AQUI, "idiomas", "*.json"))):
        with open(ruta, encoding="utf-8") as fh:
            d = json.load(fh)
        cod = os.path.basename(ruta)
        for t in todos:
            if t not in d:
                print(f"{cod}: FALTA  {t!r}")
                mal += 1
            elif sorted(re.findall(r"{(\w+)}", t)) != sorted(re.findall(r"{(\w+)}", d[t])):
                print(f"{cod}: DATOS DISTINTOS  {t!r}")
                mal += 1
        for t in d:
            if t not in todos:
                print(f"{cod}: SOBRA  {t!r}")
                mal += 1
        print(f"{cod}: {len(d)} textos")
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())
