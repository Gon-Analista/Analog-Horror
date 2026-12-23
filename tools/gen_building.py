"""What the two buildings are finished with, modelled in Blender like the
furniture: panelling, skirtings, cornices, the casings of doors and
windows, the front doors, lamps, banisters, pipes -> game/assets/models/
building.glb and its texture (building.png, building_n.png).

    python tools/gen_building.py [--preview <dir>] [--blend <file>]

Pieces that run along a wall are modules one metre wide (a wall face of
the grid), their back at z = 0, coming out towards +z. The floor is y = 0;
those of the ceiling hang from y = 0. The walls themselves are painted by
gen_surfaces.py. Needs what gen_furniture_3d.py does.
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
PANEL = (74, 44, 27)      # the hall's and living room's dark panelling
TRIM = (96, 56, 33)       # door casings
CREAM = (168, 158, 130)   # old gloss paint: windows, the children's rooms
PLASTER = (158, 151, 134)
TILE_GREEN = (52, 84, 74)
RUBBER = (26, 25, 25)
FRAME = (74, 88, 84)      # Canal 9's steel door frames
RAIL = (112, 72, 42)
LINTEL, LOW_LINTEL, HEIGHT = 2.1, 1.9, 2.6  # as Level

PIECES = []


def piece(**kw):
    def deco(fn):
        PIECES.append((fn.__name__, kw, fn))
        return fn
    return deco


class BuildingSwatch(Swatch):
    WEAR = dict(Swatch.WEAR, plaster=0.1, rubber=0.5, block=0.4, glaze=0.3)
    DIRT = dict(Swatch.DIRT, plaster=0.12, glaze=0.4)

    def k_plaster(self, rgb, z, rough):
        rgb = rgb * (1 + 0.03 * self.noise(0.02))[..., None]
        chip = self.noise(0.012) > 3.4
        rgb = np.where(chip[..., None], np.array([0.42, 0.37, 0.29]), rgb)
        return rgb, z + 0.0005 * self.noise(0.012) - 0.0015 * chip, rough * 0 + 0.95

    def k_rubber(self, rgb, z, rough):
        scuff = np.clip(self.noise(0.006, 0.05) - 1.0, 0, 1)
        return rgb * (1 + 0.9 * scuff)[..., None], z, 0.6 + 0.2 * scuff

    def k_glaze(self, rgb, z, rough):
        """Glazed tiles end to end, one each 0.25 m."""
        u = self.u % 0.25
        joint = np.minimum(u, 0.25 - u) < 0.003
        n = (self.u / 0.25).astype(int)
        rgb = rgb * self.rng.uniform(0.85, 1.12, n.max() + 1)[n][..., None]
        crack = np.abs(self.noise(0.02)) < 0.03
        rgb = np.where(joint[..., None], [0.2, 0.19, 0.16], rgb * np.where(crack, 0.85, 1)[..., None])
        return rgb, z - 0.002 * joint, np.where(joint, 0.95, 0.22)

    def k_block(self, rgb, z, rough):
        """Concrete under gloss paint."""
        pore = np.clip(self.noise(0.006) - 1.5, 0, 1.2)
        chip = self.noise(0.016) > 2.7
        rgb = rgb * (1 - 0.1 * pore + 0.03 * self.noise(0.05))[..., None]
        rgb = np.where(chip[..., None], [0.49, 0.47, 0.42], rgb)
        return rgb, z - 0.0006 * pore - 0.0012 * chip, np.where(chip, 0.95, 0.45)


def run(p, y, z, h, d, kind, color, b=0.004, skip="z", **opt):
    """A bar along the module, its back at depth z."""
    p.box((0, y + h / 2, z + d / 2), (1.0, h, d), kind, color, b=0 if min(h, d) < 0.006 else b, skip=skip + "", grain="u", **opt)


def moulding(p, prof, kind, color, seg=0, **opt):
    """A curved profile [(y, z)...] drawn along the module, bottom up."""
    pr = np.array(prof, float)
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])

    def at(u, v):
        t = np.clip(v, 0, 1) * along[-1]
        return (u - 0.5, np.interp(t, along, pr[:, 0]), np.interp(t, along, pr[:, 1]))
    # (One row per point of the profile: they are spaced by length.)
    n = max(len(pr) - 1, 3)
    p.sheet(at, 1, n, (1.0, along[-1]), kind, color, grain="u", **opt)


def arc(y0, z0, y1, z1, bulge, n=4):
    """Points of a curve between two of a profile."""
    t = np.linspace(0, 1, n + 1)
    k = np.sin(t * math.pi) * bulge
    d = math.hypot(y1 - y0, z1 - z0)
    ny, nz = -(z1 - z0) / d, (y1 - y0) / d
    return [(y0 + (y1 - y0) * a + ny * b, z0 + (z1 - z0) * a + nz * b) for a, b in zip(t, k)]


# --- the house: walls --------------------------------------------------------------

def skirt(p, kind, color, h=0.17):
    run(p, 0, 0, h, 0.02, kind, color, b=0.003, skip="zy")
    moulding(p, arc(h - 0.002, 0.021, h + 0.032, 0.006, 0.006, 3), kind, color)
    run(p, 0, 0.02, 0.02, 0.012, kind, color, b=0.005, skip="zy")


@piece(wall=True)
def skirting(p):
    skirt(p, "wood", PANEL)


@piece(wall=True)
def skirting_painted(p):
    skirt(p, "painted", CREAM, 0.13)


def panelling(p, top, rail):
    """Rails, stiles and two raised panels; `rail`: a chair rail on it."""
    t = 0.02
    low, high = 0.2, top - 0.07
    p.box((0, top / 2, 0.003), (1.0, top, 0.006), "wood", PANEL, b=0, skip="zyYXx", grain="v")
    run(p, high, 0, top - high, t, "wood", PANEL, b=0.003)
    for x, w in ((-0.465, 0.07), (0.0, 0.08), (0.465, 0.07)):
        p.box((x, (low + high) / 2, t / 2), (w, high - low, t), "wood", PANEL, b=0.003, skip="zyY", grain="v")
    for x in (-0.235, 0.235):
        p.box((x, (low + high) / 2, 0.009), (0.33, high - low - 0.06, 0.016), "wood", PANEL, b=0.008, skip="z", grain="v")
    run(p, 0, 0, 0.2, 0.027, "wood", PANEL, b=0.003, skip="zy")
    moulding(p, arc(0.198, 0.028, 0.222, 0.02, 0.004, 3), "wood", PANEL)
    if rail:
        moulding(p, arc(top - 0.028, 0.02, top, 0.046, -0.008, 3), "wood", PANEL)
        run(p, top, 0, 0.026, 0.054, "wood", TRIM, b=0.008)


@piece(wall=True)
def wainscot(p):
    panelling(p, 0.93, True)


@piece(wall=True)
def wainscot_low(p):
    """Under a window."""
    panelling(p, 0.72, False)


@piece(wall=True, floor=False)
def cornice(p):
    """Plaster, where the wall meets the ceiling (from y = 0 down)."""
    run(p, -0.15, 0, 0.022, 0.016, "plaster", PLASTER, b=0.005)
    moulding(p, [(-0.128, 0.008)] + arc(-0.12, 0.014, -0.03, 0.095, -0.026, 5) + [(-0.03, 0.105), (0.0, 0.112)], "plaster", PLASTER)


@piece(wall=True, floor=False)
def tile_cap(p):
    """The moulded row that closes the tiling."""
    run(p, 0, 0, 0.035, 0.012, "glaze", TILE_GREEN, b=0.004)
    moulding(p, arc(0.035, 0.014, 0.075, 0.004, 0.012, 4), "glaze", TILE_GREEN)


@piece(wall=True)
def tile_base(p):
    run(p, 0, 0, 0.1, 0.014, "glaze", TILE_GREEN, b=0.004, skip="zy")
    moulding(p, arc(0.098, 0.014, 0.112, 0.002, 0.004, 3), "glaze", TILE_GREEN)


def corner(prof, kind, color, seg=8, **opt):
    """The same profile turned round an outer corner: a whole turn, of
    which the walls hide three quarters."""
    def make(p):
        p.lathe((0, 0, 0), [(z, y) for y, z in prof], kind, color, seg=seg, rot=(0, 22.5, 0), **opt)
    return make


CORNERS = {
    "skirting_corner": corner([(0, 0.031), (0.02, 0.03), (0.02, 0.021), (0.168, 0.021), (0.202, 0.006)], "wood", PANEL, grain="v"),
    "skirting_painted_corner": corner([(0, 0.031), (0.02, 0.03), (0.02, 0.021), (0.128, 0.021), (0.162, 0.006)], "painted", CREAM),
    "wainscot_corner": corner([(0, 0.032), (0.2, 0.032), (0.222, 0.026), (0.9, 0.026), (0.93, 0.048), (0.93, 0.056), (0.956, 0.056), (0.957, 0.0)], "wood", PANEL, grain="v"),
    "wainscot_low_corner": corner([(0, 0.032), (0.2, 0.032), (0.222, 0.026), (0.72, 0.026), (0.721, 0.0)], "wood", PANEL, grain="v"),
    "cornice_corner": corner([(-0.15, 0.002), (-0.15, 0.017), (-0.128, 0.017), (-0.12, 0.014), (-0.08, 0.026), (-0.05, 0.055), (-0.03, 0.095), (-0.03, 0.105), (0.0, 0.112)], "plaster", PLASTER),
    "tile_cap_corner": corner([(0, 0.0), (0, 0.013), (0.035, 0.014), (0.06, 0.018), (0.076, 0.002)], "glaze", TILE_GREEN),
    "tile_base_corner": corner([(0, 0.015), (0.098, 0.015), (0.112, 0.001)], "glaze", TILE_GREEN),
    "cove_base_corner": corner([(0, 0.029), (0.012, 0.012), (0.03, 0.008), (0.1, 0.007), (0.103, 0.0)], "rubber", RUBBER),
    "bumper_corner": corner([(-0.065, 0.0), (-0.065, 0.035), (-0.055, 0.04), (0.055, 0.04), (0.065, 0.035), (0.065, 0.0)], "wood", RAIL, gloss=0.6),
}
for _name, _fn in CORNERS.items():
    PIECES.append((_name, dict(floor="corn" not in _name[:4] and "cap" not in _name and "bumper" not in _name), _fn))


# --- the house: doors, windows, stairs --------------------------------------------

def casing(p, lintel, kind, color, cap=True):
    """Round a doorway one metre wide: architrave, plinths and a cap. Its
    origin is on the wall's face; the opening has nothing behind."""
    for s in (-1, 1):
        x = s * 0.49
        p.box((x, lintel / 2, 0.014), (0.13, lintel, 0.05), kind, color, b=0.004, skip="yY", grain="v")
        p.box((x + s * 0.045, lintel / 2, 0.044), (0.03, lintel, 0.018), kind, color, b=0.007, skip="yYz", grain="v")
        p.box((x - s * 0.02, lintel / 2, 0.042), (0.055, lintel, 0.01), kind, color, b=0.004, skip="yYz", grain="v")
        p.box((x, 0.11, 0.022), (0.145, 0.22, 0.066), kind, color, b=0.005, skip="y", grain="v")
    p.box((0, lintel + 0.05, 0.014), (1.11, 0.1, 0.05), kind, color, b=0.004, grain="u")
    if cap:
        p.box((0, lintel + 0.045, 0.043), (1.02, 0.05, 0.012), kind, color, b=0.004, skip="z", grain="u")
        p.box((0, lintel + 0.112, 0.022), (1.17, 0.024, 0.08), kind, color, b=0.007, grain="u")


