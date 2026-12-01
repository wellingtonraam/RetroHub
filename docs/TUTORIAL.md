# Tutorial do RetroHub

🌐 **Português** · [English](TUTORIAL.en.md)

O RetroHub é uma "loja" de jogos retrô que roda **direto no console** (R36H/R46H com R4XX-OS ou ArkOS, tela 1024×768). Você pesquisa, vê capa e informações, baixa e instala o jogo na pasta certa sem precisar de computador.

> As imagens deste tutorial foram tiradas no simulador do RetroHub para Windows (por isso aparece a etiqueta **SIMULADOR** no topo). No console a tela é a mesma. Os jogos que aparecem são homebrews livres do [Homebrew Hub](https://hh.gbdev.io).

## Sumário

1. [Instalação no console](#1-instalação-no-console)
2. [Primeiro uso: configurar o controle](#2-primeiro-uso-configurar-o-controle)
3. [Botões e atalhos](#3-botões-e-atalhos)
4. [Início](#4-início)
5. [Explorar](#5-explorar)
6. [Página do jogo](#6-página-do-jogo)
7. [Imagens em tela cheia](#7-imagens-em-tela-cheia)
8. [Pesquisa e teclado virtual](#8-pesquisa-e-teclado-virtual)
9. [Capas, screenshots e informações](#9-capas-screenshots-e-informações)
10. [Fontes de jogos](#10-fontes-de-jogos)
11. [Servidor Samba (suas ROMs na rede)](#11-servidor-samba-suas-roms-na-rede)
12. [Downloads](#12-downloads)
13. [Instalação e arquivos compactados](#13-instalação-e-arquivos-compactados)
14. [Atualizar a biblioteca do EmulationStation](#14-atualizar-a-biblioteca-do-emulationstation)
15. [Ajustes](#15-ajustes)
16. [Temas](#16-temas)
17. [Solução de problemas](#17-solução-de-problemas)
18. [Para desenvolvedores: simulador e testes](#18-para-desenvolvedores-simulador-e-testes)

---

## 1. Instalação no console

**O que precisa:**

- Console com **R4XX-OS ou ArkOS** e Wi-Fi.
- Python 3 e SDL2. Os dois já vêm no sistema, porque o EmulationStation e o PortMaster usam. Nada é instalado no sistema.
- Opcional:
  - `smbclient`, para usar um servidor Samba (o [SMBrowser](https://github.com/wellingtonraam/SMBrowser) oferece instalar);
  - `7z`, para extrair arquivos `.7z`.

**Passo a passo:**

1. No PC, gere o pacote com `tools\package.ps1` (ou baixe este repositório). A pasta `.dev\dist\tools` terá:
   - `RetroHub.sh`, o lançador;
   - `RetroHub/`, o aplicativo;
   - `RetroHub-Probe.sh`, a sondagem opcional.
2. Copie esses itens para **`/roms/tools/`** do console (ou `/roms2/tools/` se você usa dois cartões). Pode ser pelo cartão no PC, por Samba ou pelo SMBrowser.
3. No EmulationStation, abra **Start → Opções → Tools → RetroHub**.

Na primeira vez, o RetroHub:

- pergunta o idioma (português ou inglês), que depois pode ser trocado em **Ajustes → Idioma / Language**;

  ![Escolha de idioma](img/31-idioma.png)

- detecta as pastas de ROMs pelo `es_systems.cfg`;
- registra a fonte **Homebrew Hub**, com mais de 1.200 jogos livres de GB, GBC, GBA e NES, e começa a sincronizar em segundo plano. Os jogos começam a aparecer em poucos segundos.

**Onde o RetroHub guarda as coisas** (tudo fora da partição de ROMs, menos os jogos instalados):

| O quê | Onde |
|---|---|
| Configurações, banco de dados, log | `~/.local/share/retrohub/` |
| Cache de capas e imagens | `~/.cache/retrohub/images/` |
| Downloads em andamento | `<raiz das ROMs>/.retrohub/downloads/` (pasta oculta, ignorada pelo EmulationStation) |
| Jogos instalados | na pasta da plataforma (ex.: `/roms/gba/`) |

---

## 2. Primeiro uso: configurar o controle

Muitos consoles R36 usam um controle que o SDL não conhece (o "GO-Super Gamepad"). Se for o seu caso, o assistente **Configurar controle** abre sozinho na primeira vez. Ele também fica em **Ajustes → Configurar controle**.

![Configurar controle](img/27-configurar-controle.png)

1. Aperte o botão que a tela pede: **cima, baixo, esquerda, direita, A, B, X, Y, L1, R1, SELECT e START**.
2. Depois vêm as etapas **opcionais**: analógico para cima, analógico para a direita, L2 e R2. Aperte **START** para pular qualquer uma.
3. Pronto: o mapeamento fica salvo para esse controle.

Detalhes:

- O assistente lê o controle "cru", então funciona com botões, direcional (hat) e eixos.
- Se você apertar um botão já usado, ele avisa e pede outro.
- O analógico é aprendido na direção certa, mesmo que o eixo do seu console seja invertido.

**Teste de controle** (Ajustes) mostra os sinais crus do controle à esquerda e a ação que o RetroHub entendeu à direita. Use para conferir o mapeamento. Para sair, aperte **B duas vezes**.

![Teste de controle](img/28-teste-de-controle.png)

---

## 3. Botões e atalhos

| Botão | O que faz |
|---|---|
| **Direcional / analógico** | navega (segure para repetir) |
| **A** | confirmar / abrir |
| **B** | voltar (na aba Início: sair) |
| **X** | pesquisar (Pesquisa) · adicionar (Fontes, Downloads: limpar concluídos) |
| **Y** | ação extra da tela: ordenar, sincronizar, descrição, limpar busca |
| **L1 / R1** | trocar de aba |
| **SELECT** (tocar e soltar) | ver as imagens do jogo em tela cheia (Explorar e página do jogo) |
| **SELECT + START** | sair do RetroHub |
| **SELECT + R1** | mostrar/ocultar FPS e uso de RAM |

A barra no rodapé de cada tela sempre mostra os botões que valem ali.

---

## 4. Início

![Início](img/01-inicio.png)

- **Em destaque:** um jogo com capa, imagem de fundo, desenvolvedor, ano e resumo. Troca com **esquerda/direita** e, sozinho, a cada 8 s. A seleção muda a cada dia.
- **Adicionados recentemente:** os jogos mais novos de todas as fontes. **A** abre o jogo.
- **Seu console:** as 12 plataformas e se a pasta delas foi encontrada. **A** abre **Pastas de ROMs**.
- Na barra superior: relógio, bateria, rede (ONLINE/OFFLINE) e, durante um download, **BAIXANDO n%**.

---

## 5. Explorar

O catálogo inteiro em grade de capas.

![Explorar](img/02-explorar.png)

- **Plataforma** (primeira linha): Todas, NES, SNES, GB, GBC, GBA, NDS, N64, MD, SMS, PS1, PSP e Arcade.
- **Gênero** (segunda linha): os gêneros mais comuns dos jogos daquela plataforma, como Puzzle, Action, Adventure e RPG.
- **Y** alterna a ordem: **Recentes** ou **A–Z**.
- **A** abre o jogo. **SELECT** mostra as imagens em tela cheia sem abrir a página.
- Suba com o direcional até as linhas de filtro e use **esquerda/direita** para trocar.

![Explorar com filtros](img/03-explorar-filtros.png)

---

## 6. Página do jogo

![Página do jogo](img/04-pagina-do-jogo.png)

- **Fundo:** a screenshot atual, escurecida.
- **Capa e ficha:** plataforma, desenvolvedor, ano, gênero, tipo e licença, quando a fonte informa.
- **Resumo da descrição.** **Y** abre a descrição completa:

  ![Descrição completa](img/06-descricao.png)

- **Galeria:** **esquerda/direita** (ou L1/R1) trocam a imagem. **SELECT** abre em tela cheia.
- **Opções de download:** quando o mesmo jogo existe em mais de uma fonte, aparece uma opção para cada (no exemplo, o Homebrew Hub e o seu servidor Samba). Cada opção mostra a fonte, o nome do arquivo, a região, o tamanho real (consultado no servidor), a data e se tem checksum.
  - **A** baixa a opção selecionada.
  - Depois de baixar, a opção mostra o estado: *Na fila, Baixando 45%, Instalado…*

![Jogo instalado](img/18-jogo-instalado.png)

---

## 7. Imagens em tela cheia

Em **Explorar** ou na **página do jogo**, toque e solte **SELECT**.

![Imagem em tela cheia](img/05-imagem-tela-cheia.png)

- **Esquerda/direita** (ou L1/R1) passam pelas imagens: capa, tela de título e screenshots. O contador mostra "1 / 5".
- **B**, **A** ou **SELECT** fecham.
- A imagem abre quando você **solta** o SELECT sozinho, então SELECT+START e SELECT+R1 continuam funcionando.

---

## 8. Pesquisa e teclado virtual

![Pesquisa](img/08-pesquisa.png)

- **A** (ou **X**) abre o teclado virtual. **Y** limpa a busca.
- Embaixo do campo, filtre por plataforma com **esquerda/direita**.
- Sem nada digitado, a lista mostra os **adicionados recentemente**.
- A pesquisa é **unificada**: procura em todas as fontes ativas ao mesmo tempo e **junta o mesmo jogo** que aparece em fontes diferentes. Dois itens são o mesmo jogo quando têm o mesmo hash, ou a mesma plataforma e o mesmo nome sem tags de região e versão.

![Mesmo jogo em duas fontes](img/15-pesquisa-duas-fontes.png)

**Teclado virtual:**

![Teclado virtual](img/07-teclado-virtual.png)

| Botão | Função |
|---|---|
| A | digita a tecla |
| B | apaga |
| Y | espaço |
| X | maiúsculas/minúsculas |
| START | OK |
| SELECT | cancela |

Para endereços (URL, IP), o teclado ganha uma linha extra com `/ _ ? = & % ~ + # @`.

---

## 9. Capas, screenshots e informações

**De onde vêm as imagens:**

1. **Da própria fonte.** O Homebrew Hub, por exemplo, envia capa e screenshots de cada jogo.
2. **Do [libretro-thumbnails](https://github.com/libretro-thumbnails)**, para ROMs que não trazem imagem (seu Samba, fontes JSON): boxart, tela de título e screenshot.

**Capa pelo nome do arquivo.** Você não precisa renomear sua coleção. Para cada sistema, o RetroHub baixa uma vez a lista de imagens que existem (renovada a cada 30 dias) e escolhe o nome oficial mais parecido com o seu arquivo:

| Seu arquivo | Capa encontrada |
|---|---|
| `Super Mario World (U) [!].smc` | Super Mario World (USA) |
| `zelda a link to the past.smc` | Legend of Zelda, The - A Link to the Past (USA) |
| `Street Fighter 2 Turbo.sfc` | Street Fighter II Turbo (USA) |
| `pokemon red.gb` | Pokemon - Red Version (USA, Europe) |
| `Kirby's Dream Land (E).gb` | Kirby's Dream Land (USA, Europe) |

Como a correspondência funciona:

- entende as regiões nos dois padrões (`(U)`, `(E)`, `(B)` e `(USA)`, `(Europe)`, `(Brazil)`), tags como `[!]`, versões, "The" no fim, II = 2, nomes abreviados e pequenos erros de escrita;
- prefere a região do seu arquivo, depois USA, World e Europe, e evita Beta, Proto e Demo;
- se não encontra um jogo parecido, deixa sem capa em vez de inventar;
- **Arcade não entra**, porque o arquivo tem o nome do romset (`sf2.zip`), não o do jogo.

**Ano, gênero e desenvolvedor** vêm da fonte ou, quando faltam, da [libretro-database](https://github.com/libretro/libretro-database), pelo CRC ou pelo nome.

**Cache:**

- As imagens são reduzidas para até 320 px e guardadas em `~/.cache/retrohub/images`, para não baixar de novo nem ocupar espaço das ROMs.
- O limite é configurável (100, 300 ou 600 MB, padrão 300 MB). Quando enche, as imagens menos usadas saem primeiro.
- Em **Ajustes → Cache de imagens** você vê o uso, muda o limite ou limpa tudo.

![Cache de imagens](img/25-cache-de-imagens.png)

---

## 10. Fontes de jogos

As fontes funcionam como no [Hydra Launcher](https://github.com/hydralauncher/hydra): cada uma é uma lista de jogos com links de download.

![Fontes](img/09-fontes.png)

Cada fonte mostra a situação (Aguardando, Sincronizando com barra de progresso, Atualizada, Erro, Offline, Desativada), quantos jogos tem e quando foi sincronizada.

| Botão | Função |
|---|---|
| **A** | opções da fonte: sincronizar agora (ou cancelar), ativar/desativar, remover, e ver detalhes e erros |
| **X** | adicionar fonte |
| **Y** | sincronizar todas |

![Opções da fonte](img/14-menu-fonte.png)

**Adicionar uma fonte** (**X**):

![Adicionar fonte](img/10-adicionar-fonte.png)

- **Servidor Samba (rede local):** veja a [seção 11](#11-servidor-samba-suas-roms-na-rede).
- **Digitar URL de uma fonte JSON:** uma URL `https://…/fonte.json`.
- **Escolher arquivo .json no cartão:** um arquivo que você copiou para o cartão.
- **Restaurar fontes padrão:** traz o Homebrew Hub de volta, se você removeu.

**Formato da fonte JSON** (igual ao do Hydra, com campos extras opcionais):

```json
{
  "name": "Minha fonte",
  "platform": "gba",
  "downloads": [
    {
      "title": "Meu Jogo (World)",
      "uris": ["https://exemplo.org/meu-jogo.zip"],
      "fileSize": "512 KB",
      "uploadDate": "2026-01-01T00:00:00Z",
      "platform": "gba",
      "hashes": { "crc32": "…", "md5": "…", "sha1": "…" },
      "region": "World"
    }
  ]
}
```

- `title` e `uris` são obrigatórios.
- `platform` aceita o código (`gba`), o nome ("Game Boy Advance") ou apelidos (`genesis`). Se faltar, o RetroHub deduz pela extensão do arquivo.
- Com `hashes`, o download é conferido (veja a [seção 12](#12-downloads)).

**Sincronização:**

- Acontece ao abrir o app (fontes com mais de 24 h), ao adicionar e quando você pede.
- É rápida: no Homebrew Hub os primeiros jogos aparecem em cerca de 1 s e a lista completa leva cerca de 10 s no PC.
- Os jogos vão aparecendo **enquanto** a lista é baixada.
- Se a lista não mudou desde a última vez, ela nem é baixada de novo.

**Tipos de link aceitos para download:** HTTP(S) direto, archive.org (com conferência de checksum pelos dados do próprio archive.org), arquivo local e Samba (`smb://`). Links de páginas de hospedagem (que abrem uma página com botão de download) e torrents não são suportados.

> Adicione apenas fontes de conteúdo que você tem direito de baixar. As fontes padrão do RetroHub têm só conteúdo livre.

---

## 11. Servidor Samba (suas ROMs na rede)

Se você guarda ROMs num PC ou NAS, o RetroHub mostra essa coleção com capas e informações. **Baixar** copia o jogo do servidor para o console.

**Fontes → X → Servidor Samba (rede local):**

![Servidores Samba](img/11-servidores-samba.png)

- **Importar do SMBrowser:** traz os servidores que você já cadastrou no SMBrowser, com usuário e senha (`/roms/smbrowser/servers.conf`).
- **Novo servidor:** abre o formulário abaixo. **Testar conexão** confere antes de salvar.

![Novo servidor](img/12-novo-servidor.png)

| Campo | Exemplo |
|---|---|
| Nome | Meu PC |
| Servidor (IP ou nome) | `192.168.0.10` |
| Compartilhamento/pasta | `Jogos/ROMs` (o compartilhamento, e opcionalmente uma subpasta) |
| Usuário | vazio = convidado |
| Domínio | opcional |
| Senha | fica salva no cartão, como no SMBrowser |
| Forçar SMB1 | só para servidores antigos (o RetroHub também tenta isso sozinho quando o servidor recusa) |

Escolha o servidor e depois **Usar esta pasta como fonte de jogos**:

![Menu do servidor](img/13-menu-servidor.png)

**Como o RetroHub lê o servidor:**

- **A plataforma vem do nome da pasta:** `snes`, `gba`, `Mega Drive`, `Nintendo - Game Boy`, `mame2003-plus`… Também vale a pasta um nível abaixo (ex.: `Nintendo/SNES`). Se o nome da pasta não ajudar, a plataforma vem da extensão do arquivo.
- **Só entra nas pastas de jogos.** Filmes, documentos e backups são pulados, o que importa em servidores grandes.
- **Os jogos aparecem enquanto a leitura acontece**, em lotes.
- **A lista fica salva.** Reabrir o app é instantâneo; o servidor só é relido a cada 24 h ou quando você sincroniza.
- Leia-mes, imagens e saves são ignorados.

**Baixar do Samba:**

- Mostra progresso e velocidade.
- Continua de onde parou se a cópia for interrompida.
- Calcula o SHA1 e instala como qualquer outro download.

Requisito no console: o programa `smbclient`, o mesmo do SMBrowser.

---

## 12. Downloads

![Download em andamento](img/17-downloads-progresso.png)

- Cada download mostra capa, plataforma, fonte, barra de progresso, quanto já baixou, velocidade e tempo restante. Os downloads acontecem **um de cada vez**, numa fila.
- **A** abre as opções do item:

| Situação | Opções |
|---|---|
| Na fila / baixando | Pausar · Cancelar (apaga a parte baixada) |
| Pausado | Retomar · Cancelar |
| Falhou / cancelado | Tentar de novo · Remover da lista |
| Escolha: extrair? | escolher extrair ou manter compactado |
| Baixado | Instalar agora · Apagar arquivo baixado |
| Conflito | Instalar com outro nome · Apagar arquivo baixado |
| Instalado | **Desinstalar** · Remover da lista (o jogo continua instalado) |

![Opções de um download](img/20-menu-download.png)

- **X** limpa da lista os itens instalados ou cancelados.

**Retomada:**

- Se a conexão cair, o RetroHub tenta de novo sozinho, continuando de onde parou quando o servidor permite.
- Se você fechar o app no meio, o download continua na próxima vez que abrir.

**Checksum:**

- CRC32, MD5 e SHA1 são calculados durante o download.
- Se a fonte informa um deles e o arquivo não confere, ele é **descartado** e aparece o aviso.

**Espaço:** o espaço livre é conferido antes de começar e de novo antes de extrair.

**Estabilidade:** os downloads rodam numa thread de prioridade baixa, gravam em blocos e não travam a tela.

---

## 13. Instalação e arquivos compactados

**Instalação automática** (Ajustes, ligada por padrão): quando o download termina, o jogo vai para a pasta da plataforma. ROMs soltas (`.gba`, `.nes`…) são instaladas direto.

![Instalado](img/19-downloads-instalado.png)

**Arquivos compactados nunca são extraídos sem a sua escolha.** A regra é por plataforma, em **Ajustes → Arquivos compactados (.zip/.7z)**:

![Arquivos compactados](img/24-arquivos-compactados.png)

- **Perguntar** (padrão): ao apertar **Baixar** num `.zip`/`.7z`, o RetroHub pergunta.
- **Sempre extrair.**
- **Sempre manter compactado**: só aparece para plataformas que abrem compactados.
- **Arcade** fica sempre compactado, porque o romset precisa do `.zip`.

A tela mostra o que cada plataforma abre segundo o seu EmulationStation. A pergunta traz uma **sugestão** baseada nisso:

![Pergunta ao baixar um compactado](img/16-pergunta-extrair.png)

- Se a plataforma abre `.zip` direto, manter compactado economiza espaço. Extraia se o núcleo que você usa não abrir compactados.
- Se não abre (ex.: PS1, PSP), é preciso extrair.

**Ao extrair:**

| O que vem no compactado | O que o RetroHub faz |
|---|---|
| Um jogo + leia-me/imagens | extrai **só a ROM** |
| Vários arquivos do jogo (`.cue` + `.bin`, `.m3u` + discos) | extrai numa **subpasta** com o nome do jogo |
| Só documentos | recusa e avisa |

Formatos: `.zip`, `.7z` (precisa do `7z` no sistema) e `.gz`. O `.rar` não é extraído. A extração é segura: bloqueia caminhos perigosos (`../`), confere o espaço e só move os arquivos para a pasta final no fim.

**Pasta certa:** se o arquivo é de outra plataforma (um `.gbc` numa lista de Game Boy), ele vai para a pasta dessa plataforma.

**Nunca sobrescreve:**

- Se já existe um arquivo **igual**, conta como "já instalado".
- Se existe um **diferente** com o mesmo nome, vira **Conflito**, e você escolhe "Instalar com outro nome" ou "Apagar arquivo baixado".

**Desinstalar** (Downloads → A num jogo instalado) apaga **só** os arquivos que o RetroHub instalou para aquele jogo. Saves e outros arquivos não são tocados.

---

## 14. Atualizar a biblioteca do EmulationStation

O EmulationStation só vê jogos novos depois de reiniciar. Ao sair do RetroHub depois de instalar algo, ele pergunta:

![Reiniciar o EmulationStation](img/30-reiniciar-es.png)

- **Reiniciar ES:** o RetroHub fecha e o `RetroHub.sh` reinicia o EmulationStation (`sudo systemctl restart emulationstation`). Os jogos novos aparecem na lista.
- **Só sair:** volta ao EmulationStation como estava. Os jogos aparecem na próxima vez que ele reiniciar.

---

## 15. Ajustes

![Ajustes](img/21-ajustes.png)

| Item | Para quê |
|---|---|
| Configurar controle | assistente de botões ([seção 2](#2-primeiro-uso-configurar-o-controle)) |
| Teste de controle | ver sinais crus e ações |
| Informações do sistema | versões, vídeo, RAM, bateria, rede, pastas e controles conectados |
| Pastas de ROMs | ver e ajustar a pasta de cada plataforma |
| Idioma / Language | português ou inglês; troca na hora, sem reiniciar |
| Tema | Matrix, Escuro, Ondas, Neon ([seção 16](#16-temas)) |
| Cache de imagens | uso, limite, limpar |
| Instalação automática | ligada/desligada |
| Arquivos compactados | regra de extração por plataforma |
| Sobre / Sair | versão do app / fechar |

**Pastas de ROMs.** Para cada plataforma, a pasta vem, nesta ordem:

1. da sua escolha manual;
2. do `es_systems.cfg` do EmulationStation;
3. de uma varredura de `/roms` e `/roms2`.

![Pastas de ROMs](img/22-pastas-de-roms.png)

**A** abre os detalhes: pasta, situação, origem, sistema no ES e extensões aceitas. Dali dá para escolher outra pasta, usar uma alternativa encontrada (ex.: Arcade em `fbneo` ou `mame2003-plus`) ou voltar para a detecção automática. **Y** detecta tudo de novo.

![Detalhes da pasta](img/23-detalhes-da-pasta.png)

O RetroHub **só lê** essas pastas. Nada que já existe é criado, movido ou apagado; ele só grava os jogos que você instala.

**Informações do sistema** é útil para diagnóstico. No console, mostra o driver de vídeo (`kmsdrm`), a RAM e o GUID do controle.

![Informações do sistema](img/26-informacoes-do-sistema.png)

---

## 16. Temas

**Ajustes → Tema** troca na hora, sem reiniciar. Os temas foram inspirados nas paletas do [OldBits](https://oldbits.net):

| Matrix (padrão) | Escuro |
|---|---|
| ![Matrix](img/02-explorar.png) | ![Escuro](img/29-tema-escuro.png) |
| **Ondas** | **Neon** |
| ![Ondas](img/29-tema-ondas.png) | ![Neon](img/29-tema-neon.png) |

---

## 17. Solução de problemas

| Problema | O que fazer |
|---|---|
| Os botões não respondem ou estão trocados | **Ajustes → Configurar controle**. Confira em **Teste de controle**. |
| "Sem conexão" / fonte **Offline** | confira o Wi-Fi. Na barra superior deve aparecer **ONLINE**. |
| Erro de TLS/certificado | o relógio do console pode estar errado; acerte a data. |
| Plataforma "pasta não existe" | **Ajustes → Pastas de ROMs → A → Escolher outra pasta…** |
| Baixei, mas o jogo não aparece no EmulationStation | saia do RetroHub e escolha **Reiniciar ES**. |
| "Arquivo .7z, mas o 7-Zip não está instalado" | escolha **Manter compactado** (se a plataforma aceita `.7z`) ou instale o `p7zip`. |
| Samba: "smbclient não está instalado" | abra o SMBrowser uma vez, que ele oferece instalar. |
| Samba: "usuário ou senha incorretos" / "compartilhamento não existe" | edite o servidor e use **Testar conexão**. Espaços e maiúsculas contam no nome do compartilhamento. |
| Um jogo ficou sem capa | o nome do arquivo não lembra nenhum jogo do libretro, ou é Arcade. |
| O app fechou com erro | as últimas linhas aparecem na tela. O log completo fica em `~/.local/share/retrohub/retrohub.log`. |

Para diagnóstico do console, rode **Tools → RetroHub-Probe**. Ele gera `/roms/tools/retrohub-probe.txt` com sistema, Python, SDL2, pastas, rede e controles.

---

## 18. Para desenvolvedores: simulador e testes

O RetroHub roda no Windows numa janela de 1024×768, com o teclado no lugar dos botões. Tudo do simulador fica em `.dev/`, dentro do projeto.

```powershell
.\run-sim.ps1
```

| Tecla | Botão |
|---|---|
| Setas | direcional |
| Enter / Z | A |
| Esc / X / Backspace | B |
| C / V | X / Y |
| Q / E | L1 / R1 |
| Espaço / Tab | START / SELECT |
| F3 | FPS e RAM |

**Testes** (em `tools/`):

| Script | O que testa |
|---|---|
| `make_sim_env.py` | cria um cartão ArkOS de teste em `.dev/sim` |
| `snapshot.py` | percorre as telas e salva capturas |
| `test_downloads.py` | fila, retomada, checksum, espaço e instalação (12 casos) |
| `test_install.py` | extração, conflitos e plataformas (15 casos) |
| `test_sync.py` | velocidade da sincronização (rede real) |
| `test_smb.py` | Samba: leitura do smbclient, SMBrowser e SMB real via `\\localhost\D$` |
| `test_thumbs.py` | capa pelo nome do arquivo (15 nomes reais) |
| `docs_shots.py pt` / `en` | gera as imagens deste tutorial em cada idioma |
| `check_i18n.py` | confere as traduções |
| `package.ps1` | monta a pasta para copiar para `/roms/tools` |

Arquitetura e decisões técnicas: [docs/01-investigacao-e-arquitetura.md](01-investigacao-e-arquitetura.md).

**Tradução:** os textos do app estão em português no código e são traduzidos pelo catálogo `app/retrohub/lang_en.py`. Para um texto novo, envolva-o com `_()` e acrescente a tradução. O `tools/check_i18n.py` mostra o que falta.

**Licença:** [MIT](../LICENSE). Você pode usar, modificar e redistribuir o RetroHub, mantendo o aviso de autoria.
