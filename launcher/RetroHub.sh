#!/bin/bash
# RetroHub - lançador para ArkOS / R4XX-OS.
# Instalação: copie este arquivo e a pasta RetroHub/ para /roms/tools/ (ou /roms2/tools/).
# Abra em: Start > Opções > Tools > RetroHub

TOOLS_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$TOOLS_DIR/RetroHub"
TTY=/dev/tty1

msg() { printf "%s\n" "$*" > "$TTY" 2>/dev/null; }

printf "\033c" > "$TTY" 2>/dev/null
if [ ! -f "$APP_DIR/main.py" ]; then
  msg "RetroHub: pasta $APP_DIR nao encontrada."
  sleep 5; exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
  msg "RetroHub: python3 nao encontrado no sistema."
  sleep 5; exit 1
fi

# Cache e dados ficam na partição do sistema, fora das ROMs.
mkdir -p "$HOME/.local/share/retrohub" "$HOME/.cache/retrohub"
LOG="$HOME/.local/share/retrohub/launcher.log"

# Bytecode compilado vai para o cache (o exFAT de /roms é lento para isso).
export PYTHONPYCACHEPREFIX="$HOME/.cache/retrohub/pycache"

cd "$APP_DIR" || exit 1
python3 "$APP_DIR/main.py" > "$LOG" 2>&1
RC=$?

# O app pediu para atualizar a biblioteca (jogos instalados nesta sessão)
FLAG="$HOME/.local/share/retrohub/restart-es"
if [ -f "$FLAG" ]; then
  rm -f "$FLAG"
  msg "Atualizando a biblioteca: reiniciando o EmulationStation..."
  sudo systemctl restart emulationstation >> "$LOG" 2>&1 || msg "Não foi possível reiniciar o EmulationStation."
fi

if [ $RC -ne 0 ]; then
  msg "RetroHub encerrou com erro ($RC)."
  msg "Log: $HOME/.local/share/retrohub/retrohub.log"
  tail -n 8 "$LOG" > "$TTY" 2>/dev/null
  sleep 6
fi
printf "\033c" > "$TTY" 2>/dev/null
exit 0