@piece(floor=False)
def door_frame(p):
    casing(p, LINTEL, "wood", TRIM)


@piece(floor=False)
def door_frame_low(p):
    """Under a transom window, with the frame that held its glass."""
    casing(p, LOW_LINTEL, "wood", TRIM, cap=False)
    y0, y1 = LOW_LINTEL + 0.1, HEIGHT - 0.06
    for s in (-1, 1):
        p.box((s * 0.465, (y0 + y1) / 2, 0.012), (0.08, y1 - y0, 0.06), "wood", TRIM, b=0.005, skip="yY", grain="v")
    p.box((0, y1 + 0.03, 0.012), (1.0, 0.06, 0.06), "wood", TRIM, b=0.005, skip="Y", grain="u")
    p.box((0, LOW_LINTEL + 0.05, -0.5), (1.0, 0.1, 1.0), "wood", TRIM, b=0, skip="XxZ", grain="u")  # the lintel's top, right through


def lining(p, h):
    """The side of the passage through the wall, boarded."""
    p.box((0, h / 2, 0.002), (1.0, h, 0.004), "wood", TRIM, b=0, skip="zyYXx", grain="v")
    for x in (-0.44, 0.44):
        p.box((x, h / 2, 0.006), (0.12, h, 0.008), "wood", TRIM, b=0.002, skip="zyY", grain="v")
    for y, w in ((0.1, 0.2), (h * 0.5, 0.1), (h - 0.06, 0.12)):
        p.box((0, y, 0.006), (0.76, w, 0.008), "wood", TRIM, b=0.002, skip="zXx", grain="u")


