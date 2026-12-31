# Decompiling a function: workflow, checks and traps

(Doc index in `CLAUDE.md`.) Read this before changing `src/` or `include/`. The rules that cannot be broken (ROM SHA1, `gate.sh`, no game code in the repo, `NON_MATCHING` marking) are in `CLAUDE.md`; the compiler and NM build details are in `PITFALLS.md`; the game flow is in `SPINE.md`.

## Workflow per function
1. Read `asm/nonmatchings/<tu>/<function>.s`. Above ~30 instructions, `sh tools/m2c.sh <tu> <function>` gives a draft. Never trust it without reading the asm (the arguments it shows are register noise). Replace `unkNNN` with named fields from the headers.
2. Convert the TU to C++ if it is not yet: `sh tools/wsl/convert_tus.sh <Tu>` (one at a time).
3. Write natural C++, in the natural order of the source (it often matches as is). Score with `sh tools/wsl/scoreall.sh <TU>`; if it does not match, `tools/nm_wrap.py <file> <symbol> "<note>" [Class::method]`. Only tune when it is cheap (`tools/wsl/variants.py`, `tools/wsl/permute.py`).
4. Check the whole TU in one command: `~/.venvs/wotm/bin/python tools/verify_tu.py game/<TU>` (score, difftest, call sequence, layout and consumed return values, in one table per function; `--no-nm` skips the ELF of the equivalents and takes seconds instead of minutes). m2c drafts for the whole queue: `sh tools/m2c_batch.sh` (in `build/m2c/`).
5. Run `gate.sh`, then `python3 tools/progress.py`, then commit.

## Traps that hide a semantic error
An "untuned" score can hide a semantic error. After writing an equivalent function, check:
- **Return value used by the caller.** A `void` where the retail returns `$v0` (e.g.: `addInteractive`: the slot index is the hat id). `tools/nm_retvals.py`.
- **Call sequence.** `tools/nm_calls.py`.
- **Struct size and stride.** Add a `static_assert` with the retail stride (e.g.: `PathNode` is 0x40, not 0x30). An empty base class takes one byte (`AiBrain`).
- **Delay slots.** An inverted compare hidden in the delay slot (e.g.: `Monster::isIdle`) and a wrong branch target (e.g.: `AiGrappleAttack`, heavyPunch vs toss). Read the asm to the end.
- **Order and helpers.** When replacing `INCLUDE_ASM` with C++, keep the functions in the original address order (each definition where its `INCLUDE_ASM` was, never grouped). `static`/`static inline` helpers go inside `#ifdef NON_MATCHING`: ee-gcc 2.95 emits unused helpers and shifts the ROM.
- **Strings and rodata.** Moving strings from `INCLUDE_ASM` to C changes the rodata padding (add `.word 0` via asm in `.rodata`). Jump tables of a C `switch` need the same padding (that is why a function with a `switch` stays in `NON_MATCHING` even when it matches: the table comes from the retail rodata). Virtual classes: keep the vtable, ctor and `__tf` as `INCLUDE_ASM`; `tools/place_data.py` places data by address.
- **Shared headers.** Moving a class to a header can change `sizeof` and shift fields of partial structs. Before touching one: `sh tools/wsl/scoreall.sh <all the TUs of src/game> > ~/base.txt`; then compare with `diff`.
- **Compiler tricks.** `__asm__("#SNFIX_SMALL sym")` marks a global as gp-relative; `register float x __asm__("$f2")` pins an FPR; an `int` vs `void` return in the callee changes the allocation; arguments are evaluated left to right (hoisting a call into a local moves an `addiu`); `sqrt.s` needs `.word 0x46040104` (in NM C++ use `eeSqrtf` from `include/vecmath.h`: gas encodes `sqrtf` in the MIPS32 form and the EE reads `$f0`).

## Order of attack
Decompile top-down along the real execution path, not by a "small functions" filter: `main` → `Shell::LoadLevelFiles/LoadLevelDB/LoadMonstersDB` → `dbInitDb`/`dbsRelocate*`/`file*` → `InitPlayers`/`AddMonster`/`MonsterParse` → the `rtMain` loop (hier/animation/drawing) → logic of `TheGame::Update`. These loaders also document the file formats. Scope by reach: `python3 tools/callgraph.py <roots> --no-libs` (writes `config/callgraph.csv`; copy and restore it to avoid overwriting; it only follows `jal`, so it is a floor).

## Behavior check
There are no unit tests, by decision of the project. The check is `tools/difftest.py` / `difftest_all.py` (retail vs our function in a MIPS emulator, same random state) and, when something is running, the comparison with PCSX2 (`PCSX2_TESTING.md`). To debug a symptom: pause PCSX2, extract the EE RAM and recompute the retail logic from the dump (`tools/ramdiff.py`). If a variant of the ELF hangs with "executing data", compare the EE RAM with the ELF before suspecting the decompiled function: relocated code overwritten by DMA gives the same symptom.
