#!/usr/bin/env python3
# ABOUTME: Determinism test for online play: runs the same fight twice at once, one of them with slow frames (WOTM_LOGICDELAY), in
# ABOUTME: fixed step (WOTM_FIXEDSTEP, WOTM_SEED), and compares the hash of the game's RAM frame by frame. Exit 0 if equal.
"""Usage: python tools/determinism_check.py [--match 3,1,1] [--players 2] [--secs 45] [--delay 40] [--step 1] [--env "A=1;B=2"]
                                         [--replay [--input-delay N]] [--dump FRAME] [--min-frames 600] [--tag NAME]
  --match/--players  the fight (WOTM_MATCH / WOTM_PLAYERS), the AI on every player
  --secs             how long both games stay open     --delay  largest delay of a frame of run B, in ms
  --env              extra variables for both runs     --dump   also write both RAMs at that frame and list the symbols that differ
  --replay           no AI: run A plays a pad script and records every frame's input, then run B replays it with slow frames
Hashes and logs: <runtime>/logs/det_A.* and det_B.* (WOTM_STATEHASH, native/runtime/wotm_sync.inc).
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import statediff

REPO = Path(__file__).resolve().parent.parent
PAD = ('18:6:up;20:1:square;22:1:cross;24:3:left;25:1:triangle;27:4:up@2;28:1:square@2;30:2:right@2;31:1:circle@2;33:5:down;'
       '34:1:square;36:1:triangle@2;38:4:left@2')


def runtime_dir():
    d = os.environ.get('WOTM_RECOMP_DIR') or (REPO / '.wotm_recomp_dir').read_text().split('\n')[0].strip()
    return Path(d)


def launch(root, name, env):   # name: run letter plus the --tag
    dr, logs = root / 'discroot', root / 'logs'
    out = {'hash': logs / f'det_{name}.hash', 'log': logs / f'det_{name}.log'}
    for f in out.values():
        f.unlink(missing_ok=True)
    e = {k: v for k, v in os.environ.items() if not k.startswith(('WOTM_', 'PS2X_'))}
    e.update({
        'PS2X_FMV': '1', 'PS2X_NO_VU1': '1', 'PS2X_NO_VIF1': '1', 'PS2X_NO_GS': '1', 'PS2X_SCENE': '1',
        'PS2X_CD_IMAGE': str(REPO / 'ISO' / 'SCUS_971.97.War of the Monsters.iso'),
        # nothing of the player's: settings, save, Discord, RetroAchievements, devices, focus, sound
        'WOTM_SETTINGS': '0', 'WOTM_SAVEJSON': '0', 'WOTM_DISCORD': '0', 'WOTM_RA': '0', 'WOTM_NOINPUT': '1', 'WOTM_NOFOCUS': '1',
        'WOTM_MOUSECAM': '0', 'WOTM_MUTE': '1', 'WOTM_VIBRATION': '0', 'WOTM_FULLSCREEN': '0', 'WOTM_RES': '720', 'WOTM_MONITOR': '1',
        'WOTM_STATEHASH': str(out['hash']),
    })
    e.update(env)
    log = open(out['log'], 'wb')
    exe = root / 'build_dev' / 'ps2xRuntime' / 'wotm.exe'
    return subprocess.Popen([str(exe), str(dr / 'SCUS_971.97')], cwd=dr, env=e, stdout=subprocess.DEVNULL, stderr=log), out


def wait(procs, secs):
    end = time.time() + secs
    while time.time() < end and all(p.poll() is None for p in procs):
        time.sleep(0.5)
    died = [p.poll() for p in procs]
    for p in procs:
        if p.poll() is None:
            p.terminate()
            p.wait()
    return died


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--match', default='3,1,1')
    ap.add_argument('--players', type=int, default=2)
    ap.add_argument('--secs', type=int, default=45)
    ap.add_argument('--delay', type=int, default=40)
    ap.add_argument('--step', type=int, default=1)
    ap.add_argument('--env', default='')
    ap.add_argument('--replay', action='store_true')
    ap.add_argument('--input-delay', type=int, default=0)
    ap.add_argument('--dump', type=int)
    ap.add_argument('--min-frames', type=int, default=600)
    ap.add_argument('--tag', default='', help='name of the logs, to run several checks at once')
    a = ap.parse_args()

    root = runtime_dir()
    base = {'WOTM_MATCH': a.match, 'WOTM_PLAYERS': str(a.players), 'WOTM_FIXEDSTEP': str(a.step), 'WOTM_SEED': '1234'}
    if not a.replay:
        base['WOTM_AIVSAI'] = '1'
    base.update(kv.split('=', 1) for kv in a.env.split(';') if '=' in kv)
    env_a, env_b = dict(base), dict(base, WOTM_LOGICDELAY=str(a.delay))
    if a.replay:
        rec = str(root / 'logs' / f'det_inputs{a.tag}.bin')
        env_a.update(PS2X_PAD=PAD, WOTM_INPUTREC=rec, WOTM_INPUTDELAY=str(a.input_delay))
        env_b['WOTM_INPUTPLAY'] = rec
    dumps = []
    if a.dump is not None:
        for name, env in (('A', env_a), ('B', env_b)):
            env['WOTM_STATEDUMP'] = f'{a.dump},{root / "logs" / f"det_{name}{a.tag}.bin"}'
            dumps.append(root / 'logs' / f'det_{name}{a.tag}.bin')

    pa, fa = launch(root, 'A' + a.tag, env_a)
    if a.replay:   # B needs A's recording
        died = wait([pa], a.secs)
        pb, fb = launch(root, 'B' + a.tag, env_b)
        died += wait([pb], a.secs)
    else:
        pb, fb = launch(root, 'B' + a.tag, env_b)
        died = wait([pa, pb], a.secs)
    if any(d is not None for d in died):
        print(f'FAILED: a game closed by itself (exit codes A, B: {died}); see {fa["log"]} and {fb["log"]}')
        return 1

    ha, hb = statediff.read_hashes(fa['hash']), statediff.read_hashes(fb['hash'])

    def fight(h):   # the boot frames count from 0 too: the fight starts where the index goes back to 0
        starts = [i for i in range(1, len(h)) if h[i][0] == 0]
        return h[starts[-1]:] if starts else h

    ha, hb = fight(ha), fight(hb)
    first, n = statediff.compare_hashes(ha, hb)
    if first is not None:
        blocks = statediff.differing_blocks(ha[first], hb[first])
        print(f'FAILED: state differs at frame {ha[first][0]} of {n}; blocks ' + ' '.join('0x%07X' % (b * statediff.BLOCK_SIZE) for b in blocks))
        if dumps and all(d.exists() for d in dumps):
            statediff.compare_dumps(dumps[0], dumps[1], statediff.load_symbols())
        return 1
    if n < a.min_frames:
        print(f'FAILED: only {n} frames compared (A {len(ha)}, B {len(hb)}); wanted {a.min_frames}')
        return 1
    print(f'OK: {n} frames identical (A {len(ha)}, B {len(hb)})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
