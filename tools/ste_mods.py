#!/usr/bin/env python3
"""Builds the Godzilla: Save the Earth monster mods from the player's own discs (godzilla_ste.bat runs it).

  python tools/ste_mods.py [<Save the Earth .iso> [<mods folder>]] [--wotm <War of the Monsters .iso or folder>] [--only NAME]
                           [--yes] [--list]

What is missing is asked in the console. Nothing of either game comes with this program: the body, animations, sounds, effects
and announcer line are read from the Save the Earth disc (NTSC-U, SLUS_208.09) and fitted to a monster of the War of the
Monsters disc, whose path the port keeps in wotm.ini. Each monster is a recipe in tools/ste/recipes/<mod name>/:

- recipe.json: the model and the steps' numbers (see build()); monster.json, moves.json (tools/chr_moves.py), logo.png.
  "modelArgs" (export_dae), "retarget" (retarget.py), "neck" (neck_blend.py), "darken" (texture colours), "eyes" ("patch":
  eye_patch.py, "yellow": eye_yellow.py), "crowdColor" and "crowdFrom" (crowd.py), "fx" (bundles that hold the effect textures the
  monster.json names), "sounds" (bank -> sound number -> the disc's sound name, or [name, seconds, fade]), "narrator" ([file,
  sound name]), "portrait" (portrait.py shot).

A mod is built in a temporary folder and only goes to the mods folder when it is complete.
"""
import argparse
import contextlib
import json
import os
import shutil
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, "ste"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
FROZEN = getattr(sys, "frozen", False)
DATA = getattr(sys, "_MEIPASS", HERE)   # recipes and bone maps: inside the .exe, or tools/
RECIPES = os.path.join(DATA, "ste", "recipes")
RIGMAPS = os.path.join(DATA, "rigmaps")
STE_EXE, WOTM_EXE = "SLUS_208.09", "SCUS_971.97"


class Stop(Exception):
    """A problem the player can fix: shown without a traceback."""


# ---------------------------------------------------------------- what the player points at

def clean_path(s):
    return os.path.abspath(os.path.expandvars(s.strip().strip('"').strip())) if s.strip().strip('"').strip() else ""


def iso_has(path, name):
    import iso9660
    try:
        iso = iso9660.Iso(path)
    except (OSError, ValueError, IndexError):
        return False
    try:
        return iso.find(name) is not None
    finally:
        iso.close()


def check_ste(path):
    if not os.path.isfile(path):
        return "file not found: %s" % path
    if not iso_has(path, STE_EXE):
        return "this is not the US version of Godzilla: Save the Earth (%s) as an .iso" % STE_EXE
    return None


def check_wotm(path):
    if os.path.isdir(path):
        return None if os.path.isfile(os.path.join(path, "MON", "DRAGON0.NGP")) else "no game files in %s" % path
    if not os.path.isfile(path):
        return "file not found: %s" % path
    return None if iso_has(path, WOTM_EXE) else "this is not the US version of War of the Monsters (%s) as an .iso" % WOTM_EXE


def check_mods(path):
    return None if os.path.isdir(path) else "folder not found: %s" % path


def ask(text, check, default=""):
    while True:
        print(text)
        if default:
            print("  (Enter = %s)" % default)
        try:
            p = clean_path(input("> ")) or default
        except EOFError:
            raise Stop("no answer")
        bad = check(p) if p else "type or drag the path here"
        if not bad:
            return p
        print("  %s\n" % bad)


def wotm_disc(mods):
    """The War of the Monsters disc the port already uses (wotm.ini next to wotm.exe or in %LOCALAPPDATA%\\WotM), or None."""
    dirs = [os.path.dirname(os.path.abspath(mods))]
    if os.environ.get("LOCALAPPDATA"):
        dirs.append(os.path.join(os.environ["LOCALAPPDATA"], "WotM"))
    for d in dirs:
        ini = os.path.join(d, "wotm.ini")
        if not os.path.isfile(ini):
            continue
        with open(ini, encoding="utf-8", errors="replace") as f:
            for line in f:
                k, _, v = line.partition("=")
                if k.strip() == "iso" and v.strip() and not check_wotm(v.strip()):
                    return v.strip()
    disc = os.path.join(os.path.dirname(HERE), "disc")
    return disc if not FROZEN and not check_wotm(disc) else None


