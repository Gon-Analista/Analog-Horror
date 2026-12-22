"""Models La Visita in Blender: a starved black thing far too long for its
bones, with a second pair of arms it should not have, under a cracked
plaster mask of a bear-child.

  Body   the sculpted black body: ribs, hip bones, a spine you can count,
         limbs like roots, long knuckled fingers ending in claws
  OwnNeck  its own neck (hidden while the long one is out: EntityNeck)
  Locks  the hair, the rags hanging off it and its quills
  Mask   the mask: real holes for the eyes, a mouth that tears, two rows
         of small human teeth. Every expression is a shape key

The rig is one loose bone per joint of EntityModel, which moves them. The
joints' places are read from here: change them here only.

Output: game/assets/models/visita.glb and, in game/assets/textures,
visita_body.png, visita_body_n.png, visita_mask.png, visita_mask_red.png
(the lunge) and visita_mask_n.png.

    pip install bpy pillow scipy scikit-image
    python tools/gen_visita_3d.py [--blend <file>]
"""
import argparse
import math
from pathlib import Path

import bpy  # (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt
from scipy.ndimage import gaussian_filter

import sculpt3d as s3
from sculpt3d import Clay, Model, Noise3, smooth

BODY_SIZE = 1024
HIPS, TORSO, NECK = 0.94, 0.72, 0.5
THIGH, SHIN, UPPER, FORE = 0.48, 0.42, 0.56, 0.6
UPPER2, FORE2 = 0.44, 0.48
SPINE = np.array([0, HIPS, 0.0])
HEAD = SPINE + [0, TORSO + NECK, 0]
BODY, NECK_TAG, HAND = 1, 2, 3
SIDES = (-1.0, 1.0)


def finger_length(seg, thumb):
    return (0.13 - seg * 0.025) * (0.7 if thumb else 1.0)


def joints():
    j = {"Hips": [0, HIPS, 0], "Spine": SPINE, "Ribs": SPINE + [0, 0.46, 0.03], "Neck": SPINE + [0, TORSO, 0], "Head": HEAD}
    for i, s in enumerate(SIDES):
        j[f"Leg{i}"] = [0.08 * s, HIPS, 0]
        j[f"Shin{i}"] = [0.08 * s, HIPS - THIGH, 0]
        arm = SPINE + [0.13 * s, TORSO - 0.08, 0]
        j[f"Arm{i}"] = arm
        j[f"Fore{i}"] = arm + [0, -UPPER, 0]
        hand = arm + [0, -UPPER - FORE, 0]
        j[f"Hand{i}"] = hand
        for f in range(5):
            at = hand + ([(-0.06 + f * 0.04) * s, -0.17, 0] if f < 4 else [-0.07 * s, -0.07, 0])
            for seg in range(3):
                j[f"Finger{i}_{f}_{seg}"] = at
                at = at + [0, -finger_length(seg, f == 4), 0]
        arm = SPINE + [0.1 * s, TORSO - 0.3, 0.02]
        j[f"ArmB{i}"] = arm
        j[f"ForeB{i}"] = arm + [0, -UPPER2, 0]
    for i, (at, *_rest) in enumerate(HAIR):
        j[f"Hair{i}"] = HEAD + at
    for i, (at, *_rest) in enumerate(RAGS):
        j[f"Rag{i}"] = SPINE + at
    return {k: np.asarray(v, float) for k, v in j.items()}


# --- the body --------------------------------------------------------------------------

# Height from the hips, half width, front, back, and how far back its middle is.
TRUNK = np.array([
    (0.00, 0.075, 0.045, 0.050, 0.005), (0.08, 0.066, 0.040, 0.050, 0.014), (0.18, 0.052, 0.030, 0.042, 0.026), (0.26, 0.066, 0.040, 0.050, 0.030),
    (0.35, 0.104, 0.074, 0.068, 0.032), (0.46, 0.120, 0.088, 0.080, 0.036), (0.56, 0.112, 0.074, 0.078, 0.040), (0.65, 0.074, 0.046, 0.060, 0.030),
    (0.72, 0.036, 0.034, 0.038, 0.008)])


def trunk_at(y):
    return [float(s3._pchip(TRUNK[:, 0], TRUNK[:, k], np.clip(y, 0, 0.72))) for k in (1, 2, 3, 4)]


def torso():
    c = Clay().loft(TRUNK)
    for s in SIDES:
        for i in range(9):  # the ribs: from the spine, round and down to the front
            pts = []
            top = 0.64 - 0.041 * i
            reach = 0.96 if i < 6 else 0.8 - 0.1 * (i - 6)
            for t in np.linspace(0.06, reach, 9):
                a = t * math.pi
                y = top - (0.055 + 0.012 * i) * math.sin(a * 0.62) + (0.03 if i < 7 else 0.0) * smooth(0.75, 1, t)
                w, f, b, z = trunk_at(y)
                d = b if a < math.pi / 2 else f
                pts.append((s * (w + 0.001) * math.sin(a), y, z + (d + 0.001) * math.cos(a)))
            c.chain(pts, np.linspace(0.0085, 0.0068, 9), k=0.007)
        # Collar bones, shoulder blades, the slope of the neck.
        c.chain([(0.012 * s, 0.655, -0.028), (0.06 * s, 0.672, -0.022), (0.125 * s, 0.655, 0.004)], [0.010, 0.0085, 0.012], k=0.010)
        c.bone((0.02 * s, 0.715, 0.018), (0.115 * s, 0.655, 0.018), 0.017, 0.02, k=0.03)
        turn = np.array(Matrix.Rotation(0.35 * s, 3, "Z"))
        c.ball((0.074 * s, 0.545, 0.112), (0.036, 0.074, 0.013), k=0.012, turn=turn)
        c.bone((0.045 * s, 0.6, 0.122), (0.118 * s, 0.648, 0.05), 0.008, 0.011, k=0.012)
        c.ball((0.13 * s, 0.64, 0.002), (0.034, 0.036, 0.034), k=0.03)
        # Hip bones, wide and sharp.
        c.chain([(0.018 * s, 0.05, 0.062), (0.07 * s, 0.105, 0.052), (0.098 * s, 0.085, 0.004), (0.088 * s, 0.036, -0.036)], [0.012, 0.013, 0.013, 0.010], k=0.016)
        c.ball((0.082 * s, 0.0, 0.0), (0.045, 0.055, 0.048), k=0.03)
        # What holds the ribs to the hips: cords.
        c.chain([(0.03 * s, 0.33, -0.036), (0.02 * s, 0.2, -0.006), (0.04 * s, 0.05, -0.036)], [0.008, 0.007, 0.007], k=0.008)
        c.chain([(0.085 * s, 0.3, 0.01), (0.05 * s, 0.19, 0.02), (0.085 * s, 0.09, 0.01)], [0.01, 0.007, 0.008], k=0.012)
        c.ball((0.10 * s, TORSO - 0.3, 0.022), (0.026, 0.03, 0.03), k=0.02)  # where the second arms come out
    c.chain([(0, 0.64, -0.026), (0, 0.55, -0.044), (0, 0.44, -0.056)], [0.010, 0.009, 0.007], k=0.010)
    for y in np.arange(0.03, 0.72, 0.043):  # the spine
        w, f, b, z = trunk_at(y)
        c.bone((0, y, z + b - 0.004), (0, y - 0.012, z + b + 0.010), 0.0115, 0.0075, k=0.007)
    c.bone((0, 0.0, 0.0), (0, -0.05, 0.0), 0.05, 0.03, k=0.03)
    return shift(c, SPINE)


