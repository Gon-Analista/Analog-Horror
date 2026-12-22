"""Models La Presentadora in Blender: the hostess of Canal 9's children's
quiz, 1989. Too tall, the neck too long; a teal blazer with shoulder pads
like a coat hanger, a pleated skirt, a pussy bow, dead hair hanging to the collar; and
under the greasepaint a face pulled back over the bone: two sockets with
nothing in them but a speck of light, and a smile cut up into the cheeks
with far too many teeth, that never moves.

  Body  everything but the face, one skin
  Face  the front of her head, laid flat on its texture so that
        presenter_face.gdshader can tear it like a bad signal

The rig is one loose bone per joint of PresenterModel, which moves them;
the joints' places are read from here.

Output: game/assets/models/presenter.glb and, in game/assets/textures,
presenter_body.png, presenter_body_n.png, presenter_face.png and
presenter_face_n.png.

    pip install bpy pillow scipy scikit-image
    python tools/gen_presenter_3d.py [--blend <file>]
"""
import argparse
import math
from pathlib import Path

import bpy  # (first: it brings mathutils)
import numpy as np
from mathutils import Matrix
from scipy.ndimage import gaussian_filter

import sculpt3d as s3
from sculpt3d import Clay, Model, Noise3, smooth

BODY_SIZE, FACE_SIZE = 1024, 256
SIDES = ((-1.0, "l"), (1.0, "r"))
HIPS = 1.0
SHOULDER = np.array([0.21, 1.59, 0.0])
UPPER, FORE = 0.46, 0.54
NECK = np.array([0, 1.65, 0.0])
HEAD = np.array([0, 1.88, 0.0])
# What each face is made of.
BLAZER, SKIRT, LINING, BOW, SKIN, NAIL, TIGHTS, HAIR, SHOE, MIC, CHROME, GOLD, FACE, SPECK = range(1, 15)
# The part of the head her face texture covers (across, up from the head's joint).
FACE_X, FACE_Y = (-0.088, 0.088), (-0.022, 0.222)


def joints():
    j = {"hips": [0, HIPS, 0], "spine": [0, HIPS + 0.05, 0], "neck": NECK, "head": HEAD, "hair": HEAD + [0, 0.10, 0.015]}
    for s, n in SIDES:
        j["thigh_" + n] = [0.09 * s, 0.95, 0]
        j["shin_" + n] = [0.09 * s, 0.47, 0]
        j["foot_" + n] = [0.09 * s, 0.02, 0]
        a = SHOULDER * [s, 1, 1]
        j["arm_" + n] = a
        j["fore_" + n] = a - [0, UPPER, 0]
        j["hand_" + n] = a - [0, UPPER + FORE, 0]
    return {k: np.asarray(v, float) for k, v in j.items()}


# --- the clothes ----------------------------------------------------------------------

TRUNK = np.array([
    (0.915, 0.182, 0.140, 0.142), (0.98, 0.168, 0.126, 0.130), (1.06, 0.140, 0.103, 0.104), (1.13, 0.124, 0.090, 0.090), (1.22, 0.132, 0.098, 0.093),
    (1.32, 0.150, 0.116, 0.100), (1.42, 0.160, 0.118, 0.104), (1.52, 0.160, 0.098, 0.100), (1.59, 0.120, 0.072, 0.082), (1.635, 0.062, 0.052, 0.060)])


def trunk_at(y):
    return [s3._pchip(TRUNK[:, 0], TRUNK[:, k], np.clip(y, TRUNK[0, 0], TRUNK[-1, 0])) for k in (1, 2, 3)]


def lapel(y):
    """Where the blazer opens: half width of the V at a height."""
    return np.interp(y, [1.185, 1.60], [0.0, 0.062])


def blazer():
    c = Clay().loft(TRUNK, power=2.3)
    for s, _n in SIDES:
        # The pads: flat, wide, square.
        c.bone((0.05 * s, 1.592, 0.004), (0.205 * s, 1.598, 0.004), 0.030, 0.040, k=0.03, squash=(1, 1, 1.5))
        c.ball((0.222 * s, 1.588, 0.004), (0.050, 0.040, 0.064), k=0.03)
        c.ball((0.068 * s, 1.40, -0.088), (0.050, 0.055, 0.032), k=0.05)
        # Pockets low on the front.
        c.bone((0.075 * s, 1.035, -0.092), (0.128 * s, 1.045, -0.052), 0.012, 0.012, k=0.004, squash=(1, 1.5, 0.7))
    # The edge where it closes, a little to one side.
    c.chain([(0.004, 1.185, -0.100), (0.012, 1.08, -0.104), (0.03, 0.92, -0.138)], [0.006, 0.007, 0.007], k=0.006)
    return c


def lapels(m):
    for s, _n in SIDES:
        rows = []
        for t in np.linspace(0, 1, 13):
            y = 1.605 - t * 0.415
            inner = lapel(y) - 0.003
            wide = np.interp(t, [0, 0.20, 0.34, 0.341, 0.42, 1.0], [0.030, 0.052, 0.062, 0.050, 0.072, 0.008])
            for u, lift in ((0, 0.010), (0.12, 0.016), (0.88, 0.017), (1, 0.007)):
                x = inner + wide * u
                w, f, _b = (float(q) for q in trunk_at(y))
                z = -f * (1 - min(0.98, abs(x) / w) ** 2.3) ** (1 / 2.3)
                z = min(z, -0.052 if y > 1.58 else z)
                rows.append((s * x, y + 0.012 * u * (t < 0.3), z - lift))
        faces = []
        for i in range(12):
            for k in range(3):
                q = (i * 4 + k, i * 4 + k + 1, i * 4 + k + 5, i * 4 + k + 4)
                faces.append(q if s > 0 else q[::-1])
        rows = np.array(rows)
        a, b, d = rows[list(faces[0][:3])]
        if np.cross(b - a, d - a)[2] > 0:
            faces = [q[::-1] for q in faces]
        m.raw(rows, faces, BLAZER, "spine")


