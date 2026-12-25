#!/bin/bash
# Compila libimobiledevice, que hace la copia del iPhone, para meterla en el AppImage.
#   bash compilar_libimobiledevice.sh CARPETA_DESTINO
# Lo llama Crear_AppImage.sh. Hace falta: build-essential pkg-config curl patchelf libssl-dev libcurl4-openssl-dev
set -euo pipefail
DESTINO=$(realpath -m "${1:?Falta la carpeta de destino}")
OBRA=$(mktemp -d)
trap 'rm -rf "$OBRA"' EXIT
PREFIJO="$OBRA/inst"
export PKG_CONFIG_PATH="$PREFIJO/lib/pkgconfig" LD_LIBRARY_PATH="$PREFIJO/lib"

compilar() {   # nombre versión sha256 opciones...
  local n="$1-$2"
  echo "== $n"
  curl -fsSL -o "$OBRA/$n.tar.bz2" "https://github.com/libimobiledevice/$1/releases/download/$2/$n.tar.bz2"
  echo "$3  $OBRA/$n.tar.bz2" | sha256sum -c --quiet
  tar -xjf "$OBRA/$n.tar.bz2" -C "$OBRA"
  (cd "$OBRA/$n" && ./configure --prefix="$PREFIJO" --disable-static "${@:4}" && make -j"$(nproc)" && make install) \
    >"$OBRA/$n.log" 2>&1 || { tail -40 "$OBRA/$n.log"; exit 1; }
}

compilar libplist 2.7.0 7ac42301e896b1ebe3c654634780c82baa7cb70df8554e683ff89f7c2643eb8b --without-cython
compilar libimobiledevice-glue 1.3.2 6489a3411b874ecd81c87815d863603f518b264a976319725e0ed59935546774
compilar libusbmuxd 2.1.1 5546f1aba1c3d1812c2b47d976312d00547d1044b84b6a461323c621f396efce
compilar libtatsu 1.0.5 536fa228b14f156258e801a7f4d25a3a9dd91bb936bf6344e23171403c57e440
compilar libimobiledevice 1.4.0 23cc0077e221c7d991bd0eb02150a0d49199bcca1ddf059edccee9ffd914939d --without-cython

# Solo los cuatro programas que se usan y las bibliotecas que necesitan
mkdir -p "$DESTINO/bin" "$DESTINO/lib"
for p in idevice_id idevicepair ideviceinfo idevicebackup2; do
  cp "$PREFIJO/bin/$p" "$DESTINO/bin/"
  ldd "$PREFIJO/bin/$p" | awk '/libplist|libusbmuxd|libimobiledevice|libtatsu|libssl|libcrypto/ {print $3}' |
    xargs -I{} cp -Lu {} "$DESTINO/lib/"
done
strip "$DESTINO"/bin/* "$DESTINO"/lib/*
for f in "$DESTINO"/bin/*; do patchelf --set-rpath '$ORIGIN/../lib' "$f"; done
for f in "$DESTINO"/lib/*; do patchelf --set-rpath '$ORIGIN' "$f"; done
if LD_LIBRARY_PATH='' ldd "$DESTINO"/bin/* | grep "not found"; then
  echo "Falta alguna biblioteca"
  exit 1
fi
echo "Hecho: $DESTINO"
