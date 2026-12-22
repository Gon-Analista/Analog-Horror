"""Models Vecinito for the game, in Blender, from the same costume the
programme is shot with (vecinito3d.py):

  costume  the suits hung in Canal 9's wardrobe, by a hook through the head:
           nobody inside, one eye off its glue
  plush    the toy in the playroom, big as a child, slumped where it was
           left: one button eye; where the other was, threads and stuffing

Each is one still mesh with one texture (a draw call), its relief baked from
a sculpt of about a million faces.

Output: game/assets/models/vecinito_<name>.glb and, in game/assets/textures,
vecinito_<name>.png and vecinito_<name>_n.png.

    pip install bpy pillow scipy scikit-image
    python tools/gen_vecinito_3d.py [costume] [plush] [--blend <folder>]
"""
import argparse
import math
from pathlib import Path

import bpy  # (first: it brings mathutils)
import numpy as np

import sculpt3d as s3
from sculpt3d import Clay, Model, Noise3, smooth
from vecinito3d import (At, BOW, BUTTON, EAR, EYE, FELT, FUR, GLOVE, INSIDE, NOSE, PUPIL, SOLE, STUFFING, THREAD, Figure, rot)

SIZE = {"costume": 512, "plush": 512}
TRIS = {"costume": 2300, "plush": 1200}
SCALE = 0.88      # the suit, to fit under a door
HOOK = 1.925      # where Level._hook ends

COLOR = {FUR: (158, 118, 50), FELT: (186, 166, 126), EAR: (128, 84, 70), GLOVE: (184, 178, 160), BOW: (116, 22, 24), INSIDE: (9, 7, 7), EYE: (196, 184, 146),
         PUPIL: (10, 9, 9), NOSE: (16, 13, 13), THREAD: (22, 14, 13), SOLE: (40, 30, 22), STUFFING: (176, 168, 148), BUTTON: (34, 22, 18)}


def costume():
    f = Figure(hips=0.80, lean=9, sway=-2, head=(27, 7, -13), lift=0.03, legs=((34, 58), (22, 42)), empty=1.0, loose_eye=True, toes=10,
               pupils=((0.3, -0.9), (-0.2, -0.95)))
    f.hands = {n: dict(at=f.spine((0.36 * s, -0.10, -0.03 - 0.05 * s)) + [0, 0, -0.04], fingers=(0.05 * s, -1, -0.10), palm=(-s, 0, 0.5 * s), curl=0.35, spread=0.4,
                       pole=(0.6 * s, 0, 0.6)) for s, n in ((-1.0, "l"), (1.0, "r"))}
    return f.build()