@piece(wall=True)
def door_lining(p):
    lining(p, LINTEL)


@piece(wall=True)
def door_lining_low(p):
    lining(p, LOW_LINTEL)


SILL, HEAD, HALF, REVEAL = 0.82, 2.06, 0.42, 0.3  # as HouseWindow


@piece(floor=False)
def window_frame(p):
    """All of a sash window that does not move, but its glass."""
    k, c = "painted", CREAM
    mid, tall = (SILL + HEAD) / 2, HEAD - SILL
    for s in (-1, 1):
        # The box the sashes run in, and the casing on the wall.
        p.box((s * (HALF - 0.025), mid, -0.17), (0.05, tall, 0.14), k, c, b=0.003, skip="yY")
        p.box((s * (HALF + 0.045), mid + 0.02, 0.012), (0.1, tall + 0.04, 0.026), k, c, b=0.004, skip="zyY")
        p.box((s * (HALF + 0.075), mid + 0.02, 0.03), (0.03, tall + 0.04, 0.012), k, c, b=0.005, skip="zyY")
        p.box((s * (HALF - 0.052), mid, -0.1), (0.012, tall, 0.02), k, c, b=0.003, skip="yY")  # the parting bead
    p.box((0, HEAD - 0.025, -0.17), (2 * HALF, 0.05, 0.14), k, c, b=0.003, skip="Xx")
    p.box((0, SILL + 0.02, -0.17), (2 * HALF, 0.04, 0.14), k, c, b=0.003, skip="Xx")
    p.box((0, SILL - 0.01, -REVEAL - 0.02), (2 * HALF + 0.12, 0.05, 0.16), k, c, b=0.004)
    p.box((0, HEAD + 0.055, 0.014), (2 * HALF + 0.19, 0.09, 0.03), k, c, b=0.004, skip="z")
    p.box((0, HEAD + 0.112, 0.024), (2 * HALF + 0.24, 0.026, 0.052), k, c, b=0.007, skip="z")
    p.box((0, SILL - 0.018, -0.02), (2 * HALF + 0.24, 0.036, 0.21), k, c, b=0.01)  # the sill board
    p.box((0, SILL - 0.075, 0.012), (2 * HALF + 0.17, 0.08, 0.024), k, c, b=0.006, skip="z")
    # The upper sash.
    w, st, y0, z = 0.37, 0.045, HEAD - 0.05 - 0.6, -0.2
    for s in (-1, 1):
        p.box((s * (w - st / 2), y0 + 0.3, z), (st, 0.6, 0.04), k, c, b=0.004, skip="yY")
    p.box((0, y0 + 0.02, z), (2 * (w - st), 0.04, 0.04), k, c, b=0.004, skip="Xx")
    p.box((0, y0 + 0.6 - 0.0225, z), (2 * (w - st), 0.045, 0.04), k, c, b=0.004, skip="Xx")
    p.box((0, y0 + 0.2975, z), (0.022, 0.515, 0.032), k, c, b=0.004, skip="yY")
    # The curtain rod, on its brackets, with a turned knob at each end.
    r = HALF + 0.25
    p.tube([(-r, 2.26, 0.1), (r, 2.26, 0.1)], 0.013, "wood", F.DARK, seg=6)
    for s in (-1, 1):
        p.lathe((s * r, 2.26, 0.1), [(0.012, 0), (0.016, 0.01), (0.011, 0.018), (0.026, 0.036), (0.02, 0.055), (0, 0.062)], "brass", F.BRASS, seg=7, rot=(0, 0, -90 * s))
        p.tube([(s * (HALF + 0.18), 2.22, 0.0), (s * (HALF + 0.18), 2.225, 0.07), (s * (HALF + 0.18), 2.245, 0.1)], 0.008, "brass", F.BRASS, seg=5)


