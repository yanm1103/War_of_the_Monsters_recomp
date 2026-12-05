#!/usr/bin/env python3
"""Copies the parts another monster's special attack or crowd control needs into a custom monster's own files.

  python tools/ngpgraft.py <files dir> <special> [--disc disc]     # e.g. mods/CJ/monsters/cj/files robo-47
  python tools/ngpgraft.py <files dir> --crowd <monster> [--disc disc]
  python tools/ngpgraft.py <files dir> --portrait [--disc disc]   # a HUD portrait for a model without one (Jelly, Final)

The game registers some models of a special only from the .NGP of the monster that owns it (docs/FORMATS.md, "Level object
ids"): on another body they do not exist. This tool copies them, from the owner's disc file, into the custom's .NGP (the one
`files` holds: <PREFIX>0.NGP, with its .PTR, .TEX and .RTX, changed in place), under ids of their own that the game ignores
and the port registers for that monster only (native/runtime/wotm_custom.inc, "special"):
- a weapon model (AddWeaponEpNode, ids 4000..4042) gets id + 0x100;
- a SpecFxAnim model (0x11F9, 0x11FA, 0x11FD, 0x11FE, 0x11FF, 0x1201) gets id + 0x80, with its animations in the ANIM_MGR;
- the locked reticle's sprite (LOCK_RETICLE) goes under the custom's own locked reticle, in place of what is there.
Each part is the closed range of the source image that holds its subtree (no pointer out of it), appended at the end of the
image with the same alignment; the parts hang under a new copy of root 1 (the attachments group) and the animated ones join
a new ANIM_MGR. Their textures go to the end of the .TEX with ids after the custom's, and their palettes to the end of the
.RTX. --crowd (monster.json "crowd") copies the model of the owner's crowd control, with its animation 164: the game finds it by
its id alone (type + 3, the attachment of StateCrowdControl's fxEp and of its animation handle), so the copy takes the id of the
custom's type and the place of the base's own in the attachments group and in the ANIM_MGR. --portrait gives a model without a
HUD portrait (JELLY0, FINAL0: their type + 7 and + 8 pieces have no texture) Togera's two portrait pieces under the model's ids,
and a 128x64 portrait entry in its .RTX that the kit's portrait PNG then replaces (graft_portrait). Running it again on files that already have the parts changes nothing.
Only the standard library; it reads the user's disc (nothing of the game goes to the repo).
"""
import bisect
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mechamon  # noqa: E402
import ngp  # noqa: E402
import tex  # noqa: E402

B = ngp.LEVEL_BASE
WEAPON_SHIFT, FX_SHIFT = 0x100, 0x80
FX_IDS = (0x11F9, 0x11FA, 0x11FD, 0x11FE, 0x11FF, 0x1201)
# special (monster.json "special") -> (source file stem, ids of the source's nodes to copy)
SPECIALS = {
    "robo-47": ("ROBOT0", (4005, 0x11FF)),   # the missile (weapon type 13) and the shock dome it opens on impact
}
# crowd control (monster.json "crowd") -> (source file stem, the owner's type bits): the model is the attachment type + 3
CROWDS = {
    "robo-47": ("ROBOT0", 0x40),
}
CROWD_ID = 3
# the locked reticle: the reticle (attachment id type + 5) is a SWITCH on Monster::m_reticleState whose child 2 (locked) is a
# CHAR_INSTANCE (id type + 5) spinning an ANIM_XFORM with Monster::m_anims[191]. Robo-47's has a sprite under it, which the
# RobotSpecial spins faster when locked; Ultra-V's has a NULL. These specials copy the owner's sprite under the custom's.
LOCK_RETICLE = ("robo-47",)
# animation ids the special's state only adds on top of the pose (its AnimBlends): the rig writes them as layers even where
# the base has them as plain animations (StateRobotSpecial::init: 166 and 167 aim, 161 the shot)
LAYERS = {
    "robo-47": (161, 166, 167),
}


class GraftError(Exception):
    pass


def own_id(i):
    return i + (FX_SHIFT if i in FX_IDS else WEAPON_SHIFT)


