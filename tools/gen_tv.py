"""Generates what the living-room TV shows: ¡Te estoy viendo!, a 1989
local-TV children's programme recorded on a worn VHS tape.

Not a clean cartoon: a man in a cheap mascot costume (Vecinito: matted
mustard fur, loose plastic eyes, a stitched smile, felt bow tie, white
gloves; tools/vecinito3d.py) on a studio set that is this same living room
(the house's own wallpaper and sofa). He plays peekaboo and hide-and-seek
with the children watching: "close your eyes and count with me", "ready or
not, here I come", "where are you?". Everything is a little too long, too
close, too still. Then the wrong frames: the costume staring straight at
you, the set gone dark, an extreme close-up of the stitched mouth where a
human eye looks out from inside, the empty set with the gloves left on the
sofa, and a broadcast intrusion (the costume head swaying in front of a
turning corrugated metal sheet, after the 1987 Max Headroom hijacking).
References: Local 58 (ordinary-to-wrong escalation, authority), Candle Cove
(a kids' show that should not exist), Gemini Home Entertainment / Mandela
Catalogue (too-still figures, faces that are almost right).

The set and the costume are modelled and lit in Blender (Cycles, every hair
of the fur) at 640x480, then "recorded": blur, chroma bleed and lag, lifted
blacks, generation noise, head-switching noise at the bottom; it ends
320x240.

Output (frame order: game/scripts/world/tv_show.gd):
  game/assets/textures/tv_show.png   one row of 320x240 frames
  game/assets/textures/tv_seal.png   the emergency seal, normal and corrupted (2 x 96x96)

    pip install bpy pillow scipy scikit-image
    python tools/gen_tv.py [--preview <png>] [--only <frame> ...] [--samples 64]

With --only, just those frames are drawn again into the sheet.
"""
import argparse
import math
import tempfile
from pathlib import Path

import bpy  # (first: it brings mathutils)
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, shift as nd_shift
from scipy.spatial import cKDTree

import sculpt3d as s3
import vecinito3d as v3
from sculpt3d import Clay
from vecinito3d import Figure, rot

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "game" / "assets" / "textures"
OUT = TEX / "tv_show.png"
SEAL_OUT = TEX / "tv_seal.png"
W0, H0 = 640, 480       # rendered size
W, H = 320, 240         # frame size
SS = 2                  # supersampling of the crayon
SAMPLES = 64

FONT_TV = str(ROOT / "game" / "assets" / "fonts" / "VT323-Regular.ttf")

# Frame order (keep in step with tv_show.gd).
FRAMES = (["cover_a", "cover_b", "part", "open_a", "open_b", "lean", "static_a", "static_b"]
          + ["count_%d" % n for n in range(1, 11)]
          + ["ready", "seek_a", "seek_b", "stare", "stare_dark", "close", "empty",
             "intrude_a", "intrude_b", "intrude_c", "intrude_d", "bars"])


# --- materials ------------------------------------------------------------------------

def linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def material(name, color, rough=0.8, dirt=0.0, dirt_color=(0.10, 0.07, 0.04), image=None, scale=1.0, hair=False, emit=0.0, bump=0.0, coat=0.0, metal=0.0):
    """`dirt`: how much of it is stained; `image`: one of the game's textures,
    `scale` metres wide; `color` then tints it."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Metallic"].default_value = metal
    rgb = nt.nodes.new("ShaderNodeRGB")
    rgb.outputs[0].default_value = (*linear(color), 1)
    out = rgb.outputs[0]

    def mix(kind, k, a, c):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", kind
        n.inputs[0].default_value = k if isinstance(k, float) else 1.0
        if not isinstance(k, float):
            nt.links.new(k, n.inputs[0])
        for i, v in ((6, a), (7, c)):
            if isinstance(v, tuple):
                n.inputs[i].default_value = (*v, 1)
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[2]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    if image:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(TEX / image), check_existing=True)
        t.image.alpha_mode = "CHANNEL_PACKED"  # (roughness, in the building's)
        t.projection, t.projection_blend = "BOX", 0.1
        g = nt.nodes.new("ShaderNodeMapping")
        w, h = t.image.size
        g.inputs["Scale"].default_value = (1 / scale, 1 / scale, w / h / scale)
        nt.links.new(geo.outputs["Position"], g.inputs[0])
        nt.links.new(g.outputs[0], t.inputs[0])
        out = mix("MULTIPLY", 1.0, t.outputs[0], out)
    if dirt > 0:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 5.0
        n.inputs["Detail"].default_value = 5.0
        r = nt.nodes.new("ShaderNodeMapRange")
        r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[4].default_value = 0.44, 0.66, dirt
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
        nt.links.new(n.outputs[0], r.inputs[0])
        out = mix("MIX", r.outputs[0], out, tuple(linear(dirt_color)))
    if hair:
        i = nt.nodes.new("ShaderNodeHairInfo")
        r = nt.nodes.new("ShaderNodeMapRange")
        r.inputs[3].default_value, r.inputs[4].default_value = 0.55, 1.25
        nt.links.new(i.outputs["Random"], r.inputs[0])
        out = mix("MULTIPLY", 1.0, out, r.outputs[0])
    if bump:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 260.0
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
        k = nt.nodes.new("ShaderNodeBump")
        k.inputs["Distance"].default_value = 0.002
        k.inputs["Strength"].default_value = bump
        nt.links.new(n.outputs[0], k.inputs["Height"])
        nt.links.new(k.outputs[0], b.inputs["Normal"])
    nt.links.new(out, b.inputs["Base Color"])
    if emit:
        nt.links.new(out, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emit
    return m


def costume_materials():
    fur = (0.86, 0.66, 0.30)
    return {
        "hair": material("hair", fur, 0.62, 0.75, (0.36, 0.26, 0.13), hair=True),
        v3.FUR: material("fur", (0.42, 0.29, 0.12), 0.95, 0.6, (0.16, 0.10, 0.05)),
        v3.FELT: material("felt", (0.80, 0.71, 0.53), 0.95, 0.65, (0.44, 0.34, 0.20), bump=0.7),
        v3.EAR: material("ear", (0.60, 0.38, 0.32), 0.95, 0.5, (0.28, 0.18, 0.13), bump=0.7),
        v3.GLOVE: material("glove", (0.88, 0.86, 0.79), 0.9, 0.55, (0.52, 0.45, 0.33), bump=0.5),
        v3.BOW: material("bow", (0.60, 0.07, 0.08), 0.9, 0.5, (0.22, 0.03, 0.03), bump=0.8),
        v3.INSIDE: material("inside", (0.012, 0.008, 0.008), 1.0),
        v3.EYE: material("eye", (0.86, 0.80, 0.62), 0.16, 0.8, (0.55, 0.42, 0.20), coat=1.0),
        v3.PUPIL: material("pupil", (0.02, 0.02, 0.02), 0.1, coat=1.0),
        v3.NOSE: material("nose", (0.04, 0.03, 0.03), 0.14, coat=1.0),
        v3.THREAD: material("thread", (0.07, 0.04, 0.035), 0.9),
        v3.SOLE: material("sole", (0.14, 0.10, 0.07), 0.9),
        v3.TOOTH: material("tooth", (0.80, 0.72, 0.50), 0.25, 0.7, (0.40, 0.26, 0.12), coat=0.4),
        v3.SKIN: material("skin", (0.66, 0.43, 0.36), 0.5, 0.5, (0.45, 0.18, 0.16)),
    }


# --- the costume, hair by hair ------------------------------------------------------------

VOXEL = {v3.FUR: 0.0075, v3.FELT: 0.005, v3.INSIDE: 0.007, v3.THREAD: 0.0018, v3.TOOTH: 0.0016, v3.PUPIL: 0.003, v3.EYE: 0.0035}
HAIRS = 90000  # a square metre


def folds(v, n, seed=2):
    """The suit is loose: soft creases, deeper where it bunches."""
    q = s3.Noise3(seed, 0.9)(v, (1.0, 2.2, 1.0))
    return -0.008 * np.exp(-(q / 0.35) ** 2)


def put_costume(pieces, mats, camera, seed=0):
    rng = np.random.default_rng(seed)
    cover = [c for _k, (t, c) in pieces.items() if t in (v3.FELT, v3.BOW, v3.GLOVE, v3.EAR, v3.INSIDE, v3.EYE, v3.NOSE)]
    for name, (tag, clay) in pieces.items():
        v, f, n = clay.mesh(VOXEL.get(tag, 0.004) * (0.7 if name == "muzzle" else 1))
        if tag == v3.FUR:
            v = v + n * folds(v, n)[:, None]
        ob = s3.make_object(name, v, f)
        ob.data.materials.append(mats[tag])
        if tag == v3.FUR:
            fur(v, f, n, cover, mats["hair"], camera, rng, head=name == "head")


def fur(v, f, n, cover, mat, camera, rng, head):
    t = v[f]
    area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    k = int(area.sum() * HAIRS)
    pick = rng.choice(len(f), k, p=area / area.sum())
    a, b = rng.random((2, k))
    flip = a + b > 1
    a, b = np.where(flip, 1 - a, a), np.where(flip, 1 - b, b)
    w = np.stack([1 - a - b, a, b], 1)
    p = np.einsum("ij,ijk->ik", w, t[pick])
    nn = np.einsum("ij,ijk->ik", w, n[f[pick]])
    nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    seen = np.einsum("ij,ij->i", nn, camera - p) > -0.35
    for c in cover:
        seen &= c.at(p) > 0.003
    p, nn = p[seen], nn[seen]
    # Combed down (back from the face on the head), and long since matted.
    flow = np.array([0, -1.0, 0]) if not head else np.stack([p[:, 0] * 1.4, -0.35 + 0 * p[:, 0], 0.5 + 0 * p[:, 0]], 1)
    swirl = np.stack([s3.Noise3(q, 0.7)(p) for q in (31, 32, 33)], 1)
    d = flow + 0.65 * swirl
    d = d - nn * np.einsum("ij,ij->i", np.broadcast_to(d, nn.shape), nn)[:, None]
    d = nn * 0.62 + d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6) * 0.8 + rng.normal(0, 0.16, p.shape)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    worn = np.clip(0.95 + 0.30 * s3.Noise3(40, 0.8)(p), 0.35, 1.4)
    ln = 0.021 * worn * rng.uniform(0.7, 1.15, len(p))
    tip = p + d * ln[:, None] + [0, -0.003, 0]
    # Tufts: each hair leans to the nearest of a few.
    lead = rng.choice(len(p), max(1, len(p) // 42), replace=False)
    dist, i = cKDTree(p[lead]).query(p)
    stick = (0.72 * np.exp(-(dist / 0.014) ** 2))[:, None]
    tip = tip * (1 - stick) + tip[lead[i]] * stick
    mid = p + d * ln[:, None] * 0.5 + nn * 0.002
    mid = mid * (1 - 0.35 * stick) + (p[lead[i]] + tip[lead[i]]) / 2 * 0.35 * stick
    pts = np.stack([p - nn * 0.002, mid, tip], 1).reshape(-1, 3)
    cu = bpy.data.hair_curves.new("fur")
    cu.add_curves([3] * len(p))
    cu.attributes["position"].data.foreach_set("vector", s3.to_blender(pts).astype(np.float32).ravel())
    r = cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT")
    r.data.foreach_set("value", np.tile([0.00085, 0.0007, 0.00025], len(p)).astype(np.float32))
    cu.materials.append(mat)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("fur", cu))


def human_eye(at, r, mats):
    """A real one, wet, looking out through the mouth, and the skin round it."""
    a, b = np.meshgrid(np.linspace(0, math.pi, 49), np.linspace(0, math.tau, 65)[:-1], indexing="ij")
    v = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), -np.cos(a)], -1).reshape(-1, 3)
    faces = [(i * 64 + j, i * 64 + (j + 1) % 64, (i + 1) * 64 + (j + 1) % 64, (i + 1) * 64 + j) for i in range(48) for j in range(64)]
    ob = s3.make_object("eyeball", v * r + at, faces)
    ang, turn = a.ravel(), b.ravel()
    col = np.tile([0.80, 0.72, 0.62], (len(v), 1))
    vein = np.clip(np.sin(turn * 9 + 3 * np.sin(ang * 5)) * 3 - 2.3, 0, 1) * np.clip((ang - 0.6) * 2, 0, 1)
    col += vein[:, None] * (np.array([0.60, 0.10, 0.08]) - col) * 0.8
    iris = ang < 0.46
    col[iris] = (np.array([0.34, 0.24, 0.13]) * (0.75 + 0.35 * np.sin(turn * 23) ** 2)[:, None])[iris]
    col[(ang > 0.40) & iris] *= 0.4
    col[ang < 0.17] = 0.004
    ca = ob.data.color_attributes.new("col", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", np.concatenate([linear(np.clip(col, 0, 1)), np.ones((len(v), 1))], 1).astype(np.float32).ravel())
    m = material("eyeball", (1, 1, 1), 0.06, coat=1.0)
    nt = m.node_tree
    c = nt.nodes.new("ShaderNodeVertexColor")
    c.layer_name = "col"
    nt.links.new(c.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    ob.data.materials.append(m)
    lids = Clay().ball(at + [0, 0, 0.004], (r * 2.3, r * 1.45, r * 1.02), 0.01)
    lids.ball(at + [0, 0, -r], (r * 1.12, r * 0.60, r * 1.2), r * 0.25, cut=True)
    v, f, n = lids.mesh(r * 0.06)
    v = v + n * (r * 0.03 * s3.Noise3(3, 0.2)(v))[:, None]
    s3.make_object("lids", v, f).data.materials.append(mats[v3.SKIN])


# --- the set -----------------------------------------------------------------------------

BIG = 1 / 0.88      # the costume is sculpted man-sized; the game shrinks it: the room grows
SOFA_Z = 0.78       # the front of its seat
WALL_Z = 2.05
SEAT, BACK = 0.43 * BIG, 0.88 * BIG


def box(a, b, mat, bevel=0.008):
    a, b = np.minimum(a, b), np.maximum(a, b)
    v = np.array([[(a, b)[i][0], (a, b)[j][1], (a, b)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)], float)
    ob = s3.make_object("box", v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    ob.data.polygons.foreach_set("use_smooth", np.zeros(6, bool))
    if bevel:
        m = ob.modifiers.new("b", "BEVEL")
        m.width, m.segments = bevel, 2
    ob.data.materials.append(mat)
    return ob


def sofa(mat):
    c = Clay()
    hw = 1.02 * BIG

    def cushion(a, b, r, k=0.02):
        a, b = np.asarray(a, float), np.asarray(b, float)
        mid, half = (a + b) / 2, (b - a) / 2

        def fn(p):
            q = np.abs(p - mid) - (half - r)
            return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r - 0.012 * np.prod(np.cos(np.clip((p - mid) / half, -1, 1) * 1.5), -1)
        c._add(fn, a - 0.02, b + 0.02, k, False)
    cushion((-hw, 0.06, SOFA_Z + 0.03), (hw, SEAT - 0.13, SOFA_Z + 0.86), 0.03)
    cushion((-hw, 0.10, SOFA_Z + 0.62), (hw, BACK - 0.04, SOFA_Z + 0.90), 0.09)
    n = 3
    for i in range(n):
        x0, x1 = (-hw + 0.20) + i * (2 * hw - 0.40) / n, (-hw + 0.20) + (i + 1) * (2 * hw - 0.40) / n
        cushion((x0 + 0.004, SEAT - 0.16, SOFA_Z), (x1 - 0.004, SEAT, SOFA_Z + 0.66), 0.06, 0.004)
        cushion((x0 + 0.004, SEAT - 0.02, SOFA_Z + 0.46), (x1 - 0.004, BACK, SOFA_Z + 0.74), 0.09, 0.004)
    for s in (-1, 1):
        cushion((s * hw - 0.13, 0.06, SOFA_Z - 0.02), (s * hw + 0.13, SEAT + 0.20, SOFA_Z + 0.88), 0.11, 0.004)
    v, f, _n = c.mesh(0.011)
    s3.make_object("sofa", v, f).data.materials.append(mat)


def light(kind, at, power, color=(1, 1, 1), size=0.5, to=None, spot=60):
    d = bpy.data.lights.new(kind, kind)
    d.energy, d.color = power, color
    if kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    if kind == "SPOT":
        d.spot_size, d.spot_blend = math.radians(spot), 0.8
    ob = bpy.data.objects.new(kind, d)
    ob.location = s3.to_blender(np.asarray(at, float))
    if to is not None:
        ob.rotation_euler = Vector(s3.to_blender(np.asarray(to, float) - at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def living_room(lit=1.0, lamp=True):
    """This living room as a studio set: the wallpaper, wainscot, floor, the
    sofa behind the host, a floor lamp, a framed photo of a family."""
    wood = material("wood", (0.95, 0.85, 0.75), 0.45, image="wood_dark.png", scale=0.9)
    dark = material("dark", (0.10, 0.07, 0.05), 0.5)
    box((-4, 1.02, WALL_Z), (4, 4, WALL_Z + 0.1), material("wall", (1, 1, 1), 0.9, 0.45, (0.13, 0.12, 0.07), image="wallpaper.png", scale=4.0 * BIG), 0)
    box((-4, 0, WALL_Z - 0.03), (4, 1.0, WALL_Z + 0.1), wood)
    for i in range(-9, 10):
        box((i * 0.42 - 0.012, 0, WALL_Z - 0.045), (i * 0.42 + 0.012, 1.0, WALL_Z), wood, 0.004)
    box((-4, 1.0, WALL_Z - 0.06), (4, 1.05, WALL_Z + 0.1), wood)
    box((-4, -0.1, -4), (4, 0, WALL_Z), material("floor", (0.9, 0.85, 0.8), 0.4, image="floor_wood.png", scale=4.0), 0)
    sofa(material("sofa", (1.35, 1.25, 1.2), 0.95, 0.35, (0.16, 0.08, 0.05), image="sofa.png", scale=1.1, bump=0.6))
    # The lamp (left of the picture), the photo (right).
    x, z = 1.42, 1.62
    s3.make_object("post", *Clay().chain([(x, 0.02, z), (x, 1.95, z)], 0.014).mesh(0.008)[:2]).data.materials.append(dark)
    s3.make_object("foot", *Clay().ball((x, 0.0, z), (0.16, 0.03, 0.16)).mesh(0.01)[:2]).data.materials.append(dark)
    a = np.linspace(0, math.tau, 41)[:-1]
    ring = lambda r, y: np.stack([x + r * np.sin(a), np.full(40, y), z + r * np.cos(a)], 1)
    shade = s3.make_object("shade", np.concatenate([ring(0.24, 1.86), ring(0.14, 2.17)]), [(i, (i + 1) % 40, 40 + (i + 1) % 40, 40 + i) for i in range(40)])
    shade.data.materials.append(material("shade", (0.98, 0.78, 0.46), 0.9, 0.3, (0.7, 0.45, 0.2), emit=1.5 * lit if lamp else 0.0))
    if lamp:
        light("POINT", (x, 1.98, z - 0.3), 10 * lit, (1.0, 0.70, 0.40), 0.12)
    px, py = -1.22, 2.02
    box((px - 0.21, py - 0.26, WALL_Z - 0.035), (px + 0.21, py + 0.26, WALL_Z), dark, 0.01)
    box((px - 0.17, py - 0.22, WALL_Z - 0.038), (px + 0.17, py + 0.22, WALL_Z), material("photo", (0.62, 0.57, 0.47), 0.3), 0)
    who = material("who", (0.24, 0.20, 0.17), 0.3)
    for k, h in ((-0.09, 0.02), (0.0, 0.05), (0.085, -0.05)):  # their faces too small to make out
        for c, r in (((px + k, py + h, WALL_Z - 0.038), (0.030, 0.036, 0.004)), ((px + k, py + h - 0.12, WALL_Z - 0.038), (0.042, 0.09, 0.004))):
            s3.make_object("who", *Clay().ball(c, r).mesh(0.004)[:2]).data.materials.append(who)


def studio_lights(k=1.0):
    light("AREA", (1.7, 3.3, -2.6), 150 * k, (1.0, 0.90, 0.76), 0.8, (0, 1.6, 0))
    light("AREA", (-2.4, 2.2, -2.6), 26 * k, (0.85, 0.92, 1.0), 1.6, (0, 1.4, 0))
    light("SPOT", (-1.6, 3.4, 1.5), 90 * k, (1.0, 0.86, 0.66), 0.25, (0, 1.7, 0))  # from behind: the fur lights up


CAMERA = np.array([0.0, 1.72, -3.4])


def shoot(at=CAMERA, to=(0, 1.72, 0), height=1.62, roll=0.0, blur=0.0):
    """The camera: `height`: metres of picture at the distance of `to`."""
    s = bpy.context.scene
    d = bpy.data.cameras.new("cam")
    at, to = np.asarray(at, float), np.asarray(to, float)
    far = np.linalg.norm(to - at)
    d.sensor_fit = "VERTICAL"
    d.angle = 2 * math.atan(height / 2 / far)
    d.clip_start = 0.01
    if blur:
        d.dof.use_dof, d.dof.focus_distance, d.dof.aperture_fstop = True, far - 0.25, blur
    ob = bpy.data.objects.new("cam", d)
    ob.location = s3.to_blender(at)
    q = Vector(s3.to_blender(to - at)).to_track_quat("-Z", "Y")
    ob.rotation_euler = q.to_euler()
    ob.rotation_euler.rotate_axis("Z", math.radians(roll))
    s.collection.objects.link(ob)
    s.camera = ob
    s.render.resolution_x, s.render.resolution_y = W0, H0
    s.cycles.samples = SAMPLES
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 5
    s.view_settings.view_transform = "Standard"
    s.render.image_settings.file_format = "PNG"
    with tempfile.TemporaryDirectory() as tmp:
        s.render.filepath = tmp + "/f.png"
        bpy.ops.render.render(write_still=True)
        return np.asarray(Image.open(s.render.filepath).convert("RGB"), np.float32) / 255.0


def new_scene(ambient=0.04, color=(1.0, 0.92, 0.82)):
    s3.start()
    w = bpy.context.scene.world
    w.use_nodes = True
    b = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
    b.inputs[0].default_value = (*color, 1)
    b.inputs[1].default_value = ambient


# --- what he does --------------------------------------------------------------------------

def over_eyes(f, apart=0.0):
    out = {}
    for s, n in v3.SIDES:
        e = f.head(v3.EYE_AT * [s, 1, 1])
        out[n] = dict(at=e + [(0.050 + apart) * s, -0.150 - 0.35 * apart, -0.110], fingers=(-0.16 * s, 1, 0.06), palm=(0.05 * s, -0.05, 1), curl=0.10,
                      spread=0.7, pole=(0.9 * s, -0.8, -0.15))
    f.hands = out
    return f


def hands_up(f, sway=0.0):
    f.hands = {n: dict(at=(0.60 * s + sway, 1.93 + 0.03 * s, -0.16), fingers=(0.26 * s, 1, -0.06), palm=(-0.1 * s, 0, -1), curl=0.10, spread=1.35, pole=(1.0 * s, -0.8, 0.3))
               for s, n in v3.SIDES}
    return f


def hands_down(f):
    f.hands = {n: dict(at=(0.44 * s, 0.70, -0.05), fingers=(0.02 * s, -1, -0.08), palm=(-s, 0, 0.35), curl=0.22, spread=0.5, pole=(0.7 * s, 0, 0.5)) for s, n in v3.SIDES}
    return f


CRAYON = [(0.85, 0.15, 0.12), (0.12, 0.35, 0.8), (0.1, 0.6, 0.2), (0.95, 0.6, 0.05), (0.55, 0.2, 0.65)]
# A child's letters: width, and the strokes, each a line through its points
# (0 the top, 1 the bottom).
LETTERS = {
    "1": (0.42, ["0.05,0.24 0.26,0.02 0.25,0.5 0.27,1"]),
    "2": (0.62, ["0.04,0.24 0.16,0.05 0.38,0.01 0.55,0.16 0.52,0.38 0.3,0.66 0.03,0.97 0.3,0.94 0.62,0.98"]),
    "3": (0.6, ["0.05,0.1 0.3,0.0 0.52,0.13 0.48,0.34 0.24,0.46 0.5,0.54 0.58,0.76 0.4,0.97 0.16,1.0 0.02,0.86"]),
    "4": (0.64, ["0.36,0.0 0.2,0.32 0.02,0.63 0.34,0.62 0.64,0.6", "0.46,0.3 0.45,0.66 0.47,1.0"]),
    "5": (0.6, ["0.55,0.02 0.12,0.03 0.09,0.42 0.34,0.37 0.55,0.53 0.56,0.78 0.36,0.98 0.03,0.92"]),
    "6": (0.58, ["0.46,0.02 0.2,0.24 0.05,0.56 0.08,0.86 0.3,1.0 0.52,0.86 0.53,0.64 0.33,0.52 0.08,0.66"]),
    "7": (0.6, ["0.02,0.05 0.3,0.03 0.59,0.02 0.4,0.4 0.22,1.0", "0.15,0.5 0.5,0.47"]),
    "8": (0.58, ["0.48,0.14 0.28,0.0 0.08,0.14 0.14,0.36 0.44,0.58 0.55,0.8 0.3,1.0 0.05,0.84 0.12,0.6 0.42,0.36 0.48,0.14"]),
    "9": (0.56, ["0.5,0.2 0.28,0.02 0.05,0.18 0.1,0.42 0.34,0.48 0.51,0.26 0.5,0.6 0.4,1.0"]),
    "0": (0.62, ["0.32,0.0 0.08,0.2 0.03,0.6 0.2,0.96 0.42,0.97 0.6,0.6 0.54,0.18 0.32,0.0"]),
    "A": (0.66, ["0.02,1 0.18,0.5 0.33,0.0 0.48,0.5 0.64,1.0", "0.13,0.64 0.52,0.62"]),
    "L": (0.5, ["0.06,0 0.04,0.5 0.06,0.98 0.5,0.95"]),
    "V": (0.62, ["0.02,0.02 0.16,0.5 0.3,1.0 0.46,0.5 0.62,0.0"]),
    "O": (0.68, ["0.36,0.03 0.1,0.18 0.03,0.55 0.18,0.92 0.42,0.98 0.64,0.7 0.62,0.25 0.36,0.03"]),
    "Y": (0.6, ["0.02,0.0 0.3,0.46", "0.6,0.0 0.3,0.5 0.18,1.0"]),
    "H": (0.6, ["0.05,0 0.06,1", "0.55,0.02 0.54,1", "0.06,0.52 0.54,0.48"]),
    "E": (0.52, ["0.5,0.02 0.06,0.03 0.05,0.98 0.52,0.96", "0.06,0.5 0.42,0.48"]),
    "R": (0.58, ["0.06,1 0.05,0.02 0.4,0.04 0.52,0.24 0.36,0.46 0.07,0.5 0.32,0.7 0.58,1.0"]),
    "I": (0.16, ["0.08,0 0.07,1"]),
    "C": (0.6, ["0.57,0.16 0.34,0.0 0.08,0.22 0.03,0.6 0.2,0.95 0.42,0.98 0.6,0.84"]),
    "M": (0.78, ["0.04,1 0.1,0.02 0.38,0.62 0.66,0.0 0.75,1"]),
    "!": (0.18, ["0.09,0 0.08,0.68", "0.08,0.93 0.09,0.97"]),
    "¡": (0.18, ["0.09,1 0.08,0.34", "0.08,0.03 0.09,0.07"]),
}


def crayon(text, w, h):
    """The card's face: one word a line, big, every letter its own colour, as
    a child would do it. The card's own colour in RGB, 0..1."""
    rng = np.random.default_rng(sum(map(ord, text)))
    img = np.ones((h, w, 3)) * [0.90, 0.85, 0.72] * (1 + 0.02 * gaussian_filter(rng.standard_normal((h, w)), 1.5))[..., None]
    grain = gaussian_filter(rng.standard_normal((h, w)), 0.9)
    grain /= grain.std()
    words = text.split(" ")
    size = h * (0.60 if len(words) == 1 else 0.34)
    widest = max(sum(LETTERS[c.replace("Á", "A")][0] + 0.2 for c in word) - 0.2 for word in words)
    size = min(size, w * 0.84 / widest)
    n = 0
    for k, word in enumerate(words):
        x = w / 2 - size * (sum(LETTERS[c.replace("Á", "A")][0] + 0.2 for c in word) - 0.2) / 2
        y0 = h * (0.5 if len(words) == 1 else 0.32 + 0.43 * k) - size / 2
        for c in word:
            wide, strokes = LETTERS[c.replace("Á", "A")]
            strokes = list(strokes) + (["0.3,-0.07 0.45,-0.19"] if c == "Á" else [])
            m = Image.new("L", (w, h), 0)
            d = ImageDraw.Draw(m)
            ang, up = math.radians(rng.uniform(-6, 6)), rng.uniform(-0.05, 0.05)
            for _pass in range(2):  # gone over twice
                for st in strokes:
                    p = np.array([[float(q) for q in xy.split(",")] for xy in st.split(" ")])
                    t = np.linspace(0, len(p) - 1, 60)
                    if len(p) > 2:
                        from scipy.interpolate import PchipInterpolator
                        q = np.stack([PchipInterpolator(np.arange(len(p)), p[:, i])(t) for i in (0, 1)], 1)
                    else:
                        q = np.stack([np.interp(t, np.arange(len(p)), p[:, i]) for i in (0, 1)], 1)
                    q = q + np.cumsum(rng.normal(0, 0.0022, q.shape), 0) + rng.uniform(-0.012, 0.012, 2) - [wide / 2, 0.5]
                    q = q @ np.array([[math.cos(ang), math.sin(ang)], [-math.sin(ang), math.cos(ang)]]) + [wide / 2, 0.5 + up]
                    r = size * 0.052
                    for a, b in q * size + [x, y0]:
                        d.ellipse([a - r, b - r, a + r, b + r], fill=255)
            k_ = np.asarray(m, float) / 255 * np.clip(0.80 + 0.30 * grain, 0.15, 1)
            img = img * (1 - k_[..., None]) + np.array(CRAYON[n % len(CRAYON)]) * k_[..., None]
            x += size * (wide + 0.2)
            n += 1
    return np.clip(img, 0, 1)


