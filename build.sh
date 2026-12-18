#!/bin/sh
# Regenera a fita (WAV+CAS) a partir do fonte BASIC.
# Uso: ./build.sh   (gera organize-colecoes-mc1000.wav/.cas nesta pasta)
set -e
cd "$(dirname "$0")"
python3 ferramentas/bas2tape.py organize-colecoes.bas --name COLEC --out organize-colecoes-mc1000
