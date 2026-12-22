"""The furniture and the props of both maps (the house and Canal 9),
modelled in Blender -> game/assets/models/furniture.glb, with one shared
texture for all of it: game/assets/textures/furniture.png (its alpha is
the roughness) and furniture_n.png (relief).

    python tools/gen_furniture_3d.py [--blend <file>] [--preview <dir>] [--only <piece,...>]

One mesh per piece, named as FurnitureKit (furniture_kit.gd) asks for it.
Pieces that stand or hang against a wall have their back at z = 0 and come
out towards +z; the rest are centred. The floor is y = 0. Runs (counters,
shelves) are made of modules one metre wide. --preview renders each piece.

Needs Blender as a Python module: pip install bpy pillow scipy
"""
import argparse
import logging
import math
from pathlib import Path

import bpy
import numpy as np
from PIL import Image, ImageDraw

from furniture_kit import DENSITY, Painter, Piece, pack, turn, uvs

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "game" / "assets" / "textures"
MODELS = ROOT / "game" / "assets" / "models"
SIZE = 2048

# --- colours (the same as the textures of gen_textures.py) ---
DARK = (70, 42, 26)
OAK = (122, 80, 45)
PINE = (150, 108, 64)
RED_WOOD = (92, 44, 27)
SOFA = (124, 58, 30)
LINEN = (182, 176, 156)
ENAMEL = (196, 190, 170)
CREAM = (186, 170, 130)
GREEN = (92, 112, 96)
STEEL = (84, 88, 92)
GREY = (118, 120, 116)
IRON = (46, 46, 50)
BLACK = (30, 30, 32)
BRASS = (172, 132, 58)
CARD = (140, 102, 66)
PAPER = (196, 186, 156)
LAMINATE = (170, 152, 112)
GLASS = (22, 26, 30)
QUILT = [(92, 108, 138), (150, 138, 112), (112, 50, 44), (66, 80, 106), (134, 108, 58)]
KID_QUILT = [(84, 118, 142), (176, 148, 66), (146, 66, 54), (170, 166, 146)]
BOOKS = [(110, 30, 28), (32, 44, 84), (42, 74, 50), (118, 88, 44), (72, 38, 62), (160, 150, 124), (48, 40, 36)]
TAPES = [(26, 26, 30), (34, 34, 38), (60, 60, 62), (150, 148, 138)]

PIECES = []


def piece(**kw):
    """Registers fn(p) as the piece of its name."""
    def deco(fn):
        PIECES.append((fn.__name__, kw, fn))
        return fn
    return deco


# --- common parts ---

def turned_leg(p, x, z, top, r=0.035, color=DARK, y=0.0):
    h = top - y
    p.lathe((x, y, z), [(r * 0.55, 0), (r * 0.8, h * 0.05), (r * 0.6, h * 0.12), (r * 0.95, h * 0.45), (r * 0.7, h * 0.62), (r * 1.15, h * 0.68), (r * 0.8, h * 0.72), (r * 1.1, h * 0.78), (r * 1.1, h)],
            "wood", color, seg=8, grain="v")


def four(p, x, z, make):
    """`make(p)` builds one corner's part at (x, z); the other three are
    copies of it."""
    start = len(p.faces)
    make(p)
    end = len(p.faces)
    for dx, dz in ((-2 * x, 0), (0, -2 * z), (-2 * x, -2 * z)):
        ids = list(range(start, end))
        p.again(ids, (dx, 0, dz))


def handle(p, x, y, z, w=0.1, color=BRASS, upright=False):
    """A bent pull on a front at depth z."""
    d = 0.022
    a = [(-w / 2, 0, 0), (-w / 2 + 0.012, 0, d), (w / 2 - 0.012, 0, d), (w / 2, 0, 0)]
    if upright:
        a = [(0, q[0], q[2]) for q in a]
    p.tube([(x + q[0], y + q[1], z + q[2]) for q in a], 0.005, "brass", color, seg=4)


def knob(p, x, y, z, r=0.016, color=BRASS):
    p.lathe((x, y, z), [(r * 0.5, 0), (r * 0.45, r * 0.7), (r, r * 1.2), (r * 0.8, r * 1.9), (0.0, r * 2.1)], "brass", color, seg=6, rot=(90, 0, 0))


def panel_door(p, x, y, z, w, h, kind="wood", color=OAK, frame=0.055, **opt):
    """A cabinet door on a front at depth z: a frame round a sunk panel."""
    t = 0.02
    p.box((x, y, z + 0.004), (w - 2 * frame + 0.004, h - 2 * frame + 0.004, 0.008), kind, color, b=0, skip="zXxYy", **opt)
    for s in (-1, 1):
        p.box((x + s * (w - frame) / 2, y, z + t / 2), (frame, h, t), kind, color, b=0.005, skip="z", **opt)
        p.box((x, y + s * (h - frame) / 2, z + t / 2), (w - 2 * frame, frame, t), kind, color, b=0.005, skip="zXx", **opt)


def drawer(p, x, y, z, w, h, kind="wood", color=OAK, pulls=1, **opt):
    p.box((x, y, z + 0.009), (w, h, 0.018), kind, color, b=0.006, skip="z", **opt)
    for k in range(pulls):
        handle(p, x + (k - (pulls - 1) / 2) * w * 0.5, y, z + 0.018)


# --- the house: seats and beds ---

def sofa(p, w, seats):
    cloth = dict(stripe=0.055)
    for x in (-w / 2 + 0.09, w / 2 - 0.09):
        for z in (-0.38, 0.38):
            p.lathe((x, 0, z), [(0.018, 0), (0.03, 0.05), (0.034, 0.09)], "wood", DARK, seg=6)
    p.box((0, 0.2, 0.0), (w - 0.06, 0.2, 0.86), "fabric", SOFA, b=0.02, stain=1, **cloth)
    p.box((0, 0.105, 0.436), (w - 0.1, 0.03, 0.012), "wood", DARK, b=0.004, skip="z")
    # The back, its rolled top, and the arms with their scrolls.
    p.box((0, 0.5, -0.36), (w - 0.1, 0.62, 0.17), "fabric", SOFA, b=0.03, skip="y", **cloth)
    p.tube([(-w / 2 + 0.06, 0.81, -0.37), (w / 2 - 0.06, 0.81, -0.37)], 0.075, "fabric", SOFA, seg=8, caps=True, stripe=0.05)
    for s in (-1, 1):
        x = s * (w / 2 - 0.09)
        p.box((x, 0.39, 0.02), (0.13, 0.36, 0.84), "fabric", SOFA, b=0.02, skip="y", **cloth)
        p.tube([(x, 0.58, -0.38), (x, 0.58, 0.42)], 0.082, "fabric", SOFA, seg=8, stripe=0.05)
        p.lathe((x, 0.58, 0.42), [(0.082, 0), (0.07, 0.012), (0.03, 0.016), (0.018, 0.026), (0.0, 0.028)], "wood", DARK, seg=8, rot=(90, 0, 0))
    inner = w - 0.33
    sw = inner / seats
    for k in range(seats):
        x = -inner / 2 + sw * (k + 0.5)
        sag = 0.012 if k == 1 else 0.0  # (the one in the middle is where they sat)
        p.cushion((x, 0.36 - sag, 0.08), (sw - 0.008, 0.15, 0.7), "fabric", SOFA, round_=0.05, puff=0.028 - sag, seg=(4, 2, 4), skip="y", stain=1, **cloth)
        p.cushion((x, 0.6, -0.225 + 0.01 * (k % 2)), (sw - 0.012, 0.38, 0.17), "fabric", SOFA, round_=0.06, puff=0.035, seg=(4, 3, 2), rot=(-9, 0, (k - 1) * 1.5 if seats > 1 else 0), skip="yz", **cloth)


@piece()
def sofa_3(p):
    sofa(p, 2.92, 3)
    p.cushion((-1.03, 0.6, 0.02), (0.4, 0.4, 0.13), "fabric", (126, 104, 52), round_=0.06, puff=0.05, seg=(4, 4, 2), rot=(-22, 24, 7))
    # A crocheted blanket thrown over the back.
    line = [(0.44, 0.02), (0.72, -0.13), (0.86, -0.27), (0.905, -0.37), (0.86, -0.462), (0.5, -0.468)]

    def throw(u, v):
        t = min(v, 0.9999) * (len(line) - 1)
        i = max(0, min(int(t), len(line) - 2))
        y, z = (np.array(line[i]) * (1 - t + i) + np.array(line[i + 1]) * (t - i))
        return (0.62 + (u - 0.5) * (0.74 + 0.1 * v) + 0.03 * v, y + 0.012 * math.sin(u * 9), z + 0.014 * math.sin(u * 14 + v * 3) + (0.03 if v < 0.3 else 0.0))
    p.sheet(throw, 6, 10, (0.75, 1.1), "quilt", LINEN, tones=KID_QUILT, patch=0.125)


@piece()
def sofa_1(p):
    sofa(p, 0.92, 1)
    p.sheet(lambda u, v: ((u - 0.5) * 0.36, 0.875 - 0.27 * (1 - v) ** 1.0 - 0.02 * v, -0.275 + 0.1 * (1 - v) - 0.09 * v + 0.004 * math.sin(u * 20)), 3, 4, (0.36, 0.3), "linen", LINEN)


def bedding(p, tones, seed):
    """The mattress, a pillow and a blanket hanging over the sides; the
    head at -z. Room to crawl in underneath: nothing below 0.24."""
    p.cushion((0, 0.42, 0.0), (0.82, 0.16, 1.78), "linen", LINEN, round_=0.05, puff=0.01, seg=(4, 2, 6), skip="")
    p.cushion((0.02, 0.545, -0.68), (0.62, 0.12, 0.36), "linen", (196, 190, 172), round_=0.055, puff=0.03, seg=(5, 2, 4), rot=(6, 4 * seed, 0), wave=0.006)
    w, drop = 0.86, 0.25

    def cover(u, v):
        s = (u - 0.5) * (w + 2 * drop)
        x = max(-w / 2, min(w / 2, s))
        over = abs(s) - abs(x)
        z = 0.86 - 1.3 * v
        lump = 0.022 * math.sin(z * 5 + seed) * math.cos(x * 5 + z * 2) + 0.012 * math.sin(z * 13 + x * 9 + seed)
        y = 0.525 + lump - (over if over > 0 else 0.03 * (abs(x) / w * 2) ** 4)
        ripple = 0.022 * math.sin(z * 19 + seed * 2 + (3 if s > 0 else 0)) * over / drop
        if v > 0.9:  # turned back at the top
            y += 0.02
        hem = 0.03 * math.sin(z * 7 + seed) * over / drop
        return (x + math.copysign(0.012 + ripple + 0.02 * over / drop, s) * (over > 0), max(y + hem, 0.27), z)
    p.sheet(cover, 14, 14, (w + 2 * drop, 1.3), "quilt", LINEN, tones=tones, patch=0.17)


@piece()
def bed_wood(p):
    for x in (-0.42, 0.42):
        p.box((x, 0.3, 0), (0.05, 0.13, 1.84), "wood", DARK, b=0.006, grain="u")
        p.lathe((x, 0, -0.91), [(0.03, 0), (0.036, 0.1), (0.036, 0.98), (0.026, 1.0), (0.044, 1.04), (0.03, 1.08), (0.0, 1.095)], "wood", DARK, seg=8, grain="v")
        p.lathe((x, 0, 0.91), [(0.03, 0), (0.036, 0.1), (0.036, 0.6), (0.026, 0.62), (0.044, 0.66), (0.03, 0.7), (0.0, 0.715)], "wood", DARK, seg=8, grain="v")
    p.box((0, 0.68, -0.91), (0.8, 0.5, 0.03), "wood", OAK, b=0.006, grain="u")
    p.box((0, 0.95, -0.91), (0.82, 0.08, 0.05), "wood", DARK, b=0.015)
    p.box((0, 0.45, 0.91), (0.8, 0.26, 0.03), "wood", OAK, b=0.006, grain="u")
    p.box((0, 0.6, 0.91), (0.82, 0.06, 0.05), "wood", DARK, b=0.015)
    slats(p)
    bedding(p, QUILT, 1)


def slats(p):
    start = len(p.faces)
    p.box((0, 0.325, -0.78), (0.8, 0.018, 0.09), "wood", PINE, b=0, skip="YXx")
    ids = list(range(start, len(p.faces)))
    for k in range(1, 9):
        p.again(ids, (0, 0, 0.195 * k))


@piece()
def bed_iron(p):
    c = (150, 148, 136)
    for z, top in ((-0.91, 0.98), (0.91, 0.66)):
        p.tube([(-0.42, 0, z), (-0.42, top - 0.1, z), (-0.36, top - 0.02, z), (-0.24, top, z), (0.24, top, z), (0.36, top - 0.02, z), (0.42, top - 0.1, z), (0.42, 0, z)], 0.019, "metal", c, seg=6, rust=1.7)
        p.tube([(-0.42, 0.4, z), (0.42, 0.4, z)], 0.012, "metal", c, seg=5, rust=1.7)
        for x in (-0.25, -0.125, 0, 0.125, 0.25):
            p.tube([(x, 0.4, z), (x, top - 0.004, z)], 0.008, "metal", c, seg=4, rust=1.7)
        for x in (-0.42, 0.42):
            p.lathe((x, top - 0.1, z), [(0.022, -0.03), (0.032, 0.0), (0.022, 0.03)], "brass", BRASS, seg=6)
    for x in (-0.41, 0.41):
        p.box((x, 0.31, 0), (0.03, 0.05, 1.8), "metal", c, b=0.004, rust=1.7)
    slats(p)
    bedding(p, KID_QUILT, -1)


# --- the house: tables ---

@piece()
def table_2(p):
    p.box((0, 0.765, 0), (1.92, 0.035, 0.92), "wood", OAK, b=0.012, grain="u", gloss=0.7)
    p.box((0, 0.745, 0), (1.86, 0.012, 0.86), "wood", DARK, b=0.004, skip="Y")
    for s in (-1, 1):
        p.box((0, 0.68, s * 0.36), (1.62, 0.12, 0.022), "wood", DARK, b=0.004, skip="YXx")
        p.box((s * 0.86, 0.68, 0), (0.022, 0.12, 0.64), "wood", DARK, b=0.004, skip="YZz")

    def leg(q):
        q.box((0.86, 0.68, 0.36), (0.075, 0.13, 0.075), "wood", DARK, b=0.006, skip="Y")
        turned_leg(q, 0.86, 0.36, 0.62, 0.036)
    four(p, 0.86, 0.36, leg)


@piece()
def table_1(p):
    """The playroom's: painted, a child's."""
    red, blue = (138, 58, 46), (74, 104, 128)
    p.box((0, 0.765, 0), (0.92, 0.035, 0.92), "painted", red, b=0.012)
    for s in (-1, 1):
        p.box((0, 0.69, s * 0.38), (0.72, 0.1, 0.02), "painted", blue, b=0.004, skip="YXx")
        p.box((s * 0.38, 0.69, 0), (0.02, 0.1, 0.72), "painted", blue, b=0.004, skip="YZz")
    four(p, 0.385, 0.385, lambda q: q.box((0.385, 0.374, 0.385), (0.06, 0.748, 0.06), "painted", (176, 146, 62), b=0.008, skip="Y"))


@piece()
def desk(p):
    """A writing desk: drawers under the top, open below (you hide there)."""
    p.box((0, 0.765, 0), (1.92, 0.035, 0.92), "wood", RED_WOOD, b=0.01, grain="u", gloss=0.75)
    p.box((0.05, 0.784, 0.02), (0.9, 0.004, 0.56), "leather", (46, 66, 48), b=0, skip="y")
    p.box((0, 0.675, -0.01), (1.8, 0.145, 0.84), "wood", RED_WOOD, b=0.006, skip="Y", grain="u")
    for x in (-0.6, 0, 0.6):
        drawer(p, x, 0.675, 0.41, 0.56, 0.115, color=RED_WOOD)
    four(p, 0.87, 0.385, lambda q: turned_leg(q, 0.87, 0.385, 0.6, 0.036, RED_WOOD))