def card_scene():
    """The host counting at the side, eyes covered; a card on an easel. The
    card is left white: (the picture, its corners, clockwise from top left)."""
    new_scene()
    mats = costume_materials()
    living_room()
    studio_lights()
    f = over_eyes(Figure(at=(-0.80, -0.16, 0.18), turn=-10, head=(6, 0, -4)))
    put_costume(f.build(legs=False), mats, CAMERA)
    wood = material("easel", (0.32, 0.20, 0.11), 0.6)
    corners = np.array([(0.96, 2.16, -0.16), (-0.26, 2.13, -0.16), (-0.25, 1.24, -0.20), (0.94, 1.26, -0.20)])
    for x0, x1 in ((0.72, 0.90), (0.0, -0.16)):
        s3.make_object("leg", *Clay().chain([(x0, 2.0, -0.10), (x1, 0.0, 0.0)], 0.018).mesh(0.008)[:2]).data.materials.append(wood)
    box((-0.2, 1.215, -0.24), (0.9, 1.245, -0.13), wood, 0.004)
    back = corners + [0, 0, 0.008]
    card = s3.make_object("card", np.concatenate([corners, back]), [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)])
    card.data.polygons.foreach_set("use_smooth", np.zeros(6, bool))
    card.data.materials.append(material("card", (0.94, 0.94, 0.94), 0.9))
    img = shoot(to=(0, 1.66, 0), height=1.86)
    s = bpy.context.scene
    at = [world_to_camera_view(s, s.camera, Vector(s3.to_blender(c))) for c in corners]
    return img, [(q.x * W0, (1 - q.y) * H0) for q in at]