def all_nodes(img):
    out = []
    for r in img.roots():
        out += mechamon.subtree(img, r & 0x0FFFFFFF)
    return out


def find_node(img, id1):
    for n in all_nodes(img):
        if img.u32(n) >> 18 == id1 and img.u32(n) & 63 == 1:   # the GROUP the db visits
            return n
    return None


def lock_reticle_slot(img):
    """(address of the pointer to the locked reticle's visual, the node it points at), or None: the child of a root GROUP with
    id type + 5 that is a SWITCH, its child 2 (CHAR_INSTANCE), that one's first child (ANIM_XFORM), and its first child."""
    for r in img.roots():
        if img.u32(r) & 63 != 1:
            continue
        for k in range(img.u16(r + 8)):
            sw = img.u32(r + 0x20 + 4 * k) & 0x0FFFFFFF
            w = img.u32(sw)
            if w & 63 != 6 or (w >> 18) & 31 != 5 or w >> 18 >= 0x400 or img.u8(sw + 0xB) < 3:
                continue
            ci = img.u32(sw + 0xC + 8) & 0x0FFFFFFF
            if img.u32(ci) & 63 != 25 or img.u32(ci + 0x28) < 1:
                return None
            ax = img.u32(ci + 0x2C) & 0x0FFFFFFF
            if img.u32(ax) & 63 != 17 or img.u32(ax + 4) < 1:
                return None
            return ax + 0xCC, img.u32(ax + 0xCC) & 0x0FFFFFFF
    return None


def closed_range(img, slots, starts, node):
    """[lo, hi) holding the subtree of `node` and everything its pointers reach."""
    nodes = mechamon.subtree(img, node)

    def next_start(a):
        i = bisect.bisect_right(starts, a)
        return starts[i] if i < len(starts) else B + len(img.d)

    lo, hi = min(nodes), next_start(max(nodes))
    while True:
        changed = False
        for s in slots[bisect.bisect_left(slots, lo):bisect.bisect_left(slots, hi)]:
            t = img.u32(s) & 0x0FFFFFFF
            if t < lo:
                lo, changed = t, True
            elif t >= hi:
                hi, changed = next_start(t), True
        if not changed:
            return lo, hi, nodes


def crowd_shape(img, node):
    """The kinds of the nodes of the crowd control model at `node`: what tells the owner's from the base's."""
    return [img.u32(n) & 63 for n in mechamon.subtree(img, node)]


def crowd_slots(img, node):
    """(pointer slot of the attachments group, pointer slot of the ANIM_MGR) that hold the model at GROUP `node` and its
    CHAR_INSTANCE."""
    ci = [n for n in mechamon.subtree(img, node) if img.u32(n) & 63 == 25]
    kid, mgr = [], []
    for r in img.roots():
        r &= 0x0FFFFFFF
        if img.u32(r) & 63 == 1:
            kid += [r + 0x20 + 4 * k for k in range(img.u16(r + 8)) if img.u32(r + 0x20 + 4 * k) & 0x0FFFFFFF == node]
        elif img.u32(r) & 63 == 7:
            mgr += [r + 8 + 4 * k for k in range(img.u32(r + 4)) if img.u32(r + 8 + 4 * k) & 0x0FFFFFFF in ci]
    if len(ci) != 1 or len(kid) != 1 or len(mgr) != 1:
        raise GraftError("crowd control model at %#x: %d CHAR_INSTANCE, %d in the attachments group, %d in the ANIM_MGR (one each)" % (
            node, len(ci), len(kid), len(mgr)))
    return kid[0], mgr[0]


def graft(files, special, source, log=print):
    """Copies the parts of `special` into the files in `files`; `source(rel)` is the local path of a disc file ("MON/ROBOT0.NGP").
    False when they were already there."""
    if special not in SPECIALS:
        raise GraftError("no parts known for the special %r (only %s)" % (special, ", ".join(SPECIALS)))
    return _graft(files, *SPECIALS[special], special, None, source, log)