def shift(c, by):
    by = np.asarray(by, float)
    c.ops = [((lambda p, g=fn: g(p - by)), lo + by, hi + by, k, cut) for fn, lo, hi, k, cut in c.ops]
    return c


def sinew(c, a, b, r, turns, thick, seed, k=0.006, n=9):
    """A cord winding down a limb."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = np.linspace(0, 1, n)
    ang = seed + t * turns * math.tau
    rr = np.interp(t, np.linspace(0, 1, len(r)), r)
    pts = a + (b - a) * t[:, None] + np.stack([np.cos(ang) * rr, 0 * t, np.sin(ang) * rr], 1)
    c.chain(pts, thick * (0.6 + 0.4 * np.sin(t * math.pi)), k=k)


def leg(i, s):
    x = 0.08 * s
    hip, knee, ankle = np.array([x, HIPS, 0]), np.array([x, HIPS - THIGH, 0]), np.array([x, HIPS - THIGH - SHIN, 0.006])
    c = Clay()
    c.chain([hip + [0, 0.02, 0], hip + [0.004 * s, -0.12, -0.006], hip + [0, -0.3, 0], knee + [0, 0.05, 0]], [0.048, 0.043, 0.026, 0.024], k=0.02)
    c.ball(knee + [0, 0.004, -0.010], (0.034, 0.040, 0.034), k=0.014)
    c.ball(knee + [0, 0.006, -0.036], (0.018, 0.022, 0.012), k=0.008)
    c.chain([knee + [0, -0.04, 0.0], knee + [0, -0.14, 0.012], knee + [0, -0.28, 0.006], ankle], [0.024, 0.026, 0.0165, 0.017], k=0.014)
    c.bone(knee + [0, -0.03, -0.018], ankle + [0, 0.04, -0.010], 0.010, 0.008, k=0.008)  # the shin bone, sharp
    sinew(c, hip + [0, -0.05, 0], knee + [0, 0.03, 0], [0.044, 0.034, 0.024], 0.4 * s, 0.011, 1.0)
    sinew(c, hip + [0, -0.08, 0], knee + [0, 0.02, 0], [0.042, 0.032, 0.024], -0.35 * s, 0.010, 3.4)
    sinew(c, knee + [0, -0.05, 0], ankle, [0.024, 0.026, 0.017], 0.3 * s, 0.008, 1.6)
    for q in (-1, 1):
        c.ball(ankle + [0.016 * q, 0.004, 0.002], 0.012, k=0.008)
    # The foot: a heel, an arch, four long toes.
    c.bone(ankle, ankle + [0, -0.018, 0.036], 0.018, 0.017, k=0.014)
    c.bone(ankle + [0, 0.0, -0.004], ankle + [0, -0.016, -0.09], 0.018, 0.015, k=0.012, squash=(1.35, 1, 1))
    for t in range(4):
        u = (t - 1.5) / 1.5
        a = ankle + [0.021 * u, -0.016, -0.085]
        b = ankle + [0.040 * u + 0.004 * s, -0.012, -0.135 - 0.012 * (1 - abs(u))]
        e = ankle + [0.050 * u + 0.005 * s, -0.028, -0.178 - 0.018 * (1 - abs(u))]
        c.chain([a, b, e], [0.0105, 0.0098, 0.007], k=0.006)
        c.bone(e, e + [0.004 * u, -0.004, -0.032], 0.006, 0.0014, k=0.002)
    return c


def arm(i, s):
    a = SPINE + [0.13 * s, TORSO - 0.08, 0]
    e, w = a + [0, -UPPER, 0], a + [0, -UPPER - FORE, 0]
    c = Clay()
    c.chain([a + [-0.02 * s, 0.006, 0], a + [0.004 * s, -0.06, 0], a + [0, -0.24, 0.002], a + [0, -0.44, 0], e], [0.034, 0.031, 0.021, 0.0165, 0.02], k=0.016)
    c.ball(e + [0, 0.0, 0.012], (0.024, 0.03, 0.022), k=0.01)
    c.bone(e + [0, 0.0, 0.026], e + [0, 0.018, 0.04], 0.012, 0.006, k=0.008)  # the elbow's point
    c.chain([e, e + [0, -0.1, 0], e + [0, -0.34, 0], w + [0, 0.02, 0]], [0.021, 0.0235, 0.0145, 0.0155], k=0.014)
    sinew(c, a + [0, -0.03, 0], e + [0, 0.02, 0], [0.032, 0.021, 0.018], 0.6 * s, 0.0085, 0.7)
    sinew(c, a + [0, -0.06, 0], e, [0.03, 0.020, 0.018], -0.5 * s, 0.008, 3.6)
    sinew(c, e + [0, -0.02, 0], w, [0.022, 0.015, 0.015], 0.7 * s, 0.0075, 0.4)
    sinew(c, e + [0, -0.02, 0], w, [0.021, 0.015, 0.014], -0.6 * s, 0.007, 2.8)
    # The hand: bones fanning out to four knuckles.
    c.ball(w, (0.024, 0.022, 0.017), k=0.012)
    c.ball(w + [0, -0.085, 0.003], (0.056, 0.075, 0.013), k=0.012)
    for f in range(4):
        k = w + [(-0.06 + f * 0.04) * s, -0.168, -0.001]
        c.bone(w + [(-0.013 + f * 0.0085) * s, -0.02, -0.004], k, 0.0085, 0.0105, k=0.007)
        c.ball(k + [0, 0, -0.004], (0.0145, 0.016, 0.0145), k=0.005)
    c.bone(w + [-0.016 * s, -0.02, 0.002], w + [-0.066 * s, -0.07, 0.003], 0.013, 0.013, k=0.012)
    return c


def finger(at, thumb):
    c = Clay()
    r = [0.0128, 0.0108, 0.0088]
    for seg in range(3):
        n = finger_length(seg, thumb)
        c.chain([at, at + [0, -n * 0.5, 0.001], at + [0, -n, 0]], [r[seg], r[seg] * 0.78, r[seg] * 0.86], k=0.004)
        c.ball(at + [0, 0, -0.002], (r[seg] * 1.22, r[seg] * 1.3, r[seg] * 1.25), k=0.004)
        at = at + [0, -n, 0]
    c.ball(at, r[2] * 0.95, k=0.003)
    c.chain([at + [0, 0.004, -0.002], at + [0, -0.03, -0.006], at + [0, -0.066, 0.004]], [0.0072, 0.0052, 0.0009], k=0.002)  # the claw
    return c


def small_arm(i, s):
    a = SPINE + [0.1 * s, TORSO - 0.3, 0.02]
    e, w = a + [0, -UPPER2, 0], a + [0, -UPPER2 - FORE2, 0]
    c = Clay()
    c.chain([a + [-0.015 * s, 0, 0], a + [0, -0.08, 0], a + [0, -0.3, 0], e], [0.021, 0.0185, 0.0115, 0.0145], k=0.012)
    c.ball(e + [0, 0, 0.006], (0.018, 0.023, 0.019), k=0.008)
    c.chain([e, e + [0, -0.09, 0], e + [0, -0.3, 0], w], [0.0145, 0.0155, 0.0098, 0.0115], k=0.01)
    sinew(c, a, e, [0.019, 0.013, 0.013], 0.7 * s, 0.006, 0.5)
    sinew(c, e, w, [0.015, 0.011, 0.010], -0.7 * s, 0.0055, 2.0)
    c.ball(w + [0, -0.055, 0], (0.036, 0.052, 0.011), k=0.01)
    for f in range(4):
        u = -0.04 + f * 0.027
        k = w + [u * s, -0.105, -0.002]
        c.bone(w + [u * 0.3 * s, -0.01, 0], k, 0.006, 0.0078, k=0.006)
        # Bent like something that is always holding on.
        p1 = k + [u * 0.35 * s, -0.06, -0.022]
        p2 = p1 + [u * 0.15 * s, -0.042, -0.04]
        c.chain([k, p1], [0.0085, 0.0066], k=0.003)
        c.ball(p1, 0.0082, k=0.003)
        c.chain([p1, p2], [0.0066, 0.005], k=0.003)
        c.bone(p2, p2 + [0, -0.018, -0.034], 0.0048, 0.0009, k=0.002)
    return c


def neck():
    c = Clay()
    n = 11
    y = np.linspace(-0.03, NECK + 0.03, n)
    c.chain([(0, q, 0.004) for q in y], np.interp(y, [0, 0.1, 0.4, NECK], [0.034, 0.024, 0.019, 0.024]), k=0.012)
    for s in SIDES:  # the two cords, and the windpipe
        c.chain([(0.026 * s, -0.02, -0.018), (0.018 * s, 0.2, -0.012), (0.024 * s, NECK, 0.012)], [0.009, 0.0075, 0.009], k=0.007)
        c.chain([(0.026 * s, 0, 0.018), (0.018 * s, 0.22, 0.016), (0.02 * s, NECK, 0.02)], [0.009, 0.007, 0.008], k=0.007)
    for q in np.arange(0.06, NECK - 0.02, 0.026):
        c.ball((0, q, -0.016), (0.015, 0.006, 0.006), k=0.008)
    for q in np.arange(0.0, NECK, 0.045):
        c.bone((0, q, 0.022), (0, q - 0.01, 0.036), 0.0105, 0.0065, k=0.006)
    return shift(c, SPINE + [0, TORSO, 0])


def skull():
    """What wears the mask: a black head, hollow where the mouth is, thin
    fingers of it grown round the plaster's edge to hold it on."""
    c = Clay()
    c.ball((0, 0.145, 0.045), (0.118, 0.155, 0.112), k=0.02)
    c.ball((0, 0.02, 0.0), (0.082, 0.085, 0.066), k=0.04)
    c.ball((0, 0.165, -0.02), (0.108, 0.075, 0.070), k=0.03)
    c.ball((0, 0.035, -0.075), (0.060, 0.062, 0.050), k=0.012, cut=True)
    for s in SIDES:
        for a, n in ((0.35, 0.028), (0.02, 0.02), (-0.36, 0.034), (0.8, 0.018)):
            pts = []
            for r in (0.72, 0.98, 1.075, 1.02, 1.0 - n * 7):
                pts.append((s * math.cos(a) * r * 0.1565, 0.125 + math.sin(a) * r * 0.2065, 0.0))
            z = [0.02, -0.018, -0.050, -0.080, -0.075 - 0.095 * math.sqrt(max(0.0, 1 - (1.0 - n * 7) ** 2)) - 0.004]
            pts = [(p[0], p[1], q) for p, q in zip(pts, z)]
            c.chain(pts, [0.012, 0.009, 0.0075, 0.006, 0.002], k=0.005)
    return shift(c, HEAD)