_card = None


def card_frame(text):
    global _card
    if _card is None:
        _card = card_scene()
    img, corners = _card
    w, h = 1220, 890
    art = crayon(text, w, h)
    # Picture -> card (a projective map from the four corners).
    a, b = [], []
    for (x, y), (u, v) in zip(corners, ((0, 0), (w, 0), (w, h), (0, h))):
        a += [(x, y, 1, 0, 0, 0, -u * x, -u * y), (0, 0, 0, x, y, 1, -v * x, -v * y)]
        b += [u, v]
    k = np.linalg.solve(np.array(a), np.array(b))
    im = Image.fromarray((np.dstack([art, np.ones((h, w))]) * 255).astype(np.uint8), "RGBA")
    im = im.resize((w // 2, h // 2), Image.BOX)
    k = k / np.array([2, 2, 2, 2, 2, 2, 1, 1])
    q = np.asarray(im.transform((W0, H0), Image.PERSPECTIVE, tuple(k), Image.BILINEAR), np.float32) / 255
    # (never over what is in front of the card)
    white = img.min(-1, keepdims=True) / np.maximum(img.max(-1, keepdims=True), 1e-3) > 0.6
    m = q[..., 3:] * white
    return img * (1 - m) + img * q[..., :3] / 0.94 * m


# --- recording ---------------------------------------------------------------------------

def tape(c: np.ndarray, seed: int, grade="warm", noise=0.04, zoom=1.0, center=(320, 240)) -> Image.Image:
    """The picture through a studio camera and a worn VHS tape."""
    rng = np.random.default_rng(seed)
    img = np.clip(c, 0, 1.4)
    if zoom != 1.0:
        im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        w, h = W0 / zoom, H0 / zoom
        box = (center[0] - w / 2, center[1] - h / 2, center[0] + w / 2, center[1] + h / 2)
        img = np.asarray(im.resize((W0, H0), Image.BICUBIC, box=box), np.float32) / 255.0
    img = gaussian_filter(img, (1.1, 1.3, 0))
    # Bloom on the brights.
    bright = np.clip(img - 0.75, 0, 1)
    img = img + gaussian_filter(bright, (8, 8, 0)) * 0.6
    img = np.asarray(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BOX), np.float32) / 255.0
    # YIQ: luma sharp-ish, chroma smeared sideways and late.
    y = img @ np.array([0.299, 0.587, 0.114])
    i = img @ np.array([0.596, -0.274, -0.322])
    q = img @ np.array([0.211, -0.523, 0.312])
    i = nd_shift(gaussian_filter(i, (0.6, 3.0)), (0, 2.0), mode="nearest")
    q = nd_shift(gaussian_filter(q, (0.6, 3.5)), (0, 2.5), mode="nearest")
    if grade == "warm":
        i *= 0.85
        q *= 0.7
        y = 0.06 + np.clip(y, 0, 1) ** 0.9 * 0.92
    elif grade == "cold":
        i *= 0.35
        q *= 0.35
        y = 0.03 + y * 0.95
    elif grade == "grey":
        i *= 0.08
        q *= 0.08
    y = y + gaussian_filter(rng.standard_normal((H, W)), (0.4, 0.9)) * noise
    # Vignette of the studio lens.
    yy, xx = np.mgrid[0:H, 0:W]
    y *= 1.0 - 0.35 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) * 0.6
    rgb = np.stack([y + 0.956 * i + 0.621 * q, y - 0.272 * i - 0.647 * q, y - 1.106 * i + 1.703 * q], -1)
    # Head-switching noise in the bottom lines.
    for row in range(H - 6, H):
        k = (row - (H - 6)) + 1
        rgb[row] = np.roll(rgb[row], int(k * 2 + rng.integers(0, 3)), axis=0)
        rgb[row] += rng.standard_normal((W, 1)) * 0.05 * k
    return Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))