def graft_crowd(files, crowd, source, log=print):
    """Puts the crowd control model of `crowd` in the place of the base's. False when it was already there."""
    if crowd not in CROWDS:
        raise GraftError("no crowd control model known for %r (only %s)" % (crowd, ", ".join(CROWDS)))
    stem, bits = CROWDS[crowd]
    return _graft(files, stem, (), None, bits, source, log)


def _graft(files, stem, ids, special, crowd, source, log):
    src_path = {e: source("MON/%s%s" % (stem, e)) for e in (".NGP", ".PTR", ".TEX", ".RTX")}
    for e, p in src_path.items():
        if not p or not os.path.exists(p):
            raise GraftError("MON/%s%s is not on the disc" % (stem, e))
    ngps = [f for f in os.listdir(files) if f.upper().endswith("0.NGP")]
    if len(ngps) != 1:
        raise GraftError("%s: expected one <PREFIX>0.NGP, found %s" % (files, ngps or "none"))
    name = ngps[0][:-4]
    path = {e: os.path.join(files, name + e) for e in (".NGP", ".PTR", ".TEX", ".RTX")}
    for e, p in path.items():
        if not os.path.exists(p):
            raise GraftError("missing %s" % p)
    dst = ngp.Image.load(path[".NGP"])
    have = {dst.u32(n) >> 18 for n in all_nodes(dst)}
    todo = [i for i in ids if own_id(i) not in have]
    lock = lock_reticle_slot(dst) if special in LOCK_RETICLE else None
    if special in LOCK_RETICLE and not lock:
        log("%s: no locked reticle to fill (SWITCH id type + 5 with a CHAR_INSTANCE in child 2); skipped" % name)
    lock = lock if lock and dst.u32(lock[1]) & 63 != 0 else None   # an OBJECT there already: done
    src = ngp.Image.load(src_path[".NGP"])
    if crowd is not None:
        c_src = find_node(src, crowd + CROWD_ID)
        c_id = next(dst.u32(r) >> 18 for r in dst.roots() if dst.u32(r) & 63 == 1 and dst.u32(r) >> 18) + CROWD_ID
        c_dst = find_node(dst, c_id)
        if c_src is None or c_dst is None:
            raise GraftError("no crowd control model (%#x in %s, %#x in %s)" % (crowd + CROWD_ID, stem, c_id, name))
        if crowd_shape(src, c_src) == crowd_shape(dst, c_dst):
            log("%s: already has the crowd control model of %s" % (name, stem))
            return False
        c_slots = crowd_slots(dst, c_dst)
    elif not todo and not lock:
        log("%s: already has the parts of %s (%s)" % (name, special, ", ".join("%#x" % own_id(i) for i in ids)))
        return False

    jobs = []   # (old id or None for the locked reticle's visual, node in the source)
    for old in todo:
        node = find_node(src, old)
        if node is None:
            raise GraftError("%s has no node %#x" % (stem, old))
        jobs.append((old, node))
    if lock:
        s = lock_reticle_slot(src)
        if not s or src.u32(s[1]) & 63 != 0:
            raise GraftError("%s has no sprite in its locked reticle" % stem)
        jobs.append((None, s[1]))
    if crowd is not None:
        jobs.append((crowd + CROWD_ID, c_src))
    s0, s1, s2 = mechamon.read_ptr(src_path[".PTR"])
    d0, d1, d2 = mechamon.read_ptr(path[".PTR"])
    slots = sorted(B + x for x in s0)
    starts = sorted({src.u32(s) & 0x0FFFFFFF for s in slots} | {r & 0x0FFFFFFF for r in src.roots()})
    src_mgr = next(r for r in src.roots() if src.u32(r) & 63 == 7)
    src_cis = [src.u32(src_mgr + 8 + 4 * k) & 0x0FFFFFFF for k in range(src.u32(src_mgr + 4))]

    img = bytearray(dst.d)
    parts = []   # (old id, top node in the new image, char instances in the new image)
    texid_slots, tex0_slots, new_slots = [], [], []
    lock_new = None
    for old, node in jobs:
        lo, hi, nodes = closed_range(src, slots, starts, node)
        inside = set(range(lo, hi))
        outside = [s for s in slots if not lo <= s < hi and lo <= (src.u32(s) & 0x0FFFFFFF) < hi]
        cis = [c for c in src_cis if lo <= c < hi]
        extra = [s for s in outside if src.u32(s) & 0x0FFFFFFF not in (node, *cis)]
        if extra:
            raise GraftError("%s: the range %#x..%#x is reached from outside (%s)" % (
                "%#x" % old if old else "locked reticle", lo, hi, ", ".join("%#x" % s for s in extra[:4])))
        del inside
        while (B + len(img) - lo) & 0x7F:
            img.append(0)
        nb = B + len(img)
        img += src.d[lo - B:hi - B]

        def new(a, lo=lo, hi=hi, nb=nb):
            assert lo <= a < hi, hex(a)
            return a - lo + nb

        for s in slots[bisect.bisect_left(slots, lo):bisect.bisect_left(slots, hi)]:
            v = src.u32(s)
            struct.pack_into("<I", img, new(s) - B, (v & 0xF0000000) | new(v & 0x0FFFFFFF))
            new_slots.append(new(s))
        texid_slots += [(B + x, new(B + x)) for x in s1 if lo <= B + x < hi]
        tex0_slots += [(B + x, new(B + x)) for x in s2 if lo <= B + x < hi]
        if old is None:
            lock_new = new(node)
            log("locked reticle: %s's sprite %#x..%#x (%d bytes) at %#x" % (stem, lo, hi, hi - lo, nb))
            continue
        new_id = c_id if crowd is not None else own_id(old)
        renamed = 0
        for n in nodes:
            w = src.u32(n)
            if w >> 18 == old:
                struct.pack_into("<I", img, new(n) - B, (w & 0x3FFFF) | (new_id << 18))
                renamed += 1
        parts.append((old, new(node), [new(c) for c in cis]))
        log("%#x -> %#x: %s %#x..%#x (%d bytes) at %#x, %d nodes renamed, %d animated" % (
            old, new_id, stem, lo, hi, hi - lo, nb, renamed, len(cis)))

    # textures and palettes
    dtex_path = path[".TEX"]
    dtex = tex.parse(tex.read_file(dtex_path)[0])
    top = max(p.texId for p in dtex["packets"])
    olds = sorted({src.u16(s) for s, _ in texid_slots} - {0})
    new_ids = {o: top + 1 + i for i, o in enumerate(olds)}
    cbps = {tex.tex0_fields(struct.unpack_from("<Q", src.d, s - B)[0])["cbp"] for s, _ in tex0_slots}
    rtx, cbp_map = mechamon.build_rtx(path[".RTX"], src_path[".RTX"], cbps)
    texf = mechamon.build_tex(dtex_path, src_path[".TEX"], new_ids)
    for s, n in texid_slots:
        if src.u16(s):
            struct.pack_into("<H", img, n - B, new_ids[src.u16(s)])
    for s, n in tex0_slots:
        v = struct.unpack_from("<Q", src.d, s - B)[0]
        cbp = (v >> 37) & 0x3FFF
        struct.pack_into("<Q", img, n - B, (v & ~(0x3FFF << 37)) | (cbp_map.get(cbp, cbp) << 37))

    # root 1 (attachments group) and the ANIM_MGR: new copies with the parts added
    if crowd is not None:   # in the base's place: the pointers are already in the .PTR
        (_, node, cis), = parts
        if len(cis) != 1:
            raise GraftError("%s: %d CHAR_INSTANCEs in the crowd control model (one expected)" % (stem, len(cis)))
        for slot, to in zip(c_slots, (node, cis[0])):
            struct.pack_into("<I", img, slot - B, (dst.u32(slot) & 0xF0000000) | to)
    elif parts:
        roots = dst.roots()
        ri = next(i for i, r in enumerate(roots) if dst.u32(r) & 63 == 1 and dst.u32(r) >> 18 == 0)
        mi = next(i for i, r in enumerate(roots) if dst.u32(r) & 63 == 7)
        g, mgr = roots[ri] & 0x0FFFFFFF, roots[mi] & 0x0FFFFFFF
        kids = [dst.u32(g + 0x20 + 4 * k) for k in range(dst.u16(g + 8))] + [top for _, top, _ in parts]
        mechamon.pad16(img)
        ng = B + len(img)
        img += dst.d[g - B:g - B + 0x20] + struct.pack("<%dI" % len(kids), *kids)
        struct.pack_into("<H", img, ng + 8 - B, len(kids))
        new_slots += [ng + 0x20 + 4 * k for k in range(len(kids))]
        cis = [dst.u32(mgr + 8 + 4 * k) for k in range(dst.u32(mgr + 4))] + [c for _, _, cs in parts for c in cs]
        mechamon.pad16(img)
        nm = B + len(img)
        img += struct.pack("<II", dst.u32(mgr), len(cis)) + struct.pack("<%dI" % len(cis), *cis)
        mechamon.pad16(img)
        new_slots += [nm + 8 + 4 * k for k in range(len(cis))]
        struct.pack_into("<I", img, 4 + 4 * ri, ng)
        struct.pack_into("<I", img, 4 + 4 * mi, nm)
    if lock_new:   # the locked reticle's ANIM_XFORM points at the copied sprite (the pointer is already in the .PTR)
        v = dst.u32(lock[0])
        struct.pack_into("<I", img, lock[0] - B, (v & 0xF0000000) | lock_new)

    l0 = d0 + [s - B for s in new_slots]
    l1 = d1 + [n - B for _, n in texid_slots]
    l2 = d2 + [n - B for _, n in tex0_slots]
    ptr = bytearray()
    for lst in (l0, l1, l2):
        ptr += struct.pack("<I", len(lst)) + struct.pack("<%dI" % len(lst), *lst)
    ptr += b"\0" * 16
    if len(ptr) > 0x30D40:
        raise GraftError(".PTR of %d bytes (the game takes up to 200000)" % len(ptr))
    for e, data in ((".NGP", img), (".PTR", ptr), (".TEX", texf), (".RTX", rtx)):
        with open(path[e], "wb") as f:
            f.write(data)
    log("%s: %d bytes; textures %s, palettes %s" % (name + ".NGP", len(img), new_ids, cbp_map))
    return True


