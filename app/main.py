#!/usr/bin/env python3
"""Ponto de entrada do RetroHub.

No console é chamado pelo RetroHub.sh (em /roms/tools). No PC é chamado pelo
run-sim.ps1, que liga o modo simulador.
"""
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(APP_DIR, "vendor"))
sys.path.insert(0, APP_DIR)

if sys.version_info < (3, 6):
    sys.stderr.write("RetroHub precisa de Python 3.6 ou superior.\n")
    sys.exit(1)

from retrohub.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(APP_DIR))
