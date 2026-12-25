<p align="center">
  <a href="README.md">English</a> &nbsp;·&nbsp; <a href="README.es.md">Español</a> &nbsp;·&nbsp; <b>Português</b>
</p>

<p align="center">
  <img src="docs/img/pt/banner.png" alt="SalvaChats: cópia do WhatsApp do iPhone e do Android para o seu PC" width="100%">
</p>

<p align="center">
  <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0B5F73?logo=windows&logoColor=white">
  <img alt="Linux" src="https://img.shields.io/badge/Linux-AppImage%20%7C%20tar.gz-0B5F73?logo=linux&logoColor=white">
  <img alt="Python 3" src="https://img.shields.io/badge/Python-3-14A3A8?logo=python&logoColor=white">
  <img alt="Português, inglês e espanhol" src="https://img.shields.io/badge/idiomas-PT%20%7C%20EN%20%7C%20ES-2B62A8">
  <img alt="Licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-17714B">
  <img alt="100 % local" src="https://img.shields.io/badge/dados-100%25%20local-555">
</p>

<p align="center">
  <b>Guarde as fotos, vídeos, áudios, documentos e conversas do WhatsApp em pastas normais do seu PC.</b><br>
  Sem enviar nada para a Internet, sem alterar nada no telemóvel e sem pagar nada.
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇️ Descarregar o SalvaChats para Windows ou Linux</b></a>
  &nbsp;·&nbsp; <a href="#como-se-usa">Como se usa</a>
  &nbsp;·&nbsp; <a href="Manual_SalvaChats_PT.pdf">Manual em PDF</a>
  &nbsp;·&nbsp; <a href="CHANGELOG.pt.md">Novidades</a>
  &nbsp;·&nbsp; <a href="#perguntas-frequentes">Perguntas frequentes</a>
</p>

> [!NOTE]
> O SalvaChats é um projeto independente. **Não é afiliado, patrocinado nem aprovado pela WhatsApp LLC, pela Meta Platforms nem pela Apple Inc.** «WhatsApp», «iPhone» e «iOS» são marcas dos respetivos donos e aqui só são usadas para explicar com que funciona a app.

---

## Índice