@piece()
def desk_steel(p):
    """Canal 9's offices: grey steel, a vinyl top."""
    p.box((0, 0.765, 0), (1.92, 0.035, 0.92), "laminate", (122, 112, 92), b=0.006)
    p.box((0, 0.766, 0), (1.93, 0.02, 0.93), "metal", GREY, b=0.004, skip="Yy")
    p.box((0, 0.68, 0), (1.84, 0.13, 0.84), "metal", GREEN, b=0.006, skip="Y")
    for x in (-0.61, 0, 0.61):
        p.box((x, 0.68, 0.428), (0.57, 0.1, 0.016), "metal", GREEN, b=0.004, skip="z")
        p.box((x, 0.7, 0.44), (0.12, 0.016, 0.014), "metal", STEEL, b=0.003, skip="z")
    four(p, 0.88, 0.38, lambda q: q.box((0.88, 0.31, 0.38), (0.04, 0.62, 0.04), "metal", STEEL, b=0.005, skip="Y"))
    p.box((0, 0.1, -0.38), (1.72, 0.03, 0.02), "metal", STEEL, b=0.003, skip="Xx")


@piece()
def chair(p):
    """The seat's front towards +z, its back at -z."""
    p.cushion((0, 0.455, 0), (0.42, 0.035, 0.42), "wood", OAK, round_=0.017, puff=0.006, seg=(4, 2, 4), skip="")
    for x in (-0.17, 0.17):
        p.tube([(x, 0, 0.17), (x * 0.94, 0.44, 0.16)], (0.013, 0.02), "wood", DARK, seg=6)
        p.tube([(x * 1.06, 0, -0.21), (x, 0.44, -0.17), (x, 0.7, -0.185), (x * 0.96, 0.95, -0.225)], (0.013, 0.019, 0.017, 0.013), "wood", DARK, seg=6)
        p.tube([(x, 0.2, 0.165), (x, 0.22, -0.185)], 0.009, "wood", DARK, seg=4)
    p.tube([(-0.165, 0.26, 0.165), (0.165, 0.26, 0.165)], 0.009, "wood", DARK, seg=4)
    for y, z in ((0.88, -0.215), (0.75, -0.196), (0.62, -0.18)):
        p.sheet(lambda u, v: ((u - 0.5) * 0.33, y + (v - 0.5) * 0.065 + 0.012 * math.sin(u * math.pi), z - 0.02 * math.sin(u * math.pi)), 4, 1, (0.33, 0.065), "wood", OAK, both=True)


# --- the house: kitchen and bathroom (modules one metre wide) ---

DEEP = 0.66


def counter_body(p, kind="painted", color=CREAM, top=True):
    p.box((0, 0.48, DEEP / 2 - 0.02), (1.0, 0.76, DEEP - 0.06), kind, color, b=0.0, skip="yzY")
    p.box((0, 0.05, DEEP / 2 - 0.05), (0.99, 0.1, DEEP - 0.1), "plastic", BLACK, b=0, skip="yzYXx")
    if top:
        p.box((0, 0.895, DEEP / 2), (1.0, 0.04, DEEP), "laminate", LAMINATE, b=0.008, skip="z")
        p.box((0, 0.895, DEEP + 0.002), (1.0, 0.026, 0.006), "metal", GREY, b=0, skip="zXxy")
        p.box((0, 0.965, 0.01), (1.0, 0.1, 0.02), "laminate", LAMINATE, b=0.006, skip="zy")


FRONT = DEEP - 0.05


@piece(wall=True)
def counter_doors(p):
    counter_body(p)
    for s in (-1, 1):
        panel_door(p, s * 0.247, 0.48, FRONT, 0.48, 0.72, "painted", CREAM)
        handle(p, s * 0.06, 0.74, FRONT + 0.02, 0.09, upright=True)


@piece(wall=True)
def counter_drawers(p):
    counter_body(p)
    for y, h in ((0.77, 0.13), (0.6, 0.17), (0.41, 0.19), (0.2, 0.2)):
        drawer(p, -0.247, y, FRONT, 0.48, h, "painted", CREAM)
    panel_door(p, 0.247, 0.48, FRONT, 0.48, 0.72, "painted", CREAM)
    handle(p, 0.06, 0.74, FRONT + 0.02, 0.09, upright=True)


def basin(p, x, y, z, w, d, deep, kind, color, rim=0.03):
    """A sunk bowl with a rim round it, seen from above."""
    p.box((x, y - deep + 0.004, z), (w - 0.06, 0.008, d - 0.06), kind, color, b=0, skip="yXxZz")
    for s in (-1, 1):
        # (Seen from inside: thin walls.)
        p.box((x + s * (w / 2 - 0.015), y - deep / 2, z), (0.02, deep, d - 0.03), kind, color, b=0, skip="y" + ("X" if s > 0 else "x"))
        p.box((x, y - deep / 2, z + s * (d / 2 - 0.015)), (w - 0.03, deep, 0.02), kind, color, b=0, skip="y" + ("Z" if s > 0 else "z"))
        p.box((x + s * (w / 2 + rim / 2 - 0.005), y + 0.006, z), (rim, 0.014, d + 2 * rim - 0.01), kind, color, b=0.005, skip="y")
        p.box((x, y + 0.006, z + s * (d / 2 + rim / 2 - 0.005)), (w - 0.01, 0.013, rim), kind, color, b=0.005, skip="yXx")
    p.lathe((x, y - deep + 0.008, z), [(0.024, 0), (0.024, 0.003), (0.012, 0.001)], "metal", BLACK, seg=8)


def top_with_hole(p, y, x, z, w, d):
    """The worktop round a basin."""
    a, b = z - d / 2, z + d / 2
    for s in (-1, 1):
        l = 0.5 - (x * s + w / 2)
        p.box((s * (0.5 - l / 2), y, DEEP / 2), (l, 0.04, DEEP), "laminate", LAMINATE, b=0, skip="z")
    p.box((x, y, a / 2), (w, 0.04, a), "laminate", LAMINATE, b=0, skip="zXx")
    p.box((x, y, (b + DEEP) / 2), (w, 0.04, DEEP - b), "laminate", LAMINATE, b=0, skip="Xx")
    p.box((0, 0.965, 0.01), (1.0, 0.1, 0.02), "laminate", LAMINATE, b=0.006, skip="zy")


def tap(p, x, y, z, color=STEEL, reach=0.17, h=0.2):
    p.tube([(x, y, z), (x, y + h * 0.75, z), (x, y + h, z + reach * 0.35), (x, y + h * 0.92, z + reach * 0.8), (x, y + h * 0.75, z + reach)], 0.011, "metal", color, seg=6, rough=0.25, rust=2.9)
    for s in (-1, 1):
        p.lathe((x + s * 0.08, y, z), [(0.012, 0), (0.01, 0.03), (0.022, 0.035), (0.022, 0.05), (0.0, 0.055)], "metal", color, seg=6, rough=0.25)


@piece(wall=True)
def counter_sink(p):
    counter_body(p, top=False)
    top_with_hole(p, 0.895, 0, 0.34, 0.6, 0.4)
    basin(p, 0, 0.915, 0.34, 0.6, 0.4, 0.17, "metal", (120, 124, 124))
    tap(p, 0, 0.915, 0.085)
    for s in (-1, 1):
        panel_door(p, s * 0.247, 0.48, FRONT, 0.48, 0.72, "painted", CREAM)
        handle(p, s * 0.06, 0.74, FRONT + 0.02, 0.09, upright=True)
    # Plates nobody washed.
    for k in range(4):
        p.lathe((0.1 + 0.012 * k, 0.755 + k * 0.014, 0.36 - 0.01 * k), [(0.05, 0), (0.1, 0.012), (0.098, 0.015), (0.045, 0.004), (0, 0.004)], "enamel", CREAM, seg=9, fine=0.7)
    p.sheet(lambda u, v: (-0.32 + u * 0.16 + 0.004 * math.sin(v * 9), 0.92 - 0.3 * (1 - v) ** 1.0 if v < 0.75 else 0.92, DEEP + 0.034 + 0.006 * math.sin(u * 12) if v < 0.75 else DEEP + 0.034 - (v - 0.75) * 0.8), 5, 8, (0.16, 0.42), "linen", (150, 120, 108))


@piece(wall=True)
def stove(p):
    """A gas cooker, a pot left on it."""
    p.box((0, 0.48, 0.32), (0.8, 0.84, 0.6), "enamel", ENAMEL, b=0.012, skip="yz")
    p.box((0, 0.03, 0.31), (0.76, 0.06, 0.54), "plastic", BLACK, b=0, skip="yzY")
    p.box((0, 0.91, 0.32), (0.8, 0.025, 0.62), "enamel", ENAMEL, b=0.008, skip="yz")
    p.box((0, 0.925, 0.33), (0.7, 0.006, 0.5), "metal", IRON, b=0, skip="y", rust=1.6)
    p.box((0, 1.0, 0.03), (0.8, 0.16, 0.05), "enamel", ENAMEL, b=0.012, skip="zy")
    p.box((0.0, 1.02, 0.057), (0.14, 0.07, 0.004), "picture", (0, 0, 0), b=0, skip="zXxYy", draw=draw_clock_small, wear=0, dirt=0.3)
    start = len(p.faces)
    p.lathe((-0.18, 0.928, 0.2), [(0.05, 0), (0.05, 0.012), (0.035, 0.016), (0, 0.016)], "metal", BLACK, seg=8)
    for a in range(2):
        p.box((-0.18, 0.95, 0.2), (0.26, 0.008, 0.012), "metal", IRON, b=0, rot=(0, 90 * a + 45, 0), skip="y")
    p.lathe((-0.18, 0.944, 0.2), [(0.105, 0), (0.112, 0.006), (0.105, 0.012)], "metal", IRON, seg=8)
    ids = list(range(start, len(p.faces)))
    for d in ((0.36, 0, 0), (0, 0, 0.25), (0.36, 0, 0.25)):
        p.again(ids, d)
    p.box((0, 0.42, 0.632), (0.72, 0.5, 0.03), "enamel", ENAMEL, b=0.01, skip="z")
    p.box((0, 0.42, 0.648), (0.44, 0.24, 0.006), "glass", GLASS, b=0, skip="zXxYy")
    p.tube([(-0.3, 0.63, 0.64), (-0.3, 0.63, 0.685), (0.3, 0.63, 0.685), (0.3, 0.63, 0.64)], 0.01, "metal", STEEL, seg=6, rough=0.25)
    p.box((0, 0.11, 0.632), (0.72, 0.09, 0.02), "enamel", ENAMEL, b=0.006, skip="z")
    p.box((0, 0.79, 0.625), (0.76, 0.1, 0.02), "metal", GREY, b=0.004, skip="z")
    start = len(p.faces)
    p.lathe((-0.3, 0.79, 0.634), [(0.026, 0), (0.022, 0.02), (0.0, 0.021)], "plastic", BLACK, seg=8, rot=(90, 0, 0))
    p.box((-0.3, 0.79, 0.662), (0.008, 0.036, 0.014), "plastic", (150, 146, 134), b=0, skip="z")
    ids = list(range(start, len(p.faces)))
    for k in range(1, 5):
        p.again(ids, (0.15 * k, 0, 0))
    # A pot left on it.
    p.lathe((0.18, 0.957, 0.45), [(0.085, 0), (0.092, 0.01), (0.092, 0.11), (0.1, 0.115), (0.088, 0.112), (0.085, 0.03), (0, 0.03)], "enamel", (84, 34, 30), seg=12)
    p.tube([(0.18, 1.045, 0.54), (0.2, 1.055, 0.6), (0.23, 1.06, 0.7)], 0.01, "plastic", BLACK, seg=5)
    for s in (-1, 1):  # to the metre: narrow oiled gaps
        p.box((s * 0.45, 0.45, 0.28), (0.09, 0.9, 0.55), "painted", CREAM, b=0.004, skip="yz")


@piece(wall=True)
def wall_cabinet(p):
    p.box((0, 1.78, 0.155), (1.0, 0.66, 0.31), "painted", CREAM, b=0.004, skip="z")
    p.box((0, 2.12, 0.165), (1.0, 0.03, 0.34), "painted", CREAM, b=0.008, skip="z")
    for s in (-1, 1):
        panel_door(p, s * 0.247, 1.78, 0.31, 0.48, 0.63, "painted", CREAM)
        handle(p, s * 0.06, 1.56, 0.33, 0.09, upright=True)


@piece(wall=True)
def wall_shelf_kitchen(p):
    """An open plate rack where a cabinet would hang."""
    for y in (1.5, 1.85):
        p.box((0, y, 0.12), (0.94, 0.025, 0.24), "painted", CREAM, b=0.005, skip="z")
    for s in (-1, 1):
        p.box((s * 0.47, 1.72, 0.12), (0.025, 0.6, 0.24), "painted", CREAM, b=0.005, skip="z")
    p.tube([(-0.46, 1.6, 0.21), (0.46, 1.6, 0.21)], 0.006, "wood", PINE, seg=4)
    start = len(p.faces)
    p.lathe((-0.34, 1.63, 0.1), [(0.05, 0), (0.115, 0.014), (0.112, 0.02), (0.045, 0.006), (0, 0.006)], "enamel", ENAMEL, seg=10, rot=(78, 0, 0), fine=0.7)
    ids = list(range(start, len(p.faces)))
    for k in (1, 2, 3):
        p.again(ids, (0.15 * k + (0.04 if k == 3 else 0), 0, 0))
    for x, c in ((-0.36, (134, 60, 44)), (-0.24, (150, 130, 90)), (-0.12, (74, 90, 80)), (0.2, (160, 150, 124))):
        p.lathe((x, 1.863, 0.11), [(0.045, 0), (0.048, 0.01), (0.048, 0.1), (0.04, 0.108), (0.044, 0.112), (0.044, 0.128), (0.01, 0.132), (0.012, 0.148), (0, 0.15)], "enamel", c, seg=9)
    p.lathe((0.36, 1.863, 0.11), [(0.03, 0), (0.034, 0.07), (0.03, 0.072), (0.028, 0.01), (0, 0.01)], "enamel", CREAM, seg=8)


@piece(wall=True)
def hood(p):
    p.box((0, 1.62, 0.23), (0.8, 0.07, 0.46), "enamel", ENAMEL, b=0.008, skip="z")
    p.box((0, 1.583, 0.23), (0.66, 0.006, 0.36), "metal", IRON, b=0, skip="YzXx", rust=1.5)
    v = [(-0.38, 1.655, 0.44), (0.38, 1.655, 0.44), (0.13, 1.95, 0.24), (-0.13, 1.95, 0.24)]
    p.sheet(lambda a, b: tuple((np.array(v[0]) * (1 - a) + np.array(v[1]) * a) * (1 - b) + (np.array(v[3]) * (1 - a) + np.array(v[2]) * a) * b), 1, 1, (0.6, 0.36), "enamel", ENAMEL)
    for s in (-1, 1):
        q = [(s * 0.38, 1.655, 0.0), (s * 0.38, 1.655, 0.44), (s * 0.13, 1.95, 0.24), (s * 0.13, 1.95, 0.0)]
        if s > 0:
            q = [q[1], q[0], q[3], q[2]]
        p.sheet(lambda a, b, q=q: tuple((np.array(q[0]) * (1 - a) + np.array(q[1]) * a) * (1 - b) + (np.array(q[3]) * (1 - a) + np.array(q[2]) * a) * b), 1, 1, (0.4, 0.36), "enamel", ENAMEL)
    p.box((0, 2.28, 0.12), (0.26, 0.66, 0.24), "enamel", ENAMEL, b=0.006, skip="zyY")


