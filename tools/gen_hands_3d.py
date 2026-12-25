"""The hands of the first-person view, sculpted in Blender ->
game/assets/models/hands.glb and game/assets/textures/hands.png (its alpha is
the roughness) and hands_n.png (relief).

    python tools/gen_hands_3d.py [--blend <file>]

A right hand (the left is its mirror image) with the bones of a real one,
closed on each thing it holds: every finger bends joint by joint until it
touches it. One mesh per grip, in the space of what it holds (the game's
axes, metres): hand_flashlight, hand_camcorder and hand_open (reaching for
something flat). Painted pale, to be tinted with each one's skin.

Needs Blender as a Python module: pip install bpy pillow scipy scikit-image
"""
import argparse
import logging
import math
from pathlib import Path

import bpy
import numpy as np
from scipy.ndimage import distance_transform_edt

import sculpt3d as s3
from sculpt3d import Clay, Model, Noise3, smooth

SIZE = 512
VOXEL = 0.0008
TRIS = 2400
SKIN = np.array([240, 231, 226]) / 255

# In the hand's own space: x towards the thumb, y towards the fingers, z out
# of the palm; the wrist at the origin. Index, middle, ring, little finger:
KNUCKLE = [(0.0265, 0.0890, -0.0010), (0.0060, 0.0905, -0.0030), (-0.0135, 0.0850, -0.0020), (-0.0300, 0.0760, 0.0015)]
BONES = [(0.0390, 0.0235, 0.0205), (0.0425, 0.0265, 0.0215), (0.0395, 0.0250, 0.0210), (0.0315, 0.0190, 0.0190)]
THICK = [1.0, 1.02, 0.96, 0.84]
SPREAD = [4.0, 0.0, -4.0, -9.0]  # degrees
LIMIT = [(-10, 82), (8, 100), (5, 48)]
# Half widths along a finger: at each joint and half way to the next.
WIDTH = [0.0096, 0.0091, 0.0088, 0.0083, 0.0080, 0.0076, 0.0062]
THUMB_ROOT = (0.0215, 0.0200, 0.0060)
THUMB = (0.0440, 0.0330, 0.0275)
THUMB_WIDTH = [0.0132, 0.0116, 0.0107, 0.0101, 0.0097, 0.0096, 0.0072]


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Grip:
    """Where the hand is on a thing. `y`, `z`: the hand's axes (fingers, out
    of the palm) in the thing's space; `palm` a point of the thing that lies
    on the palm at `at` (hand space, x and y); `arm`: where the forearm goes;
    `solid(p)`: how far outside the thing a point is; `thumb`: the points its
    three bones head for."""

    def __init__(self, y, z, palm, at, arm, solid, thumb, close=1.0, spread=0.6):
        z = unit(z)
        y = np.asarray(y, float)
        y = unit(y - z * (y @ z))
        self.m = np.stack([np.cross(y, z), y, z], 1)  # hand -> thing
        self.wrist = np.asarray(palm, float) - self.m @ np.array([at[0], at[1], 0.0125])
        self.arm = unit(self.m.T @ np.asarray(arm, float))
        self.solid = lambda p: solid(self.out(p))
        self.thumb = [self.into(q) for q in thumb]
        self.close = close
        self.spread = spread

    def out(self, p):
        return np.asarray(p) @ self.m.T + self.wrist

    def into(self, p):
        return (np.asarray(p, float) - self.wrist) @ self.m


def tube(radius):
    return lambda p: np.hypot(p[..., 0], p[..., 1]) - radius


def block(lo, hi, r=0.004):
    c, h = (np.array(lo) + hi) / 2, (np.array(hi) - lo) / 2 - r

    def fn(p):
        q = np.abs(p - c) - h
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
    return fn