- [O que é o SalvaChats?](#o-que-é-o-salvachats)
- [Capturas de ecrã](#capturas-de-ecrã)
- [O que pode fazer](#o-que-pode-fazer)
- [Como se usa](#como-se-usa)
- [O que é guardado e onde](#o-que-é-guardado-e-onde)
- [Privacidade](#privacidade)
- [Limitações](#limitações)
- [Perguntas frequentes](#perguntas-frequentes)
- [Para programadores](#para-programadores)
- [Créditos e componentes de terceiros](#créditos-e-componentes-de-terceiros)
- [Licença](#licença)

## O que é o SalvaChats?

O WhatsApp não tem um botão para passar todas as suas fotos e conversas para o computador. O SalvaChats faz isso por si:

- **iPhone:** lê a cópia de segurança que faz no seu PC com os *Dispositivos Apple* (ou o iTunes; no Linux é a própria app que a faz) e extrai tudo o que é do WhatsApp, **organizado por conversa** e com a **data real** de cada mensagem no nome do ficheiro.
- **Android:** liga o telemóvel por cabo e copia a pasta do WhatsApp para o seu PC, organizada por tipo, ano e mês.

Também pode **ler as conversas do iPhone** dentro da app, como no telemóvel, com fotos, vídeos e mensagens de voz que se reproduzem sem sair da janela.

## Capturas de ecrã

<p align="center">
  <img src="docs/img/pt/01_principal.png" alt="Ecrã principal: escolher a cópia do iPhone e o que guardar" width="85%">
  <br><sub>Ecrã principal: escolhe a cópia, marca o que quer guardar e clica num botão.</sub>
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/img/pt/03_ver_conversaciones.png" alt="Visualizador de conversas"><br><sub><b>Ver conversas:</b> pesquisa, fotos, e vídeos e áudios que se reproduzem dentro da conversa.</sub></td>
    <td width="50%"><img src="docs/img/pt/02_varias_copias.png" alt="Várias cópias de iPhones diferentes"><br><sub><b>Várias cópias:</b> deteta todas as cópias do PC e indica o modelo, a versão do iOS e a data.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/pt/04_android.png" alt="Modo Android"><br><sub><b>Android:</b> por cabo USB, com intervalo de datas e sem repetir o que já foi copiado.</sub></td>
    <td><img src="docs/img/pt/05_terminado.png" alt="Cópia terminada"><br><sub><b>Pronto!</b> Diz-lhe quanto guardou e abre a pasta.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/pt/06_ayuda.png" alt="Ajuda integrada"><br><sub><b>Ajuda integrada</b> (tecla F1) com os problemas mais frequentes.</sub></td>
    <td><img src="docs/img/pt/07_modelos.png" alt="Ficha do iPhone"><br><sub><b>Ficha do iPhone:</b> modelo, iOS, capacidade e n.º de série (oculto até clicar em «Mostrar»).</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/pt/08_modo_oscuro.png" alt="Modo escuro"><br><sub><b>Modo escuro</b>, com um clique.</sub></td>
    <td><img src="docs/img/pt/09_otro_idioma.png" alt="A app em inglês"><br><sub><b>Três idiomas:</b> português, inglês e espanhol.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/pt/10_linux_copia.png" alt="Linux"><br><sub><b>Linux:</b> a cópia do iPhone é feita a partir da própria app.</sub></td>
    <td><img src="docs/img/pt/11_linux.png" alt="A mesma app no Linux"><br><sub><b>A mesma app no Linux:</b> os mesmos ecrãs e opções do Windows.</sub></td>
  </tr>
</table>

## O que pode fazer

| | iPhone | Android |
|---|:---:|:---:|
| Fotos, vídeos, áudios, documentos e stickers | ✅ | ✅ |
| Uma pasta por conversa | ✅ | — |
| Data da mensagem no nome do ficheiro | ✅ | ✅ (o nome original do WhatsApp) |
| Conversas em texto (`chat.txt`) | ✅ | — |
| Ver as conversas dentro da app, com vídeos e áudios | ✅ | — |
| Exportar uma só conversa | ✅ | — |
| Cópias cifradas (com a sua palavra-passe) | ✅ | não é preciso |
| WhatsApp Business | ✅ | ✅ |
| Intervalo de datas e «Não repetir o que já foi copiado» | — | ✅ |
| Separar o que enviou | — | ✅ |

E também:

- Está em **português, inglês e espanhol**, com **modo claro e escuro**.
- Pesquisa nas suas mensagens e abre a conversa na que escolher.
- Mantém-se leve com conversas muito longas: só carrega o que está a ver.
- Funciona no **Windows e no Linux**.
- No Windows, deteta se faltam os *Dispositivos Apple* e propõe instalá-los a partir da Microsoft Store. No Linux, é a app que faz a cópia do iPhone.
- Mostra a capacidade do iPhone se estiver ligado por cabo.
- Guarda no seu Ambiente de Trabalho real, mesmo que o tenha noutra unidade.
- **Só lê.** Não altera nada no telemóvel nem na cópia de segurança.

## Como se usa

> 📘 Também há um [**manual do utilizador (PDF)**](Manual_SalvaChats_PT.pdf) completo, com capturas de ecrã. Também está em [inglês](Manual_SalvaChats_EN.pdf) e em [espanhol](Manual_SalvaChats.pdf).

### Opção A: o programa já feito (recomendado)

**Windows**

1. Descarregue o `SalvaChats.exe` em [Releases](../../releases/latest).
2. Faça duplo clique. Não é preciso instalar mais nada.

> O Windows pode avisar «O Windows protegeu o seu PC» porque o programa não está assinado. Clique em **Mais informações → Executar mesmo assim**.

**Linux**

1. Descarregue o `SalvaChats-x86_64.AppImage` em [Releases](../../releases/latest).
2. Dê-lhe permissão para ser executado: clique direito → **Propriedades** → permitir a execução como programa. Ou num terminal: `chmod +x SalvaChats-x86_64.AppImage`
3. Faça duplo clique. Não é preciso instalá-lo.

Se preferir uma pasta normal em vez do AppImage, descarregue o `SalvaChats-2.1.0-linux-x86_64.tar.gz`. Descomprima-o e abra o `SalvaChats` dentro da pasta (ou escreva `./SalvaChats` num terminal). É o mesmo programa.

> Precisa de um PC de 64 bits (x86_64) com o Ubuntu 22.04, o Linux Mint 21 ou uma distribuição dessa altura ou posterior (glibc 2.35 ou mais recente). Se faltar algum componente para ligar o telemóvel, a app dá-lhe o comando para o instalar.

A app abre no idioma do seu sistema. Pode mudá-lo no canto superior direito.

### Opção B: a partir do código (com Python)

1. Descarregue o projeto (botão verde **Code → Download ZIP**) e descomprima-o.
2. **No Windows**, faça duplo clique em **`Iniciar.bat`**. Da primeira vez descarrega os componentes (cerca de 140 MB). Se não tiver o Python, instala-o e é preciso voltar a abrir o ficheiro.
   **No Linux**, abra um terminal na pasta e escreva `bash Iniciar.sh`.

### iPhone no Windows, passo a passo

1. Instale os **Dispositivos Apple** a partir da Microsoft Store (ou o iTunes).
2. Ligue o iPhone por cabo, desbloqueie-o e toque em **Confiar**.
3. Em *Geral → Cópias de segurança*, escolha a opção para guardar neste computador a cópia de todos os dados do iPhone e inicie a cópia.
   Se ativar a cifragem da cópia local, anote a palavra-passe: o SalvaChats vai pedi-la.
4. Abra o SalvaChats, escolha a cópia (a mais recente aparece em cima), marque o que guardar e clique em **Exportar dados selecionados**.

### iPhone no Linux, passo a passo

1. Ligue o iPhone por cabo e desbloqueie-o.
2. No SalvaChats, clique em **Fazer cópia do iPhone**, escolha onde a guardar e clique em **Começar**.
3. No iPhone, toque em **Confiar** e introduza o código quando for pedido.
4. Espere sem desligar o cabo. A primeira cópia pode demorar uma hora ou mais; as seguintes só acrescentam o que é novo.
5. Marque o que guardar e clique em **Exportar dados selecionados**.

> É copiado o iPhone inteiro, não só o WhatsApp: é preciso ter espaço no disco. Se o iPhone já cifrava as cópias, esta também ficará cifrada, com a mesma palavra-passe.

### Android, passo a passo

1. No canto superior direito, escolha **Android**.
2. Ligue o telemóvel por USB, desbloqueie-o e, na notificação de USB, escolha **Transferência de ficheiros**.
3. Marque o que guardar (e, se quiser, um intervalo de datas) e clique em **Exportar dados selecionados**.

## O que é guardado e onde

As pastas de tipo e de mês têm sempre o nome em espanhol, seja qual for o idioma da app. Assim, mudar de idioma nunca divide os seus ficheiros por pastas diferentes. `Enviados` é o que enviou.

**iPhone** (no Ambiente de Trabalho, pasta `WhatsApp_iPhone`):

```
WhatsApp_iPhone\
├── Mãe\
│   ├── Fotos\     2026-12-19_085500_xxxx.jpg
│   ├── Videos\
│   ├── Audios\
│   └── chat.txt   (a conversa em texto)
├── Família\ ...
└── _base_de_datos\ChatStorage.sqlite   (cópia completa das conversas)
```

**Android** (pasta `WhatsApp_Android`):

```
WhatsApp_Android\
├── Fotos\2026\12 - Diciembre\IMG-20261215-WA0003.jpg
│                         └── Enviados\...   (se marcar «Incluir o que eu enviei»)
├── Vídeos\ ...  Audios\ ...  Documentos\ ...  Stickers\ ...
```

## Privacidade

- Tudo acontece **no seu PC**. O SalvaChats não tem servidores, não envia dados para lado nenhum e não precisa de conta.
- A palavra-passe de uma cópia cifrada só é usada para a abrir nesse momento; não é guardada.
- O número de série do iPhone fica oculto até clicar em «Mostrar».

## Limitações

- Só aparece o que o telemóvel tem **descarregado**. Se no WhatsApp uma foto antiga aparece desfocada (por descarregar), não estará na cópia.
- No **Android** não é possível separar por conversa nem ler as conversas: o WhatsApp não guarda a que conversa pertence cada ficheiro e as mensagens estão cifradas no telemóvel.
- Funciona no **Windows 10 e 11** e no **Linux** de 64 bits (Ubuntu 22.04 ou posterior e equivalentes). Não há versão para Mac.
- No Linux, o telemóvel Android é lido através do GVfs, que o GNOME, o Cinnamon, o MATE e o Xfce já incluem. No KDE pode ser preciso instalá-lo, ou copiar a pasta com o gestor de ficheiros e usar «Escolher pasta…».
- As cópias do iCloud não servem: é preciso uma cópia **local** no PC.

## Perguntas frequentes

<details>
<summary><b>A minha cópia do iPhone não aparece</b></summary>

No Windows, confirme nos Dispositivos Apple que a cópia terminou. No Linux, clique em «Fazer cópia do iPhone». Se a guardou noutra pasta, use «Escolher pasta…» e escolha a pasta que contém o `Manifest.db`.
</details>

<details>
<summary><b>Diz «Palavra-passe incorreta»</b></summary>

É a palavra-passe que definiu ao ativar a cifragem da cópia local nos Dispositivos Apple ou no iTunes, não a do iPhone nem a do seu Apple ID.
</details>

<details>
<summary><b>Não deteta o meu Android</b></summary>

Desbloqueie o telemóvel, abra a barra de notificações e escolha «Transferência de ficheiros» nas opções de USB. Se o telemóvel aparecer como uma unidade (E:, F:…), use «Escolher pasta…».
</details>

<details>
<summary><b>No Linux, o AppImage não abre</b></summary>

Confirme que tem permissão para ser executado (`chmod +x`). Se mesmo assim não abrir, execute-o num terminal para ver o motivo. Se a mensagem falar de FUSE, abra-o com `./SalvaChats-x86_64.AppImage --appimage-extract-and-run`, ou descarregue a versão `.tar.gz`, que não precisa do FUSE.
</details>

<details>
<summary><b>É seguro? Pode apagar alguma coisa?</b></summary>

Não apaga nada. O SalvaChats só lê a cópia de segurança e a pasta do telemóvel; nunca escreve nelas. O código está aqui para que qualquer pessoa o possa rever.
</details>

## Para programadores

Feito em **Python 3 + PySide6 (Qt)**. Abre-se com [`salvachats.py`](salvachats.py). O código e os comentários estão em espanhol.

```bat
:: Instalar as dependências (é o que faz o Iniciar.bat)
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

:: Abrir a janela
.venv\Scripts\python salvachats.py

:: Linha de comandos
.venv\Scripts\python salvachats.py --listar
.venv\Scripts\python salvachats.py --backup "PASTA_DA_COPIA" --out "PASTA_DE_DESTINO" [--password PALAVRA_PASSE] [--incluir Fotos,Videos,Audios,Documentos,Stickers] [--sin-chats] [--plano]
```

No Linux é igual com `python3 -m venv .venv` e `.venv/bin/python`, ou diretamente `bash Iniciar.sh`, que também aceita as opções da linha de comandos. Para a cópia do iPhone são precisos os pacotes `usbmuxd` e `libimobiledevice-utils` (o AppImage e o `.tar.gz` só precisam do `usbmuxd`).

**Criar o `.exe`:** duplo clique em [`Crear_EXE.bat`](Crear_EXE.bat), depois de abrir o `Iniciar.bat` uma vez. Usa o PyInstaller e deixa o programa em `dist\SalvaChats.exe`.

**Criar os ficheiros de Linux:** `bash Crear_AppImage.sh` no Ubuntu 22.04. Os pacotes necessários estão no início do ficheiro. Compila a libimobiledevice e deixa o AppImage e o `.tar.gz` em `dist/`.

**O Windows e o Linux partilham o mesmo código.** O que muda no Linux está em `linux.py` e `copia.py`, e ativa-se sozinho conforme o sistema.

**Traduzir:** os textos em espanhol são a chave em `idiomas/en.json` e `idiomas/pt.json`. Depois de alterar um texto, execute `comprobar_idiomas.py`.

**Estrutura:**

```
salvachats.py          arranque, janela principal e linha de comandos
motor.py               leitura das cópias, exportação e Android (sem interface)
nucleo.py              estado da app e tarefas em segundo plano
base.py                tema claro e escuro, ícones e peças comuns
pantallas.py           exportar, progresso e ajuda
visor.py               ver conversas
linux.py               Linux: cópia do iPhone, Android por cabo e componentes
copia.py               Linux: janela «Fazer cópia do iPhone»
diagnostico.py         janela de diagnóstico (Ctrl+Shift+W)
textos_ayuda.py        textos da ajuda
idioma.py, idiomas/    traduções (inglês e português)
comprobar_idiomas.py   avisa se falta alguma tradução
Iniciar.bat            arranque fácil (prepara .venv com as dependências)
Crear_EXE.bat          gera o .exe com o PyInstaller
Iniciar.sh             arranque fácil no Linux
Crear_AppImage.sh      gera o AppImage e o .tar.gz do Linux
compilar_libimobiledevice.sh   compila a libimobiledevice para o AppImage
requirements.txt       dependências de Python
icono.ico / icono.png  ícone da app
logo_salvachats.svg    logótipo vetorial
Imagenes/ios/          ícones próprios com o número da versão do iOS
libimobiledevice/      ideviceinfo.exe e as suas DLL (capacidade do iPhone, só Windows)
licenses/              textos das licenças de terceiros
Manual_SalvaChats*.pdf manual do utilizador (_EN inglês, _PT português, sem sufixo espanhol)
LEIA-ME.txt            instruções breves (READ_ME.txt em inglês, LEEME.txt em espanhol)
CHANGELOG.pt.md        alterações de cada versão
docs/img/              imagens dos README, por idioma
```

## Créditos e componentes de terceiros

O SalvaChats apoia-se nestes projetos livres. Obrigado aos seus autores!

| Componente | Para quê | Licença |
|---|---|---|
| [Python](https://www.python.org/) | linguagem | PSF |
| [Qt](https://www.qt.io/) e [PySide6](https://doc.qt.io/qtforpython-6/) | interface, som e vídeo | LGPL-3.0 |
| [iphone_backup_decrypt](https://github.com/jsharkey13/iphone_backup_decrypt) | abrir cópias cifradas | MIT |
| [PyCryptodome](https://www.pycryptodome.org/) | cifragem (dependência da anterior) | BSD / domínio público |
| [FFmpeg](https://ffmpeg.org/) (bibliotecas incluídas no Qt) | ler áudios e vídeos | LGPL-2.1 ou posterior |
| [pywin32](https://github.com/mhammond/pywin32) | acesso ao Windows e ao Android (MTP) | PSF |
| [libimobiledevice](https://libimobiledevice.org/) via [imobiledevice-net](https://github.com/libimobiledevice-win32/imobiledevice-net) | ler a capacidade do iPhone e, no Linux, fazer a cópia | LGPL-2.1 |
| [OpenSSL 1.1](https://www.openssl.org/) (DLL da libimobiledevice) | ligação segura ao iPhone | OpenSSL / SSLeay |
| [OpenSSL 3](https://www.openssl.org/) (Linux) | ligação segura ao iPhone | Apache-2.0 |
| [PyInstaller](https://pyinstaller.org/) | criar os programas de Windows e Linux | GPL-2.0 com exceção |
| [AppImage](https://appimage.org/) | formato do programa de Linux | MIT |
| Tipo de letra [Inter](https://rsms.me/inter/) (capturas, ícones do iOS e manual) | — | OFL-1.1 |

Detalhes e obrigações de cada licença em [THIRD_PARTY_NOTICES.pt.md](THIRD_PARTY_NOTICES.pt.md).

## Licença

O código do SalvaChats é publicado com a licença **MIT** (ver [LICENSE](LICENSE)): pode usá-lo, copiá-lo e modificá-lo livremente, citando o autor.
Os componentes de terceiros mantêm as suas próprias licenças.
