# RetroHub — Investigação técnica e proposta de arquitetura

> Etapa 0 do projeto. Este documento reúne o que já se sabe sobre o ambiente do R36H com R4XX-OS, o que ainda precisa ser confirmado no aparelho (pelo script de sondagem `tools/probe/RetroHub-Probe.sh`) e a arquitetura recomendada.
>
> Convenção usada no texto: **[confirmado]** = verificado no cartão ou em fonte primária · **[a confirmar]** = hipótese que a sondagem vai validar.

---

## 1. Como funciona o ambiente do R36H com R4XX-OS

### Hardware
| Item | Valor | Status |
|---|---|---|
| SoC | Rockchip RK3326, 4× Cortex-A35 a ~1,5 GHz (ARM64), GPU Mali-G31 | [confirmado] pelo DTB |
| PMIC | RK817 (bateria, carregador, áudio) | [confirmado] |
| Tela | MIPI-DSI 1024×768 a 60 Hz, ~4" | [confirmado] pelo DTB `FUNKIDDY R45H/R46H` |
| RAM | 1 GB típico na linha RK3326 | [a confirmar] |
| Controles | `odroidgo3-joypad` ("GO-Super Gamepad"), eixos X/Y invertidos | [confirmado] pelo DTB |
| Wi-Fi | Interno ou dongle USB, conforme o modelo | [a confirmar] |

O Cortex-A35 é um núcleo *in-order* de baixo consumo, parecido com um A53 mais lento. Na prática:
- decodificar PNG/JPEG grandes é caro, então capas precisam ser pequenas e ficar em cache já no tamanho final;
- descompactar e calcular hash de um ISO de PSP (1–2 GB) leva minutos, então precisa rodar em segundo plano com barra de progresso;
- a GPU Mali-G31 com GLES 2.0 desenha texturas 2D com folga, então a UI deve compor tudo na GPU (SDL2 Renderer), sem desenhar pixel a pixel na CPU.

### Sistema operacional
- **Base:** ArkOS, derivado de Ubuntu (ARM64), kernel BSP Rockchip 4.4.189. [confirmado]
- **Vídeo:** não há X11 nem Wayland. Os apps desenham direto via **KMS/DRM** (SDL2 com backend `kmsdrm` e Mali GLES). Por isso uma aplicação desktop convencional (GTK, Qt Widgets, Electron, navegador) **não funciona** ou é inviável. [confirmado pelo modelo do ArkOS; versão do SDL2 a confirmar]
- **Frontend:** EmulationStation (fork do ArkOS). Os sistemas e suas pastas são definidos em `/etc/emulationstation/es_systems.cfg`, com `<path>` e `<extension>` por sistema. [a confirmar o caminho exato no R4XX-OS]
- **ROMs:** partição exFAT (`EASYROMS`) montada em `/roms`. Com dois cartões, o ArkOS usa `/roms2`. [confirmado pela documentação do ArkOS]
- **Ferramentas:** scripts `.sh` em `/roms/tools` aparecem no menu **Opções → Tools** do EmulationStation. É o mesmo mecanismo usado pelo PortMaster e pelo seu SMBrowser. [confirmado]
- **Python 3:** existe no ArkOS porque o PortMaster/HarbourMaster é escrito em Python. [versão e módulos a confirmar]

### Estrutura de pastas esperada (ArkOS)
| Plataforma | Pasta típica | Observação |
|---|---|---|
| NES | `/roms/nes` | |
| SNES | `/roms/snes` | |
| Game Boy | `/roms/gb` | |
| Game Boy Color | `/roms/gbc` | |
| Game Boy Advance | `/roms/gba` | |
| Nintendo DS | `/roms/nds` | Roda no DraStic |
| Nintendo 64 | `/roms/n64` | |
| Mega Drive | `/roms/genesis` ou `/roms/megadrive` | Varia entre builds |
| Master System | `/roms/mastersystem` | |
| PlayStation | `/roms/psx` | `.chd`/`.pbp`/`.cue+.bin`/`.m3u` |
| PSP | `/roms/psp` | `.iso`/`.cso` |
| Arcade | `/roms/arcade`, `/roms/mame2003`, `/roms/fbneo`… | O romset precisa bater com a versão do core |

Essa tabela **não será fixa no código**. O RetroHub lê o `es_systems.cfg` real e monta o mapeamento a partir dele (seção 4.3).

---

## 2. Referências analisadas

