# -*- coding: utf-8 -*-
"""Textos de «Qué se puede hacer». Se traducen al mostrarlos, con T().

HELP_TOPICS: (grupo, id, título, introducción, pasos, aviso, botones). «Otros·iPhone» = sección Otros, solo iPhone.
HELP_FAQ: (pregunta, respuesta, grupo)
En Linux cambian algunos temas y respuestas: están al final.
"""
from motor import FROZEN, LINUX

INTERNET = ("No envía nada a internet." if FROZEN else
            "No envía nada a internet. Solo se conecta para instalar componentes la primera vez.")

HELP_TOPICS = [
    ("iPhone", "copia", "Crear la copia del iPhone",
     "La app no lee el iPhone directamente: lee la copia de seguridad que hace Windows. "
     "Hazla una vez, o cada vez que quieras traer lo nuevo.",
     ["Abre «Dispositivos Apple» (o iTunes). Si no lo tienes, la app te ofrece instalarlo al abrirse.",
      "Conecta el iPhone por cable, desbloquéalo y pulsa «Confiar».",
      "En General › Copias de seguridad, elige «Hacer copia de seguridad de todos los datos del iPhone en este "
      "ordenador».",
      "Pulsa «Realizar copia ahora» y espera a que termine. Luego vuelve aquí y pulsa «Buscar copias»."],
     "Si marcas «Cifrar copia local», apunta la contraseña: la app te la pedirá. Sin ella no se puede abrir la copia.",
     [("Abrir Dispositivos Apple", "apple"), ("Buscar copias", "refresh")]),
    ("iPhone", "cifrada", "Copias cifradas y contraseña",
     "Una copia cifrada guarda más datos (contraseñas, salud…) y está protegida con la contraseña que elegiste "
     "en Dispositivos Apple o iTunes.",
     ["En la lista de copias verás la etiqueta «Cifrada».",
      "Escribe la contraseña en «Contraseña de la copia» antes de exportar o de ver las conversaciones.",
      "La contraseña solo se usa en este PC para abrir la copia; no se guarda ni se envía a ningún sitio."],
     "Si no recuerdas la contraseña, no hay forma de abrir esa copia. Puedes quitar el cifrado en el iPhone "
     "(Ajustes › General › Transferir o restablecer › Restablecer ajustes) y hacer una copia nueva.",
     []),
    ("iPhone", "exportar", "Exportar fotos, vídeos y chats",
     "Saca de la copia lo que elijas y lo guarda en carpetas normales en tu Escritorio.",
     ["Elige la copia en la lista (la más reciente sale arriba).",
      "Marca lo que quieres guardar: fotos, vídeos, audios, documentos o stickers.",
      "«Una carpeta por chat» separa todo por conversación (Mamá, Familia…).",
      "«Guardar las conversaciones en texto» crea un chat.txt en cada carpeta.",
      "Pulsa «Exportar datos seleccionados». Cada archivo lleva la fecha del mensaje en el nombre."],
     "Solo está lo que el iPhone tenía descargado. Las fotos antiguas que en WhatsApp salen borrosas no están "
     "en la copia.",
     [("Ir a Exportar", "export")]),
    ("iPhone", "visor", "Ver conversaciones y audios",
     "En la pestaña «Ver conversaciones» puedes leer tus chats como en WhatsApp, sin tocar el iPhone.",
     ["A la izquierda tienes todos los chats. Escribe en el buscador para encontrar un chat o un mensaje.",
      "Haz clic en una foto para verla en grande. Los vídeos se ven dentro del chat.",
      "Los audios suenan dentro de la app: pulsa la onda para saltar y «1×» para cambiar la velocidad.",
      "«Solo multimedia» deja solo fotos, vídeos, audios y documentos.",
      "«Exportar este chat» guarda solo esa conversación.",
      "Al subir por la conversación se cargan solos los mensajes anteriores.",
      "Con el botón derecho puedes abrir un archivo con Windows o copiar el texto de un mensaje."],
     None,
     [("Ver conversaciones", "viewer")]),
    ("Android", "usb", "Conectar el móvil Android",
     "En Android no hace falta copia de seguridad: la app copia directamente la carpeta de WhatsApp del móvil.",
     ["Conecta el móvil con el cable USB y desbloquéalo.",
      "Baja la barra de notificaciones, toca la notificación del USB y elige «Transferencia de archivos».",
      "La app lo detecta sola y cuenta cuántas fotos, vídeos y audios hay.",
      "Si tu móvil aparece como una unidad (E:, F:…), usa «Elegir carpeta…»."],
     "En Android no se puede separar por chat ni ver las conversaciones: WhatsApp no guarda de qué chat es "
     "cada archivo y los mensajes están cifrados en el móvil.",
     [("Ir a Exportar", "a_export")]),
    ("Android", "orden", "Cómo se ordenan los archivos",
     "Todo se guarda en la carpeta que elijas, ordenado por tipo, año y mes, con el nombre original de WhatsApp.",
     ["Fotos\\2026\\12 - Diciembre\\IMG-20261215-WA0003.jpg",
      "Lo que enviaste tú va en una subcarpeta «Enviados» (si marcas «Incluir lo que yo envié»).",
      "Con «Desde / hasta» copias solo un rango de fechas (escríbelas como 15/12/2026).",
      "Con «No repetir lo ya copiado» la siguiente vez solo se copia lo nuevo."],
     None, []),
    ("Otros·iPhone", "privacidad", "Privacidad y seguridad",
     "Todo pasa dentro de tu PC.",
     ["La app solo lee: no cambia nada en el iPhone ni en la copia de seguridad.",
      INTERNET,
      "El número de serie del iPhone está oculto hasta que pulsas «Mostrar»."],
     None, []),
    ("Otros·Android", "a_privacidad", "Privacidad y seguridad",
     "Todo pasa dentro de tu PC.",
     ["La app solo copia archivos del móvil al PC: no borra ni cambia nada en el móvil.",
      INTERNET,
      "Lo que ya copiaste se apunta en un archivo oculto de la carpeta de destino, para no repetirlo."],
     None, []),
    ("Otros·iPhone", "aspecto", "Idioma y modo oscuro", "Pon la app a tu gusto.",
     ["Arriba a la derecha puedes elegir español, inglés o portugués.",
      "El botón de la luna cambia entre modo claro y oscuro.",
      "La app recuerda las dos cosas para la próxima vez. Las carpetas que se guardan se llaman igual en los tres "
      "idiomas."],
     None, []),
    ("Otros·Android", "a_aspecto", "Idioma y modo oscuro", "Pon la app a tu gusto.",
     ["Arriba a la derecha puedes elegir español, inglés o portugués.",
      "El botón de la luna cambia entre modo claro y oscuro.",
      "La app recuerda las dos cosas para la próxima vez. Las carpetas que se guardan se llaman igual en los tres "
      "idiomas."],
     None, []),
]