PORTRAIT_DONOR = ("LIZARD0", 0x60)   # the disc model whose HUD portrait pieces are copied (Togera: 0x67, 0x68, RTX texId 3)
PORTRAIT_KS = (7, 8)                 # attachment type + 7 (normal face) and + 8 (rage): Monster::addAttachment -> +0x6860, +0x6864


def safe_nodes(img):
    """Every node reachable from the roots, skipping the ones whose fields run past the image (some models end in a short node)."""
    seen, order = set(), []
    for r in img.roots():
        st = [r & 0x0FFFFFFF]
        while st:
            n = st.pop()
            if n in seen or not img.ok(n, 4):
                continue
            seen.add(n)
            order.append(n)
            try:
                st.extend(reversed(mechamon.kids_of(img, n)))
            except struct.error:
                pass
    return order


def model_files(files):
    """{".NGP": path, ...} of the one model in `files` (any name: the port takes them by extension)."""
    ngps = [f for f in os.listdir(files) if f.upper().endswith(".NGP")]
    if len(ngps) != 1:
        raise GraftError("%s: expected one .NGP, found %s" % (files, ngps or "none"))
    stem = ngps[0][:-4]
    path = {e: os.path.join(files, stem + e) for e in (".NGP", ".PTR", ".TEX", ".RTX")}
    for p in path.values():
        if not os.path.exists(p):
            raise GraftError("missing %s" % p)
    return path


