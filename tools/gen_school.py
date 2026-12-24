"""What only the school has (the third night), modelled in Blender like the
furniture: the pupils' desks, the blackboard, the pegs with the smocks, the
gym's wall bars and vaulting boxes -> game/assets/models/school.glb and its
texture (school.png, school_n.png). FurnitureKit reads it as one more sheet.

    python tools/gen_school.py [--preview <dir>]

Pieces against a wall have their back at z = 0 and come out towards +z; the
rest are centred, their front towards +z. The floor is y = 0. Needs what
gen_furniture_3d.py does.
"""
import argparse
import logging
import math
from pathlib import Path

import bpy
import numpy as np
from PIL import Image

import gen_furniture_3d as F
from furniture_kit import DENSITY, Painter, Piece, Swatch, pack, uvs

SIZE = 1024
OAK, PINE, DARK = F.OAK, F.PINE, F.DARK
TUBE = (58, 72, 66)      # the desks' green tube
SLATE = (26, 40, 36)
SMOCK = (150, 158, 170)
SMOCK_BLUE = (92, 112, 142)
HIDE = (104, 62, 38)     # the vaulting horse's leather
MAT = (62, 74, 96)
IVORY = (176, 164, 132)

PIECES = []


def piece(**kw):
    def deco(fn):
        PIECES.append((fn.__name__, kw, fn))
        return fn
    return deco


class SchoolSwatch(Swatch):
    WEAR = dict(Swatch.WEAR, slate=0.0, smock=0.1)
    DIRT = dict(Swatch.DIRT, slate=0.1, smock=0.5)

    def k_slate(self, rgb, z, rough):
        """Rubbed with the same dirty cloth for thirty years: clouds of
        chalk, and under them line after line of the same sentence, never
        quite gone."""
        wipe = np.clip(self.noise(0.05, 0.4) * 0.6 + self.noise(0.16) * 0.6 + 0.35, 0, 1.6)
        rgb = rgb + 0.055 * wipe[..., None]
        lines = np.clip(np.sin(self.v * 2 * math.pi / 0.085) - 0.35, 0, 1)
        hand = np.clip(self.noise(0.006, 0.009) - 0.2, 0, 1) * (self.noise(0.002, 0.045) > -0.7)
        ghost = lines * hand * np.clip((self.u - 0.12) / 0.05, 0, 1) * np.clip(0.55 + 0.35 * self.noise(0.2), 0, 1)
        return rgb + 0.2 * ghost[..., None], z, rough * 0 + 0.75

    def k_smock(self, rgb, z, rough):
        """The striped cotton of a school smock."""
        s = np.sin(self.u * 2 * math.pi / 0.022) > 0.1
        rgb = np.where(s[..., None], np.array(SMOCK_BLUE) / 255, rgb)
        return rgb * (1 + 0.05 * self.noise(0.003))[..., None], z + 0.0004 * self.noise(0.004), rough * 0 + 0.98


# --- the classroom ------------------------------------------------------------------

def pupil(p, askew=0.0):
    """A desk (its lid sloping to the pupil, at -z) and the chair bolted to
    nothing, pushed in or not; the pupil looks towards +z."""
    with p.at((0, 0, 0.16)):
        p.box((0, 0.7, 0), (0.62, 0.022, 0.44), "wood", OAK, b=0.006, rot=(5, 0, 0), wear=1.1, grain="u")
        p.box((0, 0.63, 0.005), (0.56, 0.1, 0.38), "metal", TUBE, b=0.004, skip="Yz")
        p.box((0, 0.727, 0.175), (0.5, 0.008, 0.03), "wood", DARK, b=0, skip="yXx")  # (the pencils' groove)
        p.lathe((0.24, 0.716, 0.17), [(0.022, 0), (0.024, 0.006), (0.015, 0.006), (0.0, 0.002)], "plastic", (18, 18, 22), seg=8)  # the inkwell
        for x in (-0.27, 0.27):
            p.tube([(x, 0.0, -0.2), (x, 0.03, -0.2), (x, 0.6, -0.12), (x, 0.6, 0.12), (x, 0.03, 0.2), (x, 0.0, 0.2)], 0.012, "metal", TUBE, seg=5)
        p.tube([(-0.27, 0.16, 0.17), (0.27, 0.16, 0.17)], 0.01, "metal", TUBE, seg=4)
        p.box((0.32, 0.55, -0.03), (0.012, 0.03, 0.05), "metal", F.STEEL, b=0.002)  # (the hook for the satchel)
    with p.at((0.02 * askew, 0, -0.27 - 0.05 * askew), (0, 9 * askew, 0)):
        p.cushion((0, 0.42, 0), (0.36, 0.022, 0.34), "wood", OAK, round_=0.011, puff=0.004, seg=(3, 1, 3), skip="")
        p.cushion((0, 0.735, -0.188), (0.36, 0.15, 0.02), "wood", OAK, round_=0.01, puff=0.003, seg=(3, 2, 1), rot=(-6, 0, 0), grain="u")
        for x in (-0.16, 0.16):
            p.tube([(x, 0, 0.17), (x, 0.41, 0.13), (x, 0.41, -0.14), (x, 0.8, -0.19)], 0.011, "metal", TUBE, seg=5)
            p.tube([(x, 0.41, -0.12), (x, 0, -0.2)], 0.011, "metal", TUBE, seg=5)


