#!/usr/bin/env python3
"""HUD portrait of a Save the Earth monster, rendered from its rig .glb with numpy (no Blender).

  python tools/ste/portrait.py <rig.glb> <shot.json> <portrait.png>

The shot is one object: {"clip": "a131", "frame": 100, "az": 60, "el": 8, "dist": 95, "headBone": ..., "jawBone": ...,
"look": [x, y, z], "jaw": 30, "keyE": 6, "rimE": 7, "key": [behind, right, below], where the key light comes from,
"lens": 50}. clip/frame: the pose (frames of 1/24 s); jaw: degrees more open; az/el/dist: the camera around the middle of head and jaw (+Y is the
monster's front, az 0 looks at its side). The portrait is 512x256, upside down as the game's .RTX keeps it: the face on the left, the "rage" version on the right.
"""
import io
import json
import math
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

FPS = 24.0      # frames of the shot
SS = 2          # supersampling
SIZE = 512
COMPS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
CTYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}


class Glb:
    def __init__(self, path):
        d = open(path, "rb").read()
        n = struct.unpack_from("<I", d, 12)[0]
        self.j = json.loads(d[20:20 + n])
        self.bin = d[20 + n + 8:]

    def acc(self, i):
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        dt = np.dtype(CTYPES[a["componentType"]])
        nc = COMPS[a["type"]]
        off = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = v.get("byteStride") or dt.itemsize * nc
        raw = np.frombuffer(self.bin, np.uint8, stride * (a["count"] - 1) + dt.itemsize * nc, off)
        idx = np.arange(a["count"])[:, None] * stride + np.arange(dt.itemsize * nc)[None]
        out = raw[idx].copy().view(dt).reshape(a["count"], nc)
        if a.get("normalized"):
            out = out / float(np.iinfo(dt).max)
        return out

    def image(self, i):
        v = self.j["bufferViews"][self.j["images"][i]["bufferView"]]
        o = v.get("byteOffset", 0)
        return Image.open(io.BytesIO(self.bin[o:o + v["byteLength"]])).convert("RGBA")


def trs(t, q, s):
    x, y, z, w = np.asarray(q, float) / np.linalg.norm(q)
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.asarray(s, float)[None]
    m[:3, 3] = t
    return m


def node_worlds(g, clip, time, jaw=None, deg=0):
    """World matrix of every node with the clip sampled at `time` (linear, Z up); `jaw`: a node turned `deg` more."""
    nodes = g.j["nodes"]
    val = [[n.get("translation", [0, 0, 0]), n.get("rotation", [0, 0, 0, 1]), n.get("scale", [1, 1, 1])] for n in nodes]
    an = next((a for a in g.j.get("animations", []) if a.get("name") == clip), None)
    if an is None:
        raise SystemExit("portrait: the model has no animation %s" % clip)
    cache = {}
    for ch in an["channels"]:
        k = {"translation": 0, "rotation": 1, "scale": 2}.get(ch["target"]["path"])
        if k is None:
            continue
        sm = an["samplers"][ch["sampler"]]
        if sm["input"] not in cache:
            cache[sm["input"]] = g.acc(sm["input"])[:, 0]
        t, v = cache[sm["input"]], g.acc(sm["output"]).astype(float)
        i = int(np.clip(np.searchsorted(t, time, "right") - 1, 0, len(t) - 1))
        if i + 1 >= len(t) or time <= t[0] or sm.get("interpolation") == "STEP":
            r = v[i]
        else:
            u = (time - t[i]) / (t[i + 1] - t[i])
            a, b = v[i], v[i + 1]
            if k == 1 and np.dot(a, b) < 0:
                b = -b
            r = a + (b - a) * u
        val[ch["target"]["node"]][k] = r
    local = [np.array(n["matrix"], float).reshape(4, 4).T if "matrix" in n else trs(*val[i]) for i, n in enumerate(nodes)]
    if jaw is not None and deg:
        a = math.radians(deg)
        local[jaw] = local[jaw] @ trs([0, 0, 0], [0, 0, math.sin(a / 2), math.cos(a / 2)], [1, 1, 1])
    up = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)   # glTF is Y up
    world = [None] * len(nodes)

    def walk(i, m):
        world[i] = m @ local[i]
        for c in nodes[i].get("children", []):
            walk(c, world[i])
    for r in g.j["scenes"][g.j.get("scene", 0)]["nodes"]:
        walk(r, up)
    return world


