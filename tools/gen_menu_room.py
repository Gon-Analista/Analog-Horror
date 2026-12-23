"""The room behind the main menu: the house's living room at night, seen
from the sofa. An old VISTAVOX on its stand, the Vecinito plush from the
playroom sat against it, the tapes of the other nights, the dead plant, the
clock stopped at the minute of the broadcast. Nothing is on but the TV.

Modelled and lit in Blender (Cycles) from the game's own pieces: the plush
is gen_vecinito_3d.py's sculpture with the programme's fur, hair by hair
(gen_tv.py); the stand, the plant and the clock come from furniture.glb,
the panelling from building.glb, the wallpaper from gen_surfaces.py. Only the set is modelled here, after TvBroadcast._build_set.

Two pictures of the same view, 4x the menu's 480x270 layout:
  game/assets/branding/menu_room.webp      what is there with the TV off,
                                           the tube cut out (the menu plays
                                           the show behind it)
  game/assets/branding/menu_room_tv.webp   only what the TV lights, as if
                                           its picture were white
menu_room.gdshader adds the second to the first in the colour and strength of
what is on screen, so the show lights the room.

    pip install bpy pillow scipy scikit-image
    python tools/gen_menu_room.py [--samples 128] [--scale 1.0] [--out <folder>] [--blend <file>]

SCREEN below is menu.gd's TV_RECT: change both together.
"""
import argparse
import math
import tempfile
from pathlib import Path

import bpy  # (first: it brings mathutils)
import numpy as np
from mathutils import Matrix
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

import gen_furniture_3d as furniture
import gen_surfaces as surfaces
import gen_tv as tv
import gen_vecinito_3d as bear
import sculpt3d as s3
import vecinito3d as v3

ROOT = Path(__file__).resolve().parent.parent
BRANDING = ROOT / "game" / "assets" / "branding"
MODELS = ROOT / "game" / "assets" / "models"
FONT = ROOT / "game" / "assets" / "fonts" / "VT323-Regular.ttf"

# The layout, in menu units (480x270), and the scale of the set in it.
MENU = (480, 270)
SCREEN = (210, 60, 168, 126)      # x, y, width, height of the picture
UNITS = 300.0                     # menu units a metre, at the front of the set

# The set, in metres: x right, y up, its front towards +z at z = 0, the
# middle of the tube at the origin.
TUBE = (SCREEN[2] / UNITS, SCREEN[3] / UNITS)
CAB = (TUBE[0] + 0.125, TUBE[1] + 0.185, 0.42)
CAB_MID = -0.045                  # the cabinet's middle, below the tube's
STAND_Y = CAB_MID - CAB[1] / 2 - 0.02
WALL = -0.62
EYE = np.array([0.03, 0.17, 2.5])  # looking straight ahead: the tube stays square


# --- pieces ---------------------------------------------------------------------------

def finish(ob, mat, smooth=True):
    ob.data.polygons.foreach_set("use_smooth", np.full(len(ob.data.polygons), smooth))
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


def ring(w, h, r, z, n=12):
    """A rounded rectangle, anticlockwise from the front."""
    r = max(min(r, w / 2, h / 2), 1e-4)
    a = np.linspace(0, math.pi / 2, n)
    pts = []
    for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        t = a + q * math.pi / 2
        pts.append(np.stack([sx * (w / 2 - r) + r * np.cos(t), sy * (h / 2 - r) + r * np.sin(t), np.full(n, z)], 1))
    return np.concatenate(pts)


def loft(name, rings, mat, at=(0, 0, 0), cap=False):
    """A skin through rings of the same number of points, from the outside in."""
    n = len(rings[0])
    v = np.concatenate(rings) + at
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n)]
    if cap:
        f.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return finish(s3.make_object(name, v, f), mat)


def knob(at, r, skirt, face, mark, angle):
    c = lambda q, z: ring(2 * q, 2 * q, q, z, 10)
    loft("skirt", [c(r * 1.22, 0.0), c(r * 1.22, 0.004), c(r * 1.12, 0.006), c(r, 0.006)], skirt, at)
    loft("knob", [c(r, 0.006), c(r * 0.95, 0.024), c(r * 0.88, 0.027), c(r * 0.70, 0.027), c(r * 0.66, 0.0245)], skirt, at)
    loft("face", [c(r * 0.66, 0.0245), c(r * 0.2, 0.0250)], face, at, True)
    b = tv.box((-0.0012, r * 0.15, 0.024), (0.0012, r * 0.86, 0.0282), mark, 0.0004)
    b.matrix_world = Matrix.Translation(s3.to_blender(np.array(at))) @ Matrix.Rotation(angle, 4, "Y")


