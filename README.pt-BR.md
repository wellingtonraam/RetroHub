# RetroHub

🌐 **Português** · [English](README.md)

Hub de descoberta, download e instalação de jogos retrô que roda **direto no console**: R36H/R46H com R4XX-OS ou ArkOS (RK3326, 1024×768). É uma "loja" de jogos retrô no estilo do Hydra, com a identidade visual do OldBits. O app funciona em **português e inglês**.

![RetroHub - Início](docs/img/01-inicio.png)

| Explorar | Página do jogo |
|---|---|
| ![Explorar](docs/img/02-explorar.png) | ![Página do jogo](docs/img/04-pagina-do-jogo.png) |
| **Downloads** | **Servidor Samba** |
| ![Downloads](docs/img/17-downloads-progresso.png) | ![Samba](docs/img/11-servidores-samba.png) |

### 👉 [Tutorial completo com fotos](docs/TUTORIAL.md)

O que o RetroHub faz:

- **Catálogo com capas**, filtros por plataforma e gênero, destaques e jogos recentes, imagens em tela cheia.
- **Fontes como no Hydra:** listas JSON, Homebrew Hub (mais de 1.200 homebrews livres) e **seu servidor Samba**. Pesquisa unificada que junta o mesmo jogo de fontes diferentes.
- **Capa e screenshots pelo nome do arquivo**, mesmo fora do padrão (`Super Mario World (U) [!].smc`).
- **Downloads** com fila, progresso, pausa, retomada e checksum.
- **Instalação** na pasta certa, sem sobrescrever, com desinstalação. Você escolhe por plataforma se compactados são extraídos.
- **Controles**: assistente de mapeamento, teclado virtual, temas, português/inglês e atualização da biblioteca do EmulationStation.