@piece(wall=True)
def fridge(p):
    w, d = 0.72, 0.66
    p.box((0, 0.9, d / 2), (w, 1.7, d), "enamel", ENAMEL, b=0.03, skip="z")
    p.box((0, 0.045, d / 2), (w - 0.06, 0.09, d - 0.06), "plastic", BLACK, b=0, skip="yzY")
    p.cushion((0, 0.665, d + 0.025), (w - 0.01, 1.11, 0.06), "enamel", ENAMEL, round_=0.028, puff=0.006, seg=(4, 5, 2), skip="z")
    p.cushion((0, 1.485, d + 0.025), (w - 0.01, 0.49, 0.06), "enamel", ENAMEL, round_=0.028, puff=0.006, seg=(4, 3, 2), skip="z")
    for y, h in ((1.0, 0.36), (1.4, 0.24)):
        p.tube([(-0.29, y - h / 2, d + 0.05), (-0.29, y - h / 2 + 0.03, d + 0.095), (-0.29, y + h / 2 - 0.03, d + 0.095), (-0.29, y + h / 2, d + 0.05)], 0.013, "metal", STEEL, seg=6, rough=0.22)
    p.box((0.2, 1.63, d + 0.06), (0.16, 0.03, 0.01), "metal", STEEL, b=0.003, skip="z", rough=0.22)
    p.box((0.12, 1.15, d + 0.06), (0.15, 0.2, 0.002), "picture", PAPER, b=0, skip="z", rot=(0, 0, 4), draw=draw_child, wear=0, fine=1.5)
    p.box((-0.06, 0.93, d + 0.06), (0.1, 0.14, 0.002), "paper", PAPER, b=0, skip="z", rot=(0, 0, -6), lines=1, wear=0, fine=1.5)
    for x, y, c in ((0.12, 1.24, (150, 40, 34)), (-0.06, 0.99, (50, 80, 130))):
        p.lathe((x, y, d + 0.06), [(0.012, 0), (0.012, 0.008), (0, 0.01)], "plastic", c, seg=6, rot=(90, 0, 0))


@piece(wall=True)
def washer(p):
    w, d = 0.72, 0.66
    p.box((0, 0.45, d / 2), (w, 0.86, d), "enamel", ENAMEL, b=0.018, skip="yz")
    p.box((0, 0.785, d + 0.004), (w - 0.04, 0.13, 0.014), "plastic", (150, 146, 134), b=0.004, skip="z")
    p.lathe((0.0, 0.42, d - 0.002), [(0.21, 0), (0.215, 0.02), (0.195, 0.035), (0.165, 0.035), (0.155, 0.018)], "metal", GREY, seg=16, rot=(90, 0, 0), rough=0.25)
    p.lathe((0.0, 0.42, d + 0.012), [(0.158, 0), (0.12, 0.028), (0.06, 0.042), (0, 0.045)], "glass", GLASS, seg=16, rot=(90, 0, 0))
    p.box((0.2, 0.42, d + 0.035), (0.03, 0.09, 0.02), "plastic", BLACK, b=0.004, skip="z")
    p.lathe((0.22, 0.785, d + 0.01), [(0.038, 0), (0.033, 0.022), (0, 0.024)], "plastic", BLACK, seg=10, rot=(90, 0, 0))
    p.box((-0.22, 0.785, d + 0.012), (0.18, 0.08, 0.012), "plastic", (170, 164, 148), b=0.004, skip="z")
    for k in range(3):
        p.box((0.02 + 0.045 * k, 0.785, d + 0.014), (0.026, 0.026, 0.012), "plastic", BLACK, b=0.003, skip="z")
    # Folded sheets on top, for whoever was coming back for them.
    p.cushion((-0.1, 0.915, 0.32), (0.36, 0.07, 0.3), "linen", LINEN, round_=0.03, puff=0.01, seg=(3, 2, 3), skip="y", folds="h")
    p.cushion((-0.09, 0.975, 0.33), (0.33, 0.06, 0.28), "linen", (140, 116, 110), round_=0.028, puff=0.01, seg=(3, 2, 3), skip="y", folds="h")


@piece(wall=True)
def vanity(p):
    """A pedestal basin, its tiles gone grey."""
    prof = [(0.12, 0), (0.125, 0.03), (0.085, 0.1), (0.075, 0.45), (0.1, 0.62), (0.12, 0.68)]
    p.lathe((0, 0, 0.27), prof, "enamel", ENAMEL, seg=12, squash=0.85)
    bowl = [(0.1, 0.62), (0.2, 0.68), (0.29, 0.77), (0.31, 0.83), (0.318, 0.85), (0.305, 0.862), (0.27, 0.856), (0.24, 0.81), (0.15, 0.74), (0.02, 0.725), (0, 0.725)]
    p.lathe((0, 0, 0.29), bowl, "enamel", ENAMEL, seg=18, squash=0.78)
    p.box((0, 0.83, 0.05), (0.56, 0.06, 0.1), "enamel", ENAMEL, b=0.015, skip="z")
    tap(p, 0, 0.86, 0.06, BRASS, 0.13, 0.13)
    p.box((0.2, 0.872, 0.06), (0.07, 0.022, 0.045), "plastic", (170, 150, 120), b=0.008, skip="y")


@piece(wall=True)
def wall_mirror(p):
    """An oval mirror, cracked: it shows the dark."""
    p.lathe((0, 1.55, 0.0), [(0.2, 0.0), (0.24, 0.012), (0.232, 0.03), (0.2, 0.03), (0.194, 0.014)], "wood", DARK, seg=20, rot=(90, 0, 0), squash=1.4)
    p.lathe((0, 1.55, 0.002), [(0.198, 0), (0.198, 0.012)], "picture", (60, 70, 74), seg=20, rot=(90, 0, 0), squash=1.4, caps="Y", draw=draw_mirror, rough=0.12, wear=0)


@piece(wall=True)
def toilet(p):
    p.lathe((0, 0, 0.42), [(0.12, 0), (0.125, 0.03), (0.095, 0.1), (0.1, 0.2), (0.17, 0.32), (0.195, 0.39)], "enamel", ENAMEL, seg=14, squash=1.25)
    p.lathe((0, 0.39, 0.42), [(0.195, 0), (0.2, 0.012), (0.14, 0.012), (0.12, -0.05), (0.05, -0.14), (0, -0.145)], "enamel", ENAMEL, seg=14, squash=1.25)
    p.lathe((0, 0.404, 0.42), [(0.198, 0), (0.202, 0.014), (0.165, 0.022), (0.13, 0.014), (0.125, 0.0)], "wood", DARK, seg=14, squash=1.25)
    p.box((0, 0.3, 0.17), (0.2, 0.2, 0.2), "enamel", ENAMEL, b=0.03, skip="z")
    p.box((0, 0.57, 0.105), (0.42, 0.32, 0.19), "enamel", ENAMEL, b=0.03, skip="z")
    p.box((0, 0.745, 0.107), (0.44, 0.035, 0.205), "enamel", ENAMEL, b=0.014, skip="z")
    # The lid up against the tank.
    p.cushion((0, 0.6, 0.235), (0.37, 0.42, 0.024), "wood", DARK, round_=0.012, puff=0.004, seg=(4, 4, 2), rot=(-8, 0, 0))
    p.tube([(-0.15, 0.68, 0.2), (-0.15, 0.68, 0.225), (-0.08, 0.665, 0.23)], 0.008, "metal", STEEL, seg=5, rough=0.25)
    p.lathe((0.36, 0.7, 0.06), [(0.05, -0.055), (0.05, 0.055), (0.018, 0.055), (0.018, 0.03)], "paper", (190, 184, 168), seg=9, rot=(0, 0, 90))


@piece()
def bath(p):
    """Clawfoot, the taps at -z."""
    prof = [(0.2, 0.62, 0.15), (0.32, 0.76, 0.2), (0.39, 0.86, 0.36), (0.41, 0.89, 0.57), (0.44, 0.93, 0.6), (0.455, 0.945, 0.62), (0.43, 0.915, 0.635), (0.385, 0.865, 0.61),
            (0.36, 0.83, 0.4), (0.345, 0.8, 0.33)]

    def side(u, v):
        t = min(v, 0.9999) * (len(prof) - 1)
        i = int(t)
        rx, rz, y = np.array(prof[i]) * (1 - t + i) + np.array(prof[min(i + 1, len(prof) - 1)]) * (t - i)
        a = u * 2 * math.pi
        k = 0.42  # a squarer oval
        f = lambda c: math.copysign(abs(c) ** (2 / (2 + k * 3)), c)
        return (f(math.sin(a)) * rx, y, f(math.cos(a)) * rz)
    p.sheet(side, 22, len(prof) - 1, (4.0, 1.05), "enamel", ENAMEL)
    p.lathe((0, 0.36, 0), [(0.352, -0.001), (0.352, 0)], "glass", (34, 40, 34), seg=22, squash=2.3, caps="Y")  # left standing
    p.lathe((0, 0.152, 0), [(0.2, 0), (0.2, 0.001)], "enamel", ENAMEL, seg=16, squash=3.0, caps="y")

    for sx in (-1, 1):
        for sz in (-1, 1):
            p.tube([(sx * 0.24, 0.2, sz * 0.6), (sx * 0.33, 0.14, sz * 0.66), (sx * 0.31, 0.06, sz * 0.65), (sx * 0.34, 0.02, sz * 0.67)], (0.03, 0.04, 0.022, 0.034), "brass", BRASS, seg=6, caps=True)
    p.tube([(0, 0.02, -0.945), (0, 0.72, -0.945), (0, 0.78, -0.92), (0, 0.76, -0.84), (0, 0.71, -0.82)], 0.013, "brass", BRASS, seg=6)
    for s in (-1, 1):
        p.tube([(0, 0.7, -0.945), (s * 0.08, 0.7, -0.93)], 0.009, "brass", BRASS, seg=4)
        p.lathe((s * 0.09, 0.69, -0.93), [(0.022, 0), (0.024, 0.012), (0.01, 0.026), (0, 0.027)], "brass", BRASS, seg=6)


# --- the house: storage ---

@piece(wall=True)
def wardrobe(p):
    """Seen from inside too (you hide in it): no faces look inwards."""
    w, d = 0.92, 0.92
    p.box((0, 1.0, d / 2 - 0.02), (w - 0.04, 1.84, d - 0.04), "wood", RED_WOOD, b=0.004, skip="yz", grain="v")
    p.box((0, 0.06, d / 2), (w, 0.12, d), "wood", DARK, b=0.012, skip="yYz")
    p.box((0, 1.94, d / 2 + 0.005), (w + 0.02, 0.07, d + 0.02), "wood", DARK, b=0.02, skip="yz")
    p.box((0, 1.99, d / 2 + 0.01), (w + 0.07, 0.035, d + 0.045), "wood", DARK, b=0.014, skip="z")
    z = d - 0.04
    for s in (-1, 1):
        x = s * 0.216
        # Two panels a door, the upper one arched, and a full-length crack.
        p.box((x, 0.98, z + 0.006), (0.418, 1.7, 0.012), "wood", RED_WOOD, b=0.004, skip="z", grain="v")
        for y, h in ((0.5, 0.62), (1.34, 0.9)):
            for t in (-1, 1):
                p.box((x + t * 0.15, y, z + 0.018), (0.022, h, 0.014), "wood", DARK, b=0.005, skip="z", grain="v")
                p.box((x, y + t * h / 2, z + 0.018), (0.322, 0.022, 0.014), "wood", DARK, b=0.005, skip="z", grain="u")
            p.box((x, y, z + 0.0145), (0.23, h - 0.1, 0.006), "wood", OAK, b=0.002, skip="z", grain="v")
        p.box((s * 0.03, 1.02, z + 0.014), (0.022, 0.1, 0.006), "brass", BRASS, b=0.002, skip="z")
        knob(p, s * 0.03, 1.04, z + 0.014, 0.013)
    p.cushion((0.08, 2.08, 0.36), (0.56, 0.16, 0.4), "leather", (78, 50, 34), round_=0.03, puff=0.006, seg=(3, 2, 3), rot=(0, 8, 0), skip="y")  # a suitcase, not taken
    p.tube([(0.03, 2.08, 0.575), (0.05, 2.08, 0.605), (0.15, 2.08, 0.59), (0.17, 2.08, 0.555)], 0.009, "leather", BLACK, seg=4)


SHELF_Y = (0.09, 0.45, 0.81, 1.17, 1.53)


def shelf_frame(p, d, kind, color, back=True, **opt):
    for s in (-1, 1):
        p.box((s * 0.485, 1.0, d / 2), (0.03, 2.0, d), kind, color, b=0.004, skip="yz", **opt)
    if back:
        p.box((0, 1.0, 0.006), (0.96, 1.96, 0.012), kind, tuple(int(c * 0.6) for c in color), b=0, skip="zyYXx", **opt)
    p.box((0, 1.985, d / 2 + 0.008), (1.0, 0.035, d + 0.016), kind, color, b=0.008, skip="z", **opt)
    for y in SHELF_Y:
        p.box((0, y - 0.011, d / 2 - 0.004), (0.945, 0.022, d - 0.01), kind, color, b=0.003, skip="zXx", **opt)


def book_row(p, rng, y, d, room, x0=-0.465, x1=0.465, kind=None):
    """Books in blocks of a height each; some gone, some fallen."""
    kind = kind or dict(tones=BOOKS)
    x = x0
    while x < x1 - 0.05:
        w = min(rng.uniform(0.08, 0.24), x1 - x)
        r = rng.random()
        h = rng.uniform(0.62, 0.92) * room
        dep = d * rng.uniform(0.62, 0.86)
        if r < 0.12:
            x += w * 0.6  # a gap
            continue
        if r < 0.24 and w > 0.12:  # a pile lying down
            hh = rng.uniform(0.06, 0.13)
            p.box((x + w / 2, y + hh / 2, d - dep / 2 - 0.03), (w - 0.01, hh, dep), "books", (0, 0, 0), b=0, skip="yz", rot=(0, rng.uniform(-8, 8), 0), wear=0, dirt=0.3, **dict(kind, label=0))
        else:
            z = d - dep / 2 - rng.uniform(0.02, 0.06)
            p.box((x + w / 2, y + h / 2, z), (w - 0.003, h, dep), "books", (0, 0, 0), b=0, skip="yzYXx", wear=0, dirt=0.3, **kind)
            p.box((x + w / 2, y + h / 2 - 0.001, z), (w - 0.003, h, dep - 0.002), "paper", (150, 138, 108), b=0, skip="yzZ", wear=0, fine=0.5)
        x += w


@piece(wall=True)
def bookcase_a(p):
    shelf_frame(p, 0.48, "wood", DARK)
    rng = np.random.default_rng(3)
    for y in SHELF_Y:
        book_row(p, rng, y, 0.48, 0.3)


@piece(wall=True)
def bookcase_b(p):
    shelf_frame(p, 0.48, "wood", DARK)
    rng = np.random.default_rng(8)
    book_row(p, rng, SHELF_Y[0], 0.48, 0.3)
    book_row(p, rng, SHELF_Y[1], 0.48, 0.3, -0.465, 0.1)
    book_row(p, rng, SHELF_Y[2], 0.48, 0.3, -0.1, 0.465)
    book_row(p, rng, SHELF_Y[3], 0.48, 0.3, -0.465, 0.2)
    # A globe, a mantel clock, a china dog.
    globe(p, 0.28, SHELF_Y[1], 0.32)
    p.box((-0.3, SHELF_Y[2] + 0.1, 0.32), (0.2, 0.2, 0.1), "wood", RED_WOOD, b=0.03, skip="y", gloss=0.8)
    p.box((-0.3, SHELF_Y[2] + 0.11, 0.372), (0.13, 0.13, 0.004), "picture", CREAM, b=0, skip="zXxYy", draw=draw_clock, wear=0, fine=1.5)
    dog(p, 0.34, SHELF_Y[3], 0.32)
    p.box((-0.1, SHELF_Y[4] + 0.09, 0.3), (0.6, 0.18, 0.26), "cardboard", CARD, b=0.004, skip="y")
    p.lathe((0.34, SHELF_Y[4], 0.32), [(0.05, 0), (0.07, 0.08), (0.03, 0.17), (0.035, 0.2), (0.028, 0.2), (0.022, 0.16)], "enamel", (60, 78, 92), seg=10)