@piece(floor=False)
def window_sash(p):
    """The lower sash, that slides: from y = 0, its middle at z = 0."""
    k, c = "painted", CREAM
    w, st = 0.37, 0.045
    for s in (-1, 1):
        p.box((s * (w - st / 2), 0.3, 0), (st, 0.6, 0.04), k, c, b=0.004)
        p.box((s * 0.18, 0.03, 0.028), (0.05, 0.022, 0.018), "brass", F.BRASS, b=0.004, skip="z")  # the lifts
    p.box((0, 0.035, 0), (2 * (w - st), 0.07, 0.04), k, c, b=0.004, skip="Xx")
    p.box((0, 0.58, 0), (2 * (w - st), 0.04, 0.04), k, c, b=0.004, skip="Xx")
    p.box((0, 0.315, 0), (0.022, 0.49, 0.032), k, c, b=0.004, skip="yY")
    p.box((0, 0.608, 0.005), (0.06, 0.016, 0.03), "brass", F.BRASS, b=0.004, skip="y")  # the catch


@piece(floor=False)
def banister(p):
    """A metre of railing round the stairwell."""
    p.box((0, 0.93, 0), (1.0, 0.05, 0.075), "wood", PANEL, b=0.015, skip="Xx", grain="u")
    p.box((0, 0.895, 0), (1.0, 0.025, 0.045), "wood", PANEL, b=0.003, skip="XxY", grain="u")
    p.box((0, 0.02, 0), (1.0, 0.04, 0.08), "wood", PANEL, b=0.004, skip="Xxy", grain="u")

    def post(q):
        q.lathe((-0.375, 0.04, 0), [(0.019, 0), (0.019, 0.14), (0.012, 0.16), (0.02, 0.2), (0.016, 0.42), (0.011, 0.6), (0.018, 0.64), (0.012, 0.67), (0.018, 0.71), (0.018, 0.85)], "wood", TRIM, seg=6, grain="v")
    start = len(p.faces)
    post(p)
    ids = list(range(start, len(p.faces)))
    for k in range(1, 4):
        p.again(ids, (0.25 * k, 0, 0))