def rod(name, pts, radii, mat):
    v, f, _n = s3.Clay().chain(pts, radii).mesh(0.0016)
    return finish(s3.make_object(name, v, f), mat)


def text(body, at, size, mat):
    """Lettering stuck on the front, `at` its left end on the line."""
    c = bpy.data.curves.new(body, "FONT")
    c.body, c.size, c.extrude = body, size, 0.0005
    c.font = bpy.data.fonts.load(str(FONT), check_existing=True)
    c.materials.append(mat)
    ob = bpy.data.objects.new(body, c)
    ob.location = s3.to_blender(np.array(at, float))
    ob.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.scene.collection.objects.link(ob)


def veneer(path):
    """Walnut, a metre of it: long grain, a cathedral here and there, pores."""
    rng = np.random.default_rng(1983)
    h, w = 1024, 2048
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    slow = zoom(rng.standard_normal((8, 5)), (h / 8, w / 5), order=3)[:h, :w]
    v = np.sin(y / 15.0 + slow * 5.5) * 0.5 + 0.5
    streak = gaussian_filter(rng.standard_normal((h, w)), (1.2, 60))
    pores = gaussian_filter(rng.standard_normal((h, w)), (0.7, 9))
    v = 0.50 + 0.30 * (v ** 1.6 - 0.4) + 0.10 * streak / streak.std() - 0.10 * np.clip(pores / pores.std() - 1.1, 0, 2) + 0.05 * slow
    v = np.clip(v, 0, 1)[..., None]
    rgb = np.array([0.17, 0.085, 0.045]) * (1 - v) + np.array([0.52, 0.30, 0.16]) * v
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).save(path)


