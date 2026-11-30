#!/usr/bin/env python3
"""Crowd control do Robo-47 no Mechagodzilla 3: os numeros (chave 0xFE1 do ROBOT.CHR) e o som (o do Robo-47 com o rugido do Mecha).

  python crowd_robo47.py <disc> <LIZARD.CHR do mod> [<LIZARD_S.BNK do mod> <sounds/lizard_s_000__MGZ_ROAR_2.wav> <WAV misturado>]

No lugar, em cima dos arquivos do mod. O modelo da onda entra pelo monster rig ("crowd": "robo-47" do monster.json; tools/ngpgraft.py)
e as animacoes 163 a 165 pelo ste_clips. O .CHR que sai do chr_moves.py vem com os numeros do Togera: refazer depois dele.
Precisa do ffmpeg (so o som).
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..", "..", "tools")
sys.path.insert(0, TOOLS)
import chr_dump  # noqa: E402

KEY = 0xFE1


def crowd_key(d):
    return next((o, s) for k, o, s in chr_dump.read_keys(d) if k == KEY)


def main(argv):
    if len(argv) not in (2, 5):
        print(__doc__)
        return 2
    disc, chr_path = argv[:2]
    with open(os.path.join(disc, "RST", "ROBOT.CHR"), "rb") as f:
        src = f.read()
    with open(chr_path, "rb") as f:
        d = bytearray(f.read())
    (so, ss), (o, s) = crowd_key(src), crowd_key(bytes(d))
    if ss != s:
        print("error: key 0x%X of %d bytes, %d in ROBOT.CHR: nothing written" % (KEY, s, ss))
        return 1
    d[o:o + s] = src[so:so + ss]
    with open(chr_path, "wb") as f:
        f.write(d)
    print("%s: key 0x%X from ROBOT.CHR" % (chr_path, KEY))
    if len(argv) == 5:
        bnk, roar, mix = argv[2:]
        with tempfile.TemporaryDirectory() as t:
            robo, new = os.path.join(t, "robo.wav"), os.path.join(t, "new.bnk")
            run = [sys.executable, os.path.join(TOOLS, "snd989.py")]
            subprocess.check_call(run + ["wav", os.path.join(disc, "SND", "ROBOT_S.BNK"), "0", robo])
            subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-i", roar, "-i", robo, "-filter_complex",
                                   "[0]volume=0.8[a];[1]aresample=22050,volume=0.9[b];[a][b]amix=inputs=2:normalize=0,alimiter=limit=0.95",
                                   "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le", mix])
            subprocess.check_call(run + ["bnk-replace", bnk, "0", mix, new])
            with open(new, "rb") as f:
                data = f.read()
        with open(bnk, "wb") as f:
            f.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
