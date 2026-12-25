#!/bin/bash
# Abre SalvaChats desde el código en Linux:   bash Iniciar.sh
cd "$(dirname "$(readlink -f "$0")")" || exit 1

fallo() {
  echo
  echo "Something went wrong. See the text above."
  echo "No se ha podido preparar. El motivo está en el texto de arriba."
  exit 1
}

if ! command -v python3 >/dev/null; then
  echo "Python 3 was not found. Install it and open this again."
  echo "No se ha encontrado Python 3. Instálalo y vuelve a abrir esto."
  exit 1
fi
if [ ! -x .venv/bin/python ] || ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  echo "Preparing SalvaChats. First time only..."
  echo "Preparando SalvaChats. Solo la primera vez..."
  if ! python3 -m venv .venv; then
    rm -rf .venv
    echo "On Debian, Ubuntu or Mint / En Debian, Ubuntu o Mint:  sudo apt install python3-venv"
    fallo
  fi
fi
if ! .venv/bin/python -c "import PySide6.QtWidgets, PySide6.QtSvg, PySide6.QtMultimedia, iphone_backup_decrypt" 2>/dev/null; then
  echo "Downloading the components. First time only, it may take a few minutes..."
  echo "Descargando los componentes. Solo la primera vez, puede tardar unos minutos..."
  .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt || fallo
fi
if [ "${XDG_SESSION_TYPE:-}" != wayland ] && ! ldconfig -p 2>/dev/null | grep -q libxcb-cursor.so.0; then
  echo "If the window does not open / Si la ventana no se abre:  sudo apt install libxcb-cursor0"
fi
exec .venv/bin/python salvachats.py "$@"
