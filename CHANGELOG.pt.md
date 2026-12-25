[English](CHANGELOG.md) · [Español](CHANGELOG.es.md) · **Português**

# Alterações

Aqui fica anotado o que muda em cada versão do SalvaChats. A mais recente está em cima.

## [2.0.0] - 2026-12-24

Interface nova, feita de raiz com PySide6 (Qt).

### Adicionado

- **Três idiomas:** português, inglês e espanhol. Da primeira vez é escolhido segundo o idioma do Windows e pode ser mudado no canto superior direito, sem reiniciar.
- **Modo escuro**, com um botão para mudar. A barra de título do Windows acompanha-o e a app lembra-se da escolha.
- **Vídeos dentro da conversa:** veem-se na própria conversa, sem abrir outro programa.
- **Fotos em grande** ao clicar nelas.
- **Mensagens de voz** com o desenho real do som e velocidade 1×, 1,5× e 2×.
- **Animação ao abrir as conversas:** o logótipo move-se enquanto a cópia é lida.
- **Botão direito nas mensagens:** copiar o texto ou abrir o ficheiro com o Windows. Também se pode selecionar uma parte do texto com o rato.
- **Ver a palavra-passe** de uma cópia cifrada enquanto a escreve.
- Novo tema de ajuda sobre o idioma e o modo escuro.

### Alterado

- Design novo em todos os ecrãs: exportar, ver conversas, progresso, ajuda e diagnóstico.
- A pesquisa mostra os resultados enquanto escreve, sem premir Enter, e ao escolher um a conversa abre nessa mensagem.
- As mensagens anteriores são carregadas automaticamente ao subir na conversa.
- A janela de diagnóstico (Ctrl+Shift+W) e o visualizador do registo são agora uma só janela.
- As conversas longas são carregadas por partes. Só fica em memória o que está perto do que se vê, incluindo as fotos e os vídeos.
- O código está dividido em vários ficheiros. O programa abre-se com `salvachats.py` em vez de `whatsapp_iphone.py`.
- O `Iniciar.bat` instala os componentes numa pasta própria (`.venv`), sem mexer no resto do Python. O `Crear_EXE.bat` usa essa mesma pasta.
- README, manual em PDF, novidades e avisos de licenças em inglês, espanhol e português, com capturas de ecrã em cada idioma.

### Removido

- Já não são precisos o Tkinter, o Pillow, o imageio-ffmpeg nem o programa FFmpeg com licença GPL. O Qt reproduz os áudios e os vídeos.

### Sem alterações

- As pastas e os nomes dos ficheiros exportados são os mesmos da 1.0.0, nos três idiomas.
- As opções da linha de comandos são as mesmas.

## [1.0.0] - 2026-12-22

Primeira versão publicada.

- iPhone: guarda fotos, vídeos, áudios, documentos, stickers e conversas em texto a partir de uma cópia de segurança local, cifrada ou não, organizados por conversa e data.
- iPhone: visualizador de conversas com pesquisa, miniaturas e mensagens de voz, e opção de exportar uma só conversa.
- Android: copia a multimédia do WhatsApp por cabo USB, organizada por tipo, ano e mês, com intervalo de datas e sem repetir o que já foi copiado.
- Ajuda integrada (F1).