def plush():
    p = {}

    def piece(name, tag):
        return p.setdefault(name, (tag, Clay()))[1]
    c = piece("body", FUR)
    body = At(rot(x=5, z=4), (0, 0.02, 0.05))
    body.ball(c, (0, 0.235, 0.0), (0.225, 0.250, 0.185), 0.03)
    body.ball(c, (0, 0.14, -0.01), (0.245, 0.150, 0.205), 0.06)
    body.ball(piece("belly", FELT), (0, 0.235, -0.052), (0.158, 0.185, 0.152), 0.01)
    for s, knee in ((-1.0, 0.02), (1.0, 0.0)):  # the legs, straight out, the feet fallen open
        toe = np.array([0.215 * s, 0.112 + knee, -0.375 + 0.05 * (s > 0)])
        c.chain([(0.115 * s, 0.105, -0.02), (0.165 * s, 0.098, -0.20), toe], [0.108, 0.088, 0.096], 0.03)
        foot = At(rot(x=6, y=-16 * s), toe)
        foot.ball(c, (0, 0.028, -0.020), (0.092, 0.115, 0.062), 0.02)
        foot.ball(piece("pads", FELT), (0, 0.025, -0.066), (0.066, 0.084, 0.032), 0.01)
    for s in (-1.0, 1.0):  # the arms, limp
        sh = body((0.195 * s, 0.375, 0.0))
        end = np.array([0.335 * s, 0.075, -0.10 - 0.05 * s])
        c.chain([sh, (sh + end) / 2 + [0.045 * s, 0.03, 0.01], end], [0.078, 0.070, 0.082], 0.03)
        piece("pads", FELT).ball(end + [-0.022 * s, -0.004, -0.058], (0.042, 0.048, 0.032))
    h = At(rot(x=20, y=5, z=15), body((0.012, 0.440, -0.03)))
    h.ball(c, (0, 0.190, 0.0), (0.232, 0.205, 0.200), 0.025)
    h.ball(c, (0, 0.120, -0.015), (0.215, 0.120, 0.180), 0.04)
    for s in (-1.0, 1.0):
        e = h.then(rot(z=(30 if s < 0 else 46) * s), (0.160 * s, 0.350, 0.02))
        e.ball(c, (0, 0.035, 0), (0.080, 0.075, 0.040), 0.02)
        e.ball(c, (0, 0.040, -0.040), (0.050, 0.046, 0.024), 0.008, True)
        e.ball(piece("ears", EAR), (0, 0.040, -0.010), (0.052, 0.048, 0.016))
    m = piece("muzzle", FELT)
    h.ball(m, (0, 0.125, -0.165), (0.118, 0.084, 0.082), 0.02)
    h.ball(piece("nose", NOSE), (0, 0.180, -0.236), (0.036, 0.024, 0.022))
    t = np.linspace(-1, 1, 13)
    x, y = 0.076 * t, 0.090 + 0.036 * t ** 2
    th = piece("thread", THREAD)
    line = [(a, b, h.front(m, a, b)) for a, b in zip(x, y)]
    h.chain(m, line, 0.0055, 0.004, True)
    h.chain(th, line, 0.0042, 0.001)
    for i in (1, 3, 5, 7, 9, 11):
        a, b, z = line[i]
        h.chain(th, [(a - 0.002, b - 0.014, z), (a, b, z - 0.003), (a + 0.002, b + 0.014, z)], 0.0034, 0.001)
    # The eye that is left, a button sewn on; and where the other one was.
    z = h.front(c, 0.085, 0.235)
    b = h.then(rot(y=-14, x=-4), (0.085, 0.235, z - 0.006))
    b.ball(piece("button", BUTTON), (0, 0, 0), (0.036, 0.036, 0.011))
    b.ball(piece("button", BUTTON), (0, 0, -0.013), (0.024, 0.024, 0.008), 0.004, True)
    for a, q in ((-0.008, 0.008), (0.008, -0.008)):
        b.chain(th, [(a, q, -0.007), (-a * 0.2, -q * 0.2, -0.0125), (-a, -q, -0.007)], 0.0028, 0.001)
    z = h.front(c, -0.085, 0.238)
    h.ball(c, (-0.085, 0.238, z), (0.030, 0.024, 0.022), 0.006, True)
    st = piece("stuffing", STUFFING)
    for a, q, r in ((-0.090, 0.234, 0.018), (-0.076, 0.226, 0.014), (-0.084, 0.214, 0.012)):
        h.ball(st, (a, q, z + 0.004), (r, r * 0.8, r), 0.01)
    down = h.r.T @ np.array([0, -1.0, 0])
    for a, ln in ((-0.098, 0.075), (-0.082, 0.110), (-0.070, 0.050)):
        o = np.array([a, 0.236, z - 0.008])
        h.chain(th, [o, o + down * ln * 0.5 + [0, 0, -0.012], o + down * ln + [0.004, 0, -0.012]], 0.0024, 0.001)
    # The bow, washed out.
    w = piece("bow", BOW)
    z = body.front(c, 0.0, 0.425) - 0.015
    for s in (-1.0, 1.0):
        body.ball(w, (0.052 * s, 0.415, z - 0.010), (0.048, 0.033, 0.017), 0.008, turn=rot(z=-14 * s))
    body.ball(w, (0, 0.415, z - 0.014), (0.017, 0.021, 0.017), 0.004)
    for tag_clay in p.values():  # sat flat
        tag_clay[1].ball((0, -1.0, 0), (30.0, 1.012, 30.0), 0.01, True)
    return p


VOXEL = {FUR: 0.0045, FELT: 0.0034, INSIDE: 0.007, THREAD: 0.0016, BOW: 0.0026, GLOVE: 0.0034, STUFFING: 0.0024, SOLE: 0.005}
# How the triangles are shared out, by the piece's surface; the thread needs next to none.
SHARE = {FUR: 1.0, FELT: 0.8, GLOVE: 1.9, BOW: 2.2, THREAD: 0.0, INSIDE: 0.35, EYE: 1.5, PUPIL: 2.0, NOSE: 2.2, SOLE: 0.5, EAR: 1.0, STUFFING: 2.5, BUTTON: 2.5}


def build(pieces, name):
    m = Model(["all"])
    tuft, crease, grain = Noise3(11, 0.30, 96, (1.8,)), Noise3(2, 2.0), Noise3(5, 0.10)
    limp = 1.0 if name == "costume" else 0.35
    size = {}
    for key, (tag, clay) in pieces.items():
        _v, f, _n = clay.mesh(0.012 if tag not in (THREAD, PUPIL, STUFFING) else 0.003)
        t = _v[f]
        size[key] = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2 * SHARE[tag]
    total = sum(size.values())

    def relief(tag):
        def d(v, n):
            if tag == FUR:  # matted tufts lying down, over cloth that has lost its shape
                q = tuft(v, (1.0, 0.45, 1.0))
                return 0.0040 * np.tanh(q) - 0.016 * limp * np.exp(-(crease(v, (1.0, 2.2, 1.0)) / 0.45) ** 2)
            return (0.0010 if tag in (FELT, GLOVE, BOW, EAR, STUFFING) else 0.0) * grain(v) - 0.004 * limp * (tag == GLOVE) * np.exp(-(crease(v, (3, 3, 3)) / 0.3) ** 2)
        return d
    for key, (tag, clay) in pieces.items():
        tris = max({THREAD: 90, PUPIL: 24, EYE: 60}.get(tag, 40), int(TRIS[name] * size[key] / total))
        m.sculpt(clay, VOXEL.get(tag, 0.003), tris, tag, lambda v: m.weights(len(v), "all"), relief(tag))
    return m