# --- frames ---------------------------------------------------------------------------------

def frame(name: str) -> Image.Image:
    seed = FRAMES.index(name)
    if name.startswith("static"):
        rng = np.random.default_rng(seed)
        n = rng.random((H, W))
        n = gaussian_filter(n, (0.3, 1.2))
        roll = ((np.arange(H)[:, None] + (40 if name == "static_b" else 0)) % H) / H
        n = n * (0.6 + 0.4 * np.sin(roll * math.pi * 2) ** 2)
        g = (np.clip((n - n.min()) / (n.max() - n.min()), 0, 1) * 255).astype(np.uint8)
        return Image.fromarray(np.stack([g, g, g], -1))
    if name.startswith("count_"):
        return tape(card_frame(name.split("_")[1]), seed)
    if name == "ready":
        return tape(card_frame("¡ALLÁ VOY!"), seed)
    if name == "bars":
        c = np.zeros((H0, W0, 3), np.float32)
        cols = [(0.75, 0.75, 0.75), (0.75, 0.75, 0), (0, 0.75, 0.75), (0, 0.75, 0), (0.75, 0, 0.75), (0.75, 0, 0), (0, 0, 0.75)]
        bw = W0 / 7
        for n, col in enumerate(cols):
            c[:320, int(n * bw):int((n + 1) * bw)] = col
            c[320:360, int(n * bw):int((n + 1) * bw)] = cols[6 - n] if n % 2 == 0 else (0.05, 0.05, 0.05)
        c[360:, :] = 0.06
        c[360:, :int(bw * 1.2)] = (0, 0.13, 0.3)
        c[360:, int(bw * 1.2):int(bw * 2.4)] = 0.9
        c[360:, int(bw * 2.4):int(bw * 3.6)] = (0.2, 0, 0.42)
        img = Image.fromarray((c * 255).astype(np.uint8))
        d = ImageDraw.Draw(img)
        font = ImageFont.truetype(FONT_TV, 64)
        d.rectangle([220, 130, 420, 196], fill=(10, 10, 10))
        d.text((320, 162), "CANAL 9", font=font, fill=(235, 235, 230), anchor="mm")
        return tape(np.asarray(img, np.float32) / 255.0, seed, grade="warm", noise=0.02)
    grade, noise = "warm", 0.04
    new_scene(0.0 if name in ("stare_dark", "close") or name.startswith("intrude") else 0.04)
    mats = costume_materials()
    if name in ("cover_a", "cover_b", "part", "open_a", "open_b", "lean"):
        living_room()
        studio_lights()
        b = name.endswith("_b")
        look = ((0.30, -0.25), (-0.15, -0.45))  # loose, not quite at you
        if name.startswith("cover"):
            f = over_eyes(Figure(head=(8 if b else 5, 0, 3 if b else -3), sway=1.5 if b else -1.5, pupils=look))
        elif name == "part":
            f = over_eyes(Figure(head=(4, 0, 0), pupils=look), 0.15)
        elif name == "lean":
            f = hands_up(Figure(lean=16, head=(-8, 0, 5), pupils=((0.05, -0.1), (-0.05, -0.15)), at=(0, 0, -0.1)))
        else:
            f = hands_up(Figure(head=(-4, 0, 6 if b else -6), sway=2 if b else -2, pupils=((0.35, -0.3), (-0.2, -0.5)) if b else look), 0.03 if b else -0.03)
        put_costume(f.build(), mats, CAMERA)
        img = shoot(to=(0, 1.80, -0.2), height=1.22) if name == "lean" else shoot()
    elif name in ("seek_a", "seek_b"):
        living_room()
        studio_lights()
        a = name == "seek_a"
        x = 0.10 if a else -0.08
        f = Figure(hips=0.36, at=(x, 0, SOFA_Z + 1.02), head=(4, -24 if a else 26, -3 if a else 12), pupils=((0.95, -0.1), (0.9, -0.2)) if a else ((-0.95, -0.1), (-0.9, 0.0)))
        f.hands = {n: dict(at=(x + 0.36 * s, BACK + 0.055, SOFA_Z + 0.76), fingers=(0.05 * s, -0.15, -1), palm=(0, -1, 0.1), curl=0.75, spread=0.9, pole=(s, -0.4, 0.4)) for s, n in v3.SIDES}
        put_costume(f.build(legs=False), mats, CAMERA)
        img = shoot(to=(0, 1.46, SOFA_Z), height=1.42)
    elif name == "stare":
        # Stopped. Hands down. Both pupils dead centre: at you.
        living_room(0.25)
        light("AREA", (0.35, 2.6, -2.8), 70, (0.80, 0.90, 1.0), 0.35, (0, 1.8, 0))
        f = hands_down(Figure(head=(9, 0, 15), pupils=((0.0, 0.0), (0.0, 0.0)), pupil=0.017))
        put_costume(f.build(), mats, CAMERA)
        img, grade = shoot(to=(0, 1.78, 0), height=1.08), "cold"
    elif name == "stare_dark":
        light("SPOT", (0.22, 0.95, -1.0), 60, (1.0, 0.82, 0.72), 0.05, (0.0, 1.95, -0.1), 80)
        f = hands_down(Figure(head=(14, 0, 24), pupils=((0.0, 0.0), (0.0, 0.0)), mouth_open=0.7))
        f.build()
        f.p["eyes"] = (v3.PUPIL, f.p["eyes"][1])  # nothing in them
        put_costume(f.p, mats, CAMERA)
        img, grade, noise = shoot(to=(0.03, 1.84, 0), height=0.92), "grey", 0.06
    elif name == "close":
        f = Figure(mouth_open=1.0)
        mouth = f.head((0.006, 0.105, -0.36))
        cam = mouth + [0, 0.02, -1.0]
        put_costume(f.build(body=False), mats, cam)
        human_eye(f.head((0.014, 0.098, -0.278)), 0.034, mats)
        light("AREA", mouth + [0.5, 0.7, -0.9], 9, (1.0, 0.90, 0.78), 0.3, mouth)
        light("SPOT", mouth + [0.0, 0.0, -0.9], 16, (1.0, 0.94, 0.88), 0.01, mouth + [0.008, -0.007, 0], 7)
        img, noise = shoot(cam, mouth + [0, 0.022, 0], 0.235), 0.045
    elif name == "empty":
        # Nobody. Only the gloves, left on the sofa.
        living_room()
        studio_lights(0.8)
        lying = Clay(), Clay()
        for s, x, d in ((1.0, 0.30, (-0.5, 0.02, -1)), (-1.0, -0.22, (-0.75, 0.02, -0.8))):
            v3.glove(*lying, s, (x, SEAT + 0.075, SOFA_Z + 0.36), d, (0, -1, 0), 0.25, 1.0, 0.75)
        put_costume({"gloves": (v3.GLOVE, lying[0]), "seams": (v3.THREAD, lying[1])}, mats, CAMERA)
        img = shoot(to=(0, 1.12, SOFA_Z), height=1.9, roll=0.8)
    elif name.startswith("intrude"):
        k = "abcd".index(name[-1])
        # Corrugated metal, turning: the bands of light slide across.
        x, y = np.meshgrid(np.linspace(-1.6, 1.6, 640), [-1.0, 1.0])
        v = np.stack([x, y + 1.9, 0.75 + 0.030 * np.sin(x * 62 + k * 1.7) + 0.05 * np.sin(x * 3 + k)], -1).reshape(-1, 3)
        s3.make_object("metal", v, [(i, i + 1, 641 + i, 640 + i) for i in range(639)]).data.materials.append(
            material("metal", (0.55, 0.57, 0.60), 0.38, 0.7, (0.16, 0.13, 0.11), metal=0.9))
        roll = (-9, 5, 12, -3)[k]
        f = Figure(head=(4, (8, -6, 3, -10)[k], roll), torn=True, pupils=((0.8, -0.5), (0, 0)))
        put_costume(f.build(body=False), mats, CAMERA)
        light("SPOT", (-1.5, 2.3, -1.7), 230, (1.0, 0.95, 0.90), 0.04, (0, 1.9, 0), 60)
        light("AREA", (1.6 * math.sin(k), 3.0, -0.3), 40, (0.8, 0.9, 1.0), 0.2, (0, 1.9, 0.75))
        img, grade, noise = shoot(to=(0, 1.88, 0), height=1.05), "cold", 0.08
    else:
        raise ValueError(name)
    return tape(img, seed, grade, noise)