GRIPS = {
    # A fist closed round the grip, the back of the hand outwards and the
    # forearm coming up from below: the fingers go over the top, the thumb
    # shuts the ring behind them. (Held from underneath, with the palm in
    # sight, it never looked held.)
    "hand_flashlight": Grip((-0.28, 0.80, -0.52), (-0.95, -0.30, 0.0), (0.0158, 0.0050, 0.010), (0.003, 0.086), (0.36, -0.62, 0.70), tube(0.0160),
                            [(0.024, 0.004, 0.064), (0.012, 0.024, 0.052), (-0.010, 0.024, 0.034)], spread=0.1),
    # Between the camcorder and its strap: the fingers over the top edge.
    "hand_camcorder": Grip((0.0, 0.80, -0.60), (-1.0, 0.0, 0.0), (0.0505, 0.007, 0.012), (0.000, 0.078), (0.24, -0.72, 0.62),
                           block((-0.043, -0.054, -0.094), (0.0505, 0.046, 0.102)), [(0.064, -0.010, 0.074), (0.062, 0.014, 0.094), (0.054, 0.034, 0.108)], spread=-0.35),
    # Palm down over something flat (its top at y = -0.0095).
    "hand_open": Grip((0.0, -0.10, -1.0), (0.0, -1.0, 0.0), (0.0, -0.002, 0.014), (0.000, 0.078), (0.12, -0.20, 0.96),
                      block((-0.030, -0.034, -0.082), (0.030, -0.0095, 0.002)), [(-0.040, -0.004, 0.036), (-0.043, -0.018, 0.008), (-0.038, -0.024, -0.018)], close=0.8),
}


def bend(g, k):
    """The joints of a finger, closed on the thing: points and, per bone,
    its direction and its back (away from the palm)."""
    s = math.radians(SPREAD[k]) * g.spread
    fwd = np.array([math.sin(s), math.cos(s), 0.0])
    palm = np.array([0, 0, 1.0])
    p, a = [np.array(KNUCKLE[k])], 0.0
    dirs, backs = [], []
    t = np.linspace(0.15, 1, 9)[:, None]
    for i, length in enumerate(BONES[k]):
        w = np.linspace(WIDTH[2 * i], WIDTH[2 * i + 2], 9) * THICK[k]
        lo, hi = LIMIT[i]
        for deg in np.arange(lo, hi * g.close, 1.0):
            b = a + math.radians(deg)
            d = fwd * math.cos(b) + palm * math.sin(b)
            if (g.solid(p[-1] + d * length * t) - w).min() < -0.0006 and deg > lo:
                break
        a = b
        p.append(p[-1] + d * length)
        dirs.append(d)
        backs.append(fwd * math.sin(b) - palm * math.cos(b))
    return np.array(p), dirs, backs


def lay_thumb(g):
    p = [np.array(THUMB_ROOT)]
    dirs, backs = [], []
    for i, (goal, length) in enumerate(zip(g.thumb, THUMB)):
        d = unit(goal - p[-1])
        w = THUMB_WIDTH[2 * i + 2]
        for _ in range(40):  # onto the thing, keeping its length
            q = p[-1] + d * length
            deep = w - 0.0006 - g.solid(q)
            e = np.eye(3) * 1e-4
            grad = unit(np.array([g.solid(q + v) - g.solid(q - v) for v in e]))
            if abs(deep) < 1e-4 or (i == 0 and deep < 0):
                break
            d = unit(q + grad * deep * 1.1 - p[-1])
        p.append(p[-1] + d * length)
        dirs.append(d)
        backs.append(unit(grad - d * (grad @ d)))
    return np.array(p), dirs, backs