@piece()
def pupil_desk(p):
    pupil(p)


@piece()
def pupil_desk_b(p):
    """Left in a hurry: the chair turned, an exercise book open."""
    pupil(p, 1.0)
    for s in (-1, 1):
        p.box((-0.06 + s * 0.082, 0.722, 0.12), (0.16, 0.004, 0.21), "paper", F.PAPER, b=0, skip="y", lines=1, rot=(5, 8, 0), wear=0)


@piece()
def pupil_desk_c(p):
    """The chair up on the desk, legs in the air."""
    with p.at():
        p.box((0, 0.7, 0), (0.62, 0.022, 0.44), "wood", OAK, b=0.006, rot=(5, 0, 0), wear=1.1, grain="u")
        p.box((0, 0.63, 0.005), (0.56, 0.1, 0.38), "metal", TUBE, b=0.004, skip="Yz")
        for x in (-0.27, 0.27):
            p.tube([(x, 0.0, -0.2), (x, 0.03, -0.2), (x, 0.6, -0.12), (x, 0.6, 0.12), (x, 0.03, 0.2), (x, 0.0, 0.2)], 0.012, "metal", TUBE, seg=5)
        with p.at((0, 1.15, 0.02), (180, 0, 0)):
            p.cushion((0, 0.42, 0), (0.36, 0.022, 0.34), "wood", OAK, round_=0.011, puff=0.004, seg=(3, 1, 3), skip="")
            p.cushion((0, 0.735, -0.188), (0.36, 0.15, 0.02), "wood", OAK, round_=0.01, puff=0.003, seg=(3, 2, 1), rot=(-6, 0, 0), grain="u")
            for x in (-0.16, 0.16):
                p.tube([(x, 0, 0.17), (x, 0.41, 0.13), (x, 0.41, -0.14), (x, 0.8, -0.19)], 0.011, "metal", TUBE, seg=5, caps=True)
                p.tube([(x, 0.41, -0.12), (x, 0, -0.2)], 0.011, "metal", TUBE, seg=5, caps=True)


@piece(wall=True, floor=False)
def blackboard(p):
    """Two and a half metres of it; the ledge with the chalk and the duster."""
    p.box((0, 1.5, 0.018), (2.5, 1.1, 0.02), "slate", SLATE, b=0, skip="zXxYy", fine=1.15)
    for y in (0.925, 2.075):
        p.box((0, y, 0.022), (2.62, 0.06, 0.044), "wood", DARK, b=0.006, skip="z", grain="u")
    for x in (-1.28, 1.28):
        p.box((x, 1.5, 0.022), (0.06, 1.1, 0.044), "wood", DARK, b=0.006, skip="zYy", grain="v")
    p.box((0, 0.9, 0.075), (2.5, 0.018, 0.1), "wood", DARK, b=0.004, skip="z", grain="u")
    for x, r in ((-0.8, 10), (-0.62, -20), (0.35, 4)):
        p.box((x, 0.916, 0.08), (0.06, 0.012, 0.012), "paper", (220, 216, 204), b=0.003, rot=(0, r, 0), wear=0, dirt=0)
    p.box((0.72, 0.93, 0.08), (0.14, 0.04, 0.06), "wood", PINE, b=0.006, rot=(0, 12, 0))
    p.box((0.72, 0.915, 0.08), (0.135, 0.016, 0.056), "fabric", (92, 90, 88), b=0.003, rot=(0, 12, 0))