# ---------------------------------------------------------------- one monster

def run(what, main, args):
    """A tool's main(argv); its error code or SystemExit message becomes an exception."""
    try:
        rc = main([str(a) for a in args])
    except SystemExit as e:
        rc = e.code
    if rc:
        raise RuntimeError("%s: %s" % (what, rc))


def darken(png, k):
    from PIL import Image
    im = Image.open(png).convert("RGBA")
    r, g, b, a = im.split()
    lut = [int(v * k + 0.5) for v in range(256)]
    Image.merge("RGBA", (r.point(lut), g.point(lut), b.point(lut), a)).save(png)


class Sounds:
    def __init__(self, iso, bank):
        import ste_model
        import ste_sound
        self.ss = ste_sound
        vol = ste_model.Vol(ste_model.Iso(iso))
        self.samples, self.names, self.uses = ste_sound.parse_uber(vol.get(bank + ".uber"))
        self.data = vol.get(bank + ".samp")

    def write(self, name, out, trim=False):
        secs = None
        if isinstance(name, list):
            name, secs, fade = name
        if name not in self.names:
            raise RuntimeError("sound %r is not on the disc" % name)
        s = self.samples[self.uses[self.names.index(name)][0]]
        rate = s["rate"] or 22050
        pcm = self.ss.decode_adpcm(self.data[s["off"]:s["off"] + s["size"]])
        if secs:
            pcm = pcm[:int(secs * rate)]
            nf = int(fade * rate)
            for i in range(max(0, len(pcm) - nf), len(pcm)):
                pcm[i] = int(pcm[i] * (len(pcm) - i) / float(nf))
        if trim:   # the silence at the end
            n = len(pcm)
            while n and abs(pcm[n - 1]) < 100:
                n -= 1
            pcm = pcm[:min(len(pcm), n + rate // 20)]
        self.ss.write_wav(out, pcm, rate)


def build(rec_dir, ste, wotm, out, tmp, step):
    """Builds the mod of a recipe into `out` (a folder named after the mod, made here). tmp: scratch; step(text): progress."""
    import chr_moves
    import crowd
    import export_dae
    import eye_patch
    import eye_yellow
    import modkit
    import neck_blend
    import portrait
    import retarget
    import snd989
    import ste_clips
    with open(os.path.join(rec_dir, "recipe.json"), encoding="utf-8") as f:
        r = json.load(f)
    mods, mod = os.path.split(out)
    with open(os.path.join(rec_dir, "monster.json"), encoding="utf-8") as f:
        cid = json.load(f)["id"]
    mdir = os.path.join(out, "monsters", cid)
    os.makedirs(os.path.join(mdir, "files"))
    shutil.copyfile(os.path.join(rec_dir, "monster.json"), os.path.join(mdir, "monster.json"))
    work = os.path.join(tmp, "work")
    files = os.path.join(work, "monsters", cid, "files")
    os.makedirs(files)

    step("model")
    run("model", export_dae.main, [ste, r["model"], tmp, "--name", cid] + r.get("modelArgs", []))
    dae = os.path.join(tmp, cid + ".dae")
    if r.get("eyes") == "patch":
        run("eyes", eye_patch.main, ["uv", dae])
    step("animations")
    clips = os.path.join(tmp, "clips.json")
    run("animations", ste_clips.main, [ste, r["model"], clips])
    step("base monster (%s; once per base)" % r["base"])
    base = modkit.disc_file(wotm, "MON/%s.NGP" % r["base"])
    if not base:
        raise RuntimeError("MON/%s.NGP is not on the War of the Monsters disc" % r["base"])
    bglb = os.path.join(tmp, r["base"] + ".glb")
    modkit.base_glb(base, bglb)
    step("skeleton")
    rig = os.path.join(tmp, "rig.glb")
    run("skeleton", retarget.main, [bglb, dae, os.path.join(RIGMAPS, r["map"]), rig, "--own", clips] + r["retarget"] +
        (["--base", base] if r.get("layersFromBase") else []))
    raw = rig
    if r.get("neck"):   # the portrait keeps the rings as they come
        raw = os.path.join(tmp, "raw.glb")
        shutil.copyfile(rig, raw)
        run("neck", neck_blend.main, [rig])
    step("game files")
    modkit.rig_import(wotm, work, mods, mod, cid, rig)
    tex = os.path.join(files, r["texture"])
    darken(tex, r["darken"])
    if r.get("eyes") == "patch":
        run("eyes", eye_patch.main, ["paint", dae, tex])
    face = None   # the portrait's texture, when it is not the rig's own
    if r.get("eyes") == "yellow":
        run("eyes", eye_yellow.main, [dae, tex])
        face = os.path.join(tmp, "face.png")
        run("eyes", eye_yellow.main, [dae, os.path.join(tmp, cid + ".png"), "--out", face])
    if r.get("crowdColor"):
        crowd.color(os.path.join(files, r["base"] + ".NGP"), r["crowdColor"])
    chr_ = modkit.disc_file(wotm, "RST/%s.CHR" % r["stats"])
    run("moves", chr_moves.main, [os.path.join(rec_dir, "moves.json"), chr_, "--ngp", os.path.join(files, r["base"] + ".NGP"),
                                  "--out", os.path.join(files, r["stats"] + ".CHR")])
    if r.get("crowdFrom"):
        crowd.borrow(modkit.disc_file(wotm, "RST/%s.CHR" % r["crowdFrom"]), os.path.join(files, r["stats"] + ".CHR"))
    step("sounds")
    bank = Sounds(ste, "godzilla_sound")
    for name, table in r["sounds"].items():
        for num, snd in table.items():
            bank.write(snd, os.path.join(files, "%s_s%03d.wav" % (name, int(num))))
    if r.get("crowdFrom"):   # sound 0: the crowd control's roar
        wav, wave = os.path.join(files, "%s_s_s000.wav" % r["stats"].lower()), os.path.join(tmp, "wave.wav")
        snd989.write_wav(wave, *snd989.render_sound(snd989.read_bnk(modkit.disc_file(wotm, "SND/%s_S.BNK" % r["crowdFrom"])), 0))
        crowd.mix(wav, wave, wav)
    modkit.pack(wotm, work, mods, mod)
    if r.get("narrator"):
        os.makedirs(os.path.join(out, "narrator"), exist_ok=True)
        Sounds(ste, "godzilla_voice_e").write(r["narrator"][1], os.path.join(out, "narrator", r["narrator"][0] + ".wav"), trim=True)
    step("effects and portrait")
    effect_textures(ste, r["fx"], mdir)
    portrait.make(raw, r["portrait"], os.path.join(mdir, "portrait.png"), face)
    shutil.copyfile(os.path.join(rec_dir, "logo.png"), os.path.join(mdir, "logo.png"))
    check(mdir, r)


def fx_names(mdir):
    """The textures ("fx/<name>.png") that the monster.json's effects use."""
    with open(os.path.join(mdir, "monster.json"), encoding="utf-8") as f:
        data = json.load(f)
    return {L["texture"] for k in ("breathFx", "shotFx") for L in (data.get(k) or {}).get("layers", []) if L.get("texture")}


def effect_textures(ste, bundles, mdir):
    import ste_fx
    import ste_model
    vol = ste_model.Vol(ste_model.Iso(ste))
    have = ste_fx.textures([ste_model.Bundle(vol.get(b)) for b in bundles])
    os.makedirs(os.path.join(mdir, "fx"), exist_ok=True)
    for rel in sorted(fx_names(mdir)):
        name = os.path.splitext(os.path.basename(rel))[0]
        if name not in have:
            raise RuntimeError("effect texture %s is not in %s" % (name, ", ".join(bundles)))
        ste_fx.write_texture(os.path.join(mdir, *rel.split("/")), *have[name])


def check(mdir, r):
    """Every file the monster.json and the recipe promise is there."""
    want = {"portrait.png", "logo.png"} | fx_names(mdir)
    want |= {"files/" + r["base"] + e for e in (".NGP", ".PTR", ".TEX", ".RTX")} | {"files/" + r["texture"], "files/" + r["stats"] + ".CHR"}
    want |= {"files/%s.BNK" % b.upper() for b in r["sounds"]}
    lost = sorted(w for w in want if not os.path.isfile(os.path.join(mdir, *w.split("/"))))
    if lost:
        raise RuntimeError("not built: %s" % ", ".join(lost))


def recipes():
    return sorted(n for n in os.listdir(RECIPES) if os.path.isfile(os.path.join(RECIPES, n, "recipe.json")))


def install(name, ste, wotm, mods, log):
    """Builds the recipe's mod and puts it in the mods folder, in the place of an older one."""
    tmp = tempfile.mkdtemp(prefix="wotm_ste_")
    t0 = time.time()
    con = sys.stdout

    def step(text):
        con.write("    %s...\n" % text)
        con.flush()
        log.write("== %s: %s (%.0f s)\n" % (name, text, time.time() - t0))
    try:
        out = os.path.join(tmp, "mods", name)
        os.makedirs(out)
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            build(os.path.join(RECIPES, name), ste, wotm, out, tmp, step)
        dst, part = os.path.join(mods, name), os.path.join(mods, "_ste_part")
        shutil.rmtree(part, ignore_errors=True)
        shutil.copytree(out, part)
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        os.rename(part, dst)
        con.write("    done in %.0f s\n" % (time.time() - t0))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Godzilla: Save the Earth monsters for War of the Monsters Recompiled")
    ap.add_argument("iso", nargs="?", default="")
    ap.add_argument("mods", nargs="?", default="")
    ap.add_argument("--wotm", default="")
    ap.add_argument("--only", action="append")
    ap.add_argument("--yes", action="store_true", help="replace mods that are already there without asking")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    names = recipes()
    if a.list:
        print("\n".join(names))
        return 0
    if a.only:
        bad = [n for n in a.only if n not in names]
        if bad:
            raise Stop("no monster called %s (there are: %s)" % (", ".join(bad), ", ".join(names)))
        names = a.only
    print("Godzilla: Save the Earth monsters for War of the Monsters Recompiled")
    print("Monsters: %s\n" % ", ".join(names))
    given = [(clean_path(a.iso), check_ste), (clean_path(a.mods), check_mods), (clean_path(a.wotm), check_wotm)]
    for p, chk in given:
        if p and chk(p):
            raise Stop(chk(p))
    ste = given[0][0] or ask("Path of your Godzilla: Save the Earth .iso (US version); you can drag the file here:", check_ste)
    near = os.path.join(os.path.dirname(os.path.dirname(sys.executable)) if FROZEN else os.path.dirname(HERE), "mods")
    mods = given[1][0] or ask("\nPath of the game's mods folder:", check_mods, near if os.path.isdir(near) else "")
    wotm = given[2][0] or wotm_disc(mods) or ask("\nPath of your War of the Monsters .iso (US version):", check_wotm)
    there = [n for n in names if os.path.exists(os.path.join(mods, n))]
    if there and not a.yes:
        print("\nAlready in the mods folder: %s" % ", ".join(there))
        print("Replace? Changes you made in those folders are lost. [y/N]")
        try:
            yes = input("> ").strip().lower() in ("y", "yes")
        except EOFError:
            yes = False
        if not yes:
            names = [n for n in names if n not in there]
    if not names:
        print("\nNothing to do.")
        return 0
    logp = os.path.join(tempfile.gettempdir(), "wotm_ste.log")
    failed = []
    with open(logp, "w", encoding="utf-8") as log:
        for i, n in enumerate(names):
            print("\n[%d/%d] %s" % (i + 1, len(names), n))
            try:
                install(n, ste, wotm, mods, log)
            except KeyboardInterrupt:
                raise
            except (Exception, SystemExit) as e:
                failed.append(n)
                traceback.print_exc(file=log)
                print("    FAILED: %s" % e)
    if failed:
        print("\nNot built: %s. Details in %s" % (", ".join(failed), logp))
        return 1
    print("\nAll done. Open the game: the monsters are in the CUSTOM slot of the character select.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Stop as e:
        print("\n%s" % e)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(1)