@piece(floor=False)
def stair_step(p):
    """One step: the middle of its tread's top is the origin, you go up
    towards -z. Level boxes in what is under it."""
    p.box((0, -0.018, 0.012), (0.985, 0.036, 0.36), "wood", (112, 70, 42), b=0.012, skip="y", grain="u", gloss=0.7)
    p.box((0, -0.136, 0.168), (0.965, 0.212, 0.01), "wood", PANEL, b=0, skip="zyYXx", grain="u")
    for x, hide in ((0.485, "x"), (-0.485, "X")):
        p.box((x, -0.1, 0.0), (0.012, 0.13, 0.333), "wood", PANEL, b=0, skip="YZz" + hide, grain="u")


@piece(wall=True)
def front_door(p):
    """The way out: a heavy panelled door, a barred light, a letter box."""
    c = (84, 38, 24)
    for s in (-1, 1):
        p.box((s * 0.455, 1.09, 0.035), (0.09, 2.18, 0.07), "wood", PANEL, b=0.008, skip="zy", grain="v")
    p.box((0, 2.2, 0.035), (1.0, 0.12, 0.07), "wood", PANEL, b=0.008, skip="z")
    p.box((0, 2.275, 0.045), (1.0, 0.03, 0.09), "wood", PANEL, b=0.01, skip="z")
    w, h, t = 0.82, 2.12, 0.03
    p.box((0, h / 2, 0.006), (w, h, 0.012), "wood", c, b=0, skip="zXxyY", grain="v")
    for x in (-0.355, 0.355):
        p.box((x, h / 2, t / 2), (0.11, h, t), "wood", c, b=0.004, skip="zyY", grain="v")
    p.box((0, 0.54, t / 2), (0.08, 0.7, t), "wood", c, b=0.004, skip="zyY", grain="v")
    for y, r in ((0.12, 0.2), (0.98, 0.18), (2.06, 0.12)):
        p.box((0, y, t / 2), (0.6, r, t), "wood", c, b=0.004, skip="zXx", grain="u")
    for x in (-0.17, 0.17):
        p.box((x, 0.555, 0.016), (0.2, 0.61, 0.02), "wood", c, b=0.01, skip="z", grain="v")
    p.box((0, 1.24, 0.016), (0.54, 0.28, 0.02), "wood", c, b=0.01, skip="z", grain="u")
    p.box((0, 1.7, t / 2), (0.6, 0.54, t), "wood", c, b=0.004, skip="zXx", grain="u")
    p.box((0, 1.7, 0.031), (0.42, 0.4, 0.004), "picture", (30, 42, 62), b=0, skip="zXxYy", wear=0, draw=draw_night)
    for s in (-1, 1):
        p.box((s * 0.215, 1.7, 0.036), (0.025, 0.45, 0.016), "wood", PANEL, b=0.005, skip="z", grain="v")
        p.box((0, 1.7 + s * 0.205, 0.036), (0.41, 0.025, 0.016), "wood", PANEL, b=0.005, skip="zXx", grain="u")
    for x in (-0.1, 0.0, 0.1):
        p.tube([(x, 1.5, 0.045), (x, 1.9, 0.045)], 0.007, "metal", F.IRON, seg=5, rust=1.8)
    p.box((0, 0.98, 0.032), (0.24, 0.065, 0.006), "brass", F.BRASS, b=0.002, skip="z")
    p.box((0, 0.98, 0.036), (0.18, 0.03, 0.004), "brass", (120, 92, 44), b=0.001, skip="z")
    p.box((0.355, 1.03, 0.032), (0.055, 0.2, 0.006), "brass", F.BRASS, b=0.002, skip="z")
    p.lathe((0.355, 1.06, t), [(0.013, 0), (0.011, 0.03), (0.028, 0.042), (0.033, 0.056), (0.024, 0.07), (0, 0.075)], "brass", F.BRASS, seg=10, rot=(90, 0, 0))
    p.box((0.355, 0.985, 0.0355), (0.01, 0.026, 0.001), "plastic", F.BLACK, b=0, skip="z")
    p.box((0.3, 1.3, 0.04), (0.14, 0.07, 0.03), "metal", F.IRON, b=0.004, skip="z", rust=1.9)  # the bolt
    p.tube([(0.24, 1.3, 0.06), (0.43, 1.3, 0.06)], 0.011, "metal", F.GREY, seg=6, caps=True)
    for y in (0.3, 1.85):
        p.tube([(-0.41, y - 0.06, 0.034), (-0.41, y + 0.06, 0.034)], 0.011, "brass", F.BRASS, seg=6, caps=True)


