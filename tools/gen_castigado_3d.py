"""Models El Castigado in Blender: the pupil of the neighbourhood's school
who was stood facing the wall one morning of 1989 and whom nobody told he
could turn round. He went on growing, in there: 2.3 m of him, thin as a
coat stand, in the striped smock he wore at seven, the sleeves at his
elbows, one long sock fallen, his hair never cut again. His face is very
nearly a boy's: that is what is wrong with it. The forehead is open where
it has been beating on the wall, the nose set crooked, the eyes sunk and
staring up from under the hair; and the mouth, small and shut, opens down
to his chest.

  Body  everything but the face, one skin
  Face  the front of his head, painted flat on its own texture

The rig is one loose bone per joint of CastigadoModel, which moves them
(the mouth is one of them: "jaw"); the joints' places are read from here.

Output: game/assets/models/castigado.glb and, in game/assets/textures,
castigado_body.png, castigado_body_n.png, castigado_face.png,
castigado_face_n.png and castigado_face_e.png (what shows in the dark).

    pip install bpy pillow scipy scikit-image
    python tools/gen_castigado_3d.py [--blend <file>]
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

BODY_SIZE, FACE_SIZE = 1024, 512
SIDES = ((-1.0, "l"), (1.0, "r"))
HIPS = 1.12
SHOULDER = np.array([0.165, 1.77, 0.004])
UPPER, FORE = 0.50, 0.57
NECK = np.array([0, 1.83, 0.012])
HEAD = np.array([0, 2.02, -0.006])
JAW = np.array([0, 0.066, 0.010])  # (from the head's joint)
KNEE, ANKLE = 0.585, 0.085
HEM = 0.86  # where the smock ends, on him
SMOCK, INSIDE, BUTTON, SKIN, NAIL, HAIR, SOCK, SHOE, THROAT, FACE = range(1, 11)
FACE_X, FACE_Y = (-0.098, 0.098), (-0.050, 0.225)
EYE = np.array([0.0315, 0.112])
MOUTH_W, MOUTH_Y = 0.029, 0.031
MOUTH_Z = -0.083  # the lips, how far out
CHEST = 1.44  # where his back folds
KNUCKLE, JOINT = 0.104, 0.174  # down the hand


def joints():
    j = {"hips": [0, HIPS, 0], "spine": [0, HIPS + 0.06, 0], "chest": [0, CHEST, 0.02], "neck": NECK, "head": HEAD, "jaw": HEAD + JAW}
    for s, n in SIDES:
        j["thigh_" + n] = [0.075 * s, HIPS - 0.05, 0]
        j["shin_" + n] = [0.075 * s, KNEE, 0]
        j["foot_" + n] = [0.075 * s, ANKLE, 0.015]
        a = SHOULDER * [s, 1, 1]
        j["clav_" + n] = [0.035 * s, 1.765, 0.01]
        j["arm_" + n] = a
        j["fore_" + n] = a - [0, UPPER, 0]
        j["hand_" + n] = a - [0, UPPER + FORE, 0]
        j["fing_" + n] = a - [0, UPPER + FORE + KNUCKLE, 0]
        j["tips_" + n] = a - [0, UPPER + FORE + JOINT, -0.002]
    return {k: np.asarray(v, float) for k, v in j.items()}


# --- the smock ------------------------------------------------------------------------

TRUNK = np.array([
    (HEM, 0.180, 0.142, 0.150), (0.98, 0.163, 0.125, 0.132), (1.12, 0.144, 0.106, 0.112), (1.26, 0.128, 0.091, 0.098), (1.40, 0.130, 0.089, 0.100),
    (1.54, 0.139, 0.093, 0.110), (1.66, 0.143, 0.089, 0.112), (1.75, 0.128, 0.076, 0.098), (1.81, 0.090, 0.060, 0.074), (1.85, 0.050, 0.048, 0.054)])


def smock():
    c = Clay().loft(TRUNK, power=2.15)
    for s, _n in SIDES:
        c.ball(SHOULDER * [s, 1, 1] + [-0.022 * s, -0.004, 0], (0.036, 0.030, 0.042), k=0.04)
        c.ball((0.060 * s, 1.60, 0.096), (0.040, 0.075, 0.022), k=0.04)  # the shoulder blades, through it
        # The pockets, pulled out of shape.
        c.bone((0.055 * s, 1.02, -0.112), (0.112 * s, 1.03, -0.080), 0.014, 0.013, k=0.005, squash=(1, 2.6, 0.6))
    # The spine, a knob at a time, through the cloth: his back is what you see of him.
    for i, y in enumerate(np.linspace(1.20, 1.80, 11)):
        c.ball((0, y, 0.098 + 0.012 * math.sin((y - 1.2) / 0.6 * math.pi)), (0.011, 0.018, 0.007), k=0.020)
    # The placket down the front, buttoned up to the neck.
    c.chain([(0.0, 1.80, -0.062), (0.0, 1.60, -0.092), (0.0, 1.30, -0.092), (0.0, HEM + 0.01, -0.140)], [0.008, 0.009, 0.009, 0.010], k=0.008, squash=(2.0, 1, 0.6))
    # The collar: a band round the neck.
    c.chain([(math.sin(q) * 0.047, 1.848 - 0.010 * math.cos(q), 0.006 - math.cos(q) * 0.050) for q in np.linspace(0, math.tau, 17)], 0.0075, k=0.006, squash=(1, 1.7, 1))
    # Hollow from below.
    c.ball((0, HEM - 0.03, 0.0), (0.160, 0.150, 0.125), k=0.004, cut=True)
    # Its hem has gone, in bites.
    rng = np.random.default_rng(23)
    for a in np.linspace(0, math.tau, 15, endpoint=False):
        a += rng.uniform(-0.15, 0.15)
        c.ball((math.sin(a) * 0.18, HEM - 0.006, math.cos(a) * 0.148), (0.016, rng.uniform(0.010, 0.055), 0.030), k=0.004, cut=True, turn=np.array(Matrix.Rotation(a, 3, "Y")))
    # Pulled into folds by a body it was never made for.
    for a in np.linspace(0, math.tau, 13, endpoint=False):
        d = np.array([math.sin(a), 0, math.cos(a)])
        lo, hi = [np.array([d[0] * w * k, y, d[2] * dd * k]) for y, w, dd, k in ((HEM + 0.005, 0.180, 0.146, 0.99), (1.16, 0.142, 0.108, 0.96))]
        c.bone(lo, hi, 0.013, 0.004, k=0.018)
    return c


def sleeve(s):
    """To the elbow and no further: it was his size, once."""
    a = SHOULDER * [s, 1, 1]
    c = Clay()
    c.chain([a + [-0.02 * s, 0, 0], a + [0.004 * s, -0.06, 0], a + [0, -0.22, 0.002], a + [0, -UPPER + 0.045, 0]], [0.036, 0.038, 0.034, 0.036], k=0.03)
    c.bone(a + [0, -UPPER + 0.060, 0], a + [0, -UPPER + 0.030, 0], 0.040, 0.041, k=0.004)
    c.ball(a + [0, -UPPER + 0.010, 0], (0.031, 0.050, 0.031), k=0.003, cut=True)
    return c


# --- the skin -----------------------------------------------------------------------------

def arm(s):
    a = SHOULDER * [s, 1, 1]
    e, w = a - [0, UPPER, 0], a - [0, UPPER + FORE, 0]
    c = Clay()
    c.chain([e + [0, 0.16, 0], e + [0, 0.05, 0], e], [0.022, 0.0215, 0.024], k=0.012)
    c.ball(e + [0, 0, 0.018], (0.016, 0.022, 0.016), k=0.012)
    c.chain([e, e - [0, 0.12, 0.004], e - [0, 0.34, 0], w, w - [0, 0.02, 0]], [0.0235, 0.0250, 0.0175, 0.0150, 0.0165], k=0.012)
    for u in (-0.0065, 0.0065):
        c.bone(e + [u * 1.5, -0.12, -0.018], w + [u, 0.0, -0.011], 0.0055, 0.0042, k=0.006)
    c.ball(w + [0.012 * s, 0.018, 0.007], 0.0085, k=0.008)
    return c


def hand(s):
    """Fingers with a joint too many, the ends worn round from the wall."""
    o = SHOULDER * [s, 1, 1] - [0, UPPER + FORE, 0]
    skin, nails = Clay(), Clay()
    skin.ball(o + [0, -0.056, 0.002], (0.034, 0.056, 0.0115), k=0.01)
    skin.bone(o, o - [0, 0.03, 0], 0.0165, 0.018, k=0.012, squash=(1.1, 1, 0.8))
    for f in range(4):
        u = (f - 1.5) / 1.5
        k = o + [u * 0.0235, -0.104 + 0.007 * abs(u) ** 2, 0.001]
        skin.bone(o + [u * 0.011, -0.018, 0.008], k + [0, 0, 0.004], 0.0038, 0.0062, k=0.006)
        ln = [0.92, 1.0, 1.06, 0.84][f if s > 0 else 3 - f]
        p = [k, k + [u * 0.006, -0.070 * ln, 0.002], k + [u * 0.006, -0.134 * ln, -0.010], k + [u * 0.003, -0.190 * ln, -0.030], k + [u * 0.000, -0.226 * ln, -0.052]]
        skin.chain(p, [0.0092, 0.0074, 0.0068, 0.0062, 0.0056], k=0.004)
        for q, r in zip(p[:4], (0.0106, 0.0092, 0.0084, 0.0075)):
            skin.ball(q + [0, 0, 0.001], r, k=0.003)
        d = (p[4] - p[3]) / np.linalg.norm(p[4] - p[3])
        nails.bone(p[4] - d * 0.004 + [0, 0.001, -0.002], p[4] + d * 0.006, 0.0054, 0.0036, k=0.002)
    b = o + [-0.026 * s, -0.026, -0.004]
    p = [b, b + [-0.022 * s, -0.044, -0.014], b + [-0.030 * s, -0.092, -0.026], b + [-0.028 * s, -0.128, -0.040]]
    skin.chain([o + [-0.006 * s, -0.012, 0]] + p, [0.014, 0.0125, 0.0092, 0.0074, 0.0062], k=0.006)
    skin.ball(p[2], 0.0090, k=0.003)
    return skin, nails


def neck():
    c = Clay()
    c.chain([NECK + [0, -0.05, 0.004], NECK + [0, 0.03, 0.010], NECK + [0, 0.11, 0.012], HEAD + [0, 0.03, 0.026]], [0.046, 0.0335, 0.030, 0.038], k=0.02)
    for s, _n in SIDES:
        c.chain([NECK + [0.010 * s, -0.02, -0.032], NECK + [0.018 * s, 0.08, -0.016], HEAD + [0.034 * s, 0.03, 0.010]], [0.0085, 0.0070, 0.0085], k=0.007)
    for y in np.linspace(-0.01, 0.17, 5):  # the vertebrae, bent over so long
        c.ball(NECK + [0, y, 0.040 + 0.02 * y], (0.0105, 0.013, 0.012), k=0.010)
    return c


def lids(s, up):
    """The edge of an eyelid, from the inner corner to the outer one."""
    q = np.linspace(-1, 1, 13)
    x = EYE[0] + q * 0.0150
    y = EYE[1] + (0.0068 if up else -0.0062) * (1 - np.abs(q) ** 2.2) - 0.0012 * (q + 0.2)
    z = -0.0715 - np.sqrt(np.maximum(0.0, 0.0170 ** 2 - (q * 0.0125) ** 2 - (y - EYE[1]) ** 2))
    return np.stack([x * s, y, z], 1)


def head():
    """In the head's own space: a boy's, near enough, stretched."""
    c = Clay()
    c.ball((0, 0.146, 0.024), (0.082, 0.090, 0.099), k=0.02)
    c.ball((0, 0.112, -0.026), (0.070, 0.098, 0.068), k=0.03)
    c.ball((0, 0.036, -0.030), (0.047, 0.058, 0.052), k=0.03)
    c.ball((0, -0.012, -0.062), (0.018, 0.017, 0.020), k=0.024)
    for s, _n in SIDES:
        c.bone((0.050 * s, 0.040, 0.010), (0.014 * s, -0.012, -0.056), 0.010, 0.010, k=0.018)
        c.bone((0.030 * s, 0.082, -0.076), (0.062 * s, 0.092, -0.036), 0.0125, 0.0100, k=0.016)  # the cheekbones
        c.ball((0.058 * s, 0.040, -0.052), (0.015, 0.028, 0.026), k=0.020, cut=True)  # nothing under them
        c.bone((0.012 * s, 0.137, -0.088), (0.050 * s, 0.134, -0.068), 0.0075, 0.0065, k=0.014)  # the brow
        c.ball((0.071 * s, 0.140, -0.030), (0.010, 0.024, 0.024), k=0.02, cut=True)  # the temples
        # Ears that stick out, as they do at seven.
        c.ball((0.084 * s, 0.092, 0.016), (0.010, 0.029, 0.019), k=0.006)
        c.ball((0.091 * s, 0.094, 0.006), (0.007, 0.018, 0.011), k=0.004, cut=True)
    # The nose, broken against the wall and set as it fell.
    c.chain([(0, 0.128, -0.086), (0.0010, 0.100, -0.096), (0.0045, 0.079, -0.106)], [0.0070, 0.0066, 0.0082], k=0.012)
    for s, _n in SIDES:
        c.ball((0.0092 * s + 0.004, 0.0755, -0.0955), (0.0060, 0.0056, 0.0080), k=0.006)
        c.ball((0.0052 * s + 0.0042, 0.0690, -0.1025), (0.0022, 0.0022, 0.0040), k=0.002, cut=True)
        # The eyes: sunk, wide, the skin drawn thin round them.
        c.ball((EYE[0] * s, EYE[1], -0.0930), (0.0235, 0.0180, 0.0175), k=0.012, cut=True)
        c.ball((EYE[0] * s, EYE[1], -0.0715), 0.0165, k=0.002)
        for up in (True, False):
            c.chain(lids(s, up), 0.0026 if up else 0.0022, k=0.004)
            c.chain(lids(s, up) + [0, 0.0055 if up else -0.0055, 0.0040], 0.0036, k=0.006)
    # The mouth: small, thin, shut. It goes in to the throat.
    t = np.linspace(-1, 1, 21)
    x = t * MOUTH_W
    y = MOUTH_Y - 0.0035 * np.abs(t) ** 2
    z = c.front(x, y)
    for up, r in ((0.0050, 0.0034), (-0.0054, 0.0040)):
        c.chain(np.stack([x, y + up * (1 - 0.6 * np.abs(t) ** 3), z + 0.0022], 1), r * (1 - 0.5 * t * t), k=0.006)
    for depth, r in ((0.000, 0.0014), (0.006, 0.0030), (0.014, 0.0042), (0.030, 0.0055), (0.048, 0.0070)):
        c.chain(np.stack([x * (1 - depth * 3.0), y, z + depth], 1), r * (1 - 0.45 * np.abs(t) ** 3), k=0.001, cut=True)
    rng = np.random.default_rng(9)
    s = np.linspace(-0.88, 0.88, 11)
    for i, q in enumerate(s):
        zz = float(np.interp(q, t, z))
        yy = MOUTH_Y - 0.0035 * q * q
        for up in (1, -1):
            if rng.random() < 0.14:
                continue  # (milk teeth: some went, nothing came after)
            small = 1 - 0.35 * q * q
            c.ball((q * MOUTH_W, yy + up * 0.0056 * small, zz + 0.0125 + rng.uniform(-0.001, 0.001)),
                   (0.0024 * small, 0.0042 * small * rng.uniform(0.9, 1.35), 0.0026), k=0.0005)
    return c


def hair():
    """Nobody has cut it since: lank, wet, stuck to his face in strings."""
    rng = np.random.default_rng(12)
    c = Clay()
    mid, half = np.array([0, 0.146, 0.022]), np.array([0.084, 0.093, 0.101])
    c.ball(mid + [0, 0.002, 0.004], half * 0.975, k=0.01)
    c.ball((0, 0.02, 0.0), (0.14, 0.088, 0.16), k=0.004, cut=True)
    c.ball((0, 0.090, -0.150), (0.074, 0.114, 0.100), k=0.006, cut=True)
    c.chain([(0, 0.14, 0.060), (0, 0.05, 0.066), (0, -0.05, 0.060)], [0.058, 0.044, 0.022], k=0.02, squash=(1.2, 1, 0.6))
    skull = head()
    for i in range(118):
        a = (i + rng.uniform(-0.4, 0.4)) / 118 * math.tau
        d = np.array([math.sin(a), 0, -math.cos(a)])
        front = max(0.0, -d[2])
        if front > 0.80:  # the fringe: to the eyes, some past them, and gaps
            end = rng.choice([0.150, 0.128, 0.112, 0.098, 0.070], p=[0.44, 0.30, 0.13, 0.08, 0.05])
        elif front > 0.25:  # down the sides of his face
            end = rng.uniform(-0.005, 0.070)
        else:
            end = rng.uniform(-0.095, -0.030)
        pts = [mid + np.array([d[0] * math.sin(q), math.cos(q), d[2] * math.sin(q)]) * half * 1.02 for q in np.linspace(0.10, 1.38, 6)]
        low, bend = pts[-1], rng.uniform(-0.010, 0.010)
        if low[1] > end:
            for t in (0.35, 0.7, 1.0):
                pts.append(np.array([low[0] * (1 - 0.10 * t) + bend * t * t, low[1] + (end - low[1]) * t, low[2] * (1 - 0.06 * t)]))
        pts = np.array(pts)
        pts = pts[pts[:, 1] >= end - 1e-6]
        if front > 0.05:
            z = skull.front(pts[:, 0], np.maximum(pts[:, 1], 0.0))
            on = z > -0.29
            pts[on, 2] = np.minimum(pts[on, 2], z[on] - 0.0015)
        n = len(pts)
        if n < 2:
            continue
        r = rng.uniform(0.0036, 0.0072)
        c.chain(pts, [r * float(np.interp(k / (n - 1), [0, 0.3, 0.7, 1], [0.6, 1, 0.75, 0.22])) for k in range(n)], k=0.0025)
    return c


def leg(s):
    x = 0.075 * s
    hip, knee, ankle = np.array([x, HIPS - 0.05, 0]), np.array([x, KNEE, 0]), np.array([x, ANKLE, 0.018])
    c = Clay()
    c.chain([hip + [0, 0.05, 0], hip - [0, 0.12, 0], knee + [0, 0.12, 0], knee], [0.058, 0.050, 0.031, 0.033], k=0.03)
    c.ball(knee + [0, 0.010, -0.006], (0.036, 0.044, 0.036), k=0.018)
    c.ball(knee + [0, 0.012, -0.034], (0.018, 0.022, 0.011), k=0.010)
    c.chain([knee, knee - [0, 0.04, 0], knee + [0, -0.14, 0.012], knee + [0, -0.32, 0.010], ankle], [0.032, 0.029, 0.032, 0.022, 0.0185], k=0.020)
    for q in (-1, 1):
        c.ball(ankle + [0.016 * q, 0.006, 0], 0.010, k=0.01)
    return c


def sock(s):
    x = 0.075 * s
    c = Clay()
    if s > 0:  # pulled up, to where a knee used to be
        c.chain([(x, KNEE - 0.115, 0.010), (x, KNEE - 0.16, 0.012), (x, KNEE - 0.32, 0.011), (x, 0.075, 0.018), (x, 0.045, -0.02)], [0.0375, 0.0370, 0.0275, 0.0245, 0.026], k=0.014)
        c.bone((x, KNEE - 0.108, 0.010), (x, KNEE - 0.130, 0.010), 0.0385, 0.0385, k=0.003)
    else:  # fallen, in rolls
        for i, (y, r) in enumerate(((0.185, 0.031), (0.160, 0.035), (0.134, 0.034), (0.108, 0.033))):
            c.ball((x + 0.002 * math.sin(i * 2), y, 0.016), (r, 0.017, r * 1.05), k=0.006)
        c.chain([(x, 0.10, 0.018), (x, 0.045, -0.02)], [0.028, 0.026], k=0.012)
    return c


def shoe(s):
    """School shoes, split along the front by what was growing in them."""
    x = 0.075 * s
    c, toes = Clay(), Clay()
    c.chain([(x, 0.044, 0.036), (x, 0.036, -0.020), (x + 0.004 * s, 0.030, -0.080), (x + 0.004 * s, 0.028, -0.128)], [0.034, 0.031, 0.034, 0.031], k=0.016, squash=(1.12, 0.9, 1))
    c.ball((x, 0.074, 0.010), (0.027, 0.030, 0.034), k=0.006, cut=True)
    c.bone((x - 0.034, 0.050, -0.030), (x + 0.034, 0.050, -0.030), 0.0075, 0.0075, k=0.004, squash=(1, 1.6, 1))
    c.ball((x + 0.004 * s, 0.030, -0.172), (0.029, 0.018, 0.034), k=0.004, cut=True)
    c.bone((x, -0.03, -0.3), (x, -0.03, 0.3), 0.030, 0.030, k=0.001, cut=True)
    for i in range(5):
        u = (i - 2) / 2
        q = np.array([x + 0.004 * s + 0.024 * u, 0.017, -0.128])
        ln = (0.052, 0.047, 0.043, 0.037, 0.030)[i if s < 0 else 4 - i]
        toes.chain([q, q + [0.002 * u, 0.006, -ln * 0.55], q + [0.003 * u, -0.004, -ln]], [0.0090, 0.0080, 0.0070], k=0.003)
    return c, toes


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
    fold, grain, skin_n = Noise3(31, 0.5), Noise3(15, 0.16), Noise3(18, 0.12)
    one = lambda bone: (lambda v: m.weights(len(v), bone))
    bone = m.bones.index

    def cloth(v, n):
        waist = np.exp(-((v[:, 1] - 1.25) / 0.10) ** 2) * (np.abs(v[:, 0]) < 0.15)
        pit = np.exp(-((v[:, 1] - 1.66) / 0.07) ** 2)
        ridge = 1 - 2 * np.abs(np.tanh(fold(v, (0.9, 2.2, 0.9)) * 1.2))
        return (0.0014 + 0.0022 * np.maximum(waist, pit)) * ridge + 0.0002 * grain(v)

    def flesh(v, n):
        return 0.0006 * skin_n(v) + 0.0002 * grain(v)

    def smock_w(v):
        w = m.weights(len(v))
        up = smooth(1.08, 1.28, v[:, 1])
        top = smooth(CHEST - 0.12, CHEST + 0.10, v[:, 1])
        legs = 0.75 * smooth(1.06, HEM, v[:, 1])
        right = smooth(-0.07, 0.07, v[:, 0])
        w[:, bone("spine")] = up * (1 - top)
        for s, n in SIDES:
            k = 0.85 * smooth(0.055, 0.150, v[:, 0] * s) * smooth(1.60, 1.72, v[:, 1])
            w[:, bone("clav_" + n)] = top * k
        w[:, bone("chest")] = top * (1 - w[:, bone("clav_l")] - w[:, bone("clav_r")])
        w[:, bone("hips")] = (1 - up) * (1 - legs)
        w[:, bone("thigh_l")] = (1 - up) * legs * (1 - right)
        w[:, bone("thigh_r")] = (1 - up) * legs * right
        return w

    def inside(c, n):
        # The hollow under it: faces that look inwards.
        r = c * [1, 0, 1]
        return np.where((c[:, 1] < HEM + 0.13) & (np.einsum("ij,ij->i", n, r) < 0.0), INSIDE, SMOCK)
    m.sculpt(smock(), 0.0032, 3000, inside, smock_w, cloth, chart=lambda c, n: (inside(c, n) == INSIDE).astype(int))
    buttons = Clay()
    body = smock()
    for y in (1.74, 1.62, 1.50, 1.38, 1.26):
        buttons.ball((0.0, y, float(body.front(0.0, y)[0]) - 0.001), (0.0095, 0.0095, 0.0040), k=0.001)
    m.sculpt(buttons, 0.0016, 260, BUTTON, lambda v: smock_w(v))
    m.sculpt(neck(), 0.0024, 900, SKIN, lambda v: _neck_w(m, v), flesh)

    def face_tag(c, n):
        q = c - HEAD
        front = (q[:, 2] < -0.040) & (np.abs(q[:, 0]) < 0.094) & (q[:, 1] > -0.048) & (q[:, 1] < 0.222)
        line = MOUTH_Y - 0.0035 * np.clip(q[:, 0] / MOUTH_W, -1.4, 1.4) ** 2
        deep = (q[:, 2] > MOUTH_Z + 0.0125) & (q[:, 2] < 0.0) & (np.abs(q[:, 1] - line) < 0.0085) & (np.abs(q[:, 0]) < MOUTH_W * 0.98)
        return np.where(deep, THROAT, np.where(front, FACE, SKIN))
    m.sculpt(shifted(head(), HEAD), 0.0012, 6200, face_tag, lambda v: _jaw_w(m, v), lambda v, n: 0.35 * flesh(v, n), chart=lambda c, n: (face_tag(c, n) == FACE) * 1 + (face_tag(c, n) == THROAT) * 2)
    m.sculpt(shifted(hair(), HEAD), 0.0020, 5200, HAIR, one("head"), lambda v, n: 0.0005 * grain(v, (3, 0.3, 3)))
    for s, n in SIDES:
        elbow, wrist = SHOULDER[1] - UPPER, SHOULDER[1] - UPPER - FORE
        m.sculpt(sleeve(s), 0.0026, 800, SMOCK, one("arm_" + n), cloth)
        m.sculpt(arm(s), 0.0020, 900, SKIN, lambda v: ease(m, ["arm_" + n, "fore_" + n, "hand_" + n], v, [elbow, wrist], 0.030), flesh)
        h, nails = hand(s)
        m.sculpt(h, 0.0013, 2000, SKIN, lambda v: _hand_w(m, s, n, v), lambda v, k: 0.5 * flesh(v, k), front=(0, 0, -1))
        m.sculpt(nails, 0.0010, 200, NAIL, lambda v: _hand_w(m, s, n, v))
        m.sculpt(leg(s), 0.0028, 1100, SKIN, lambda v: _leg_w(m, n, v), flesh)
        m.sculpt(sock(s), 0.0022, 700, SOCK, lambda v: _leg_w(m, n, v), lambda v, k: 0.0004 * fold(v, (2, 6, 2)))
        leather, toes = shoe(s)
        m.sculpt(leather, 0.0020, 700, SHOE, one("foot_" + n))
        m.sculpt(toes, 0.0016, 420, SKIN, one("foot_" + n))


def _hand_w(m, s, n, v):
    """The fingers fold at the knuckles and once more; the thumb does not."""
    q = v - SHOULDER * [s, 1, 1] + [0, UPPER + FORE, 0]
    fing = smooth(-KNUCKLE + 0.012, -KNUCKLE - 0.012, q[:, 1]) * smooth(-0.038, -0.034, q[:, 0] * s)
    tips = fing * smooth(-JOINT + 0.012, -JOINT - 0.012, q[:, 1])
    w = m.weights(len(v))
    for name, k in (("hand_", 1 - fing), ("fing_", fing - tips), ("tips_", tips)):
        w[:, m.bones.index(name + n)] = k
    return w


def _jaw_w(m, v):
    """Under the line of the mouth, the jaw; at its corners and back to the
    hinge the change is gradual, so that the cheeks stretch."""
    q = v - HEAD
    ax = np.abs(q[:, 0])
    line = MOUTH_Y - 0.0035 * np.clip(ax / MOUTH_W, 0, 1.4) ** 2
    back = smooth(-0.045, 0.012, q[:, 2])
    line = line + 0.030 * back
    soft = 0.0012 + 0.042 * smooth(MOUTH_W * 0.92, MOUTH_W * 2.0, ax) + 0.050 * back
    k = smooth(line + soft, line - soft, q[:, 1]) * smooth(0.055, 0.005, q[:, 2])
    w = m.weights(len(v))
    w[:, m.bones.index("jaw")] = k
    w[:, m.bones.index("head")] = 1 - k
    return w


def _neck_w(m, v):
    w = m.weights(len(v))
    up, top = smooth(NECK[1] - 0.02, NECK[1] + 0.03, v[:, 1]), smooth(HEAD[1] - 0.045, HEAD[1] + 0.03, v[:, 1])
    for name, k in (("chest", 1 - up), ("neck", up * (1 - top)), ("head", up * top)):
        w[:, m.bones.index(name)] = k
    return w


def _leg_w(m, n, v):
    return ease(m, ["thigh_" + n, "shin_" + n, "foot_" + n], v, [KNEE, ANKLE], 0.035)


# --- paint --------------------------------------------------------------------------------------

def paint_body(bake):
    size = BODY_SIZE
    rng = np.random.default_rng(16)
    pos, tag, ao, curve = bake("pos"), np.round(bake("tag")).astype(int), np.clip(bake("AO", 32), 0, 1), bake("curve")
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    fine, soft, big = (s3.flat_noise(rng, k, size) for k in (0.6, 2.5, 14))
    col = np.zeros((size, size, 3)) + 60.0

    def fill(sel, c, grain=0.04, patches=0.04):
        col[sel] = np.asarray(c, float) * (1 + grain * fine[sel] + patches * soft[sel])[:, None]

    def over(sel, c, k=1.0):
        kk = np.clip(np.broadcast_to(np.asarray(k, float), sel.shape)[sel], 0, 1)[:, None]
        col[sel] = col[sel] * (1 - kk) + np.asarray(c, float) * kk
    # The smock: white that was, blue stripes down it.
    s = tag == SMOCK
    fill(s, (96, 97, 94))
    side = np.abs(x) > 0.150
    ax = np.abs(x) - SHOULDER[0]
    around = np.where(side & (y < 1.76), np.arctan2(z - SHOULDER[2], ax) / math.tau * 15, np.arctan2(x, -z) / math.tau * 46)
    stripe = smooth(0.40, 0.50, np.abs((around % 1) - 0.5) * 2) * smooth(1.0, 0.94, np.abs((around % 1) - 0.5) * 2)
    over(s, (40, 54, 78), 0.82 * stripe)
    over(s & (y < HEM + 0.022), (120, 116, 102), 0.7)
    cuff = SHOULDER[1] - UPPER + 0.075
    over(s & side & (y < cuff) & (y > cuff - 0.06), (52, 74, 112), 0.8)
    fill(tag == INSIDE, (20, 20, 24))
    # Its white collar, two round leaves over the stripes.
    turn = np.abs(np.arctan2(x, 0.01 - z)) / math.pi  # (0 in front, 1 at the nape)
    leaf = 1.795 - 0.052 * np.clip(1 - ((turn - 0.22) / 0.225) ** 2, 0, 1) ** 0.5 * (turn < 0.445) - 0.012 * (turn >= 0.445)
    neck = (tag == SMOCK) & (np.abs(x) < 0.125)
    over(neck, (24, 24, 30), 0.75 * np.exp(-((y - leaf + 0.003) / 0.0042) ** 2))
    over(neck & (y > leaf), (108, 107, 100), 0.97)
    fill(tag == THROAT, (26, 8, 10))
    fill(tag == BUTTON, (188, 182, 164))
    skin = np.array([132, 129, 126.0])
    s = tag == SKIN
    fill(s, skin, 0.03, 0.05)
    over(s, (112, 92, 100), 0.34 * np.clip(big + 0.3, 0, 1))
    # Veins, and the damp of the wall.
    vein = np.abs(gaussian_filter(rng.standard_normal((size, size)), 7, mode="wrap"))
    over(s, (84, 88, 110), 0.40 * np.exp(-(vein / vein.std() / 0.09) ** 2))
    over(s & (np.abs(y - KNEE) < 0.05) & (z < -0.01) & (np.abs(x) < 0.13), (104, 44, 42), 0.75 * np.clip(0.4 + soft * 0.5, 0, 1))
    over(s & (np.abs(y - (SHOULDER[1] - UPPER)) < 0.035) & (np.abs(x) > 0.13), (110, 58, 56), 0.4)
    # The fingers: raw at the ends, white with plaster up to the knuckles.
    tips = SHOULDER[1] - UPPER - FORE
    ends = s & (y < tips) & (np.abs(x) > 0.10) & (y > 0.3)
    over(ends, (182, 180, 172), 0.75 * smooth(tips - 0.09, tips - 0.19, y + 0.010 * soft))
    over(ends, (104, 30, 28), 0.9 * smooth(tips - 0.275, tips - 0.325, y + 0.006 * soft))
    fill(tag == NAIL, (84, 34, 30))
    fill(s & (y < 0.055), (120, 98, 96), 0.04, 0.08)
    s = tag == HAIR
    fill(s, (10, 9, 9))
    over(s, (30, 28, 29), np.clip(curve * 1.3 + 0.05, 0, 1) * (0.5 + 0.5 * np.sin(np.arctan2(x, z) * 60 + 2 * soft)))
    over(s, (150, 148, 140), 0.3 * np.clip(big * 0.8 - 0.55, 0, 1))  # (plaster dust)
    fill(tag == SOCK, (134, 130, 116))
    over(tag == SOCK, (96, 92, 80), 0.6 * (np.sin(np.arctan2(z - 0.012, np.abs(x) - 0.075) * 22) > 0.2))
    over((tag == SOCK) & (np.abs(y - (KNEE - 0.135)) < 0.006), (120, 28, 30), 0.8)
    fill(tag == SHOE, (30, 25, 24), 0.05, 0.08)
    over(tag == SHOE, (96, 84, 74), 0.55 * np.clip(curve * 1.5, 0, 1))
    # Thirty-five years in a corner.
    cloth = np.isin(tag, (SMOCK, SOCK))
    over(cloth, (54, 52, 46), 0.60 * np.clip(big * 0.55 - 0.10, 0, 1))
    over(cloth & (z < 0) & (tag != SOCK), (186, 184, 176), 0.40 * np.clip(0.3 + soft * 0.3, 0, 1) * smooth(1.2, 1.8, y))  # plaster down his front
    # Wet from the hem up, and what has run down his front from the forehead.
    over(cloth, (40, 36, 32), 0.62 * smooth(1.20 + 0.0, 0.86, y + 0.035 * soft))
    for _ in range(16):
        at, wide, down = rng.normal(0, 0.030), rng.uniform(0.0015, 0.0075), rng.uniform(1.25, 1.66)
        path = at + 0.006 * np.sin(y * 21 + at * 300) + 0.0015 * soft
        over((tag == SMOCK) & (z < 0), (38, 13, 12), 0.88 * np.exp(-((x - path) / wide) ** 2) * smooth(down, down + 0.10, y))
    over(cloth, (150, 148, 138), 0.30 * np.clip(curve * 1.6 - 0.1, 0, 1))
    over(np.isin(tag, (SOCK, SHOE)) | ((tag == SKIN) & (y < 0.45)), (34, 30, 26), 0.6 * smooth(0.42, 0.0, y))
    over(cloth, (30, 25, 20), 0.40 * np.clip(-curve * 1.8, 0, 1))
    col *= (0.28 + 0.72 * ao ** 1.2)[..., None]
    return np.round(np.clip(col, 0, 255) / 5) * 5


def paint_face(bake):
    """(colour, what shows of it in the dark)"""
    n = FACE_SIZE
    rng = np.random.default_rng(13)
    ao, curve = np.clip(bake("AO", 48), 0, 1), bake("curve")
    x, y = np.meshgrid(np.linspace(*FACE_X, n), np.linspace(*FACE_Y, n))
    fine, soft, big = (s3.flat_noise(rng, k, n) for k in (0.7, 3.5, 18))
    # The grey of somebody drowned, blotched.
    col = np.array([146, 143, 139.0]) * (1 + 0.03 * fine + 0.03 * soft + 0.05 * big)[..., None]
    ax = np.abs(x)

    def over(k, c):
        nonlocal col
        k = np.clip(k, 0, 1)[..., None]
        col = col * (1 - k) + np.asarray(c, float) * k
    over(0.30 * np.clip(big + 0.2, 0, 1), (104, 96, 108))
    vein = np.abs(gaussian_filter(rng.standard_normal((n, n)), 8, mode="wrap"))
    over(0.42 * np.exp(-(vein / vein.std() / 0.05) ** 2), (92, 92, 116))
    ex, ey = ax - EYE[0], y - EYE[1]
    d = np.hypot(ex, ey)
    # Bruised round the eyes, blackest at their inner corners.
    over(0.88 * np.exp(-np.maximum(np.hypot(ex, (ey + 0.003) * 1.15) - 0.010, 0) ** 2 / 0.0125 ** 2), (58, 40, 48))
    over(0.80 * np.exp(-(np.hypot(ex + 0.013, ey * 1.2) / 0.010) ** 2), (24, 15, 20))
    q = ex / 0.0150
    lift = -0.0012 * (q + 0.2)
    top, low = [k * (1 - np.clip(np.abs(q), 0, 1) ** 2.2) + lift for k in (0.0060, -0.0056)]
    ball = smooth(-0.0002, 0.0006, np.minimum(top - ey, ey - low)) * (np.abs(q) < 1)
    over(0.95 * np.exp(-(np.minimum(np.abs(ey - top), np.abs(ey - low)) / 0.0016) ** 2) * (np.abs(q) < 1.05), (44, 12, 14))  # raw rims
    # The eye: yellowed, bloodshot; the iris all pupil, turned up at you.
    di = np.hypot(ex, ey - 0.0016)
    ang = np.arctan2(ey - 0.0016, ex * np.sign(x))
    white = np.array([170, 166, 154.0]) * (1 - 0.62 * smooth(0.0065, 0.0150, d))[..., None]
    col = col * (1 - ball[..., None]) + white * ball[..., None]
    veins = sum(np.exp(-(np.angle(np.exp(1j * (ang - a - 0.35 * np.sin(di * 700 + a * 5)))) * di / 0.00040) ** 2) for a in rng.uniform(-math.pi, math.pi, 17))
    over(ball * np.clip(veins, 0, 1) * smooth(0.0050, 0.0095, di) * 0.75, (120, 30, 26))
    over(ball * smooth(0.0064, 0.0056, di), (30, 27, 28))
    over(ball * 0.8 * np.exp(-((di - 0.0050) / 0.0006) ** 2), (74, 78, 80))
    over(ball * smooth(0.0046, 0.0041, di), (3, 3, 4))
    over(ball * 0.85 * np.exp(-(np.hypot(ex * np.sign(x) + 0.0018, ey - 0.0036) / 0.0008) ** 2), (214, 214, 208))  # wet
    # The forehead, open where it beats, and what has run down from it.
    w = np.hypot((x - 0.006) / 0.024, (y - 0.158) / 0.017) + 0.16 * soft
    over(0.90 * smooth(1.25, 0.75, w), (76, 24, 22))
    over(0.90 * smooth(0.80, 0.35, w), (28, 7, 8))
    over(0.55 * np.exp(-((w - 1.15) / 0.18) ** 2) * np.clip(0.5 + soft, 0, 1), (188, 184, 174))  # plaster in it
    for k in range(9):
        cx = 0.006 + rng.uniform(-0.020, 0.018)
        ln = rng.uniform(0.045, 0.150)
        u = (0.156 - y) / ln
        path = cx + 0.004 * np.sin(y * 70 + k) + np.sign(cx) * 0.010 * np.clip(u, 0, 1) ** 2
        over(0.82 * np.exp(-((x - path) / rng.uniform(0.0008, 0.0021)) ** 2) * (u > 0) * np.clip(1.15 - u, 0, 1) ** 0.4 * (1 - 0.9 * ball), (52, 14, 14))
    # The nose, and under it.
    over(0.35 * np.exp(-(((x - 0.004) / 0.013) ** 2 + ((y - 0.080) / 0.012) ** 2)), (118, 78, 80))
    over(0.95 * np.exp(-(((np.abs(x - 0.0042) - 0.0052) / 0.0026) ** 2 + ((y - 0.0690) / 0.0026) ** 2)), (14, 6, 8))
    # Thin lips, blue, chapped; past their ends the skin has torn before.
    s = np.clip(x / MOUTH_W, -1.3, 1.3)
    line = MOUTH_Y - 0.0035 * s ** 2
    dm = np.abs(y - line)
    end = 1 - smooth(0.92, 1.06, np.abs(x) / MOUTH_W)
    over(end * smooth(0.0082, 0.0055, dm / (1 - 0.45 * np.clip(np.abs(s), 0, 1) ** 2)) * 0.75, (88, 66, 78))
    over(end * (np.sin(x * 1900 + 2.5 * soft) > 0.5) * smooth(0.0080, 0.0050, dm) * 0.5, (44, 24, 30))
    over(end * smooth(0.0034, 0.0020, dm / (1 - 0.45 * np.clip(np.abs(s), 0, 1) ** 2)), (10, 4, 5))
    tear = np.abs(x) / MOUTH_W
    over(0.85 * (tear > 0.95) * (tear < 1.75) * np.exp(-((y - MOUTH_Y + 0.0035 - 0.012 * (tear - 1)) / (0.0016 * (1.9 - np.clip(tear, 0, 1.85)))) ** 2), (54, 18, 20))
    over(0.45 * smooth(0.055, 0.085, ax + 0.004 * soft), (84, 80, 86))
    over(0.55 * np.clip(-curve * 1.8 - 0.05, 0, 1) * (1 - ball), (52, 40, 46))
    col *= (0.34 + 0.66 * ao)[..., None] * (1 - ball[..., None]) + ball[..., None]
    glow = col * (ball * smooth(0.0150, 0.0100, d))[..., None]
    q = lambda a: np.round(np.clip(a, 0, 255) / 5) * 5
    return q(col), q(glow)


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
    ob.data.attributes.new("tag", "FLOAT", "FACE").data.foreach_set("value", tag.astype(np.float32))
    s3.unwrap(ob, chart, np.select([tag == FACE, np.isin(tag, (HAIR, INSIDE, SHOE)), tag == NAIL], [0.02, 0.75, 1.3], 1.0))
    bake = s3.Baker(ob, m, BODY_SIZE, 0.006)
    s3.save_png(bake("NORMAL", 4) * 255, s3.TEX / "castigado_body_n.png")
    s3.save_png(paint_body(bake), s3.TEX / "castigado_body.png")
    # His face, flat on its own square.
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
    s3.save_png(fb("NORMAL", 8) * 255, s3.TEX / "castigado_face_n.png")
    col, glow = paint_face(fb)
    s3.save_png(col, s3.TEX / "castigado_face.png")
    s3.save_png(glow, s3.TEX / "castigado_face_e.png")
    bpy.data.objects.remove(bake.high)
    s3.show(body, s3.TEX / "castigado_body.png", s3.TEX / "castigado_body_n.png")
    s3.show(face, s3.TEX / "castigado_face.png", s3.TEX / "castigado_face_n.png")
    s3.export(s3.MODELS / "castigado.glb", rig, body, face)
    if args.blend:
        s3.save_blend(Path(args.blend).resolve())


if __name__ == "__main__":
    main()