def globe(p, x, y, z):
    p.lathe((x, y, z), [(0.07, 0), (0.07, 0.012), (0.015, 0.02), (0.012, 0.06)], "wood", DARK, seg=10)
    p.lathe((x, y + 0.155, z), [(0.095 * math.cos(a), 0.095 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 8)], "picture", (70, 90, 96), seg=12, rot=(0, 0, 20), draw=draw_globe, wear=0)


def dog(p, x, y, z):
    c = (176, 168, 146)
    p.lathe((x, y, z), [(0.055, 0), (0.058, 0.02), (0.045, 0.1), (0.03, 0.14)], "enamel", c, seg=8)
    p.cushion((x, y + 0.17, z + 0.012), (0.075, 0.07, 0.085), "enamel", c, round_=0.034, puff=0, seg=(2, 2, 2))
    p.cushion((x, y + 0.155, z + 0.06), (0.035, 0.03, 0.04), "enamel", c, round_=0.014, puff=0, seg=(2, 2, 2))
    for s in (-1, 1):
        p.cushion((x + s * 0.044, y + 0.165, z + 0.005), (0.018, 0.07, 0.04), "enamel", (96, 58, 38), round_=0.008, puff=0, seg=(2, 2, 2))


def jars(p, rng, y, d, x0=-0.42, x1=0.42):
    """Preserves, tins and boxes."""
    x = x0
    while x < x1:
        r = rng.random()
        z = rng.uniform(0.14, d - 0.09)
        if r < 0.45:
            c = [(96, 40, 26), (104, 84, 34), (58, 66, 34), (70, 36, 44)][rng.integers(4)]
            h = rng.uniform(0.13, 0.19)
            p.lathe((x, y, z), [(0.048, 0), (0.05, h - 0.035), (0.04, h - 0.02), (0.042, h), (0, h + 0.003)], "enamel", c, seg=7)
            x += 0.115
        elif r < 0.75:
            c = [(130, 44, 36), (52, 76, 104), (150, 132, 70), (110, 110, 104)][rng.integers(4)]
            p.lathe((x, y, z), [(0.038, 0), (0.038, 0.115), (0, 0.113)], "metal", c, seg=7, rust=1.6)
            if rng.random() < 0.5:
                p.lathe((x + 0.004, y + 0.115, z), [(0.038, 0), (0.038, 0.115), (0, 0.113)], "metal", c, seg=7, rust=1.6)
            x += 0.095
        elif r < 0.9:
            c = [(150, 126, 80), (120, 60, 46), (84, 100, 92)][rng.integers(3)]
            p.box((x + 0.05, y + 0.12, z), (0.14, 0.24, 0.07), "cardboard", c, b=0.002, skip="y", rot=(0, rng.uniform(-14, 14), 0))
            x += 0.18
        else:
            x += 0.12


@piece(wall=True)
def pantry_shelf(p):
    shelf_frame(p, 0.48, "wood", PINE, gloss=0.2)
    rng = np.random.default_rng(12)
    for y in SHELF_Y[1:]:
        jars(p, rng, y, 0.48)
    # Sacks on the bottom.
    p.cushion((-0.22, 0.24, 0.22), (0.34, 0.3, 0.28), "linen", (150, 126, 90), round_=0.12, puff=0.02, seg=(4, 4, 4), wave=0.012, skip="y")
    p.cushion((0.18, 0.2, 0.22), (0.36, 0.23, 0.28), "linen", (138, 118, 88), round_=0.1, puff=0.02, seg=(4, 4, 4), wave=0.014, skip="y")


TAPE = dict(tones=TAPES, thick=(3, 5), label=0.85, label_h=0.32, ink=(172, 166, 148))


@piece(wall=True)
def tape_shelf_a(p):
    steel_shelf(p, 21)


@piece(wall=True)
def tape_shelf_b(p):
    steel_shelf(p, 34, reels=True)


def steel_shelf(p, seed, reels=False):
    shelf_frame(p, 0.48, "metal", STEEL)
    rng = np.random.default_rng(seed)
    for k, y in enumerate(SHELF_Y):
        if reels and k in (1, 3):
            for x in (-0.3, 0.02, 0.3):  # one-inch masters in their cans
                h = 0.042 * int(rng.integers(2, 6))
                p.lathe((x, y, 0.3), [(0.138, 0), (0.138, h)], "metal", GREY, seg=12, caps="Y", rust=2.0, ribs=0.042)
        else:
            book_row(p, rng, y, 0.48, 0.27, kind=TAPE)
        p.box((0, y - 0.011, 0.483), (0.3, 0.02, 0.002), "paper", PAPER, b=0, skip="zXxYy", lines=1, wear=0)


@piece(wall=True)
def office_shelf(p):
    shelf_frame(p, 0.48, "metal", STEEL)
    rng = np.random.default_rng(5)
    binders = dict(tones=[(40, 44, 50), (96, 40, 34), (48, 70, 62), (120, 112, 92)], thick=(7, 10), label=1.0, label_h=0.3, ink=(178, 172, 150))
    for k, y in enumerate(SHELF_Y):
        if k == 2:
            p.box((-0.2, y + 0.13, 0.28), (0.4, 0.26, 0.32), "cardboard", CARD, b=0.004, skip="y")
            p.box((-0.2, y + 0.16, 0.442), (0.16, 0.07, 0.002), "paper", PAPER, b=0, skip="zXxYy", lines=1, wear=0)
            book_row(p, rng, y, 0.48, 0.3, 0.04, 0.465, kind=binders)
        else:
            book_row(p, rng, y, 0.48, 0.3, kind=binders)


@piece(wall=True)
def sideboard(p):
    """Two metres: under the good china."""
    d = 0.6
    p.box((0, 0.5, d / 2), (1.88, 0.68, d - 0.02), "wood", RED_WOOD, b=0.004, skip="yYz", grain="u")
    p.box((0, 0.86, d / 2 + 0.01), (1.92, 0.04, d + 0.02), "wood", OAK, b=0.012, skip="z", gloss=0.75)
    p.box((0, 0.16, d / 2 + 0.002), (1.9, 0.03, d), "wood", DARK, b=0.01, skip="z")
    for x in (-0.88, 0.88):
        for z in (0.06, d - 0.05):
            turned_leg(p, x, z, 0.15, 0.03)
    for x in (-0.7, 0.7):
        panel_door(p, x, 0.49, d - 0.01, 0.44, 0.6, color=RED_WOOD)
        knob(p, x - math.copysign(0.18, x), 0.52, d + 0.01)
    for y in (0.29, 0.49, 0.69):
        drawer(p, 0, y, d - 0.01, 0.9, 0.18, color=RED_WOOD, pulls=2)
    p.sheet(lambda u, v: ((u - 0.5) * 0.9, 0.883 if v > 0.2 else 0.883 - (0.2 - v) * 0.6, 0.1 + (1 - v) * (d - 0.07) / 0.8 if v > 0.2 else d + 0.026), 2, 10, (0.9, 0.55), "linen", LINEN)
    candle(p, -0.32, 0.884, 0.24)
    candle(p, 0.32, 0.884, 0.24)
    p.lathe((0, 0.884, 0.24), [(0.05, 0), (0.05, 0.01), (0.02, 0.03), (0.16, 0.09), (0.165, 0.1), (0.14, 0.09), (0.0, 0.05)], "enamel", (70, 86, 98), seg=14)


def candle(p, x, y, z):
    p.lathe((x, y, z), [(0.05, 0), (0.045, 0.012), (0.012, 0.025), (0.018, 0.09), (0.01, 0.12), (0.024, 0.14), (0.024, 0.15), (0.011, 0.15), (0.011, 0.21), (0.006, 0.225), (0, 0.226)], "brass", BRASS, seg=8)


@piece(wall=True)
def tv_stand(p):
    """0.5 high (Level.TV_STAND_HEIGHT): the set stands on it, a VCR and a
    few tapes on its shelf."""
    d = 0.9
    p.box((0, 0.48, d / 2), (0.92, 0.04, d), "wood", RED_WOOD, b=0.01, skip="z", gloss=0.7)
    for s in (-1, 1):
        p.box((s * 0.44, 0.27, d / 2 - 0.01), (0.025, 0.38, d - 0.04), "wood", RED_WOOD, b=0.004, skip="zY", grain="u")
        for z in (0.06, d - 0.06):
            p.tube([(s * 0.42, 0.1, z), (s * 0.44, 0.0, z + (0.015 if z > 0.3 else 0))], (0.022, 0.012), "wood", DARK, seg=6)
    p.box((0, 0.1, d / 2 - 0.01), (0.88, 0.022, d - 0.04), "wood", RED_WOOD, b=0.004, skip="z")
    p.box((0, 0.27, 0.02), (0.86, 0.36, 0.012), "wood", DARK, b=0, skip="zXxYy")
    # The VCR (its clock is a light: Level) and the cases beside it.
    p.box((-0.12, 0.16, d - 0.21), (0.42, 0.095, 0.3), "plastic", BLACK, b=0.006, skip="y")
    p.box((-0.18, 0.175, d - 0.058), (0.2, 0.03, 0.004), "plastic", (12, 12, 14), b=0, skip="zXxYy", rough=0.2)
    for k in range(4):
        p.box((-0.02 + k * 0.026, 0.14, d - 0.057), (0.018, 0.012, 0.006), "plastic", (120, 118, 110), b=0, skip="z")
    p.box((0.27, 0.215, d - 0.16), (0.2, 0.2, 0.11), "books", (0, 0, 0), b=0, skip="yz", **TAPE)
    p.box((-0.1, 0.225, d - 0.2), (0.19, 0.027, 0.105), "plastic", (26, 26, 28), b=0.003, skip="y", rot=(0, 12, 0))


@piece()
def box_taped(p):
    p.box((0, 0.25, 0), (0.62, 0.5, 0.5), "cardboard", CARD, b=0.006, skip="y")
    p.box((0, 0.5015, 0), (0.622, 0.003, 0.07), "paper", (170, 148, 100), b=0, skip="y", wear=0)
    p.box((0, 0.44, 0.2515), (0.07, 0.12, 0.002), "paper", (170, 148, 100), b=0, skip="zy", wear=0)
    p.box((0.16, 0.26, 0.2515), (0.2, 0.12, 0.002), "paper", PAPER, b=0, skip="z", lines=1, wear=0, rot=(0, 0, -3))


@piece()
def box_open(p):
    """Its flaps up, what they were packing still in it."""
    w, h, d = 0.6, 0.44, 0.48
    for s in (-1, 1):
        p.box((s * w / 2, h / 2, 0), (0.008, h, d), "cardboard", CARD, b=0, skip="y")
        p.box((0, h / 2, s * d / 2), (w, h, 0.008), "cardboard", CARD, b=0, skip="y")
        with p.at((s * w / 2, h, 0), (0, 0, -s * 42)):
            p.box((0, 0.1, 0), (0.006, 0.2, d - 0.01), "cardboard", CARD, b=0, skip="y")
        with p.at((0, h, s * d / 2), (s * 55, 0, 0)):
            p.box((0, 0.1, 0), (w - 0.01, 0.2, 0.006), "cardboard", CARD, b=0, skip="y")
    p.box((0, 0.27, 0), (w - 0.01, 0.01, d - 0.01), "linen", (120, 104, 82), b=0, skip="yXxZz")
    p.cushion((-0.12, 0.34, 0.03), (0.3, 0.16, 0.36), "linen", (110, 60, 52), round_=0.07, puff=0.02, seg=(4, 2, 4), wave=0.014, skip="y")
    p.box((0.17, 0.36, 0.02), (0.05, 0.24, 0.2), "books", (0, 0, 0), b=0, skip="y", rot=(0, 5, -9), tones=BOOKS, wear=0)
    p.box((0.1, 0.4, -0.12), (0.22, 0.28, 0.018), "wood", DARK, b=0.004, rot=(-14, 8, 4))
    p.box((0.1, 0.402, -0.106), (0.16, 0.21, 0.004), "picture", PAPER, b=0, skip="zXxYy", rot=(-14, 8, 4), draw=draw_portrait, wear=0, fine=1.5)


@piece()
def box_small(p):
    p.box((0, 0.17, 0), (0.42, 0.34, 0.36), "cardboard", (128, 96, 64), b=0.006, skip="y")
    p.box((0, 0.3415, 0), (0.06, 0.003, 0.362), "paper", (170, 148, 100), b=0, skip="y", wear=0)
    p.box((-0.08, 0.17, 0.1815), (0.16, 0.09, 0.002), "paper", PAPER, b=0, skip="z", lines=1, wear=0)


@piece()
def toy_box(p):
    """A painted chest, its lid open, and what lives in it."""
    a, b_, c = (76, 108, 130), (168, 140, 62), (140, 58, 46)
    p.box((0, 0.22, 0), (0.7, 0.4, 0.46), "painted", a, b=0.01, skip="yY")
    p.box((0, 0.36, 0), (0.67, 0.008, 0.43), "linen", (60, 48, 40), b=0, skip="yXxZz")
    for s in (-1, 1):
        p.box((s * 0.345, 0.43, 0), (0.03, 0.03, 0.48), "painted", b_, b=0.006)
        p.box((0, 0.43, s * 0.225), (0.66, 0.03, 0.03), "painted", b_, b=0.006, skip="Xx")
        p.box((s * 0.3, 0.04, 0), (0.08, 0.08, 0.48), "painted", b_, b=0.01, skip="y")
    p.box((0, 0.64, -0.27), (0.74, 0.44, 0.03), "painted", a, b=0.01, rot=(-12, 0, 0))
    for k, col in enumerate((c, b_, (90, 120, 84))):  # letters, worn off
        p.box((-0.18 + 0.18 * k, 0.24, 0.232), (0.11, 0.13, 0.006), "painted", col, b=0.002, skip="z", rot=(0, 0, 6 - 7 * k))
    p.lathe((-0.17, 0.42, 0.05), [(0.11 * math.cos(t), 0.11 * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 8)], "leather", c, seg=12)
    p.box((0.12, 0.43, 0.06), (0.1, 0.1, 0.1), "painted", b_, b=0.008, rot=(10, 30, 12))
    p.box((0.2, 0.41, -0.08), (0.1, 0.1, 0.1), "painted", (88, 116, 82), b=0.008, rot=(-14, 12, 30))
    # A wooden duck looking out.
    p.cushion((0.0, 0.47, -0.08), (0.11, 0.09, 0.18), "painted", (176, 150, 70), round_=0.043, puff=0, seg=(3, 2, 3), rot=(-20, 30, 0))
    p.cushion((0.05, 0.545, -0.02), (0.075, 0.075, 0.08), "painted", (176, 150, 70), round_=0.036, puff=0, seg=(2, 2, 2), rot=(-20, 30, 0))
    p.cushion((0.075, 0.535, 0.03), (0.04, 0.018, 0.05), "painted", (150, 84, 40), round_=0.008, puff=0, seg=(2, 2, 2), rot=(-20, 30, 0))


