#!/usr/bin/env python3
"""Sobe o programa no emulador Z80 com a ROM A e mostra a tela.
Uso: python3 teste_programa.py   (requer o pacote z80 e a ROM A
em ~/workspace/your_files/mc1000a-coluna-sem-usr.zip)
Nao prova a carga da fita no MAME4droid."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import Sim
s = Sim()
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        '..', 'organize-colecoes.bas')).read()
print('tokenizado:', s.load_basic(src), 'bytes')
s.type_text('RUN\r')
s.run(2)
print(s.screen_text())
