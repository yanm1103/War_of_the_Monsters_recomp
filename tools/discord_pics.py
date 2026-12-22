#!/usr/bin/env python3
"""Pictures of the Discord card (NATIVE.md, "Discord Rich Presence"), 1024x1024, named with the keys the game sends
(native/runtime/wotm_discord.inc). Upload them all in the developer portal: Rich Presence > Art Assets.

  python tools/discord_pics.py <out folder> [disc/SHELL]

- stage_<id>.png: the square stage picture of SHELL.TEX; the middle of the wide one where there is no square one, and of
  levelpics/ for the stages the disc has no picture of.
- stage_random.png: the RANDOM entry of the stage select (dark mosaic with a "?"), for the custom stages.
- monster_<name>.png: the portrait of the monster bar.
- monster_random.png: the RANDOM cell of the monster bar, for the custom monsters.

The pictures come from the user's disc: the folder must be outside the repo. Needs Pillow.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import shellpics  # noqa: E402
import tex  # noqa: E402

SIZE = 1024
# id (kArmyStageIds of wotm_settings.hpp) -> (square tile or None, wide tiles), each tile (texId, palette tbp)
STAGES = {
    "midtownpark": ((98, 304), (99, 308), (100, 312)), "gamblersgulch": ((117, 380), (118, 384), (119, 388)),
    "rosdalecanyon": ((101, 316), (102, 320), (103, 324)), "metrocity": ((107, 340), (108, 344), (109, 348)),
    "centuryairfield": ((92, 280), (93, 284), (94, 288)), "atomicisland": ((83, 244), (84, 248), (85, 252)),
    "baytown": ((110, 352), (111, 356), (112, 360)), "clubcaldera": ((104, 328), (105, 332), (106, 336)),
    "tsunopolis": ((113, 364), (114, 368), (115, 372)), "ufo": (None, (88, 264), (89, 268)),
    "capitol": ((95, 292), (96, 296), (97, 300)), "minibaytown": (None, (86, 256), (87, 260)),
    "volcano": (None, (90, 272), (91, 276)),
}
PNG_STAGES = ("training", "lakepowell", "tokyodeathmatch")   # levelpics/<id>.png
# kPortraits of wotm_padsel.inc: name -> (texId, palette tbp, in the .RTX)
MONSTERS = {
    "congar": (67, 201, True), "robo47": (64, 189, True), "togera": (65, 193, True), "ultrav": (68, 205, False),
    "preytor": (66, 197, True), "kineticlops": (61, 177, False), "magmo": (63, 185, True), "raptros": (59, 172, True),
    "agamo": (62, 181, True), "zorgulon": (57, 167, True),
}


def picture(w, h, px):
    im = Image.new("RGB", (w, h))
    im.putdata([c[:3] for c in px])
    return im


def middle(im):
    s = min(im.size)
    x, y = (im.width - s) // 2, (im.height - s) // 2
    return im.crop((x, y, x + s, y + s))


def portrait(sh, tex_id, pal_tbp, rtx):
    data, packets = (sh.rtx, sh.rpk) if rtx else (sh.tex, sh.tpk)
    p = next(k for k in packets if k.texId == tex_id and k.psm != tex.CT32)
    e = next(k for k in sh.rpk if k.tbp == pal_tbp and k.psm == tex.CT32)
    px = tex.decode(data, p.off + 0x80, p.psm, p.w, p.h, tex.palette_from_entry(sh.rtx, e, rtx=True, swap=True))
    return picture(p.w, p.h, px).transpose(Image.Transpose.FLIP_TOP_BOTTOM)


def question(im, size, fill, edge):
    font = ImageFont.truetype(os.path.join(ROOT, "native", "assets", "Oswald-Medium.ttf"), int(size))
    d = ImageDraw.Draw(im)
    c, o = im.width / 2, size * 0.04
    for k in range(8):
        a = k * math.pi / 4
        d.text((c + math.cos(a) * o, c + math.sin(a) * o), "?", font=font, fill=edge, anchor="mm")
    d.text((c, c), "?", font=font, fill=fill, anchor="mm")


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    out = os.path.abspath(argv[0])
    if os.path.normcase(out + os.sep).startswith(os.path.normcase(ROOT + os.sep)):
        print("the folder must be outside the repo: %s" % out)
        return 1
    os.makedirs(out, exist_ok=True)
    sh = shellpics.Shell(argv[1] if len(argv) > 1 else os.path.join(ROOT, "disc", "SHELL"))
    pics, wide = {}, []
    for name, (square, left, right) in STAGES.items():
        a, b = picture(*sh.tile(*left)), picture(*sh.tile(*right))
        w = Image.new("RGB", (a.width + b.width, a.height))
        w.paste(a, (0, 0))
        w.paste(b, (a.width, 0))
        wide.append(w)
        pics["stage_" + name] = picture(*sh.tile(*square)) if square else middle(w)
    for name in PNG_STAGES:
        pics["stage_" + name] = middle(Image.open(os.path.join(ROOT, "levelpics", name + ".png")).convert("RGB"))
    for name, t in MONSTERS.items():
        pics["monster_" + name] = portrait(sh, *t)

    # RANDOM stage: mosaic() of wotm_levelsel.inc in a square
    m, cell = Image.new("RGB", (SIZE, SIZE)), SIZE // 4
    for i in range(16):
        t = middle(wide[i * 5 % len(wide)]).resize((cell - 4, cell - 4), Image.Resampling.LANCZOS)
        m.paste(t.point(lambda v: v * 105 // 255), (i % 4 * cell + 2, i // 4 * cell + 2))
    question(m, SIZE * 0.8, (255, 214, 120), (12, 8, 4))
    pics["stage_random"] = m
    # RANDOM monster: the cell of drawBar2d (wotm_padsel.inc)
    r = Image.new("RGB", (SIZE, SIZE))
    d = ImageDraw.Draw(r)
    for y in range(SIZE):
        d.line((0, y, SIZE, y), fill=tuple(a + (b - a) * y // SIZE for a, b in zip((60, 40, 28), (24, 14, 8))))
    question(r, SIZE * 0.75, (246, 238, 220), (12, 8, 4))
    pics["monster_random"] = r

    for name, im in pics.items():
        im.resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(os.path.join(out, name + ".png"))
    print("%d pictures in %s" % (len(pics), out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