### Hydra Launcher
- **Fontes de download** são arquivos JSON hospedados pelo usuário ou pela comunidade:
  ```json
  { "name": "Minha fonte",
    "downloads": [ { "title": "Nome do jogo", "fileSize": "6.98 GB",
                     "uris": ["https://..."], "uploadDate": "2026-11-12T00:00:00.000Z" } ] }
  ```
- O usuário adiciona uma fonte colando a URL do `.json`. Fontes duplicadas são recusadas. Cada fonte tem um estado (atualizando, atualizado, erro, offline), e existe a ação "sincronizar todas".
- O `title` de cada download é casado com o catálogo (que vem da Steam), e um mesmo jogo exibe todas as opções de todas as fontes, com a mais recente primeiro.
- **Downloaders por tipo de URI:** cada hoster (gofile, pixeldrain, mediafire, archive.org…) tem um módulo próprio que transforma o link da página em link direto; `magnet:` vai para o cliente de torrent. Hosts desconhecidos são ignorados.
- Fila de downloads com pausa e retomada, e extração automática com 7-Zip.

**O que o RetroHub herda:** fontes como JSON por URL, estados de sincronização, casamento de títulos com o catálogo, um registro de *resolvers* por tipo de URI e uma fila com pausa e retomada.

**O que muda:**
- No retrô, o identificador natural de um jogo é o **hash do arquivo** (CRC32/MD5/SHA1 das bases No-Intro/Redump), não um ID da Steam. Isso permite deduplicar com precisão.
- Não haverá torrent na primeira versão. Um cliente BitTorrent no A35 consome CPU e RAM e exige uma biblioteca que não vem no sistema. Fica como extensão futura.

### OldBits
- "OldBits Hub" distribui jogos recompilados para rodar nativamente em portáteis ARM (R36S, Anbernic). O site é organizado em Home, Games, Catalog e How to install, com o status de cada título (disponível, early access, em desenvolvimento, em breve).
- **O que o RetroHub herda:** a identidade de "loja" para portáteis, o status visível por item e o foco no aparelho.
- A identidade visual (cores, tipografia) **ainda não foi analisada em detalhe**, porque a leitura automática da página não trouxe o CSS. Antes da etapa de UI, vou levantar a paleta e as fontes, ou você pode mandar capturas de tela do que mais gosta.

### Outros projetos usados como referência
- **PortMaster/HarbourMaster:** loja de ports para esses mesmos aparelhos, escrita em Python e instalada em `/roms/tools`. É a prova de que esse modelo de distribuição e de runtime funciona no ArkOS.
- **libretro-database:** bases DAT (No-Intro, Redump) com nome, CRC, MD5, SHA1, ano, gênero e desenvolvedora por plataforma. Será o **catálogo de metadados**.
- **libretro-thumbnails:** capas (`Named_Boxarts`), telas de título (`Named_Titles`) e screenshots (`Named_Snaps`) por nome de jogo, servidas por HTTP sem chave de API.
- **ScreenScraper:** tem descrições, inclusive em português, e imagens de fundo, mas exige uma conta do usuário e tem limite de requisições. Fica como opção configurável.

---

## 3. Tecnologias avaliadas

Critérios: roda em KMS/DRM sem X11, usa o que já existe no sistema, tem pouca RAM e CPU, inicia rápido, permite testar rápido no aparelho e é fácil de distribuir em `/roms/tools`.

| Opção | Renderização | Dependências novas | Iteração | Veredito |
|---|---|---|---|---|
| Electron / navegador / Qt Widgets | precisa de X11/Wayland | enormes | — | **Descartado:** não roda nesse ambiente |
| Bash + `dialog` (como o SMBrowser) | texto | nenhuma | rápida | **Descartado:** não mostra capas nem grade visual |
| LÖVE2D (Lua) | SDL2/GLES | runtime LÖVE (vem com o PortMaster, não com o sistema) | rápida | Viável, mas HTTPS, threads e arquivos são limitados em Lua puro |
| C/C++ + SDL2 + libcurl | SDL2/GLES | nenhuma em tempo de execução | lenta: exige compilação cruzada para a glibc antiga do Ubuntu do ArkOS | Viável e o mais leve, mas cada teste exige uma compilação cruzada |
| **Python 3 + SDL2 via `ctypes`** | SDL2/GLES (a mesma lib do EmulationStation) | nenhuma: Python e SDL2 já estão no sistema, e o binding é vendorizado em puro Python | rápida: copiar e rodar | **Recomendado** |