def draw_night(s, rgb):
    """Blue frosted glass."""
    k = 0.75 + 0.4 * s.v / max(s.v.max(), 1e-6) + 0.09 * s.noise(0.012)
    return rgb * k[..., None]


# --- lamps -------------------------------------------------------------------------

@piece(floor=False)
def lamp_pendant(p):
    """Hangs from y = 0; the bulb (Level adds it) is 0.5 m down."""
    p.lathe((0, -0.022, 0), [(0.05, 0), (0.075, 0.008), (0.068, 0.018), (0.12, 0.022)], "plaster", PLASTER, seg=12)
    p.lathe((0, -0.05, 0), [(0.012, 0), (0.03, 0.012), (0.034, 0.03)], "brass", F.BRASS, seg=8)
    p.tube([(0, -0.045, 0), (0.002, -0.22, 0.001), (0, -0.37, 0)], 0.006, "rubber", (44, 32, 26), seg=5)
    p.lathe((0, -0.43, 0), [(0.026, 0), (0.028, 0.03), (0.018, 0.045), (0.012, 0.065)], "brass", F.BRASS, seg=8)
    prof = [(0.205, -0.545), (0.198, -0.535), (0.185, -0.51), (0.15, -0.472), (0.1, -0.44), (0.05, -0.418), (0.028, -0.405)]
    p.lathe((0, 0, 0), prof, "enamel", (58, 78, 62), seg=16)
    p.lathe((0, 0, 0), [(0.027, -0.41), (0.049, -0.422), (0.099, -0.444), (0.149, -0.476), (0.184, -0.513), (0.203, -0.543)][::1], "enamel", (176, 168, 146), seg=16)


@piece(floor=False)
def lamp_strip(p):
    """The kitchen's bare tube on its tray."""
    p.box((0, -0.02, 0), (1.02, 0.04, 0.1), "metal", (150, 148, 134), b=0.008, skip="Y", rust=2.2)
    p.box((0, -0.044, 0), (0.98, 0.01, 0.05), "metal", (150, 148, 134), b=0.003, skip="Y")
    for s in (-1, 1):
        p.box((s * 0.475, -0.065, 0), (0.03, 0.06, 0.045), "plastic", (150, 144, 122), b=0.006, skip="Y")


@piece(floor=False)
def lamp_station(p):
    """A trough for two tubes: its sides, and the frame of the diffuser."""
    c = (142, 142, 130)
    for s in (-1, 1):
        p.box((0, -0.035, s * 0.145), (1.26, 0.07, 0.03), "metal", c, b=0.006, skip="Y", rust=2.2)
        p.box((s * 0.615, -0.035, 0), (0.03, 0.07, 0.262), "metal", c, b=0.006, skip="YZz", rust=2.2)
    p.box((0, -0.02, 0), (1.21, 0.01, 0.27), "metal", c, b=0, skip="YXxZz")
    for x in (-0.3, 0, 0.3):
        p.box((x, -0.069, 0), (0.008, 0.008, 0.262), "metal", c, b=0, skip="YZz")


