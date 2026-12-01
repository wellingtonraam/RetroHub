# RetroHub Tutorial

🌐 [Português](TUTORIAL.md) · **English**

RetroHub is a retro game "store" that runs **right on the handheld** (R36H/R46H with R4XX-OS or ArkOS, 1024×768 screen). You search, see the cover and details, download, and install the game into the right folder, with no computer needed.

> The screenshots in this tutorial were taken in RetroHub's Windows simulator (that is why the **SIMULATOR** badge shows at the top). The screens are the same on the console. The games shown are free homebrew from [Homebrew Hub](https://hh.gbdev.io).

## Contents

1. [Installing on the console](#1-installing-on-the-console)
2. [First run: controller setup](#2-first-run-controller-setup)
3. [Buttons and shortcuts](#3-buttons-and-shortcuts)
4. [Home](#4-home)
5. [Explore](#5-explore)
6. [Game page](#6-game-page)
7. [Full-screen images](#7-full-screen-images)
8. [Search and on-screen keyboard](#8-search-and-on-screen-keyboard)
9. [Covers, screenshots and details](#9-covers-screenshots-and-details)
10. [Game sources](#10-game-sources)
11. [Samba server (your ROMs on the network)](#11-samba-server-your-roms-on-the-network)
12. [Downloads](#12-downloads)
13. [Installation and compressed files](#13-installation-and-compressed-files)
14. [Refreshing the EmulationStation library](#14-refreshing-the-emulationstation-library)
15. [Settings](#15-settings)
16. [Themes](#16-themes)
17. [Troubleshooting](#17-troubleshooting)
18. [For developers: simulator and tests](#18-for-developers-simulator-and-tests)

---

## 1. Installing on the console

**What you need:**

- A handheld with **R4XX-OS or ArkOS** and Wi-Fi.
- Python 3 and SDL2. Both already ship with the system, because EmulationStation and PortMaster use them. Nothing gets installed on the system.
- Optional:
  - `smbclient`, to use a Samba server ([SMBrowser](https://github.com/wellingtonraam/SMBrowser) can install it);
  - `7z`, to extract `.7z` files.

**Step by step:**

1. On the PC, build the package with `tools\package.ps1` (or download this repository). The `.dev\dist\tools` folder will contain:
   - `RetroHub.sh`, the launcher;
   - `RetroHub/`, the app;
   - `RetroHub-Probe.sh`, the optional probe.
2. Copy those items to **`/roms/tools/`** on the console (or `/roms2/tools/` if you use two SD cards). You can use the SD card on the PC, Samba or SMBrowser.
3. In EmulationStation, open **Start → Options → Tools → RetroHub**.

On the first run, RetroHub:

- asks for the language (English or Portuguese), which you can change later in **Settings → Idioma / Language**;

  ![Language selection](img/en/31-idioma.png)

- detects the ROM folders from `es_systems.cfg`;
- adds the **Homebrew Hub** source, with more than 1,200 free GB, GBC, GBA and NES games, and starts syncing in the background. Games start showing up within seconds.

**Where RetroHub keeps things** (everything outside the ROM partition, except installed games):

| What | Where |
|---|---|
| Settings, database, log | `~/.local/share/retrohub/` |
| Cover and image cache | `~/.cache/retrohub/images/` |
| Downloads in progress | `<ROM root>/.retrohub/downloads/` (hidden folder, ignored by EmulationStation) |
| Installed games | in the platform folder (e.g. `/roms/gba/`) |

---

## 2. First run: controller setup

Many R36 handhelds use a controller that SDL does not know (the "GO-Super Gamepad"). If that is your case, the **Controller setup** wizard opens by itself on the first run. It is also available in **Settings → Controller setup**.

![Controller setup](img/en/27-configurar-controle.png)

1. Press the button the screen asks for: **up, down, left, right, A, B, X, Y, L1, R1, SELECT and START**.
2. Then come the **optional** steps: left stick up, left stick right, L2 and R2. Press **START** to skip any of them.
3. Done: the mapping is saved for that controller.

Details:

- The wizard reads the controller's raw input, so it works with buttons, the D-pad (hat) and axes.
- If you press a button that is already used, it warns you and asks for another one.
- The analog stick is learned in the right direction, even if your handheld's axis is inverted.

**Controller test** (Settings) shows the controller's raw input on the left and the action RetroHub understood on the right. Use it to check the mapping. To leave, press **B twice**.

![Controller test](img/en/28-teste-de-controle.png)

---

## 3. Buttons and shortcuts

| Button | What it does |
|---|---|
| **D-pad / stick** | navigate (hold to repeat) |
| **A** | confirm / open |
| **B** | back (on the Home tab: quit) |
| **X** | search (Search) · add (Sources) · clear finished (Downloads) |
| **Y** | the screen's extra action: sort, sync, description, clear search |
| **L1 / R1** | switch tabs |
| **SELECT** (tap and release) | show the game's images full screen (Explore and game page) |
| **SELECT + START** | quit RetroHub |
| **SELECT + R1** | show/hide FPS and RAM usage |

The bar at the bottom of each screen always shows the buttons that work there.

---

## 4. Home

![Home](img/en/01-inicio.png)

- **Featured:** a game with cover, background image, developer, year and summary. Switch with **left/right**; it also changes by itself every 8 s. The selection changes every day.
- **Recently added:** the newest games from all sources. **A** opens the game.
- **Your console:** the 12 platforms and whether their folder was found. **A** opens **ROM folders**.
- The top bar shows the clock, battery, network (ONLINE/OFFLINE) and, while downloading, **DOWNLOADING n%**.

---

## 5. Explore

The whole catalog as a grid of covers.

![Explore](img/en/02-explorar.png)

- **Platform** (first row): All, NES, SNES, GB, GBC, GBA, NDS, N64, MD, SMS, PS1, PSP and Arcade.
- **Genre** (second row): the most common genres for that platform, such as Puzzle, Action, Adventure and RPG.
- **Y** switches the order: **Recent** or **A–Z**.
- **A** opens the game. **SELECT** shows its images full screen without opening the page.
- Move up with the D-pad to the filter rows and use **left/right** to change them.

![Explore with filters](img/en/03-explorar-filtros.png)

---

## 6. Game page

![Game page](img/en/04-pagina-do-jogo.png)

- **Background:** the current screenshot, darkened.
- **Cover and details:** platform, developer, year, genre, type and license, when the source provides them.
- **Description summary.** **Y** opens the full description:

  ![Full description](img/en/06-descricao.png)

- **Gallery:** **left/right** (or L1/R1) switch images. **SELECT** opens them full screen.
- **Download options:** when the same game exists in more than one source, each one shows up as an option (in the example, Homebrew Hub and your Samba server). Each option shows the source, file name, region, real size (checked on the server), date and whether it has a checksum.
  - **A** downloads the selected option.
  - After downloading, the option shows its state: *Queued, Downloading 45%, Installed…*

![Installed game](img/en/18-jogo-instalado.png)

---

## 7. Full-screen images

In **Explore** or on the **game page**, tap and release **SELECT**.

![Full-screen image](img/en/05-imagem-tela-cheia.png)

- **Left/right** (or L1/R1) go through the images: cover, title screen and screenshots. The counter shows "1 / 5".
- **B**, **A** or **SELECT** close the viewer.
- The viewer opens when you **release** SELECT on its own, so SELECT+START and SELECT+R1 keep working.

---

## 8. Search and on-screen keyboard

![Search](img/en/08-pesquisa.png)

- **A** (or **X**) opens the on-screen keyboard. **Y** clears the search.
- Below the field, filter by platform with **left/right**.
- With nothing typed, the list shows the **recently added** games.
- Search is **unified**: it looks in all active sources at once and **merges the same game** that appears in different sources. Two items are the same game when they have the same hash, or the same platform and the same name without region and version tags.

![Same game from two sources](img/en/15-pesquisa-duas-fontes.png)

**On-screen keyboard:**

![On-screen keyboard](img/en/07-teclado-virtual.png)

| Button | Function |
|---|---|
| A | type the key |
| B | delete |
| Y | space |
| X | upper/lower case |
| START | OK |
| SELECT | cancel |

For addresses (URL, IP), the keyboard gets an extra row with `/ _ ? = & % ~ + # @`.

---

## 9. Covers, screenshots and details

**Where images come from:**

1. **From the source itself.** Homebrew Hub, for example, sends a cover and screenshots for each game.
2. **From [libretro-thumbnails](https://github.com/libretro-thumbnails)**, for ROMs that come without images (your Samba server, JSON sources): boxart, title screen and screenshot.

**Cover from the file name.** You do not need to rename your collection. For each system, RetroHub downloads once the list of images that exist (refreshed every 30 days) and picks the official name closest to your file:

| Your file | Cover found |
|---|---|
| `Super Mario World (U) [!].smc` | Super Mario World (USA) |
| `zelda a link to the past.smc` | Legend of Zelda, The - A Link to the Past (USA) |
| `Street Fighter 2 Turbo.sfc` | Street Fighter II Turbo (USA) |
| `pokemon red.gb` | Pokemon - Red Version (USA, Europe) |
| `Kirby's Dream Land (E).gb` | Kirby's Dream Land (USA, Europe) |

How matching works:

- it understands regions in both naming styles (`(U)`, `(E)`, `(B)` and `(USA)`, `(Europe)`, `(Brazil)`), tags like `[!]`, versions, a trailing "The", II = 2, short names and small typos;
- it prefers your file's region, then USA, World and Europe, and avoids Beta, Proto and Demo;
- if no similar game is found, it leaves the cover empty instead of guessing;
- **Arcade is not covered**, because the file has the romset name (`sf2.zip`), not the game name.

**Year, genre and developer** come from the source or, when missing, from [libretro-database](https://github.com/libretro/libretro-database), by CRC or name.

**Cache:**

- Images are shrunk to at most 320 px and stored in `~/.cache/retrohub/images`, so they are not downloaded again and do not take ROM space.
- The limit is configurable (100, 300 or 600 MB, 300 MB by default). When it fills up, the least used images go first.
- **Settings → Image cache** shows the usage, changes the limit or clears everything.

![Image cache](img/en/25-cache-de-imagens.png)

---

## 10. Game sources

Sources work like in [Hydra Launcher](https://github.com/hydralauncher/hydra): each one is a list of games with download links.

![Sources](img/en/09-fontes.png)

Each source shows its status (Waiting, Syncing with a progress bar, Up to date, Error, Offline, Disabled), how many games it has and when it was last synced.

| Button | Function |
|---|---|
| **A** | source options: sync now (or cancel), enable/disable, remove, and see details and errors |
| **X** | add a source |
| **Y** | sync all |

![Source options](img/en/14-menu-fonte.png)

**Adding a source** (**X**):

![Add source](img/en/10-adicionar-fonte.png)

- **Samba server (local network):** see [section 11](#11-samba-server-your-roms-on-the-network).
- **Type the URL of a JSON source:** a `https://…/source.json` URL.
- **Choose a .json file on the SD card:** a file you copied to the SD card.
- **Restore default sources:** brings Homebrew Hub back if you removed it.

**JSON source format** (same as Hydra's, with optional extra fields):

```json
{
  "name": "My source",
  "platform": "gba",
  "downloads": [
    {
      "title": "My Game (World)",
      "uris": ["https://example.org/my-game.zip"],
      "fileSize": "512 KB",
      "uploadDate": "2026-01-01T00:00:00Z",
      "platform": "gba",
      "hashes": { "crc32": "…", "md5": "…", "sha1": "…" },
      "region": "World"
    }
  ]
}
```

- `title` and `uris` are required.
- `platform` accepts the code (`gba`), the name ("Game Boy Advance") or aliases (`genesis`). If it is missing, RetroHub infers it from the file extension.
- With `hashes`, the download is verified (see [section 12](#12-downloads)).

**Syncing:**

- Happens when the app opens (sources older than 24 h), when you add a source and when you ask.
- It is fast: with Homebrew Hub, the first games show up in about 1 s and the full list takes about 10 s on a PC.
- Games keep showing up **while** the list downloads.
- If the list has not changed since last time, it is not downloaded again.

**Accepted download links:** direct HTTP(S), archive.org (checksums verified with archive.org's own data), local files and Samba (`smb://`). Links to file-hosting pages (which open a page with a download button) and torrents are not supported.

> Only add sources with content you are allowed to download. RetroHub's default sources only include free content.

---

## 11. Samba server (your ROMs on the network)

If you keep ROMs on a PC or NAS, RetroHub shows that collection with covers and details. **Download** copies the game from the server to the console.

**Sources → X → Samba server (local network):**

![Samba servers](img/en/11-servidores-samba.png)

- **Import from SMBrowser:** brings in the servers you already registered in SMBrowser, with user and password (`/roms/smbrowser/servers.conf`).
- **New server:** opens the form below. **Test connection** checks it before saving.

![New server](img/en/12-novo-servidor.png)

| Field | Example |
|---|---|
| Name | My PC |
| Server (IP or name) | `192.168.0.10` |
| Share/folder | `Games/ROMs` (the share, and optionally a subfolder) |
| User | empty = guest |
| Domain | optional |
| Password | saved on the SD card, like SMBrowser does |
| Force SMB1 | only for old servers (RetroHub also tries it by itself when the server refuses) |

Pick the server and then **Use this folder as a game source**:

![Server menu](img/en/13-menu-servidor.png)

**How RetroHub reads the server:**

- **The platform comes from the folder name:** `snes`, `gba`, `Mega Drive`, `Nintendo - Game Boy`, `mame2003-plus`… A folder one level down also works (e.g. `Nintendo/SNES`). If the folder name does not help, the platform comes from the file extension.
- **It only enters game folders.** Movies, documents and backups are skipped, which matters on big servers.
- **Games show up while reading**, in batches.
- **The list is saved.** Reopening the app is instant; the server is only read again every 24 h or when you sync.
- Readme files, images and saves are ignored.

**Downloading from Samba:**

- Shows progress and speed.
- Continues where it stopped if the copy is interrupted.
- Computes the SHA1 and installs like any other download.

Console requirement: the `smbclient` program, the same one SMBrowser uses.

---

## 12. Downloads

![Download in progress](img/en/17-downloads-progresso.png)

- Each download shows the cover, platform, source, progress bar, how much was downloaded, speed and time left. Downloads run **one at a time**, in a queue.
- **A** opens the item's options:

| State | Options |
|---|---|
| Queued / downloading | Pause · Cancel (deletes the downloaded part) |
| Paused | Resume · Cancel |
| Failed / canceled | Try again · Remove from list |
| Choose: extract? | choose extract or keep compressed |
| Downloaded | Install now · Delete downloaded file |
| Conflict | Install with another name · Delete downloaded file |
| Installed | **Uninstall** · Remove from list (the game stays installed) |

![Download options](img/en/20-menu-download.png)

- **X** clears installed or canceled items from the list.

**Resume:**

- If the connection drops, RetroHub retries by itself, continuing where it stopped when the server allows it.
- If you close the app in the middle, the download continues the next time you open it.

**Checksum:**

- CRC32, MD5 and SHA1 are computed while downloading.
- If the source provides one of them and the file does not match, the file is **discarded** and a warning is shown.

**Space:** free space is checked before starting and again before extracting.

**Stability:** downloads run on a low-priority thread, write in blocks and do not freeze the screen.

---

## 13. Installation and compressed files

**Automatic install** (Settings, on by default): when the download finishes, the game goes to the platform folder. Loose ROMs (`.gba`, `.nes`…) are installed directly.

![Installed](img/en/19-downloads-instalado.png)

**Compressed files are never extracted without your choice.** The rule is per platform, in **Settings → Compressed files (.zip/.7z)**:

![Compressed files](img/en/24-arquivos-compactados.png)

- **Ask** (default): when you press **Download** on a `.zip`/`.7z`, RetroHub asks.
- **Always extract.**
- **Always keep compressed**: only shown for platforms that open compressed files.
- **Arcade** always stays compressed, because the romset needs the `.zip`.

The screen shows what each platform opens according to your EmulationStation. The question includes a **suggestion** based on that:

![Question when downloading a compressed file](img/en/16-pergunta-extrair.png)

- If the platform opens `.zip` directly, keeping it compressed saves space. Extract it if the core you use does not open compressed files.
- If it does not (e.g. PS1, PSP), it must be extracted.

**When extracting:**

| What the compressed file contains | What RetroHub does |
|---|---|
| One game + readme/images | extracts **only the ROM** |
| Several game files (`.cue` + `.bin`, `.m3u` + discs) | extracts into a **subfolder** named after the game |
| Only documents | refuses and warns |

Formats: `.zip`, `.7z` (needs `7z` on the system) and `.gz`. `.rar` is not extracted. Extraction is safe: it blocks dangerous paths (`../`), checks the space, and only moves the files to the final folder at the end.

**Right folder:** if the file belongs to another platform (a `.gbc` in a Game Boy list), it goes to that platform's folder.

**Never overwrites:**

- If an **identical** file already exists, it counts as "already installed".
- If a **different** file with the same name exists, it becomes a **Conflict**, and you choose "Install with another name" or "Delete downloaded file".

**Uninstall** (Downloads → A on an installed game) deletes **only** the files RetroHub installed for that game. Saves and other files are not touched.

---

## 14. Refreshing the EmulationStation library

EmulationStation only sees new games after a restart. When you quit RetroHub after installing something, it asks:

![Restart EmulationStation](img/en/30-reiniciar-es.png)

- **Restart ES:** RetroHub closes and `RetroHub.sh` restarts EmulationStation (`sudo systemctl restart emulationstation`). The new games show up in the list.
- **Just quit:** goes back to EmulationStation as it was. The games will show up the next time it restarts.

---

## 15. Settings

![Settings](img/en/21-ajustes.png)

| Item | What for |
|---|---|
| Controller setup | button wizard ([section 2](#2-first-run-controller-setup)) |
| Controller test | see raw input and actions |
| System information | versions, video, RAM, battery, network, folders and connected controllers |
| ROM folders | see and adjust each platform's folder |
| Idioma / Language | English or Portuguese; switches immediately, no restart |
| Theme | Matrix, Dark, Waves, Neon ([section 16](#16-themes)) |
| Image cache | usage, limit, clear |
| Automatic install | on/off |
| Compressed files | extraction rule per platform |
| About / Quit | app version / close |

**ROM folders.** For each platform, the folder comes from, in this order:

1. your manual choice;
2. EmulationStation's `es_systems.cfg`;
3. a scan of `/roms` and `/roms2`.

![ROM folders](img/en/22-pastas-de-roms.png)

**A** opens the details: folder, status, origin, ES system and accepted extensions. From there you can choose another folder, use an alternative that was found (e.g. Arcade in `fbneo` or `mame2003-plus`) or go back to automatic detection. **Y** detects everything again.

![Folder details](img/en/23-detalhes-da-pasta.png)

RetroHub **only reads** these folders. Nothing that already exists is created, moved or deleted; it only writes the games you install.

**System information** is useful for troubleshooting. On the console, it shows the video driver (`kmsdrm`), RAM and the controller GUID.

![System information](img/en/26-informacoes-do-sistema.png)

---

## 16. Themes

**Settings → Theme** switches immediately, no restart. The themes are inspired by [OldBits](https://oldbits.net)'s palettes:

| Matrix (default) | Dark |
|---|---|
| ![Matrix](img/en/02-explorar.png) | ![Dark](img/en/29-tema-escuro.png) |
| **Waves** | **Neon** |
| ![Waves](img/en/29-tema-ondas.png) | ![Neon](img/en/29-tema-neon.png) |

---

## 17. Troubleshooting

| Problem | What to do |
|---|---|
| Buttons do not respond or are swapped | **Settings → Controller setup**. Check it in **Controller test**. |
| "No connection" / source **Offline** | check the Wi-Fi. The top bar should show **ONLINE**. |
| TLS/certificate error | the console clock may be wrong; set the date. |
| Platform shows "folder does not exist" | **Settings → ROM folders → A → Choose another folder…** |
| Downloaded, but the game is not in EmulationStation | quit RetroHub and choose **Restart ES**. |
| "This is a .7z file, but 7-Zip is not installed" | choose **Keep compressed** (if the platform accepts `.7z`) or install `p7zip`. |
| Samba: "smbclient is not installed" | open SMBrowser once; it offers to install it. |
| Samba: "wrong user or password" / "share does not exist" | edit the server and use **Test connection**. Spaces and capitals matter in the share name. |
| A game has no cover | the file name does not resemble any libretro game, or it is Arcade. |
| The app closed with an error | the last lines show on screen. The full log is at `~/.local/share/retrohub/retrohub.log`. |

For a console diagnosis, run **Tools → RetroHub-Probe**. It creates `/roms/tools/retrohub-probe.txt` with system, Python, SDL2, folders, network and controller information.

---

## 18. For developers: simulator and tests

RetroHub runs on Windows in a 1024×768 window, with the keyboard standing in for the buttons. Everything the simulator creates stays in `.dev/`, inside the project.

```powershell
.\run-sim.ps1
```

| Key | Button |
|---|---|
| Arrows | D-pad |
| Enter / Z | A |
| Esc / X / Backspace | B |
| C / V | X / Y |
| Q / E | L1 / R1 |
| Space / Tab | START / SELECT |
| F3 | FPS and RAM |

**Tests** (in `tools/`):

| Script | What it tests |
|---|---|
| `make_sim_env.py` | creates a test ArkOS card in `.dev/sim` |
| `snapshot.py` | walks through the screens and saves captures |
| `test_downloads.py` | queue, resume, checksum, space and install (12 cases) |
| `test_install.py` | extraction, conflicts and platforms (15 cases) |
| `test_sync.py` | sync speed (real network) |
| `test_smb.py` | Samba: smbclient output parsing, SMBrowser import and real SMB via `\\localhost\D$` |
| `test_thumbs.py` | cover from file name (15 real names) |
| `docs_shots.py pt` / `en` | generates this tutorial's images in each language |
| `check_i18n.py` | checks the translations |
| `package.ps1` | builds the folder to copy to `/roms/tools` |

Architecture and technical decisions (Portuguese): [docs/01-investigacao-e-arquitetura.md](01-investigacao-e-arquitetura.md).

**Translation:** the app's strings are written in Portuguese in the code and translated by the `app/retrohub/lang_en.py` catalog. For a new string, wrap it in `_()` and add the translation. `tools/check_i18n.py` shows what is missing.

**License:** [MIT](../LICENSE). You may use, modify and redistribute RetroHub, keeping the copyright notice.