### Por que Python 3 + SDL2
1. **Usa o que já está no aparelho:** `libSDL2`, `libSDL2_image` e `libSDL2_ttf` (o EmulationStation e o RetroArch dependem delas), e Python 3 com `ssl`, `sqlite3`, `zipfile`, `hashlib`, `zlib` e `threading` (o PortMaster depende dele). Nada é instalado no sistema. Isso segue a mesma regra do PortMaster de não instalar nem atualizar bibliotecas do sistema operacional.
2. **O trabalho pesado fica em C:** desenhar na tela (SDL2/GPU), decodificar imagens (SDL2_image/libpng), TLS (OpenSSL), hash (hashlib) e descompactar (zlib) são código nativo. O Python só orquestra, com poucas chamadas por quadro.
3. **Iteração no aparelho:** cada etapa precisa ser testada no R36H. Sem compilação cruzada, uma mudança chega ao aparelho em segundos (Samba ou SSH).
4. **Distribuição:** uma pasta `RetroHub/` mais um `RetroHub.sh` em `/roms/tools`, sem nenhum binário compilado.
5. **Plano B:** se a sondagem mostrar Python muito antigo ou SDL2 sem `kmsdrm`, a arquitetura abaixo é portável para C com SDL2 e libcurl sem mudar o desenho dos módulos.

**Orçamento de recursos (alvo):** até 60 MB de RAM em uso normal, abrir em menos de 2 s até o primeiro quadro, UI a 60 fps parada e pelo menos 30 fps rolando a grade, e um único processo (sem daemon).

---

## 4. Arquitetura recomendada

```
RetroHub.sh  (lançador em /roms/tools: configura o ambiente e chama o python3)
└── RetroHub/
    ├── retrohub/
    │   ├── app.py            loop principal, gerenciador de telas
    │   ├── ui/               renderer, widgets (grade, lista, teclado virtual), tema
    │   ├── input.py          controle (SDL GameController/Joystick) → ações (cima, A, B…)
    │   ├── platforms.py      plataformas, leitura do es_systems.cfg, mapeamento de pastas
    │   ├── catalog/          catálogo (SQLite) a partir da libretro-database
    │   ├── sources/          fontes: registro, sincronização, parsers, pesquisa unificada
    │   ├── resolvers/        URI → link direto (http, archive.org, …) — plugins
    │   ├── downloads/        fila, worker HTTP com Range/retomada, checksums
    │   ├── install/          detecção de formato, extração, instalação segura
    │   ├── cache.py          cache de imagens e metadados com limite de tamanho (LRU)
    │   └── store.py          banco SQLite (fontes, jogos, downloads, configurações)
    ├── vendor/sdl2/          binding PySDL2 (puro Python, vendorizado)
    ├── assets/               fontes TTF, ícones, logotipos das plataformas
    └── sources.d/            fontes padrão (somente conteúdo de distribuição livre)
```

### 4.1 Modelo de processos
- **Um processo e três tipos de thread:**
  - a **thread da UI** é a única que toca no SDL;
  - um **worker de download** baixa um arquivo por vez (configurável até 2);
  - um **worker de I/O leve** cuida de imagens, sincronização de fontes e extração.
- A comunicação é feita por filas e o estado é persistido no SQLite. A UI nunca bloqueia em rede ou disco.
- Os downloads acontecem com o RetroHub aberto. Ao fechar, ficam pausados e são retomados na próxima abertura (estado salvo e arquivo `.part`). Não existe serviço rodando em segundo plano.

### 4.2 Fontes (inspirado no Hydra)
- Uma fonte é **uma URL para um JSON**. O formato do RetroHub estende o do Hydra e continua aceitando o formato do Hydra puro:
  ```json
  { "name": "Homebrew GB", "schema": "retrohub/1",
    "downloads": [ {
        "title": "Nome do Jogo (World)", "platform": "gb",
        "uris": ["https://exemplo.org/jogo.zip"], "fileSize": "128 KB",
        "uploadDate": "2025-01-01T00:00:00Z",
        "hashes": { "crc32": "…", "md5": "…", "sha1": "…" },
        "region": "World", "languages": ["en"] } ] }
  ```
- **Operações:** adicionar por URL (ou por um arquivo local `.json` copiado para o cartão), remover, ativar e desativar, sincronizar uma ou todas. Cada fonte mostra estado, número de itens e data da última sincronização.
- **Sincronização:** usa requisição condicional (`ETag` / `If-Modified-Since`). Se nada mudou, a fonte não é baixada de novo. O conteúdo é indexado no SQLite e a pesquisa nunca lê JSON em tempo real.
- **Pesquisa unificada e deduplicação**, em ordem de confiança:
  1. Hash (CRC32/MD5/SHA1) igual ao do catálogo: mesmo jogo, com certeza.
  2. Nome normalizado mais plataforma: remove tags No-Intro como `(USA)`, `(Rev 1)` e `[!]`, ignora caixa, acentos e pontuação, e trata artigos ("Legend of Zelda, The").
  3. Os itens sem correspondência aparecem como "não catalogados", sem deduplicação.