**Instalação rápida:** copie `RetroHub.sh` e a pasta `RetroHub/` (gerados por `tools/package.ps1`) para `/roms/tools/` e abra **Start → Opções → Tools → RetroHub**. Na primeira vez, escolha o idioma. Detalhes no [tutorial](docs/TUTORIAL.md#1-instalação-no-console).

> As fontes padrão trazem só conteúdo de distribuição livre. Adicione apenas fontes de conteúdo que você tem direito de baixar.

**Licença:** [MIT](LICENSE). Você pode usar, modificar e redistribuir, mantendo o aviso de autoria. Componentes de terceiros (PySDL2 e as fontes) mantêm as próprias licenças.

---

## Documentação técnica

- Arquitetura e investigação: [docs/01-investigacao-e-arquitetura.md](docs/01-investigacao-e-arquitetura.md)
- Stack: Python 3 (≥ 3.6) + SDL2 via PySDL2 vendorizado (`app/vendor/sdl2`), sem dependências instaladas no sistema.

### Estrutura

```
app/                 → vai para /roms/tools/RetroHub/ no console
  main.py
  retrohub/          código do app
    lang_en.py       catálogo de tradução para inglês
  vendor/sdl2/       binding PySDL2 (puro Python, licença em vendor/)
  assets/fonts/      Chakra Petch e Press Start 2P (OFL)
launcher/RetroHub.sh → vai para /roms/tools/RetroHub.sh
tools/               simulador, testes, capturas, pacote e sondagem do console
docs/                tutorial (PT/EN), arquitetura e imagens
run-sim.ps1          simulador no Windows
.dev/                ambiente local (venv, caches, dados do simulador) — não distribuir
```

### Simulador (Windows)

```powershell
.\run-sim.ps1
```

| Teclado | Botão |
|---|---|
| Setas | Direcional |
| Enter / Z | A |
| Esc / X / Backspace | B |
| C / V | X / Y |
| Q / E | L1 / R1 |
| Espaço / Tab | START / SELECT |
| F3 | FPS e RAM |

Controles USB/Bluetooth do PC também funcionam. Dados do simulador ficam em `.dev/sim/`.

| Comando | Para quê |
|---|---|
| `tools\make_sim_env.py --reset` | cria um cartão ArkOS de teste em `.dev/sim` |
| `tools\snapshot.py` | percorre as telas e salva capturas em `.dev/snapshots/` |
| `tools\test_downloads.py` · `test_install.py` · `test_smb.py` · `test_sync.py` · `test_thumbs.py` | testes automáticos |
| `tools\check_i18n.py` | confere se todo texto do app tem tradução em inglês |
| `tools\docs_shots.py pt` · `docs_shots.py en` | gera as imagens do tutorial em cada idioma |
| `tools\package.ps1` | monta a pasta para copiar para `/roms/tools` |

### Idiomas

O código é escrito em português, e o catálogo `app/retrohub/lang_en.py` traduz para inglês.

- Todo texto desenhado na tela passa pela tradução.
- Textos com valores variáveis usam `_("%d jogos") % n` ou `plural(n, "%d jogo", "%d jogos")`.
- O idioma é escolhido na primeira execução e muda em **Ajustes → Idioma / Language**, sem reiniciar.
- Para adicionar um texto, envolva com `_()` e acrescente a tradução no catálogo. O `tools/check_i18n.py` aponta o que falta.

### Fontes e pesquisa

- Uma fonte é uma URL (ou arquivo `.json` no cartão) no formato do Hydra: `{"name": ..., "downloads": [{"title", "uris", "fileSize", "uploadDate"}]}`. Também são aceitos `platform`, `hashes` (`crc32`/`md5`/`sha1`), `region` e `id` por item.
- A fonte padrão é o **Homebrew Hub** (hh.gbdev.io), com homebrew livre de GB/GBC/GBA/NES. Entradas comerciais, ROM hacks ou com download desativado pelo autor são ignoradas.
- A sincronização é rápida:
  - páginas em paralelo, com 4 conexões keep-alive;
  - itens gravados por lote, então os primeiros jogos aparecem em cerca de 1 s e a lista completa leva cerca de 10 s no PC;
  - GET condicional (ETag/Last-Modified) e sincronização incremental.
- A pesquisa junta o mesmo jogo de fontes diferentes, pelo hash ou pela plataforma mais o título normalizado.

### Servidor Samba

- Fontes → Adicionar → Servidor Samba: cadastre o servidor ou importe do **SMBrowser** (`/roms/smbrowser/servers.conf`).
- A leitura é em fluxo e só entra nas pastas de plataforma. A plataforma vem do nome da pasta ou da extensão.
- "Baixar" copia para o console com progresso e retomada (`reget`).
- No console é usado o `smbclient`, com credenciais num arquivo temporário com permissão 600. No simulador é usado o caminho UNC do Windows.

### Capas e catálogo

- As imagens vêm da própria fonte ou do `libretro-thumbnails`, pelo nome oficial **mais parecido com o nome do arquivo**. A correspondência entende regiões GoodTools e No-Intro, `[!]`, versões, "The" no fim, II = 2, nomes curtos e pequenos erros. O índice é baixado uma vez por sistema.
- Ano, gênero e desenvolvedor vêm de `libretro-database/metadat`, pelo CRC ou pelo nome.
- O cache fica em `~/.cache/retrohub/images`: imagens de até 320 px, limite de 100, 300 ou 600 MB, remoção LRU e até 64 texturas em memória.

### Downloads e instalação

- A fila é persistente, com retomada por HTTP Range (If-Range/ETag) e repetição automática quando a rede cai.
- CRC32, MD5 e SHA1 são calculados durante o download e conferidos com os da fonte.
- O espaço livre é conferido antes de começar.
- Os arquivos baixados ficam em `<raiz das ROMs>/.retrohub/downloads/` até a instalação.
- **Compactados nunca são extraídos sem a sua escolha:** a regra é por plataforma (Perguntar, Sempre extrair ou Sempre manter compactado), e Arcade fica sempre compactado.
- **Ao extrair:** se é um jogo só, vai só a ROM; se são vários arquivos, vão para uma subpasta. A extração bloqueia `../` e nunca sobrescreve, gerando um conflito para você escolher o que fazer. Desinstalar apaga só o que o RetroHub instalou.
- Ao sair, o app oferece reiniciar o EmulationStation (`sudo systemctl restart emulationstation`, executado pelo `RetroHub.sh`).

### Pastas de ROMs

Para cada plataforma, a pasta vem, nesta ordem:

1. da escolha manual em Ajustes;
2. do `es_systems.cfg` (`~/.emulationstation/` e depois `/etc/emulationstation/`);
3. de uma varredura de `/roms` e `/roms2`.

O RetroHub só lê essas pastas: nada existente é criado, movido ou apagado.

### Onde ficam os dados no console

| O quê | Onde |
|---|---|
| Configurações, banco, log | `~/.local/share/retrohub/` |
| Cache de imagens | `~/.cache/retrohub/images/` |
| Downloads em andamento | `<raiz das ROMs>/.retrohub/downloads/` |

Atalhos globais: **SELECT + START** sai, **SELECT + R1** mostra FPS e RAM.