def television(tmp):
    veneer(tmp / "veneer.png")
    wood = tv.material("walnut", (1, 1, 1), 0.34, 0.35, (0.05, 0.03, 0.02), image=str(tmp / "veneer.png"), scale=0.9, coat=0.35)
    dark = tv.material("bakelite", (0.075, 0.068, 0.062), 0.36, 0.5, (0.13, 0.11, 0.09))
    black = tv.material("black", (0.018, 0.017, 0.017), 0.5)
    chrome = tv.material("chrome", (0.66, 0.64, 0.60), 0.24, 0.5, (0.30, 0.24, 0.17), metal=1.0)
    gold = tv.material("gold", (0.62, 0.50, 0.27), 0.35, metal=0.8)
    grey = tv.material("print", (0.46, 0.43, 0.37), 0.7)
    lit = tv.material("lit", (1.0, 0.10, 0.05), 0.4, emit=3.0)
    w, h, d = CAB
    top, bottom, t = CAB_MID + h / 2, CAB_MID - h / 2, 0.022
    # The cabinet, open at the front, and the dark plastic front in it.
    tv.box((-w / 2, top - t, -d), (w / 2, top, 0.012), wood, 0.006)
    tv.box((-w / 2, bottom, -d), (w / 2, bottom + t, 0.012), wood, 0.006)
    for s in (-1, 1):
        tv.box((s * w / 2, bottom + 0.002, -d), (s * (w / 2 - t), top - 0.002, 0.010), wood, 0.005)
    tw, th = TUBE
    fw, fh = w - 2 * t, h - 2 * t
    r = 0.034
    # The front with its hole, a raised bezel round it and the way in to the tube.
    loft("front", [ring(fw, fh, 0.004, -0.03), ring(fw, fh, 0.004, -0.008), ring(fw - 0.006, fh - 0.006, 0.004, -0.005)], dark, (0, CAB_MID, 0))
    around = ring(tw + 0.062, th + 0.062, r + 0.026, -0.005)
    edge = ring(fw - 0.006, fh - 0.006, 0.004, -0.005) + [0, CAB_MID, 0]
    loft("front_face", [edge, around], dark)
    loft("bezel", [around, ring(tw + 0.058, th + 0.058, r + 0.024, 0.010), ring(tw + 0.050, th + 0.050, r + 0.020, 0.014), ring(tw + 0.034, th + 0.034, r + 0.014, 0.013),
                   ring(tw + 0.022, th + 0.022, r + 0.008, 0.004), ring(tw + 0.004, th + 0.004, r + 0.001, -0.012), ring(tw, th, r, -0.020)], dark)
    # The tube: bulging glass.
    g = np.linspace(-1, 1, 33)
    x, y = np.meshgrid(g, g)
    z = -0.012 - 0.022 * (x ** 2 + y ** 2) / 2
    v = np.stack([x * (tw / 2 + 0.006), y * (th / 2 + 0.006), z], -1).reshape(-1, 3)
    f = [(i * 33 + j, i * 33 + j + 1, (i + 1) * 33 + j + 1, (i + 1) * 33 + j) for i in range(32) for j in range(32)]
    tube = finish(s3.make_object("tube", v, f), black)
    # The strip under the picture: grille, name, channel, buttons, knobs, light.
    y0, y1 = CAB_MID - fh / 2 + 0.006, -th / 2 - 0.034
    mid = (y0 + y1) / 2
    left, right = -fw / 2, fw / 2
    tv.box((left + 0.022, y0 + 0.010, -0.006), (left + 0.190, y1 - 0.008, -0.0045), black, 0)
    for i in range(24):
        q = left + 0.026 + i * 0.007
        tv.box((q, y0 + 0.010, -0.005), (q + 0.0035, y1 - 0.008, 0.001), dark, 0.0008)
    text("VISTAVOX", (left + 0.208, mid + 0.002, -0.0045), 0.034, gold)
    text("COLOR 20", (left + 0.209, mid - 0.017, -0.0045), 0.019, grey)
    tv.box((right - 0.268, mid - 0.017, -0.006), (right - 0.216, mid + 0.017, -0.001), chrome, 0.002)
    tv.box((right - 0.265, mid - 0.014, -0.004), (right - 0.219, mid + 0.014, -0.0002), black, 0.001)
    text("09", (right - 0.257, mid - 0.0095, 0.0002), 0.038, lit)
    for i in range(3):
        tv.box((right - 0.204 + i * 0.0165, mid - 0.006, -0.006), (right - 0.191 + i * 0.0165, mid + 0.006, 0.004), chrome, 0.0015)
    for i, a in enumerate((0.7, -2.1)):
        knob((right - 0.128 + i * 0.056, mid, -0.005), 0.0185, dark, chrome, grey, a)
    loft("led", [ring(0.008, 0.008, 0.004, -0.005, 6), ring(0.007, 0.007, 0.0035, -0.001, 6), ring(0.003, 0.003, 0.0015, 0.0, 6)], lit, (right - 0.026, mid, 0), True)
    # Rabbit ears (one of them bent), on their little dome, and its feet.
    ax, ay, az = -0.13, top, -0.17
    dome, f, _n = s3.Clay().ball((ax, ay, az), (0.055, 0.030, 0.045)).mesh(0.003)
    finish(s3.make_object("dome", dome, f), dark)
    for pts in ([(ax - 0.015, ay + 0.02, az), (ax - 0.105, ay + 0.15, az - 0.01), (ax - 0.155, ay + 0.205, az - 0.01)],
                [(ax + 0.015, ay + 0.02, az), (ax + 0.150, ay + 0.125, az - 0.01), (ax + 0.215, ay + 0.135, az - 0.01), (ax + 0.275, ay + 0.115, az - 0.01)]):
        rod("ear", pts, [0.0032] + [0.0022] * (len(pts) - 2) + [0.0018], chrome)
        rod("tip", [pts[-1], np.array(pts[-1]) + 0.001], [0.0048, 0.0048], chrome)
    for s in (-1, 1):
        for q in (-0.05, -d + 0.05):
            tv.box((s * (w / 2 - 0.09), STAND_Y, q - 0.02), (s * (w / 2 - 0.05), bottom + 0.001, q + 0.02), black, 0.003)
    return tube


def kit():
    """The pieces of furniture.glb and building.glb by name, with their
    texture."""
    out = {}
    for sheet in ("furniture", "building"):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(MODELS / f"{sheet}.glb"))
        mat = furniture.show_material(sheet)
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                n.interpolation = "Cubic"  # (seen close: no blocks)
        for ob in set(bpy.data.objects) - old:
            if ob.type != "MESH":
                continue
            ob.data.materials.clear()
            ob.data.materials.append(mat)
            ob.hide_render = True
            out[ob.name] = ob
    return out