- Cada jogo da UI mostra a lista de **opções**: fonte, região, versão, tamanho e se tem checksum.
- **Resolvers** são um registro de funções `pode_resolver(uri)` → `resolver(uri)` → URL direta, cabeçalhos e hashes. A primeira versão terá HTTP(S) direto e archive.org (a API de metadados do archive.org fornece MD5/SHA1/CRC32 de cada arquivo). Outros hosts entram como módulos novos, sem mexer no núcleo.

> **Política de conteúdo:** o RetroHub é um motor neutro, como o Hydra. As fontes que vêm configuradas de fábrica terão apenas conteúdo de distribuição livre (homebrew e domínio público). Fontes adicionadas pelo usuário ficam sob a responsabilidade de quem as adiciona. Eu não vou procurar nem configurar fontes de ROMs comerciais.

### 4.3 Plataformas e pastas
1. Lê o `es_systems.cfg` (e o arquivo customizado do usuário, se existir) e extrai `name`, `path` e `extension` de cada sistema.
2. Casa cada sistema com as 12 plataformas internas pelo nome (`gb`, `genesis`/`megadrive`…), com uma tabela de apelidos.
3. Se o `es_systems.cfg` não existir, varre `/roms` e `/roms2` por nomes de pasta conhecidos.
4. Na tela de configurações, mostra o resultado e permite **mudar a pasta manualmente**.
5. **Nunca cria, renomeia, move nem apaga arquivos existentes.** A única coisa que o RetroHub cria são os arquivos que ele mesmo instala.

### 4.4 Download → validação → instalação
1. Antes de começar, verifica o **espaço livre** na partição de destino (tamanho do download, mais o tamanho extraído, quando conhecido).
2. Baixa para `<pasta-do-sistema>/.retrohub/<id>.part`, na mesma partição, o que permite um `rename` atômico no final. Retoma com `Range` quando o servidor suporta (`Accept-Ranges`). Grava em blocos de 256 KB e limita a taxa de `fsync` para não travar o exFAT.
3. Calcula o hash enquanto baixa, sem precisar reler o arquivo, e compara com o hash da fonte ou do catálogo quando existir.
4. Identifica o formato pelos *magic bytes*, e não só pela extensão:
   - `zip`: lido pelo `zipfile`;
   - `7z`: lido por um binário `7z`/`7za`, se existir no sistema [a confirmar];
   - `gz`: lido pelo `gzip`;
   - ROM ou imagem "crua": instalada sem extração.
5. **Extrai somente quando o sistema de destino não aceita o compactado.** Se `.zip` estiver nas extensões do sistema no `es_systems.cfg` (comum em NES, SNES, GB e Arcade), instala o zip como está. Arcade **sempre** fica zipado.
6. **Instala sem sobrescrever.** Se o arquivo já existe com o mesmo hash, marca como "já instalado". Se o hash for diferente, pergunta (manter os dois com sufixo, ou cancelar). Nunca apaga sem perguntar.
7. Registra o que foi instalado (caminho, hash, fonte) para permitir "desinstalar o que o RetroHub instalou".
8. **Biblioteca do console:** o EmulationStation só lê pastas novas ao reiniciar. Ao sair do RetroHub, se algo foi instalado, ele oferece "Atualizar biblioteca", que reinicia o EmulationStation.

### 4.5 Catálogo, imagens e cache
- **Catálogo:** um "pacote de catálogo" por plataforma (SQLite compacto), gerado a partir da libretro-database (nome, ano, gênero, desenvolvedora, hashes). Pode ser gerado por um script no PC e publicado como arquivo baixável, ou montado no próprio aparelho na primeira sincronização.
- **Imagens:** capas e screenshots da libretro-thumbnails, baixadas sob demanda, **redimensionadas uma vez** para o tamanho de exibição e gravadas em cache.
- **Onde fica o cache:** fora da partição de ROMs, em `~/.cache/retrohub` (partição do sistema), com limite configurável (padrão de 300 MB) e remoção LRU. Se faltar espaço no sistema, pode ser movido para outro local nas configurações. Em memória, um LRU de texturas com limite fixo (cerca de 64 capas).
- **Descrições e fundos (opcional):** pelo ScreenScraper, com as credenciais do próprio usuário.

