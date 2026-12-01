#!/bin/bash
# RetroHub - sondagem do ambiente (somente leitura).
# Copie este arquivo para /roms/tools/ e execute em: Start > Opcoes > Tools > RetroHub-Probe
# Gera retrohub-probe.txt na mesma pasta do script. Nao altera nenhum arquivo do sistema.

OUT_DIR="$(cd "$(dirname "$0")" && pwd)"
OUT="$OUT_DIR/retrohub-probe.txt"
TTY=/dev/tty1
[ -w "$TTY" ] || TTY=/dev/null

say() { echo "$*" > "$TTY" 2>/dev/null; }
sec() { echo; echo "===== $* ====="; }
run() { echo "\$ $*"; timeout 20 bash -c "$*" 2>&1 | head -n 200; }

printf "\033c" > "$TTY" 2>/dev/null
say "RetroHub - coletando informacoes do sistema..."
say "Aguarde (pode levar ate 1 minuto)."

{
echo "RetroHub probe v1 - $(date -Iseconds 2>/dev/null || date)"
echo "usuario: $(id)"

sec "SISTEMA"
run "uname -a"
run "cat /etc/os-release"
run "ldd --version | head -n1"
run "ls /usr/share/plymouth/themes 2>/dev/null; cat /usr/share/plymouth/themes/text.plymouth 2>/dev/null | head -n 5"
run "ls -la /home"
run "echo HOME=\$HOME"

sec "CPU / RAM / TEMPERATURA"
run "nproc; grep -m1 -i 'model name\|Hardware\|CPU part' /proc/cpuinfo"
run "cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_available_frequencies /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"
run "free -m"
run "cat /sys/class/thermal/thermal_zone0/temp"
run "cat /proc/device-tree/model; echo"

sec "ARMAZENAMENTO"
run "df -hT"
run "lsblk -o NAME,SIZE,FSTYPE,LABEL,MOUNTPOINT"
run "mount | grep -E 'roms|mmcblk|sd[a-z]'"

sec "PASTAS DE ROMS"
for d in /roms /roms2 /storage/roms /mnt/sdcard/roms; do
  [ -d "$d" ] && { echo "--- $d"; ls -1 "$d" | head -n 150; }
done
run "ls -la /roms/tools /roms2/tools 2>/dev/null"

sec "EMULATIONSTATION"
for f in /etc/emulationstation/es_systems.cfg /home/ark/.emulationstation/es_systems.cfg /home/*/.emulationstation/custom_systems/es_systems.cfg; do
  [ -f "$f" ] && { echo "--- $f ($(wc -c < "$f") bytes)";
    grep -E '<name>|<fullname>|<path>|<extension>|<platform>' "$f" | sed 's/^[ \t]*//'; }
done
run "ls -la /usr/bin/emulationstation* /opt/emulationstation* 2>/dev/null"
run "systemctl list-units --type=service --no-pager | grep -i -E 'emulation|samba|smbd|ssh|network|wifi'"
run "ps -eo pid,rss,comm --sort=-rss | head -n 15"

sec "PYTHON"
for p in python3 python3.6 python3.7 python3.8 python3.9 python3.10 python3.11 python; do
  command -v $p >/dev/null 2>&1 && echo "$p -> $(command -v $p) : $($p --version 2>&1)"
done
if command -v python3 >/dev/null 2>&1; then
python3 - <<'PY' 2>&1
import sys, importlib
print("python", sys.version.replace("\n", " "))
for m in ["ssl","sqlite3","zipfile","gzip","lzma","bz2","zlib","hashlib","ctypes","json","threading","urllib.request","http.client","xml.etree.ElementTree","sdl2","pygame","PIL","requests","certifi","py7zr"]:
    try:
        mod = importlib.import_module(m)
        v = getattr(mod, "__version__", getattr(mod, "version", ""))
        print("  OK  ", m, v if isinstance(v, str) else "")
    except Exception as e:
        print("  --  ", m, type(e).__name__, e)
try:
    import ssl; print("openssl:", ssl.OPENSSL_VERSION); print("cafile:", ssl.get_default_verify_paths())
except Exception as e: print("ssl erro", e)
try:
    import sqlite3; print("sqlite:", sqlite3.sqlite_version)
except Exception as e: print("sqlite erro", e)
import ctypes.util
for lib in ["SDL2","SDL2_image","SDL2_ttf","SDL2_mixer","SDL2_gfx","curl","archive","freetype","png","jpeg","webp","EGL","GLESv2","mali","drm"]:
    print("  lib", lib, "->", ctypes.util.find_library(lib))
PY
fi

sec "BIBLIOTECAS NATIVAS"
run "ldconfig -p | grep -i -E 'libSDL2|libcurl|libarchive|libfreetype|libpng|libjpeg|libwebp|libmali|libEGL|libGLESv2|libdrm|libssl|libcrypto' | sort"
run "ls -la /usr/lib/aarch64-linux-gnu/libSDL2* /usr/local/lib/libSDL2* 2>/dev/null"
run "strings \$(ldconfig -p | grep -m1 'libSDL2-2.0.so.0 ' | awk '{print \$NF}') 2>/dev/null | grep -i -E 'kmsdrm|^2\.[0-9]+\.[0-9]+$' | head -n 10"

sec "UTILITARIOS"
for b in 7z 7za 7zr unzip unrar zip gzip xz tar curl wget aria2c sqlite3 dialog fbset gptokeyb oga_controls sdl2imgshow ffmpeg convert; do
  printf "%-12s %s\n" "$b" "$(command -v $b 2>/dev/null || echo '-')"
done
run "find /opt /usr/local/bin /roms/ports /roms/tools /roms2/ports -maxdepth 3 -iname '*gptokeyb*' 2>/dev/null | head"
run "ls -d /roms/ports/PortMaster /roms2/ports/PortMaster /roms/tools/PortMaster 2>/dev/null"

sec "VIDEO / ENTRADA"
run "cat /sys/class/graphics/fb0/virtual_size /sys/class/graphics/fb0/bits_per_pixel"
run "ls -la /dev/dri /dev/fb* /dev/input"
run "cat /proc/bus/input/devices"
run "cat /sys/class/power_supply/battery/capacity /sys/class/power_supply/battery/status 2>/dev/null"

sec "FONTES TTF"
run "find /usr/share/fonts /etc/emulationstation/themes -maxdepth 4 -iname '*.ttf' 2>/dev/null | head -n 30"

sec "RETROARCH / CORES"
run "ls /home/ark/.config/retroarch/cores 2>/dev/null | head -n 120"
run "ls /opt 2>/dev/null"

sec "REDE"
run "ip -brief addr"
run "cat /etc/resolv.conf"
if command -v python3 >/dev/null 2>&1; then
python3 - <<'PY' 2>&1
import urllib.request, ssl, time
for url in ["https://thumbnails.libretro.com/",
            "https://raw.githubusercontent.com/libretro/libretro-database/master/README.md",
            "https://archive.org/",
            "https://hh.gbdev.io/api/homebrew",
            "https://www.screenscraper.fr/"]:
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "RetroHub-probe/1"}), timeout=15)
        print("  OK  %s -> %s em %.2fs, Accept-Ranges=%s" % (url, r.status, time.time()-t, r.headers.get("Accept-Ranges")))
    except Exception as e:
        print("  ERRO %s -> %s: %s" % (url, type(e).__name__, e))
PY
fi

sec "FIM"
} > "$OUT" 2>&1

sync
say ""
say "Pronto! Relatorio salvo em:"
say "$OUT"
sleep 4
printf "\033c" > "$TTY" 2>/dev/null
exit 0
