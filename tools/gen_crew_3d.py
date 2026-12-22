"""Models the recovery crew in Blender: the four people Canal 9 sent into the
evacuated street in 1989. Grown-up proportions (about six and a half heads
tall), each one a caricature you can tell apart by the silhouette alone:

  0  the camera operator: short and wide, a belly the jacket gave up on
     (the navel shows), a tiny knit cap with a pompom, ears like handles,
     a big red nose, stubble, sleepy eyes, a roll of tape on the belt
  1  the sound technician: a beanpole with a long neck, enormous round
     glasses, headphones round the neck, a ponytail like an explosion
  2  the reporter: chest out, legs like sticks, a chin like a shovel, a
     moustache, the TV smile he cannot switch off, a tie, and a toupee
     (a separate piece: it jumps when he is scared)
  3  the intern: a jacket four sizes too big, only the fingertips out of
     the sleeves, enormous eyes, braces, a cap on backwards, odd socks, and his
     visitor's card on a lanyard (a separate piece: it swings)

Everything is built here from numbers: lofted shapes joined by a voxel
remesh, then decimated for the body; for the head, a grid evaluated once
per expression, which gives the shape keys (talk, fear, blink, quirk). The
bones all point up, so in Godot every joint rests at zero rotation
(PlayerAvatar turns them). Blender bakes position, occlusion and wrinkles;
the colours are painted per pixel from the position.

Output: game/assets/models/crew_<n>.glb and, in game/assets/textures,
crew_<n>_body.png (512x512) with its wrinkles in crew_<n>_body_n.png,
crew_<n>_head.png (256x256), crew_eyes.png and crew_patch.png.

Needs Blender as a Python module (pip install bpy pillow scipy):

    python tools/gen_crew_3d.py [--only 0,2] [--preview <dir>]
"""
import argparse
import math
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "game" / "assets" / "textures"
FONT = ROOT / "game" / "assets" / "fonts" / "VT323-Regular.ttf"
MODELS = ROOT / "game" / "assets" / "models"
BODY_SIZE, HEAD_SIZE = 512, 256
HEAD_SCALE = 1.13  # a caricature needs a face you can read across a room
A_POSE = math.radians(26)  # the arms are modelled raised, then lowered

# Materials: what a face is made of (its colour is painted in `paint`).
(SKIN, JACKET, JEANS, BOOT, SOLE, HAIR, KNIT, MOUTH, TEETH, GLASSES, PHONES, PACK, LAMP, SHIRT, TIE, SOCK_L,
 SOCK_R, HAND, BELT, TAPE, CARD, CAP, BROW, EAR, NOSE, TONGUE, LID, STACHE, BRACES, POM) = range(1, 31)

# --- the four ------------------------------------------------------------------
# Metres, feet on the floor, facing -Z (Godot). `torso`: height, half width,
# depth in front, depth behind. `head`: height 0 (under the chin) .. 1 (the
# crown), half width, depth in front, depth behind.
PEOPLE = [
    dict(  # the camera operator
        name="operator", tint=(0.92, 0.5, 0.16), skin=(222, 168, 138), hair=(74, 50, 34), iris=(86, 108, 128),
        hip=0.75, leg_x=0.105, knee=0.41, thigh=0.098, calf=0.07, shoulder=(0.222, 1.225), upper=0.265, fore=0.235, arm_r=0.069,
        neck=(1.29, 0.066), chest=0.87, hem=0.83,
        torso=[(0.68, 0.150, 0.12, 0.13), (0.75, 0.192, 0.21, 0.15), (0.84, 0.222, 0.29, 0.15), (0.94, 0.228, 0.3, 0.145),
               (1.04, 0.216, 0.25, 0.138), (1.13, 0.205, 0.185, 0.13), (1.20, 0.18, 0.13, 0.112), (1.26, 0.125, 0.09, 0.088),
               (1.30, 0.078, 0.074, 0.074)],
        head=[(0, 0.012, 0.012, 0.01), (0.05, 0.062, 0.062, 0.045), (0.16, 0.088, 0.096, 0.07), (0.32, 0.096, 0.1, 0.088),
              (0.5, 0.09, 0.098, 0.1), (0.68, 0.088, 0.1, 0.106), (0.84, 0.076, 0.086, 0.094), (0.95, 0.046, 0.05, 0.058), (1, 0.008, 0.008, 0.01)],
        head_y=0.018, head_h=0.258, eye=dict(x=0.034, y=0.15, r=0.0185, up=8, low=30, tilt=-9),
        mouth=dict(t=0.27, w=0.4, corner=-0.03, open=0.0),
    ),
    dict(  # the sound technician
        name="sound", tint=(0.22, 0.62, 0.64), skin=(178, 124, 92), hair=(38, 26, 26), iris=(78, 50, 30),
        hip=0.93, leg_x=0.07, knee=0.5, thigh=0.062, calf=0.046, shoulder=(0.142, 1.375), upper=0.31, fore=0.28, arm_r=0.043,
        neck=(1.43, 0.04), chest=1.01, hem=0.9,
        torso=[(0.86, 0.112, 0.085, 0.088), (0.93, 0.118, 0.088, 0.09), (1.02, 0.108, 0.08, 0.082), (1.12, 0.112, 0.084, 0.086),
               (1.22, 0.122, 0.09, 0.094), (1.31, 0.125, 0.082, 0.096), (1.37, 0.108, 0.068, 0.084), (1.41, 0.07, 0.055, 0.066),
               (1.45, 0.055, 0.05, 0.055)],
        head=[(0, 0.008, 0.01, 0.01), (0.05, 0.03, 0.05, 0.03), (0.16, 0.052, 0.078, 0.055), (0.32, 0.068, 0.084, 0.08),
              (0.5, 0.075, 0.088, 0.096), (0.68, 0.078, 0.092, 0.102), (0.84, 0.07, 0.08, 0.09), (0.95, 0.042, 0.046, 0.056), (1, 0.006, 0.006, 0.008)],
        head_y=0.024, head_h=0.25, eye=dict(x=0.036, y=0.155, r=0.0265, up=38, low=36, tilt=0),
        mouth=dict(t=0.235, w=0.33, corner=-0.012, open=0.0),
    ),
    dict(  # the reporter
        name="reporter", tint=(0.78, 0.22, 0.2), skin=(236, 184, 152), hair=(150, 92, 44), iris=(84, 120, 78),
        hip=0.86, leg_x=0.072, knee=0.46, thigh=0.064, calf=0.047, shoulder=(0.208, 1.31), upper=0.285, fore=0.255, arm_r=0.056,
        neck=(1.375, 0.056), chest=0.95, hem=0.86,
        torso=[(0.80, 0.108, 0.09, 0.09), (0.87, 0.125, 0.1, 0.1), (0.96, 0.135, 0.108, 0.1), (1.06, 0.168, 0.145, 0.105),
               (1.16, 0.198, 0.172, 0.11), (1.24, 0.2, 0.16, 0.108), (1.30, 0.17, 0.115, 0.1), (1.345, 0.095, 0.078, 0.08),
               (1.385, 0.07, 0.066, 0.068)],
        head=[(0, 0.03, 0.05, 0.01), (0.05, 0.062, 0.112, 0.04), (0.16, 0.077, 0.122, 0.066), (0.32, 0.08, 0.1, 0.088),
              (0.5, 0.08, 0.094, 0.098), (0.68, 0.081, 0.097, 0.104), (0.84, 0.073, 0.084, 0.092), (0.95, 0.044, 0.05, 0.058), (1, 0.007, 0.007, 0.01)],
        head_y=0.006, head_h=0.264, eye=dict(x=0.032, y=0.155, r=0.0175, up=26, low=16, tilt=3),
        mouth=dict(t=0.31, w=0.56, corner=0.075, open=0.055),
    ),
    dict(  # the intern
        name="intern", tint=(0.82, 0.74, 0.24), skin=(138, 94, 68), hair=(30, 22, 20), iris=(62, 38, 24),
        hip=0.74, leg_x=0.075, knee=0.41, thigh=0.066, calf=0.05, shoulder=(0.14, 1.12), upper=0.25, fore=0.225, arm_r=0.062,
        neck=(1.18, 0.036), chest=0.82, hem=0.58,
        torso=[(0.56, 0.178, 0.135, 0.135), (0.64, 0.176, 0.135, 0.135), (0.74, 0.168, 0.13, 0.13), (0.84, 0.16, 0.125, 0.125),
               (0.94, 0.156, 0.122, 0.122), (1.04, 0.15, 0.112, 0.112), (1.10, 0.13, 0.092, 0.096), (1.145, 0.092, 0.078, 0.08),
               (1.18, 0.078, 0.072, 0.072)],
        head=[(0, 0.01, 0.012, 0.01), (0.05, 0.036, 0.052, 0.035), (0.16, 0.06, 0.08, 0.062), (0.32, 0.077, 0.087, 0.086),
              (0.5, 0.084, 0.092, 0.1), (0.68, 0.086, 0.098, 0.108), (0.84, 0.077, 0.088, 0.096), (0.95, 0.046, 0.05, 0.058), (1, 0.008, 0.008, 0.01)],
        head_y=0.012, head_h=0.252, eye=dict(x=0.037, y=0.15, r=0.0245, up=44, low=34, tilt=-7),
        mouth=dict(t=0.255, w=0.42, corner=0.035, open=0.03),
    ),
]

BONES = ["Hips", "Chest", "Head", "ArmL", "ForeL", "HandL", "ArmR", "ForeR", "HandR", "LegL", "ShinL", "LegR", "ShinR"]
EXPRESSIONS = ["rest", "talk", "fear", "blink", "quirk"]


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def to_blender(v):
    v = np.asarray(v, float)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def from_blender(v):
    v = np.asarray(v, float)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


# --- shapes --------------------------------------------------------------------

class Shape:
    """Vertices, faces, a material per face, a value per vertex."""

    def __init__(self):
        self.v, self.f, self.m, self.aux, self.n = [], [], [], [], 0

    def add(self, verts, faces, mat, aux=0.0, orient=True):
        verts = np.asarray(verts, float).reshape(-1, 3)
        if orient:  # facing out, whichever way it was wound
            c = verts - verts.mean(0)
            if sum(c[f[0]] @ np.cross(c[f[k]], c[f[k + 1]]) for f in faces for k in range(1, len(f) - 1)) < 0:
                faces = [tuple(f)[::-1] for f in faces]
        self.v.append(verts)
        self.f += [tuple(int(i) + self.n for i in f) for f in faces]
        self.m += list(mat) if np.ndim(mat) else [mat] * len(faces)
        self.aux.append(np.broadcast_to(np.asarray(aux, float), (len(verts),)))
        self.n += len(verts)

    def verts(self):
        return np.concatenate(self.v)


def grid_faces(rows, cols, wrap=True, flip=False):
    out = []
    for i in range(rows - 1):
        for j in range(cols if wrap else cols - 1):
            k = (j + 1) % cols
            q = (i * cols + j, i * cols + k, (i + 1) * cols + k, (i + 1) * cols + j)
            out.append(q[::-1] if flip else q)
    return out


