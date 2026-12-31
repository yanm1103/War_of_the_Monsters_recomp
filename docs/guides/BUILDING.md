# Building from source

Every build needs your own NTSC-U ISO (SCUS-97197). Generated game code and build outputs stay local, in ignored directories.

- [Windows port](#building-the-port-windows)
- [Linux port](#building-the-native-linux-port)
- [Decompilation](#building-the-decompilation-wslubuntu)

## Building the port (Windows)
1. Clone with submodules (`git clone --recurse-submodules`).
2. Put your ISO in `ISO/` and run `powershell -ExecutionPolicy Bypass -File tools\setup_runtime.ps1`. It extracts the disc, sets up PS2Recomp in `runtime/`, generates the recompiled code and runs the first build. Needs git, Python 3, CMake 3.24+ and MSVC 14.40+ (VS 2022 17.10+ or Build Tools).
3. `build_runtime.bat` rebuilds after changes; `run_live.bat -Auto 0` runs the game; `level_editor.bat` opens the level editor in its own window (`MODS.md`, "Level editor").

Runtime details, environment variables and the release package: [RUNTIME.md](RUNTIME.md) and [NATIVE.md](NATIVE.md).

## Building the native Linux port

The initial target is Linux x86-64 with AVX2, BMI2, POPCNT, and LZCNT CPU support. Install a C++ compiler, CMake, Ninja, Git, Python 3, 7-Zip, pkg-config, FFmpeg development libraries, and the raylib/GLFW Linux build dependencies. On Ubuntu:

```sh
sudo apt install build-essential cmake ninja-build git python3 p7zip-full pkg-config \
  libavcodec-dev libavformat-dev libavutil-dev libswresample-dev libswscale-dev \
  libx11-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev libgl1-mesa-dev libasound2-dev
```

Put your own NTSC-U ISO in `ISO/` or `Game/` (or pass its path), then run:

```sh
tools/setup_runtime.sh [path/to/your.iso]
tools/build_runtime.sh
tools/run_live.sh
```

Generated game code and build outputs stay local in ignored directories. The launcher stores saves and settings under `$XDG_DATA_HOME/WotM` (default `~/.local/share/WotM`). On X11, borderless mode requests fullscreen on the selected monitor through EWMH without changing the active display mode. The Linux port targets X11. How the Linux path is kept working and packaged: [Linux port maintenance](../LINUX_MAINTENANCE.md).

## Building the decompilation (WSL/Ubuntu)
```sh
sudo dpkg --add-architecture i386 && sudo apt update
sudo apt install binutils-mips-linux-gnu ninja-build python3-venv wine wine32:i386
python3 -m venv ~/.venvs/wotm && ~/.venvs/wotm/bin/pip install "splat64[mips]" pyelftools unicorn
sh tools/setup_toolchain.sh        # downloads ee-gcc 2.95.2 (SN ProDG) into tools/cc/
```
1. Put your ISO in `ISO/` and extract it to `disc/` (for example `7z x -odisc ISO/*.iso`).
2. `~/.venvs/wotm/bin/python configure.py --split`, then `ninja` (ends with `build/SCUS_971.97.rom: OK`).

Before committing changes to decompiled code, run `sh tools/wsl/gate.sh` (build + SHA1 check). Tools and known build pitfalls: [TOOLS.md](TOOLS.md),
[PITFALLS.md](PITFALLS.md).