### 4.6 Interface e controles
- Feita para 1024×768, com fonte de no mínimo 20 px e áreas de foco grandes.
- Telas: **Início** (destaques, adicionados recentemente, continuar downloads), **Explorar** (grade de capas com filtros por plataforma e gênero), **Pesquisa** (teclado virtual na tela), **Jogo** (capa, screenshots, ficha técnica e lista de opções de download), **Downloads** (fila, progresso, pausar, cancelar e retomar), **Fontes** e **Configurações** (pastas, cache, rede).
- **Mapa de botões:**
  - D-pad ou analógico: navega;
  - **A**: confirma;
  - **B**: volta;
  - **X**: pesquisa;
  - **Y**: filtros;
  - **L1/R1**: troca de aba ou plataforma;
  - **Start**: menu;
  - **Select + Start**: sai.
- O controle é lido pela API GameController do SDL2, com um mapeamento próprio para o "GO-Super Gamepad", e há uma tela de calibração caso o mapeamento esteja errado.

---

## 5. Limitações técnicas a considerar
| Limitação | Impacto | Mitigação |
|---|---|---|
| CPU A35 lenta | Hash e extração de ISOs grandes demoram | Hash calculado durante o download, extração em thread com progresso, prioridade baixa (`nice`) |
| Sem X11/Wayland | Nada de toolkit desktop | SDL2 KMSDRM direto |
| Ubuntu antigo no ArkOS | Bibliotecas e certificados antigos | Python da stdlib apenas; `cacert.pem` embutido como fallback de TLS |
| exFAT em `/roms` | Sem permissões nem links, `fsync` caro | Gravação em blocos, `.part` na mesma partição, nomes de arquivo sanitizados |
| Rootfs pequeno | Cache pode encher o sistema | Cache com limite e LRU, local configurável |
| EmulationStation não detecta ROMs novas sozinho | Jogo só aparece depois de reiniciar o ES | Reinício oferecido ao sair |
| Torrent | Pesado demais e sem biblioteca no sistema | Fora da v1 |
| Arcade | ROM só funciona se o romset bater com o core | Fonte precisa declarar o romset; aviso na tela do jogo |
| Downloads só com o app aberto | Não há serviço em segundo plano | Retomada automática ao abrir |
| Hosters com captcha ou espera | Não dá para automatizar sem violar os termos deles | Só resolvers de links diretos ou de APIs públicas |

---

## 6. Como o usuário inicia o RetroHub
1. Copia `RetroHub.sh` e a pasta `RetroHub/` para `/roms/tools/` (pelo cartão no PC, por Samba ou pelo SMBrowser).
2. No EmulationStation: **Start → Opções → Tools → RetroHub**.
3. O `RetroHub.sh` para o que for necessário, configura `SDL_VIDEODRIVER=kmsdrm` e o mapeamento do controle, e executa `python3 RetroHub/main.py`.
4. Ao sair (Select + Start ou menu), o controle volta ao EmulationStation. Se algo foi instalado, o RetroHub oferece atualizar a biblioteca.
5. Opcional: uma entrada em **Ports** também, para quem prefere acessar por lá.

---

## 7. Plano de etapas (cada uma testada no R36H)
| # | Etapa | Entregável testável no aparelho |
|---|---|---|
| 0 | **Sondagem** | `retrohub-probe.txt` com o ambiente real |
| 1 | Esqueleto | Abre pelo menu Tools, desenha a tela, lê o controle, teclado virtual, sai limpo |
| 2 | Plataformas | Detecta as pastas pelo `es_systems.cfg` e permite ajuste manual |
| 3 | Fontes | Adicionar, remover, ativar e sincronizar fontes reais e pesquisa unificada |
| 4 | Catálogo e imagens | Grade de capas reais com cache e página do jogo |
| 5 | Downloads | Download real com progresso, cancelar, retomar e checksum |
| 6 | Instalação | Extração, instalação na pasta certa, anti-duplicação, atualização do ES |
| 7 | Acabamento visual | Identidade inspirada no OldBits e layout de loja inspirado no Hydra |

## 8. Pendências que dependem de você
1. Rodar a sondagem no aparelho e me mandar o `retrohub-probe.txt`.
2. Dizer como posso testar no console: **SSH** (recomendado, com autenticação por chave que você configura) ou cópia manual via Samba ou cartão.
3. Opcional: capturas de tela do OldBits ou do Hydra mostrando o visual que mais agrada.