def tube(path, radii, sides=10, caps=True):
    """A tube along `path`; radii: one per point, a number or (across, deep)."""
    p = np.asarray(path, float)
    tan = np.gradient(p, axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    side = np.cross(tan[0], [0, 0, 1.0])
    if np.linalg.norm(side) < 0.2:
        side = np.cross(tan[0], [0, 1.0, 0])
    verts = []
    for c, t, r in zip(p, tan, radii):
        side = side - t * side.dot(t)
        side /= np.linalg.norm(side)
        up = np.cross(side, t)
        ra, rb = (r, r) if np.ndim(r) == 0 else r
        a = np.arange(sides) / sides * math.tau
        verts.append(c + np.outer(np.cos(a) * ra, side) + np.outer(np.sin(a) * rb, up))
    faces = grid_faces(len(p), sides)
    n = len(p) * sides
    if caps:
        verts = verts + [p[:1] - tan[:1] * np.min(radii[0]) * 0.35, p[-1:] + tan[-1:] * np.min(radii[-1]) * 0.35]
        faces += [(n, (j + 1) % sides, j) for j in range(sides)]
        faces += [(n + 1, n - sides + j, n - sides + (j + 1) % sides) for j in range(sides)]
    return np.concatenate(verts), faces


def ball(center, radius, seg=10, rings=7, rot=None):
    r = np.broadcast_to(np.asarray(radius, float), (3,))
    v = [(0, 1, 0)]
    for i in range(1, rings):
        a = math.pi * i / rings
        v += [(math.sin(a) * math.cos(b), math.cos(a), math.sin(a) * math.sin(b)) for b in np.arange(seg) / seg * math.tau]
    v.append((0, -1, 0))
    f = [(0, 1 + (j + 1) % seg, 1 + j) for j in range(seg)]
    f += [tuple(i + 1 for i in q) for q in grid_faces(rings - 1, seg)]
    last = len(v) - 1
    f += [(last, last - seg + j, last - seg + (j + 1) % seg) for j in range(seg)]
    v = np.array(v) * r
    if rot is not None:
        v = v @ np.asarray(rot).T
    return v + np.asarray(center, float), f


def box(center, size, bevel=0.0):
    c, s = np.asarray(center, float), np.asarray(size, float) / 2
    if bevel <= 0:
        v = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * s + c
        return v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ring = lambda k: [(x * (s[0] - k), z * (s[2] - k)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    v = []
    for y, k in ((-s[1], bevel), (-s[1] + bevel, 0), (s[1] - bevel, 0), (s[1], bevel)):
        v += [(x, y, z) for x, z in ring(k)]
    f = grid_faces(4, 4, flip=True) + [(0, 1, 2, 3), (15, 14, 13, 12)]
    return np.array(v) + c, f


def torus(center, big, small, rot=None, seg=18, sides=6, squash=1.0):
    v = []
    for a in np.arange(seg) / seg * math.tau:
        for b in np.arange(sides) / sides * math.tau:
            r = big + small * math.cos(b)
            v.append((r * math.cos(a), small * squash * math.sin(b), r * math.sin(a)))
    f = []
    for i in range(seg):
        for j in range(sides):
            k, l = (i + 1) % seg, (j + 1) % sides
            f.append((i * sides + j, i * sides + l, k * sides + l, k * sides + j))
    v = np.array(v)
    if rot is not None:
        v = v @ np.asarray(rot).T
    return v + np.asarray(center, float), f


def rot(axis, degrees):
    return np.array(Matrix.Rotation(math.radians(degrees), 3, axis))


# --- Blender helpers -------------------------------------------------------------

def make_object(name, verts, faces, smooth_shading=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(to_blender(verts).tolist(), [], [list(f) for f in faces])
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if smooth_shading:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return ob


def activate(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def recalc_normals(ob):
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def fuse(shape, voxel, tris, iterations=4):
    """Union by voxel remesh, smoothed, decimated to about `tris`."""
    ob = make_object("fuse", shape.verts(), shape.f)
    recalc_normals(ob)
    m = ob.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel
    s = ob.modifiers.new("s", "SMOOTH")
    s.factor, s.iterations = 0.5, iterations
    activate(ob)
    for mod in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    d = ob.modifiers.new("d", "DECIMATE")
    d.ratio = min(1.0, tris / n)
    bpy.ops.object.modifier_apply(modifier="d")
    v = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", v)
    f = [tuple(p.vertices) for p in ob.data.polygons]
    bpy.data.objects.remove(ob)
    return from_blender(v.reshape(-1, 3)), f


def set_attributes(ob, mats, aux):
    me = ob.data
    a = me.attributes.new("mid", "FLOAT", "FACE")
    a.data.foreach_set("value", np.asarray(mats, float))
    b = me.attributes.new("aux", "FLOAT", "POINT")
    b.data.foreach_set("value", np.asarray(aux, float))


# --- the body ----------------------------------------------------------------------

def loft_torso(p, extra=0.0):
    t = np.array(p["torso"])
    y = np.linspace(t[0, 0], t[-1, 0], 30)
    w, f, b = (PchipInterpolator(t[:, 0], t[:, k])(y) + extra for k in (1, 2, 3))
    a = np.arange(36) / 36 * math.tau
    c, s = np.cos(a), np.sin(a)
    e = 0.88
    x = np.sign(s) * np.abs(s) ** e
    z = -np.sign(c) * np.abs(c) ** e
    rows = [np.stack([x * w[i], np.full(36, y[i]), z * np.where(z < 0, f[i], b[i])], 1) for i in range(len(y))]
    v = np.concatenate(rows + [np.array([[0, y[0], 0], [0, y[-1], 0]])])
    n = len(y) * 36
    faces = grid_faces(len(y), 36)
    faces += [(n, (j + 1) % 36, j) for j in range(36)] + [(n + 1, n - 36 + j, n - 36 + (j + 1) % 36) for j in range(36)]
    return v, faces


def torso_distance(p, v):
    """About how far outside the torso each point is (metres)."""
    t = np.array(p["torso"])
    y = np.clip(v[:, 1], t[0, 0], t[-1, 0])
    w, f, b = (np.interp(y, t[:, 0], t[:, k]) for k in (1, 2, 3))
    d = np.where(v[:, 2] < 0, f, b)
    r = np.hypot(v[:, 0] / w, v[:, 2] / d)
    return (r - 1) * np.minimum(w, d) + np.abs(v[:, 1] - y)


def arm_joints(p, side):
    sx, sy = p["shoulder"]
    d = np.array([math.sin(A_POSE) * side, -math.cos(A_POSE), 0])
    s = np.array([sx * side, sy, 0.0])
    return s, s + d * p["upper"], s + d * (p["upper"] + p["fore"]), d


def segment_distance(v, a, b):
    ab = b - a
    t = np.clip((v - a) @ ab / ab.dot(ab), 0, 1)
    return np.linalg.norm(v - (a + t[:, None] * ab), axis=1)


def rigid(name, n):
    w = np.zeros((n, len(BONES)))
    w[:, BONES.index(name)] = 1
    return w


def build_hand(p, who, side, wrist):
    """A loose fist, the arm hanging down, palm to the thigh: something can
    be held through it, pointing forward."""
    out = Shape()
    k = [1.12, 1.0, 1.05, 0.92][who]
    drop = -0.03 if who == 3 else 0.0  # (the sleeves swallow the intern's hands)
    o = np.array(wrist) + [0, -drop * 0.6, 0]
    s = side
    v, f = ball(o + np.array([s * 0.004, -0.045, 0]) * k, np.array([0.02, 0.05, 0.042]) * k, 8, 6)
    out.add(v, f, HAND)
    for i in range(4):
        z = (-0.031 + 0.0205 * i) * k
        ln = [0.95, 1.05, 1.0, 0.8][i]
        path = np.array([(s * 0.008, -0.078, z), (s * 0.003, -0.108 * ln ** 0.5, z), (-s * 0.022, -0.114 * ln ** 0.5, z),
                         (-s * 0.037, -0.094, z), (-s * 0.034, -0.076, z)]) * [k, k, 1]
        v, f = tube(o + path, np.array([0.0112, 0.0108, 0.0102, 0.0096, 0.0078]) * k, 6)
        out.add(v, f, HAND)
    path = np.array([(-s * 0.004, -0.02, -0.032), (-s * 0.018, -0.05, -0.05), (-s * 0.032, -0.08, -0.046)]) * k
    v, f = tube(o + path, np.array([0.013, 0.0125, 0.0095]) * k, 6)
    out.add(v, f, HAND)
    return out


def build_boot(p, who, side):
    out = Shape()
    x = p["leg_x"] * side
    k = [1.12, 1.1, 0.98, 1.12][who]
    # (z, half width, height of the instep): heel to toe.
    prof = [(0.075, 0.03, 0.055), (0.062, 0.042, 0.085), (0.02, 0.044, 0.1), (-0.03, 0.043, 0.085), (-0.08, 0.05, 0.062),
            (-0.125, 0.05, 0.05), (-0.155, 0.036, 0.036), (-0.165, 0.016, 0.026)]
    if who == 2:  # pointed shoes
        prof = [(z * (1.15 if z < 0 else 1), w * (0.86 if z > -0.1 else 0.66), h * 0.86) for z, w, h in prof]
    toe_out = rot("Y", -9 * side)
    ang = np.linspace(0, math.pi, 7)
    v = []
    for z, w, h in prof:
        ring = [(math.cos(a) * w * k, 0.016 + max(0.0, math.sin(a)) ** 0.8 * (h - 0.0) * k, z * k) for a in ang]
        v += ring + [(-w * k, 0.0, z * k), (w * k, 0.0, z * k)]
    v = np.array(v) @ toe_out.T + [x, 0, -0.012]
    faces, mats = [], []
    n = 9
    for i in range(len(prof) - 1):
        for j in range(n):
            faces.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
            mats.append(SOLE if j in (6, 7, 8) else BOOT)
    faces += [tuple(range(n))[::-1], tuple(range((len(prof) - 1) * n, len(prof) * n))]
    out.add(v, faces, mats + [BOOT, BOOT])
    ank = p["calf"] * 0.92
    v, f = tube([(x, 0.16, 0.004), (x, 0.11, 0.004), (x, 0.06, 0.0)], [ank * 0.8, ank * 0.82, ank * 0.85], 9)
    out.add(v, f, (SOCK_L if side < 0 else SOCK_R) if who == 3 else (BOOT if who < 2 else SOCK_L))
    return out


def build_body(who, p):
    """The clothes (one fused skin), the neck, hands, boots and what they
    wear on them. Returns verts, faces, mats, aux, weights: arms lowered."""
    cloth = Shape()
    cloth.add(*loft_torso(p), JACKET)
    # Hips and legs.
    hip, lx, kn = p["hip"], p["leg_x"], p["knee"]
    th, ca = p["thigh"], p["calf"]
    hw = lx + th * 0.72
    cloth.add(*ball((0, hip + 0.0, 0.004), (hw, 0.12, max(th * 1.25, 0.092)), 20, 12), JEANS)
    ankle = 0.15 if who == 3 else 0.085
    for s in (-1, 1):
        ys = [hip + 0.02, hip - 0.1, (hip + kn) / 2, kn + 0.05, kn, kn - 0.06, (kn + ankle) / 2, ankle + 0.05, ankle]
        rs = [th * 0.95, th * 1.04, th * 0.95, ca * 1.16, ca * 1.14, ca * 1.1, ca * 1.08, ca * 1.08, ca * 1.2]
        zs = [0, 0, -0.004, -0.008, -0.01, -0.002, 0.008, 0.006, 0.004]
        cloth.add(*tube([(s * lx, y, z) for y, z in zip(ys, zs)], rs, 16), JEANS)
    # Sleeves.
    ar = p["arm_r"]
    for s in (-1, 1):
        a, e, w, d = arm_joints(p, s)
        inner = a - np.array([s * 0.05, 0.02, 0])
        end = w + d * (0.045 if who == 3 else -0.012)
        pts = [inner, a + d * 0.01 - np.array([0, ar * 0.35, 0]), a + d * p["upper"] * 0.45, e - d * 0.03, e + d * 0.03, e + d * p["fore"] * 0.5, end - d * 0.02, end]
        k = [0.86, 0.9, 1.0, 0.95, 0.94, 0.88, 0.76, 0.8]
        if who == 3:
            k = [0.95, 0.98, 0.9, 0.92, 0.94, 0.98, 1.0, 1.0]
        cloth.add(*tube(pts, [ar * q for q in k], 14), JACKET)
        neck = p["neck"][0]  # the slope from the neck to the shoulder
        cloth.add(*tube([(0, neck - 0.045, 0.012), (a[0] * 0.5, (neck + a[1]) / 2 - 0.03, 0.008), a - np.array([0, ar * 0.12, 0])], [ar * 0.95, ar * 0.98, ar * 0.92], 14), JACKET)
    v, f = fuse(cloth, 0.009, 2900)
    # What each face is: decided by where it is.
    c = np.array([v[list(q)].mean(0) for q in f])
    arm = np.zeros(len(c), bool)
    for s in (-1, 1):
        a, e, w, _ = arm_joints(p, s)
        near = np.minimum(segment_distance(c, a, e), segment_distance(c, e, w + (w - e) * 0.4)) - ar * 1.4
        arm |= (near < 0) & (np.abs(c[:, 0]) > p["shoulder"][0] - 0.02)
    mats = np.where(arm, JACKET, JEANS)  # (where the jacket ends is painted: `paint`)

    out = Shape()
    out.add(v, f, mats)
    w = body_weights(p, v)
    # The rest: hard pieces, each on one bone.
    extra_w = []

    def piece(vf, mat, bone):
        out.add(vf[0], vf[1], mat)
        extra_w.append(rigid(bone, len(vf[0])))

    ny, nr = p["neck"]
    neck_top = ny + 0.085
    nv, nf = tube([(0, ny - 0.06, 0.012), (0, ny - 0.01, 0.01), (0, ny + 0.04, 0.006), (0, neck_top, 0.004)], [nr * 1.06, nr, nr * 0.98, nr], 12)
    out.add(nv, nf, SKIN)
    nw = np.zeros((len(nv), len(BONES)))
    h = smooth(ny - 0.02, ny + 0.06, nv[:, 1])
    nw[:, BONES.index("Head")], nw[:, BONES.index("Chest")] = h, 1 - h
    extra_w.append(nw)
    # The collar, open at the front.
    top = p["torso"][-1]
    cr = max(nr * 1.32, top[1] * 0.86)
    ang = np.linspace(-math.pi + 0.42, math.pi - 0.42, 19)
    cv = []
    for y, k in ((-0.03, 1.12), (0.022, 1.06), (0.045, 1.2), (0.012, 1.42)):
        cv += [(math.sin(a) * cr * k, top[0] + y + 0.012 * math.cos(a), math.cos(a) * cr * k * 0.98 + 0.004) for a in ang]
    piece((np.array(cv), grid_faces(4, 19, wrap=False, flip=True)), CAP if who == 3 else JACKET, "Chest")
    # The battery pack on the back, with its lamp and straps.
    t = np.array(p["torso"])
    by = p["chest"] + 0.13
    bz = float(np.interp(by, t[:, 0], t[:, 3]))
    piece(box((0, by, bz + 0.026), (0.19, 0.2, 0.075), 0.012), PACK, "Chest")
    piece(box((0.06, by + 0.06, bz + 0.068), (0.045, 0.028, 0.014)), LAMP, "Chest")
    if who == 0:
        # The shirt's edge is painted; the belt with a roll of tape on it.
        piece(torus((0.205, p["hip"] + 0.05, 0.03), 0.034, 0.017, rot("Z", 78), 14, 6), TAPE, "Hips")
    if who == 1:
        hy = p["neck"][0] - 0.002
        piece(torus((0, hy, 0.012), 0.074, 0.0085, rot("X", 14), 18, 6), PHONES, "Chest")
        for s in (-1, 1):
            piece(ball((s * 0.07, hy - 0.024, -0.045), (0.022, 0.04, 0.04), 10, 6, rot("Y", s * 24)), PHONES, "Chest")
    if who == 2:
        # The tie, over a shirt painted in the open jacket.
        ty = [p["neck"][0] - 0.03, 1.32, 1.24, 1.14, 1.03, 0.985]
        tw = [0.017, 0.015, 0.024, 0.032, 0.036, 0.004]
        fz = [-float(np.interp(y, t[:, 0], t[:, 2])) - 0.009 for y in ty]
        fz[0] = -0.072
        tv = []
        for y, hw2, z in zip(ty, tw, fz):
            tv += [(-hw2, y, z + 0.006), (0, y, z - 0.004), (hw2, y, z + 0.006), (0, y, z + 0.012)]
        piece((np.array(tv), grid_faces(6, 4, flip=True) + [(0, 1, 2, 3), (23, 22, 21, 20)]), TIE, "Chest")
        piece(box((0, p["neck"][0] - 0.035, -0.079), (0.034, 0.03, 0.022), 0.006), TIE, "Chest")
    for s in (-1, 1):
        a, _e, _w, _d = arm_joints(p, s)
        wrist = a + [0, -(p["upper"] + p["fore"]), 0]
        hand = build_hand(p, who, s, wrist)
        hv = hand.verts()
        out.add(hv, hand.f, hand.m)
        extra_w.append(rigid("HandL" if s < 0 else "HandR", len(hv)))
        boot = build_boot(p, who, s)
        bv = boot.verts()
        out.add(bv, boot.f, boot.m)
        extra_w.append(rigid("ShinL" if s < 0 else "ShinR", len(bv)))
    w = np.concatenate([w] + extra_w)
    verts = out.verts()
    n = len(v)
    verts[:n] = lower_arms(p, v, w[:n])
    return verts, out.f, np.array(out.m), np.concatenate(out.aux), w


def body_weights(p, v):
    """Skin weights of the clothes from where each vertex is (arms raised)."""
    w = np.zeros((len(v), len(BONES)))
    ix = BONES.index
    dt = torso_distance(p, v)
    left = np.ones(len(v))
    for s, a_name, f_name, h_name in ((-1, "ArmL", "ForeL", "HandL"), (1, "ArmR", "ForeR", "HandR")):
        a, e, wr, d = arm_joints(p, s)
        da = np.minimum(segment_distance(v, a, e), segment_distance(v, e, wr + d * 0.06)) - p["arm_r"]
        arm = smooth(-0.035, 0.045, dt - da) * (1 - smooth(0.03, 0.07, da)) * smooth(-0.045, 0.05, (v[:, 0] * s - p["shoulder"][0]) + 0.02)
        along = (v - a) @ d
        fore = smooth(p["upper"] - 0.05, p["upper"] + 0.05, along)
        w[:, ix(a_name)] = arm * (1 - fore)
        w[:, ix(f_name)] = arm * fore
        left -= arm
    y = v[:, 1]
    chest = smooth(p["chest"] - 0.08, p["chest"] + 0.08, y)
    w[:, ix("Chest")] = left * chest
    rest = left * (1 - chest)
    # A long jacket hangs from the hips and only half follows the legs.
    follow = 1.0
    if p["hem"] < p["hip"]:
        follow = np.where(y > p["hem"] + 0.012, 0.55, 1.0)
    leg = 1 - smooth(p["hip"] - 0.13, p["hip"] - 0.01, y)
    leg = leg * follow
    right = smooth(-0.02, 0.02, v[:, 0])
    shin = 1 - smooth(p["knee"] - 0.045, p["knee"] + 0.045, y)
    w[:, ix("Hips")] = rest * (1 - leg)
    for name, sh, share in (("LegL", "ShinL", 1 - right), ("LegR", "ShinR", right)):
        w[:, ix(name)] = rest * leg * share * (1 - shin)
        w[:, ix(sh)] = rest * leg * share * shin
    return w / w.sum(1, keepdims=True)


def lower_arms(p, v, w):
    out = v.copy()
    for s, names in ((-1, ("ArmL", "ForeL")), (1, ("ArmR", "ForeR"))):
        a = arm_joints(p, s)[0]
        k = sum(w[:, BONES.index(n)] for n in names)
        r = np.array(Matrix.Rotation(-A_POSE * s, 3, "Z"))
        out += k[:, None] * (((v - a) @ r.T + a) - v)
    return out


def joints(p):
    sx, sy = p["shoulder"]
    j = {"Hips": (0, p["hip"], 0), "Chest": (0, p["chest"], 0), "Head": (0, p["neck"][0], 0)}
    for s, k in ((-1, "L"), (1, "R")):
        j["Arm" + k] = (s * sx, sy, 0)
        j["Fore" + k] = (s * sx, sy - p["upper"], 0)
        j["Hand" + k] = (s * sx, sy - p["upper"] - p["fore"], 0)
        j["Leg" + k] = (s * p["leg_x"], p["hip"], 0)
        j["Shin" + k] = (s * p["leg_x"], p["knee"], 0)
    return j


PARENT = {"Chest": "Hips", "Head": "Chest", "ArmL": "Chest", "ForeL": "ArmL", "HandL": "ForeL", "ArmR": "Chest", "ForeR": "ArmR",
          "HandR": "ForeR", "LegL": "Hips", "ShinL": "LegL", "LegR": "Hips", "ShinR": "LegR"}


# --- the head -------------------------------------------------------------------------
# Positions from the neck joint. `expression` changes numbers, never the
# topology, so every expression is a shape key.

def face_numbers(who, p, expression):
    """jaw drop, lips apart, corners, mouth width, brows (lift, worry), lids."""
    m, e = p["mouth"], p["eye"]
    n = dict(jaw=0.0, part=m["open"], corner=m["corner"], width=m["w"], lift=0.0, worry=0.0, up=e["up"], low=e["low"], bulge=0.0,
             one_brow=0.0, skew=0.0, cheeks=0.0)
    n["worry"] = [-0.12, 0.22, -0.1, 0.42][who]
    n["lift"] = [-0.002, 0.004, 0.004, 0.006][who]
    if expression == "talk":
        n.update(jaw=0.03, part=m["open"] + 0.02, width=m["w"] * 0.86)
    elif expression == "fear":
        n.update(jaw=[0.042, 0.03, 0.02, 0.036][who], part=m["open"] + [0.03, 0.05, 0.05, 0.05][who], corner=[-0.07, -0.08, 0.03, -0.05][who],
                 width=m["w"] * [1.05, 1.25, 1.12, 1.2][who], lift=[0.02, 0.022, 0.024, 0.02][who], worry=0.55, up=62, low=52, bulge=0.007)
    elif expression == "blink":
        n.update(up=-22, low=22)
    elif expression == "quirk":
        if who == 0:    # a yawn
            n.update(jaw=0.05, part=0.03, width=m["w"] * 0.62, corner=-0.02, lift=0.012, worry=0.2, up=-22, low=22)
        elif who == 1:  # not buying it: lips to one side, one brow up
            n.update(width=m["w"] * 0.55, skew=0.016, corner=0.0, one_brow=0.016, up=14, low=14)
        elif who == 2:  # the wink-to-camera smile
            n.update(part=0.075, corner=0.12, width=m["w"] * 1.14, one_brow=0.02, cheeks=0.004, up=16)
        else:           # everything is fine: all the teeth at once
            n.update(part=0.11, corner=0.05, width=m["w"] * 1.45, lift=0.014, worry=0.5, cheeks=0.004, up=54, low=40)
    return n


COLS = 44
FACE_COLS = np.concatenate([np.linspace(-math.pi, -1.25, 8)[:-1], np.linspace(-1.25, 1.25, 30), np.linspace(1.25, math.pi, 8)[1:]])
# Rows: 9 under the mouth, 5 across it (inside), 17 above.
LOW_ROWS, IN_ROWS, HIGH_ROWS = 9, 5, 18


class Head:
    def __init__(self, who, p):
        self.who, self.p = who, p
        h = np.array(p["head"])
        self.w, self.f, self.b = (PchipInterpolator(h[:, 0], h[:, k]) for k in (1, 2, 3))

    def surface(self, phi, t, out=0.0):
        """The skull: phi around (0 = the face), t from under the chin to the crown."""
        t = np.clip(t, 0, 1)
        s, c = np.sin(phi), np.cos(phi)
        e = 0.92
        x = np.sign(s) * np.abs(s) ** e * (self.w(t) + out)
        z = np.where(c > 0, -np.abs(c) ** e * (self.f(t) + out), np.abs(c) ** e * (self.b(t) + out))
        y = self.p["head_y"] + self.p["head_h"] * t
        return np.stack(np.broadcast_arrays(x, y, z), -1)

    def front(self, x, y):
        """z of the face at (x, y)."""
        t = (y - self.p["head_y"]) / self.p["head_h"]
        s = np.clip(np.abs(x) / self.w(np.clip(t, 0, 1)), 0, 0.98) ** (1 / 0.92)
        return float(-np.sqrt(1 - s * s) ** 0.92 * self.f(np.clip(t, 0, 1)))

    def build(self, expression):
        p, who, n = self.p, self.who, face_numbers(self.who, self.p, expression)
        out = Shape()
        hh = p["head_h"]
        # -- the face
        tm = p["mouth"]["t"]
        phi = FACE_COLS
        q = np.abs(phi) / n["width"]
        inside = np.where(q < 1, np.sqrt(np.clip(1 - q * q, 0, 1)), 0.0)
        # Outside the mouth its rows spread out again round the head.
        spread = np.clip((q - 1) * n["width"], 0, 0.5) * 0.06
        center = tm + n["corner"] * np.where(q < 1, q * q, np.exp(-((q - 1) * 1.6) ** 2)) * 0.5
        top = center + inside * n["part"] * 0.5 + spread + 0.0015
        bottom = center - inside * n["part"] * 0.5 - spread - 0.0015
        rows, aux, mats = [], [], []
        base_low = np.concatenate([[0.0], np.linspace(0.02, tm - 0.03, LOW_ROWS - 1)])
        base_high = np.concatenate([np.linspace(tm + 0.03, 0.9, HIGH_ROWS - 5), [0.94, 0.965, 0.985, 0.996, 1.0]])
        front = smooth(-0.35, 0.45, np.cos(phi))
        cheek = 1 - smooth(n["width"] * 0.95, 1.7, np.abs(phi))  # the jaw stretches the cheeks, it is not a hinge

        def push(t, lower, lips, pocket=0.0):
            v = self.surface(phi, t)
            v[:, 0] += n["skew"] * np.exp(-((t - tm) / 0.09) ** 2) * front
            drop = n["jaw"] * lower * (front + (cheek - front) * smooth(0.0, tm, t) ** 0.7)
            v[:, 1] -= drop
            v[:, 2] += drop * 0.35
            v[:, 2] += pocket
            v[:, 2] -= lips * 0.004 * np.exp(-(q / 0.95) ** 4)
            # Eye sockets, cheeks.
            e = p["eye"]
            for s in (-1, 1):
                d = np.hypot(v[:, 0] - s * e["x"], (v[:, 1] - e["y"]) * 1.05)
                v[:, 2] += np.exp(-(d / (e["r"] * 1.15)) ** 4) * e["r"] * 0.75 * (np.cos(phi) > 0.2)
                d = np.hypot(v[:, 0] - s * e["x"] * 1.35, v[:, 1] - (e["y"] - e["r"] * 2.0))
                puff = [0.009, 0.0, 0.004, 0.003][who] + n["cheeks"]
                v[:, 2] -= np.exp(-(d / 0.022) ** 2) * puff * (np.cos(phi) > 0.2)
            rows.append(v)
            aux.append(np.full(COLS, lips) * (q < 1.02))

        for t0 in base_low:
            push(t0 + (bottom - 0.026 - (tm - 0.03)) * (t0 / (tm - 0.03)) ** 2, 1.0, 0.0)
        push(bottom - 0.02, 1.0, 1.0)
        push(bottom, 1.0, 1.0)
        for i in range(IN_ROWS):
            f = (i + 1) / (IN_ROWS + 1)
            depth = 0.034 * (1 - (2 * f - 1) ** 4) * inside
            push(bottom + (top - bottom) * f, 1 - f, 0.0, depth)
        push(top, 0.0, 1.0)
        push(top + 0.017, 0.0, 1.0)
        for t0 in base_high:
            push(t0 + (top + 0.023 - (tm + 0.03)) * ((1 - t0) / (0.97 - tm)) ** 3, 0.0, 0.0)
        r = len(rows)
        faces = grid_faces(r, COLS - 1 + 1, wrap=False)
        first_in = LOW_ROWS + 1
        for i in range(r - 1):
            for j in range(COLS - 1):
                in_mouth = first_in <= i <= first_in + IN_ROWS and abs(phi[j] + phi[j + 1]) / 2 < p["mouth"]["w"]
                mats.append(MOUTH if in_mouth else SKIN)
        out.add(np.concatenate(rows), faces, mats, np.concatenate(aux))
        self.grid = (r, COLS)
        # -- teeth: one strip behind each lip; the lower one goes with the jaw
        for upper in (True, False):
            wmax = p["mouth"]["w"] * (0.92 if upper else 0.75)
            a = np.linspace(-wmax, wmax, 13)
            tooth = 0.05 if upper else 0.035
            tv = []
            for dt, inset in ((0.02, 0.010), (-tooth, 0.009), (-tooth, 0.02)):
                t = tm + n["corner"] * (a / n["width"]) ** 2 * 0.4 + (n["part"] * 0.3 + dt if upper else -n["part"] * 0.3 - dt)
                v = self.surface(a, t)
                v[:, 2] += inset
                v[:, 0] = v[:, 0] * 0.95 + n["skew"]
                if not upper:
                    v[:, 1] -= n["jaw"]
                    v[:, 2] += n["jaw"] * 0.35
                tv.append(v)
            out.add(np.concatenate(tv), grid_faces(3, 13, wrap=False, flip=upper), BRACES if who == 3 and upper else TEETH, np.tile(np.linspace(0, 1, 13), 3), False)
        v, f = ball(self.surface(0.0, tm - 0.05) + np.array([0, -n["jaw"] * 0.95, 0.034]), (0.022, 0.007, 0.024), 8, 5)
        out.add(v, f, TONGUE)
        self.nose(out)
        self.eyes(out, n)
        self.ears(out)
        self.hair(out)
        return out

    def nose(self, out):
        who, e = self.who, self.p["eye"]
        y0 = e["y"] - [0.036, 0.034, 0.034, 0.032][who]
        z0 = self.front(0, y0)
        size = [(0.0255, 0.0225, 0.027), (0.0105, 0.0125, 0.021), (0.0125, 0.013, 0.021), (0.0165, 0.0135, 0.0165)][who]
        out.add(*ball((0, y0, z0 - size[2] * 0.55), size, 10, 7), NOSE)
        # The bridge.
        top = e["y"] + 0.008
        path = [(0, top, self.front(0, top) + 0.004), (0, (top + y0) / 2, self.front(0, (top + y0) / 2) - size[2] * 0.42), (0, y0, z0 - size[2] * 0.7)]
        out.add(*tube(path, [0.0075, 0.0085, size[0] * 0.7], 8), NOSE)
        for s in (-1, 1):
            out.add(*ball((s * size[0] * 0.85, y0 - size[1] * 0.25, z0 - size[2] * 0.15), np.array(size) * [0.5, 0.55, 0.6], 7, 5), NOSE)

    def eye_center(self, s, bulge=0.0):
        e = self.p["eye"]
        return np.array([s * e["x"], e["y"], self.front(e["x"], e["y"]) + e["r"] * 0.52 - bulge])

    def eyes(self, out, n):
        who, e = self.who, self.p["eye"]
        r = e["r"] * 1.09
        b = np.radians(np.linspace(-84, 84, 9))
        for s in (-1, 1):
            c = self.eye_center(s)
            tilt = rot("Z", e["tilt"] * s)
            up = n["up"]
            if n["one_brow"] and s > 0:
                up = min(up + 24, 60)
            for edge, back, flip in ((up, 118, True), (-n["low"], -112, False)):
                al = np.radians(np.array([edge, edge, *np.linspace(edge, back, 5)[1:]]))
                rad = np.array([r * 0.93, r, r, r, r, r * 0.98])
                v = np.concatenate([np.stack([np.sin(b), np.cos(b) * math.sin(a), -np.cos(b) * math.cos(a)], 1) * k for a, k in zip(al, rad)])
                line = np.repeat([1.0, 1.0, 0, 0, 0, 0], 9)
                out.add(v @ tilt.T + c, grid_faces(6, 9, wrap=False, flip=not flip), LID, line if edge == up else line * 0.3)
            # Brows: a bar bent round the forehead.
            q = np.linspace(-1, 1, 6)
            half = [0.026, 0.019, 0.022, 0.021][who]
            thick = [0.0075, 0.0042, 0.0062, 0.0045][who]
            lift = n["lift"] + (n["one_brow"] if s > 0 else -n["one_brow"] * 0.35)
            pts = []
            for u in q:
                x = s * e["x"] * 1.04 + u * half
                y = e["y"] + e["r"] * 1.32 + 0.006 + lift - u * s * n["worry"] * half - 0.006 * u * u
                pts.append((x, y, self.front(x, y) - 0.0035))
            out.add(*tube(pts, [(thick * k, thick * 0.8 * k) for k in (0.6, 1, 1.1, 1.05, 0.9, 0.5)], 6), BROW)
        if who == 1:  # glasses like the bottom of a bottle
            z = self.eye_center(1)[2] - e["r"] * 0.98
            for s in (-1, 1):
                out.add(*torus((s * (e["x"] + 0.003), e["y"] - 0.002, z), e["r"] * 1.3, 0.0036, rot("X", 90), 18, 5), GLASSES)
                side = [(s * (e["x"] + e["r"] * 1.36), e["y"] + 0.004, z), (s * 0.079, e["y"] + 0.006, z + 0.035), (s * 0.081, e["y"], 0.012)]
                out.add(*tube(side, [0.003] * 3, 5), GLASSES)
            out.add(*tube([(-0.006, e["y"] + 0.004, z), (0, e["y"] + 0.008, z - 0.003), (0.006, e["y"] + 0.004, z)], [0.0032] * 3, 5), GLASSES)
        if who == 2:  # the moustache: two brushes over the smile
            tm = self.p["mouth"]["t"]
            for s in (-1, 1):
                pts = []
                for u in np.linspace(0, 1, 6):
                    a = s * u * 0.44
                    t = tm + 0.07 + n["corner"] * 0.35 * u * u + n["part"] * 0.3 - 0.028 * u * (1 - u) + 0.02 * u ** 4
                    v = self.surface(a, t)
                    pts.append(v + [0, 0, -0.006])
                out.add(*tube(pts, [0.011, 0.012, 0.0115, 0.0095, 0.0065, 0.003], 7), STACHE)

    def ears(self, out):
        who, e = self.who, self.p["eye"]
        size = [0.042, 0.026, 0.03, 0.03][who]
        stick = [50, 20, 14, 24][who]
        y = e["y"] - 0.012
        t = (y - self.p["head_y"]) / self.p["head_h"]
        for s in (-1, 1):
            r = rot("Y", s * stick) @ rot("X", -10)
            base = np.array([s * float(self.w(t)) * 0.965, y, 0.006])
            c = base + r @ np.array([s * 0.004, 0, size * 0.55])
            v, f = ball((0, 0, 0), (size * 0.2, size, size * 0.72), 12, 8)
            # Hollow on the outer side.
            d = np.hypot(v[:, 1] / size, v[:, 2] / (size * 0.72))
            v[:, 0] -= s * np.where(v[:, 0] * s > 0, 1, 0) * np.exp(-(d / 0.62) ** 4) * size * 0.26
            out.add(v @ r.T + c, f, EAR, np.exp(-(d / 0.6) ** 4) * (v[:, 0] * s > -size * 0.1))

    def shell(self, hairline, thick, wave=0.0, seed=0, rows=9):
        """Hair on the skull: from `hairline` (t by angle) up to the crown."""
        rng = np.random.default_rng(seed)
        phi = FACE_COLS[:-1]
        k = rng.uniform(0, math.tau, 6)
        v = []
        for i in range(rows):
            s = i / (rows - 1)
            t = hairline(phi) + (1 - hairline(phi)) * s ** 0.8
            bump = wave * (np.sin(phi * 9 + s * 7 + k[0]) + np.sin(phi * 15 - s * 9 + k[1]) * 0.6)
            o = -0.006 if i == 0 else thick * (0.75 + 0.25 * math.sin(s * math.pi)) + bump
            v.append(self.surface(phi, t, 0) + self.outward(phi, t) * np.reshape(o * np.ones(len(phi)), (-1, 1)))
        return np.concatenate(v), grid_faces(rows, len(phi))

    def outward(self, phi, t):
        up = np.clip((t - 0.62) / 0.38, 0, 1) ** 2
        d = np.stack([np.sin(phi) * (1 - up * 0.7), up * 1.2, -np.cos(phi) * (1 - up * 0.7)], -1)
        return d / np.linalg.norm(d, axis=-1, keepdims=True)

    def line(self, front, side, back):
        def f(phi):
            a = np.abs(phi)
            return front + (side - front) * smooth(0.75, 1.25, a) + (back - side) * smooth(1.75, 2.3, a)
        return f

    def hair(self, out):
        who, h, y0 = self.who, self.p["head_h"], self.p["head_y"]
        if who == 0:
            out.add(*self.shell(self.line(0.86, 0.66, 0.22), 0.009, 0.003, 1), HAIR)
            # The cap: two sizes too small, on the very top.
            c = np.array([0.0, y0 + h * 0.83, 0.01])
            v = []
            prof = [(0.086, -0.004), (0.093, 0.002), (0.094, 0.018), (0.088, 0.026), (0.084, 0.03), (0.083, 0.05), (0.07, 0.074), (0.042, 0.092), (0.012, 0.1)]
            a = np.arange(22) / 22 * math.tau
            for r, y in prof:
                v += [(math.sin(b) * r, y, -math.cos(b) * r * 1.13) for b in a]
            r = rot("X", 9) @ rot("Z", -6)
            f = grid_faces(len(prof), 22) + [tuple(range(22 * 8, 22 * 9))]
            out.add(np.array(v) @ r.T + c, f, KNIT)
            out.add(*ball(c + r @ np.array([0, 0.112, 0]), 0.023, 9, 7), POM)
        elif who == 1:
            out.add(*self.shell(self.line(0.8, 0.66, 0.2), 0.012, 0.0025, 2), HAIR)
            # A fringe that lost the argument with the damp.
            rng = np.random.default_rng(4)
            for i in range(7):
                a = -0.75 + i * 0.25
                q = self.surface(a, 0.86) + [0, 0.004, -0.008]
                out.add(*tube([q, q + [math.sin(a) * 0.016, -0.012, -0.012], q + [math.sin(a) * 0.03 + rng.uniform(-0.008, 0.008), -0.026 + rng.uniform(-0.006, 0.012), -0.012]],
                              [0.009, 0.007, 0.002], 5), HAIR)
        elif who == 2:
            # What is under the toupee: a horseshoe of real hair.
            out.add(*self.horseshoe(), HAIR)
        else:
            out.add(*self.shell(self.line(0.84, 0.7, 0.2), 0.01, 0.002, 3), HAIR)
            rng = np.random.default_rng(7)
            for i in range(26):  # curls escaping from under the cap
                a = -math.pi + (i + 0.5) / 26 * math.tau
                if abs(a) < 0.35 or 1.0 < abs(a) < 1.95:  # (the ears)
                    continue
                low = float(self.line(0.8, 0.56, 0.3)(np.array(a)))
                t = low + rng.uniform(-0.02, 0.05)
                q = self.surface(a, t, 0.008)
                out.add(*ball(q, rng.uniform(0.013, 0.02), 6, 5), HAIR)
            c = np.array([0.0, y0 + h * 0.74, 0.004])
            prof = [(0.099, 0.0), (0.102, 0.008), (0.101, 0.03), (0.092, 0.058), (0.067, 0.08), (0.032, 0.091), (0.006, 0.094)]
            a = np.arange(22) / 22 * math.tau
            v = [(math.sin(b) * r, y, -math.cos(b) * r * 1.14 + 0.003) for r, y in prof for b in a]
            r = rot("X", 7) @ rot("Y", 14)
            out.add(np.array(v) @ r.T + c, grid_faces(len(prof), 22) + [tuple(range(22 * 6, 22 * 7))], CAP)
            # The peak, at the back and a little to one side.
            pv = []
            for rr, y in ((0.0, 0.006), (0.038, 0.002), (0.066, -0.01)):
                for b in np.linspace(-0.85, 0.85, 9):
                    pv.append((math.sin(b) * (0.098 + rr * 0.55), y - 0.012 * (b * b), math.cos(b) * (0.108 + rr)))
            pv = np.array(pv)
            under = pv - [0, 0.005, 0]
            n = len(pv)
            fs = grid_faces(3, 9, wrap=False, flip=True)
            faces = fs + [tuple(i + n for i in q)[::-1] for q in fs] + [(18 + j, 19 + j, 19 + j + n, 18 + j + n) for j in range(8)]
            faces += [(0, 9, 9 + n, n), (9, 18, 18 + n, 9 + n), (17, 8, 8 + n, 17 + n), (26, 17, 17 + n, 26 + n)]
            out.add(np.concatenate([pv, under]) @ r.T + c, faces, CAP)

    def horseshoe(self):
        phi = np.concatenate([np.linspace(1.45, math.pi, 12), np.linspace(-math.pi, -1.45, 12)[1:]])
        v = []
        for i in range(6):
            s = i / 5
            t = 0.24 + 0.5 * s + 0.12 * np.clip(1.9 - np.abs(phi), 0, 1) * (1 - s)
            o = 0.012 * math.sin(math.pi * (0.12 + 0.8 * s)) - (0.012 if i in (0, 5) else 0)
            o = np.where(np.abs(phi) < 1.5, -0.006, o)
            v.append(self.surface(phi, t) + self.outward(phi, t * 0) * np.reshape(o, (-1, 1)))
        return np.concatenate(v), grid_faces(6, len(phi), wrap=False)

    def loose(self):
        """The piece that moves by itself (on its own joint), if there is one:
        (joint, parent bone, shape)."""
        who, h, y0 = self.who, self.p["head_h"], self.p["head_y"]
        out = Shape()
        if who == 1:  # the ponytail
            j = self.surface(math.pi, 0.72) + [0, 0, 0.004]
            blobs = Shape()
            rng = np.random.default_rng(5)
            blobs.add(*tube([(0, 0, -0.01), (0, 0.01, 0.03), (0, -0.02, 0.07)], [0.018, 0.02, 0.04], 8), HAIR)
            for i in range(34):
                u = rng.uniform(0, 1)
                d = rng.standard_normal(3)
                d /= np.linalg.norm(d)
                c = np.array([0, -0.02 - 0.13 * u, 0.075 + 0.02 * math.sin(u * 3)]) + d * [0.062, 0.05, 0.05] * (1.05 - 0.55 * u)
                blobs.add(*ball(c, rng.uniform(0.02, 0.032) * (1.1 - 0.4 * u), 7, 5), HAIR)
            out.add(*fuse(blobs, 0.007, 420, 1), HAIR)
            out.add(*torus((0, 0.008, 0.02), 0.02, 0.007, rot("X", 80), 10, 5), TIE)
            return j, "Head", out
        if who == 2:  # the toupee: a wave set in concrete
            j = np.array([0, y0 + h * 0.78, 0.0])
            blobs = Shape()
            v, f = self.shell(self.line(0.8, 0.62, 0.55), 0.02, 0.0, 6, 9)
            blobs.add(v, f + [tuple(range(len(FACE_COLS) - 1))[::-1]], HAIR)
            for i, (x, r) in enumerate([(-0.045, 0.022), (-0.012, 0.03), (0.024, 0.033), (0.055, 0.024)]):
                path = [(x * 0.9, y0 + h * (1.02 - 0.03 * abs(i - 1.5)), 0.05), (x, y0 + h * 1.07, 0.0), (x * 1.1, y0 + h * 1.1, -0.055), (x * 1.2 + 0.008, y0 + h * 0.99, -0.1),
                        (x * 1.25 + 0.014, y0 + h * 0.93, -0.097)]
                blobs.add(*tube(path, [r * 0.7, r, r * 1.05, r * 0.8, r * 0.4], 8), HAIR)
            v, f = fuse(blobs, 0.006, 620, 2)
            out.add(v - j, f, HAIR)
            return j, "Head", out
        if who == 3:  # the visitor's card
            t = np.array(self.p["torso"])
            ny = self.p["neck"][0]
            fz = lambda y: -float(np.interp(y, t[:, 0], t[:, 2])) - 0.008
            j = np.array([0, ny - 0.035, fz(ny - 0.035) + 0.004])
            low = ny - 0.21
            for s in (-1, 1):
                pts = [(s * 0.058, ny - 0.02, -0.06), (s * 0.04, ny - 0.08, fz(ny - 0.08)), (s * 0.018, ny - 0.15, fz(ny - 0.15)), (0, low, fz(low))]
                out.add(*tube(np.array(pts) - j, [(0.006, 0.0022)] * 4, 4), TIE)
            out.add(*box(np.array([0, low - 0.045, fz(low - 0.03) - 0.004]) - j, (0.066, 0.088, 0.006)), CARD)
            return j, "Chest", out
        return None


def build_eye(r):
    """Rings from the pupil outwards. The texture is a strip: pupil, iris,
    its rim, white. Scared, the iris shrinks (shape key)."""
    def verts(iris):
        a = [0.0, iris * 0.48, iris * 0.48, iris * 0.86, iris * 0.86, iris, iris, 55, 80, 105, 140, 180]
        v = []
        for d in a:
            d = math.radians(d)
            v += [(math.sin(d) * math.cos(b) * r, math.sin(d) * math.sin(b) * r, -math.cos(d) * r) for b in np.arange(14) / 14 * math.tau]
        return np.array(v)
    faces, bands = [], []
    for i in range(11):
        if i in (1, 3, 5):
            continue  # (the colour changes here: two rings at the same place)
        band = 0 if i == 0 else 1 if i == 2 else 2 if i == 4 else 3
        for f in grid_faces(2, 14):
            faces.append(tuple(k + i * 14 for k in f))
            bands.append(band)
    return verts(38), verts(19), faces, bands


# --- baking and painting ------------------------------------------------------------------

def setup_cycles():
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 1
    s.cycles.use_denoising = False
    s.render.bake.margin = 6
    s.render.bake.margin_type = "EXTEND"
    s.world = s.world or bpy.data.worlds.new("w")
    s.world.light_settings.distance = 0.09


def bake(ob, kind, size):
    """One map of `ob` through its UVs, as an array (bottom row first)."""
    me = ob.data
    img = bpy.data.images.new("bake", size, size, float_buffer=True, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    m = bpy.data.materials.new("bake")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    target = nt.nodes.new("ShaderNodeTexImage")
    target.image = img
    nt.nodes.active = target
    scene = bpy.context.scene
    scene.cycles.samples = 48 if kind == "AO" else 1 if kind != "NORMAL" else 8
    if kind in ("pos", "mid", "aux"):
        em = nt.nodes.new("ShaderNodeEmission")
        if kind == "pos":
            src = nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
            add = nt.nodes.new("ShaderNodeVectorMath")
            add.operation = "ADD"
            add.inputs[1].default_value = (4, 4, 4)
            nt.links.new(src, add.inputs[0])
            src = add.outputs[0]
        else:
            a = nt.nodes.new("ShaderNodeAttribute")
            a.attribute_name = kind
            src = a.outputs["Fac"]
        nt.links.new(src, em.inputs["Color"])
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        bake_type = "EMIT"
    else:
        bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
        bake_type = kind
        if kind == "NORMAL":
            wrinkles(nt, bsdf)
    old = list(me.materials)
    me.materials.clear()
    me.materials.append(m)
    activate(ob)
    bpy.ops.object.bake(type=bake_type, use_clear=True)
    px = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(px)
    me.materials.clear()
    for o in old:
        me.materials.append(o)
    bpy.data.images.remove(img)
    bpy.data.materials.remove(m)
    px = px.reshape(size, size, 4)[..., :3].astype(float)
    if kind == "pos":
        return from_blender(px - 4)
    return px[..., 0] if kind in ("mid", "aux", "AO") else px


def wrinkles(nt, bsdf):
    """Folds in the cloth: noise pulled sideways, deeper on the clothes."""
    n = nt.nodes
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (5, 5, 11)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    tex = n.new("ShaderNodeTexNoise")
    tex.inputs["Detail"].default_value = 2.0
    tex.inputs["Distortion"].default_value = 1.6
    tex.inputs["Scale"].default_value = 1.0
    nt.links.new(mp.outputs[0], tex.inputs["Vector"])
    at = n.new("ShaderNodeAttribute")
    at.attribute_name = "mid"
    cloth = n.new("ShaderNodeMath")  # jacket and jeans only
    cloth.operation = "COMPARE"
    cloth.inputs[1].default_value = (JACKET + JEANS) / 2
    cloth.inputs[2].default_value = 0.6
    nt.links.new(at.outputs["Fac"], cloth.inputs[0])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(cloth.outputs[0], bump.inputs["Strength"])
    nt.links.new(tex.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])


def noise(rng, sigma, size):
    a = gaussian_filter(rng.standard_normal((size, size)), sigma, mode="wrap")
    return a / a.std()


def band(x, a, b):
    return (x >= a) & (x < b)


def paint(who, p, ob, neck_y, size):
    """Colours from the baked maps. `neck_y`: added to a head's height."""
    rng = np.random.default_rng(20 + who + (7 if neck_y else 0))
    pos, mid, aux, ao = (bake(ob, k, size) for k in ("pos", "mid", "aux", "AO"))
    mid = np.round(mid).astype(int)
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    col = np.zeros((size, size, 3)) + 90.0
    skin, hair = np.array(p["skin"], float), np.array(p["hair"], float)
    tint = np.array(p["tint"]) * 255 * 0.86
    fine, soft, big = (noise(rng, k * size / 256, size) for k in (0.5, 2.0, 8.0))

    def fill(sel, c, grain=0.0, patches=0.0):
        k = 1 + grain * fine[sel] + patches * soft[sel]
        col[sel] = np.asarray(c, float) * k[:, None]

    def over(sel, c, k=1.0):
        kk = np.broadcast_to(np.asarray(k, float), sel.shape)[sel][:, None]
        col[sel] = col[sel] * (1 - kk) + np.asarray(c, float) * kk

    # -- clothes
    mid[(mid == JEANS) & (y > p["hem"])] = JACKET
    s = mid == JACKET
    fill(s, tint, 0.045, 0.05)
    weave = ((np.floor(y * 220) + np.floor((np.abs(x) + z) * 220)) % 2) * 0.03
    col[s] *= (1 - weave[s])[:, None]
    arm = np.abs(x) > p["shoulder"][0] - 0.012
    sh, el, wr = p["shoulder"][1], p["shoulder"][1] - p["upper"], p["shoulder"][1] - p["upper"] - p["fore"]
    dark = tint * 0.5
    stripe_y = p["chest"] + (0.17 if who != 2 else 0.12)
    silver = (206, 210, 200)
    body = s & ~(arm & (y < sh - 0.06))
    sleeve = s & arm & (y < sh - 0.06)
    over(body & band(y, stripe_y - 0.024, stripe_y + 0.024), dark)
    over(body & band(y, stripe_y - 0.016, stripe_y + 0.016), silver)
    over(sleeve & band(y, el - 0.075, el - 0.027), dark)
    over(sleeve & band(y, el - 0.067, el - 0.035), silver)
    front = body & (z < 0)
    over(front & (np.abs(x) < 0.005), tint * 0.3)                                   # the zip
    over(front & band(np.abs(x), 0.007, 0.011), tint * 0.72)
    hem = p["hem"]
    over(body & (y < hem + 0.036), tint * 0.62)                                      # ribbed hem and cuffs
    over(body & (y < hem + 0.036) & ((np.floor(np.arctan2(x, z) * 34) % 2) == 0), tint * 0.5)
    cuff = wr - 0.045 if who == 3 else wr + 0.012
    over(sleeve & (y < cuff + 0.032), tint * 0.6)
    pocket = p["chest"] - (0.02 if who != 3 else 0.12)
    px, py = np.abs(np.abs(x) - 0.085), np.abs(y - pocket)
    over(front & (px < 0.042) & (py < 0.042) & ~((px < 0.036) & (py < 0.036)), tint * 0.6)
    over(front & (px < 0.042) & band(y, pocket + 0.02, pocket + 0.027), tint * 0.6)
    if who == 0:
        # The jacket and the shirt give up over the belly.
        lift = 0.075 * np.exp(-(x / 0.12) ** 2)
        gap = (z < -0.05) & (mid == JACKET) & ~arm
        over(gap & (y < hem + 0.036 + lift), tint * 0.55)
        over(gap & (y < hem + lift + 0.004), (224, 220, 206))
        over(gap & (y < hem + lift - 0.022), skin * 0.97)
        over(gap & (np.hypot(x / 1.3, y - (hem + lift - 0.046)) < 0.0075), skin * 0.36)
        low = (mid == JACKET) & ~arm & (y < hem + 0.004) & (z > -0.05)
        over(low, tint * 0.5)
    if who == 2:
        # Open at the neck: shirt and lapels.
        v = (y - (p["chest"] + 0.1)) * 0.27
        over(front & (np.abs(x) < v + 0.014) & (y > p["chest"] + 0.05), tint * 0.55)
        over(front & (np.abs(x) < v) & (y > p["chest"] + 0.1), (232, 230, 220))
        over(front & band(x, 0.07, 0.125) & band(y, 1.205, 1.213), (236, 234, 226))  # a handkerchief
    if who == 1:
        over(front & (np.abs(np.abs(x) - 0.06) < 0.009) & (y > p["chest"] - 0.02), tint * 0.42)  # the pack's straps
    if who == 3:
        over(front & (np.abs(x + 0.055) < 0.017) & (np.abs(y - 0.9) < 0.013), (238, 232, 214))  # the price tag, still on
        over(front & (np.hypot(x - 0.03, (y - 0.74) * 1.4) < 0.02 + 0.004 * soft), tint * 0.45, 0.75)  # soup

    s = mid == JEANS
    base = [np.array([52, 62, 92]), np.array([44, 44, 54]), np.array([92, 82, 70]), np.array([74, 92, 128])][who].astype(float)
    fill(s, base, 0.08, 0.06)
    fade = np.exp(-((y - p["knee"]) / 0.07) ** 2) * (z < 0)
    over(s, base * 1.5, 0.5 * fade)
    over(s & (np.abs(np.abs(x) - p["leg_x"]) > p["thigh"] * 0.98) & (np.abs(z) < 0.006), base * 0.6)
    if who == 2:  # a crease you could cut yourself on
        over(s & (np.abs(np.abs(x) - p["leg_x"]) < 0.004), base * 1.35)
    if who == 3:  # rolled up twice
        over(s & (y < 0.2), base * 1.55)
        over(s & band(y, 0.172, 0.178), base * 0.8)
    if who in (0, 1):
        over(s & band(y, p["hip"] + 0.025, p["hip"] + 0.075), (46, 34, 26))

    # -- the bits and pieces
    fill(mid == BOOT, [(96, 62, 36), (34, 32, 36), (40, 24, 20), (206, 200, 188)][who], 0.08, 0.1)
    lace = (mid == BOOT) & band(y, 0.055, 0.12) & (z < -0.02) & ((np.floor(z * 90) % 2) == 0)
    over(lace & (np.abs(np.abs(x) - p["leg_x"]) < 0.017), [(196, 176, 130), (150, 60, 60), (30, 18, 16), (196, 50, 44)][who], 0.9 if who != 2 else 0)
    fill(mid == SOLE, [(38, 30, 24), (222, 216, 204), (20, 16, 14), (236, 232, 222)][who], 0.06)
    fill(mid == SOCK_L, (196, 56, 48) if who == 3 else (30, 28, 34), 0.08)
    fill(mid == SOCK_R, (70, 140, 82), 0.08)
    over(((mid == SOCK_L) | (mid == SOCK_R)) & (who == 3) & ((np.floor(y * 90) % 3) == 0), (232, 226, 208))
    fill(mid == PACK, (52, 52, 56), 0.05)
    over((mid == PACK) & ((np.floor(y * 80) % 3) == 0), (34, 34, 38))
    fill(mid == LAMP, (255, 168, 40))
    fill(mid == PHONES, (36, 35, 40), 0.05)
    over((mid == PHONES) & (np.abs(x) > 0.083), (196, 120, 40))
    fill(mid == TAPE, (190, 190, 184), 0.06)
    fill(mid == GLASSES, (38, 28, 24), 0.05)
    fill(mid == TEETH, (238, 230, 206))
    over((mid == TEETH) & ((aux * 12) % 1 < 0.13), (176, 160, 130))
    fill(mid == BRACES, (238, 230, 206))
    over((mid == BRACES) & ((aux * 12) % 1 < 0.13), (176, 160, 130))
    if (mid == BRACES).any():  # the wire, and a bracket on every tooth
        wire = np.abs(y - (np.median(y[mid == BRACES]) - 0.001))
        over((mid == BRACES) & (wire < 0.0011), (120, 128, 140))
        over((mid == BRACES) & (wire < 0.0024) & (np.abs((aux * 12) % 1 - 0.55) < 0.2), (150, 160, 176))
    fill(mid == TONGUE, (188, 84, 84), 0.03)
    fill(mid == MOUTH, (58, 16, 20))
    fill(mid == KNIT, tint * 0.46, 0.08)
    over((mid == KNIT) & ((np.floor(np.arctan2(x, z) * 9) % 2) == 0), tint * 0.36)
    fill(mid == POM, (226, 214, 190), 0.12)
    capc = np.array([70, 88, 130.0])
    fill(mid == CAP, capc if neck_y else tint * 0.72, 0.05)
    if neck_y:
        over((mid == CAP) & ((np.floor(np.arctan2(x, z) / math.tau * 6 + 0.5) - (np.arctan2(x, z) / math.tau * 6 + 0.5)) > -0.05), capc * 0.6)
    fill(mid == TIE, [(0, 0, 0), (196, 70, 60), (210, 170, 60), (190, 50, 46)][who], 0.05)
    if who == 2:
        over((mid == TIE) & ((np.floor((y + x) * 46) % 2) == 0), (70, 44, 92))
    if who == 3:  # the card: a photo, his name, a big red stripe
        c = mid == CARD
        fill(c, (240, 236, 224))
        cy = y[c].min() if c.any() else 0
        r = y - cy
        over(c & (r > 0.07), (200, 50, 44))
        over(c & (np.abs(x) < 0.015) & band(r, 0.03, 0.064), (120, 150, 170))
        over(c & (np.hypot(x, r - 0.048) < 0.0085), skin)
        over(c & (np.abs(x) < 0.024) & (band(r, 0.009, 0.013) | band(r, 0.018, 0.022)), (70, 66, 70))

    # -- skin
    for m in (SKIN, LID, EAR, NOSE, HAND):
        fill(mid == m, skin, 0.025, 0.02)
    hs = mid == HAND
    over(hs, [skin, skin, skin, skin][who] * 0.92, 0.6)
    e = p["eye"]
    s = mid == SKIN
    if neck_y:
        rosy = np.array([206, 84, 72]) if who in (0, 2) else skin * [0.98, 0.66, 0.6]
        for side in (-1, 1):
            d = np.hypot(x - side * e["x"] * 1.45, y - (e["y"] - e["r"] * 1.9))
            over(s & (z < 0), rosy, [0.45, 0.22, 0.34, 0.22][who] * np.exp(-(d / 0.024) ** 2))
            d = np.hypot((x - side * e["x"]) / 1.15, y - (e["y"] - e["r"] * 0.95))
            over(s & (z < 0), skin * [0.52, 0.6, 0.72], [0.62, 0.3, 0.12, 0.4][who] * np.exp(-(d / 0.014) ** 2))
        lips = s & (aux > 0.5) & (z < 0)
        over(lips, skin * [0.8, 0.52, 0.5], 0.75)
        over(mid == NOSE, rosy, [0.55, 0.12, 0.25, 0.12][who] * np.exp(-((y - (e["y"] - 0.036)) / 0.022) ** 2))
        hole = (mid == NOSE) & (np.abs(np.abs(x) - [0.011, 0.005, 0.006, 0.0075][who]) < [0.0062, 0.003, 0.0036, 0.0042][who])
        ny = y[mid == NOSE].min() if (mid == NOSE).any() else 0
        over(hole & (y < ny + 0.0075), skin * 0.3)
        over(mid == EAR, skin * [0.82, 0.55, 0.5], 0.7 * np.clip(aux, 0, 1))
        over((mid == LID), skin * [0.86, 0.72, 0.7], 0.55)
        over((mid == LID) & (aux > 0.75), skin * 0.24)
        t = (y - p["head_y"]) / p["head_h"]
        if who == 0:   # three days without shaving
            ph = np.abs(np.arctan2(x, -z))
            beard = s & (ph < 1.55) & (t < 0.4 + 0.012 * soft) & (aux < 0.5)
            over(beard, hair + 18, (0.34 + 0.3 * (rng.random(mid.shape) - 0.4)) * (1 - smooth(0.3, 0.42, t) * 0.7) * (1 - smooth(0.9, 1.5, ph)))
        if who == 2:
            over(s & (z < 0) & (np.abs(x) < 0.0022) & (t < 0.115), skin * 0.62)       # the cleft chin
            r = rng.random((size, size)) < 0.12
            over(s & r & (z < 0) & band(t, 0.42, 0.55), (186, 116, 80), 0.7)
            over(s & (t > 0.85), (255, 226, 204), 0.45)                                  # polished
    fill(mid == HAIR, hair, 0.12, 0.05)
    strand = (np.sin(np.arctan2(x, z) * 60 + y * 90 + soft * 0.8) > 0.55) | (np.sin((x + z) * 420 + y * 150 + soft) > 0.8)
    over(mid == HAIR, hair * 1.3 + 6, 0.45 * strand)
    fill(mid == BROW, hair * 0.75, 0.1)
    fill(mid == STACHE, hair * 0.86, 0.14)
    over((mid == STACHE) & (np.sin(x * 900) > 0.4), hair * 1.3)

    # -- years of use: darker in the folds, dust on the way down
    shade = 0.5 + 0.5 * np.clip(ao, 0, 1) ** 0.9
    glow = np.isin(mid, [LAMP, TEETH, BRACES])
    col *= np.where(glow, 0.85 + 0.15 * shade, shade)[..., None]
    if not neck_y:
        dirt = np.clip(0.18 + 0.12 * big, 0, 0.4) * np.isin(mid, [JACKET, JEANS, BOOT])
        col = col * (1 - dirt[..., None] * 0.55) + np.array([58, 48, 38]) * dirt[..., None] * 0.55
    a = np.clip(col, 0, 255) / 255
    return np.round(a * 47) / 47 * 255


def save_png(a, path):
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)[::-1]).save(path)


# --- UVs -----------------------------------------------------------------------------------

def unwrap(ob, chart, scale=None):
    """Seams where `chart` (one number per face) changes, then packed.
    `scale`: per face, islands to give more (or less) room."""
    me = ob.data
    edges = {}
    for i, q in enumerate(me.polygons):
        for k in q.edge_keys:
            edges.setdefault(k, []).append(chart[i])
    for e in me.edges:
        c = edges.get(tuple(sorted(e.vertices)), [0])
        e.use_seam = len(set(c)) > 1
    me.uv_layers.new(name="UVMap")
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    if scale is not None:
        uv = np.empty(len(me.loops) * 2)
        me.uv_layers.active.data.foreach_get("uv", uv)
        k = np.repeat(scale, [len(q.vertices) for q in me.polygons])
        uv = (uv.reshape(-1, 2) * k[:, None]).ravel()
        me.uv_layers.active.data.foreach_set("uv", uv)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=0.012, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


# --- putting one together ---------------------------------------------------------------------

def make_armature(p):
    arm = bpy.data.armatures.new("Rig")
    ob = bpy.data.objects.new("Rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    j = joints(p)
    for name in BONES:
        b = arm.edit_bones.new(name)
        b.head = Vector(to_blender(j[name]))
        b.tail = b.head + Vector((0, 0, 0.05))
        b.roll = 0.0
        if name in PARENT:
            b.parent = arm.edit_bones[PARENT[name]]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def split_body(ob, weights, rig):
    """Three meshes sharing a skeleton: Body, Arms and Shins (your own body
    shows you only the shins; see PlayerAvatar.set_self_view)."""
    me = ob.data
    me.calc_loop_triangles()
    normals = np.array([v.normal[:] for v in me.vertices])
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    co = np.array([v.co[:] for v in me.vertices])
    ix = BONES.index
    arms = weights[:, [ix(n) for n in ("ArmL", "ForeL", "HandL", "ArmR", "ForeR", "HandR")]].sum(1)
    shin = weights[:, [ix("ShinL"), ix("ShinR")]].sum(1)
    part = {"Body": [], "Arms": [], "Shins": []}
    for q in me.polygons:
        vs = list(q.vertices)
        k = "Arms" if arms[vs].mean() > 0.5 else "Shins" if shin[vs].mean() > 0.5 else "Body"
        part[k].append((vs, [uv[l] for l in q.loop_indices]))
    out = []
    for name, faces in part.items():
        used = sorted({v for vs, _ in faces for v in vs})
        remap = {v: i for i, v in enumerate(used)}
        m = bpy.data.meshes.new(name)
        polys = [[remap[v] for v in vs] for vs, _ in faces]
        uvs = [u for _, us in faces for u in us]
        extra, extra_from = [], []  # vertices added, and the one each moves with
        if name == "Shins":  # close the cut: it can be looked into from above
            count = {}
            for q in polys:
                for a, b in zip(q, q[1:] + q[:1]):
                    count[(a, b)] = count.get((a, b), 0) + 1
            nxt = {b: a for a, b in count if (b, a) not in count}
            loops = []
            while nxt:
                k, loop = next(iter(nxt)), []
                while k in nxt:
                    loop.append(k)
                    k = nxt.pop(k)
                if len(loop) > 2:
                    loops.append(loop)
            # Lids of their own (a shallow dome), in a patch of plain denim.
            area = lambda q: abs(np.linalg.det([q[1][1] - q[1][0], q[1][2] - q[1][0]]))
            denim = np.mean(max((q for q in faces if len(q[0]) == 3 and co[q[0]][:, 2].min() > 0.25), key=area)[1], 0)
            for loop in loops:
                rim = co[[used[k] for k in loop]]
                mid = rim.mean(0)
                first = len(used) + len(extra)
                dome = np.concatenate([rim, rim * 0.5 + mid * 0.5 + [0, 0, 0.012], [mid + [0, 0, 0.016]]])
                extra += dome.tolist()
                extra_from += loop + loop + [loop[0]]
                n = len(loop)
                for k in range(n):
                    l = (k + 1) % n
                    for q in ((k, l, n + l, n + k), (n + k, n + l, 2 * n)):
                        polys.append([first + a for a in q])
                        uvs += [denim + (dome[a] - mid)[:2] * 0.05 for a in q]
        m.from_pydata(co[used].tolist() + extra, [], polys)
        m.polygons.foreach_set("use_smooth", [True] * len(polys))
        layer = m.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.array(uvs).ravel())
        m.update()
        m.normals_split_custom_set_from_vertices(normals[used].tolist() + [(0, 0, 1)] * len(extra))
        o = bpy.data.objects.new(name, m)
        bpy.context.scene.collection.objects.link(o)
        for b, bone in enumerate(BONES):
            g = None
            for i, v in enumerate(used + [used[k] for k in extra_from]):
                if weights[v, b] > 0.004:
                    g = g or o.vertex_groups.new(name=bone)
                    g.add([i], float(weights[v, b]), "REPLACE")
        o.parent = rig
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = rig
        out.append(o)
    bpy.data.objects.remove(ob)
    return out


def make_person(who, preview):
    p = PEOPLE[who]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_cycles()
    rig = make_armature(p)

    # The body.
    v, f, mats, aux, w = build_body(who, p)
    ob = make_object("BodyAll", v, f)
    set_attributes(ob, mats, aux)
    recalc_normals(ob)
    ix = BONES.index
    limb = np.stack([w[:, ix("ArmL")] + w[:, ix("ForeL")], w[:, ix("ArmR")] + w[:, ix("ForeR")], w[:, ix("HandL")] + w[:, ix("HandR")],
                     w[:, ix("LegL")] + w[:, ix("ShinL")], w[:, ix("LegR")] + w[:, ix("ShinR")]], 1)
    chart = []
    for q in ob.data.polygons:
        k = limb[list(q.vertices)].mean(0)
        i = int(np.argmax(k)) + 1 if k.max() > 0.5 else 0
        ny = q.normal[1]
        chart.append(i * 200 + (100 if ny > 0 else 0) + int(mats[q.index]))
    unwrap(ob, chart)
    save_png(paint(who, p, ob, 0.0, BODY_SIZE), TEX / f"crew_{who}_body.png")
    save_png(bake(ob, "NORMAL", BODY_SIZE) * 255, TEX / f"crew_{who}_body_n.png")
    exported = split_body(ob, w, rig)

    # The head: one mesh, every expression a shape key.
    head = Head(who, p)
    shapes = {e: head.build(e) for e in EXPRESSIONS}
    rest = shapes["rest"]
    loose = head.loose()
    verts, faces, hm, ha = rest.verts(), list(rest.f), list(rest.m), np.concatenate(rest.aux)
    n_head, n_faces = len(verts), len(faces)
    if loose:
        # Painted together with the head; its own mesh afterwards.
        j, parent, piece = loose
        shift = j if parent == "Head" else j - [0, p["neck"][0], 0]
        verts = np.concatenate([verts, piece.verts() + shift])
        faces += [tuple(i + n_head for i in q) for q in piece.f]
        hm += piece.m
        ha = np.concatenate([ha, np.concatenate(piece.aux)])
    hob = make_object("HeadAll", verts, faces)
    set_attributes(hob, hm, ha)
    grid_faces_n = (head.grid[0] - 1) * (head.grid[1] - 1)
    chart, scale = [], []
    for q in hob.data.polygons:
        m = hm[q.index]
        if q.index < grid_faces_n:
            c = verts[list(faces[q.index])].mean(0)
            chart.append(0 if m == SKIN and c[2] < 0.012 else 1 if m == SKIN else 2)
            scale.append(1.5 if chart[-1] == 0 else 0.5)
        else:
            chart.append(m * 10 + (1 if q.normal[1] > 0 else 0))
            scale.append(1.0 if m in (NOSE, EAR, LID, CARD, TEETH, BRACES, GLASSES, BROW, STACHE) or (who == 2 and m == HAIR) else 0.62)
    unwrap(hob, chart, np.array(scale))
    save_png(paint(who, p, hob, p["neck"][0], HEAD_SIZE), TEX / f"crew_{who}_head.png")
    uv = np.empty(len(hob.data.loops) * 2)
    hob.data.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    split = sum(len(q) for q in faces[:n_faces])
    bpy.data.objects.remove(hob)
    h = make_object("Face", verts[:n_head] * HEAD_SCALE, faces[:n_faces])
    h.data.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[:split].ravel())
    h.shape_key_add(name="Basis")
    for e in EXPRESSIONS[1:]:
        key = h.shape_key_add(name=e)
        key.data.foreach_set("co", to_blender(shapes[e].verts() * HEAD_SCALE).ravel())
    h.location = Vector(to_blender(joints(p)["Head"]))
    exported.append(h)
    if loose:
        k = HEAD_SCALE if parent == "Head" else 1.0
        o = make_object("Loose", piece.verts() * k, piece.f)
        o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[split:].ravel())
        o.location = Vector(to_blender(shift * k + [0, p["neck"][0], 0]))
        exported.append(o)
    # Where the CANAL 9 patch goes: flat on the battery pack.
    t = np.array(p["torso"])
    mark = bpy.data.objects.new("Patch", None)
    mark.location = Vector(to_blender([0, p["chest"] + 0.105, np.interp(p["chest"] + 0.13, t[:, 0], t[:, 3]) + 0.065]))
    bpy.context.scene.collection.objects.link(mark)
    rest_eye, scared_eye, ef, bands = build_eye(p["eye"]["r"] * HEAD_SCALE)
    for s, name in ((-1, "EyeL"), (1, "EyeR")):
        o = make_object(name, rest_eye, ef)
        u = np.array([((b + 0.5) / 4, 1 - (who + 0.5) / 4) for b, q in zip(bands, ef) for _ in q])
        o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", u.ravel())
        o.shape_key_add(name="Basis")
        o.shape_key_add(name="fear").data.foreach_set("co", to_blender(scared_eye).ravel())
        o.location = Vector(to_blender(head.eye_center(s) * HEAD_SCALE + [0, p["neck"][0], 0]))
        exported.append(o)

    activate(rig, mark, *exported)
    path = MODELS / f"crew_{who}.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE", export_animations=False,
                              export_morph=True, export_morph_normal=True, export_skins=True, export_def_bones=False, export_apply=False)
    tris = {o.name: sum(len(q.vertices) - 2 for q in o.data.polygons) for o in exported}
    print(f"crew_{who}.glb {path.stat().st_size // 1024} KB, {sum(tris.values())} triangles {tris}")
    if preview:
        render_preview(who, p, exported, Path(preview))