# --- Canal 9 -----------------------------------------------------------------------

@piece(wall=True)
def cove_base(p):
    """Black rubber, curling out onto the floor."""
    moulding(p, arc(0.0, 0.028, 0.03, 0.007, 0.006, 3) + [(0.098, 0.006), (0.102, 0.0)], "rubber", RUBBER)


@piece(wall=True, floor=False)
def bumper(p):
    """The wooden rail that keeps the trolleys off the paint."""
    p.box((0, 0, 0.026), (1.0, 0.13, 0.024), "wood", RAIL, b=0.007, grain="u", gloss=0.6)
    for x in (-0.25, 0.25):
        p.box((x, 0, 0.007), (0.05, 0.08, 0.014), "metal", F.IRON, b=0, skip="zZ")
        for y in (-0.03, 0.03):
            p.lathe((x, y, 0.038), [(0.007, 0), (0.006, 0.002), (0, 0.003)], "metal", F.GREY, seg=6, rot=(90, 0, 0))


@piece(wall=True, floor=False)
def ceiling_angle(p):
    """The steel angle the ceiling's grid rests on."""
    p.box((0, -0.018, 0.004), (1.0, 0.036, 0.008), "metal", (140, 140, 130), b=0.002, skip="zY", rust=3.0)
    p.box((0, -0.005, 0.014), (1.0, 0.008, 0.024), "metal", (140, 140, 130), b=0, skip="zY", rust=3.0)


@piece(floor=False)
def door_frame_steel(p):
    c = FRAME
    for s in (-1, 1):
        p.box((s * 0.485, LINTEL / 2, 0.01), (0.1, LINTEL, 0.06), "metal", c, b=0.005, skip="yY", rust=2.0)
        p.box((s * 0.51, LINTEL / 2, 0.044), (0.05, LINTEL, 0.01), "metal", c, b=0.003, skip="yYz", rust=2.0)
    p.box((0, LINTEL + 0.045, 0.01), (1.07, 0.09, 0.06), "metal", c, b=0.005, rust=2.0)
    p.box((0, LINTEL + 0.06, 0.044), (1.07, 0.05, 0.01), "metal", c, b=0.003, skip="z", rust=2.0)


@piece(wall=True)
def pilaster(p):
    """A pillar of the structure, showing in the corridor's wall."""
    w, d = 0.36, 0.09
    p.box((0, 0.55, d / 2), (w, 1.1, d), "block", (54, 80, 70), b=0.01, skip="zyY")
    p.box((0, 1.85, d / 2), (w, 1.5, d), "block", (158, 149, 122), b=0.01, skip="zyY")
    p.box((0, 1.1, d / 2 + 0.001), (w + 0.004, 0.04, d + 0.002), "block", (34, 44, 40), b=0.003, skip="zyY")
    p.box((0, 0.05, d / 2 + 0.003), (w + 0.012, 0.1, d + 0.006), "rubber", RUBBER, b=0.003, skip="zy")
    for x in (-w / 2, w / 2):  # steel guards on its corners
        p.box((x, 0.62, d - 0.012), (0.012, 1.0, 0.032), "metal", F.GREY, b=0.002, rough=0.3)


@piece(wall=True, floor=False)
def pipes(p):
    """Up under the ceiling (y from the floor)."""
    for y, z, r, c, kind in ((2.4, 0.1, 0.034, (118, 112, 96), "painted"), (2.31, 0.075, 0.018, (112, 60, 48), "painted"), (2.5, 0.07, 0.014, F.GREY, "metal")):
        p.tube([(-0.5, y, z), (0.5, y, z)], r, kind, c, seg=8)
    p.lathe((0.18, 2.4, 0.1), [(0.034, -0.05), (0.043, -0.045), (0.043, 0.045), (0.034, 0.05)], "metal", F.IRON, seg=8, rot=(0, 0, 90), rust=1.6)
    p.box((-0.3, 2.41, 0.008), (0.05, 0.26, 0.016), "metal", F.IRON, b=0.003, skip="z", rust=1.8)
    for y, r, z in ((2.4, 0.038, 0.1), (2.31, 0.022, 0.075), (2.5, 0.018, 0.07)):
        p.box((-0.3, y - r, z / 2 + r / 2), (0.03, 0.008, z + r), "metal", F.IRON, b=0, rust=1.8)
        p.box((-0.3, y, z + r), (0.03, 2 * r, 0.006), "metal", F.IRON, b=0, rust=1.8)


