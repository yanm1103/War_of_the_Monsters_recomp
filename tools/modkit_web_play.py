"""The mod kit page's PLAY button (tools/modkit_web.py): opens the game, from its menu or straight into a fight (WOTM_MATCH) with
a monster, a skin, an opponent and a stage, picked among the game's and the ones of the mod being edited. The game's executable
is set in Setup ("game_exe" in the kit's config), or asked on the first PLAY."""
import json
import os
import subprocess
import sys

import modkit

# The playable monsters (index of MonsterLongNames, GLOSSARY.md; the launcher's list) and the stages of a direct match
GAME_MONSTERS = [(1, "Congar", "congar", "MONKEY"), (2, "Robo-47", "robo-47", "ROBOT"), (3, "Togera", "togera", "LIZARD"),
                 (4, "Ultra V", "ultra-v", "SHOGUN"), (5, "Preytor", "preytor", "MANTIS"), (7, "Kineticlops", "kineticlops", "ENERGY"),
                 (8, "Magmo", "magmo", "LAVA"), (9, "Raptros", "raptros", "DRAGON"), (10, "Agamo", "agamo", "ROCK"),
                 (11, "Zorgulon", "zorgulon", "ALIEN")]
GAME_STAGES = [(1, "Midtown Park"), (2, "Gamblers Gulch"), (3, "Rosdale Canyon"), (4, "Metro City"), (5, "Century Airfield"),
               (6, "Atomic Island"), (7, "Baytown"), (8, "Club Caldera"), (9, "Tsunopolis"), (10, "UFO"), (11, "Capitol"),
               (13, "Lake Powell"), (14, "Mini Baytown"), (15, "Volcano"), (16, "Tokyo Deathmatch")]
COSTUMES = [("Costume 1", "0"), ("Costume 2", "1"), ("Costume 3", "2"), ("Costume 4", "3")]


def default_exe():
    """The game next to the kit's exe (the release puts them in one folder); None from the repo."""
    if not modkit.FROZEN:
        return None
    d = os.path.dirname(sys.executable)
    for n in ("wotm.exe", "WotM.exe", "wotm", "WotM.AppImage"):
        if os.path.isfile(os.path.join(d, n)):
            return os.path.join(d, n)
    return None