def paint(bake, size, low):
    rng = np.random.default_rng(6)
    pos, tag, ao, curve = bake("pos"), np.round(bake("tag")).astype(int), np.clip(bake("AO", 48), 0, 1), bake("curve")
    fine, soft = s3.flat_noise(rng, 0.6, size), s3.flat_noise(rng, 2.2, size)
    stain, big, strand = Noise3(8, 0.8)(pos), Noise3(9, 1.6)(pos), Noise3(12, 0.36, 96, (1.4,))(pos, (1.0, 0.3, 1.0))
    col = np.zeros((size, size, 3)) + 40.0
    for t, c in COLOR.items():
        s = tag == t
        col[s] = np.asarray(c, float) * (1 + 0.05 * fine[s] + 0.04 * soft[s])[:, None]

    def over(sel, c, k):
        k = np.clip(np.where(sel, k, 0), 0, 1)[..., None]
        nonlocal col
        col = col * (1 - k) + np.asarray(c, float) * k
    s = tag == FUR
    over(s, (206, 164, 84), 0.45 * smooth(0.0, 1.8, strand) + 0.35 * np.clip(curve, 0, 1))  # the tips, still mustard
    over(s, (74, 52, 24), 0.45 * smooth(-0.1, -1.9, strand) + 0.8 * np.clip(-curve, 0, 1))
    over(s, (66, 54, 38), 0.55 * smooth(0.5, 1.6, stain))
    over(s, (122, 114, 98), 0.40 * smooth(0.4, 1.8, big))  # gone grey
    for t in (FELT, GLOVE, EAR):
        over(tag == t, (108, 86, 56), 0.6 * smooth(0.2, 1.7, stain) + 0.25 * smooth(0.2, 1.4, big))
    over(np.isin(tag, (FELT, GLOVE, BOW)), (60, 46, 32), 0.7 * np.clip(-curve * 1.5, 0, 1))
    over(np.isin(tag, (EYE,)), (142, 112, 58), 0.6 * smooth(0.0, 1.5, stain))
    over(np.isin(tag, (FUR, SOLE)), (44, 36, 28), 0.55 * smooth(0.30, 0.0, pos[..., 1] / (1 if low else 0.5)))
    col *= (0.28 + 0.72 * ao ** 1.1)[..., None]
    return np.round(np.clip(col, 0, 255) / 5) * 5


def make(name, blend):
    s3.start()
    pieces = {"costume": costume, "plush": plush}[name]()
    m = build(pieces, name)
    v, f, tag, _w, chart = m.join()
    ob = s3.make_object("Vecinito", v, f)
    a = ob.data.attributes.new("tag", "FLOAT", "FACE")
    a.data.foreach_set("value", tag.astype(np.float32))
    s3.unwrap(ob, chart, np.select([np.isin(tag, (INSIDE, SOLE)), np.isin(tag, (EYE, PUPIL, NOSE, BUTTON))], [0.4, 1.4], 1.0))
    size = SIZE[name]
    bake = s3.Baker(ob, m, size, 0.016)
    bpy.context.scene.render.bake.margin = 4
    color, normal = (s3.TEX / ("vecinito_%s%s.png" % (name, k)) for k in ("", "_n"))
    s3.save_png(bake("NORMAL", 8) * 255, normal)
    s3.save_png(paint(bake, size, name == "costume"), color)
    bpy.data.objects.remove(bake.high)
    if name == "costume":  # hung: the hook in the top of the head, the feet just off the floor
        v = v * SCALE
        top = v[np.argmax(v[:, 1])]
        print("top %.3f, feet %.3f" % (v[:, 1].max(), v[:, 1].min()))
        crown = v[(tag_of(f, tag, len(v)) == FUR) & (v[:, 1] > top[1] - 0.10)].mean(0)
        v = v - [crown[0], v[:, 1].max() - HOOK, crown[2]]
    ob.data.vertices.foreach_set("co", s3.to_blender(v).astype(np.float32).ravel())
    ob.data.update()
    ob.data.validate()
    s3.show(ob, color, normal, 0.95)
    s3.export(s3.MODELS / ("vecinito_%s.glb" % name), ob)
    if blend:
        s3.save_blend((Path(blend) / ("vecinito_%s.blend" % name)).resolve())


def tag_of(f, tag, n):
    out = np.zeros(n, int)
    for q, t in zip(f, tag):
        out[list(q)] = t
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which", nargs="*", default=[], help="costume, plush (both if none)")
    ap.add_argument("--blend", help="folder to save the finished models in as .blend")
    args = ap.parse_args()
    for name in args.which or list(SIZE):
        make(name, args.blend)


if __name__ == "__main__":
    main()