@piece(wall=True, floor=False)
def map_roll(p):
    """The map of a country, its colours gone, hanging from its rod."""
    p.sheet(lambda u, v: ((u - 0.5) * 1.1, 1.0 + v * 0.95, 0.03 + 0.012 * math.sin(v * 5 + u * 2)), 6, 6, (1.1, 0.95), "map", IVORY)
    for y in (0.99, 1.96):
        p.tube([(-0.6, y, 0.035), (0.6, y, 0.035)], 0.014, "wood", DARK, seg=6, caps=True)
    p.tube([(-0.5, 1.96, 0.03), (0, 2.12, 0.012), (0.5, 1.96, 0.03)], 0.003, "metal", F.STEEL, seg=3)


def k_map(self, rgb, z, rough):
    land = self.noise(0.09) + 0.5 * self.noise(0.03) + 1.4 - 9 * ((self.u - 0.55) ** 2 * 0.8 + (self.v - 0.5) ** 2)
    in_ = land > 0
    zone = np.floor(np.clip(self.noise(0.12) * 1.3 + 2.5, 0, 4)).astype(int)
    tones = np.array([(150, 120, 84), (132, 138, 98), (166, 142, 92), (140, 108, 92), (120, 128, 110)]) / 255
    rgb = np.where(in_[..., None], tones[zone], rgb * [0.86, 0.95, 0.98])
    edge = np.abs(land) < 0.12
    gy, gx = np.gradient(zone.astype(float))
    line = edge | (in_ & ((np.abs(gx) + np.abs(gy)) > 0))
    rgb = np.where(line[..., None], rgb * 0.5, rgb)
    crease = np.exp(-((self.v % 0.24 - 0.12) / 0.004) ** 2)
    return rgb * (1 - 0.25 * crease)[..., None], z, rough * 0 + 0.85


SchoolSwatch.k_map = k_map


def smock(p, x, long=0.8, lean=0.0):
    """A child's smock hung by its collar."""
    n = 10

    def f(u, v):
        a = u * 2 * math.pi
        t = 1 - v
        w = 0.055 + 0.1 * min(1, t * 2.4) + 0.035 * t
        d = 0.02 + 0.045 * min(1, t * 2) + 0.012 * math.sin(a * 3 + x * 9) * t
        return (x + math.sin(a) * w + lean * t, 1.46 - long * t + 0.012 * math.sin(a * 2 + x * 5) * t, 0.085 + math.cos(a) * d)
    p.sheet(f, n, 6, (0.6, long), "smock", SMOCK, both=True)
    for s in (-1, 1):
        p.tube([(x + s * 0.09, 1.37, 0.085), (x + s * 0.135 + lean * 0.3, 1.2, 0.09), (x + s * 0.13 + lean * 0.6, 0.98, 0.1)], (0.035, 0.034, 0.03), "smock", SMOCK, seg=6)


@piece(wall=True, floor=False)
def smock_pegs(p):
    """The row of pegs outside a classroom: two smocks nobody came back for."""
    p.box((0, 1.5, 0.012), (0.98, 0.1, 0.022), "painted", (120, 104, 72), b=0.004, skip="z")
    for k in range(5):
        x = -0.4 + 0.2 * k
        p.tube([(x, 1.5, 0.02), (x, 1.485, 0.07), (x, 1.515, 0.09)], 0.007, "metal", F.STEEL, seg=5)
        p.box((x, 1.565, 0.012), (0.09, 0.028, 0.004), "paper", F.PAPER, b=0, skip="z", lines=1, wear=0)
    smock(p, -0.2, 0.78, 0.01)
    smock(p, 0.4, 0.66, -0.02)


@piece(wall=True, floor=False)
def smock_pegs_empty(p):
    """The same, with one small satchel."""
    p.box((0, 1.5, 0.012), (0.98, 0.1, 0.022), "painted", (120, 104, 72), b=0.004, skip="z")
    for k in range(5):
        x = -0.4 + 0.2 * k
        p.tube([(x, 1.5, 0.02), (x, 1.485, 0.07), (x, 1.515, 0.09)], 0.007, "metal", F.STEEL, seg=5)
        p.box((x, 1.565, 0.012), (0.09, 0.028, 0.004), "paper", F.PAPER, b=0, skip="z", lines=1, wear=0)
    p.cushion((0, 1.14, 0.075), (0.3, 0.24, 0.1), "leather", HIDE, round_=0.03, puff=0.012, seg=(3, 3, 2), rot=(0, 0, 4))
    p.box((0, 1.19, 0.13), (0.28, 0.13, 0.012), "leather", HIDE, b=0.004, rot=(0, 0, 4))
    p.tube([(-0.08, 1.24, 0.07), (0, 1.5, 0.07), (0.08, 1.25, 0.07)], 0.008, "leather", DARK, seg=4)