def bones_of(clay, p, backs, width, thick, k):
    """One soft curve through the joints, tapering to the tip. The joints are
    rounded off and no bone shows: with knuckles standing out it looked like
    an alien's hand."""
    end = p[3] - unit(p[3] - p[2]) * width[6] * thick * 0.9
    q = [p[0], p[1], p[2], end]
    line, wide = [], []
    for i in range(3):
        t = np.linspace(0.0, 1.0, 7)[:-1] if i < 2 else np.linspace(0.0, 1.0, 7)
        for u in t:
            at = q[i] + (q[i + 1] - q[i]) * u
            for j in (1, 2):  # round the corner at this joint
                far = (i + u - j) / 0.4
                if abs(far) < 1:
                    into = unit(q[j - 1] - q[j]) * np.linalg.norm(q[j] - q[j - 1]) + unit(q[j + 1] - q[j]) * np.linalg.norm(q[j + 1] - q[j])
                    at = at + into * 0.1 * (1 - abs(far)) ** 2
            line.append(at)
            wide.append(np.interp((i + u) * 2, range(7), width) * thick)
    for n in range(len(line) - 1):
        clay.bone(line[n], line[n + 1], wide[n], wide[n + 1], k if n == 0 else 0.0015)
    for i in range(3):  # the soft pads inside
        w = width[2 * i + 1] * thick
        clay.ball((q[i] + q[i + 1]) / 2 - backs[i] * w * 0.2, w * 0.92, 0.006)


def sculpt(g):
    """The clay, and what the painter has to know."""
    c = Clay()
    # Forearm and wrist: wider than thick.
    a = g.arm
    side = unit(np.array([1.0, 0, 0]) - a * a[0])
    for s in (-1, 1):
        o = side * s
        c.chain([o * 0.0125 + [0, 0.012, -0.001], o * 0.0115 + a * 0.012, o * 0.0105 + a * 0.045, o * 0.0115 + a * 0.095], [0.0150, 0.0152, 0.0165, 0.0195], 0.012)
    c.ball(np.array([-0.0215, 0, -0.007]) + a * 0.014, 0.0065, 0.014)  # the wrist bone
    # The palm: one bone per finger, then flesh at its two sides.
    for i, q in enumerate(KNUCKLE):
        q = np.array(q)
        c.chain([[q[0] * 0.55, 0.012, -0.001], [q[0] * 0.86, 0.050, -0.003 + 0.001 * abs(i - 1.5)], q], [0.0125, 0.0118, 0.0108 * THICK[i]], 0.011)
    c.bone([0.0195, 0.024, 0.006], [0.0225, 0.056, 0.006], 0.0135, 0.0105, 0.012)
    c.bone([-0.0195, 0.018, 0.0055], [-0.0245, 0.056, 0.004], 0.0128, 0.0105, 0.012)
    c.bone([-0.018, 0.076, 0.004], [0.018, 0.081, 0.004], 0.0085, 0.0085, 0.008)
    c.bone([0.004, 0.035, -0.0020], [0.000, 0.074, -0.0020], 0.0118, 0.0108, 0.012)  # flesh over the bones of the back
    fingers = [bend(g, k) for k in range(4)]
    for k, (p, _d, backs) in enumerate(fingers):
        bones_of(c, p, backs, WIDTH, THICK[k], 0.009)
        c.ball(p[0] + [0, -0.002, -0.0012], 0.0098 * THICK[k], 0.012)  # its knuckle, under the flesh
    thumb = lay_thumb(g)
    p, _d, backs = thumb
    bones_of(c, p, backs, THUMB_WIDTH, 1.0, 0.012)
    # The web between thumb and index.
    c.bone(p[0] * 0.35 + p[1] * 0.65, np.array(KNUCKLE[0]) * [0.9, 0.80, 1], 0.0065, 0.0085, 0.013)
    nails = []
    for (q, dirs, backs), w in zip(fingers + [thumb], [WIDTH[5] * t for t in THICK] + [THUMB_WIDTH[5]]):
        nails.append((q[3] - dirs[2] * w * 1.08, dirs[2], backs[2], np.cross(dirs[2], backs[2]), w))
    return c, [f[0] for f in fingers] + [p], nails, [f[2] for f in fingers] + [backs]


def nail_mask(v, nails):
    """0..1 on a nail, and how near its root fold (0..1)."""
    on, fold = np.zeros(v.shape[:-1]), np.zeros(v.shape[:-1])
    for c, along, back, across, w in nails:
        q = v - c
        x, y, z = q @ across / (w * 0.70), q @ along / (w * 0.88), q @ back
        r = (np.abs(x) ** 3 + np.abs(y) ** 3) ** (1 / 3)
        up = z > w * 0.25
        on = np.maximum(on, up * (1 - smooth(0.92, 1.0, r)))
        fold = np.maximum(fold, up * np.exp(-((r - 1.1) / 0.13) ** 2) * (y < 0.75))
    return on, fold