def ease(names, bones, v, at, half):
    """Weights along a limb hanging down: names[i] from height at[i-1] to at[i]."""
    w = np.zeros((len(v), len(bones)))
    left = np.ones(len(v))
    for n, y in zip(names[:-1], at):
        k = smooth(y - half, y + half, v[:, 1])
        w[:, bones.index(n)] += left * k
        left = left * (1 - k)
    w[:, bones.index(names[-1])] += left
    return w


def build_body(m, j):
    b = m.bones
    lump, grain, vein = Noise3(3, 0.6), Noise3(5, 0.22), Noise3(9, 0.5)

    def worn(depth):
        def fn(v, n):
            cracks = np.exp(-(vein(v, (1.6, 0.8, 1.6)) / 0.10) ** 2) + 0.6 * np.exp(-(vein(v + 0.31, (0.9, 1.9, 0.9)) / 0.08) ** 2)
            return depth * (0.0016 * lump(v) + 0.0006 * grain(v) - 0.0013 * cracks)
        return fn

    def torso_w(v):
        w = m.weights(len(v))
        y = v[:, 1] - HIPS
        up = smooth(-0.02, 0.13, y)
        ribs = smooth(0.24, 0.36, y) * (1 - smooth(0.56, 0.66, y)) * 0.9
        w[:, b.index("Hips")] = 1 - up
        w[:, b.index("Ribs")] = up * ribs
        w[:, b.index("Spine")] = up * (1 - ribs)
        return w

    m.sculpt(torso(), 0.0032, 3600, BODY, torso_w, worn(1.0))
    m.sculpt(neck(), 0.0025, 700, NECK_TAG, lambda v: m.weights(len(v), "Neck"), worn(0.7))
    m.sculpt(skull(), 0.003, 1100, BODY, lambda v: m.weights(len(v), "Head"), worn(1.0))
    for i, s in enumerate(SIDES):
        m.sculpt(leg(i, s), 0.003, 1500, BODY, lambda v: ease([f"Leg{i}", f"Shin{i}"], b, v, [HIPS - THIGH], 0.03), worn(1.0))
        a = j[f"Arm{i}"][1]
        m.sculpt(arm(i, s), 0.0027, 1500, BODY, lambda v: ease([f"Arm{i}", f"Fore{i}", f"Hand{i}"], b, v, [a - UPPER, a - UPPER - FORE], 0.025), worn(0.9))
        for f in range(5):
            at = [j[f"Finger{i}_{f}_{q}"] for q in range(3)]
            m.sculpt(finger(at[0], f == 4), 0.0017, 190, HAND,
                     lambda v: ease([f"Finger{i}_{f}_{q}" for q in range(3)], b, v, [at[1][1], at[2][1]], 0.008), worn(0.35))
        a2 = j[f"ArmB{i}"][1]
        m.sculpt(small_arm(i, s), 0.0021, 900, BODY, lambda v: ease([f"ArmB{i}", f"ForeB{i}"], b, v, [a2 - UPPER2], 0.02), worn(0.6))


def paint_body(bake):
    size = BODY_SIZE
    rng = np.random.default_rng(6)
    pos, tag, ao, curve = bake("pos"), bake("tag"), bake("AO", 32), bake("curve")
    ao = np.clip(ao, 0, 1)
    fine, soft, big = (s3.flat_noise(rng, k, size) for k in (0.7, 2.5, 14))
    tar = np.array([21, 18, 18.0])
    ash = np.array([112, 104, 97.0])
    col = np.zeros((size, size, 3)) + tar
    ridge = np.clip(curve * 1.25 + 0.10 * soft + 0.05 * big, 0, 1) ** 1.15
    dust = np.clip(0.11 + 0.07 * big + 0.05 * soft, 0, 0.4)
    k = np.clip(ridge * 0.72 + dust, 0, 1)
    col += (ash - tar) * k[..., None]
    # Raw where it has split.
    split = np.clip(-curve * 1.6 - 0.25 + 0.1 * soft, 0, 1)
    col += (np.array([64, 13, 10.0]) - col) * (split * 0.65)[..., None]
    # The fingers go to wet black.
    hand = np.round(tag) == HAND
    y = pos[..., 1]
    tips = hand * smooth(0.36, 0.22, y)
    col *= (1 - 0.6 * tips)[..., None]
    col *= (0.25 + 0.75 * ao ** 1.3)[..., None] * (1 + 0.10 * fine)[..., None]
    # Behind the mask, nothing.
    at = pos - HEAD
    inside = (at[..., 1] > -0.08) & (at[..., 2] < 0.0) & (np.hypot(at[..., 0] / 0.13, (at[..., 1] - 0.12) / 0.19) < 1)
    col *= np.where(inside, 0.04, 1.0)[..., None]
    return np.round(np.clip(col, 0, 255) / 4) * 4