def skirt(m):
    """Knife pleats from the waist to the knee, moved half by the hips, half
    by the legs under it."""
    cols, rows = 20 * 4, 9
    prof = np.array([0.0, 0.92, 1.0, 0.35])
    vs = []
    for inner in (0.0, 0.007):
        for y in np.linspace(1.03, 0.545, rows):
            t = (1.03 - y) / 0.485
            tuck = 0.030 * (1 - smooth(0.0, 0.26, t))  # (inside the blazer)
            w, d = 0.146 - tuck + 0.072 * t ** 0.8, 0.112 - tuck + 0.078 * t ** 0.8
            for i in range(cols):
                a = (i + 0.5 * (i % 4 == 2)) / cols * math.tau
                r = 1 + (prof[i % 4] - 0.5) * 0.15 * smooth(0.02, 0.5, t)
                vs.append((math.sin(a) * (w * r - inner), y + 0.006 * math.sin(a * 3 + 1) * t, -math.cos(a) * (d * r - inner)))
    vs = np.array(vs)
    faces, tags = [], []
    for lay in (0, 1):
        o = lay * rows * cols
        for i in range(rows - 1):
            for k in range(cols):
                l = (k + 1) % cols
                q = (o + i * cols + k, o + i * cols + l, o + (i + 1) * cols + l, o + (i + 1) * cols + k)
                a, b, d = vs[list(q[:3])]
                out = (np.cross(b - a, d - a) @ (a * [1, 0, 1]) > 0) == (lay == 0)
                faces.append(q if out else q[::-1])
                tags.append(LINING if lay else SKIRT)
    o = rows * cols
    for k in range(cols):  # the hem
        l = (k + 1) % cols
        faces.append(((rows - 1) * cols + k, (rows - 1) * cols + l, o + (rows - 1) * cols + l, o + (rows - 1) * cols + k)[::-1])
        tags.append(SKIRT)
    w = m.weights(len(vs))
    legs = 0.72 * smooth(0.98, 0.62, vs[:, 1])
    right = smooth(-0.07, 0.07, vs[:, 0])
    w[:, m.bones.index("hips")] = 1 - legs
    w[:, m.bones.index("thigh_l")] = legs * (1 - right)
    w[:, m.bones.index("thigh_r")] = legs * right
    mid = np.array([vs[list(q)].mean(0) for q in faces])
    chart = np.array(tags) * 10 + (np.arctan2(mid[:, 0], mid[:, 2]) // (math.tau / 4)).astype(int)
    m.raw(vs, faces, np.array(tags), w, chart)


def bow():
    c = Clay()
    for s, _n in SIDES:
        t = np.array(Matrix.Rotation(math.radians(14 * s), 3, "Z"))
        c.ball((0.056 * s, 1.588, -0.103), (0.050, 0.034, 0.021), k=0.008, turn=t)
        c.ball((0.074 * s, 1.594, -0.112), (0.026, 0.015, 0.014), k=0.008, cut=True, turn=t)
        for u in (-0.012, 0.0, 0.012):  # gathered into the knot
            c.bone((0.014 * s, 1.584 + u * 0.4, -0.120), (0.05 * s, 1.588 + u, -0.123), 0.0045, 0.002, k=0.005)
        c.chain([(0.012 * s, 1.57, -0.116), (0.034 * s, 1.50, -0.127), (0.040 * s + 0.008, 1.41, -0.134)], [0.010, 0.014, 0.0165], k=0.006, squash=(1.35, 1, 0.42))
    c.ball((0, 1.582, -0.115), (0.0175, 0.021, 0.016), k=0.003)
    return c


def sleeve(s):
    a = SHOULDER * [s, 1, 1]
    c = Clay()
    c.chain([a + [-0.012 * s, -0.004, 0], a + [0.006 * s, -0.05, 0], a + [0, -0.2, 0], a + [0, -UPPER + 0.03, 0], a + [0, -UPPER - 0.04, 0],
             a + [0, -UPPER - 0.25, 0], a + [0, -UPPER - 0.43, 0]], [0.052, 0.053, 0.044, 0.039, 0.039, 0.036, 0.037], k=0.02)
    c.bone(a + [0, -UPPER - 0.405, 0], a + [0, -UPPER - 0.440, 0], 0.0385, 0.0405, k=0.004)
    c.ball(a + [0, -UPPER - 0.488, 0], (0.032, 0.022, 0.032), k=0.002, cut=True)
    return c


# --- the skin ----------------------------------------------------------------------------

def wrist(s):
    a = SHOULDER * [s, 1, 1] - [0, UPPER, 0]
    c = Clay()
    c.chain([a - [0, 0.36, 0], a - [0, 0.46, 0], a - [0, FORE, 0], a - [0, FORE + 0.02, 0]], [0.0235, 0.018, 0.0165, 0.018], k=0.01)
    c.ball(a + [0.0135 * s, -0.515, 0.008], 0.0085, k=0.008)
    for u in (-0.006, 0.006):
        c.bone(a + [u, -0.40, -0.017], a + [u * 0.8, -0.545, -0.013], 0.0045, 0.004, k=0.005)
    return c


def open_hand(s):
    """Long, thin, a little curled; the palm looks where she looks."""
    o = SHOULDER * [s, 1, 1] - [0, UPPER + FORE, 0]
    skin, nails = Clay(), Clay()
    skin.ball(o + [0, -0.052, 0.002], (0.034, 0.052, 0.0115), k=0.01)
    skin.bone(o, o - [0, 0.03, 0], 0.0165, 0.018, k=0.012, squash=(1.1, 1, 0.8))
    for f in range(4):
        u = (f - 1.5) / 1.5
        k = o + [u * 0.026, -0.098 + 0.007 * abs(u) ** 2, 0.001]
        skin.bone(o + [u * 0.011, -0.018, 0.008], k + [0, 0, 0.004], 0.0038, 0.0062, k=0.006)  # the tendons on the back
        ln = [0.90, 1.0, 1.04, 0.86][f if s > 0 else 3 - f]
        p = [k, k + [u * 0.010, -0.078 * ln, -0.004], k + [u * 0.016, -0.136 * ln, -0.017], k + [u * 0.018, -0.178 * ln, -0.036]]
        skin.chain(p, [0.0088, 0.0070, 0.0062, 0.0050], k=0.004)
        for q, r in zip(p[:3], (0.0100, 0.0086, 0.0074)):
            skin.ball(q + [0, 0, 0.001], r, k=0.003)
        d = (p[3] - p[2]) / np.linalg.norm(p[3] - p[2])
        nails.chain([p[3] - d * 0.012, p[3] + d * 0.012, p[3] + d * 0.052], [0.0062, 0.0050, 0.0009], k=0.002)
    b = o + [-0.026 * s, -0.026, -0.004]
    p = [b, b + [-0.022 * s, -0.040, -0.014], b + [-0.030 * s, -0.082, -0.026], b + [-0.028 * s, -0.112, -0.038]]
    skin.chain([o + [-0.006 * s, -0.012, 0]] + p, [0.014, 0.0125, 0.0092, 0.0074, 0.0056], k=0.006)
    skin.ball(p[2], 0.0086, k=0.003)
    d = (p[3] - p[2]) / np.linalg.norm(p[3] - p[2])
    nails.chain([p[3] - d * 0.010, p[3] + d * 0.010, p[3] + d * 0.040], [0.0064, 0.0050, 0.0009], k=0.002)
    return skin, nails


def fist(s):
    """Round the microphone, the fingers so long they nearly go round twice."""
    o = SHOULDER * [s, 1, 1] - [0, UPPER + FORE, 0]
    skin, nails = Clay(), Clay()
    skin.ball(o + [0.010 * s, -0.050, 0.004], (0.0145, 0.050, 0.034), k=0.012)
    skin.bone(o, o + [0.004 * s, -0.03, 0], 0.0165, 0.018, k=0.012)
    for f in range(4):
        z = -0.026 + 0.0185 * f
        p = np.array([(0.012, -0.088, z), (0.008, -0.126, z - 0.002), (-0.026, -0.139, z - 0.004), (-0.054, -0.118, z - 0.006), (-0.052, -0.084, z - 0.008), (-0.030, -0.066, z - 0.009)])
        p = o + p * [s, 1, 1]
        skin.chain(p, [0.0094, 0.0084, 0.0077, 0.0070, 0.0064, 0.0052], k=0.0035)
        skin.ball(p[0], 0.0105, k=0.003)
        skin.ball(p[1], 0.0095, k=0.003)
        skin.ball(p[3], 0.0080, k=0.003)
        d = (p[5] - p[4]) / np.linalg.norm(p[5] - p[4])
        nails.chain([p[5] - d * 0.008, p[5] + d * 0.012, p[5] + d * 0.032 + [0, 0.008, 0]], [0.0062, 0.0048, 0.0009], k=0.002)
    p = o + np.array([(0.002, -0.022, -0.026), (-0.012, -0.050, -0.052), (-0.034, -0.070, -0.066), (-0.050, -0.090, -0.062)]) * [s, 1, 1]
    skin.chain(p, [0.0135, 0.0110, 0.0085, 0.0060], k=0.006)
    nails.chain([p[3], p[3] + [-0.008 * s, -0.012, 0.004], p[3] + [-0.014 * s, -0.036, 0.010]], [0.0062, 0.0048, 0.0009], k=0.002)
    return skin, nails


def neck():
    c = Clay()
    n = NECK
    c.chain([n + [0, -0.045, 0.012], n + [0, 0.02, 0.008], n + [0, 0.13, 0.006], n + [0, 0.27, 0.014]], [0.048, 0.034, 0.0285, 0.036], k=0.02)
    for s, _n in SIDES:
        c.chain([n + [0.008 * s, -0.026, -0.036], n + [0.016 * s, 0.08, -0.024], n + [0.027 * s, 0.25, 0.0]], [0.0085, 0.0070, 0.0085], k=0.007)
        c.bone(n + [0.014 * s, -0.030, -0.036], n + [0.08 * s, -0.022, -0.018], 0.0075, 0.007, k=0.01)
    c.chain([n + [0, 0.0, -0.027], n + [0, 0.12, -0.024], n + [0, 0.2, -0.018]], [0.007, 0.0095, 0.007], k=0.008)
    c.ball(n + [0, 0.128, -0.031], (0.009, 0.011, 0.007), k=0.006)
    return c


# --- the head -------------------------------------------------------------------------------

EYE = np.array([0.0345, 0.1335])
PARTING = 0.024  # (of her hair, to her right)
MOUTH_W, MOUTH_Y, MOUTH_UP = 0.0630, 0.0400, 0.0500


def smile(s):
    """The line of the mouth, s from -1 to 1 across it."""
    return s * MOUTH_W * (1 - 0.06 * s * s), MOUTH_Y + MOUTH_UP * np.abs(s) ** 2.1


def head():
    """In the head's own space (the joint at the top of the neck)."""
    c = Clay()
    c.ball((0, 0.160, 0.016), (0.080, 0.092, 0.096), k=0.02)
    c.ball((0, 0.118, -0.022), (0.069, 0.098, 0.074), k=0.03)
    c.ball((0, 0.050, -0.026), (0.049, 0.050, 0.057), k=0.03)
    c.ball((0, 0.003, -0.066), (0.014, 0.015, 0.016), k=0.024)
    for s, _n in SIDES:
        c.bone((0.047 * s, 0.032, 0.004), (0.012 * s, 0.001, -0.060), 0.009, 0.009, k=0.018)  # the jaw, sharp
        c.bone((0.034 * s, 0.104, -0.080), (0.066 * s, 0.116, -0.034), 0.0125, 0.0095, k=0.014)  # the cheekbones
        c.ball((0.060 * s, 0.058, -0.050), (0.015, 0.024, 0.024), k=0.020, cut=True)  # nothing under them
        c.bone((0.010 * s, 0.158, -0.090), (0.052 * s, 0.163, -0.068), 0.0085, 0.0070, k=0.012)  # the brow
        c.ball((0.070 * s, 0.158, -0.026), (0.010, 0.022, 0.022), k=0.02, cut=True)  # the temples
        c.ball((0.079 * s, 0.112, 0.016), (0.008, 0.026, 0.017), k=0.006)
    c.chain([(0, 0.155, -0.088), (0, 0.122, -0.100), (0, 0.100, -0.111)], [0.0075, 0.0068, 0.0076], k=0.012)
    for s, _n in SIDES:
        c.ball((0.0078 * s, 0.0965, -0.101), (0.0052, 0.0052, 0.0072), k=0.007)
        c.ball((0.0046 * s, 0.0905, -0.108), (0.0017, 0.0018, 0.0030), k=0.002, cut=True)
        # The sockets, and the skin drawn tight round them.
        c.ball((EYE[0] * s, EYE[1], -0.088), (0.0245, 0.0195, 0.014), k=0.010, cut=True)
        c.ball((EYE[0] * s, EYE[1] - 0.0005, -0.076), (0.0170, 0.0135, 0.034), k=0.005, cut=True)
    # The smile: the lips along it, a gash between them, the cheeks bunched
    # above its ends.
    t = np.linspace(-1, 1, 25)
    x, y = smile(t)
    z = c.front(x, y)
    for k, (up, r) in enumerate(((0.0088, 0.0040), (-0.0092, 0.0050))):
        c.chain(np.stack([x, y + up * (1 - 0.55 * np.abs(t) ** 3), z + 0.0012], 1), r * (1 - 0.45 * np.abs(t) ** 2), k=0.006)
    for s, _n in SIDES:
        c.chain([(0.052 * s, 0.100, float(c.front(0.052 * s, 0.100)[0]) + 0.002), (0.069 * s, 0.086, float(c.front(0.066 * s, 0.086)[0]) + 0.002)], [0.0085, 0.0055], k=0.010)
    c.chain(np.stack([x, y, z + 0.003], 1), 0.0076 * (1 - 0.62 * np.abs(t) ** 3), k=0.002, cut=True)
    n = 22
    s = np.sin(np.linspace(-1.33, 1.33, n))
    rng = np.random.default_rng(4)
    x, y = smile(s)
    z = np.interp(x, np.stack([smile(t)[0]])[0], z)
    for i in range(n):
        slope = math.atan2(2.1 * MOUTH_UP * abs(s[i]) ** 1.1 * np.sign(s[i]), MOUTH_W)
        turn = np.array(Matrix.Rotation(slope * 0.8, 3, "Z"))
        small = 1 - 0.45 * abs(s[i]) ** 2
        for up in (1, -1):
            r = np.array([0.0040 * small + 0.0002, 0.0050 * small * rng.uniform(0.85, 1.12), 0.0030])
            at = np.array([x[i], y[i], z[i] + 0.0038 + rng.uniform(-0.0006, 0.0008)]) + turn @ [0, up * 0.0047 * small, 0]
            c.ball(at, r, k=0.0004, turn=turn)
    return c


def hair():
    """What is left of the set after thirty years: the lacquer gone, parted
    to one side, flat on the skull and hanging lank to the collar, a few
    strings of it over one eye. (Her first one, a perm, made a clown of her.)"""
    rng = np.random.default_rng(17)
    mid, half = np.array([0, 0.158, 0.018]), np.array([0.083, 0.099, 0.099])
    c, skull = Clay(), head()
    c.ball(mid + [0, 0.002, 0.006], half, k=0.01)
    c.chain([(0, 0.13, 0.056), (0, 0.075, 0.058), (0, 0.035, 0.052)], [0.056, 0.046, 0.026], k=0.02, squash=(1.25, 1, 0.8))

    def lock(turn, start, end, thick, lift=1.0, over_face=False):
        """From the parting over the skull to the side it falls on (turn: 0 the
        face, 180 the nape), and straight down from there."""
        a = math.radians(turn)
        p0 = np.array([PARTING / half[0], 0, start])
        p0[1] = math.sqrt(max(0.05, 1 - p0[0] ** 2 - p0[2] ** 2))
        p1 = np.array([math.sin(a), -0.10, -math.cos(a)])
        pts = []
        for t in np.linspace(0, 1, 8):
            d = p0 * (1 - t) + p1 * t + [0, 0.25 * math.sin(math.pi * t), 0]
            pts.append(mid + d / np.linalg.norm(d) * half * (1.0 + 0.045 * lift))
        low, bend = pts[-1], rng.uniform(-0.008, 0.008, 2)
        for t in (0.25, 0.5, 0.75, 1.0):
            q = low + (np.array([low[0] * 0.80, end, low[2] * 0.80 + 0.004]) - low) * t
            pts.append(q + np.array([bend[0], 0, bend[1]]) * math.sin(t * 5))
        if over_face:  # (lying on her brow and her cheek, not in them)
            pts = np.array(pts)
            z = skull.front(pts[:, 0], np.maximum(pts[:, 1], 0.03))
            on = z > -0.29  # (where there is a face behind)
            pts[on, 2] = np.minimum(pts[on, 2], z[on] - 0.0035)
            pts[1:-1, 2] = np.minimum(pts[1:-1, 2], (pts[:-2, 2] + pts[2:, 2]) / 2)  # (it does not follow a socket in)
        n = len(pts)
        c.chain(pts, [thick * float(np.interp(i / (n - 1), [0, 0.2, 0.6, 1], [0.55, 1, 0.9, 0.36])) for i in range(n)], k=0.0022)
    for side in (-1, 1):
        for i in range(54):
            u = (i + 0.5) / 54
            turn = 66 + 112 * u + rng.uniform(-3, 3)
            lock(side * turn, -0.80 + 1.45 * u + rng.uniform(-0.05, 0.05), rng.uniform(-0.19, -0.06) - 0.02 * u,
                 rng.uniform(0.0048, 0.0078), rng.uniform(0.2, 1.5))
    c.ball((0, 0.086, -0.115), (0.068, 0.106, 0.092), k=0.006, cut=True)  # (the face stays clear)
    # The ones that came loose, over her left eye and down past the smile.
    for turn, end, thick in ((-60, -0.130, 0.0050), (-50, -0.060, 0.0046), (-41, -0.100, 0.0042), (-33, -0.030, 0.0036), (-25, 0.030, 0.0032), (-20, 0.085, 0.0030), (56, -0.085, 0.0042), (46, 0.060, 0.0032)):
        lock(turn, -0.80, end, thick, 1.5, True)
    return c


def leg(s):
    x = 0.09 * s
    hip, knee, ankle = np.array([x, 0.95, 0]), np.array([x, 0.47, 0]), np.array([x, 0.075, 0.018])
    c = Clay()
    c.chain([hip + [0, 0.03, 0], hip - [0, 0.12, 0], hip - [0, 0.32, 0], knee + [0, 0.06, 0]], [0.066, 0.063, 0.048, 0.0385], k=0.03)
    c.ball(knee + [0, 0.012, -0.010], (0.036, 0.044, 0.036), k=0.02)
    c.ball(knee + [0, 0.016, -0.034], (0.019, 0.024, 0.012), k=0.012)
    c.chain([knee - [0, 0.03, 0], knee + [0, -0.12, 0.013], knee + [0, -0.27, 0.010], ankle], [0.034, 0.039, 0.0255, 0.0205], k=0.022)
    for q in (-1, 1):
        c.ball(ankle + [0.017 * q, 0.008, 0], 0.0105, k=0.01)
    c.bone(ankle, ankle + [0, -0.032, -0.05], 0.022, 0.021, k=0.016)
    return c


def shoe(s):
    x = 0.09 * s
    c = Clay()
    c.chain([(x, 0.050, 0.030), (x, 0.040, -0.020), (x + 0.002 * s, 0.022, -0.080), (x - 0.002 * s, 0.015, -0.128), (x - 0.006 * s, 0.013, -0.158)],
            [0.030, 0.026, 0.026, 0.0215, 0.010], k=0.014, squash=(1.15, 0.8, 1))
    c.ball((x, 0.064, -0.034), (0.0235, 0.026, 0.052), k=0.006, cut=True)
    c.chain([(x, 0.045, 0.040), (x, 0.0, 0.046)], [0.0165, 0.0075], k=0.008)
    c.bone((x, -0.03, -0.3), (x, -0.03, 0.3), 0.030, 0.030, k=0.001, cut=True)
    return c


def shifted(c, by):
    by = np.asarray(by, float)
    c.ops = [((lambda p, g=fn: g(p - by)), lo + by, hi + by, k, cut) for fn, lo, hi, k, cut in c.ops]
    return c


def ease(m, names, v, at, half):
    w = m.weights(len(v))
    left = np.ones(len(v))
    for n, y in zip(names[:-1], at):
        k = smooth(y - half, y + half, v[:, 1])
        w[:, m.bones.index(n)] += left * k
        left = left * (1 - k)
    w[:, m.bones.index(names[-1])] += left
    return w


def build(m):
    fold, grain, skin_n = Noise3(21, 0.55), Noise3(5, 0.16), Noise3(8, 0.12)
    one = lambda bone: (lambda v: m.weights(len(v), bone))

    def cloth(v, n):
        """Creases: across the elbows and the waist, drawn from the buttons."""
        waist = np.exp(-((v[:, 1] - 1.12) / 0.07) ** 2) * (np.abs(v[:, 0]) < 0.17)
        elbow = np.exp(-((v[:, 1] - (SHOULDER[1] - UPPER)) / 0.08) ** 2) * (np.abs(v[:, 0]) > 0.17)
        k = 0.0011 + 0.0019 * np.maximum(waist, elbow)
        ridge = 1 - 2 * np.abs(np.tanh(fold(v, (0.8, 2.6, 0.8)) * 1.2))
        return k * ridge + 0.00022 * grain(v)

    def flesh(v, n):
        return 0.0005 * skin_n(v) + 0.0002 * grain(v)

    def spine_w(v):
        w = m.weights(len(v))
        k = smooth(0.94, 1.12, v[:, 1])
        w[:, m.bones.index("spine")] = k
        w[:, m.bones.index("hips")] = 1 - k
        return w
    m.sculpt(blazer(), 0.0032, 3000, BLAZER, spine_w, cloth)
    lapels(m)
    skirt(m)
    m.sculpt(bow(), 0.0019, 900, BOW, one("spine"), lambda v, n: 0.0007 * fold(v, (2, 2, 2)))
    gold = Clay()
    for y in (1.165, 1.075, 0.985):
        z = -float(trunk_at(y)[1])
        gold.ball((0.0, y, z - 0.007), (0.0125, 0.0125, 0.006), k=0.001)
    gold.ball((-0.112, 1.47, float(blazer().front(-0.112, 1.47)[0]) - 0.002), (0.016, 0.016, 0.007), k=0.001)  # the channel's pin
    m.sculpt(gold, 0.0018, 260, GOLD, one("spine"))
    m.sculpt(neck(), 0.0024, 800, SKIN, lambda v: _neck_w(m, v), flesh)
    hd = shifted(head(), HEAD)

    def face_tag(c, n):
        q = c - HEAD
        front = (n[:, 2] < -0.30) & (q[:, 2] < -0.012) & (q[:, 1] < 0.215) & (q[:, 1] > -0.015)
        front |= (np.abs(q[:, 0]) < 0.066) & (q[:, 2] < -0.045) & (q[:, 1] > 0.015) & (q[:, 1] < 0.17)  # (all of the mouth and the sockets)
        return np.where(front, FACE, SKIN)
    m.sculpt(hd, 0.0012, 5200, face_tag, one("head"), lambda v, n: 0.4 * flesh(v, n), chart=lambda c, n: (face_tag(c, n) == FACE).astype(int))
    m.sculpt(shifted(hair(), HEAD), 0.0019, 7000, HAIR, lambda v: ease(m, ["head", "hair"], v, [HEAD[1] + 0.055], 0.075), lambda v, n: 0.0005 * grain(v, (3, 0.3, 3)))
    ear, chrome = Clay(), Clay()
    for s, n in SIDES:
        ear.ball(HEAD + [0.086 * s, 0.066, -0.012], (0.0075, 0.0095, 0.0075), k=0.001)
        m.sculpt(sleeve(s), 0.0026, 1300, BLAZER, lambda v: ease(m, ["arm_" + n, "fore_" + n], v, [SHOULDER[1] - UPPER], 0.045), cloth)
        at = SHOULDER[1] - UPPER - FORE
        m.sculpt(wrist(s), 0.0018, 260, SKIN, lambda v: ease(m, ["fore_" + n, "hand_" + n], v, [at], 0.02), flesh)
        hand, nails = open_hand(s) if s < 0 else fist(s)
        m.sculpt(hand, 0.0013, 1500, SKIN, one("hand_" + n), lambda v, k: 0.5 * flesh(v, k), front=(1, 0, 0) if s > 0 else (0, 0, -1))
        m.sculpt(nails, 0.0010, 300, NAIL, one("hand_" + n))
        m.sculpt(leg(s), 0.0030, 1000, TIGHTS, lambda v: _leg_w(m, n, v))
        m.sculpt(shoe(s), 0.0020, 500, SHOE, one("foot_" + n))
    m.sculpt(ear, 0.0016, 200, GOLD, one("head"))
    # The microphone, through her fist, its head towards her mouth when she lifts it.
    o = SHOULDER - [0.022, UPPER + FORE + 0.100, 0]
    stick = Clay().chain([o + [0, 0, 0.075], o + [0, 0, -0.06], o + [0, 0, -0.105]], [0.0125, 0.0145, 0.0185], k=0.003)
    m.sculpt(stick, 0.0018, 260, MIC, one("hand_r"))
    chrome.ball(o + [0, 0, -0.130], 0.0270, k=0.001)
    chrome.bone(o + [0, 0, -0.106], o + [0, 0, -0.112], 0.0225, 0.0225, k=0.001)
    m.sculpt(chrome, 0.0016, 320, CHROME, one("hand_r"))


def _neck_w(m, v):
    w = m.weights(len(v))
    up, top = smooth(NECK[1] - 0.02, NECK[1] + 0.03, v[:, 1]), smooth(HEAD[1] - 0.045, HEAD[1] + 0.03, v[:, 1])
    for name, k in (("spine", 1 - up), ("neck", up * (1 - top)), ("head", up * top)):
        w[:, m.bones.index(name)] = k
    return w


def _leg_w(m, n, v):
    return ease(m, ["thigh_" + n, "shin_" + n, "foot_" + n], v, [0.47, 0.045], 0.035)


# --- paint --------------------------------------------------------------------------------------

def paint_body(bake):
    size = BODY_SIZE
    rng = np.random.default_rng(6)
    pos, tag, ao, curve = bake("pos"), np.round(bake("tag")).astype(int), np.clip(bake("AO", 32), 0, 1), bake("curve")
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    fine, soft, big = (s3.flat_noise(rng, k, size) for k in (0.6, 2.5, 14))
    col = np.zeros((size, size, 3)) + 60.0

    def fill(sel, c, grain=0.04, patches=0.04):
        col[sel] = np.asarray(c, float) * (1 + grain * fine[sel] + patches * soft[sel])[:, None]

    def over(sel, c, k=1.0):
        kk = np.clip(np.broadcast_to(np.asarray(k, float), sel.shape)[sel], 0, 1)[:, None]
        col[sel] = col[sel] * (1 - kk) + np.asarray(c, float) * kk
    teal = np.array([54, 84, 84.0])
    s = tag == BLAZER
    fill(s, teal)
    # A dogtooth so small it crawls on television.
    check = ((np.floor(y * 95) + np.floor((x + z * 0.7) * 95)) % 2) * ((np.floor(y * 190) % 2) * 0.5 + 0.5)
    over(s, teal * 0.70, 0.55 * check)
    trunk = s & (np.abs(x) < 0.17) & (z < -0.02)
    v = lapel(y)
    open_ = trunk & (y > 1.19) & (np.abs(x) < v + 0.004) & (z > -float(TRUNK[:, 2].max()) - 0.004)
    lap = trunk & (np.abs(x) > v - 0.004) & (np.abs(x) < v + 0.075) & (y > 1.185)
    over(open_ & ~(np.abs(x) > v + 0.001), (156, 152, 138))
    ruff = open_ & (np.abs(x) <= v + 0.001)
    over(ruff, (112, 108, 98), 0.6 * (np.sin(np.abs(x) * 700) > 0.3))
    over(lap & (np.abs(np.abs(x) - v) < 0.0025), teal * 0.3)
    fill(tag == SKIRT, (47, 52, 58))
    over(tag == SKIRT, (30, 34, 40), 0.5 * ((np.floor(y * 95) + np.floor(np.arctan2(x, z) * 22)) % 2))
    over((tag == SKIRT) & (y < 0.565), (24, 26, 30), 0.8)
    fill(tag == LINING, (14, 13, 15))
    fill(tag == BOW, (88, 16, 19), 0.05, 0.08)
    skin = np.array([168, 158, 146.0])
    fill(tag == SKIN, skin, 0.03, 0.05)
    over(tag == SKIN, (126, 98, 98), 0.30 * np.clip(big + 0.3, 0, 1))
    # The greasepaint stops at the neck; the fingers go black.
    over((tag == SKIN) & (y > HEAD[1] - 0.045), (178, 172, 160), 0.8 * smooth(HEAD[1] - 0.045, HEAD[1] - 0.005, y + 0.006 * soft))
    over((tag == SKIN) & (y > 1.6), (74, 48, 50), 0.55 * np.clip(-curve * 2.2, 0, 1))
    tips = SHOULDER[1] - UPPER - FORE
    ends = (tag == SKIN) & (y < tips)
    over(ends & (x < 0), (26, 18, 20), smooth(tips - 0.13, tips - 0.265, y + 0.008 * soft))
    over(ends & (x > 0), (26, 18, 20), smooth(-0.012, -0.05, x - SHOULDER[0]) * 0.85)
    fill(tag == NAIL, (16, 12, 14))
    fill(tag == TIGHTS, (70, 60, 58), 0.05, 0.05)
    # A ladder down each stocking.
    for sx in (-0.075, 0.108):
        w = 0.0055 * smooth(0.12, 0.5, y) * (y < 0.62)
        lad = (tag == TIGHTS) & (np.abs(x - sx - 0.006 * np.sin(y * 16)) < w) & (z < 0.01)
        over(lad, (150, 138, 128), 0.75)
        over(lad & ((np.floor(y * 260) % 2) == 0), (70, 60, 58), 0.7)
    s = tag == HAIR
    fill(s, (30, 20, 18))
    lit = np.clip(curve * 1.4 + 0.1, 0, 1) * (0.55 + 0.45 * np.sin(np.arctan2(x, z) * 70 + 2 * soft))
    over(s, (84, 54, 42), lit)
    over(s, (96, 90, 84), 0.4 * np.clip(big - 0.5, 0, 1) * lit)  # (going grey)
    fill(tag == SHOE, (74, 12, 14), 0.04, 0.05)
    over((tag == SHOE) & (y < 0.012), (18, 14, 14))
    fill(tag == MIC, (26, 26, 28))
    fill(tag == CHROME, (112, 114, 118))
    over((tag == CHROME) & (((np.floor(y * 420) + np.floor(x * 420)) % 2) == 0), (40, 41, 44))
    fill(tag == GOLD, (150, 118, 56))
    over((tag == GOLD) & (curve < 0), (70, 50, 24), 0.7)
    # Thirty years on a shelf: worn on every edge, dust and damp below.
    cloth = np.isin(tag, (BLAZER, SKIRT, BOW))
    over(cloth, (134, 138, 132), 0.42 * np.clip(curve * 1.6 - 0.12 + 0.12 * soft, 0, 1))
    over(cloth, (30, 26, 22), 0.45 * np.clip(big * 0.6 - 0.25, 0, 1))
    over(np.isin(tag, (SKIRT, TIGHTS, SHOE)), (36, 31, 26), 0.6 * smooth(0.62, 0.0, y))
    col *= (0.30 + 0.70 * ao ** 1.2)[..., None]
    return np.round(np.clip(col, 0, 255) / 5) * 5


def paint_face(bake):
    n = FACE_SIZE
    rng = np.random.default_rng(3)
    ao, curve = np.clip(bake("AO", 48), 0, 1), bake("curve")
    x, y = np.meshgrid(np.linspace(*FACE_X, n), np.linspace(*FACE_Y, n))
    fine, soft, big = (s3.flat_noise(rng, k, n) for k in (0.6, 2.2, 10))
    col = np.array([182, 178, 168.0]) * (1 + 0.025 * fine + 0.03 * soft + 0.03 * big)[..., None]
    ax = np.abs(x)

    def over(k, c):
        nonlocal col
        k = np.clip(k, 0, 1)[..., None]
        col = col * (1 - k) + np.asarray(c, float) * k
    ex, ey = (ax - EYE[0]), (y - EYE[1])
    # Blue to the brows, as it was done; what is left of the rouge.
    lid = np.exp(-(((ax - 0.036) / 0.021) ** 2 + ((y - 0.150) / 0.011) ** 2) ** 2)
    over(0.30 * lid * (1 + 0.2 * soft), (58, 72, 86))
    over(0.22 * np.exp(-(((ax - 0.053) / 0.0135) ** 2 + ((y - 0.099) / 0.0115) ** 2) ** 1.6) * (1 + 0.25 * soft), (120, 56, 56))
    brow = 0.1755 + 0.006 * np.sin((ax - 0.012) / 0.050 * math.pi) - 0.10 * np.maximum(ax - 0.052, 0)
    over(0.95 * np.exp(-((y - brow - 0.002 * (x > 0)) / 0.0017) ** 4) * (ax > 0.014) * (ax < 0.066), (36, 22, 20))
    # The sockets, the lashes painted round them, and all of it run.
    d = np.hypot(ex / 0.0190, ey / 0.0152)
    over(0.8 * np.exp(-np.maximum(d - 0.95, 0) ** 2 / 0.10), (40, 28, 32))
    over((d < 1.06) * 1.0, (5, 3, 4))
    ang = np.arctan2(ey, ex)
    lash = (np.sin(ang * 19) > 0.35) & (d > 1) & (d < 1.30 + 0.10 * np.sin(ang * 5)) & (ey > -0.002)
    over(lash * 0.8, (14, 10, 12))
    for s in (-1, 1):
        for q in range(8):
            cx = EYE[0] * s + rng.uniform(-0.014, 0.014)
            ln = rng.uniform(0.035, 0.125)
            t = (EYE[1] - 0.010 - y) / ln
            w = rng.uniform(0.0006, 0.0019)
            over(0.9 * np.exp(-((x - cx - 0.0018 * np.sin(y * 130 + q)) / w) ** 2) * (t > 0) * np.clip(1.1 - t, 0, 1) ** 0.5, (14, 10, 13))
    # The mouth: lipstick over its edges, teeth, the dark between them.
    s = np.clip(x / MOUTH_W, -1.12, 1.12)
    line = MOUTH_Y + MOUTH_UP * np.abs(s) ** 2.1
    slope = np.cos(np.arctan(2.1 * MOUTH_UP / MOUTH_W * np.abs(s) ** 1.1))
    dm = np.abs(y - line) * slope
    end = 1 - smooth(1.0, 1.10, np.abs(x) / MOUTH_W)
    lip = 0.0142 * (1 - 0.50 * np.abs(s) ** 2.4)
    smear = smooth(1.9, 0.9, dm / lip + 0.22 * soft) * (1 - smooth(1.02, 1.3, np.abs(x) / MOUTH_W))
    over(0.22 * smear, (112, 40, 44))
    over(end * smooth(1.06, 0.94, dm / lip + 0.03 * soft) * 0.95, np.array([74, 12, 18]))
    gap = 0.0088 * (1 - 0.58 * np.abs(s) ** 3)
    inside = (dm < gap) & (np.abs(x) < MOUTH_W * 1.0)
    over(inside * 1.0, (24, 7, 9))
    tooth = inside * smooth(-0.35, 0.05, curve) * smooth(0.0004, 0.0014, np.abs(y - line) * slope)
    over(tooth, np.array([178, 160, 118]))
    over(inside * smooth(0.62, 1.0, dm / gap) * 0.75, (92, 22, 26))
    # The paint has dried: cracks, thicker where the face would have moved.
    crack = np.abs(gaussian_filter(rng.standard_normal((n, n)), 3.2, mode="wrap"))
    crack = np.exp(-(crack / crack.std() / 0.045) ** 2)
    move = np.clip(0.25 + np.exp(-(((ax - 0.045) / 0.03) ** 2 + ((y - 0.08) / 0.04) ** 2)) + 0.8 * np.exp(-((y - 0.185) / 0.02) ** 2), 0, 1)
    over(0.55 * crack * move * ~inside * (d > 1.05), (74, 60, 58))
    over(0.6 * np.clip(-curve * 2.0 - 0.05, 0, 1) * ~inside * (dm > lip), (92, 72, 72))
    over(0.55 * smooth(0.058, 0.084, ax + 0.004 * soft), (104, 90, 86))
    over(0.5 * smooth(0.012, -0.018, y), (96, 80, 78))
    col *= (0.45 + 0.55 * ao)[..., None]
    # (a corner for the speck of light in each eye)
    col[-10:, :10] = (250, 246, 232)
    return np.round(np.clip(col, 0, 255) / 5) * 5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", help="also save the finished model as a .blend")
    args = ap.parse_args()
    s3.start()
    j = joints()
    m = Model(j)
    build(m)
    v, f, tag, w, chart = m.join()
    ob = s3.make_object("All", v, f)
    a = ob.data.attributes.new("tag", "FLOAT", "FACE")
    a.data.foreach_set("value", tag.astype(np.float32))
    # The face is not in the atlas (it has its own texture): shrunk to nothing.
    s3.unwrap(ob, chart, np.select([tag == FACE, np.isin(tag, (HAIR, TIGHTS, LINING)), tag == NAIL], [0.02, 0.75, 1.3], 1.0))
    bake = s3.Baker(ob, m, BODY_SIZE, 0.006)
    s3.save_png(bake("NORMAL", 4) * 255, s3.TEX / "presenter_body_n.png")
    s3.save_png(paint_body(bake), s3.TEX / "presenter_body.png")
    # Her face, flat on its own square.
    uv = np.empty(len(ob.data.loops) * 2, np.float32)
    layer = ob.data.uv_layers.active.data
    layer.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    idx = np.empty(len(ob.data.loops), np.int32)
    ob.data.loops.foreach_get("vertex_index", idx)
    on = np.repeat(tag == FACE, [len(q) for q in f])
    p = v[idx] - HEAD
    flat = np.stack([(p[:, 0] - FACE_X[0]) / (FACE_X[1] - FACE_X[0]), (p[:, 1] - FACE_Y[0]) / (FACE_Y[1] - FACE_Y[0])], 1)
    uv[on] = flat[on]
    layer.foreach_set("uv", uv.ravel())
    rig = s3.armature(j)
    body, face = s3.split(ob, v, f, w, {"Body": tag != FACE, "Face": tag == FACE}, m.bones, rig)
    fb = s3.Baker.__new__(s3.Baker)
    fb.low, fb.size, fb.reach, fb.high = face, FACE_SIZE, 0.004, bake.high
    s3.save_png(fb("NORMAL", 8) * 255, s3.TEX / "presenter_face_n.png")
    s3.save_png(paint_face(fb), s3.TEX / "presenter_face.png")
    bpy.data.objects.remove(bake.high)
    # The specks, deep in the sockets: part of the face, lit from its corner.
    vs, fs = [], []
    for s, _n in SIDES:
        c = HEAD + [EYE[0] * s - 0.003 * s, EYE[1] - 0.001, -0.066]
        r = 0.0021
        o = len(vs)
        vs += [c + np.array(q) * r for q in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, -1))]
        fs += [(o + 1, o, o + 4), (o + 2, o + 1, o + 4), (o + 3, o + 2, o + 4), (o, o + 3, o + 4)]
    speck = s3.make_object("speck", np.array(vs), fs)
    speck.data.uv_layers.new(name="UVMap").data.foreach_set("uv", np.full(len(fs) * 6, 0.0) + np.tile([0.015, 0.985], len(fs) * 3))
    speck.vertex_groups.new(name="head").add(list(range(len(vs))), 1.0, "REPLACE")
    s3.activate(face, speck)
    bpy.ops.object.join()
    s3.show(body, s3.TEX / "presenter_body.png", s3.TEX / "presenter_body_n.png")
    s3.show(face, s3.TEX / "presenter_face.png", s3.TEX / "presenter_face_n.png")
    s3.export(s3.MODELS / "presenter.glb", rig, body, face)
    if args.blend:
        s3.save_blend(Path(args.blend).resolve())


if __name__ == "__main__":
    main()