def rtx_portrait(rtx_path):
    """The HUD portrait entry of a .RTX (a high-format 128x64 packet), or None."""
    pk = [p for p in tex.parse(tex.read_file(rtx_path)[0])["packets"] if not p.is_palette() and (p.w, p.h) == (128, 64)]
    return pk[-1] if pk else None


def graft_portrait(files, source, log=print):
    """Gives the model in `files` the HUD portrait the game draws for it (Hud::update's switch, filled from the attachments
    type + 7 and type + 8): the two portrait pieces of the donor (PORTRAIT_DONOR) under the ids of the model's type, in the
    place of its own (Jelly and Final have them without a texture, Final under Jelly's ids), with a copy of the donor's portrait
    (a T8H 128x64 entry of the .RTX, under a texId after the model's) and its palette. The portrait PNG of the kit then replaces
    that picture. Returns the texId of the portrait in the .RTX; changes nothing when it already has one."""
    path = model_files(files)
    have = rtx_portrait(path[".RTX"])
    if have is not None:
        log("%s: already has a HUD portrait (texture %d of its .RTX)" % (os.path.basename(path[".RTX"]), have.texId))
        return have.texId
    stem, dbase = PORTRAIT_DONOR
    src_path = {e: source("MON/%s%s" % (stem, e)) for e in (".NGP", ".PTR", ".RTX")}
    for e, p in src_path.items():
        if not p or not os.path.exists(p):
            raise GraftError("MON/%s%s is not on the disc" % (stem, e))
    dst = ngp.Image.load(path[".NGP"])
    tbase = next((dst.u32(r) >> 18 for r in dst.roots() if dst.u32(r) & 63 == 1 and dst.u32(r) >> 18), None)
    if not tbase or tbase & 31:
        raise GraftError("%s: no type group among the roots" % os.path.basename(path[".NGP"]))
    d0, d1, d2 = mechamon.read_ptr(path[".PTR"])
    dslots = [B + x for x in d0]
    # where the pieces go: the pointers to the model's own type + 7 / + 8 OBJECTs (or, as in FINAL0, ones of another type)
    dnodes = safe_nodes(dst)
    place = {}
    for k in PORTRAIT_KS:
        targets = {n for n in dnodes if dst.u32(n) & 63 == 0 and 0x20 <= dst.u32(n) >> 18 < 0x400 and (dst.u32(n) >> 18) & 31 == k}
        place[k] = [s for s in dslots if dst.u32(s) & 0x0FFFFFFF in targets]
        if not place[k]:
            raise GraftError("%s: no attachment piece type + %d to put the portrait in" % (os.path.basename(path[".NGP"]), k))

    src = ngp.Image.load(src_path[".NGP"])
    s0, s1, s2 = mechamon.read_ptr(src_path[".PTR"])
    slots = sorted(B + x for x in s0)
    starts = sorted({src.u32(s) & 0x0FFFFFFF for s in slots} | {r & 0x0FFFFFFF for r in src.roots()})
    snodes = safe_nodes(src)
    img = bytearray(dst.d)
    new_slots, texid_slots, tex0_slots, tops = [], [], [], {}
    for k in PORTRAIT_KS:
        node = next((n for n in snodes if src.u32(n) >> 18 == dbase + k and src.u32(n) & 63 == 0), None)
        if node is None:
            raise GraftError("%s has no portrait piece %#x" % (stem, dbase + k))
        lo, hi, nodes = closed_range(src, slots, starts, node)
        while (B + len(img) - lo) & 0x7F:
            img.append(0)
        nb = B + len(img)
        img += src.d[lo - B:hi - B]

        def new(a, lo=lo, nb=nb):
            return a - lo + nb
        for s in slots[bisect.bisect_left(slots, lo):bisect.bisect_left(slots, hi)]:
            v = src.u32(s)
            struct.pack_into("<I", img, new(s) - B, (v & 0xF0000000) | new(v & 0x0FFFFFFF))
            new_slots.append(new(s))
        texid_slots += [(B + x, new(B + x)) for x in s1 if lo <= B + x < hi]
        tex0_slots += [(B + x, new(B + x)) for x in s2 if lo <= B + x < hi]
        w = src.u32(node)
        struct.pack_into("<I", img, new(node) - B, (w & 0x3FFFF) | ((tbase + k) << 18))
        tops[k] = new(node)
        log("portrait piece %#x -> %#x: %s %#x..%#x (%d bytes) at %#x" % (dbase + k, tbase + k, stem, lo, hi, hi - lo, nb))

    # the .RTX: the donor's portrait palette after the model's palettes, then the portrait itself (high formats: their own space)
    sdata = tex.read_file(src_path[".RTX"])[0]
    spk = tex.parse(sdata)["packets"]
    sp = rtx_portrait(src_path[".RTX"])
    ddata = tex.read_file(path[".RTX"])[0]
    dpk = tex.parse(ddata)["packets"]
    tdata = tex.read_file(path[".TEX"])[0]
    used = [p.texId for p in tex.parse(tdata)["packets"]] + [p.texId for p in dpk if not p.is_palette()]
    tid = max(used + [0]) + 1
    cbps = {tex.tex0_fields(struct.unpack_from("<Q", src.d, s - B)[0])["cbp"] for s, _ in tex0_slots}
    if len(cbps) != 1:
        raise GraftError("%s: portrait pieces with %d palettes (one expected)" % (stem, len(cbps)))
    pal = next(p for p in spk if p.is_palette() and p.tbp == next(iter(cbps)))
    blocks = lambda p: max(1, (p.w * p.h * 4) // 256)  # noqa: E731
    cbp = max([p.tbp + blocks(p) for p in dpk if p.is_palette()] + [0])
    hbp = max([p.tbp + blocks(p) for p in dpk if not p.is_palette()] + [0])
    last = dpk[-1]
    out = bytearray(ddata[:last.end])
    struct.pack_into("<I", out, last.off, ((last.end - last.off) >> 4) * 4)
    pk_pal = bytearray(sdata[pal.off:pal.end])
    struct.pack_into("<H", pk_pal, 0xA, cbp)
    struct.pack_into("<I", pk_pal, 0, (len(pk_pal) >> 4) * 4)
    pk_por = bytearray(sdata[sp.off:sp.end])
    struct.pack_into("<HH", pk_por, 0x8, tid, hbp)
    struct.pack_into("<I", pk_por, 0, 0)
    out += pk_pal + pk_por

    # the copied pieces point at them
    for _, n in texid_slots:
        struct.pack_into("<H", img, n - B, tid)
    for s, n in tex0_slots:
        v = struct.unpack_from("<Q", src.d, s - B)[0]
        v = (v & ~(0x3FFF << 37) & ~0x3FFF) | (cbp << 37) | (hbp + (v & 0x3FFF) - sp.tbp)
        struct.pack_into("<Q", img, n - B, v)
    for k in PORTRAIT_KS:   # in the place of the model's own pieces (the pointers are already in the .PTR)
        for s in place[k]:
            struct.pack_into("<I", img, s - B, (dst.u32(s) & 0xF0000000) | tops[k])

    l0 = d0 + [s - B for s in new_slots]
    l1 = d1 + [n - B for _, n in texid_slots]
    l2 = d2 + [n - B for _, n in tex0_slots]
    ptr = bytearray()
    for lst in (l0, l1, l2):
        ptr += struct.pack("<I", len(lst)) + struct.pack("<%dI" % len(lst), *lst)
    ptr += b"\0" * 16
    if len(ptr) > 0x30D40:
        raise GraftError(".PTR of %d bytes (the game takes up to 200000)" % len(ptr))
    for e, data in ((".NGP", img), (".PTR", ptr), (".RTX", out)):
        with open(path[e], "wb") as f:
            f.write(data)
    log("%s: HUD portrait as texture %d of %s (palette at %d, picture at %d)" % (
        os.path.basename(path[".NGP"]), tid, os.path.basename(path[".RTX"]), cbp, hbp))
    return tid


def main(argv):
    if len(argv) < 2 or argv[0].startswith("-") or (argv[1] == "--crowd" and len(argv) < 3):
        print(__doc__)
        return 1
    disc = argv[argv.index("--disc") + 1] if "--disc" in argv else "disc"
    try:
        def source(rel):
            return os.path.join(disc, *rel.split("/"))
        if argv[1] == "--crowd":
            graft_crowd(argv[0], argv[2], source)
        elif argv[1] == "--portrait":
            graft_portrait(argv[0], source)
        else:
            graft(argv[0], argv[1], source)
    except GraftError as e:
        print("ngpgraft:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