def nearest(v, chains):
    """Which finger (0..4) or the palm (5) each point belongs to."""
    d = []
    for p in chains:
        best = np.full(len(v), 9.0)
        for a, b in zip(p[:-1], p[1:]):
            t = np.clip((v - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            best = np.minimum(best, np.linalg.norm(v - a - t[:, None] * (b - a), axis=1))
        d.append(best)
    d = np.array(d)
    k = d.argmin(0)
    root = np.array([(v - p[0]) @ unit(p[1] - p[0]) for p in chains])[k, np.arange(len(v))]
    return np.where((d.min(0) < 0.0145) & (root > np.where(k == 4, 0.018, 0.004)), k, 5)




def paint(pos, ao, curve, hands, used):
    """Colour and roughness of every texel, from where it is."""
    skin = np.broadcast_to(SKIN, pos.shape).copy()
    rough = np.full(pos.shape[:2], 0.62)
    soft, fine = Noise3(3, 0.12, octaves=(3.0,)), Noise3(5, 0.03, octaves=(1.5,))
    n = soft(pos)
    skin *= 1 - 0.035 * np.clip(n, -1.5, 1.5)[..., None] * [0.4, 1.0, 1.1]
    skin *= 1 + 0.02 * np.clip(fine(pos), -2, 2)[..., None]
    for (at, (_c, chains, nails, backs)) in hands:
        here = used & (np.abs(pos[..., 0] - at) < 0.2)
        v = pos[here] - [at, 0, 0]
        red = np.zeros(len(v))
        line = np.zeros(len(v))
        for k, (p, b) in enumerate(zip(chains, backs)):
            for j in range(0 if k < 4 else 1, 3):
                back = unit(b[j] + (b[j - 1] if j else b[j]))
                q = v - p[j] - back * 0.006
                red = np.maximum(red, np.exp(-((q ** 2).sum(-1)) / 0.0085 ** 2))
                if j:  # the folds: of the skin on the knuckle, and inside the joint
                    along = unit(p[j + 1] - p[j - 1])
                    q = v - p[j]
                    h, near = q @ along, np.linalg.norm(q, axis=-1) < 0.0125
                    out = q @ back
                    line = np.maximum(line, near * (out > 0.002) * 0.25 * np.maximum(np.exp(-((h - 0.0017) / 0.0007) ** 2), np.exp(-((h + 0.0017) / 0.0007) ** 2)))
                    line = np.maximum(line, near * (out < -0.001) * np.exp(-(h / 0.0008) ** 2))
            tip = np.linalg.norm(v - p[3], axis=-1)
            red = np.maximum(red, 0.8 * np.exp(-(tip / 0.010) ** 2))
        on, fold = nail_mask(v, nails)
        col = skin[here]
        col = col * (1 - red[:, None] * [0.0, 0.04, 0.04])
        col = col * (1 - line[:, None] * [0.08, 0.14, 0.15])
        col = col * (1 - 0.35 * fold[:, None] * [0.12, 0.24, 0.24])
        nail = SKIN * [1.04, 0.98, 0.97]
        for c, along, _back, _across, w in nails:  # a thin pale edge
            y = (v - c) @ along / (w * 0.88)
            near = np.linalg.norm(v - c, axis=-1) < w * 1.6
            nail = np.where((near & (y > 0.72))[:, None], SKIN * [1.0, 0.99, 0.95], nail)
        col = col * (1 - on[:, None]) + nail * on[:, None]
        skin[here] = col
        r = rough[here]
        rough[here] = r * (1 - on) + 0.36 * on
    crease = np.clip(-curve, 0, 1)[..., None]
    skin *= 1 - crease * [0.16, 0.26, 0.27]
    skin *= 1 + 0.05 * np.clip(curve, 0, 1)[..., None]
    skin *= (1 - (1 - np.clip(ao, 0, 1)) ** 1.3)[..., None] ** np.array([0.45, 0.62, 0.66])
    return np.round(np.clip(skin, 0, 1) * 56) / 56, rough


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", type=Path)
    ap.add_argument("--samples", type=int, default=48)
    a = ap.parse_args()
    logging.disable(logging.INFO)
    s3.start()
    bpy.context.scene.world.light_settings.distance = 0.03
    model = Model(["Hand"])
    hands = []
    for i, (name, g) in enumerate(GRIPS.items()):
        at = 0.4 * i
        made = sculpt(g)
        c, chains, nails, backs = made
        shift = np.array([at, 0, 0])

        class Moved:  # (the clay, set apart from the other hands')
            def mesh(self, voxel):
                v, f, n = c.mesh(voxel)
                on, fold = nail_mask(v, nails)
                return v + shift + n * (0.00025 * on - 0.00022 * fold)[:, None], f, n

        def chart(p, n):
            k = nearest(p - shift, chains)
            back = np.where(k < 5, 0.0, n @ [0, 0, -1.0])  # cut along the sides: no seam on a nail
            for j, (q, b) in enumerate(zip(chains, backs)):
                mid = (q[1:] + q[:-1]) / 2
                near = np.linalg.norm((p - shift)[:, None] - mid, axis=-1).argmin(1)
                back = np.where(k == j, np.einsum("ij,ij->i", n, np.array(b)[near]), back)
            return k * 2 + (back > -0.1)
        model.sculpt(Moved(), VOXEL, TRIS, i, lambda v: model.weights(len(v), "Hand"), chart=chart, front=(0, 0, 0))
        hands.append((at, made))
    v, f, tag, _w, ch = model.join()
    low = s3.make_object("low", v, f)
    s3.unwrap(low, ch)
    bake = s3.Baker(low, model, SIZE, reach=0.003)
    pos, ao, curve, normal = bake("pos"), bake("AO", a.samples), bake("curve"), bake("NORMAL")
    used = np.abs(pos).sum(-1) < 3.9 * 3  # (nothing baked: -4, turned)
    colour, rough = paint(pos, ao, curve, hands, used)
    near = distance_transform_edt(~used, return_distances=False, return_indices=True)
    rgba = np.concatenate([colour, rough[..., None]], -1)[near[0], near[1]]
    normal = np.where(used[..., None], normal, [0.5, 0.5, 1.0])
    s3.save_png(rgba * 255, s3.TEX / "hands.png")
    s3.save_png(normal * 255, s3.TEX / "hands_n.png")

    uv = np.empty(len(low.data.loops) * 2, np.float32)
    low.data.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    start = np.cumsum([0] + [len(q) for q in f])
    n = np.empty(len(v) * 3)
    low.data.vertices.foreach_get("normal", n)
    n = s3.from_blender(n.reshape(-1, 3))
    out = []
    for i, (name, g) in enumerate(GRIPS.items()):
        ids = np.nonzero(tag == i)[0]
        vs = np.unique(np.concatenate([f[k] for k in ids]))
        back = np.full(len(v), -1)
        back[vs] = np.arange(len(vs))
        o = s3.make_object(name, g.out(v[vs] - [hands[i][0], 0, 0]), [tuple(back[j] for j in f[k]) for k in ids])
        o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate([uv[start[k]:start[k + 1]] for k in ids]).ravel())
        o.data.normals_split_custom_set_from_vertices(s3.to_blender(n[vs] @ g.m.T).tolist())
        out.append(o)
    bpy.data.objects.remove(low)
    for name, g in GRIPS.items():  # for ViewModel.POSES
        print(name, "the cuff at", (g.wrist + g.m @ g.arm * 0.034).round(4), "the forearm towards", (g.m @ g.arm).round(3))
    s3.export(s3.MODELS / "hands.glb", *out)
    if a.blend:
        for i, o in enumerate(out):
            s3.show(o, s3.TEX / "hands.png", s3.TEX / "hands_n.png", 0.62)
            o.location.x = 0.25 * i
        s3.save_blend(a.blend.resolve())


if __name__ == "__main__":
    main()