# --- the mask -----------------------------------------------------------------------------
# Drawn flat, in units of its half width (x across, y down), then raised.

UNIT = 0.1565
EYE = np.array([0.4, -0.3])
EYE_R = (0.158, 0.128)
MOUTH_W, MOUTH_Y, MOUTH_C = 0.5, 0.72, 0.14
CELL_X, CELL_Y = (-1.15, 1.15), (-1.5, 1.45)
MASK_PX = (512, 656)
THICK = 0.0085

#          mouth: width, corners up, lift above, drop below; jaw; eyes: wide, tall, droop
FACES = {
    "smile": (1.0, 0.14, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0),
    "happy": (1.12, 0.30, 0.03, 0.10, 0.03, 1.02, 0.17, 0.0),
    "grin": (1.22, 0.34, 0.04, 0.13, 0.05, 0.98, 0.82, -0.03),
    "beam": (1.5, 0.47, 0.06, 0.24, 0.10, 1.08, 1.10, -0.02),
    "sad": (0.92, -0.13, 0.0, 0.015, 0.02, 1.0, 0.78, 0.09),
    "scream": (0.52, 0.0, 0.14, 0.52, 0.36, 1.12, 1.34, 0.04),
    "open": (0.98, -0.04, 0.10, 1.12, 0.86, 1.25, 1.42, 0.0),
}


def outline(y):
    """Half width of the mask at a height."""
    k = np.where(y > 0, 1.0 - 0.28 * np.clip(y / 1.3, 0, 1) ** 2, 1.0)
    return k


def bump(x, y, cx, cy, sx, sy):
    return np.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2))


def dome(x, y):
    r2 = (x / outline(y)) ** 2 + (y / 1.32) ** 2
    return 0.095 * np.sqrt(np.clip(1 - r2, 0, 1))


def detail(x, y):
    """The features on the dome: a child's, gaunt."""
    ax = np.abs(x)
    d = -0.021 * bump(ax, y, 0.40, -0.28, 0.20, 0.17)
    d += 0.010 * bump(ax, y, 0.36, -0.60, 0.26, 0.10)
    d += 0.013 * np.exp(-(x / 0.10) ** 2) * smooth(-0.55, 0.05, y) * (1 - smooth(0.16, 0.27, y))
    d += 0.013 * bump(x, y, 0, 0.12, 0.13, 0.10) + 0.006 * bump(ax, y, 0.13, 0.16, 0.055, 0.06)
    d -= 0.007 * bump(ax, y, 0.065, 0.225, 0.04, 0.025)
    d += 0.010 * bump(ax, y, 0.56, 0.10, 0.20, 0.13)
    d -= 0.013 * bump(ax, y, 0.62, 0.52, 0.15, 0.26)
    d += 0.004 * bump(x, y, 0, 0.62, 0.42, 0.24)
    d -= 0.004 * bump(x, y, 0, 0.42, 0.035, 0.10)
    line = MOUTH_Y - MOUTH_C * (x / MOUTH_W) ** 2
    side = 1 - smooth(0.42, 0.62, ax)
    d += 0.0055 * side * (np.exp(-((y - line + 0.055) / 0.040) ** 2) + 1.2 * np.exp(-((y - line - 0.065) / 0.048) ** 2))
    fold = 0.16 + 0.42 * smooth(0.12, 0.75, y)
    d -= 0.0032 * np.exp(-((ax - fold) / 0.04) ** 2) * smooth(0.10, 0.25, y) * (1 - smooth(0.62, 0.8, y))
    d += 0.010 * bump(x, y, 0, 1.10, 0.22, 0.13)
    d -= 0.005 * bump(x, y, 0.1, -0.95, 0.3, 0.2)
    return d


def warp(x, y, face, below=None):
    """Where a point of the mask goes in an expression, in and out."""
    w, c, a, b, jaw, ew, eh, droop = FACES[face]
    s = np.clip(np.abs(x) / MOUTH_W, 0, 1)
    out = np.maximum(np.abs(x) / MOUTH_W - 1, 0)
    line = MOUTH_Y - MOUTH_C * s * s
    d = y - line
    below = (d > 0) if below is None else below
    fade = np.exp(-(out / 0.55) ** 2)
    near = np.exp(-(d / np.where(below, 0.42, 0.34)) ** 2) * fade
    x2 = x * (1 + (w - 1) * near)
    move = (MOUTH_C - c) * s * s + (0.05 if face == "beam" else 0.0)
    gap = np.sqrt(1 - s * s)
    y2 = y + move * near
    y2 = np.where(below, y2, y2 - a * gap * near)
    chin = smooth(0.0, 0.45, np.abs(d)) * smooth(0.25, 1.05, y)
    y2 = np.where(below, y2 + b * gap * near * (1 - chin) + jaw * chin, y2)
    # The eyes.
    for e in SIDES:
        ex, ey = x - EYE[0] * e, y - EYE[1]
        k = np.exp(-np.maximum(np.hypot(ex / EYE_R[0], ey / EYE_R[1]) - 1, 0) ** 2 / 1.1)
        x2 = x2 + ex * (ew - 1) * k
        y2 = y2 + (ey * (eh - 1) + droop * e * ex / EYE_R[0]) * k
    dropped = np.where(below, np.maximum(b * gap * near * (1 - chin) + jaw * chin, 0), 0)
    return x2, y2, dropped


def raise_mask(x, y, face, inset=0.0, below=None):
    x2, y2, drop = warp(x, y, face, below)
    yy = y2 - drop
    r = np.sqrt((x2 / outline(yy)) ** 2 + (yy / 1.32) ** 2)
    k = np.where(r > 0.999, 0.999 / np.maximum(r, 1e-6), 1)
    z = dome(x2 * k, yy * k) + detail(x, y) - inset
    # The jaw swings back as it falls.
    return np.stack([x2 * UNIT, 0.07 - (y2 - 0.35) * UNIT, -0.045 - z + 0.22 * drop * UNIT], -1)