def patch_texture():
    """The CANAL 9 patch every one of them wears on the back."""
    s = 4
    img = Image.new("RGB", (64 * s, 32 * s), (26, 30, 52))
    d = ImageDraw.Draw(img)
    d.rectangle([2 * s, 2 * s, 62 * s - 1, 30 * s - 1], outline=(220, 200, 120), width=s)
    font = ImageFont.truetype(str(FONT), 15 * s)
    d.text((32 * s, 16 * s), "CANAL 9", font=font, fill=(240, 205, 90), anchor="mm")
    img.resize((64, 32), Image.LANCZOS).save(TEX / "crew_patch.png")


def eyes_texture():
    a = np.zeros((4, 4, 3), np.uint8)
    for r, p in enumerate(PEOPLE):
        iris = np.array(p["iris"])
        a[r] = [(10, 8, 9), iris, iris * 0.45, (236, 231, 219)]
    Image.fromarray(a).save(TEX / "crew_eyes.png")


def render_preview(who, p, obs, out):
    """Contact sheet: the front, the side, and the face in every expression."""
    out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene

    def material(name, tex, nrm=None):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Roughness"].default_value = 0.85
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(tex))
        t.interpolation = "Closest"
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
        if nrm:
            i = nt.nodes.new("ShaderNodeTexImage")
            i.image = bpy.data.images.load(str(nrm))
            i.image.colorspace_settings.name = "Non-Color"
            i.interpolation = "Closest"
            k = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(i.outputs[0], k.inputs["Color"])
            nt.links.new(k.outputs[0], b.inputs["Normal"])
        return m

    body = material("b", TEX / f"crew_{who}_body.png", TEX / f"crew_{who}_body_n.png")
    head = material("h", TEX / f"crew_{who}_head.png")
    eye = material("e", TEX / "crew_eyes.png")
    for o in obs:
        o.data.materials.clear()
        o.data.materials.append({"Body": body, "Arms": body, "Shins": body, "EyeL": eye, "EyeR": eye}.get(o.name, head))
    for loc, power, size in (((1.6, 2.2, 2.4), 70, 0.8), ((-2.0, 1.2, 1.4), 22, 1.5), ((-0.5, -2.0, 2.2), 45, 0.8)):
        l = bpy.data.lights.new("l", "AREA")
        l.energy, l.size = power, size
        lo = bpy.data.objects.new("l", l)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 1.1)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.cycles.samples = 12
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    eye_y = p["neck"][0] + p["eye"]["y"] * HEAD_SCALE
    shots = [("front", (0, 4.2, 0.95), (0, 0, 0.86), 80, None), ("side", (-3.6, 2.2, 1.05), (0, 0, 0.86), 80, None), ("back", (1.8, -3.8, 1.2), (0, 0, 0.86), 80, None)]
    shots += [(e, (-0.12 if e != "rest" else -0.4, 0.95, eye_y + 0.01), (0, 0, eye_y - 0.015), 78, e) for e in EXPRESSIONS]
    tiles = []
    for name, loc, look, lens, e in shots:
        cam.location = loc
        cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        for o in obs:
            if o.data.shape_keys:
                for k in o.data.shape_keys.key_blocks[1:]:
                    k.value = 1.0 if k.name == e else 0.0
        w, h = (300, 480) if e is None else (300, 300)
        scene.render.resolution_x, scene.render.resolution_y = w, h
        with tempfile.TemporaryDirectory() as td:
            scene.render.filepath = f"{td}/s.png"
            bpy.ops.render.render(write_still=True)
            tiles.append(Image.open(f"{td}/s.png").convert("RGB").copy())
    sheet = Image.new("RGB", (1500, 780))
    for i, t in enumerate(tiles):
        sheet.paste(t, (i * 300, 0) if i < 3 else ((i - 3) * 300, 480))
    sheet.save(out / f"crew_{who}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="0,1,2,3")
    ap.add_argument("--preview", default="")
    args = ap.parse_args()
    MODELS.mkdir(parents=True, exist_ok=True)
    eyes_texture()
    patch_texture()
    for who in map(int, args.only.split(",")):
        make_person(who, args.preview)


if __name__ == "__main__":
    main()