@piece()
def dress_form(p):
    rows = [(0.15, 0.9), (0.18, 0.96), (0.178, 1.04), (0.14, 1.14), (0.122, 1.2), (0.14, 1.28), (0.17, 1.36), (0.172, 1.42), (0.165, 1.48), (0.13, 1.54), (0.06, 1.575), (0.05, 1.62), (0.052, 1.64)]
    p.lathe((0, 0, 0), rows, "linen", (166, 146, 116), seg=16, squash=0.68, caps="y", ripple=lambda a, y: 1 + (0.13 * max(0.0, math.exp(-((y - 1.39) / 0.05) ** 2)) * max(0, math.cos(a)) if 1.25 < y < 1.5 else 0))
    p.lathe((0, 1.64, 0), [(0.054, 0), (0.054, 0.012), (0.02, 0.02), (0.03, 0.045), (0.02, 0.065), (0, 0.07)], "wood", DARK, seg=10)
    p.tube([(0, 0.32, 0), (0, 0.92, 0)], 0.018, "wood", DARK, seg=8)
    p.lathe((0, 0.32, 0), [(0.03, -0.03), (0.045, 0.0), (0.045, 0.05), (0.02, 0.08)], "wood", DARK, seg=8)
    for k in range(3):
        a = k * 2 * math.pi / 3
        p.tube([(math.sin(a) * r, y, math.cos(a) * r) for r, y in ((0.02, 0.34), (0.12, 0.27), (0.2, 0.12), (0.27, 0.015))], (0.02, 0.018, 0.014, 0.018), "wood", DARK, seg=6)
    # A half-pinned dress and a tape measure round the neck.
    p.lathe((0, 0, 0), [(0.3, 0.52), (0.285, 0.6), (0.24, 0.82), (0.2, 0.98), (0.15, 1.13), (0.13, 1.2)], "fabric", (92, 44, 48), seg=20, squash=0.75,
            ripple=lambda a, y: 1 + 0.07 * math.sin(a * 7 + 1) * max(0, 1.15 - y) / 0.6, stripe=0.0)
    p.tube([(-0.06, 1.3, 0.125), (-0.075, 1.46, 0.105), (-0.062, 1.58, 0.0), (0.0, 1.6, -0.05), (0.062, 1.58, 0.0), (0.08, 1.44, 0.11), (0.07, 1.18, 0.1)], 0.007, "paper", (170, 146, 60), seg=4)


# --- the house: things on tables, walls and in corners ---

@piece(floor=True)
def set_table(p):
    """Dinner, interrupted. On a table's top (y = 0 is the wood)."""
    for x, z, r in ((-0.55, 0.18, 8), (0.42, -0.2, 190)):
        p.lathe((x, 0, z), [(0.07, 0), (0.125, 0.014), (0.122, 0.019), (0.065, 0.006), (0, 0.006)], "enamel", CREAM, seg=14)
        p.lathe((x, 0.006, z), [(0.055, 0), (0.05, 0.008), (0.02, 0.016), (0, 0.014)], "leather", (62, 44, 26), seg=8, ripple=lambda a, y: 1 + 0.2 * math.sin(a * 3))
        for s, k in ((-1, 0), (1, 1)):
            p.box((x + s * 0.165, 0.004, z), (0.012, 0.004, 0.17), "metal", GREY, b=0, skip="y", rough=0.25, rot=(0, r % 13 - 6, 0))
        p.lathe((x + 0.17, 0, z - 0.13), [(0.026, 0), (0.034, 0.1), (0.031, 0.1), (0.024, 0.02), (0, 0.02)], "glass", (70, 80, 76), seg=8)
    p.lathe((-0.05, 0, 0.02), [(0.045, 0), (0.07, 0.05), (0.075, 0.1), (0.04, 0.17), (0.034, 0.2), (0.045, 0.215), (0.036, 0.21), (0.03, 0.17)], "enamel", (74, 92, 104), seg=12)
    rng = np.random.default_rng(4)
    for k in range(6):  # flowers, dead
        a = k * 1.05
        tip = np.array([math.sin(a) * 0.12, 0.33 + 0.05 * (k % 3), math.cos(a) * 0.12 + 0.02])
        p.tube([(-0.05, 0.18, 0.02), (-0.05 + tip[0] * 0.5, tip[1] + 0.02, tip[2] * 0.6), (-0.05 + tip[0], tip[1] - 0.02, tip[2])], 0.0035, "leaf", (66, 60, 34), seg=3)
        p.cushion((-0.05 + tip[0] * 1.05, tip[1] - 0.035, tip[2] * 1.05), (0.045, 0.045, 0.045), "linen", (96, 62, 44), round_=0.02, puff=0.0, seg=(2, 2, 2), wave=0.008)
    p.lathe((0.75, 0.0, 0.2), [(0.03, 0), (0.036, 0.01), (0.036, 0.14), (0.012, 0.19), (0.012, 0.25), (0.015, 0.25), (0.015, 0.265), (0, 0.266)], "glass", (32, 50, 34), seg=8)


@piece()
def radio(p):
    p.box((0, 0.12, 0), (0.4, 0.23, 0.17), "wood", OAK, b=0.02, skip="y", gloss=0.75)
    p.box((-0.07, 0.125, 0.086), (0.2, 0.15, 0.006), "fabric", (112, 92, 56), b=0, skip="zXxYy")
    p.box((0.11, 0.165, 0.086), (0.12, 0.07, 0.006), "picture", CREAM, b=0, skip="zXxYy", draw=draw_dial, wear=0, fine=1.5)
    for x in (0.08, 0.145):
        p.lathe((x, 0.08, 0.085), [(0.02, 0), (0.018, 0.018), (0, 0.019)], "plastic", (50, 34, 24), seg=8, rot=(90, 0, 0))


@piece()
def table_lamp(p):
    p.lathe((0, 0, 0), [(0.07, 0), (0.072, 0.012), (0.03, 0.03), (0.055, 0.09), (0.06, 0.14), (0.03, 0.2), (0.012, 0.22), (0.01, 0.28)], "enamel", (94, 70, 48), seg=10)
    p.lathe((0, 0.25, 0), [(0.15, 0), (0.095, 0.17)], "linen", (150, 126, 86), seg=12)
    p.lathe((0, 0.25, 0), [(0.092, 0.17), (0.147, 0)], "linen", (110, 92, 62), seg=12)


@piece()
def sewing_machine(p):
    c = (34, 32, 34)
    p.box((0, 0.03, 0), (0.42, 0.06, 0.2), "wood", OAK, b=0.01, skip="y")
    p.box((0, 0.066, 0), (0.39, 0.014, 0.17), "metal", c, b=0.004, skip="y", rust=2.8, rough=0.3)
    p.cushion((0.13, 0.15, 0), (0.08, 0.17, 0.1), "metal", c, round_=0.035, puff=0, seg=(2, 3, 2), skip="y", rust=2.8, rough=0.3)
    p.cushion((0.0, 0.25, 0), (0.34, 0.075, 0.09), "metal", c, round_=0.036, puff=0, seg=(5, 2, 2), rust=2.8, rough=0.3)
    p.cushion((-0.135, 0.2, 0), (0.06, 0.13, 0.075), "metal", c, round_=0.025, puff=0, seg=(2, 3, 2), rust=2.8, rough=0.3)
    p.tube([(-0.135, 0.14, 0), (-0.135, 0.075, 0)], 0.004, "metal", GREY, seg=4, rough=0.2)
    p.lathe((0.17, 0.25, 0), [(0.02, 0), (0.065, 0.01), (0.068, 0.02), (0.065, 0.03), (0.02, 0.035), (0, 0.036)], "metal", GREY, seg=12, rot=(0, 0, -90), rough=0.25)
    p.lathe((0.06, 0.285, 0), [(0.016, 0), (0.016, 0.004), (0.011, 0.006), (0.011, 0.035), (0.016, 0.037), (0.016, 0.041), (0, 0.041)], "fabric", (128, 40, 38), seg=6)
    p.box((0.0, 0.262, 0.046), (0.13, 0.022, 0.002), "brass", BRASS, b=0, skip="zXxYy")
    p.sheet(lambda u, v: (-0.44 + u * 0.5, 0.076 + 0.012 * math.sin(u * 9 + v * 4) * (u < 0.55) - (0.075 if u < 0.3 else 0.075 * max(0, (0.42 - u) / 0.12)) * 1.0 + 0.004, -0.18 + (1 - v) * 0.38 + 0.02 * math.sin(u * 7)), 8, 5, (0.55, 0.4), "fabric", (92, 44, 48))


@piece()
def typewriter(p):
    c = (70, 84, 78)
    p.cushion((0, 0.075, -0.03), (0.34, 0.13, 0.24), "metal", c, round_=0.035, puff=0.004, seg=(4, 2, 3), skip="y", rust=2.8)
    p.box((0, 0.04, 0.13), (0.32, 0.05, 0.13), "metal", c, b=0.01, skip="y", rot=(8, 0, 0))
    p.box((0, 0.075, 0.13), (0.28, 0.012, 0.11), "picture", BLACK, b=0, skip="yXxZz", rot=(10, 0, 0), draw=draw_keys, wear=0, fine=1.5)
    p.tube([(-0.21, 0.155, -0.09), (0.21, 0.155, -0.09)], 0.02, "plastic", BLACK, seg=8, caps=True)
    p.sheet(lambda u, v: ((u - 0.5) * 0.21, 0.165 + v * 0.17, -0.075 - 0.05 * v * v), 2, 3, (0.21, 0.18), "paper", PAPER, both=True, lines=1, wear=0)


@piece()
def telephone(p):
    c = (34, 30, 30)
    p.cushion((0, 0.045, 0), (0.2, 0.09, 0.2), "plastic", c, round_=0.03, puff=0.0, seg=(2, 2, 2), skip="y", rough=0.25)
    p.lathe((0, 0.085, 0.035), [(0.062, 0), (0.058, 0.014)], "picture", BLACK, seg=12, rot=(16, 0, 0), caps="Y", draw=draw_phone_dial, wear=0, fine=1.5)
    p.tube([(-0.115, 0.115, -0.05), (-0.07, 0.14, -0.05), (0.07, 0.14, -0.05), (0.115, 0.115, -0.05)], (0.028, 0.014, 0.014, 0.028), "plastic", c, seg=7, caps=True, rough=0.25)


@piece()
def papers(p):
    """A pile of scripts, an ashtray, a mug."""
    for k in range(3):
        p.box((-0.05 + 0.01 * k, 0.008 + 0.016 * k, 0.02 * (k % 2)), (0.21, 0.015, 0.29), "paper", PAPER, b=0, skip="y", rot=(0, 7 * k - 9, 0), lines=1, wear=0)
    p.sheet(lambda u, v: (0.14 + (u - 0.5) * 0.21 + (v - 0.5) * 0.06, 0.003 + 0.012 * u * u, 0.02 - (v - 0.5) * 0.29 + (u - 0.5) * 0.05), 3, 1, (0.21, 0.29), "paper", PAPER, up=(0, 0, -1), lines=1, wear=0)
    p.lathe((0.3, 0, -0.12), [(0.05, 0), (0.062, 0.028), (0.054, 0.028), (0.046, 0.008), (0, 0.008)], "glass", (70, 56, 36), seg=9)
    p.tube([(0.29, 0.014, -0.12), (0.35, 0.034, -0.1)], 0.004, "paper", (190, 176, 140), seg=4)
    p.lathe((-0.26, 0, -0.1), [(0.036, 0), (0.04, 0.09), (0.037, 0.09), (0.034, 0.02), (0, 0.02)], "enamel", CREAM, seg=9)


@piece(wall=True, floor=False)
def wall_clock(p):
    """Stopped at the minute of the broadcast."""
    p.lathe((0, 1.85, 0), [(0.15, 0), (0.16, 0.02), (0.152, 0.045), (0.135, 0.045), (0.132, 0.03)], "wood", DARK, seg=16, rot=(90, 0, 0))
    p.lathe((0, 1.85, 0), [(0.134, 0.0), (0.134, 0.03)], "picture", ENAMEL, seg=16, rot=(90, 0, 0), caps="Y", draw=draw_clock, wear=0, dirt=0.2, fine=1.5)


@piece(wall=True, floor=False)
def coats(p):
    """A row of hooks, two coats and a hat: from the door, people."""
    p.box((0, 1.72, 0.012), (0.86, 0.1, 0.024), "wood", DARK, b=0.006, skip="z")
    for x in (-0.34, -0.12, 0.12, 0.34):
        p.tube([(x, 1.71, 0.024), (x, 1.69, 0.07), (x, 1.73, 0.085)], 0.007, "brass", BRASS, seg=5)

    def coat(x, c, h, w, seed):
        rows = [(w * 0.95, 1.7 - h), (w * 0.92, 1.7 - h * 0.7), (w * 0.8, 1.7 - h * 0.45), (w * 0.86, 1.7 - h * 0.25), (w * 0.8, 1.7 - h * 0.12), (w * 0.35, 1.67), (w * 0.12, 1.7)]
        p.lathe((x, 0, 0.1), rows, "fabric", c, seg=14, squash=0.42, ripple=lambda a, y: 1 + 0.1 * math.sin(a * 5 + seed) * (1.7 - y) / h)
        for s in (-1, 1):
            p.tube([(x + s * w * 0.72, 1.6, 0.1), (x + s * w * 1.05, 1.4, 0.12), (x + s * w * 1.08, 1.12, 0.13), (x + s * w * 1.0, 1.02, 0.14)], (0.055, 0.052, 0.046, 0.05), "fabric", c, seg=7)
        p.box((x, 1.7 - h * 0.45, 0.1 + w * 0.36), (0.012, h * 0.6, 0.012), "fabric", tuple(int(q * 0.6) for q in c), b=0, skip="z")
    coat(-0.2, (62, 54, 44), 1.0, 0.18, 1)
    coat(0.23, (44, 50, 60), 0.82, 0.165, 4)
    p.lathe((-0.2, 1.72, 0.11), [(0.15, 0), (0.155, 0.008), (0.09, 0.02), (0.088, 0.08), (0.07, 0.115), (0.0, 0.1)], "fabric", (54, 46, 38), seg=14, rot=(12, 0, 4))


@piece(wall=True)
def radiator(p):
    c = (160, 154, 136)
    start = len(p.faces)
    p.cushion((-0.33, 0.42, 0.075), (0.062, 0.6, 0.11), "painted", c, round_=0.028, puff=0.0, seg=(2, 3, 2), skip="z", under=(96, 52, 34))
    ids = list(range(start, len(p.faces)))
    for k in range(1, 11):
        p.again(ids, (0.066 * k, 0, 0))
    for x in (-0.33, 0.33):
        p.box((x, 0.06, 0.075), (0.04, 0.12, 0.07), "painted", c, b=0.006, skip="yY", under=(96, 52, 34))
    p.tube([(0.36, 0.18, 0.075), (0.43, 0.18, 0.075), (0.43, 0.0, 0.075)], 0.013, "metal", GREY, seg=6)
    p.lathe((0.43, 0.18, 0.075), [(0.02, 0), (0.024, 0.02), (0.02, 0.05), (0, 0.052)], "brass", BRASS, seg=6)


@piece(wall=True, floor=False)
def trinket_shelf(p):
    p.box((0, 1.5, 0.08), (0.7, 0.022, 0.16), "wood", OAK, b=0.005, skip="z")
    for x in (-0.25, 0.25):
        p.box((x, 1.44, 0.05), (0.02, 0.1, 0.1), "wood", OAK, b=0.004, skip="zY")
    dog(p, -0.24, 1.511, 0.085)
    p.box((-0.05, 1.59, 0.08), (0.13, 0.16, 0.014), "brass", BRASS, b=0.003, skip="y", rot=(-10, 6, 0))
    p.box((-0.0485, 1.592, 0.0885), (0.1, 0.13, 0.002), "picture", PAPER, b=0, skip="zXxYy", rot=(-10, 6, 0), draw=draw_portrait, wear=0, fine=1.8)
    candle(p, 0.12, 1.511, 0.08)
    p.lathe((0.26, 1.511, 0.08), [(0.03, 0), (0.045, 0.04), (0.03, 0.09), (0.02, 0.1), (0.028, 0.115), (0.02, 0.112)], "enamel", (104, 58, 50), seg=9)


@piece(wall=True, floor=False)
def cross(p):
    p.box((0, 1.78, 0.012), (0.035, 0.32, 0.022), "wood", DARK, b=0.004, skip="z")
    p.box((0, 1.83, 0.0125), (0.19, 0.035, 0.023), "wood", DARK, b=0.004, skip="z")
    p.tube([(0, 1.83, 0.026), (0, 1.68, 0.028)], 0.008, "brass", BRASS, seg=5)
    p.tube([(-0.075, 1.845, 0.026), (0, 1.825, 0.028), (0.075, 1.845, 0.026)], 0.005, "brass", BRASS, seg=4)