def mask_flat():
    """The mask's outline, holes and inner points, and its triangles."""
    loops = []
    a = np.arange(84) / 84 * math.tau
    ry = 1.32 * np.sin(a)
    rx = np.cos(a) * outline(ry)
    chip = 1 - 0.035 * np.exp(-((a - 0.62) / 0.07) ** 2) - 0.05 * np.exp(-((a - 3.9) / 0.05) ** 2) - 0.03 * np.exp(-((a - 2.2) / 0.05) ** 2)
    loops.append(np.stack([rx, ry], 1) * 0.995 * chip[:, None])
    for e in SIDES:
        a = np.arange(30) / 30 * math.tau
        loops.append(np.stack([EYE[0] * e + EYE_R[0] * np.cos(a), EYE[1] + EYE_R[1] * np.sin(a) * (1 + 0.1 * np.cos(a) * e)], 1))
    s = np.sin(np.linspace(-math.pi / 2, math.pi / 2, 27))
    up = np.stack([s * MOUTH_W, MOUTH_Y - MOUTH_C * s * s - 0.008 * np.sqrt(1 - s * s)], 1)
    lo = up[1:-1][::-1] * 1.0
    lo[:, 1] += 0.016 * np.sqrt(1 - (lo[:, 0] / MOUTH_W) ** 2)
    loops.append(np.concatenate([up, lo]))
    below = [np.zeros(len(q), bool) for q in loops]
    below[0] = loops[0][:, 1] > MOUTH_Y
    below[3][27:] = True
    pts, bel = [np.concatenate(loops)], [np.concatenate(below)]
    # Inner points: finer round the mouth and the eyes.
    def grid(h):
        g = [(i * h + (k % 2) * h / 2, k * h * 0.866) for k in range(-40, 41) for i in range(-40, 41)]
        return np.array(g)
    for h, fine in ((0.078, False), (0.045, True)):
        g = grid(h)
        x, y = g.T
        line = MOUTH_Y - MOUTH_C * np.clip(np.abs(x) / MOUTH_W, 0, 1.1) ** 2
        dm = np.hypot(y - line, np.maximum(np.abs(x) - MOUTH_W, 0))
        de = np.hypot((np.abs(x) - EYE[0]) / EYE_R[0], (y - EYE[1]) / EYE_R[1])
        near = (dm < 0.17) | (de < 1.75)
        ok = ((x / outline(y)) ** 2 + (y / 1.32) ** 2 < 0.945 ** 2) & (dm > 0.028) & (de > 1.16) & (near == fine)
        pts.append(g[ok])
        bel.append((y > line)[ok])
    p = np.concatenate(pts)
    bel = np.concatenate(bel)
    edges, base = [], 0
    for q in loops:
        edges += [(base + i, base + (i + 1) % len(q)) for i in range(len(q))]
        base += len(q)
    vs, _e, tri, orig, *_ = delaunay_2d_cdt([Vector(q) for q in p], edges, [], 0, 1e-7)
    vs = np.array([v[:] for v in vs])
    order = np.array([o[0] for o in orig])
    c = np.array([vs[list(t)].mean(0) for t in tri])
    line = MOUTH_Y - MOUTH_C * (c[:, 0] / MOUTH_W) ** 2
    hole = np.hypot((np.abs(c[:, 0]) - EYE[0]) / EYE_R[0], (c[:, 1] - EYE[1]) / EYE_R[1]) < 0.985
    hole |= (np.abs(c[:, 1] - line) < 0.0079 * np.sqrt(np.clip(1 - (c[:, 0] / MOUTH_W) ** 2, 0, 1))) & (np.abs(c[:, 0]) < MOUTH_W)
    hole |= (c[:, 0] / outline(c[:, 1])) ** 2 + (c[:, 1] / 1.32) ** 2 > 0.999
    tri = [t for t, h in zip(tri, hole) if not h]
    # Drop slivers outside the chipped edge.
    inv = np.empty(len(p), int)
    inv[order] = np.arange(len(order))
    rims, base = [], 0
    for q in loops:
        rims.append(inv[base:base + len(q)])
        base += len(q)
    return vs, bel[order], tri, rims


def uv_of(x, y):
    return np.stack([(x - CELL_X[0]) / (CELL_X[1] - CELL_X[0]), 1 - (y - CELL_Y[0]) / (CELL_Y[1] - CELL_Y[0])], -1)


DARK = uv_of(1.08, 1.38)


