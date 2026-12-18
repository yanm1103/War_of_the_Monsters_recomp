# 3D monsters straight from the disc

(Doc index in `CLAUDE.md`.) How to assemble an animated monster from the `MON/` files alone, without the game or a RAM dump. It serves the save list
(monster in idle over the stage picture, `NATIVE.md`, "Save as JSON"), the 3D preview in the select screen (item 12) and the web viewer (`WEB_VIEWER.md`). Base formats (mesh, curves) in `docs/FORMATS.md`.

## Code
| Where | What |
|---|---|
| `tools/animcurve.py` | curve evaluator (port of `src/common/AnimCurve.cpp`) |
| `tools/pose.py` | pose of a monster (`Model(ngp).pose(anim, quadro)`), `--list` shows the animations; writes a posed `.glb` |
| `tools/gltf.py` | exports `.glb` (textures from `tex.py`); with `model=` the skinned meshes come out in the pose |
| `tools/monglb.py` | animated `.glb` for the web viewer: joints = bones with an output (parent = whoever wrote the starting matrix on the stack), inverse bind = `restPoseInv`, rigid parts as nodes; curves sampled at 60/s; GS blends, scrolling texture, fire and lens flare in the extras. `--boss plant|root|mecha` assembles the bosses from the stage pieces (3-MILE, CAPITOL); `--vertex-alpha` writes the vertex alpha in `COLOR_0` without blending too (the mod kit's export, for `ngpmesh.py`). Matches `pose.py` vertex by vertex. `--edit` (the mod kit's export, for `ngpmesh.py` and `ngpanim.py`): one node per game transform under the transform directly above it, local matrix = the game's (`bone<N>` with output N, `bone<ci>_<N>` with several instances, both with a body-part label in front when `bonelabels.py` finds one (`L_Hand_bone1`; the readers go by the `bone<N>` at the end), `xf_<addr>` unbound ANIM_XFORM, `st_<addr>` static (ops 3/4/30), `sc_<addr>` ANIM_SCALE), all joints of one skin (inverse bind = `restPoseInv` for bones, the inverse bind world for the others), default pose = bind pose (`ngpanim.Game.bind`); skinned meshes at the root, rigid parts under their transform, meshes under an unbound ANIM_XFORM with their own `bone<N>@<OBJECT>` joints (Agamo); every animation as a clip `a<id>` (`a<id>_<k>` when the id repeats), times frame/60, hidden parts as scale 0; scene extras `{"wotmEdit": 1}` |
| `tools/ngpanim.py` | `python tools/ngpanim.py <base.NGP> <edited.glb> <out_dir> [--name NAME] [--into OTHER.NGP]`: the actions of a `monglb.py --edit` `.glb` edited in Blender back into the `.NGP`/`.PTR`. World of each transform in the game frame = R⁻¹·G(t)·G_rest⁻¹·R·W_bind (R = the root's rotation, G_rest = the `.glb` world in its default pose; immune to Blender's bone axis correction); then each ANIM_XFORM top-down: local = world · inverse of the parent's fitted world, pre/post rotation removed, PRH angles (closed form on 3 channels, unwrapped from the previous frame; Gauss-Newton on fixed axes), translation the remainder. A clip whose local matrices match the game's at its key times (2e-3 rotation, 0.02 units) is left alone; otherwise the moved transforms get new curves (kPwl 16-bit or static), the rest keeps the game's (stretched when the length changed), and a new `_animation` is appended (header copied, `endTime`, channel pointers added to the `.PTR`) with `animations[k]` and the `animCtx[k]` `anim`/`prevKey` repointed. An ANIM_XFORM without `firstIdx`/mask is never rebuilt by the game (it draws `atMat`): only its visibility channel counts. An ANIM_SCALE (`T(a)·S(s)·T(t+b)`) takes `s` from the row lengths of the local matrix and `t` from its translation row. A clip with an id the main instance lacks (≤ 299) becomes a new `_animation` (`startTime` 0, `soundIdx` -1, every solved channel plus the idle's other channels static at its first frame); `_animCharacter` (header, `animations[]` one longer, the angular bits copied right before it so the s16 offset reaches them) and `animCtx[]` (a copy of the idle's control node per new slot, own `prevKey`, `loop` from `LOOPING_IDS` or the `_loop`/`_once` suffix) are rewritten at the end, the `.PTR` slots inside them are carried over, and every pointer to the old ones (the instance's `+0x10`/`+0x20`) is repointed; `animIdx` is set again by `animationInitialize` on load. `--into` writes into another `.NGP` (the mod kit: the base with the edited mesh already in). Standard library only |
| `tools/vifpkt.py` | reads a mesh packet into geometry and writes it back (rigid, sprite, skinned sub-packets); `python tools/vifpkt.py disc/MON` checks the byte-exact round trip on every packet |
| `tools/bonelabels.py` | `python tools/bonelabels.py <export.glb>`: the body-part labels of the `--edit` export's bones, from the skeleton and the locators (hands 0x802/0x803 and feet 0x804/0x805 up to where the sides meet: `Clavicle`, `Shoulder`, `UpperArm`, `Forearm`, `Hand` / `Hip`, `Leg`, `Thigh`, `Shin`, `Foot` with `L_`/`R_`; `Chest`, `Pelvis`, `Root`, `Spine<k>`; `Head` (0x80C), `Neck<k>`, `Jaw` (0x80B below the head); `Tail<k>` for a chain off the trunk that ends behind it). `canonical()` drops the label; standard library only |
| `tools/orientpage.py` | `python tools/orientpage.py <base.glb> <model>`: the page of **Import rigged model...** (`tools/orientpage.html`, three.js from `tools/level_editor/web/vendor`, served on 127.0.0.1; inside the kit's exe under `orient/`). `preview_glb()` writes the model's rest mesh in the game's axes under a "WotM" root, textured; `ask()` waits for OK and returns the quarter turns about the game's axes (`retarget.py --turn`), or None on Cancel or a closed tab |
| `tools/automap.py` | `python tools/automap.py <source.glb> <model> <map.json> [--up y\|z]` (or `auto` as the map of `retarget.py`): a bone map from the two skeletons. Model side from the names (`L_`, `_l`, `.L`, `Left`), hands and feet from hand/wrist/foot/ankle (else the deepest arm/leg joint); with no names that say it (`node_12`), from the shape (`shape_roles`: mirrored limbs off the middle line, the higher pair the arms, left at +X, head up the middle from the chest, a middle chain off the pelvis as tail), arms up to where they meet (chest) and legs likewise (pelvis), the trunk's root where those meet; limb parts by name (upperarm, forearm, thigh, calf, Mixamo's LeftArm/LeftForeArm/LeftUpLeg/LeftLeg) or, without them, the two longest consecutive segments (upper arm and forearm, thigh and shin), helper joints on top of their parent skipped; spine and neck follow the base's along their length (`chains`) or as blends; `align` on upper arms, forearms, thighs and shins, `level` on feet; tails by name. Base side from `bonelabels.py`; standard library only |
| `tools/ngpmesh.py` | `python tools/ngpmesh.py <base.NGP> <edited.glb> <out_dir> [--name NAME]`: a `.glb` from `monglb.py` remodeled in Blender (same bone names, skeleton not moved) back into the monster's `.NGP`/`.PTR` (+ the base's `.TEX`/`.RTX`). Each `obj_<address>` mesh replaces that skinned OBJECT's sub-packets (up to 3 bones per vertex; each primitive with the OBJECT texture its material `tex<texId>` names, one texture per sub-packet) and every level of its LOD points at the edited level. Joints `bone<N>` or `bone<N>@<OBJECT>` (Agamo); refuses an OBJECT with two palette blocks. The mod kit runs it (`modkit.py skin|monster mesh import`, `MODS.md`); standard library only |
| `tools/ngprig.py` | `python tools/ngprig.py <base.NGP> <rig.glb> <out_dir> [--name NAME] [--front +y|-y] [--scale S \| --height H] [--no-fill]`: a rigged `.glb` becomes a new body on a base monster (section "New skeleton"); writes `.NGP`/`.PTR`/`.TEX`/`.RTX` and the PNGs of the new textures. The mod kit runs it (`modkit.py monster rig`, `MODS.md`); standard library only (Pillow, when present, turns a JPEG image into PNG) |
| `tools/meshcheck.py` | `python tools/meshcheck.py <base.NGP> <model.glb> [--mode auto\|mesh\|rig]`: checks a `.glb` before `ngpmesh.py`/`ngprig.py` and writes nothing (textures, weights, UVs, meshes without a skin, the meshes' size and place against the bones that move them; then the import that takes it, into a scratch folder); `OK`/`WARNING`/`ERROR` lines, exit 1 on an error. The mod kit's **Check model...** (`MODS.md`); `scan()` is what the imports print first; standard library only |
| `tools/retarget.py` | `python tools/retarget.py <source.glb> <model.dae\|.glb\|.gltf> <map.json> <out.glb> [--size F \| --height H] [--front +y\|-y] [--up y\|z] [--clips 90,1] [--own clips.json] [--base base.NGP]`: a base costume's animations (the kit's `.glb`) on another rigged model (Collada or glTF; a Y-up scene is stood on Z and faces -Y, a `.dae` without `<up_axis>` is Y up when its head joint is above the top joint along Y; a missing texture leaves its triangles untextured): per frame each mapped joint turns in the world as its source bone turns from its rest (blends of two bones, chains of different lengths matched by position along the chain, `align` poses the model like the source first, `level` lays a foot flat at rest, `turn` turns a joint at rest by some degrees, e.g. a jaw the bind pose leaves open), the root also moves (scaled by the ratio of the hip heights); with `--base` (the `.NGP` the kit's `.glb` came from; the kit passes it) a layer the game adds on top of the main animation (`ngprig.layer_anims`) turns from the pose it is added to, its channels at 0 and the bones it leaves alone at the base's stored pose, not from the bind pose (the export shows Congar's feet ~30 degrees off the bind pose in every layer; measured from the bind pose, each layer would add that turn to the feet in the game); unmapped joints are rigid on the nearest kept ancestor. `--own`: the model's own clips (each joint's world in the `.dae` scene per frame) in place of the base's with the same id, the map not acting on them. Rigid props (`instance_geometry` under a joint) go under the kept joint above them, with a scale track that follows a base node per clip (`"props": {"<node>": {"show": "<base node>"}}`; own clips sample the base clip with the same id over the same share of time). Writes the rig `.glb` for `ngprig.py` in game axes and units. Bone maps in `tools/rigmaps/` (`biped_togera.json`: 3ds Max Biped `Bip01_*` on Togera; a map can `"extends"` another and replace its chains). Standard library only |
| `tools/shellpics.py` | wide stage pictures and monster logos from `SHELL.TEX/.RTX` as PNG (the same ones as `wotm_savepics.hpp`) |
| `native/wotm_model.hpp` | the same in C++: `wotm::model::Model` (load, pose, posed triangles, textures) and `Renderer` (raylib, RenderTexture) |
| `native/monview.cpp` | `build\monview.exe disc MONKEY0 [--anim 90] [--yaw 35] [--shot x.png]`: animated window (arrows rotate, PgUp/PgDn switch the animation) or PNG |

In the save list: `wotm_save.inc` posts a `savepics::kMonster` (monster | costume << 8); the `Drawer::prepare` of `wotm_savepics.hpp`
draws the monster into the RenderTexture before the frame (`wotm_live.inc` calls it), and `draw` pastes the texture between the frame and the text.

## Files
- `MON/<PREFIXO><traje>.NGP` (raw, no zip), `.TEX`, `.RTX` (raw for the monsters) and `.PTR`. Prefixes: MONKEY Congar, ROBOT Robo-47,
  LIZARD Togera, SHOGUN Ultra-V, MANTIS Preytor, ENERGY Kineticlops, LAVA Magmo, DRAGON Raptros, ROCK Agamo, ALIEN Zorgulon, ASSBOSS
  Goliath Prime. Costume 0 to 3 = `Shell::m_costume` (`Shell::formatFilename1`).
- **The `.NGP` comes pre-linked for 0xA00000.** Read at that base, the pointers are valid without the `.PTR` (the `.PTR` only shifts to where the game
  loaded it). The native layer puts the file in a buffer at 0xA00000 and uses the usual `Ram` (`decodeObject` works unchanged).
- Root 0 = the monster (GROUP with the monster's id); root 1 = GROUP id 0 (HUD portraits and extras); then COLL_GRID and ANIM_MGR.

## Animation
- Main instance: the `CHAR_INSTANCE` (op 25) reachable from root 0 with the most animations. `character` at +0x20 (`numAnims` u16 @0,
  `numChannels` u16 @2, `numAnimTran` u16 @4 = number of ANIM_XFORM nodes under the instance, `animations[]` @0xC); initial
  channel values at `ci+4`.
- Animation `id` = the one in `animations[k]` with `head >> 18 == id` (the Monster stores the k-th as `m_anims[id]`, ids 0..299,
  `Monster::initAfterDbLoad`). `startTime` @4, `endTime` @8, `numChannels` u16 @0xC, curves @0x18. **Idle = 90 (0x5A)**
  (`StateIdle::chooseBaseIdle`; 0x5F tired, 0x60 with special). Time in frames of 60/s; Congar's idle has 160.
- Each curve writes `val[dataIdx]` (FORMATS.md, "Animation (curves in the `.NGP` and the runtime mixer)"). It matches `animOutput.val` from a fight in 128 of 130 channels (the remaining 2, 0.007, come from a blend layer).

## Traversal (part matrices)
Row vectors (`p' = p·M`), child = `local · pai`. Per node:
- **ANIM_XFORM (17):** visible = `+0xC`, or `val[visidx]` (`+0x10`) if the channel was written; 0 = culls. Rotation = `-val` of the channels
  rX/rY/rZ (`+0x12..0x16`; with no channel, the vector at `+0x20`), matrix `mathfRotMatrixPRH` (= VU0 microprogram 0x4D0). Bits at
  `+0xC2`: bit 0 `L = pre·L` (`+0x40`), bit 1 `L = L·post` (`+0x80`). Then `m[3] += translação` (channels `+0x18..0x1C` or `+0x30`).
  Children at `+0xCC`, count at `+4`.
  **It only rebuilds if some channel is dirty:** `firstIdx` (s16 `+0x1E`) and the `animating` mask (u8 `+0xC1`); it rebuilds if some bit
  `b` of the mask is set and channel `firstIdx+b` was written. Otherwise the matrix is the file's, `atMat[matrixIdx]` (`ci+0xC`,
  index at `+0xC4`). In Robo-47 (`ram_1100`) 35 are rebuilt and 5 come from the file; without the rule the claws
  (indices 27 and 39) come out turned.
- **ANIM_SCALE (38):** reads `val` directly (without checking whether it was written); `pre(+0x40) · escala · post(t + 0x50)`; zero scale culls.
- GROUP (bit 0 of `+0xA`), LOD (the most detailed one `hierLod` would draw up close: the highest index with `switchOutDis` (`+0x24 + 16i`) > 0; Togera's costume 3 has a last level with 0, never drawn, and taking the last one gave the coarse mesh in A-pose), TRANSLATE, ROTATE, SCALE, SWITCH, CONTROL/ACTION_DATA,
  INTERACTIVE/DESTRUCTIBLE as in the native `Scene::walk`.

## Skeleton and palette
- **SKEL_BONE (35):** `numKids` +4, `skelOutputMatIdx` s16 +8, `isRootNode` +0xA, children +0xC, `restPoseInv` +0x10. Pushes the bone
  (`si+1`); if it is a root, it also pushes an identity (`mi+1`).
- The **next transform node** (ANIM_XFORM, TRANSLATE, ROTATE) with `si >= 0` pops: `smat[mi+1] = local · smat[mi]`,
  `paleta[osso.out] = restPoseInv · smat[mi+1]`, `si-1`, `mi+1`. The state is passed by value to each subtree.
- Address of each output: `animMatrixPtr[out]` (`ci+0x14`). The skinned OBJECT finds its block through `animPktPtr` (`ci+0x18`)
  `[OBJECT+0x68]` (DMA ref tag, +4 = block), matrix of slot `s` at `bloco + 0x10 + 0x40·s`.
- **Skinning:** 3 bones per vertex, `w1 = w`, `w2 = frac(w·2048)`, `w3 = 1 - w1 - w2`, slot = `(código & 0x7F) / 4`; then the object
  matrix. The normal rotates only by bone x.
- The assembled palette is equal to the one from a fight dump (`ram_1500`). In other frames the RAM palette is one frame behind
  `atMat` (not a model error).

## New skeleton (`tools/ngprig.py`)
The base `.NGP` keeps everything outside its main `CHAR_INSTANCE` (type code, shadow, reticle, root 1, COLL_GRID, sounds). A new
`CHAR_INSTANCE` is appended at the end of the file, and root 0 and the ANIM_MGR point at it (the old one stays in the file, unused).
- **Joints:** every joint of the skin that carries weights, a locator or a rigid mesh, plus its ancestors. Per joint: SKEL_BONE
  (`restPoseInv` = inverse of the `.glb` rest pose) followed by ANIM_XFORM (bits 1, pre-rotation = local rest rotation, rest angles
  0, channels rX rY rZ tX tY tZ consecutive from `firstIdx`, mask 0x3F, `matrixIdx` = its own `atMat` slot). The main root has
  `hasColl` (bit 4).
- **Palette:** blocks of up to 32 matrices (Jelly uses 32), one OBJECT per block, up to 5 textures each. A joint used by two
  blocks gets a second output (SKEL_BONE + TRANSLATE(0)).
- **Live rigid parts:** a rigid mesh whose local matrix against its joint changes in some action gets an ANIM_XFORM without
  SKEL_BONE (the game has many; Robo-47 has 18), then an ANIM_SCALE (scale channels, pivot 0), a GROUP and one rigid OBJECT per
  texture (header copied from the body, `+0x68` = `0xFFFFFFFF`, `polyPkt` on a packet that starts with its DMA tag). A part hidden
  in an action is scale 0 there (the kit exports the visibility channel that way). Other rigid meshes sit in the palette on
  their joint, as they appear in the first frame of the idle.
- **Channels:** 6 per joint, 9 per live rigid part (rotation, translation, scale), then 6 contact channels (ids 0x802..0x805,
  0x816, 0x817) from the height of those locators and the 7 AnimPappy channels (ids 1..7) copied from the base animation with
  the same id, stretched to the new length. The sounds come from that animation's header. A channel with no curve in an
  animation keeps the value the one before left (the game writes only the curves it has): when the base's animation of that
  id leaves some rotating bone without a curve, a joint the action does not key gets no curve either, so it holds the same way.
- **Layers:** a base animation with no curve on a translation channel, or whose translation curves are all 0 on channels
  the idle (90) keeps away from 0 (Togera: no curve, 18 of them, 5, 36-38, 150-156, 166, 251-256: looking around, flinches,
  leans; Ultra-V: zero curves, 18 of them, the same with 140 in place of 166), is a layer the game adds on top of the main
  animation, channel by channel. Its new
  animation holds only the rotation channels that leave the rest (rest angles are 0, so the values are deltas), and one
  static 0 when none does. Writing the full pose there adds the rest again for every active layer (with three active layers
  each translation comes out 4×: the body stretches).
- **Limits:** `animPktPtr` 0..63, bone code in a vertex 0..31, `skelStack` 5, `skelMatStack` 160, hier matStack 20, animation
  stack 16 KB (the tool warns above about 600 channels). Animation 191 is overwritten by the reticle. On Congar
  `initDynamics` builds 8 BoneSprings (the fur) on fixed `atMat` slots (4, 8, 11, 13, 20, 22, 26, 28), and `BoneSpring::update`
  writes the translation of those slots every frame (anchored on locators 0x816..0x81D), whatever transform owns them; on that
  base the rig numbers its transforms around those slots and leaves them as spare matrices no node draws. Everything else in the game reaches
  the body by id (channels, locators 0x802..0x832, attachments, animation ids < 300), and the native renderer never indexes a
  bone by number.

## Textures
- Slot `s` of the OBJECT: texId at `+0x50 + 2s`, TEX0 at `+0x70 + 0x30s` (how many: `+0x5A`, up to 5); the section's slot comes from the GIF tag
  (`Vtx::slot`).
- **For the monsters the `.NGP` numbers are already the file's own:** texId = the one in the `.TEX` package (or the `.RTX`, e.g.: Congar's texId 2 T8H),
  CBP = `tbp` of the `.RTX` CT32 palette. Zero offset in the 10 monsters and in the costumes (`tex.Pairing` finds 0/0).
- Linear pixels: `.TEX` at `+0x80`; `.RTX` at `+0x80` for the high formats (T8H/T4HL/T4HH) and `+0x10` for the rest. 256-color palette with the CSM1
  swap (bits 3 and 4) only for T8; T4 uses `csa·16 + k` in a 256 palette. GS alpha: `>= 0x80` = 255, otherwise `·2`; TCC 0 = opaque.

## GS state per node
Like the native `Scene::groupState`: the context is at `+4` (GROUP, TRANSLATE, ROTATE, SCALE) or `+8` (ANIM_XFORM, ANIM_SCALE); it applies
to the subtree. A+D packet with `+0x14 == 0x10000000`, `+0x18 == 0xE`, NLOOP at `+0x10`, pairs from `+0x20`: ALPHA_1 (0x42,
low byte), TEST_1 (0x47: ATE bit 0, ATST bits 1-3, AREF bits 4-11), ZBUF_1 (0x4E, ZMSK). Default: `0x44`, no test. The blend only
applies with the mesh's PRIM.ABE. Modes seen: `0x44` common, `0x48` additive (Kineticlops), `0x42` `Cd - Cs·As`, `0x46` `Cd·(1-As)`,
`0x81` `(Cd-Cs)·As`. The `Renderer` reproduces them with premultiplied color (opaque ones first, then the ones with ABE in model order) and
draws the background inside the RenderTexture for the modes that depend on the destination. UV offset: `+0x20/+0x24` of the node, or the
channels `+0x30/+0x32` with bit 0x800 at `+0xC`. In Kineticlops (costumes 0-2) these channels (142/143) come from animation 0x91, which
has only those two curves and loops on top of the main one (the idle writes 0 to them): U goes around once every 80 frames, V twice.
In the fight dump `build/dumps_live/ram_energy_robot.bin`, U and V are 0.637 and 1.275 (ratio 1:2).

## Framing
`Model::computeFraming(id)` samples the whole animation and fixes the box; without it the camera follows the idle ("dancing" zoom).

## Fire and lens flare
The effect textures come from `LVL/CENTRAL.TEX/.RTX` (`FxTextures`): Fireball = texId 5 (palette tbp 13); flare = texIds 54/4/55/56
(palettes 203/9/207/211, texInfo 15/17/18/19). Reverse engineering details in `75f5be1:docs/investigacoes/2026-10-21/fogo_agamo.md` and
`75f5be1:docs/investigacoes/2026-10-21/lens_flare_monstros.md`.
- **Fire (node op 22, HierParticleEmitter, preset +4 = 141 IdolHeadFlame).** Emitter E = position(+0x10)·m. Additive sprite particle,
  life 20 fields, size 7 + 8U, growth 1 − 1.5·min(age/10, 1), wind (0,0,3,2), drag 0.0390625, 2 per field, color from a
  table of 16 (age·3072 in 4.12), UV mirrored by 2 bits. A new system starts with 30 warm-up steps. The framing
  stretches the box 55 units above the emitter. Only 141 is simulated (AttachedFlames and the flying head are not).
- **Lens flare (node op 5, HierLight with isOn and hasLensFlare).** P = pos·m, D = beam·m; brightness I/W², size √I/W; directional:
  k = max(dot,0) + bw − 1, scale k/bw. 18 fixed sprites along C + t(S − C), additive, after Mode3D, no Z test
  (occlusion not reproduced: always visible). Monsters with a light: ROBOT0–2, MONKEY1–3, JELLY0, ASSBOSS1.

## Not reproduced
Fur and tail springs (`BoneSpring`: they stay in the animation pose), procedural look/head, animation blend layers and the game's
lighting (the `Renderer` uses a fixed directional light + ambient over the vertex color).

## For the select preview and the web viewer
- Select: the same `Model` + `Renderer` (one per player); switching costume = reloading the `.NGP` (~1 MB, plus a 10 MB buffer).
- Web: port `tools/pose.py` + `animcurve.py` (small) to JS; the textures and the mesh follow `tools/gltf.py`.