def triangles(g, world):
    """(positions, normals, uvs, texture index) of every posed triangle, one block per primitive."""
    out = []
    for i, n in enumerate(g.j["nodes"]):
        if "mesh" not in n or world[i] is None:
            continue
        for p in g.j["meshes"][n["mesh"]]["primitives"]:
            at = p["attributes"]
            pos = g.acc(at["POSITION"]).astype(float)
            ph = np.c_[pos, np.ones(len(pos))]
            nrm = g.acc(at["NORMAL"]).astype(float) if "NORMAL" in at else None
            if "skin" in n and "JOINTS_0" in at:
                sk = g.j["skins"][n["skin"]]
                ibm = g.acc(sk["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
                pal = np.array([world[j] @ ibm[k] for k, j in enumerate(sk["joints"])])
                w = g.acc(at["WEIGHTS_0"]).astype(float)
                w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
                m = (pal[g.acc(at["JOINTS_0"]).astype(int)] * w[:, :, None, None]).sum(1)
            else:
                m = np.repeat(world[i][None], len(pos), 0)
            pos = np.einsum("nij,nj->ni", m, ph)[:, :3]
            idx = g.acc(p["indices"])[:, 0].astype(int) if "indices" in p else np.arange(len(pos))
            idx = idx.reshape(-1, 3)
            if nrm is None:
                nrm = np.zeros_like(pos)
                fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
                for c in range(3):
                    np.add.at(nrm, idx[:, c], fn)
            else:
                nrm = np.einsum("nij,nj->ni", m[:, :3, :3], nrm)
            uv = g.acc(at["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in at else np.zeros((len(pos), 2))
            mat = g.j["materials"][p["material"]] if "material" in p else {}
            bt = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
            tex = g.j["textures"][bt["index"]]["source"] if bt else None
            out.append((pos[idx], nrm[idx], uv[idx], tex))
    return out


def sample(img, uv):
    """Bilinear, wrapping; colours in linear light, alpha x2 (the game's alpha goes up to 128)."""
    h, w = img.shape[:2]
    x, y = uv[:, 0] * w - 0.5, uv[:, 1] * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    a, b = img[y0 % h, x0 % w], img[y0 % h, (x0 + 1) % w]
    c, d = img[(y0 + 1) % h, x0 % w], img[(y0 + 1) % h, (x0 + 1) % w]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def raster(scr, invz, size, emit):
    """Z-buffer over screen triangles scr (n, 3, 2) with 1/depth invz (n, 3); emit(tri, ys, xs, bary) shades what may win and
    returns the mask of pixels that really cover. Returns the 1/depth buffer."""
    zb = np.zeros((size, size))
    for i in range(len(scr)):
        (ax, ay), (bx, by), (cx, cy) = scr[i]
        if not (invz[i] > 0).all():
            continue
        x0, x1 = max(0, int(min(ax, bx, cx))), min(size - 1, int(max(ax, bx, cx)) + 1)
        y0, y1 = max(0, int(min(ay, by, cy))), min(size - 1, int(max(ay, by, cy)) + 1)
        ar = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if x0 > x1 or y0 > y1 or abs(ar) < 1e-9:
            continue
        ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        px, py = xs + 0.5, ys + 0.5
        l1 = ((px - ax) * (cy - ay) - (py - ay) * (cx - ax)) / ar
        l2 = ((bx - ax) * (py - ay) - (by - ay) * (px - ax)) / ar
        l0 = 1 - l1 - l2
        z = l0 * invz[i, 0] + l1 * invz[i, 1] + l2 * invz[i, 2]
        ok = (l0 >= 0) & (l1 >= 0) & (l2 >= 0) & (z > zb[ys, xs])
        if not ok.any():
            continue
        yy, xx, zz = ys[ok], xs[ok], z[ok]
        bary = np.stack([l0[ok] * invz[i, 0], l1[ok] * invz[i, 1], l2[ok] * invz[i, 2]], 1) / zz[:, None]
        keep = emit(i, yy, xx, bary)
        zb[yy[keep], xx[keep]] = zz[keep]
    return zb


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def basis(fwd):
    side = unit(np.cross(fwd, [0, 0, 1.0]))
    return side, np.cross(side, fwd)


def render(glb, shot, texture=None):
    """RGBA float image (SIZE x SIZE, sRGB) of the shot."""
    g = Glb(glb)
    names = {n.get("name"): i for i, n in enumerate(g.j["nodes"])}
    world = node_worlds(g, shot["clip"], shot.get("frame", 0) / FPS, names.get(shot.get("jawBone", "Bip01_Jaw")), shot.get("jaw", 0))
    bone = lambda k, d: world[names[shot.get(k, d)]][:3, 3]
    tgt = (bone("headBone", "Bip01_Head") + bone("jawBone", "Bip01_Jaw")) / 2 + np.array(shot.get("look", [0, 0, 0]), float)
    az, el = math.radians(shot.get("az", 90)), math.radians(shot.get("el", 10))
    eye = tgt + np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)]) * shot.get("dist", 50)
    fwd = unit(tgt - eye)
    side, cup = basis(fwd)
    blocks = triangles(g, world)
    P = np.concatenate([b[0] for b in blocks])
    N = np.concatenate([b[1] for b in blocks])
    UV = np.concatenate([b[2] for b in blocks])
    T = np.concatenate([np.full(len(b[0]), -1 if b[3] is None else b[3]) for b in blocks])
    texs = {}
    for t in set(T.tolist()) - {-1}:
        a = np.asarray(Image.open(texture).convert("RGBA") if texture else g.image(t)).astype(float) / 255
        a[..., :3] = np.where(a[..., :3] <= 0.04045, a[..., :3] / 12.92, ((a[..., :3] + 0.055) / 1.055) ** 2.4)
        a[..., 3] = np.minimum(a[..., 3] * 2, 1)
        texs[t] = a
    # lights: direction the light travels, energy, colour, casts a shadow
    z = np.array([0, 0, 1.0])
    kd = shot.get("key", [0.6, -0.5, 0.7])
    lights = [(unit(-fwd * kd[0] - side * kd[1] + z * kd[2]), shot.get("keyE", 4.0), np.ones(3)),
              (unit(fwd + side * 0.4 + z * 0.3), shot.get("rimE", 3.0), np.array([0.9, 0.95, 1.0])),
              (unit(-fwd * 0.5 - side * 0.8 - z * 0.2), 0.8, np.ones(3))]
    shadows = []
    S = 1024
    reach = shot.get("dist", 50) * 1.2
    for d, _, _ in lights:
        ls, lu = basis(d)
        q = P - tgt
        near = (np.abs(q) < reach * 2).all((1, 2))
        depth = 10 * reach - q @ d   # larger = closer to the light
        scr = np.stack([(q @ ls / reach + 1) * S / 2, (1 - q @ lu / reach) * S / 2], -1)
        zb = raster(scr[near], depth[near], S, lambda i, y, x, b: np.ones(len(y), bool))
        shadows.append((ls, lu, zb, reach))
    size = SIZE * SS
    q = P - eye
    depth = q @ fwd
    f = shot.get("lens", 50) / 18.0   # half of the 36 mm sensor
    with np.errstate(divide="ignore", invalid="ignore"):
        inv = np.where(depth > 1, 1 / depth, -1)
        scr = np.stack([(q @ side * inv * f + 1) * size / 2, (1 - q @ cup * inv * f) * size / 2], -1)
    buf = np.zeros((size, size, 4))

    def emit(i, y, x, b):
        al = np.ones(len(y))
        rgb = np.full((len(y), 3), 0.8)
        if T[i] >= 0:
            c = sample(texs[T[i]], b @ UV[i])
            rgb, al = c[:, :3], c[:, 3]
        keep = al >= 0.5
        n = b @ N[i]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        pos = b @ P[i]
        view = eye - pos
        view /= np.linalg.norm(view, axis=1, keepdims=True)
        n = np.where((n * view).sum(1, keepdims=True) < 0, -n, n)
        lit = np.array([0.25, 0.25, 0.28]) * 0.6 * np.ones((len(y), 1))
        spec = np.zeros((len(y), 3))
        for (d, e, col), (ls, lu, zb, rc) in zip(lights, shadows):
            nl = np.maximum(-(n @ d), 0)
            r = pos - tgt
            sx = np.clip(((r @ ls / rc + 1) * S / 2).astype(int), 0, S - 1)
            sy = np.clip(((1 - r @ lu / rc) * S / 2).astype(int), 0, S - 1)
            on = (10 * rc - r @ d) >= zb[sy, sx] - 1.2
            nl = nl * on
            h = view - d
            h /= np.linalg.norm(h, axis=1, keepdims=True)
            lit = lit + (nl * e / math.pi)[:, None] * col
            spec += (nl * e * 0.03 * np.maximum((n * h).sum(1), 0) ** 12)[:, None] * col
        c = np.clip(rgb * lit + spec, 0, 1)
        c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
        buf[y[keep], x[keep], :3] = c[keep]
        buf[y[keep], x[keep], 3] = 1
        return keep
    raster(scr, inv, size, emit)
    buf[..., :3] *= buf[..., 3:]
    out = buf.reshape(SIZE, SS, SIZE, SS, 4).mean((1, 3))
    out[..., :3] /= np.maximum(out[..., 3:], 1e-6)
    return out


def compose(rgba):
    """The disc's portrait style: black background, white glowing outline, the face and its "rage" version; upside down."""
    im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA").resize((256, 256), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255
    rgb, al = a[..., :3], a[..., 3:4]
    lum = np.array([0.299, 0.587, 0.114], np.float32)
    rgb = np.clip((rgb - 0.5) * 1.25 + 0.53, 0, 1)
    g = (rgb * lum).sum(-1, keepdims=True)
    rgb = np.clip(g + (rgb - g) * 1.15, 0, 1)
    v = (rgb * lum).sum(-1, keepdims=True)
    fire = np.concatenate([np.clip(v * 1.9, 0, 1), np.clip(v * 0.75 - 0.05, 0, 1), np.clip(v * 0.35 - 0.1, 0, 1)], -1)
    rage = np.clip(rgb * 0.6 + fire * 0.65, 0, 1)
    mask = Image.fromarray((al[..., 0] * 255).astype(np.uint8))
    halo = np.asarray(mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)[..., None] / 255
    edge = np.asarray(mask.filter(ImageFilter.MaxFilter(7))).astype(np.float32)[..., None] / 255
    glow = np.maximum(np.clip(halo * 1.3, 0, 1) * 0.85, edge)
    out = np.concatenate([glow * (1 - al) + c * al for c in (rgb, rage)], 1)
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGB").transpose(Image.FLIP_TOP_BOTTOM)


def make(glb, shot, out, texture=None):
    """texture: a PNG in place of the model's own."""
    compose(render(glb, shot, texture)).save(out)


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    with open(argv[1], encoding="utf-8") as f:
        shot = json.load(f)
    make(argv[0], shot[0] if isinstance(shot, list) else shot, argv[2])
    print("portrait -> %s" % argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