@piece(floor=False)
def vent(p):
    """An air diffuser in the ceiling, gone grey round its slats."""
    c = (136, 136, 124)
    p.box((0, -0.003, 0), (0.44, 0.004, 0.44), "plastic", (20, 20, 20), b=0, skip="YXxZz")
    for s in (-1, 1):
        p.box((0, -0.012, s * 0.24), (0.5, 0.024, 0.03), "metal", c, b=0.003, skip="Y", rust=2.6)
        p.box((s * 0.24, -0.012, 0), (0.03, 0.024, 0.45), "metal", c, b=0.003, skip="YZz", rust=2.6)
    for k, y in ((0.18, -0.018), (0.12, -0.022)):
        for s in (-1, 1):
            p.box((0, y, s * k), (2 * k + 0.03, 0.006, 0.034), "metal", c, b=0.001, rot=(s * -24, 0, 0), rust=2.6)
            p.box((s * k, y, 0), (0.034, 0.006, 2 * k + 0.03), "metal", c, b=0.001, rot=(0, 0, s * 24), rust=2.6)
    p.box((0, -0.026, 0), (0.12, 0.006, 0.12), "metal", c, b=0.001)


@piece(wall=True)
def dock_door(p):
    """The station's way out: a steel fire door with its panic bar."""
    c = (104, 112, 108)
    for s in (-1, 1):
        p.box((s * 0.46, 1.08, 0.04), (0.08, 2.16, 0.08), "metal", FRAME, b=0.006, skip="zy", rust=1.9)
    p.box((0, 2.2, 0.04), (1.0, 0.1, 0.08), "metal", FRAME, b=0.006, skip="z", rust=1.9)
    p.box((0, 1.08, 0.015), (0.84, 2.14, 0.03), "metal", c, b=0.003, skip="z", rust=1.8)
    p.box((0, 0.18, 0.032), (0.76, 0.3, 0.005), "metal", F.GREY, b=0.001, skip="z", rough=0.3, rust=2.2)
    p.box((0, 1.62, 0.034), (0.36, 0.5, 0.014), "metal", F.IRON, b=0.004, skip="z")
    p.box((0, 1.62, 0.0425), (0.3, 0.44, 0.003), "picture", F.GLASS, b=0, skip="zXxYy", draw=F.draw_wired, rough=0.15, wear=0)
    for s in (-1, 1):
        p.box((s * 0.34, 1.02, 0.055), (0.07, 0.12, 0.05), "metal", (120, 34, 28), b=0.006, skip="z")
    p.tube([(-0.32, 1.02, 0.085), (0.32, 1.02, 0.085)], 0.02, "metal", (150, 146, 134), seg=8, rough=0.28)
    for y in (0.35, 1.08, 1.85):
        p.box((-0.415, y, 0.036), (0.03, 0.13, 0.014), "metal", F.GREY, b=0.003, skip="z")
    p.box((0.2, 2.05, 0.055), (0.24, 0.07, 0.05), "metal", F.GREY, b=0.006, skip="z")  # the closer and its arm
    p.tube([(0.12, 2.09, 0.08), (-0.1, 2.12, 0.13), (-0.2, 2.17, 0.085)], 0.008, "metal", F.GREY, seg=5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=Path)
    ap.add_argument("--blend", type=Path)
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
    paint = Painter(SIZE, density, BuildingSwatch)
    for n, c in enumerate(c for p in pieces for c in p.charts):
        paint.paint(c, 5000 + n)
    colour, normal = paint.finish(ao)
    Image.fromarray(colour, "RGBA").save(F.TEX / "building.png")
    Image.fromarray(normal, "RGB").save(F.TEX / "building_n.png")
    path = F.MODELS / "building.glb"
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE",
                              export_animations=False, export_tangents=False, export_skins=False, export_apply=False)
    if a.preview or a.blend:
        m = F.show_material("building")
        for _p, ob in made:
            ob.data.materials.append(m)
    if a.preview:
        F.preview(made, a.preview, 330, cols=6, rows=4)
    if a.blend:
        x = 0.0
        for p, ob in made:  # laid out in a row to look at
            w = np.ptp(np.array(p.v)[:, 0])
            ob.location = (x + w / 2, 0, 0)
            x += w + 0.3
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(a.blend.resolve()), compress=True)


if __name__ == "__main__":
    main()