def put(pieces, name, at, turn=0.0, scale=1.0, tilt=0.0):
    ob = pieces[name].copy()
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = None
    ob.hide_render = False
    ob.matrix_world = (Matrix.Translation(s3.to_blender(np.array(at, float))) @ Matrix.Rotation(math.radians(turn), 4, "Z")
                       @ Matrix.Rotation(math.radians(tilt), 4, "Y") @ Matrix.Scale(scale, 4))
    return ob


def tape(at, turn, label):
    """A cassette lying down, its spine to us."""
    shell = tv.material("shell", (0.035, 0.033, 0.034), 0.45, 0.3, (0.10, 0.09, 0.08))
    paper = tv.material("paper", label, 0.9, 0.6, (0.42, 0.34, 0.22))
    ink = tv.material("ink", (0.05, 0.05, 0.12), 0.8)
    parts = [tv.box((-0.0935, 0.0, -0.103), (0.0935, 0.025, 0.0), shell, 0.0015), tv.box((-0.072, 0.0045, -0.001), (0.072, 0.0205, 0.0004), paper, 0)]
    rng = np.random.default_rng(int(abs(turn) * 10))
    x = -0.062
    while x < 0.02:  # something written by hand, too small to read
        n = rng.uniform(0.004, 0.011)
        parts.append(tv.box((x, 0.0105 + rng.uniform(-0.001, 0.001), 0.0003), (x + n, 0.0125 + rng.uniform(0, 0.002), 0.0006), ink, 0))
        x += n + rng.uniform(0.002, 0.005)
    for ob in parts:
        ob.matrix_world = Matrix.Translation(s3.to_blender(np.array(at, float))) @ Matrix.Rotation(math.radians(turn), 4, "Z")


def plush(at, turn, scale):
    """The one from the playroom, with every hair."""
    mats = tv.costume_materials()
    mats[v3.STUFFING] = tv.material("stuffing", (0.78, 0.74, 0.64), 1.0, 0.5, (0.45, 0.38, 0.28), bump=0.8)
    mats[v3.BUTTON] = tv.material("button", (0.10, 0.055, 0.04), 0.22, coat=0.8)
    old = set(bpy.data.objects)
    a = math.radians(turn)
    eye = (EYE - at) / scale  # the camera, as the plush has it (it faces -z)
    eye = np.array([-eye[0] * math.cos(a) + eye[2] * math.sin(a), eye[1], -eye[2] * math.cos(a) - eye[0] * math.sin(a)])
    voxels = dict(tv.VOXEL)
    tv.VOXEL.update({k: q * 0.6 for k, q in voxels.items()})
    tv.VOXEL.update({v3.STUFFING: 0.002, v3.BUTTON: 0.0014, v3.THREAD: 0.0012, v3.PUPIL: 0.002})
    tv.HAIRS *= 2
    tv.put_costume(bear.plush(), mats, eye, seed=9)
    tv.HAIRS //= 2
    tv.VOXEL.clear()
    tv.VOXEL.update(voxels)
    m = Matrix.Translation(s3.to_blender(np.array(at, float))) @ Matrix.Rotation(math.pi + a, 4, "Z") @ Matrix.Scale(scale, 4)
    for ob in set(bpy.data.objects) - old:
        ob.matrix_world = m


# --- the room -------------------------------------------------------------------------

def room(tmp):
    tube = television(tmp)
    surfaces.drawn_finer(surfaces.wallpaper, 4, tmp / "wallpaper.png")
    wall = tv.material("wall", (0.95, 1.0, 0.95), 0.85, 0.35, (0.10, 0.10, 0.06), image=str(tmp / "wallpaper.png"), scale=surfaces.SIDE, bump=0.25)
    floor = STAND_Y - 0.5
    next(n for n in wall.node_tree.nodes if n.type == "MAPPING").inputs["Location"].default_value[2] = -floor / surfaces.TALL
    tv.box((-4, STAND_Y - 0.6, WALL - 0.1), (4, 3, WALL), wall, 0)
    pieces = kit()
    for k in range(-2, 3):
        put(pieces, "wainscot", (k + 0.3, floor, WALL))
    x = 0.155
    put(pieces, "tv_stand", (x, STAND_Y - 0.5, WALL + 0.02), scale=1.0)
    put(pieces, "plant", (-0.62, STAND_Y - 0.36, WALL + 0.30), 40)
    put(pieces, "wall_clock", (0.67, 0.43 - 1.85 * 0.85, WALL), scale=0.85)
    tape((-0.215, STAND_Y, 0.215), 9, (0.80, 0.74, 0.58))
    tape((-0.205, STAND_Y + 0.0252, 0.205), -5, (0.72, 0.42, 0.34))
    tape((-0.220, STAND_Y + 0.0504, 0.210), 15, (0.80, 0.74, 0.58))
    plush(np.array([0.448, STAND_Y - 0.004, 0.04]), -13, 0.53)
    return tube