@piece(wall=True, floor=False)
def school_bell(p):
    """Over the corridor: it rings by itself."""
    p.lathe((0, 2.2, 0.03), [(0.1, 0), (0.1, 0.03), (0.075, 0.06), (0.0, 0.075)], "metal", (120, 34, 28), seg=14, rot=(90, 0, 0))
    p.box((0, 2.08, 0.03), (0.1, 0.08, 0.05), "metal", F.IRON, b=0.006, skip="z")
    p.tube([(0.0, 2.06, 0.03), (0.0, 1.95, 0.015), (0.0, 1.2, 0.012)], 0.006, "metal", F.IRON, seg=4)


# --- the gym -------------------------------------------------------------------------

@piece(wall=True)
def wall_bars(p):
    """A metre of them, floor to 2.4."""
    for x in (-0.47, 0.47):
        p.box((x, 1.2, 0.07), (0.045, 2.4, 0.13), "wood", OAK, b=0.006, skip="zy", grain="v")
    for k in range(12):
        p.tube([(-0.46, 0.2 + k * 0.185, 0.095), (0.46, 0.2 + k * 0.185, 0.095)], 0.018, "wood", PINE, seg=6)


@piece()
def vault_box(p):
    """The plinth: four frames, one over another, and a leather top."""
    y = 0.0
    for k in range(4):
        w, d, h = 0.86 - 0.05 * k, 0.56 - 0.05 * k, 0.21
        p.box((0, y + h / 2, 0), (w, h - 0.006, d), "wood", OAK, b=0.008, skip="y", grain="u")
        for s in (-1, 1):  # (the hand holes)
            p.box((0, y + h / 2, s * (d / 2 + 0.001)), (0.16, 0.05, 0.002), "plastic", (16, 14, 12), b=0, skip="z" if s > 0 else "Z")
        y += h
    p.cushion((0, y + 0.05, 0), (0.74, 0.12, 0.44), "leather", HIDE, round_=0.05, puff=0.012, seg=(5, 2, 4), skip="y")


@piece()
def mat_pile(p):
    """Canvas mats thrown one on another."""
    rng = np.random.default_rng(4)
    for k in range(5):
        p.cushion((rng.uniform(-0.03, 0.03), 0.06 + k * 0.105, rng.uniform(-0.03, 0.03)), (0.9, 0.11, 0.86), "linen", MAT, round_=0.03, puff=0.008, seg=(4, 1, 4),
                  rot=(0, rng.uniform(-5, 5), 0), wave=0.006, skip="y" if k == 0 else "", stain=1)


@piece()
def ball_cart(p):
    """A cage of dead balls."""
    for x in (-0.36, 0.36):
        for z in (-0.3, 0.3):
            p.tube([(x, 0.06, z), (x, 0.82, z)], 0.012, "metal", TUBE, seg=5)
            p.lathe((x, 0, z), [(0.0, 0), (0.03, 0.01), (0.03, 0.05), (0.0, 0.06)], "plastic", F.BLACK, seg=6)
    for y in (0.12, 0.47, 0.82):
        for z in (-0.3, 0.3):
            p.tube([(-0.36, y, z), (0.36, y, z)], 0.009, "metal", TUBE, seg=4)
        for x in (-0.36, 0.36):
            p.tube([(x, y, -0.3), (x, y, 0.3)], 0.009, "metal", TUBE, seg=4)
    p.box((0, 0.1, 0), (0.72, 0.012, 0.6), "metal", F.GREY, b=0)
    for x, y, z, r, c in ((-0.2, 0.235, -0.12, 0.125, HIDE), (0.13, 0.24, 0.1, 0.13, (112, 70, 40)), (0.18, 0.2, -0.17, 0.095, (120, 112, 92)), (-0.12, 0.44, 0.08, 0.12, (96, 58, 36))):
        with p.at((x, y, z), (20, 40 * x, 10)):
            p.lathe((0, -r, 0), [(r * math.sin(a), r - r * math.cos(a)) for a in np.linspace(0.02, math.pi - 0.02, 7)], "leather", c, seg=9)