@piece(wall=True, floor=False)
def calendar(p):
    """October 1989; the 14th, ringed."""
    p.box((0, 1.55, 0.004), (0.3, 0.44, 0.006), "picture", PAPER, b=0, skip="z", draw=draw_calendar, wear=0, dirt=0.4, fine=1.6)


@piece()
def plant(p):
    """In a corner, dead since October."""
    p.lathe((0, 0, 0), [(0.1, 0), (0.145, 0.24), (0.158, 0.24), (0.16, 0.28), (0.145, 0.28), (0.138, 0.25), (0, 0.25)], "leather", (126, 70, 44), seg=12)
    rng = np.random.default_rng(6)
    for k in range(13):
        a = k * 2.4 + rng.uniform(-0.2, 0.2)
        r, h = rng.uniform(0.16, 0.3), rng.uniform(0.4, 0.85)
        droop = rng.uniform(0.1, 0.3)
        d, s = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])

        def leaf(u, v, d=d, s=s, r=r, h=h, droop=droop):
            w = 0.045 * math.sin(min(1.0, max(0.0, 0.12 + 0.88 * v)) * math.pi) + 0.004
            t = d * r * max(v, 0) ** 1.4 + s * (u - 0.5) * 2 * w
            return (t[0], 0.25 + h * math.sin(v * 1.9) / 0.95 * 0.9 - droop * v ** 3, t[2])
        p.sheet(leaf, 1, 5, (0.09, h), "leaf", [(78, 74, 38), (96, 76, 40), (62, 70, 40)][k % 3], both=True, wear=0)


@piece()
def floor_lamp(p):
    p.lathe((0, 0, 0), [(0.14, 0), (0.145, 0.015), (0.05, 0.035), (0.014, 0.05), (0.012, 0.6), (0.022, 0.62), (0.012, 0.64), (0.011, 1.42)], "brass", (128, 100, 52), seg=8)
    p.lathe((0, 1.32, 0), [(0.2, 0), (0.19, 0.03), (0.12, 0.24)], "linen", (150, 122, 80), seg=14)
    p.lathe((0, 1.32, 0), [(0.118, 0.24), (0.187, 0.03), (0.197, 0)], "linen", (120, 98, 64), seg=14)
    p.lathe((0, 1.33, 0), [(0.2, -0.045), (0.2, 0.0)], "fabric", (112, 84, 48), seg=14)


# --- Canal 9 ---

@piece(wall=True)
def console(p):
    """The mixing desk (one metre of it). The lamps and the pictures are
    the Level's (they glow)."""
    d = 0.86
    p.box((0, 0.35, d / 2 - 0.06), (1.0, 0.7, d - 0.16), "metal", STEEL, b=0, skip="yYz")
    for x in (-0.25, 0.25):
        p.box((x, 0.34, d - 0.135), (0.47, 0.58, 0.012), "metal", GREY, b=0.003, skip="z")
        p.box((x, 0.55, d - 0.128), (0.2, 0.06, 0.006), "metal", BLACK, b=0, skip="z")
    slope = 9
    with p.at((0, 0.765, 0.56), (slope, 0, 0)):
        p.box((0, 0, 0), (1.0, 0.05, 0.6), "plastic", (52, 52, 56), b=0.004, skip="yz")
        p.box((0, 0.026, 0), (0.98, 0.002, 0.56), "picture", BLACK, b=0, skip="yXxZz", draw=draw_console, wear=0, dirt=0.3, fine=1.3)
        rng = np.random.default_rng(2)
        start = len(p.faces)
        p.box((-0.44, 0.04, 0.12), (0.022, 0.026, 0.038), "plastic", (170, 166, 154), b=0.004, skip="y")
        fader = list(range(start, len(p.faces)))
        start = len(p.faces)
        p.lathe((-0.44, 0.026, -0.08), [(0.014, 0), (0.011, 0.022), (0, 0.023)], "plastic", BLACK, seg=6)
        pot = list(range(start, len(p.faces)))
        up = turn(slope) @ np.array([0, 0, 1.0])
        for k in range(12):
            if k:
                p.again(fader, np.array([0.08 * k, 0, 0]) + up * rng.uniform(-0.1, 0.09))
            for j in range(3):
                if k or j:
                    p.again(pot, np.array([0.08 * k, 0, 0]) - up * 0.055 * j)
    p.box((0, 0.7, d - 0.02), (1.0, 0.055, 0.07), "leather", BLACK, b=0.02, skip="")
    p.box((0, 0.9, 0.2), (1.0, 0.05, 0.4), "metal", STEEL, b=0.004, skip="z")
    p.box((0, 0.79, 0.2), (1.0, 0.18, 0.4), "metal", STEEL, b=0, skip="zYy")
    p.box((0, 0.715, 0.58), (0.99, 0.07, 0.42), "metal", STEEL, b=0, skip="zZYy")


@piece()
def monitor(p):
    """A studio monitor's case, its tube at z = 0 facing +z, centred on it.
    The picture (0.34 x 0.26) is the Level's."""
    c = (62, 62, 64)
    for s in (-1, 1):
        p.box((s * 0.2, 0, -0.012), (0.05, 0.37, 0.05), "plastic", c, b=0.008, skip="z")
        p.box((0, s * 0.16 , -0.012), (0.36, 0.05, 0.049), "plastic", c, b=0.008, skip="zXx")
    p.box((0, 0, -0.2), (0.45, 0.37, 0.34), "plastic", c, b=0.01, skip="Z")
    p.cushion((0, 0, -0.4), (0.3, 0.26, 0.1), "plastic", c, round_=0.04, puff=0, seg=(2, 2, 2), skip="Z")
    for k in range(4):
        p.lathe((0.06 + k * 0.035, -0.16, 0.012), [(0.009, 0), (0.007, 0.012), (0, 0.013)], "plastic", (150, 146, 134), seg=6, rot=(90, 0, 0))
    p.tube([(-0.14, 0.184, -0.2), (-0.12, 0.215, -0.2), (0.12, 0.215, -0.2), (0.14, 0.184, -0.2)], 0.009, "plastic", BLACK, seg=5)


@piece(wall=True)
def lockers(p):
    """Seen from inside too (you hide in one): no faces look inwards."""
    w, d = 0.92, 0.92
    p.box((0, 0.99, d / 2 - 0.01), (w, 1.78, d - 0.02), "metal", GREEN, b=0.006, skip="yz", rust=2.1)
    p.box((0, 0.05, d / 2 - 0.02), (w - 0.03, 0.1, d - 0.05), "metal", IRON, b=0, skip="yYz")
    p.box((0, 1.892, d / 2 - 0.02), (w + 0.01, 0.025, d - 0.02), "metal", GREEN, b=0.006, skip="yz")
    z = d - 0.01
    for k in range(3):
        x = (k - 1) * 0.302
        p.box((x, 0.985, z + 0.005), (0.29, 1.72, 0.01), "metal", GREEN, b=0.004, skip="z", rust=2.0)
        for y in (1.62, 1.57, 1.52, 0.4, 0.35):
            p.box((x, y, z + 0.014), (0.17, 0.02, 0.012), "metal", GREEN, b=0.004, skip="z", rot=(20, 0, 0))
        p.box((x + 0.1, 1.02, z + 0.013), (0.034, 0.13, 0.01), "metal", STEEL, b=0.003, skip="z")
        p.box((x + 0.1, 1.03, z + 0.026), (0.014, 0.06, 0.02), "metal", GREY, b=0.004, skip="z", rough=0.25)
        p.box((x, 1.72, z + 0.012), (0.08, 0.03, 0.004), "paper", PAPER, b=0, skip="z", lines=1, wear=0)
    p.lathe((0.1 - 0.302, 0.965, z + 0.034), [(0.02, -0.007), (0.02, 0.007), (0, 0.007)], "brass", BRASS, seg=8, rot=(90, 0, 0))
    p.box((0.302, 1.3, z + 0.0115), (0.12, 0.16, 0.002), "picture", PAPER, b=0, skip="z", rot=(0, 0, -5), draw=draw_portrait, wear=0, fine=1.5)
    p.cushion((-0.16, 1.98, 0.4), (0.4, 0.17, 0.5), "leather", (58, 62, 70), round_=0.08, puff=0.01, seg=(4, 3, 4), wave=0.008, skip="y")  # a kit bag


@piece()
def studio_camera(p):
    """On its pedestal, looking along +z; the lens at 1.36."""
    p.lathe((0, 0.09, 0), [(0.31, 0), (0.32, 0.03), (0.3, 0.07), (0.14, 0.11), (0.1, 0.16), (0.085, 0.17), (0.085, 0.66), (0.075, 0.67), (0.06, 0.67), (0.06, 1.0), (0.09, 1.01), (0.09, 1.04)], "metal", STEEL, seg=14, rust=2.7)
    for k in range(3):
        a = k * 2 * math.pi / 3 + 0.5
        p.lathe((math.sin(a) * 0.25, 0.045, math.cos(a) * 0.25), [(0.045, -0.02), (0.045, 0.02)], "plastic", BLACK, seg=8, rot=(0, math.degrees(a), 90), caps="Yy")
    ring = [(math.sin(t) * 0.24, 0.98, math.cos(t) * 0.24) for t in np.linspace(0, 2 * math.pi, 17)]
    p.tube(ring, 0.014, "metal", GREY, seg=5)
    for k in range(3):
        a = k * 2 * math.pi / 3
        p.tube([(0, 0.98, 0), (math.sin(a) * 0.24, 0.98, math.cos(a) * 0.24)], 0.009, "metal", GREY, seg=4)
    p.box((0, 1.165, 0), (0.17, 0.08, 0.26), "metal", IRON, b=0.01)
    body = (104, 106, 104)
    p.box((0, 1.36, -0.02), (0.27, 0.31, 0.56), "metal", body, b=0.02, rust=2.7)
    p.box((0, 1.36, -0.02), (0.28, 0.02, 0.5), "metal", IRON, b=0.004)
    p.box((0.137, 1.42, 0.03), (0.004, 0.1, 0.24), "picture", PAPER, b=0, skip="xYyZz", draw=draw_nine, wear=0, fine=1.3)
    p.box((-0.137, 1.42, 0.03), (0.004, 0.1, 0.24), "picture", PAPER, b=0, skip="XYyZz", draw=draw_nine, wear=0, fine=1.3)
    p.lathe((0, 1.36, 0.25), [(0.1, 0), (0.1, 0.1), (0.085, 0.11), (0.09, 0.2), (0.105, 0.21), (0.11, 0.26), (0.095, 0.26), (0.085, 0.22)], "plastic", BLACK, seg=14, rot=(90, 0, 0))
    p.lathe((0, 1.36, 0.45), [(0.088, 0.0), (0.05, 0.02), (0, 0.026)], "glass", (24, 30, 44), seg=12, rot=(90, 0, 0))
    hood_ = [(-1, 1), (1, 1), (1, -1), (-1, -1)]
    for i in range(4):
        a, b = hood_[i], hood_[(i + 1) % 4]
        near, far = 0.115, 0.165
        q = [(a[0] * near, a[1] * near, 0.5), (b[0] * near, b[1] * near, 0.5), (b[0] * far, b[1] * far * 0.85, 0.63), (a[0] * far, a[1] * far * 0.85, 0.63)]
        p.sheet(lambda u, v, q=q: tuple(np.array([0, 1.36, 0]) + (np.array(q[0]) * (1 - u) + np.array(q[1]) * u) * (1 - v) + (np.array(q[3]) * (1 - u) + np.array(q[2]) * u) * v), 1, 1, (0.28, 0.14), "plastic", BLACK, both=True)
    p.box((0, 1.6, -0.16), (0.24, 0.17, 0.26), "plastic", (44, 44, 48), b=0.015, skip="")
    p.box((0, 1.6, -0.3), (0.18, 0.12, 0.05), "plastic", BLACK, b=0.01)
    p.box((0, 1.6, -0.326), (0.13, 0.09, 0.004), "glass", GLASS, b=0, skip="ZXxYy")
    p.box((0, 1.54, 0.12), (0.06, 0.05, 0.05), "plastic", (74, 20, 18), b=0.008, skip="y", rough=0.2)  # the tally, off
    p.tube([(0.1, 1.17, -0.1), (0.14, 1.14, -0.4), (0.16, 1.16, -0.62)], 0.011, "metal", GREY, seg=5)
    p.tube([(0.157, 1.158, -0.58), (0.166, 1.165, -0.7)], 0.018, "plastic", BLACK, seg=6, caps=True)
    # Its cable, down the column and away.
    p.tube([(-0.06, 1.3, -0.29), (-0.12, 1.1, -0.38), (-0.14, 0.6, -0.3), (-0.2, 0.2, -0.36), (-0.3, 0.02, -0.4), (-0.12, 0.015, -0.46), (0.1, 0.015, -0.42)], 0.014, "plastic", BLACK, seg=5)


@piece(wall=True)
def rack(p):
    """A 19-inch rack of transmitter gear (its LEDs are the Level's:
    FRONT at z = 0.70)."""
    w, d = 0.66, 0.68
    p.box((0, 0.95, d / 2), (w, 1.86, d), "metal", (74, 80, 84), b=0.01, skip="yz", rust=2.6)
    p.box((0, 0.04, d / 2), (w - 0.04, 0.08, d - 0.04), "metal", BLACK, b=0, skip="yYz")
    for s in (-1, 1):
        p.box((s * 0.3, 0.96, d + 0.008), (0.035, 1.76, 0.016), "metal", GREY, b=0.003, skip="z", rust=2.8)
    units = [(0.18, "blank"), (0.27, "meters"), (0.13, "knobs"), (0.18, "vent"), (0.27, "reel"), (0.13, "knobs"), (0.18, "patch"), (0.18, "vent"), (0.13, "knobs")]
    y = 0.12
    for k, (h, what) in enumerate(units):
        c = [(58, 60, 64), (104, 106, 102), (46, 48, 54), (88, 94, 92)][k % 4]
        yc = y + h / 2
        p.box((0, yc, d + 0.006), (0.56, h - 0.008, 0.016), "metal", c, b=0.004, skip="z", rust=2.9)
        z = d + 0.014
        if what == "meters":
            for x in (-0.17, 0.0, 0.17):
                p.box((x, yc + 0.03, z + 0.006), (0.13, 0.11, 0.014), "plastic", BLACK, b=0.004, skip="z")
                p.box((x, yc + 0.03, z + 0.0135), (0.11, 0.085, 0.002), "picture", CREAM, b=0, skip="zXxYy", draw=draw_meter, wear=0, fine=1.5)
                p.lathe((x, yc - 0.075, z), [(0.018, 0), (0.015, 0.02), (0, 0.021)], "plastic", BLACK, seg=7, rot=(90, 0, 0))
        elif what == "knobs":
            for j in range(6):
                p.lathe((-0.21 + j * 0.084, yc, z), [(0.02, 0), (0.016, 0.022), (0, 0.023)], "plastic", BLACK, seg=7, rot=(90, 0, 0))
        elif what == "vent":
            for j in range(5):
                p.box((0, yc - 0.055 + j * 0.027, z + 0.004), (0.44, 0.01, 0.01), "metal", c, b=0.002, skip="z", rot=(25, 0, 0))
        elif what == "reel":
            for x in (-0.13, 0.13):
                p.lathe((x, yc + 0.01, z), [(0.105, 0), (0.105, 0.01), (0.04, 0.011), (0.03, 0.02), (0, 0.02)], "metal", GREY, seg=14, rot=(90, 0, 0), rough=0.3)
        elif what == "patch":
            p.box((0, yc, z + 0.001), (0.5, h - 0.05, 0.004), "picture", BLACK, b=0, skip="zXxYy", draw=draw_patch, wear=0, fine=1.3)
            rng = np.random.default_rng(1)
            for j in range(4):
                a, b = rng.uniform(-0.22, 0.22, 2)
                col = [(120, 40, 34), (40, 60, 100), (150, 126, 50), (40, 40, 42)][j]
                p.tube([(a, yc + 0.03, z), (a, yc + 0.02, z + 0.04), ((a + b) / 2, yc - 0.09 - 0.02 * j, z + 0.05), (b, yc - 0.03, z + 0.04), (b, yc - 0.03, z)], 0.005, "plastic", col, seg=4)
        y += h
    p.box((0, 1.89, d / 2), (w + 0.01, 0.03, d + 0.02), "metal", (74, 80, 84), b=0.008, skip="yz")