class PlayMixin:
    def play_exe(self):
        """The game's executable: the one in Setup, else the one next to the kit (release); "" when neither."""
        return self.conf_get().get("game_exe") or default_exe() or ""

    def _json_at(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                v = json.load(f)
            return v if isinstance(v, dict) else {}
        except (OSError, ValueError):
            return {}

    def act_play_choices(self, d):
        """The direct match's lists: {"monsters": [{"label", "value", "skins": [{"label", "value"}], "mod"}], "stages":
        [{"label", "value", "mod"}], "last"}. The game's monsters and stages, plus the custom monsters, skins and custom stages of
        the mod being edited (value: what WOTM_MATCH takes: the monster's index or the custom's id; costume 0..3 or the skin's
        id; the stage's index or @id)."""
        skins = modkit.list_skins(self.mods, self.mod) if self.mod else {}

        def skins_of(*names):
            names = {n.lower() for n in names}
            return [{"label": (v.get("name") or sid) + " (skin)", "value": str(v.get("id") or sid).lower()}
                    for sid, v in sorted(skins.items()) if str(v.get("monster", "")).lower() in names]
        mons = [{"label": name, "value": str(i), "skins": [{"label": a, "value": b} for a, b in COSTUMES] +
                 skins_of(key, prefix)} for i, name, key, prefix in GAME_MONSTERS]
        for cid, data in sorted((modkit.list_mod_monsters(self.mods, self.mod) if self.mod else {}).items()):
            cid = str(data.get("id") or cid).lower()
            mons.append({"label": "%s (custom)" % (data.get("name") or cid), "value": cid, "mod": True,
                         "skins": [{"label": "Its own look", "value": ""}] + skins_of(cid)})
        stages = [{"label": name, "value": str(i)} for i, name in GAME_STAGES]
        sd = os.path.join(self.mods, self.mod, "stages") if self.mod else ""
        for n in sorted(os.listdir(sd)) if sd and os.path.isdir(sd) else []:
            st = self._json_at(os.path.join(sd, n, "stage.json"))
            if st:
                sid = str(st.get("id") or n).lower()
                stages.append({"label": "%s (custom)" % (st.get("name") or sid), "value": "@" + sid, "mod": True})
        return {"monsters": mons, "stages": stages, "last": self.conf_get().get("play_match") or {}, "exe": self.play_exe()}

    def act_play(self, d):
        """{"exe"?: path to keep, "match"?: {"monster", "skin", "opponent", "oskin", "stage"}} -> opens the game (from its menu, or
        straight into that fight); {"need_exe": true} when the executable is not set or not found."""
        if d.get("exe") is not None:
            p = os.path.normpath(d["exe"].strip().strip('"')) if d["exe"].strip() else ""
            if p and not os.path.isfile(p):
                return {"error": "%s not found" % p}
            self.conf_save({"game_exe": p})
            if not d.get("go"):
                return {"ok": True, "exe": p}
        exe = self.play_exe()
        if not exe or not os.path.isfile(exe):
            return {"need_exe": True, "exe": exe}
        env = dict(os.environ)
        for k in ("WOTM_MATCH", "WOTM_AIVSAI", "WOTM_TEST_MODS"):
            env.pop(k, None)
        if self.mods and os.path.isdir(self.mods):
            env["WOTM_MODS"] = self.mods   # the mods the kit edits, also when the game would look elsewhere
        if self.mod and self._json_at(os.path.join(self.mods, self.mod, "mod.json")).get("test"):
            env["WOTM_TEST_MODS"] = "1"   # a test mod is off unless asked for
        m = d.get("match")
        what = "the game"
        if m:
            def one(mon, skin):
                return str(mon) + (":" + str(skin) if skin not in (None, "") else "")
            parts = [one(m.get("monster"), m.get("skin"))]
            if m.get("opponent"):
                parts.append(one(m["opponent"], m.get("oskin")))
            parts.append(str(m.get("stage")))
            env["WOTM_MATCH"] = ",".join(parts)
            self.conf_save({"play_match": m})
            what = "a fight (WOTM_MATCH=%s)" % env["WOTM_MATCH"]
        try:
            self._start_game(exe, env)
        except OSError as ex:
            return {"error": "Could not open %s: %s" % (exe, ex)}
        self.say("Opening %s: %s\n" % (what, exe))
        return {"ok": True}

    @staticmethod
    def _start_game(exe, env):
        """The game as a process of its own (it outlives the kit): an .exe (or a Linux binary) in its folder; a .bat/.cmd or .ps1
        (run_live in a development clone) in a console of its own."""
        cwd = os.path.dirname(exe) or None
        ext = os.path.splitext(exe)[1].lower()
        win = sys.platform == "win32"
        script = ext in (".bat", ".cmd", ".ps1")
        if ext in (".bat", ".cmd"):
            cmd = ["cmd.exe", "/c", exe]
        elif ext == ".ps1":
            cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", exe]
        else:
            cmd = [exe]
        if script and os.path.basename(exe).lower().startswith("run_live"):
            cmd.append("-Auto")   # run_live's default (1) drives the menu with a pad script, which would press buttons in the fight
            cmd.append("0")
        kw = {"start_new_session": True}
        if win:   # a script writes in its own console; the exe, detached, logs to its wotm.log (stderr not a file nor a pipe)
            kw = {"creationflags": subprocess.CREATE_NEW_CONSOLE if script else
                  subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
        out = None if script and win else subprocess.DEVNULL
        subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=out, close_fds=True, **kw)
