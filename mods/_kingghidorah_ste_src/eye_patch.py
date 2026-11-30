#!/usr/bin/env python3
"""Olhos dos Ghidorahs: um quadrado proprio e claro na textura.

  python eye_patch.py uv <modelo.dae>                      # depois do export_dae: move o UV dos olhos para o quadrado livre
  python eye_patch.py paint <modelo.dae> <textura.png> [RRGGBB]   # pinta o quadrado (na textura ja escurecida do mod)

No STE o olho e uma submalha rigida sem UV (todos em 0,0: o dourado do fundo da textura, #EFAD5A) desenhada sem luz, entao acende no
rosto. O jogo aqui ilumina a malha e a textura do mod e escurecida (x0.62): com o mesmo texel da pele o olho some. O "uv" procura um
quadrado que nenhum outro triangulo amostra, move os vertices de UV 0,0 para o centro dele; o "paint" o acha de novo por esses vertices.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from PIL import Image  # noqa: E402

SIZE, N = 8, 256   # lado do quadrado e da textura
DEFAULT = "EFAD5A"   # o texel do STE, sem o x0.62 (na tela do STE: 206,150,60 nas tres cabecas, sem luz)


def read(dae):
    s = open(dae, encoding="utf-8").read()
    m = re.search(r'(<float_array id="geo-uv-a" count="\d+">)([^<]*)(<)', s)
    uv = [float(x) for x in m.group(2).split()]
    tri = [int(x) for x in re.search(r"<p>([^<]*)</p>", s).group(1).split()]
    return s, m, uv, tri


def eyes(uv, tri):
    """Vertices dos triangulos em que os tres UVs sao o mesmo ponto (so os olhos)."""
    out = set()
    for i in range(0, len(tri), 3):
        a, b, c = tri[i:i + 3]
        if uv[2 * a:2 * a + 2] == uv[2 * b:2 * b + 2] == uv[2 * c:2 * c + 2]:
            out |= {a, b, c}
    return out


def used(uv, tri, skip):
    """Texels que os outros triangulos amostram, com uma margem de 2 (a caixa de cada triangulo, afinada pelo teste de lado)."""
    g = [[False] * N for _ in range(N)]
    for i in range(0, len(tri), 3):
        if tri[i] in skip:
            continue
        p = [(uv[2 * v] * N, (1.0 - uv[2 * v + 1]) * N) for v in tri[i:i + 3]]
        x0, x1 = min(q[0] for q in p) - 2, max(q[0] for q in p) + 2
        y0, y1 = min(q[1] for q in p) - 2, max(q[1] for q in p) + 2
        ar = (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0])
        sg = 1 if ar >= 0 else -1
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1):
                ok = True
                for k in range(3):
                    (ax, ay), (bx, by) = p[k], p[(k + 1) % 3]
                    ln = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
                    if ln > 1e-6 and sg * ((bx - ax) * (y + 0.5 - ay) - (by - ay) * (x + 0.5 - ax)) / ln < -2.5:
                        ok = False
                        break
                if ok:
                    g[y % N][x % N] = True
    return g


def main(argv):
    if len(argv) < 2 or argv[0] not in ("uv", "paint"):
        print(__doc__)
        return 2
    s, m, uv, tri = read(argv[1])
    ev = eyes(uv, tri)
    if not ev:
        print("error: nenhum triangulo de olho (os tres UVs no mesmo ponto)")
        return 1
    if argv[0] == "uv":
        g = used(uv, tri, ev)
        for y in range(4, N - SIZE - 4):
            for x in range(4, N - SIZE - 4):
                if not any(g[y + j][x + i] for j in range(SIZE) for i in range(SIZE)):
                    for v in ev:
                        uv[2 * v], uv[2 * v + 1] = (x + SIZE / 2) / N, 1.0 - (y + SIZE / 2) / N
                    txt = " ".join("%.7g" % c for c in uv)
                    open(argv[1], "w", encoding="utf-8").write(s[:m.start(2)] + txt + s[m.end(2):])
                    print("%d vertices de olho no quadrado (%d, %d)" % (len(ev), x, y))
                    return 0
        print("error: nenhum quadrado livre")
        return 1
    v = next(iter(ev))
    cx, cy = round(uv[2 * v] * N), round((1.0 - uv[2 * v + 1]) * N)
    col = argv[3] if len(argv) > 3 else DEFAULT
    im = Image.open(argv[2]).convert("RGBA")
    k = im.width / N
    a = im.getpixel((int(cx * k), int(cy * k)))[3]
    rgb = tuple(int(col[i:i + 2], 16) for i in (0, 2, 4))
    h = SIZE / 2
    im.paste(rgb + (a,), tuple(int(c * k) for c in (cx - h, cy - h, cx + h, cy + h)))
    im.save(argv[2])
    print("%s: quadrado em (%d, %d) na cor #%s" % (argv[2], cx, cy, col))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
