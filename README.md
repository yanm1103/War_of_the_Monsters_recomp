<img width="2113" height="744" alt="War of The Monsters recompiled LOGO" src="https://github.com/user-attachments/assets/6160bebd-48f0-47b5-bd28-f74d23c662fd" />

# War of the Monsters Recompiled!

A native PC port of **War of the Monsters** (PS2, 2003), built from the statically recompiled game code and easy to mod. It runs on Windows, and on Linux when built from source.

[⬇️ Grab latest version here](https://github.com/yanm1103/War_of_the_Monsters_recomp/releases/latest)!

[🧌 Also check out the online model museum](https://yanm1103.github.io/wotm-model-museum/)

[💬 Join the Discord](https://discord.gg/sBw3DjVvPN)

| | |
|---|---|
| ![Togera fighting the army on a Las Vegas rooftop](docs/images/fight_army_vegas.jpg) | ![Four-player split screen against four CPU monsters](docs/images/split_screen_4_players.jpg) |
| ![Custom monster list on the monster select screen](docs/images/custom_monster_list.jpg) | ![Level editor with the Midtown stage open](docs/images/level_editor.jpg) |

## Play
You need:
- Windows 10 or 11, 64-bit
- A graphics card with OpenGL 3.3
- Your own ISO of the **NTSC-U** version (SCUS-97197). Other regions are not supported, and no game data is included.

Then:
1. Download and unzip `WotM-<version>-win64.zip` (if your CPU has no AVX2, get the `win64-compat` one)
2. Open `wotm.exe`
3. Select your ISO file

Controls, save location and other details: [tools/release/README.txt](tools/release/README.txt).

Found a bug? Open an [issue](https://github.com/yanm1103/War_of_the_Monsters_recomp/issues) and attach `wotm.log` (along with your save files).

## Features
**Gameplay**
- Up to 4 local players, story mode included, with every ending movie shown at the end
- Up to 8 simultaneous monsters
- Arcade mode: four fights that get harder, then a boss, for 1 to 4 players
- Last Monster Standing: a free-for-all with limited respawns
- Training mode
- Playable bosses: Cerebulon and Goliath Prime
- Custom monsters: Godzilla (90s, 1954 and 2000 skins), CJ and Mecha
- Army (toggleable): military units spawn and try to take you down
- Debug menu (F1) and cheats

**Interface**
- Monster select menu with 3D preview
- Damage indicators and a HUD for enemies
- "Recompiled options" panel: remappable keyboard, mouse and gamepad controls, plus display settings
- Photo mode (F9 or L3+R3): pictures are saved to `screenshots/`
- [RetroAchievements](https://retroachievements.org) (casual mode)
- Discord Rich Presence

**Graphics and camera**
- Modern game camera (mouse look)
- Dynamic resolution support
- Higher display rates
- Native GPU rendering instead of emulating the PS2's GS

**Modding**
- Mod kit (`WotM_ModKit.exe`): extracts textures as PNG and sounds as WAV, builds skins (with their own sounds, if you want) and custom monsters
- Level editor (`WotM_LevelEditor.exe`, early preview): edit stages in 3D and test them in game
- Online [model museum](https://yanm1103.github.io/wotm-model-museum/) for monsters, which you can export

## Mods
PNG textures, skins and custom monsters go in the `mods\` folder next to `wotm.exe`. The release ships with Goliath Prime, Cerebulon, Mecha, CJ and Godzilla as playable custom monsters (these are just for fun, don't open issues if they can't jump or can't do any other specific actions!).

Got an ISO of **Godzilla: Save the Earth** (PS2, US version, SLUS_208.09)? `godzilla_ste.bat` builds five more monsters from it: Godzilla 2000, Godzilla 90s, King Ghidorah, Mecha King Ghidorah and Mechagodzilla 3.

To make your own mods, check the reference: [docs/guides/MODS.md](docs/guides/MODS.md).

## How it works
1. **Static recompilation.** [PS2Recomp](https://github.com/ran-j/PS2Recomp) translates the whole game executable (VU0 included) into C++ that runs natively. That C++ is game code, so it **never goes into this repository**: everyone generates it locally from their own disc.
2. **Native layer** ([native/](native/)). Instead of emulating the VU1, GS and IOP, the port cuts at the engine boundary and draws with the PC's GPU; sound, FMVs and input are native too. It is not an emulator.

Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The executable: [docs/ANALYSIS.md](docs/ANALYSIS.md). File formats: [docs/FORMATS.md](docs/FORMATS.md).

## Building from source
On Windows:

```powershell
git clone --recurse-submodules https://github.com/yanm1103/War_of_the_Monsters_recomp.git
cd War_of_the_Monsters_recomp
# put your ISO in ISO\ before the next command
powershell -ExecutionPolicy Bypass -File tools\setup_runtime.ps1
```

Requirements, the Linux port and the decompilation: [docs/guides/BUILDING.md](docs/guides/BUILDING.md).

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). The rules in [CLAUDE.md](CLAUDE.md) apply to humans too: no game files or game assembly in the repo, issues or PRs (mods in `mods/` are the exception: [MODS.md](docs/guides/MODS.md)), and the ROM must keep matching the retail SHA1. The reference docs are in English; `CLAUDE.md`, `TODO.md`, commit messages and the dated notes in `docs/investigacoes/` are in Portuguese.

## License
The code in this repository is [GPL-3.0](LICENSE). It only covers what is here (decompilation, tools, native layer) and grants no rights over the game, which still belongs to its owners. This project is not affiliated with or endorsed by Sony or Incognito Entertainment.
