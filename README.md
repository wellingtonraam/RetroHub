# RetroHub

🌐 [Português](README.pt-BR.md) · **English**

A retro game discovery, download and install hub that runs **right on the handheld**: R36H/R46H with R4XX-OS or ArkOS (RK3326, 1024×768). Think of it as a Hydra-style retro game "store" with the OldBits look. The app is available in **English and Portuguese**.

![RetroHub - Home](docs/img/en/01-inicio.png)

| Explore | Game page |
|---|---|
| ![Explore](docs/img/en/02-explorar.png) | ![Game page](docs/img/en/04-pagina-do-jogo.png) |
| **Downloads** | **Samba server** |
| ![Downloads](docs/img/en/17-downloads-progresso.png) | ![Samba](docs/img/en/11-servidores-samba.png) |

### 👉 [Full tutorial with screenshots](docs/TUTORIAL.en.md)

What RetroHub does:

- **Catalog with covers**, platform and genre filters, featured and recently added games, full-screen images.
- **Hydra-style sources:** JSON lists, Homebrew Hub (1,200+ free homebrew games) and **your Samba server**. Unified search merges the same game from different sources.
- **Covers and screenshots from the file name**, even for non-standard names (`Super Mario World (U) [!].smc`).
- **Downloads** with queue, progress, pause, resume and checksum.
- **Installation** into the right folder, never overwriting, with uninstall. You choose, per platform, whether compressed files are extracted.
- **Controls**: button mapping wizard, on-screen keyboard, themes, English/Portuguese and EmulationStation library refresh.

**Quick install:** copy `RetroHub.sh` and the `RetroHub/` folder (built by `tools/package.ps1`) to `/roms/tools/` and open **Start → Options → Tools → RetroHub**. Pick your language on first run. Details in the [tutorial](docs/TUTORIAL.en.md#1-installing-on-the-console).

> The default sources only include freely distributable content. Only add sources with content you are allowed to download.

**License:** [MIT](LICENSE). You may use, modify and redistribute it, keeping the copyright notice. Third-party components (PySDL2 and the fonts) keep their own licenses.

---

## Technical documentation

- Architecture and research notes (Portuguese): [docs/01-investigacao-e-arquitetura.md](docs/01-investigacao-e-arquitetura.md)
- Stack: Python 3 (≥ 3.6) + SDL2 through vendored PySDL2 (`app/vendor/sdl2`). Nothing gets installed on the system.

### Layout

```
app/                 → goes to /roms/tools/RetroHub/ on the console
  main.py
  retrohub/          app code
    lang_en.py       English translation catalog
  vendor/sdl2/       PySDL2 binding (pure Python, license in vendor/)
  assets/fonts/      Chakra Petch and Press Start 2P (OFL)
launcher/RetroHub.sh → goes to /roms/tools/RetroHub.sh
tools/               simulator, tests, screenshots, packaging and console probe
docs/                tutorial (PT/EN), architecture and images
run-sim.ps1          Windows simulator
.dev/                local environment (venv, caches, simulator data) — do not ship
```

### Simulator (Windows)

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

USB/Bluetooth game controllers also work on the PC. Simulator data lives in `.dev/sim/`.

| Command | Purpose |
|---|---|
| `tools\make_sim_env.py --reset` | creates a test ArkOS card in `.dev/sim` |
| `tools\snapshot.py` | walks through the screens and saves captures to `.dev/snapshots/` |
| `tools\test_downloads.py` · `test_install.py` · `test_smb.py` · `test_sync.py` · `test_thumbs.py` | automated tests |
| `tools\check_i18n.py` | checks that every app string has an English translation |
| `tools\docs_shots.py pt` · `docs_shots.py en` | generates the tutorial images in each language |
| `tools\package.ps1` | builds the folder to copy to `/roms/tools` |

### Languages

The code is written in Portuguese, and the `app/retrohub/lang_en.py` catalog translates it to English.

- Every string drawn on screen goes through the translation.
- Strings with variable values use `_("%d jogos") % n` or `plural(n, "%d jogo", "%d jogos")`.
- The language is picked on first run and changes in **Settings → Idioma / Language** without restarting.
- To add a string, wrap it in `_()` and add its translation to the catalog. `tools/check_i18n.py` lists anything missing.

### Sources and search

- A source is a URL (or a `.json` file on the SD card) in Hydra's format: `{"name": ..., "downloads": [{"title", "uris", "fileSize", "uploadDate"}]}`. Each item may also have `platform`, `hashes` (`crc32`/`md5`/`sha1`), `region` and `id`.
- The default source is **Homebrew Hub** (hh.gbdev.io), with free GB/GBC/GBA/NES homebrew. Commercial entries, ROM hacks and entries whose author disabled downloads are skipped.
- Syncing is fast:
  - pages are fetched in parallel over 4 keep-alive connections;
  - items are saved in batches, so the first games show up in about 1 s and the full list takes about 10 s on a PC;
  - it uses conditional GET (ETag/Last-Modified) and incremental sync.
- Search merges the same game across sources, by hash or by platform plus normalized title.

### Samba server

- Sources → Add → Samba server: register a server or import it from **SMBrowser** (`/roms/smbrowser/servers.conf`).
- Listing is streamed and only enters platform folders. The platform comes from the folder name or the file extension.
- "Download" copies the game to the console with progress and resume (`reget`).
- On the console it uses `smbclient`, with credentials in a temporary file with mode 600. On the simulator it uses Windows UNC paths.

### Covers and catalog

- Images come from the source itself or from `libretro-thumbnails`, using the official name **closest to the file name**. Matching understands GoodTools and No-Intro regions, `[!]`, versions, a trailing "The", II = 2, short names and small typos. The index is downloaded once per system.
- Year, genre and developer come from `libretro-database/metadat`, by CRC or by name.
- The cache lives in `~/.cache/retrohub/images`: images up to 320 px, a 100, 300 or 600 MB limit, LRU eviction and up to 64 textures in memory.

### Downloads and installation

- The queue is persistent, with HTTP Range resume (If-Range/ETag) and automatic retries when the network drops.
- CRC32, MD5 and SHA1 are computed while downloading and checked against the source's values.
- Free space is checked before starting.
- Downloaded files stay in `<ROM root>/.retrohub/downloads/` until they are installed.
- **Compressed files are never extracted without your choice:** the rule is per platform (Ask, Always extract or Always keep compressed), and Arcade always stays compressed.
- **When extracting:** a single game extracts only the ROM; several files go into a subfolder. Extraction blocks `../` and never overwrites, raising a conflict for you to decide instead. Uninstall deletes only what RetroHub installed.
- On exit, the app offers to restart EmulationStation (`sudo systemctl restart emulationstation`, run by `RetroHub.sh`).

### ROM folders

For each platform, the folder comes from, in this order:

1. your manual choice in Settings;
2. `es_systems.cfg` (`~/.emulationstation/`, then `/etc/emulationstation/`);
3. a scan of `/roms` and `/roms2`.

RetroHub only reads these folders: nothing that already exists is created, moved or deleted.

### Where data lives on the console

| What | Where |
|---|---|
| Settings, database, log | `~/.local/share/retrohub/` |
| Image cache | `~/.cache/retrohub/images/` |
| Downloads in progress | `<ROM root>/.retrohub/downloads/` |

Global shortcuts: **SELECT + START** quits, **SELECT + R1** shows FPS and RAM.