def camera(scale):
    s = bpy.context.scene
    d = bpy.data.cameras.new("cam")
    wide = MENU[0] / UNITS
    d.sensor_fit, d.sensor_width, d.clip_start = "HORIZONTAL", 36.0, 0.01
    far = EYE[2]
    d.lens = 36.0 * far / wide
    # Square on to the set; the frame slides so that the tube falls on SCREEN.
    cx, cy = SCREEN[0] + SCREEN[2] / 2, SCREEN[1] + SCREEN[3] / 2
    d.shift_x = (-EYE[0] * UNITS - (cx - MENU[0] / 2)) / MENU[0]
    d.shift_y = (-EYE[1] * UNITS + (cy - MENU[1] / 2)) / MENU[0]
    d.dof.use_dof, d.dof.focus_distance, d.dof.aperture_fstop = True, far - 0.1, 5.6
    ob = bpy.data.objects.new("cam", d)
    ob.location = s3.to_blender(EYE)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    s.collection.objects.link(ob)
    s.camera = ob
    s.render.resolution_x, s.render.resolution_y = int(MENU[0] * 4 * scale), int(MENU[1] * 4 * scale)


def render(path, samples):
    s = bpy.context.scene
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 5
    s.render.film_transparent = True
    s.view_settings.view_transform = "Standard"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return np.asarray(Image.open(path), np.float32) / 255.0


def quiet(shape):
    """The left, where the texts are, darker (and the corners)."""
    h, w = shape[:2]
    x, y = np.meshgrid(np.linspace(0, MENU[0], w), np.linspace(0, MENU[1], h))
    k = np.clip((x - 60) / 150, 0, 1)
    k = 0.30 + 0.70 * k * k * (3 - 2 * k)
    corner = 1 - 0.35 * np.clip(np.hypot((x - 300) / 300, (y - 130) / 190) - 0.55, 0, 1)
    return (k * corner)[..., None]


def save(rgb, alpha, path):
    rng = np.random.default_rng(9)
    a = np.clip(rgb * 255 + rng.uniform(-0.5, 0.5, rgb.shape) + 0.5, 0, 255).astype(np.uint8)  # (dithered: dark gradients)
    im = Image.fromarray(a)
    if alpha is not None:
        im.putalpha(Image.fromarray((alpha * 255 + 0.5).astype(np.uint8)))
    im.save(path, quality=90, method=6, exact=True)
    print(path.name, im.size, path.stat().st_size // 1024, "KB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--out", type=Path, default=BRANDING)
    ap.add_argument("--blend", type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    tv.new_scene(0.0)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        tube = room(t)
        camera(a.scale)
        # With the TV off: what comes in from the street, over our shoulder.
        lamps = [tv.light("AREA", (-1.6, 1.9, 2.2), 34.0, (0.46, 0.60, 1.0), 0.8, (0.2, 0, 0)),
                 tv.light("AREA", (1.9, 1.3, 0.5), 9.0, (0.55, 0.66, 1.0), 0.5, (0.4, -0.1, 0))]
        if a.blend:
            s3.save_blend(a.blend.resolve())
        tube.is_holdout = True
        off = render(t / "off.png", a.samples)
        # Only the TV, white.
        tube.is_holdout = False
        for q in lamps:
            q.hide_render = True
        for m in bpy.data.materials:
            if m.name.startswith("lit"):
                m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
        finish(tube, tv.material("glow", (1, 1, 1), emit=5.0))
        tv.light("AREA", (0.2, 1.1, 2.6), 16.0, (1, 1, 1), 1.6, (0.1, -0.1, 0))  # (and what the rest of the room gives back)
        on = render(t / "on.png", a.samples)
    alpha = off[..., 3]
    dark = quiet(off.shape)
    save(off[..., :3] * dark, alpha, a.out / "menu_room.webp")
    lit = np.where(on[..., :3] > 0.30, 0.30 + 0.28 * np.tanh((on[..., :3] - 0.30) / 0.60), on[..., :3])  # (the lip of the tube, not burnt)
    save(lit * dark * alpha[..., None], None, a.out / "menu_room_tv.webp")


if __name__ == "__main__":
    main()