def build_mask():
    """Vertices per expression, faces, uvs per vertex."""
    xy, below, tri, rims = mask_flat()
    shapes = {f: [raise_mask(xy[:, 0], xy[:, 1], f, below=below)] for f in FACES}
    uvs = [uv_of(*xy.T)]
    faces = []
    c = shapes["smile"][0]
    for t in tri:
        n = np.cross(c[t[1]] - c[t[0]], c[t[2]] - c[t[0]])
        faces.append(tuple(t) if n[2] < 0 else tuple(t)[::-1])
    base = len(xy)
    # Its inside, dark.
    for f in FACES:
        shapes[f].append(raise_mask(xy[:, 0], xy[:, 1], f, THICK, below) * [0.985, 1, 1])
    uvs.append(np.tile(DARK, (len(xy), 1)))
    faces += [tuple(i + base for i in t)[::-1] for t in faces]
    base *= 2
    # The plaster's thickness, seen at every edge.
    for k, rim in enumerate(rims):
        x, y = xy[rim].T
        for f in FACES:
            p = raise_mask(x, y, f, 0.0, below[rim])
            back = raise_mask(x, y, f, THICK, below[rim])
            if k == 0:
                back = p * [0.965, 1, 1] + [0, 0, THICK]
            shapes[f] += [p, back]
        uvs += [uv_of(x, y), uv_of(x, y)]
        n = len(rim)
        cx = c[rim].mean(0)
        for i in range(n):
            l = (i + 1) % n
            q = (base + i, base + l, base + n + l, base + n + i)
            pts = np.concatenate([shapes["smile"][-2], shapes["smile"][-1]])
            a, b, d = pts[i], pts[l], pts[n + i]
            nn = np.cross(b - a, d - a)
            want = (a - cx) if k == 0 else (cx - a)
            faces.append(q if nn[:2] @ want[:2] > 0 else q[::-1])
        base += 2 * n
    # Teeth: small, square, human; a few gone, none quite straight.
    rng = np.random.default_rng(8)
    for upper in (True, False):
        n = 14 if upper else 12
        edge = np.sin(np.linspace(-1.36, 1.36, n + 1))
        for i in range(n):
            if (upper and i in (9,)) or (not upper and i in (2, 8)):
                continue
            s0, s1 = edge[i], edge[i + 1]
            sm, hw = (s0 + s1) / 2, (s1 - s0) / 2 * 0.95
            long = (0.115 if upper else 0.095) * (1 - 0.35 * sm * sm) * rng.uniform(0.86, 1.12)
            tilt, deep = rng.uniform(-0.08, 0.08), (0.0125 if upper else 0.0155) + rng.uniform(0, 0.002)
            ring = [(-1, 0), (1, 0), (1.0, 0.7), (0.8, 1.0), (-0.8, 1.0), (-1.0, 0.7)]
            root = np.array([sm * MOUTH_W, MOUTH_Y - MOUTH_C * sm * sm])
            for f in FACES:
                x2, y2, drop = warp(root[0], root[1], f, not upper)
                p0 = raise_mask(root[0], root[1], f, deep, not upper)
                w = FACES[f][0]
                turn = math.atan2(-2 * FACES[f][1] * sm / (MOUTH_W * w), 1) * 0.8
                pts = []
                for dz, k in ((0.0, 1.0), (-0.0035, 0.88), (0.006, 0.95)):
                    for u, v in ring:
                        px = u * hw * MOUTH_W * w * k
                        py = (v * long - 0.045) * (1 if upper else -1)
                        px, py = px + tilt * py, py
                        ct, st = math.cos(turn), math.sin(turn)
                        qx, qy = px * ct - py * st, px * st + py * ct
                        pts.append(p0 + [qx * UNIT, -qy * UNIT, dz + 0.3 * abs(qx) * UNIT * np.sign(px * sm) * (abs(sm))])
                shapes[f].append(np.array(pts))
            cell = rng.integers(0, 4)
            for _k in range(3):
                uvs.append(np.array([uv_of(-1.12 + 0.09 * cell + 0.04 * (u + 1), 1.24 + 0.17 * v) for u, v in ring]))
            quad = [tuple(base + 6 + q for q in range(6))]
            for lay in (0, 1):
                a0, b0 = (12, 0) if lay == 0 else (0, 6)
                quad += [(base + a0 + q, base + a0 + (q + 1) % 6, base + b0 + (q + 1) % 6, base + b0 + q) for q in range(6)]
            pts = shapes["smile"][-1]
            mid = pts.mean(0)
            for q in quad:
                l = [i2 - base for i2 in q]
                nn = np.cross(pts[l[1]] - pts[l[0]], pts[l[2]] - pts[l[0]])
                faces.append(q if nn @ (pts[l].mean(0) - mid) > 0 else q[::-1])
            base += 18
    # The throat: a black sack from the upper lip to the chin, that stretches.
    cols, rows = np.linspace(-0.96, 0.96, 9) * MOUTH_W, np.linspace(0, 1, 6)
    for f in FACES:
        top = raise_mask(cols, MOUTH_Y - MOUTH_C * (cols / MOUTH_W) ** 2, f, 0.024, np.zeros(9, bool)) + [0, 0.012, 0]
        low = raise_mask(cols * 0.8, np.full(9, 1.12) - 0.25 * (cols / MOUTH_W) ** 2, f, 0.024, np.ones(9, bool))
        shapes[f].append(np.concatenate([top + (low - top) * t + [0, 0, 0.035 * math.sin(math.pi * t)] for t in rows]))
    uvs.append(np.tile(DARK, (54, 1)))
    for i in range(5):
        for k in range(8):
            q = (base + i * 9 + k, base + i * 9 + k + 1, base + i * 9 + k + 10, base + i * 9 + k + 9)
            p = shapes["smile"][-1]
            a, b, d = (p[t - base] for t in q[:3])
            faces.append(q if np.cross(b - a, d - a)[2] < 0 else q[::-1])
    base += 54
    # Black thread through the shut eyes ("happy"); otherwise tucked inside.
    for e in SIDES:
        runs = [((-0.2, 0.0), (0.2, 0.012))] + [((u + rng.uniform(-0.02, 0.02), -0.085 - rng.uniform(0, 0.03)), (u, 0.085 + rng.uniform(0, 0.03))) for u in np.linspace(-0.15, 0.15, 6)]
        for (x0, y0), (x1, y1) in runs:
            a, b = np.array([EYE[0] * e + x0, EYE[1] + y0]), np.array([EYE[0] * e + x1, EYE[1] + y1])
            t = np.linspace(0, 1, 4)[:, None]
            line = a + (b - a) * t
            side = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a) * 0.011
            for f in FACES:
                rows = []
                for (px, py), lift in zip(line, (0.0, 0.0035, 0.0035, 0.0)):
                    z = -0.045 - dome(px, py) - detail(px, py) * 0.75 - lift - 0.002
                    for q in (-1, 0, 1):
                        rows.append([(px + side[0] * q) * UNIT, 0.07 - (py + side[1] * q - 0.35) * UNIT, z + (0.0016 if q else 0.0)])
                rows = np.array(rows)
                if f != "happy":  # (a speck behind the brow)
                    rows = rows * 0 + [EYE[0] * e * UNIT, 0.07 + 0.95 * UNIT, -0.05]
                shapes[f].append(rows)
            uvs.append(np.tile(DARK, (12, 1)))
            for i in range(3):
                for q in range(2):
                    g = (base + i * 3 + q, base + i * 3 + q + 1, base + i * 3 + q + 4, base + i * 3 + q + 3)
                    p = shapes["happy"][-1]
                    l = [i2 - base for i2 in g]
                    faces.append(g if np.cross(p[l[1]] - p[l[0]], p[l[2]] - p[l[0]])[2] < 0 else g[::-1])
            base += 12
    # The bear's ears: cups of plaster, one of them broken.
    for e in SIDES:
        c = Clay()
        at = np.array([0.66 * e * UNIT, 0.07 + 1.53 * UNIT, -0.052])
        c.ball(at, (0.045, 0.043, 0.015), k=0.01)
        c.ball(at + [0, 0.002, -0.017], (0.029, 0.027, 0.011), k=0.007, cut=True)
        c.bone(at + [-0.012 * e, -0.03, 0.002], at + [-0.03 * e, -0.055, 0.0], 0.02, 0.018, k=0.015, squash=(1.3, 1, 0.6))
        if e > 0:
            c.ball(at + [0.034, 0.036, 0], (0.026, 0.022, 0.05), k=0.003, cut=True)
            c.ball(at + [0.012, 0.045, 0], (0.012, 0.010, 0.05), k=0.002, cut=True)
        v, f, _n = c.mesh(0.0022)
        ob = s3.make_object("ear", v, f)
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio = 420 / len(f)
        s3.activate(ob)
        bpy.ops.object.modifier_apply(modifier="d")
        v, f = s3.read_mesh(ob)
        bpy.data.objects.remove(ob)
        for q in FACES:
            shapes[q].append(v)
        uvs.append(uv_of(v[:, 0] / UNIT, 0.35 - (v[:, 1] - 0.07) / UNIT))
        faces += [tuple(i + base for i in q) for q in f]
        base += len(v)
    return {f: np.concatenate(v) for f, v in shapes.items()}, faces, np.concatenate(uvs)


def crack(rng, h, w, at, angle, length, width=1.0):
    """A crack walking over the plaster, forking."""
    x, y = at
    pts = []
    for i in range(int(length)):
        pts.append((x, y))
        angle += rng.normal(0, 0.13)
        x, y = x + math.cos(angle), y + math.sin(angle)
        if not (1 < x < w - 2 and 1 < y < h - 2):
            break
        if rng.random() < 0.008 and length > 40:
            pts += crack(rng, h, w, (x, y), angle + rng.choice([-1, 1]) * rng.uniform(0.5, 1.1), length * 0.45)
    return pts