@piece(wall=True)
def makeup_counter(p):
    p.box((0, 0.76, 0.28), (1.0, 0.045, 0.56), "laminate", (150, 126, 110), b=0.01, skip="z")
    p.box((0, 0.675, 0.27), (0.98, 0.13, 0.5), "painted", (128, 88, 84), b=0.004, skip="z")
    for x in (-0.245, 0.245):
        p.box((x, 0.675, 0.527), (0.46, 0.1, 0.016), "painted", (128, 88, 84), b=0.005, skip="z")
        knob(p, x, 0.675, 0.535)
    for s in (-1, 1):
        p.box((s * 0.47, 0.31, 0.27), (0.035, 0.62, 0.48), "painted", (128, 88, 84), b=0.005, skip="yYz")
    p.box((0, 0.4, 0.02), (0.92, 0.5, 0.02), "painted", (96, 66, 64), b=0, skip="zXxYy")
    # Greasepaint, powder, brushes in a glass, and a wig on its head.
    for x, z, c in ((-0.38, 0.3, (140, 40, 38)), (-0.3, 0.36, (170, 140, 110)), (-0.28, 0.25, (60, 84, 110))):
        p.lathe((x, 0.783, z), [(0.03, 0), (0.032, 0.02), (0.03, 0.026), (0, 0.026)], "plastic", c, seg=9)
    p.lathe((-0.14, 0.783, 0.2), [(0.026, 0), (0.032, 0.09), (0.028, 0.09), (0.022, 0.01)], "glass", (80, 90, 88), seg=8)
    for k in range(4):
        p.tube([(-0.14, 0.79, 0.2), (-0.14 + 0.03 * math.sin(k * 1.7), 0.93 + 0.012 * k, 0.2 + 0.03 * math.cos(k * 1.7))], (0.003, 0.006), "wood", PINE, seg=4)
    x, z = 0.26, 0.26
    p.lathe((x, 0.783, z), [(0.07, 0), (0.05, 0.03), (0.045, 0.1), (0.07, 0.15), (0.085, 0.22), (0.075, 0.29), (0.04, 0.325), (0, 0.335)], "linen", (176, 160, 140), seg=12, squash=1.15)
    p.lathe((x, 0.783, z - 0.008), [(0.125, 0.09), (0.115, 0.16), (0.108, 0.25), (0.092, 0.31), (0.05, 0.352), (0, 0.36)], "fabric", (74, 38, 26), seg=16, squash=1.1, ripple=lambda a, y: (1 + 0.06 * math.sin(a * 9 + y * 30)) * (1 if math.cos(a) < 0.55 or y > 0.27 else 0.72))


@piece(wall=True, floor=False)
def makeup_mirror(p):
    """The bulbs (one lit in five) are the Level's: SOCKETS."""
    p.box((0, 1.42, 0.02), (1.0, 0.92, 0.04), "painted", (128, 88, 84), b=0.008, skip="z")
    p.box((0, 1.42, 0.042), (0.78, 0.68, 0.006), "picture", (60, 70, 74), b=0, skip="zXxYy", draw=draw_mirror, rough=0.1, wear=0)
    start = len(p.faces)
    p.lathe((-0.4, 1.82, 0.04), [(0.024, 0), (0.022, 0.014), (0.012, 0.015)], "brass", BRASS, seg=7, rot=(90, 0, 0))
    ids = list(range(start, len(p.faces)))
    for k in range(1, 5):
        p.again(ids, (0.2 * k, 0, 0))


@piece()
def stage_light(p):
    """A fresnel hung from the grid (y = 0 is the pipe), aimed down +z."""
    p.box((0, -0.03, 0), (0.05, 0.08, 0.07), "metal", IRON, b=0.006)
    p.tube([(-0.15, -0.3, 0), (-0.15, -0.1, 0), (0, -0.07, 0), (0.15, -0.1, 0), (0.15, -0.3, 0)], 0.009, "metal", IRON, seg=4)
    with p.at((0, -0.3, 0), (38, 0, 0)):
        p.lathe((0, 0, -0.14), [(0.06, 0), (0.115, 0.03), (0.125, 0.06), (0.125, 0.25), (0.135, 0.26), (0.135, 0.29), (0.115, 0.29), (0.11, 0.26)], "metal", IRON, seg=12, rot=(90, 0, 0), caps="y", rust=2.0)
        p.lathe((0, 0, 0.1), [(0.112, 0), (0.07, 0.022), (0, 0.03)], "glass", (74, 78, 74), seg=12, rot=(90, 0, 0))
        for k in range(4):
            with p.at((0, 0, 0.15), (0, 0, 90 * k)):
                p.sheet(lambda u, v: ((u - 0.5) * (0.2 + 0.1 * v), 0.125 + 0.07 * v, 0.17 * v), 1, 1, (0.26, 0.18), "metal", IRON, both=True)


@piece()
def ghost_stand(p):
    """A bare bulb's stand and its cage (the bulb, at 1.71, is a lamp)."""
    p.lathe((0, 0, 0), [(0.18, 0), (0.185, 0.02), (0.06, 0.045), (0.02, 0.06), (0.016, 1.58), (0.045, 1.6), (0.045, 1.635), (0.02, 1.64)], "metal", IRON, seg=10, rust=1.9)
    start = len(p.faces)
    p.tube([(0.042, 1.63, 0), (0.08, 1.68, 0), (0.085, 1.75, 0), (0.045, 1.83, 0), (0, 1.85, 0)], 0.0045, "metal", GREY, seg=3)
    ids = list(range(start, len(p.faces)))
    for k in range(1, 5):
        p.again(ids, (0, 0, 0), (0, 72 * k, 0))
    p.tube([(math.sin(t) * 0.086, 1.74, math.cos(t) * 0.086) for t in np.linspace(0, 2 * math.pi, 11)], 0.0045, "metal", GREY, seg=3)


@piece(wall=True, floor=False)
def notice_board(p):
    p.box((0, 1.5, 0.012), (0.9, 0.6, 0.02), "cardboard", (128, 94, 58), b=0, skip="z", wear=0)
    for s in (-1, 1):
        p.box((s * 0.455, 1.5, 0.016), (0.03, 0.64, 0.032), "wood", OAK, b=0.005, skip="z")
        p.box((0, 1.5 + s * 0.305, 0.016), (0.88, 0.03, 0.032), "wood", OAK, b=0.005, skip="zXx")
    for x, y, w, h, r in ((-0.3, 1.56, 0.2, 0.27, 3), (-0.07, 1.46, 0.19, 0.25, -4), (0.14, 1.6, 0.16, 0.2, 2), (0.33, 1.46, 0.18, 0.26, 6)):
        p.box((x, y, 0.0235), (w, h, 0.002), "paper", PAPER, b=0, skip="z", rot=(0, 0, r), lines=1, wear=0)
        p.lathe((x, y + h * 0.42, 0.024), [(0.008, 0), (0.007, 0.008), (0, 0.01)], "plastic", (140, 40, 34), seg=5, rot=(90, 0, 0))
    p.box((0.15, 1.34, 0.0235), (0.14, 0.12, 0.002), "picture", PAPER, b=0, skip="z", rot=(0, 0, -7), draw=draw_portrait, wear=0, fine=1.5)


@piece(wall=True, floor=False)
def extinguisher(p):
    p.box((0, 1.05, 0.01), (0.09, 0.3, 0.02), "metal", STEEL, b=0.003, skip="z")
    p.lathe((0, 0.82, 0.095), [(0.05, 0), (0.072, 0.012), (0.072, 0.38), (0.05, 0.43), (0.022, 0.445), (0.022, 0.48)], "metal", (142, 34, 28), seg=12, caps="y", rust=2.3)
    p.box((0, 1.05, 0.1655), (0.09, 0.14, 0.004), "paper", PAPER, b=0, skip="z", lines=1, wear=0)
    p.box((0, 1.31, 0.095), (0.035, 0.03, 0.06), "metal", IRON, b=0.004)
    p.tube([(0, 1.33, 0.09), (0.0, 1.345, 0.13), (0, 1.335, 0.2)], 0.008, "metal", IRON, seg=4)
    p.tube([(0.02, 1.3, 0.1), (0.085, 1.27, 0.11), (0.1, 1.1, 0.11), (0.088, 0.95, 0.1)], 0.011, "plastic", BLACK, seg=5)


@piece(wall=True, floor=False)
def fuse_box(p):
    p.box((0, 1.5, 0.06), (0.44, 0.56, 0.12), "metal", GREY, b=0.008, skip="z", rust=1.9)
    p.box((0, 1.5, 0.126), (0.4, 0.52, 0.012), "metal", GREY, b=0.004, skip="z", rust=1.9)
    p.box((0.16, 1.5, 0.138), (0.025, 0.08, 0.016), "metal", IRON, b=0.004, skip="z")
    p.box((-0.04, 1.62, 0.1335), (0.14, 0.12, 0.002), "picture", (160, 132, 40), b=0, skip="z", draw=draw_bolt, wear=0, fine=1.4)
    for x in (-0.13, 0.0, 0.13):
        p.tube([(x, 1.78, 0.05), (x, 2.6, 0.05)], 0.014, "metal", GREY, seg=6)


@piece(wall=True, floor=False)
def speaker(p):
    """The building's public address (it is how she gives her orders)."""
    p.box((0, 2.2, 0.08), (0.3, 0.24, 0.15), "wood", OAK, b=0.01, skip="z")
    p.box((0, 2.2, 0.157), (0.25, 0.19, 0.006), "picture", (92, 80, 56), b=0, skip="zXxYy", draw=draw_grille, wear=0)


@piece()
def bucket(p):
    """A mop in its bucket, for a corner."""
    p.lathe((0, 0, 0), [(0.11, 0), (0.115, 0.01), (0.145, 0.25), (0.152, 0.255), (0.145, 0.262), (0.138, 0.25), (0.115, 0.12), (0, 0.12)], "metal", GREY, seg=12, rust=1.6)
    p.tube([(0.03, 0.12, 0.02), (-0.12, 1.3, -0.12)], 0.012, "wood", PINE, seg=6, caps=True)
    p.lathe((0.03, 0.1, 0.02), [(0.09, 0), (0.095, 0.06), (0.05, 0.15), (0.015, 0.2)], "linen", (130, 122, 104), seg=9, ripple=lambda a, y: 1 + 0.16 * math.sin(a * 5))


# --- doors: the leaf hangs from x = 0 (the hinge) towards +x, y = 0 the floor ---

LEAF = (0.9, 0.045)


def leaf_house(p, h):
    w, t = LEAF
    stile, rail = 0.11, 0.12
    lock = 0.98
    for x in (stile / 2, w - stile / 2):
        p.box((x, h / 2, 0), (stile, h, t), "wood", RED_WOOD, b=0.004, grain="v")
    for y, r in ((0.09, 0.18), (lock, 0.14), (h - rail / 2, rail)):
        p.box((w / 2, y, 0), (w - 2 * stile, r, t), "wood", RED_WOOD, b=0.004, skip="Xx", grain="u")
    p.box((w / 2, (0.18 + lock - 0.07) / 2, 0), (0.07, lock - 0.25, t), "wood", RED_WOOD, b=0.004, skip="Yy", grain="v")
    lo = (0.18, lock - 0.07)
    hi = (lock + 0.07, h - rail)
    for x, wd in ((stile + (w / 2 - 0.035 - stile) / 2, w / 2 - 0.035 - stile), (w - stile - (w / 2 - 0.035 - stile) / 2, w / 2 - 0.035 - stile)):
        p.box((x, sum(lo) / 2, 0), (wd, lo[1] - lo[0], 0.014), "wood", RED_WOOD, b=0, skip="XxYy", grain="v")
        p.box((x, sum(lo) / 2, 0), (wd - 0.09, lo[1] - lo[0] - 0.09, 0.028), "wood", RED_WOOD, b=0.007, grain="v")
    p.box((w / 2, sum(hi) / 2, 0), (w - 2 * stile, hi[1] - hi[0], 0.014), "wood", RED_WOOD, b=0, skip="XxYy", grain="v")
    p.box((w / 2, sum(hi) / 2, 0), (w - 2 * stile - 0.1, hi[1] - hi[0] - 0.1, 0.028), "wood", RED_WOOD, b=0.007, grain="v")
    door_knob(p)


def door_knob(p):
    for s in (0, 180):
        with p.at((LEAF[0] - 0.06, 0.97, 0), (0, s, 0)):
            p.box((0, 0, LEAF[1] / 2 + 0.002), (0.045, 0.17, 0.005), "brass", BRASS, b=0.002, skip="z")
            p.lathe((0, 0.03, LEAF[1] / 2), [(0.012, 0), (0.01, 0.025), (0.026, 0.035), (0.03, 0.048), (0.022, 0.06), (0, 0.064)], "brass", BRASS, seg=9, rot=(90, 0, 0))
            p.box((0, -0.04, LEAF[1] / 2 + 0.0052), (0.008, 0.022, 0.001), "plastic", BLACK, b=0, skip="z")


@piece()
def door_house(p):
    leaf_house(p, 2.04)


@piece()
def door_house_low(p):
    leaf_house(p, 1.84)


@piece()
def door_station(p):
    """A studio fire door: steel, a kick plate, a small wired window (dark:
    it lets nothing through)."""
    w, t = LEAF
    h = 2.04
    c = (92, 104, 104)
    p.box((w / 2, h / 2, 0), (w, h, t), "metal", c, b=0.004, rust=2.2)
    for s in (0, 180):
        with p.at((w / 2, 0, 0), (0, s, 0)):
            k = 1 if s == 0 else -1
            p.box((0, 0.17, t / 2 + 0.002), (w - 0.08, 0.26, 0.004), "metal", GREY, b=0.001, skip="z", rough=0.3, rust=2.3)
            p.box((k * 0.16, 1.5, t / 2 + 0.004), (0.22, 0.44, 0.012), "metal", IRON, b=0.004, skip="z")
            p.box((k * 0.16, 1.5, t / 2 + 0.0105), (0.17, 0.39, 0.002), "picture", GLASS, b=0, skip="zXxYy", draw=draw_wired, rough=0.15, wear=0)
            p.box((k * 0.39, 1.0, t / 2 + 0.004), (0.05, 0.2, 0.008), "metal", GREY, b=0.002, skip="z", rough=0.3)
            p.tube([(k * 0.39, 1.04, t / 2), (k * 0.39, 1.04, t / 2 + 0.05), (k * 0.27, 1.04, t / 2 + 0.05)], 0.01, "metal", GREY, seg=6, rough=0.25, caps=True)


# --- pictures (drawn at the texture's own resolution) ---

def canvas(s, bg, scale=4):
    im = Image.new("RGB", (s.w * scale, s.h * scale), tuple(int(c) for c in bg))
    return im, ImageDraw.Draw(im), s.w * scale, s.h * scale


def done(s, im):
    return np.asarray(im.resize((s.w, s.h), Image.BOX), float) / 255


def draw_clock(s, rgb, numbers=True):
    im, d, w, h = canvas(s, (196, 188, 162))
    c, r = np.array([w, h]) / 2, min(w, h) / 2
    for k in range(12):
        a = k * math.pi / 6
        v = np.array([math.sin(a), -math.cos(a)])
        d.line([*(c + v * r * 0.74), *(c + v * r * 0.93)], fill=(40, 32, 28), width=max(4, int(r * (0.12 if k % 3 == 0 else 0.06))))
    for a, l, t in ((math.radians(30 * 3 + 7), 0.5, 0.11), (math.radians(6 * 14), 0.78, 0.08)):  # 3:14
        d.line([*c, *(c + np.array([math.sin(a), -math.cos(a)]) * r * l)], fill=(24, 20, 20), width=max(4, int(r * t)))
    return done(s, im)