HELP_FAQ = [
    ("No aparece mi copia del iPhone",
     "Comprueba que la copia terminó en Dispositivos Apple. Si la guardaste en otra carpeta, usa «Elegir carpeta…» "
     "y elige la carpeta que contiene Manifest.db.", "iPhone"),
    ("«Contraseña incorrecta»",
     "Es la contraseña de la copia (la que pusiste al marcar «Cifrar copia local»), no la del iPhone ni la de "
     "tu Apple ID.", "iPhone"),
    ("Faltan fotos o vídeos antiguos",
     "WhatsApp solo guarda en el iPhone lo que se ha descargado. Lo que en el chat sale borroso no está en la copia.", "iPhone"),
    ("Un audio o un vídeo no se reproduce",
     "Haz clic encima con el botón derecho y elige «Abrir con Windows».", "iPhone"),
    ("No detecta mi Android",
     "Desbloquéalo y elige «Transferencia de archivos» (no «Solo carga»). Prueba otro cable o puerto USB y pulsa "
     "«Buscar de nuevo».", "Android"),
    ("La capacidad del iPhone no aparece",
     "Solo se muestra con el iPhone conectado por cable, desbloqueado y con «Confiar» aceptado.", "iPhone"),
]

# --- Linux: lo que cambia. Mismo id o misma pregunta que arriba.
TEMAS_LINUX = [
    ("iPhone", "copia", "Crear la copia del iPhone",
     "La app no lee el iPhone directamente: lee una copia de seguridad. En Linux la hace la propia app, sin programas "
     "de Apple. Hazla una vez, o cada vez que quieras traer lo nuevo.",
     ["Conecta el iPhone por cable y desbloquéalo.",
      "Pulsa «Hacer copia del iPhone», elige dónde guardarla y pulsa «Empezar».",
      "En el iPhone pulsa «Confiar» y escribe el código cuando lo pida.",
      "Espera sin desconectar el cable. Al terminar, la copia sale elegida en la lista."],
     "Si el iPhone ya cifraba sus copias con Dispositivos Apple, Finder o iTunes, esta también sale cifrada, con la misma "
     "contraseña.",
     [("Hacer copia del iPhone", "apple"), ("Buscar copias", "refresh")]),
    ("iPhone", "cifrada", "Copias cifradas y contraseña",
     "Una copia cifrada guarda más datos (contraseñas, salud…) y está protegida con la contraseña que elegiste "
     "al activar el cifrado.",
     HELP_TOPICS[1][4], HELP_TOPICS[1][5], []),
    ("iPhone", "visor", HELP_TOPICS[3][2], HELP_TOPICS[3][3],
     HELP_TOPICS[3][4][:-1] +
     ["Con el botón derecho puedes abrir un archivo con otro programa o copiar el texto de un mensaje."],
     None, HELP_TOPICS[3][6]),
    ("Android", "usb", HELP_TOPICS[4][2], HELP_TOPICS[4][3],
     HELP_TOPICS[4][4][:-1] +
     ["Si no lo detecta, copia la carpeta de WhatsApp del móvil al PC con el gestor de archivos y usa «Elegir carpeta…»."],
     HELP_TOPICS[4][5], HELP_TOPICS[4][6]),
    ("Android", "orden", HELP_TOPICS[5][2], HELP_TOPICS[5][3],
     ["Fotos/2026/12 - Diciembre/IMG-20261215-WA0003.jpg"] + HELP_TOPICS[5][4][1:], None, []),
]
FAQ_LINUX = {
    "No aparece mi copia del iPhone":
        "Pulsa «Hacer copia del iPhone» para crearla. Si ya la tienes en otra carpeta, usa «Elegir carpeta…» y elige la "
        "carpeta que contiene Manifest.db.",
    "«Contraseña incorrecta»":
        "Es la contraseña que pusiste al activar el cifrado de las copias, no la del iPhone ni la de tu Apple ID.",
    "Un audio o un vídeo no se reproduce":
        "Haz clic encima con el botón derecho y elige «Abrir con otro programa».",
}
HELP_TOPICS_LINUX = [next((x for x in TEMAS_LINUX if x[1] == t[1]), t) for t in HELP_TOPICS]
HELP_FAQ_LINUX = [(p, FAQ_LINUX.get(p, r), g) for p, r, g in HELP_FAQ]
HELP_TOPICS_WINDOWS, HELP_FAQ_WINDOWS = HELP_TOPICS, HELP_FAQ
if LINUX:
    HELP_TOPICS, HELP_FAQ = HELP_TOPICS_LINUX, HELP_FAQ_LINUX