def paint_mask():
    w, h = MASK_PX
    x, y = np.meshgrid(np.linspace(*CELL_X, w), np.linspace(*CELL_Y, h))
    rng = np.random.default_rng(31)
    noise = lambda k: (lambda a: a / a.std())(gaussian_filter(rng.standard_normal((h, w)), k, mode="wrap"))
    n1, n3, n12, n40 = noise(0.8), noise(3), noise(12), noise(40)
    ax = np.abs(x)
    relief = detail(np.clip(x, -1, 1), y)
    col = np.array([172, 159, 130.0]) * (1 + 0.06 * n12 + 0.045 * n3 + 0.02 * n1)[..., None]

    def over(k, c):
        nonlocal col
        k = np.clip(k, 0, 1)[..., None]
        col = col * (1 - k) + np.asarray(c, float) * k
    # Grime where the relief sinks, and creeping in from the edge.
    hollow = np.clip((gaussian_filter(relief, 14) - relief) / 0.0035, 0, 1)
    over(hollow * 0.7, (84, 70, 52))
    r = np.sqrt((x / outline(y)) ** 2 + (y / 1.32) ** 2)
    over(smooth(0.72, 1.03, r + 0.05 * n12) * 0.85, (46, 37, 29))
    over(np.clip(0.12 * n40 + 0.1 * n12 - 0.06, 0, 0.4), (96, 78, 50))
    # The paint a child's mask had: cheeks and lips, a little off.
    for e in SIDES:
        over(0.24 * bump(x, y, 0.56 * e + 0.05, 0.27, 0.17, 0.15) * (1 + 0.5 * n3), (134, 58, 46))
        # The eyes: bruised, then black, and what ran out of them.
        d = np.hypot((x - EYE[0] * e) / EYE_R[0], (y - EYE[1]) / EYE_R[1])
        over(0.75 * np.exp(-np.maximum(d - 0.9, 0) ** 2 / 0.9), (66, 48, 42))
        over(0.95 * np.exp(-np.maximum(d - 1.0, 0) ** 2 / 0.03), (14, 9, 8))
        for q in range(7):
            cx = EYE[0] * e + rng.uniform(-0.11, 0.11)
            long = rng.uniform(0.25, 0.95)
            wob = cx + 0.025 * np.sin(y * rng.uniform(4, 8) + q) + 0.03 * e * (y - EYE[1])
            t = (y - EYE[1] - 0.05) / long
            over(0.8 * np.exp(-((x - wob) / rng.uniform(0.008, 0.022)) ** 2) * (t > 0) * np.clip(1 - t, 0, 1) ** 0.6, (38, 16, 12))
    line = MOUTH_Y - MOUTH_C * (x / MOUTH_W) ** 2
    lips = np.exp(-(np.abs(y - line - 0.012) / 0.062) ** 4) * (1 - smooth(0.44, 0.56, ax))
    over(lips * (0.62 + 0.12 * n3), (116, 30, 26))
    over(np.exp(-(np.abs(y - line) / 0.026) ** 2) * (1 - smooth(0.49, 0.6, ax)), (18, 8, 7))
    for q in range(9):
        cx = rng.uniform(-0.45, 0.45)
        t = (y - MOUTH_Y + MOUTH_C * (cx / MOUTH_W) ** 2) / rng.uniform(0.15, 0.55)
        over(0.7 * np.exp(-((x - cx - 0.02 * np.sin(y * 7 + q)) / rng.uniform(0.007, 0.018)) ** 2) * (t > 0) * np.clip(1 - t, 0, 1) ** 0.6, (48, 16, 12))
    # Cracks, from the chips in the edge and from the corners of the holes.
    lines = np.zeros((h, w))
    px = lambda a, b: ((a - CELL_X[0]) / (CELL_X[1] - CELL_X[0]) * w, (b - CELL_Y[0]) / (CELL_Y[1] - CELL_Y[0]) * h)
    starts = [((0.72, 0.72), 3.6, 190), ((-0.70, -0.92), 1.0, 230), ((-0.55, 0.98), -1.1, 150), ((0.45, -0.18), 0.9, 130), ((-0.44, -0.42), -1.9, 210),
              ((0.52, 0.60), -0.7, 120), ((-0.52, 0.60), 2.6, 100), ((0.1, -1.3), 1.4, 260), ((0.95, -0.2), 2.9, 120), ((0.3, -0.38), -1.2, 120)]
    for at, ang, n in starts:
        for cx, cy in crack(rng, h, w, px(*at), ang, n):
            lines[int(cy), int(cx)] = 1
    thin = np.clip(gaussian_filter(lines, 0.7) * 2.6, 0, 1)
    wide = np.clip(gaussian_filter(lines, 2.4) * 4.0, 0, 1)
    over(wide * 0.38, (92, 76, 56))
    over(thin, (22, 16, 13))
    # Where the glaze came off: raw plaster, a step down.
    flake = smooth(0.0, 0.25, n12 * 0.55 + n3 * 0.22 + wide * 0.9 - 1.45)
    over(flake * 0.7, (146, 134, 112))
    edge = np.clip(np.hypot(*np.gradient(flake)) * 4, 0, 1)
    over(edge * 0.6, (62, 50, 38))
    pits = np.clip(noise(1.3) - 2.35, 0, 1)
    over(pits * 2, (54, 44, 34))
    height = -thin * 1.5 - flake * 1.3 - np.clip(pits * 2, 0, 1) * 1.2 + 0.12 * n3 + 0.05 * n1
    # The hollow of the ears.
    for e in SIDES:
        q = np.hypot((x - 0.66 * e) / 0.19, (y + 1.19) / 0.17)
        over(0.8 * (1 - smooth(0.55, 1.0, q)), (74, 48, 38))
    # Teeth (bottom left) and thread (bottom right).
    tx, ty = x < -0.74, (y > 1.2)
    t = tx & ty
    u = (x + 1.12) / 0.09
    tone = np.array([1.0, 0.86, 0.94, 0.72])[np.clip(np.floor(u), 0, 3).astype(int)]
    v = (y - 1.24) / 0.17
    tooth = np.array([188, 168, 116.0]) * tone[..., None] * (1 + 0.06 * n1)[..., None]
    tooth *= (1 - 0.55 * smooth(0.45, 0.05, v))[..., None]
    tooth = tooth + (np.array([66, 20, 18.0]) - tooth) * smooth(0.34, 0.2, v)[..., None]
    col[t] = tooth[t]
    height[t] = 0
    k = (x > 0.98) & (y > 1.3)
    col[k] = (12, 10, 10)
    height[k] = 0
    gy, gx = np.gradient(gaussian_filter(height, 0.5))
    n = np.stack([-gx * 1.1, gy * 1.1, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    col = np.clip(col, 0, 255)
    # The lunge: the same plaster gone red-hot from inside.
    grey = col.mean(-1, keepdims=True) / 255
    red = np.array([206, 50, 30.0]) * grey ** 1.3 * 1.35
    red[t] = col[t]
    return col, red, (n * 0.5 + 0.5) * 255


# --- hair, rags, quills -----------------------------------------------------------------------

def _hair():
    """Where each lock grows from (on the head), how long, how wide."""
    out = []
    for i in range(13):  # round the back, ear to ear
        a = -1.75 + 3.5 * i / 12
        out.append((np.array([math.sin(a) * 0.075, 0.283 - 0.02 * abs(math.sin(a)), math.cos(a) * 0.066 + 0.05]), 0.62 + 0.42 * ((i * 7) % 5) / 4, 0.055, a))
    for s in SIDES:  # and beside the mask, never across it
        out.append((np.array([0.160 * s, 0.245, 0.006]), 0.66 + 0.1 * s, 0.026, s * 1.6))
        out.append((np.array([0.172 * s, 0.16, -0.012]), 0.52 - 0.08 * s, 0.022, s * 1.6))
    return out


def _rags():
    out = []
    for i in range(11):  # off its shoulders and back
        a = -1.9 + 3.8 * i / 10
        y = 0.60 - 0.10 * ((i * 3) % 4) / 3
        w, f, b, z = trunk_at(y)
        out.append((np.array([math.sin(a) * w, y, z + math.cos(a) * (b if math.cos(a) > 0 else f)]), 0.55 + 0.4 * ((i * 5) % 7) / 6, 0.05, a))
    for i in range(9):  # and round the hips
        a = -math.pi + math.tau * i / 9
        w, f, b, z = trunk_at(0.08)
        out.append((np.array([math.sin(a) * 0.092, 0.075, 0.01 + math.cos(a) * 0.055]), 0.32 + 0.3 * ((i * 4) % 9) / 8, 0.045, a))
    return out


HAIR, RAGS = _hair(), _rags()


def lock(rng, at, length, wide, facing, ribbons, spread, swell=0.02):
    """A lock of ribbons hanging from `at`: wavy, thinning to nothing."""
    vs, fs, uvs = [], [], []
    base = 0
    for r in range(ribbons):
        n = 7
        a = facing + rng.uniform(-0.9, 0.9)
        across = np.array([math.cos(a), 0, -math.sin(a)])
        away = np.array([math.sin(facing), 0, math.cos(facing)])
        ln = length * rng.uniform(0.55, 1.05)
        wd = wide * rng.uniform(0.5, 1.0)
        start = at + across * rng.uniform(-1, 1) * wide * 0.6
        ph, amp = rng.uniform(0, 6.28), rng.uniform(0.004, 0.018)
        drift = across * rng.uniform(-1, 1) * spread + away * rng.uniform(0.2, 1) * spread
        for i in range(n):
            t = i / (n - 1)
            c = start + [0, -ln * t, 0] + drift * math.sin(t * 1.9) + (across * math.sin(ph + t * 7) + away * math.cos(ph + t * 5)) * amp * t
            c = c + away * swell * math.sin(min(1, t * 4) * math.pi / 2)
            half = wd * 0.5 * min(1, 0.35 + t * 5) * (1 - t) ** 0.55 * (0.75 + 0.25 * math.sin(ph + t * 11)) + 0.0012
            vs += [c - across * half, c + across * half]
            uvs += [(0.02, 1 - t * 0.96 - 0.02), (0.98, 1 - t * 0.96 - 0.02)]
        for i in range(n - 1):
            k = base + i * 2
            fs.append((k, k + 1, k + 3, k + 2))
        base += n * 2
    return np.array(vs), fs, np.array(uvs)


def build_hair(j, bones):
    rng = np.random.default_rng(12)
    vs, fs, uvs, ws = [], [], [], []
    base = 0

    def keep(v, f, uv, bone):
        nonlocal base
        w = np.zeros((len(v), len(bones)))
        w[:, bones.index(bone)] = 1
        vs.append(v)
        fs.extend(tuple(i + base for i in q) for q in f)
        uvs.append(uv)
        ws.append(w)
        base += len(v)
    for i, (at, ln, wd, a) in enumerate(HAIR):
        keep(*lock(rng, HEAD + at, ln, wd, a, 6 if i < 13 else 3, 0.03 if i < 13 else 0.008, 0.062 if i < 13 else 0.004), f"Hair{i}")
    for i, (at, ln, wd, a) in enumerate(RAGS):
        keep(*lock(rng, SPINE + at, ln, wd, a, 5, 0.05), f"Rag{i}")

    def quill(bone, at, out, ln):
        out = np.asarray(out, float) / np.linalg.norm(out)
        side = np.cross(out, [0, 1, 0.1])
        side /= np.linalg.norm(side)
        up = np.cross(out, side)
        r = 0.0035
        ring = [at + (side * math.cos(q) + up * math.sin(q)) * r for q in (0, 2.09, 4.19)]
        v = np.array(ring + [at + out * ln + [0, -ln * 0.25, 0]])
        keep(v, [(0, 1, 3), (1, 2, 3), (2, 0, 3)], np.array([(0.45, 0.9), (0.5, 0.9), (0.55, 0.9), (0.5, 0.86)]), bone)
    for y in np.arange(0.12, 0.7, 0.024):  # down its back
        w, f, b, z = trunk_at(y)
        for q in range(2):
            quill("Ribs" if 0.36 < y < 0.56 else "Spine", SPINE + [rng.uniform(-0.03, 0.03), y, z + b], [rng.uniform(-0.7, 0.7), -0.5, 1], rng.uniform(0.05, 0.15))
    for i, s in enumerate(SIDES):
        for name, n, ln, r in ((f"Arm{i}", 13, UPPER, 0.024), (f"Fore{i}", 14, FORE, 0.018), (f"Leg{i}", 11, THIGH, 0.034), (f"Shin{i}", 9, SHIN, 0.022),
                               (f"ArmB{i}", 5, UPPER2, 0.013)):
            for q in range(n):
                a = rng.uniform(0, math.tau)
                out = np.array([math.cos(a), 0, math.sin(a) + 0.5])
                quill(name, j[name] + out / np.linalg.norm(out) * r * 0.8 + [0, -ln * rng.uniform(0.05, 0.95), 0], out + [0, -0.6, 0], rng.uniform(0.03, 0.11))
    return np.concatenate(vs), fs, np.concatenate(uvs), np.concatenate(ws)


# --- all together --------------------------------------------------------------------------------

def set_uv(ob, uv):
    me = ob.data
    idx = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", idx)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[idx].astype(np.float32).ravel())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", help="also save the finished model as a .blend")
    ap.add_argument("--mask-only", action="store_true", help="only repaint the mask")
    args = ap.parse_args()
    s3.start()
    col, red, nrm = paint_mask()
    s3.save_png(col, s3.TEX / "visita_mask.png", False)
    s3.save_png(red, s3.TEX / "visita_mask_red.png", False)
    s3.save_png(nrm, s3.TEX / "visita_mask_n.png", False)
    if args.mask_only:
        return
    j = joints()
    m = Model(j)
    build_body(m, j)
    v, f, tag, w, chart = m.join()
    ob = s3.make_object("All", v, f)
    a = ob.data.attributes.new("tag", "FLOAT", "FACE")
    a.data.foreach_set("value", tag.astype(np.float32))
    s3.unwrap(ob, chart, np.where(tag == HAND, 1.25, 1.0))
    bake = s3.Baker(ob, m, BODY_SIZE)
    s3.save_png(bake("NORMAL", 4) * 255, s3.TEX / "visita_body_n.png")
    s3.save_png(paint_body(bake), s3.TEX / "visita_body.png")
    bpy.data.objects.remove(bake.high)
    rig = s3.armature(j)
    # The neck on its own: it is hidden while the long one is out.
    out = s3.split(ob, v, f, w, {"Body": tag != NECK_TAG, "OwnNeck": tag == NECK_TAG}, m.bones, rig)
    for o in out:
        s3.show(o, s3.TEX / "visita_body.png", s3.TEX / "visita_body_n.png")
    hv, hf, huv, hw = build_hair(j, m.bones)
    o = s3.make_object("Locks", hv, hf)
    set_uv(o, huv)
    s3.skin(o, hw, m.bones, rig)
    s3.show(o, s3.TEX / "entity3d_hair.png", alpha=True)
    out.append(o)
    shapes, mf, muv = build_mask()
    o = s3.make_object("Mask", shapes["smile"], mf)
    set_uv(o, muv)
    o.shape_key_add(name="Basis")
    for name in list(FACES)[1:]:
        o.shape_key_add(name=name).data.foreach_set("co", s3.to_blender(shapes[name]).astype(np.float32).ravel())
    o.location = Vector(s3.to_blender(HEAD))
    s3.show(o, s3.TEX / "visita_mask.png", s3.TEX / "visita_mask_n.png")
    out.append(o)
    s3.export(s3.MODELS / "visita.glb", rig, *out)
    if args.blend:
        s3.save_blend(Path(args.blend).resolve())


if __name__ == "__main__":
    main()