draw_clock_small = draw_clock


def draw_dial(s, rgb):
    im, d, w, h = canvas(s, (170, 146, 92))
    for y in (0.3, 0.6):
        d.line([w * 0.08, h * y, w * 0.92, h * y], fill=(70, 50, 34), width=4)
        for k in range(9):
            d.line([w * (0.1 + k * 0.1), h * (y - 0.09), w * (0.1 + k * 0.1), h * y], fill=(70, 50, 34), width=3)
    d.line([w * 0.63, h * 0.08, w * 0.63, h * 0.92], fill=(150, 30, 24), width=5)
    return done(s, im)


def draw_keys(s, rgb):
    im, d, w, h = canvas(s, (22, 22, 24))
    for r in range(4):
        for k in range(10):
            x, y = w * (0.05 + 0.092 * k + 0.012 * r), h * (0.14 + 0.24 * r)
            d.ellipse([x - w * 0.034, y - h * 0.09, x + w * 0.034, y + h * 0.09], fill=(150, 144, 124))
    return done(s, im)


def draw_phone_dial(s, rgb):
    im, d, w, h = canvas(s, (30, 28, 28))
    c, r = w / 2, w / 2
    d.ellipse([c - r * 0.95, c - r * 0.95, c + r * 0.95, c + r * 0.95], fill=(120, 114, 100))
    for k in range(10):
        a = math.radians(50 + k * 29)
        x, y = c + math.sin(a) * r * 0.68, c - math.cos(a) * r * 0.68
        d.ellipse([x - r * 0.16, y - r * 0.16, x + r * 0.16, y + r * 0.16], fill=(22, 20, 20))
    d.ellipse([c - r * 0.36, c - r * 0.36, c + r * 0.36, c + r * 0.36], fill=(176, 168, 146))
    return done(s, im)


def draw_child(s, rgb):
    """A family in crayon; one of them too tall."""
    im, d, w, h = canvas(s, (190, 182, 156))
    for x, t, c in ((0.18, 0.42, (150, 50, 44)), (0.36, 0.34, (50, 80, 130)), (0.52, 0.24, (160, 130, 40)), (0.8, 0.78, (24, 22, 24))):
        top = 0.9 - t
        d.line([w * x, h * (top + 0.1), w * x, h * 0.75], fill=c, width=6)
        for q in (-0.06, 0.06):
            d.line([w * x, h * 0.74, w * (x + q), h * 0.92], fill=c, width=6)
            d.line([w * x, h * (top + 0.2), w * (x + q * 1.6), h * (top + 0.3 + t * 0.2)], fill=c, width=6)
        r = 0.055 * w
        d.ellipse([w * x - r, h * top, w * x + r, h * top + 2 * r], outline=c, width=6)
    d.line([0, h * 0.93, w, h * 0.93], fill=(70, 104, 60), width=8)
    return done(s, im)


def draw_portrait(s, rgb):
    """A family photograph too faded to say of whom."""
    im, d, w, h = canvas(s, (128, 108, 78))
    d.rectangle([0, h * 0.7, w, h], fill=(78, 62, 46))
    for x, y, r in ((0.33, 0.42, 0.12), (0.66, 0.38, 0.13), (0.5, 0.62, 0.1)):
        d.ellipse([w * (x - r * 1.7), h * (y + r * 0.9), w * (x + r * 1.7), h * 1.2], fill=(52, 42, 36))
        d.ellipse([w * (x - r), h * (y - r), w * (x + r), h * (y + r)], fill=(176, 154, 120))
    return done(s, im)


def draw_calendar(s, rgb):
    im, d, w, h = canvas(s, (190, 180, 150))
    d.rectangle([w * 0.05, h * 0.04, w * 0.95, h * 0.48], fill=(74, 92, 88))
    d.polygon([(w * 0.05, h * 0.48), (w * 0.35, h * 0.2), (w * 0.6, h * 0.4), (w * 0.75, h * 0.27), (w * 0.95, h * 0.48)], fill=(50, 62, 54))
    d.rectangle([w * 0.05, h * 0.5, w * 0.95, h * 0.57], fill=(126, 42, 34))
    for k in range(31):
        x, y = w * (0.12 + 0.128 * ((k + 6) % 7)), h * (0.63 + 0.075 * ((k + 6) // 7))
        d.rectangle([x - w * 0.025, y - h * 0.015, x + w * 0.025, y + h * 0.015], fill=(70, 60, 52))
        if k == 13:
            d.ellipse([x - w * 0.075, y - h * 0.045, x + w * 0.075, y + h * 0.045], outline=(170, 26, 20), width=7)
    return done(s, im)


def draw_globe(s, rgb):
    land = s.noise(0.035) > 0.35
    return np.where(land[..., None], np.array([0.46, 0.38, 0.2]), np.array([0.24, 0.33, 0.35]))


def draw_mirror(s, rgb):
    """Silvering gone at the edges, and a crack."""
    edge = np.minimum(np.minimum(s.x, s.w - 1 - s.x), np.minimum(s.y, s.h - 1 - s.y)) / max(4, 0.12 * min(s.w, s.h))
    k = np.clip(edge + 0.35 * s.noise(0.02), 0, 1)
    out = np.array([0.1, 0.09, 0.07]) * (1 - k[..., None]) + np.array([0.3, 0.35, 0.36]) * k[..., None]
    crack = np.abs((s.x - s.w * 0.3) * 0.7 + (s.y - s.h * 0.4) + 3 * np.sin(s.y * 0.35)) < 0.6
    return np.where(crack[..., None], 0.55, out) * (1 + 0.1 * s.noise(0.05))[..., None]


def draw_console(s, rgb):
    im, d, w, h = canvas(s, (40, 40, 44))
    for k in range(12):
        x = w * (0.04 + 0.0816 * k)
        d.rectangle([x - w * 0.03, h * 0.03, x + w * 0.036, h * 0.97], fill=(52, 53, 57) if k % 2 else (46, 47, 52))
        d.line([x, h * 0.5, x, h * 0.92], fill=(12, 12, 14), width=8)
        for t in range(6):
            d.line([x + w * 0.012, h * (0.52 + 0.075 * t), x + w * 0.024, h * (0.52 + 0.075 * t)], fill=(150, 146, 130), width=4)
        d.rectangle([x - w * 0.022, h * 0.055, x + w * 0.022, h * 0.1], fill=(170, 160, 124))
    return done(s, im)


def draw_meter(s, rgb):
    im, d, w, h = canvas(s, (180, 162, 108))
    d.arc([w * 0.08, h * 0.2, w * 0.92, h * 1.5], 210, 330, fill=(40, 34, 28), width=5)
    d.arc([w * 0.08, h * 0.2, w * 0.92, h * 1.5], 300, 330, fill=(160, 30, 24), width=9)
    d.line([w * 0.5, h * 0.95, w * 0.2, h * 0.36], fill=(24, 20, 20), width=5)
    return done(s, im)


def draw_patch(s, rgb):
    im, d, w, h = canvas(s, (54, 55, 58))
    for r in range(3):
        for k in range(20):
            x, y = w * (0.03 + 0.0495 * k), h * (0.2 + 0.3 * r)
            d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(10, 10, 12), outline=(150, 146, 136), width=2)
    return done(s, im)


def draw_nine(s, rgb):
    """The channel's 9 on a red band."""
    im, d, w, h = canvas(s, (170, 162, 138))
    d.rectangle([0, h * 0.62, w, h * 0.8], fill=(136, 40, 32))
    r = h * 0.21
    x, y = w * 0.5, h * 0.36
    d.ellipse([x - r, y - r, x + r, y + r], outline=(30, 34, 50), width=int(h * 0.1))
    d.line([x + r * 0.8, y, x + r * 0.4, h * 0.92], fill=(30, 34, 50), width=int(h * 0.1))
    return done(s, im)


def draw_bolt(s, rgb):
    im, d, w, h = canvas(s, (176, 142, 40))
    d.polygon([(w * 0.55, h * 0.1), (w * 0.28, h * 0.56), (w * 0.47, h * 0.56), (w * 0.4, h * 0.92), (w * 0.72, h * 0.42), (w * 0.52, h * 0.42)], fill=(20, 18, 18))
    return done(s, im)


def draw_grille(s, rgb):
    holes = ((s.x % 3) == 1) & ((s.y % 3) == 1)
    return np.where(holes[..., None], rgb * 0.25, rgb)


def draw_wired(s, rgb):
    wire = ((s.x + s.y) % 5 == 0) | ((s.x - s.y) % 5 == 0)
    return np.where(wire[..., None], np.array([0.26, 0.28, 0.28]), np.array([0.07, 0.09, 0.1]))


# --- Blender ----------------------------------------------------------------------------

def to_blender(v):
    v = np.asarray(v, float)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def add_mesh(name, v, faces, uv, n=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(to_blender(v).tolist(), [], faces)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if n is not None:
        me.normals_split_custom_set_from_vertices(to_blender(n).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def slab(at, size):
    bpy.ops.mesh.primitive_plane_add(size=1)
    ob = bpy.context.view_layer.objects.active
    ob.location, ob.scale = at, (size, size, 1)
    return ob


def bake_ao(pieces, size, samples):
    """How much of the light of the room reaches each texel: folds,
    corners, under the shelves, by the floor and the wall behind. All the
    pieces as one mesh, set apart (one bake, not one each)."""
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_denoising = False
    s.render.bake.margin = 0
    s.world = s.world or bpy.data.worlds.new("w")
    s.world.light_settings.distance = 0.45
    v, faces, uv, extra = [], [], [], []
    side = math.ceil(math.sqrt(len(pieces)))
    for k, p in enumerate(pieces):
        x, z = k % side * 6.0, k // side * 6.0
        if p.floor:
            extra.append(slab((x, -z, 0), 5))
        if p.wall:
            extra.append(slab((x, -z + 0.001, 1.5), 5))
            extra[-1].rotation_euler = (math.pi / 2, 0, 0)
        # Copies of a part share its texels: only the first is baked.
        # The other side of a sheet is left out: it would shade it black.
        ids = np.nonzero(np.array(p.copy) == 0)[0]
        solid = np.nonzero(np.array(p.copy) == 1)[0]
        q = uvs(p, size)
        start = np.cumsum([0] + [len(f) for f in p.faces])
        base = len(v)
        v += list(np.array(p.v) + [x, 0, z])
        for group, shift in ((ids, 0.0), (solid, 3.0)):
            for i in group:
                faces.append([j + base for j in p.faces[i]])
                uv.append(q[start[i]:start[i + 1]] + shift)
    ob = add_mesh("ao", np.array(v), faces, np.concatenate(uv))
    img = bpy.data.images.new("ao", size, size, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    m = bpy.data.materials.new("ao")
    m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = img
    m.node_tree.nodes.active = t
    ob.data.materials.append(m)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="AO", use_clear=True)
    px = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(px)
    for o in extra + [ob]:
        bpy.data.objects.remove(o)
    return px.reshape(size, size, 4)[::-1, :, 0].astype(float)


def show_material(name="furniture", folder=None):
    folder = folder or TEX
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(folder / f"{name}.png"))
    t.image.alpha_mode = "CHANNEL_PACKED"
    t.interpolation = "Closest"
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Roughness"])
    q = nt.nodes.new("ShaderNodeTexImage")
    q.image = bpy.data.images.load(str(folder / f"{name}_n.png"))
    q.image.colorspace_settings.name = "Non-Color"
    q.interpolation = "Closest"
    n = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(q.outputs["Color"], n.inputs["Color"])
    nt.links.new(n.outputs[0], b.inputs["Normal"])
    return m


def preview(made, folder, size, cols=6, rows=4):
    """Contact sheets of the pieces, each scaled to its cell."""
    from mathutils import Euler, Matrix, Vector
    folder.mkdir(parents=True, exist_ok=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 16
    s.cycles.use_denoising = False
    s.render.resolution_x, s.render.resolution_y = size * cols, size * rows
    s.view_settings.view_transform = "Standard"
    s.world = s.world or bpy.data.worlds.new("w")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.34, 0.4, 1)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(48), 0, math.radians(38))
    s.collection.objects.link(cam)
    s.collection.objects.link(sun)
    s.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = cols
    cam.rotation_euler = Euler((math.radians(68), 0, math.radians(32)))
    turned = cam.rotation_euler.to_matrix()
    cam.location = turned @ Vector((0, 0, 20))
    page = cols * rows
    for start in range(0, len(made), page):
        for k, (p, ob) in enumerate(made):
            ob.hide_render = not start <= k < start + page
            if ob.hide_render:
                continue
            v = to_blender(p.v)
            q = np.array(v @ np.array(turned))  # as the camera sees it
            fit = 0.9 / (np.ptp(q[:, :2], axis=0).max())
            mid = Vector((q.min(0) + q.max(0)) / 2)
            i = k - start
            at = Vector((i % cols - (cols - 1) / 2, (rows - 1) / 2 - i // cols, 0))
            ob.matrix_world = Matrix.Translation(turned @ (at - mid * fit)) @ Matrix.Scale(fit, 4)
        s.render.filepath = str(folder / f"sheet{start // page}.png")
        bpy.ops.render.render(write_still=True)
        print("sheet", start // page, [p.name for p, _ in made[start:start + page]])
    for _p, ob in made:
        ob.hide_render = False
        ob.matrix_world = Matrix()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", type=Path)
    ap.add_argument("--preview", type=Path)
    ap.add_argument("--preview-size", type=int, default=300)
    ap.add_argument("--only", default="", help="just these pieces (a try-out: with --preview, the game's files are not written)")
    ap.add_argument("--samples", type=int, default=48)
    a = ap.parse_args()
    only = set(filter(None, a.only.split(",")))
    pieces = []
    for name, kw, fn in PIECES:
        if only and name not in only:
            continue
        p = Piece(name, **kw)
        fn(p)
        pieces.append(p)
    density = DENSITY
    while (used := pack(pieces, SIZE, density)) is None:
        density *= 0.98
    print(f"{len(pieces)} pieces, {sum(p.tris() for p in pieces)} triangles, {sum(len(p.charts) for p in pieces)} charts, {density:.0f} texels/m, rows used {used}/{SIZE}")
    print("  " + ", ".join(f"{p.name} {p.tris()}" for p in pieces))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    logging.disable(logging.INFO)  # (the exporter's chatter)
    ao = bake_ao(pieces, SIZE, a.samples)
    made = [(p, add_mesh(p.name, np.array(p.v), p.faces, uvs(p, SIZE), np.array(p.n))) for p in pieces]
    paint = Painter(SIZE, density)
    n = 0
    for p in pieces:
        for c in p.charts:
            n += 1
            paint.paint(c, n)
    colour, normal = paint.finish(ao)
    global TEX
    if only:
        TEX = a.preview or Path("/tmp")
        TEX.mkdir(parents=True, exist_ok=True)
    Image.fromarray(colour, "RGBA").save(TEX / "furniture.png")
    Image.fromarray(normal, "RGB").save(TEX / "furniture_n.png")
    if not only:
        MODELS.mkdir(exist_ok=True)
        path = MODELS / "furniture.glb"
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE",
                                  export_animations=False, export_tangents=False, export_skins=False, export_apply=False)
        print(f"{path.name} {path.stat().st_size // 1024} KB, furniture.png {(TEX / 'furniture.png').stat().st_size // 1024} KB, furniture_n.png {(TEX / 'furniture_n.png').stat().st_size // 1024} KB")
    if a.preview or a.blend:
        m = show_material()
        for _p, ob in made:
            ob.data.materials.append(m)
    if a.preview:
        preview(made, a.preview, a.preview_size)
    if a.blend:
        x = 0.0
        for p, ob in made:  # laid out in a row to look at
            w = np.ptp(np.array(p.v)[:, 0])
            ob.location = (x + w / 2, 0, 0)
            x += w + 0.5
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(a.blend.resolve()), compress=True)


if __name__ == "__main__":
    main()
