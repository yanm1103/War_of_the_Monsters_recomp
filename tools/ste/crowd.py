#!/usr/bin/env python3
"""Crowd control (the special that pushes everybody away) of the Save the Earth customs built on Togera.

- color(ngp, "80441B"): the whirlwind's vertices (model 0x63, green on the disc; 80 is the game's white) in the monster's colour.
- borrow(src_chr, dst_chr): the numbers (key 0xFE1) of another type's .CHR, for a "crowd" of that type in the monster.json.
- mix(roar_wav, other_wav, out_wav): the roar with the other type's wave sound under it.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import chr_dump  # noqa: E402
import snd989  # noqa: E402

KEY = 0xFE1
GREEN, COUNT = bytes.fromhex("0d800d"), 800
LO, HI = 0xDDB30, 0xE179B   # model 0x63 in the disc's LIZARD0.NGP
RATE = 22050


def color(ngp, rgb):
    with open(ngp, "rb") as f:
        d = bytearray(f.read())
    new, n, o = bytes.fromhex(rgb), 0, d.find(GREEN, LO, HI)
    while o >= 0:
        d[o:o + 3] = new
        n += 1
        o = d.find(GREEN, o + 3, HI)
    if n != COUNT:
        raise ValueError("%d green vertices in the whirlwind, the disc has %d" % (n, COUNT))
    with open(ngp, "wb") as f:
        f.write(d)


def borrow(src_chr, dst_chr):
    with open(src_chr, "rb") as f:
        src = f.read()
    with open(dst_chr, "rb") as f:
        d = bytearray(f.read())
    (so, ss), (o, s) = (next((p, n) for k, p, n in chr_dump.read_keys(x) if k == KEY) for x in (src, bytes(d)))
    if ss != s:
        raise ValueError("key 0x%X has %d bytes, %d in the other .CHR" % (KEY, s, ss))
    d[o:o + s] = src[so:so + ss]
    with open(dst_chr, "wb") as f:
        f.write(d)


def mix(roar_wav, other_wav, out):
    tracks = []
    for p, vol in ((roar_wav, 0.8), (other_wav, 0.9)):
        rate, chans = snd989.read_wav_any(p)
        tracks.append([v * vol for v in snd989.resample(snd989.to_channels(chans, 1)[0], rate, RATE)])
    n = max(len(t) for t in tracks)
    x = [sum(t[i] for t in tracks if i < len(t)) for i in range(n)]
    # limiter: 5 ms ahead, 50 ms to let go
    top, ahead, g, back = 0.95 * 32767, RATE // 200, 1.0, 1.0 / (0.05 * RATE)
    need = [min(1.0, top / abs(v)) if v else 1.0 for v in x]
    out_pcm = []
    for i in range(n):
        low = min(need[i:i + ahead])
        g = low if low < g else min(low, g + back)
        out_pcm.append(int(round(x[i] * g)))
    snd989.write_wav(out, RATE, [out_pcm])