def seal(corrupt: bool) -> Image.Image:
    """Civil-protection seal: the international sign (a blue triangle in an
    orange disc) inside a ring. Corrupted: the triangle has a face."""
    S2 = 4
    n = 96 * S2
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4 * S2, 4 * S2, n - 4 * S2, n - 4 * S2], fill=(235, 232, 220, 255))
    d.ellipse([9 * S2, 9 * S2, n - 9 * S2, n - 9 * S2], fill=(232, 112, 20, 255) if not corrupt else (150, 20, 18, 255))
    tri = [(n / 2, 20 * S2), (n - 22 * S2, n - 28 * S2), (22 * S2, n - 28 * S2)]
    d.polygon(tri, fill=(20, 52, 150, 255) if not corrupt else (20, 12, 12, 255))
    if corrupt:
        for sgn in (-1, 1):
            ex, ey, er = n / 2 + sgn * 9 * S2, n * 0.56, 6 * S2
            d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(240, 236, 225, 255))
            d.ellipse([n / 2 - 2.5 * S2 + sgn * 6 * S2, ey - 2.5 * S2, n / 2 + 2.5 * S2 + sgn * 6 * S2, ey + 2.5 * S2], fill=(0, 0, 0, 255))
        d.arc([n / 2 - 12 * S2, n * 0.6, n / 2 + 12 * S2, n * 0.72], 10, 170, fill=(240, 236, 225, 255), width=2 * S2)
    return im.resize((96, 96), Image.LANCZOS)


