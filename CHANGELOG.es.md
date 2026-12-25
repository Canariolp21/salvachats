[English](CHANGELOG.md) · **Español** · [Português](CHANGELOG.pt.md)

# Cambios

Aquí se anota lo que cambia en cada versión de SalvaChats. La más nueva va arriba.

## [2.1.0] - 2026-12-25

SalvaChats también funciona en Linux.

### Añadido

- **Versión para Linux**, en formato AppImage: un solo archivo que no hay que instalar. También hay un `.tar.gz` con el mismo programa en una carpeta normal. Tiene las mismas pantallas, opciones e idiomas que la de Windows.
- **Copia del iPhone desde la propia app (Linux):** en Linux no existe Dispositivos Apple, así que la copia la hace SalvaChats. Conecta el iPhone, pulsa «Hacer copia del iPhone» y sigue las indicaciones de la pantalla. Las siguientes copias solo añaden lo nuevo.
- **Android por cable en Linux:** la app abre el móvil sola, con las mismas opciones que en Windows.
- Si en Linux falta algún componente del sistema, la app dice cuál y da la orden para instalarlo.
- La versión de la app se ve abajo a la izquierda, en la pantalla de exportar y en la ayuda, en Windows y en Linux.
- `Iniciar.sh` abre la app desde el código en Linux y `Crear_AppImage.sh` crea el AppImage y el `.tar.gz`.
- Capítulo nuevo sobre Linux en el manual en PDF, en los tres idiomas.

### Cambiado

- El nombre del iPhone y la versión de iOS ya no salen en la barra de arriba: ya se ven en la tarjeta de la copia.
- Al abrir un archivo recibido, la app también pregunta antes si es un programa o un script de Linux.

### Sin cambios

- La versión de Windows funciona igual que la 2.0.0.
- Las carpetas y los archivos exportados se llaman igual en Windows y en Linux.

## [2.0.0] - 2026-12-24

Interfaz nueva, hecha desde cero con PySide6 (Qt).

### Añadido

- **Tres idiomas:** español, inglés y portugués. La primera vez se elige según el idioma de Windows y se puede cambiar arriba a la derecha, sin reiniciar.
- **Modo oscuro**, con un botón para cambiar. La barra de título de Windows cambia con él y la app recuerda la elección.
- **Vídeos dentro del chat:** se ven en la propia conversación, sin abrir otro programa.
- **Fotos en grande** al pulsarlas.
- **Notas de voz** con el dibujo real del sonido y velocidad 1×, 1,5× y 2×.
- **Animación al abrir las conversaciones:** el logo se mueve mientras se lee la copia.
- **Botón derecho en los mensajes:** copiar el texto o abrir el archivo con Windows. También se puede seleccionar una parte del texto con el ratón.
- **Ver la contraseña** de una copia cifrada mientras se escribe.
- Tema de ayuda nuevo sobre el idioma y el modo oscuro.

### Cambiado

- Diseño nuevo en todas las pantallas: exportar, ver conversaciones, progreso, ayuda y diagnóstico.
- El buscador muestra los resultados mientras se escribe, sin pulsar Intro, y al elegir uno la conversación se abre en ese mensaje.
- Los mensajes anteriores se cargan solos al subir por la conversación.
- La ventana de diagnóstico (Ctrl+Mayús+W) y el visor del registro ahora son una sola ventana.
- Las conversaciones largas se cargan por partes. Solo se mantiene en memoria lo que está cerca de lo que se ve, también las fotos y los vídeos.
- El código está repartido en varios archivos. El programa se abre con `salvachats.py` en lugar de `whatsapp_iphone.py`.
- `Iniciar.bat` instala los componentes en una carpeta propia (`.venv`), sin tocar el resto de Python. `Crear_EXE.bat` usa esa misma carpeta.
- README, manual en PDF, novedades y avisos de licencias en inglés, español y portugués, con capturas en cada idioma.

### Eliminado

- Ya no hacen falta Tkinter, Pillow, imageio-ffmpeg ni el programa FFmpeg con licencia GPL. Qt reproduce los audios y los vídeos.

### Sin cambios

- Las carpetas y los nombres de los archivos exportados son los mismos que en la 1.0.0, en los tres idiomas.
- Las opciones por consola son las mismas.

## [1.0.0] - 2026-12-22

Primera versión publicada.

- iPhone: guarda fotos, vídeos, audios, documentos, stickers y conversaciones en texto desde una copia de seguridad local, cifrada o no, ordenados por chat y fecha.
- iPhone: visor de conversaciones con buscador, miniaturas y notas de voz, y opción de exportar un solo chat.
- Android: copia la multimedia de WhatsApp por cable USB, ordenada por tipo, año y mes, con rango de fechas y sin repetir lo ya copiado.
- Ayuda integrada (F1).