@piece(wall=True, floor=False)
def hoop(p):
    """A basket with half its net."""
    p.box((0, 2.2, 0.32), (0.98, 0.7, 0.025), "painted", (158, 152, 132), b=0.004)
    p.box((0, 2.1, 0.335), (0.4, 0.03, 0.004), "painted", (110, 36, 30), b=0, skip="z")
    for x in (-0.3, 0.3):
        p.tube([(x, 2.35, 0.0), (x, 2.2, 0.31)], 0.014, "metal", F.STEEL, seg=5)
    a = np.linspace(0, 2 * math.pi, 13)
    p.tube([(0.2 * math.sin(t), 2.0, 0.55 + 0.2 * math.cos(t)) for t in a], 0.009, "metal", (128, 60, 34), seg=5)
    for t in a[:7]:
        p.tube([(0.2 * math.sin(t), 1.995, 0.55 + 0.2 * math.cos(t)), (0.13 * math.sin(t + 0.3), 1.8, 0.55 + 0.13 * math.cos(t + 0.3)), (0.11 * math.sin(t + 0.4), 1.64, 0.55 + 0.11 * math.cos(t + 0.4))], 0.004, "linen", F.LINEN, seg=3)


# --- the rest ------------------------------------------------------------------------

@piece()
def canteen_table(p):
    """Two metres by not quite one, with its two benches fixed to it."""
    p.box((0, 0.765, 0), (1.92, 0.03, 0.72), "laminate", (150, 142, 118), b=0.006, stain=1)
    p.box((0, 0.735, 0), (1.86, 0.03, 0.66), "metal", TUBE, b=0.004, skip="Y")
    for s in (-1, 1):
        p.box((0, 0.44, s * 0.41), (1.86, 0.03, 0.1), "wood", PINE, b=0.006, grain="u")
        for x in (-0.8, 0.8):
            p.tube([(x, 0, s * 0.42), (x, 0.42, s * 0.42), (x, 0.42, s * 0.2), (x, 0.72, s * 0.2)], 0.016, "metal", TUBE, seg=5)
    for x in (-0.8, 0.8):
        p.tube([(x, 0.05, -0.42), (x, 0.05, 0.42)], 0.012, "metal", TUBE, seg=4)


@piece()
def trays(p):
    """On the serving counter or a table: trays, a jug, a glass."""
    for k in range(4):
        p.box((-0.12, 0.008 + k * 0.014, 0), (0.36, 0.012, 0.26), "plastic", (120, 92, 58), b=0.004, rot=(0, 3 * k - 4, 0), rough=0.6)
    p.lathe((0.24, 0, 0.02), [(0.05, 0), (0.06, 0.02), (0.055, 0.12), (0.04, 0.17), (0.046, 0.19)], "enamel", (150, 156, 150), seg=10)
    p.lathe((0.36, 0, -0.06), [(0.026, 0), (0.031, 0.09)], "glass", (60, 70, 70), seg=8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=Path)
    ap.add_argument("--samples", type=int, default=48)
    a = ap.parse_args()
    pieces = []
    for name, kw, fn in PIECES:
        p = Piece(name, **kw)
        fn(p)
        pieces.append(p)
    density = DENSITY
    while (used := pack(pieces, SIZE, density)) is None:
        density *= 0.98
    print(f"{len(pieces)} pieces, {density:.0f} texels/m, rows used {used}/{SIZE}: " + ", ".join(f"{p.name} {p.tris()}" for p in pieces))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    logging.disable(logging.INFO)  # (the exporter's chatter)
    ao = F.bake_ao(pieces, SIZE, a.samples)
    made = [(p, F.add_mesh(p.name, np.array(p.v), p.faces, uvs(p, SIZE), np.array(p.n))) for p in pieces]
    paint = Painter(SIZE, density, SchoolSwatch)
    for n, c in enumerate(c for p in pieces for c in p.charts):
        paint.paint(c, 9000 + n)
    colour, normal = paint.finish(ao)
    Image.fromarray(colour, "RGBA").save(F.TEX / "school.png")
    Image.fromarray(normal, "RGB").save(F.TEX / "school_n.png")
    path = F.MODELS / "school.glb"
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE",
                              export_animations=False, export_tangents=False, export_skins=False, export_apply=False)
    if a.preview:
        m = F.show_material("school")
        for _p, ob in made:
            ob.data.materials.append(m)
        F.preview(made, a.preview, 330, cols=5, rows=4)


if __name__ == "__main__":
    main()
