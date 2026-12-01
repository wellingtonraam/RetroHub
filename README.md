# RetroHub

Hub de descoberta, download e instalação de jogos retrô que roda **direto no console**: R36H/R46H com R4XX-OS ou ArkOS (RK3326, 1024×768). É uma "loja" de jogos retrô no estilo do Hydra, com a identidade visual do OldBits.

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
- **Controles**: assistente de mapeamento, teclado virtual, temas e atualização da biblioteca do EmulationStation.

Instalação rápida: copie `RetroHub.sh` e a pasta `RetroHub/` (gerados por `tools/package.ps1`) para `/roms/tools/` e abra **Start → Opções → Tools → RetroHub**. Detalhes no [tutorial](docs/TUTORIAL.md#1-instalação-no-console).

> As fontes padrão trazem só conteúdo de distribuição livre. Adicione apenas fontes de conteúdo que você tem direito de baixar.

---

## Documentação técnica

- Arquitetura e investigação: [docs/01-investigacao-e-arquitetura.md](docs/01-investigacao-e-arquitetura.md)
- Stack: Python 3 (≥ 3.6) + SDL2 via PySDL2 vendorizado (`app/vendor/sdl2`), sem dependências instaladas no sistema.

## Estrutura

```
app/                 → vai para /roms/tools/RetroHub/ no console
  main.py
  retrohub/          código do app
  vendor/sdl2/       binding PySDL2 (puro Python, licença em vendor/)
  assets/fonts/      Chakra Petch e Press Start 2P (OFL)
launcher/RetroHub.sh → vai para /roms/tools/RetroHub.sh
tools/probe/         sondagem do ambiente do console
tools/snapshot.py    teste automático com capturas de tela
run-sim.ps1          simulador no Windows
.dev/                ambiente local (venv, caches, dados do simulador) — não distribuir
```

## Simulador (Windows)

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

Ambiente de teste no formato ArkOS (`es_systems.cfg` + pastas de ROMs em `.dev/sim`):

```powershell
.\.dev\venv\Scripts\python.exe tools\make_sim_env.py --reset
```

Teste automático (gera PNGs em `.dev/snapshots/`):

```powershell
.\.dev\venv\Scripts\python.exe tools\snapshot.py
```

## Servidor Samba (rede local)

- **Fontes → Adicionar → Servidor Samba:** cadastre o servidor (IP, compartilhamento/pasta, usuário e senha, com SMB1 opcional) ou **importe os servidores do SMBrowser** (`/roms/smbrowser/servers.conf`). Depois escolha "Usar esta pasta como fonte de jogos".
- **Sincronização:** lista as ROMs da pasta. A plataforma vem do nome de uma das pastas do caminho (`snes`, `gba`, `Nintendo - Game Boy`, `Mega Drive`…) ou da extensão. Os jogos aparecem em Explorar e Pesquisa, com capa, ano e gênero do catálogo libretro quando o nome segue o padrão No-Intro.
- **Baixar:** copia do servidor para a pasta da plataforma com progresso e retomada (`reget`), calcula o SHA1 e segue a mesma instalação, inclusive a pergunta de extrair compactados.
- **No console** é usado o `smbclient`, como no SMBrowser; as credenciais vão num arquivo temporário com permissão 600. **No simulador (Windows)** é usado o caminho de rede `\\servidor\share`.
- **Teste:** `tools/test_smb.py` (leitura da saída do smbclient, importação do SMBrowser e SMB real via `\\localhost\D$`).
- **Servidores grandes:**
  - A leitura é em fluxo: as ROMs entram no banco em lotes enquanto o `smbclient` ainda lista.
  - Só entra nas pastas de plataforma, na raiz ou um nível abaixo (ex.: `Nintendo/SNES`), e pula filmes, documentos etc. Se a pasta não for organizada por plataforma, lê tudo.
  - Os jogos ficam salvos no banco: reabrir o app é instantâneo, e o servidor só é relido a cada 24 h ou quando você sincroniza.

## Capa e screenshots pelo nome do arquivo

- **Índice de imagens:** para cada sistema com jogos sem imagens próprias (Samba, JSON), o RetroHub baixa uma vez, pela API do GitHub, a lista de imagens que existem no libretro-thumbnails (boxart, tela de título e snap). A lista é renovada a cada 30 dias e só os nomes são lidos, para economizar RAM.
- **Correspondência aproximada:** `Super Mario World (U) [!].smc`, `super mario world.smc` e `Super Mario World (USA).sfc` encontram a mesma capa. São consideradas tags de região GoodTools e No-Intro, `[!]`, versões e revisões, "The" no fim, algarismos romanos (II = 2), nomes curtos ("zelda a link to the past", "pokemon red") e erros pequenos de escrita. A região do arquivo tem preferência (U, E, B…), depois USA, World e Europe, e Beta/Proto/Demo são evitados.
- Se o nome não corresponde a nenhum jogo, o item fica sem capa (não inventa). Arcade fica de fora, porque o nome do arquivo é o romset.
- **Teste:** `tools/test_thumbs.py` (15 nomes reais de GB e SNES, 15/15 corretos, cerca de 2 ms por arquivo).

## Visual (etapa 7)

- **Temas** em Ajustes → Tema, inspirados nas paletas do OldBits. A troca vale na hora, sem reiniciar.
  - **Matrix** (padrão): verde com destaque lima e fundo de linhas diagonais.
  - **Escuro**: roxo.
  - **Ondas**: azul com ondas.
  - **Neon**: o tema original do RetroHub.
- **Fundo com textura:** desenhado uma vez numa textura da GPU e depois só copiado (cerca de 3,5 ms por quadro no PC).
- **Detalhes:** pílulas de destaque com texto escuro, brilho no cartão em foco, transição suave entre telas e tela de abertura imediata.

## Sincronização rápida

- **Homebrew Hub:** páginas buscadas em paralelo (4 conexões keep-alive). Os itens são gravados por lote e Início, Explorar e Pesquisa se atualizam durante a sincronização.
  - Medido no PC: primeiros jogos pesquisáveis em **1,2 s**, sincronização completa em **10,5 s** (antes eram 104 s), incremental em 1,7 s.
- **Fontes JSON** também entram por lote (12 mil itens em cerca de 2 s).
- Itens que saíram da fonte só são removidos no fim de uma sincronização completa.
- **Teste:** `tools/test_sync.py`.

## Extração e instalação (etapa 6)

- **Instalação automática** (Ajustes, ligada por padrão): ao terminar o download, o jogo vai para a pasta da plataforma. ROMs soltas são instaladas direto.
- **Arquivos compactados nunca são extraídos sem a sua escolha.** Em **Ajustes → Arquivos compactados**, cada plataforma tem uma política: *Perguntar* (padrão), *Sempre extrair* ou *Sempre manter compactado*. A tela mostra o que cada plataforma abre segundo o `es_systems.cfg`.
  - Com "Perguntar", a pergunta aparece ao apertar **Baixar** quando o link indica `.zip`/`.7z`. Se o tipo só for descoberto depois do download, ele fica "Escolha: extrair?" na aba Downloads.
  - A sugestão vem do formato: se a plataforma abre `.zip` direto, manter economiza espaço; se não abre (ex.: PS1, PSP), é preciso extrair.
  - Arcade fica sempre compactado, porque o romset precisa do `.zip`.
- **Ao extrair:** o formato é identificado pelo conteúdo (zip, 7z, gz; rar não). Com uma ROM, extrai só ela, sem leia-me nem imagens. Com vários arquivos (cue/bin, m3u), extrai numa subpasta com o nome do jogo. Caminhos `../` são bloqueados e o espaço livre é conferido. A extração é feita numa pasta temporária da mesma partição e o resultado é movido depois. O 7z usa o binário `7z`/`7za` do sistema, se existir.
- **Plataforma certa pela extensão:** um `.gbc` vindo de uma lista de GB vai para a pasta GBC.
- **Nunca sobrescreve:** se o arquivo já existe com o mesmo conteúdo, conta como "já instalado". Se o conteúdo é outro, vira **Conflito**, com as opções "Instalar com outro nome" ou "Apagar arquivo baixado".
- **Desinstalar** (aba Downloads) apaga só os arquivos que o RetroHub instalou para aquele item e subpastas que ficaram vazias.
- **Biblioteca:** ao sair, se algo foi instalado, o app oferece reiniciar o EmulationStation. O `RetroHub.sh` executa `sudo systemctl restart emulationstation` depois que o app fecha.
- **Testes:** `tools/test_install.py` (15 casos) e `tools/test_downloads.py` (12 casos).

## Downloads (etapa 5)

- **Baixar:** A numa opção da página do jogo põe o download na fila (persistida no SQLite). O acompanhamento fica na aba **Downloads**, com progresso, velocidade e tempo restante, além de pausar, retomar, cancelar, tentar de novo e remover. A barra superior mostra "BAIXANDO n%".
- **Retomada:** usa HTTP Range com If-Range/ETag. Se o servidor não aceita Range, o download recomeça do zero. Ao reabrir o app, downloads interrompidos continuam de onde pararam. Quedas de rede são repetidas automaticamente (2, 5, 10 e 20 s).
- **Checksums:** CRC32, MD5 e SHA1 são calculados durante o download e comparados com os da fonte ou do archive.org. Se não conferem, o arquivo é descartado.
- **Onde fica:** `<raiz das ROMs>/.retrohub/downloads/`, na mesma partição do destino. A pasta oculta é ignorada pelo EmulationStation. O espaço livre é conferido antes de começar. A instalação na pasta da plataforma é a etapa 6.
- **Resolvedores** (`resolvers.py`): HTTP(S) direto, archive.org (com hashes pela API de metadados) e arquivo local. Torrent não é suportado.
- **Testes:** `tools/test_downloads.py` (servidor local com Range, lentidão, sem Range, checksum errado, falta de espaço, reabertura e download real).
- **Imagens em tela cheia:** SELECT (tocar e soltar) em Explorar ou na página do jogo abre o visualizador; esquerda e direita trocam a imagem.

## Catálogo e imagens (etapa 4)

- **Imagens:** capas e screenshots da própria fonte (o Homebrew Hub tem `cover.png` e screenshots). Para nomes No-Intro, boxart, tela de título e snap vêm dos repositórios `libretro-thumbnails` no GitHub (`thumbnails.libretro.com` não serve mais esses caminhos).
- **Cache de imagens** em `~/.cache/retrohub/images`, fora da partição de ROMs. As imagens são reduzidas para no máximo 320 px (PNG), com limite configurável de 100, 300 ou 600 MB e remoção LRU. Imagens inexistentes ficam marcadas por 7 dias. Em memória há até 64 texturas, e a pixel art é ampliada sem suavização.
- **Metadados:** ano, gênero e desenvolvedor vêm de `libretro-database/metadat` (por CRC32 ou nome normalizado). São baixados só para plataformas com itens sem metadados próprios e renovados a cada 30 dias.
- **Telas:**
  - **Início:** destaque rotativo, adicionados recentemente e plataformas.
  - **Explorar:** grade de capas com filtro por plataforma e gênero e ordenação Recentes ou A–Z.
  - **Página do jogo:** fundo com screenshot, galeria, ficha, descrição completa e tamanho real do arquivo (via HEAD).

## Fontes e pesquisa (etapa 3)

- Uma fonte é uma URL (ou arquivo `.json` no cartão) no formato do Hydra: `{"name": ..., "downloads": [{"title", "uris", "fileSize", "uploadDate"}]}`. O RetroHub aceita também `platform`, `hashes` (`crc32`/`md5`/`sha1`), `region` e `id` por item, e `platform` no topo como padrão.
- Fonte padrão: **Homebrew Hub** (hh.gbdev.io), com homebrew livre de GB/GBC/GBA/NES. Entradas comerciais, `hackrom` ou com download desativado pelo autor são ignoradas.
- Sincronização em segundo plano: ao abrir (fontes nunca sincronizadas ou com mais de 24 h), ao adicionar e sob demanda (Y). GET condicional (ETag/Last-Modified). No Homebrew Hub é incremental, com uma sincronização completa a cada 30 dias.
- A pesquisa junta o mesmo jogo de fontes diferentes, pelo hash ou pela plataforma mais o título normalizado (sem tags No-Intro), e mostra as opções de cada fonte.
- Banco: `retrohub.db` (SQLite) na pasta de dados.

## Pastas de ROMs (etapa 2)

Para cada plataforma, a pasta vem de: (1) escolha manual em **Ajustes → Pastas de ROMs**; (2) o `es_systems.cfg` do EmulationStation (`~/.emulationstation/` e depois `/etc/emulationstation/`); (3) varredura de `/roms` e `/roms2`. O RetroHub só lê essas pastas; nada existente é criado, movido ou apagado.

## Instalação no console

1. Copie `launcher/RetroHub.sh` para `/roms/tools/RetroHub.sh`.
2. Copie a pasta `app/` para `/roms/tools/RetroHub/`.
3. No EmulationStation: **Start → Opções → Tools → RetroHub**.

Na primeira execução, se o controle não for reconhecido pelo SDL, abre o assistente **Configurar controle**. Dados ficam em `~/.local/share/retrohub` e cache em `~/.cache/retrohub`. Log: `~/.local/share/retrohub/retrohub.log`.

Atalhos globais: **SELECT + START** sai, **SELECT + R1** mostra FPS e RAM.