## The one frame with words on it (a child's card), per language; the game
## loads tv_show.<lang>.png instead of tv_show.png in that language
## (project.godot, internationalization/locale/translation_remaps).
READY_TEXT = {"en": "HERE I COME!"}


## The one frame with words on it (a child's card), per language; the game
## loads tv_show.<lang>.png instead of tv_show.png in that language
## (project.godot, internationalization/locale/translation_remaps).
READY_TEXT = {"en": "HERE I COME!"}


def main() -> None:
    global SAMPLES
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="also save the frames as a contact sheet")
    ap.add_argument("--only", nargs="+", choices=FRAMES, help="just these frames, into the sheet there is")
    ap.add_argument("--samples", type=int, default=SAMPLES)
    args = ap.parse_args()
    SAMPLES = args.samples
    sheet = Image.open(OUT).convert("RGB") if args.only else Image.new("RGB", (W * len(FRAMES), H))
    for n, name in enumerate(FRAMES):
        if not args.only or name in args.only:
            sheet.paste(frame(name), (n * W, 0))
            print("  frame", n, name, flush=True)
    sheet.save(OUT)
    k = FRAMES.index("ready")
    for lang, text in READY_TEXT.items():
        path = OUT.with_name("tv_show.%s.png" % lang)
        card = Image.open(path).convert("RGB").crop((k * W, 0, (k + 1) * W, H)) if args.only and "ready" not in args.only else tape(card_frame(text), k)
        out = sheet.copy()
        out.paste(card, (k * W, 0))
        out.save(path)
    if not args.only:
        seals = Image.new("RGBA", (192, 96), (0, 0, 0, 0))
        seals.paste(seal(False), (0, 0))
        seals.paste(seal(True), (96, 0))
        seals.save(SEAL_OUT)
    if args.preview:
        cols = 6
        rows = (len(FRAMES) + cols - 1) // cols
        prev = Image.new("RGB", (W * cols, H * rows))
        for n in range(len(FRAMES)):
            prev.paste(sheet.crop((n * W, 0, (n + 1) * W, H)), ((n % cols) * W, (n // cols) * H))
        prev.save(args.preview)


if __name__ == "__main__":
    main()
