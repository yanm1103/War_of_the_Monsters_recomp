#!/usr/bin/env python3
"""Pinta o redemoinho do crowd control (modelo 0x63 do LIZARD0.NGP, vertices verdes 0d800d) na cor do sopro do monstro.

  python crowd_color.py <LIZARD0.NGP> <RRGGBB dos vertices>

Godzilla 90s: 274C80 (azul). Godzilla 2000: 80441B (laranja). 0x80 e o branco do jogo. O monster rig grava o .NGP de novo com o
verde: refazer depois dele, antes do pack. So os vertices desse modelo mudam.
"""
import sys


GREEN, COUNT = bytes.fromhex("0d800d"), 800
LO, HI = 0xDDB30, 0xE179B   # a faixa do modelo 0x63 no LIZARD0.NGP do disco


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    d = bytearray(open(argv[0], "rb").read())
    new = bytes.fromhex(argv[1])
    n, o = 0, d.find(GREEN, LO, HI)
    while o >= 0:
        d[o:o + 3] = new
        n += 1
        o = d.find(GREEN, o + 3, HI)
    if n not in (0, COUNT):
        print("error: %d vertices verdes (o disco tem %d): nada gravado" % (n, COUNT))
        return 1
    if n:
        open(argv[0], "wb").write(d)
    print("%s: %d vertices -> %s" % (argv[0], n, argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
