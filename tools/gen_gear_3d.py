"""What the crew carries and picks up, and the hands that hold it, modelled
in Blender -> game/assets/models/gear.glb, with one shared texture for all
of it: game/assets/textures/gear.png (its alpha is the roughness), gear_n.png
(relief; its blue is how metallic it is, the engine only reads red and green)
and gear_e.png (what glows faintly: the labels, the battery's band). Also the
inventory icons (items.png), which are pictures of the same models.

    python tools/gen_gear_3d.py [--blend <file>] [--preview <dir>]

One mesh per piece, named as GearModels asks for it. Real sizes in metres,
in the game's axes: y up, forward is -z. The hands are right hands (the left
is their mirror image) in the space of what they hold; hands and sleeve are
painted pale, to be tinted with the skin and the jacket of each one. --preview
renders the pieces without writing the game's files.

Needs Blender as a Python module: pip install bpy pillow scipy
"""
import argparse
import logging
import math
import tempfile
from contextlib import contextmanager
from pathlib import Path

import bpy
import numpy as np
from PIL import Image

import gen_furniture_3d as F
import gen_items
from furniture_kit import DENSITY, Painter, Piece, Swatch, pack, unit, uvs

TEX, MODELS = F.TEX, F.MODELS
SIZE = 768
## The kit's bevels, wear and grain are made for furniture: these are
## modelled this much bigger and shrunk at the end (640 texels a metre).
BIG = 5.0

BLACK = (40, 40, 43)
RUBBER = (32, 32, 34)
BODY = (66, 66, 70)
TRIM = (46, 46, 50)
SILVER = (168, 170, 174)
BRASS = (200, 160, 74)
ORANGE = (216, 118, 36)
SLATE = (66, 72, 84)
SHELL = (38, 38, 41)
UMATIC = (92, 94, 92)
CREAM = (204, 194, 162)
RED = (178, 38, 30)
SKIN = (238, 228, 222)
CLOTH = (206, 206, 202)
METAL = 0.7

PIECES = []


def piece(fn):
    PIECES.append(fn)
    return fn


# --- pictures ---------------------------------------------------------------------------

def draw_label(s, rgb):
    """The tapes' paper label: a red edge and illegible handwriting."""
    im, d, w, h = F.canvas(s, (226, 218, 196))
    e = max(4, int(h * 0.12))
    d.rectangle([0, 0, w, e], fill=RED)
    d.rectangle([0, h - e, w, h], fill=RED)
    rng = np.random.default_rng(14)
    rows = 2 if s.h > 14 else 1
    for r in range(rows):
        y = h * (0.5 if rows == 1 else 0.34 + 0.34 * r)
        x, pts = w * 0.07, []
        while x < w * (0.72 if r else 0.92):
            pts.append((x, y + rng.uniform(-0.12, 0.12) * h))
            x += w * rng.uniform(0.012, 0.03)
        for a in range(0, len(pts) - 1):
            if a % 7 != 6:  # (the gaps between words)
                d.line([pts[a], pts[a + 1]], fill=(36, 38, 66), width=4)
    return F.done(s, im)


def draw_property(s, rgb):
    """The station's sticker: a 9 and two lines of small print."""
    im, d, w, h = F.canvas(s, (212, 202, 170))
    r = h * 0.2
    x, y = w * 0.18, h * 0.38
    d.ellipse([x - r, y - r, x + r, y + r], outline=(28, 32, 52), width=max(4, int(h * 0.11)))
    d.line([x + r * 0.8, y, x + r * 0.2, h * 0.88], fill=(28, 32, 52), width=max(4, int(h * 0.11)))
    for k, l in enumerate((0.92, 0.8, 0.88)):
        d.line([w * 0.4, h * (0.27 + 0.24 * k), w * l, h * (0.27 + 0.24 * k)], fill=RED if k == 0 else (60, 58, 60), width=4)
    return F.done(s, im)


def draw_spool(s, rgb):
    """Wound tape round a white hub with its teeth, from above."""
    im, d, w, h = F.canvas(s, (17, 15, 16))
    c, m = np.array([w, h]) / 2, min(w, h) / 2
    disc = lambda r, col: d.ellipse([*(c - r * m), *(c + r * m)], fill=col)
    for k in range(5):
        disc(0.98 - 0.09 * k, (40, 28, 24) if k % 2 else (30, 21, 19))
    disc(0.56, (214, 212, 202))
    disc(0.3, (26, 26, 28))
    for k in range(6):
        a = k * math.pi / 3
        v = np.array([math.cos(a), math.sin(a)]) * m
        d.line([*(c + v * 0.17), *(c + v * 0.36)], fill=(214, 212, 202), width=max(4, int(m * 0.1)))
    return F.done(s, im)


def draw_lens(s, rgb):
    """Coated glass: a violet ring, a green one and the light of a window."""
    x, y = (s.u * s.d / s.w - 0.5) * 2, (s.v * s.d / s.h - 0.5) * 2
    r = np.hypot(x, y)[..., None]
    out = np.where(r > 0.72, [0.03, 0.03, 0.04], np.where(r > 0.5, [0.13, 0.1, 0.26], np.where(r > 0.26, [0.05, 0.13, 0.18], [0.02, 0.02, 0.04])))
    gleam = np.exp(-(((x + 0.32) / 0.16) ** 2 + ((y - 0.34) / 0.13) ** 2))[..., None]
    return np.clip(out + gleam * [0.5, 0.58, 0.68], 0, 1)


def draw_bulb(s, rgb):
    """The flashlight's lens: ribbed glass, hot in the middle."""
    x, y = (s.u * s.d / s.w - 0.5) * 2, (s.v * s.d / s.h - 0.5) * 2
    r = np.hypot(x, y)[..., None]
    rib = 0.06 * ((s.x + s.y) % 2)[..., None]
    return np.clip(np.array([1.0, 0.86, 0.6]) * (0.98 - 0.4 * r - rib) + 0.4 * np.exp(-(r / 0.35) ** 2), 0, 1)


def draw_vents(s, rgb):
    return np.where((s.y % 3 == 1)[..., None], rgb * 0.35, rgb)


class GearSwatch(Swatch):
    """The kit's materials and a few more. Sizes here are BIG times real."""
    WEAR = dict(Swatch.WEAR, rubber=0.55, skin=0.0, cloth=0.12, foam=0.0, picture=0.12)
    DIRT = dict(Swatch.DIRT, plastic=0.3, rubber=0.4, skin=0.1, cloth=0.35, picture=0.3)

    def k_rubber(self, rgb, z, rough):
        """A moulded grip: `grip` "dots", "rings" (across) or nothing."""
        g = self.c.get("grip", "")
        if g == "dots":
            m = ((self.x // 2 + self.y // 2) % 2).astype(float)
        elif g == "rings":
            m = (self.y % 4 < 2).astype(float)
        else:
            m = np.zeros((self.h, self.w))
        if g:
            rgb = rgb * (0.72 + 0.62 * m)[..., None]
        return rgb * (1 + 0.06 * self.noise(0.02))[..., None], z + 0.004 * m, rough * 0 + 0.78

    def k_foam(self, rgb, z, rough):
        m = self.rng.random((self.h, self.w))
        return rgb * (0.7 + 0.6 * m)[..., None], z + 0.004 * m, rough * 0 + 1.0

    def k_skin(self, rgb, z, rough):
        """`joints`: where along the finger it folds (0..1 of its length)."""
        rgb = rgb * (1 + 0.025 * self.noise(0.05))[..., None]
        v = (self.h - self.y - 0.5) / self.h
        for j in self.c.get("joints", ()):
            k = np.exp(-((v - j) * self.h / 0.8) ** 2)
            rgb = rgb * (1 - k[..., None] * [0.14, 0.17, 0.18])
            red = np.exp(-((v - j) * self.h / 3.0) ** 2)
            rgb = rgb * (1 - red[..., None] * [0.0, 0.03, 0.035])
            z = z - 0.004 * k
        return rgb, z, rough * 0 + 0.68

    def k_cloth(self, rgb, z, rough):
        """Work jacket; `rib`: a knitted cuff."""
        if self.c.get("rib"):
            m = (self.x % 3 > 0).astype(float)
            return rgb * (0.62 + 0.38 * m)[..., None], z + 0.006 * m, rough * 0 + 1.0
        fold = self.noise(0.04, 0.16)
        weave = ((self.x + self.y) % 2) * 1.0
        return rgb * (0.95 + 0.05 * weave + 0.09 * fold)[..., None], z + 0.008 * fold, rough * 0 + 0.95


# --- parts ------------------------------------------------------------------------------

FORWARD = (-90, 0, 0)  # turns a lathe's y to the front (-z), its z up


@contextmanager
def frame(p, pos, up, out):
    """Local axes: y along `up`, z along `out` (a nail on a fingertip)."""
    out = unit(out)
    up = np.asarray(up, float)
    up = unit(up - out * (up @ out))
    m, t = p._m[-1]
    r = np.stack([np.cross(up, out), up, out], 1)
    p._m.append((m @ r, m @ np.asarray(pos, float) + t))
    yield
    p._m.pop()


def smooth(pts, n):
    """`n` points along a smooth curve through `pts` (Catmull-Rom)."""
    pts = np.asarray(pts, float)
    q = np.concatenate([[2 * pts[0] - pts[1]], pts, [2 * pts[-1] - pts[-2]]])
    out = []
    for t in np.linspace(0, len(pts) - 1, n):
        i = min(int(t), len(pts) - 2)
        f = t - i
        a, b, c, d = q[i:i + 4]
        out.append(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3))
    return np.array(out)


def finger(p, pts, r, nail, joints=(0.42, 0.7), n=8, seg=7):
    """A finger along `pts`, from the knuckle to the tip; `r`: its radius,
    `nail`: which way its nail looks."""
    c = smooth(pts, n)
    end = unit(c[-1] - c[-2])
    f = np.linspace(0, 1, n)
    rad = r * (1.08 - 0.2 * f)
    for j in joints:
        rad = rad * (1 + 0.07 * np.exp(-((f - j) / 0.08) ** 2))
    c = np.concatenate([c, [c[-1] + end * r * 0.45, c[-1] + end * r * 0.78]])
    rad = np.concatenate([rad, [rad[-1] * 0.78, rad[-1] * 0.3]])
    p.tube(c, rad, "skin", SKIN, seg=seg, caps=True, joints=joints, soft=0.5)
    nail = np.asarray(nail, float)
    nail = unit(nail - end * (nail @ end))
    with frame(p, c[n - 1] + end * r * 0.05 + nail * r * 0.56, end, nail):
        p.box((0, 0, 0), (r * 1.15, r * 1.3, r * 0.55), "plastic", (246, 214, 200), b=r * 0.22, skip="z", rough=0.35, wear=0, dirt=0.1, soft=0.5)


def palm(p, c, s, up, out, puff=0.003):
    with frame(p, c, up, out):
        p.cushion((0, 0, 0), s, "skin", SKIN, round_=min(s) * 0.48, puff=puff, seg=(4, 4, 2), soft=0.6)


def screw(p, x, y, z, r=0.0022):
    p.lathe((x, y, z), [(r, 0), (r * 0.7, 0.0008)], "metal", SILVER, seg=6, caps="Y", rough=0.35, rust=9, metal=METAL)


# --- the pieces -------------------------------------------------------------------------

@piece
def flashlight(p):
    """A work torch, the beam forward: a rubber grip with a switch, the
    station's tape round it, a chrome bezel and the reflector inside."""
    with p.at((0, 0, 0), FORWARD):  # y: forward, z: up
        # Tail cap, knurled, with the ring of its cord.
        p.lathe((0, 0, 0), [(0.0115, -0.0845), (0.0155, -0.0825), (0.0172, -0.08), (0.0172, -0.064), (0.0158, -0.062)], "rubber", TRIM, seg=12, caps="y", grip="dots")
        p.tube([(0.004, -0.084, 0), (0.006, -0.092, 0), (0, -0.097, 0), (-0.006, -0.092, 0), (-0.004, -0.084, 0)], 0.0014, "metal", SILVER, seg=4, rust=9, metal=METAL)
        p.lathe((0, 0, 0), [(0.0152, -0.062), (0.0152, 0.03)], "rubber", RUBBER, seg=12, grip="rings")
        for y in (-0.052, -0.0345, -0.017):
            p.lathe((0, y, 0), [(0.0152, -0.0035), (0.0172, -0.002), (0.0172, 0.002), (0.0152, 0.0035)], "rubber", BLACK, seg=12)
        # The station's: cream tape round the neck.
        p.lathe((0, 0, 0), [(0.0163, 0.024), (0.0163, 0.036)], "plastic", CREAM, seg=12, rough=0.7)
        p.lathe((0, 0, 0), [(0.0163, 0.036), (0.0165, 0.052), (0.0165, 0.052), (0.019, 0.058), (0.0255, 0.088), (0.0255, 0.088), (0.0272, 0.09), (0.0272, 0.098)], "rubber", BLACK, seg=12)
        for k in range(6):  # cooling ribs on the head
            a = k * math.pi / 3 + math.pi / 6
            with p.at((math.sin(a) * 0.0222, 0.074, math.cos(a) * 0.0222), (12.5, math.degrees(a), 0)):
                p.box((0, 0, 0), (0.005, 0.028, 0.004), "rubber", TRIM, b=0.001, skip="z")
        p.lathe((0, 0, 0), [(0.0274, 0.098), (0.0284, 0.1), (0.0284, 0.111), (0.027, 0.1135), (0.0238, 0.1135), (0.0238, 0.1135), (0.0226, 0.106)],
                "metal", SILVER, seg=16, rough=0.25, rust=9, metal=METAL)
        # The switch, on top.
        p.box((0, 0.044, 0.0165), (0.0125, 0.026, 0.005), "plastic", TRIM, b=0.0012, skip="z")
        p.box((0, 0.048, 0.0195), (0.008, 0.011, 0.005), "plastic", RED, b=0.001, skip="z")


@piece
def flashlight_lamp(p):
    with p.at((0, 0, 0), FORWARD):
        p.lathe((0, 0, 0), [(0.0236, 0.1075), (0.0236, 0.108)], "picture", (255, 235, 180), seg=12, caps="Y", draw=draw_bulb, rough=0.2, wear=0, dirt=0)


def pack_body(p, led=True):
    """The camcorder's battery pack, 1989: lying flat, contacts to -z."""
    p.box((0, 0.0085, 0), (0.072, 0.017, 0.112), "plastic", SLATE, b=0.003, skip="Y")
    p.box((0, 0.0245, 0), (0.0705, 0.015, 0.1105), "plastic", SLATE, b=0.004, skip="y")
    for i in range(5):  # the grip ribs on top
        p.box((0, 0.0325, 0.006 + i * 0.0085), (0.05, 0.003, 0.0042), "plastic", (92, 98, 112), b=0.0011, skip="y", dirt=0.1)
    # The orange band, all the way round.
    p.box((0, 0.0162, -0.024), (0.0732, 0.0328, 0.021), "plastic", ORANGE, b=0.003, skip="Zz", glow=0.6)
    p.box((0, 0.0329, -0.024), (0.034, 0.0008, 0.0145), "picture", CREAM, b=0, skip="yXxZz", draw=draw_property, rough=0.7)
    # The contacts, in their slot.
    p.box((0, 0.02, -0.0555), (0.052, 0.013, 0.0035), "plastic", (24, 24, 27), b=0.0008, skip="Z")
    for x in (-0.018, 0, 0.018):
        p.box((x, 0.02, -0.0575), (0.009, 0.0085, 0.003), "brass", BRASS, b=0.0008, skip="Z", metal=METAL)
    p.box((0, 0.012, 0.0565), (0.026, 0.007, 0.003), "plastic", TRIM, b=0.0008, skip="z")  # the latch
    if led:
        p.lathe((0.026, 0.0318, 0.046), [(0.0052, 0), (0.0052, 0.0012), (0.0036, 0.0014)], "plastic", (22, 22, 24), seg=8, caps="Y")


@piece
def battery(p):
    pack_body(p)


@piece
def battery_led(p):
    p.lathe((0.026, 0.0328, 0.046), [(0.0034, 0), (0.003, 0.0014), (0.0014, 0.0022)], "plastic", (120, 255, 160), seg=6, caps="Y", wear=0, dirt=0)


@piece
def camcorder(p):
    """A 1989 VHS camcorder, the lens forward: the cassette door on the
    left, the hand strap on the right, the viewfinder at the back left, the
    microphone and the flash over the lens and its battery on the back."""
    p.box((0, -0.004, 0.004), (0.086, 0.1, 0.196), "plastic", BODY, b=0.005)
    p.box((0, 0.004, -0.094), (0.078, 0.082, 0.016), "plastic", TRIM, b=0.004, skip="Z")
    p.box((0, -0.0555, 0.0), (0.05, 0.005, 0.09), "plastic", BLACK, b=0.0015, skip="Y")  # the tripod foot
    # Left side: the cassette door, its window (there is a tape in) and the buttons.
    with p.at((-0.043, 0, 0), (0, -90, 0)):  # x: to the back, z: out
        p.box((0.006, -0.008, 0.0015), (0.128, 0.074, 0.005), "plastic", (76, 76, 80), b=0.0018, skip="z")
        p.box((0.006, 0.004, 0.0042), (0.078, 0.034, 0.0012), "glass", (20, 22, 26), b=0, skip="z")
        for x in (-0.012, 0.024):
            p.box((x, 0.004, 0.0051), (0.026, 0.026, 0.0004), "picture", BLACK, b=0, skip="zXxYy", draw=draw_spool, rough=0.25, wear=0)
        p.box((0.006, -0.032, 0.0044), (0.052, 0.0135, 0.0012), "picture", CREAM, b=0, skip="z", draw=draw_property, rough=0.7)
        for k in range(4):
            p.box((-0.034 + k * 0.0145, 0.0385, 0.0015), (0.011, 0.006, 0.004), "plastic", SILVER if k else RED, b=0.001, skip="z", dirt=0.2)
    # The lens: barrel, focus and zoom rings, hood and glass.
    with p.at((0, 0.008, -0.1), FORWARD):
        p.lathe((0, 0, 0), [(0.0365, -0.002), (0.0365, 0.008), (0.0335, 0.01), (0.0335, 0.01), (0.0335, 0.02)], "plastic", BLACK, seg=14)
        p.lathe((0, 0, 0), [(0.0335, 0.02), (0.037, 0.021), (0.037, 0.021), (0.037, 0.037), (0.037, 0.037), (0.0335, 0.038)], "rubber", RUBBER, seg=14, grip="dots")
        p.lathe((0, 0, 0), [(0.0342, 0.038), (0.0342, 0.043)], "metal", SILVER, seg=14, rough=0.3, rust=9, metal=METAL)
        p.lathe((0, 0, 0), [(0.0335, 0.043), (0.036, 0.0445), (0.036, 0.0445), (0.036, 0.056), (0.036, 0.056), (0.039, 0.06), (0.0435, 0.09), (0.0435, 0.0935), (0.0405, 0.0935), (0.0405, 0.0935), (0.0335, 0.068)],
                "rubber", BLACK, seg=16)
        p.lathe((0, 0, 0), [(0.034, 0.0685), (0.034, 0.069)], "picture", (40, 50, 70), seg=16, caps="Y", draw=draw_lens, rough=0.08, wear=0, dirt=0)
        p.box((0.0365, 0.029, 0.006), (0.006, 0.006, 0.012), "plastic", SILVER, b=0.001, skip="x")  # the focus lever
    # Over the lens: the flash and the microphone in its foam.
    p.box((0.017, 0.0575, -0.082), (0.044, 0.024, 0.034), "plastic", TRIM, b=0.003)
    p.box((0.017, 0.0585, -0.0995), (0.036, 0.0165, 0.002), "picture", (226, 230, 232), b=0, skip="Z", draw=lambda s, rgb: rgb * (0.82 + 0.18 * (s.x % 2))[..., None], rough=0.15, wear=0, dirt=0.1)
    with p.at((-0.0235, 0.063, -0.07), FORWARD):
        p.lathe((0, 0, 0), [(0.008, -0.022), (0.008, 0.004), (0.008, 0.004), (0.0125, 0.007), (0.0135, 0.018), (0.0135, 0.044), (0.011, 0.052), (0.005, 0.055)], "foam", (48, 48, 50), seg=8, caps="yY")
        p.box((0, -0.008, -0.011), (0.008, 0.012, 0.01), "plastic", TRIM, b=0.001)
    # The carrying handle.
    p.tube(smooth([(0, 0.044, -0.052), (0, 0.075, -0.055), (0, 0.0865, -0.04), (0, 0.089, 0.005), (0, 0.0865, 0.05), (0, 0.075, 0.066), (0, 0.044, 0.063)], 13), 0.0072, "plastic", BLACK, seg=8)
    p.tube([(0, 0.0888, -0.026), (0, 0.0893, 0.005), (0, 0.0888, 0.034)], 0.0093, "rubber", RUBBER, seg=8, caps=True, grip="rings")
    # The viewfinder: an arm out of the left side, the tube and its eyecup.
    p.box((-0.042, 0.049, 0.05), (0.03, 0.016, 0.02), "plastic", TRIM, b=0.002)
    with p.at((-0.056, 0.05, 0.06), (90, 0, 0)):  # y: to the back
        p.lathe((0, 0, 0), [(0.0125, -0.05), (0.0155, -0.047), (0.0155, 0.018), (0.0155, 0.018), (0.013, 0.02), (0.013, 0.026), (0.013, 0.026)], "plastic", BODY, seg=10, caps="y")
        p.lathe((0, 0, 0), [(0.013, 0.026), (0.0165, 0.029), (0.021, 0.043), (0.0195, 0.0445), (0.0125, 0.034)], "rubber", RUBBER, seg=10)
        p.lathe((0, 0, 0), [(0.0126, 0.0335), (0.0126, 0.034)], "glass", (60, 78, 92), seg=10, caps="Y")
    # Right side: the grip and the leather strap for the hand.
    p.box((0.0445, -0.002, -0.006), (0.012, 0.074, 0.128), "rubber", RUBBER, b=0.004, skip="x", grip="dots")
    a = np.array([(0.047, -0.073), (0.066, -0.063), (0.079, -0.035), (0.083, -0.004), (0.079, 0.028), (0.066, 0.054), (0.047, 0.063)])
    curve = smooth(np.stack([a[:, 0], np.full(7, -0.006), a[:, 1]], 1), 13)
    side = unit(np.stack([-np.gradient(curve[:, 2]), np.zeros(13), np.gradient(curve[:, 0])], -1))

    def strap(u, v, off=0.0):
        i = np.clip(u, 0, 1) * 12
        k = min(int(i), 11)
        q = curve[k] + (curve[k + 1] - curve[k]) * (i - k)
        w = 0.013 + 0.0045 * math.sin(math.pi * min(max(u, 0), 1))
        return q + [0, (v - 0.5) * 2 * w, 0] - side[k] * off
    p.sheet(lambda u, v: strap(1 - u, v), 12, 1, (0.17, 0.034), "leather", (112, 76, 48), both=True)
    for z in (-0.073, 0.063):
        p.box((0.0475, -0.006, z), (0.006, 0.03, 0.01), "metal", SILVER, b=0.0012, rough=0.3, rust=9, metal=METAL)
    # The back: its battery, upright, and the red button.
    p.box((0, -0.004, 0.103), (0.078, 0.092, 0.006), "plastic", TRIM, b=0.0015, skip="z")
    with p.at((0.0, -0.008, 0.1055), (90, 0, 0), 0.72):
        pack_body(p, led=False)
    with p.at((0.03, 0.036, 0.106), (90, 0, 0)):
        p.lathe((0, 0, 0), [(0.0075, 0), (0.0075, 0.002), (0.0055, 0.0024), (0.0055, 0.0055), (0.004, 0.0062)], "plastic", RED, seg=8, caps="Y")
    # The top: vents, a dial and the bezel of the red light (its child in the game).
    p.box((0.026, 0.0465, 0.03), (0.022, 0.002, 0.06), "picture", TRIM, b=0, skip="y", draw=draw_vents, rough=0.6)
    p.lathe((0.03, 0.0455, -0.04), [(0.0095, 0), (0.0095, 0.006), (0.008, 0.007)], "metal", SILVER, seg=10, caps="Y", rough=0.35, rust=9, metal=METAL)


@piece
def camcorder_tally(p):
    with p.at((0.03, 0.0715, -0.0995), FORWARD):
        p.lathe((0, 0, 0), [(0.0055, -0.012), (0.0055, 0), (0.0035, 0.003)], "plastic", (255, 70, 50), seg=8, caps="yY", wear=0, dirt=0)


def cassette(p, w, h, d, color, window, z_win, reels, reel_r, label, z_label, spine, flap):
    """A cassette lying flat, its spine to +z and the tape's door to -z: the
    top is open over the reels, sunk under the window."""
    b = 0.0016
    deep = 0.0045
    z0, z1 = z_win - window[1] / 2, z_win + window[1] / 2
    zf = -d / 2 + flap
    p.box((0, h / 2 - deep / 2, flap / 2), (w, h - deep, d - flap), "plastic", color, b=b, skip="Y")
    top = h - deep / 2
    opt = dict(b=0.0011, skip="y")
    p.box((0, top, (z1 + d / 2) / 2), (w, deep, d / 2 - z1), "plastic", color, **opt)
    p.box((0, top, (zf + z0) / 2), (w, deep, z0 - zf), "plastic", color, **opt)
    for s in (-1, 1):
        p.box((s * (w + window[0]) / 4, top, z_win), ((w - window[0]) / 2, deep, window[1]), "plastic", color, b=0.0008, skip="yZz")
        screw(p, s * (w / 2 - 0.008), h - 0.0001, zf + 0.008)
        # The groove for the fingers.
        for k in range(4):
            p.box((s * (w / 2 - 0.017), h + 0.0003, d / 2 - 0.016 - k * 0.0052), (0.018, 0.0016, 0.0026), "plastic", color, b=0.0007, skip="y")
    p.box((0, h - deep + 0.0003, z_win), (window[0], 0.0006, window[1]), "plastic", (20, 18, 19), b=0, skip="yXxZz")
    for x in (-reels, reels):
        p.lathe((x, h - deep, z_win), [(reel_r, 0.0004), (reel_r, 0.0024)], "picture", (30, 22, 20), seg=12, caps="Y", draw=draw_spool, rough=0.35, wear=0)
    # A bar of the window between the reels, catching the light.
    p.box((0, h - 0.0012, z_win), (0.007, 0.0016, window[1]), "plastic", tuple(c * 1.5 for c in color), b=0, skip="yZz")
    # The door over the tape, with its gap.
    p.box((0, h / 2, (-d / 2 + zf) / 2 - 0.0004), (w - 0.003, h - 0.0014, flap - 0.0008), "plastic", tuple(c * 1.2 for c in color), b=0.002)
    # Labels: on top and along the spine.
    glow = dict(draw=draw_label, rough=0.85, glow=1.0, b=0)
    p.box((0, h + 0.0002, z_label), (label[0], 0.0004, label[1]), "picture", CREAM, skip="yXxZz", **glow)
    p.box((0, h / 2 - 0.0015, d / 2 + 0.0003), (spine[0], spine[1], 0.0006), "picture", CREAM, skip="zXxYy", **glow)


@piece
def tape(p):
    """A VHS cassette."""
    cassette(p, 0.188, 0.025, 0.104, SHELL, (0.112, 0.04), 0.011, 0.031, 0.0185, (0.15, 0.024), -0.0245, (0.15, 0.0165), 0.013)


@piece
def umatic(p):
    """A U-matic master of Canal 9: bigger, grey, its reels further apart."""
    cassette(p, 0.22, 0.032, 0.14, UMATIC, (0.142, 0.054), 0.017, 0.038, 0.025, (0.17, 0.03), -0.0325, (0.17, 0.021), 0.018)
    # The red button of the studio cassettes, and the channel's sticker.
    p.lathe((0.09, 0.0319, 0.02), [(0.006, 0), (0.006, 0.0016), (0.0045, 0.0022)], "plastic", RED, seg=8, caps="Y")
    p.box((-0.09, 0.0322, 0.017), (0.026, 0.0004, 0.018), "picture", CREAM, b=0, skip="yXxZz", draw=draw_property, rough=0.8, glow=0.6)


# --- the hands --------------------------------------------------------------------------

@piece
def hand_flashlight(p):
    """A fist round the grip: the forearm comes from behind and below, the
    fingers go under and come up on the left, the thumb lies along the top."""
    R = 0.0165
    around = lambda deg, z, r: (math.cos(math.radians(deg)) * (R + r), -math.sin(math.radians(deg)) * (R + r), z)
    for i, (z, r, end) in enumerate(((-0.012, 0.0092, 226), (0.0075, 0.0096, 232), (0.0265, 0.0092, 226), (0.0445, 0.008, 214))):
        a = [around(d, z + 0.016 - 0.02 * k / 4, r * (1.25 if k == 0 else 1.0)) for k, d in enumerate(np.linspace(6, end, 5))]
        finger(p, a, r, np.array(around(end, 0, 1.0)) * [1, 1, 0], n=9)
    palm(p, (0.0315, -0.007, 0.036), (0.03, 0.082, 0.05), (0, 0.08, -1), (0.42, 1, 0))
    # The ball of the thumb and the thumb.
    palm(p, (0.0235, 0.012, 0.046), (0.027, 0.054, 0.027), (-0.12, 0.1, -1), (0.4, 1, 0))
    finger(p, [(0.0225, 0.0165, 0.036), (0.0155, 0.0235, 0.013), (0.0085, 0.0262, -0.007), (0.0045, 0.0262, -0.021)], 0.0104, (0.1, 1, 0), joints=(0.55,), n=7)
    p.tube(smooth([(0.031, -0.004, 0.06), (0.0365, -0.012, 0.084), (0.044, -0.026, 0.115), (0.052, -0.041, 0.142)], 5), [0.0235, 0.0245, 0.0235, 0.0245, 0.0255], "skin", SKIN, seg=9, soft=0.6)


@piece
def hand_camcorder(p):
    """The hand between the camcorder and its strap: the palm on the grip,
    the fingers up and over the top edge, the thumb at the back."""
    for i, (z, r, over) in enumerate(((0.031, 0.0092, 0.022), (0.0115, 0.0096, 0.019), (-0.008, 0.0092, 0.021), (-0.0265, 0.008, 0.026))):
        a = [(0.0605, 0.016, z + 0.004), (0.0625, 0.036, z), (0.0565, 0.0525 - i * 0.0005, z - 0.004), (0.041, 0.0575, z - 0.007), (over, 0.0545, z - 0.009)]
        finger(p, a, r, (0, 1, 0), n=9)
    palm(p, (0.0635, -0.008, 0.006), (0.086, 0.074, 0.026), (0, 1, -0.05), (1, 0, 0))
    palm(p, (0.0595, -0.006, 0.039), (0.026, 0.056, 0.026), (0, 1, 0.3), (1, 0, 0.3))
    finger(p, [(0.058, 0.002, 0.046), (0.0565, 0.019, 0.068), (0.052, 0.03, 0.087), (0.047, 0.035, 0.1)], 0.0102, (1, 0.5, 0.1), joints=(0.55,), n=7)
    p.tube(smooth([(0.064, -0.034, 0.014), (0.068, -0.06, 0.026), (0.0745, -0.086, 0.044), (0.082, -0.108, 0.064)], 5), [0.0225, 0.0235, 0.0225, 0.0235, 0.0245], "skin", SKIN, seg=9, soft=0.6)


@piece
def hand_open(p):
    """Reaching: palm down over something flat held in front (its top at
    y = -0.008), the fingers on it and the thumb under its left side."""
    for i, (x, r, l) in enumerate(((-0.026, 0.0092, 0.94), (-0.007, 0.0096, 1.03), (0.012, 0.0092, 0.97), (0.0295, 0.008, 0.78))):
        f = (i - 1.2) * 0.12
        a = [(x * 0.92, 0.0165, 0.028), (x + f * 0.012, 0.0215, 0.004), (x + f * 0.035, 0.018, -0.026 * l), (x + f * 0.05, 0.007, -0.046 * l), (x + f * 0.055, -0.0005, -0.054 * l)]
        finger(p, a, r, (0, 0.5, -1), n=9)
    palm(p, (0.001, 0.0125, 0.058), (0.08, 0.084, 0.027), (0, 0.1, -1), (0, 1, 0.1))
    palm(p, (-0.026, 0.004, 0.066), (0.028, 0.058, 0.027), (-0.35, -0.1, -1), (0, 1, 0))
    finger(p, [(-0.031, 0.002, 0.05), (-0.045, -0.011, 0.026), (-0.048, -0.024, 0.004), (-0.043, -0.034, -0.012)], 0.0102, (-1, -0.2, 0), joints=(0.55,), n=7)
    p.tube(smooth([(0.001, 0.012, 0.086), (0.004, 0.009, 0.112), (0.008, 0.002, 0.14), (0.012, -0.006, 0.165)], 5), [0.0235, 0.0245, 0.0235, 0.0245, 0.0255], "skin", SKIN, seg=9, soft=0.6)


@piece
def sleeve(p):
    """The jacket's: the knitted cuff at the origin, back along +z."""
    with p.at((0, 0, 0), (90, 0, 0)):  # y: to the elbow
        p.lathe((0, 0, 0), [(0.0275, 0.012), (0.029, 0.0), (0.0315, -0.001), (0.033, 0.004), (0.0335, 0.03), (0.034, 0.036)], "cloth", CLOTH, seg=14, rib=True)
        wave = lambda a, y: 1 + 0.05 * math.sin(3 * a + y * 40) + 0.04 * math.sin(2 * a - y * 63 + 1)
        ys = np.array([0.034, 0.04, 0.056, 0.075, 0.095, 0.12, 0.15, 0.19, 0.24, 0.31, 0.4])
        rs = np.array([0.034, 0.041, 0.045, 0.0425, 0.0465, 0.0445, 0.049, 0.048, 0.053, 0.056, 0.061])
        p.lathe((0, 0, 0), list(zip(rs, ys)), "cloth", CLOTH, seg=14, ripple=wave)


# --- output -----------------------------------------------------------------------------

def channel(pieces, key, size, colour=None):
    """A texture layer of a number each chart carries (metal, glow, soft)."""
    out = np.zeros((size, size) if colour is None else (size, size, 3), np.float32)
    for p in pieces:
        for c in p.charts:
            if c.get(key):
                w, h = (c["ph"], c["pw"]) if c["lie"] else (c["pw"], c["ph"])
                box = (slice(max(0, c["y0"] - 1), c["y0"] + h + 1), slice(max(0, c["x"] - 1), c["x"] + w + 1))
                out[box] = c[key] if colour is None else colour[box] * c[key]
    return out


def icons(made, material):
    """items.png: each thing photographed from its best side."""
    from mathutils import Matrix, Vector
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 24
    s.render.film_transparent = True
    s.render.resolution_x = s.render.resolution_y = 128
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("icons")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.95, 1.0, 1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 1.1
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 6.0
    s.collection.objects.link(cam)
    s.collection.objects.link(sun)
    s.camera = cam
    cam.data.type = "ORTHO"
    # item -> (its pieces, where it is seen from (game axes), roll in degrees)
    views = {"flashlight": (("flashlight", "flashlight_lamp"), (-1.0, 0.75, -0.45), 142), "camcorder": (("camcorder", "camcorder_tally"), (-1.0, 0.5, -0.75), 0),
             "battery": (("battery", "battery_led"), (-0.55, 1.0, 0.75), 0), "tape": (("tape",), (0.0, 1.0, 0.42), 0)}
    out = {}
    for item, (names, eye, roll) in views.items():
        pts = []
        for p, ob in made:
            ob.hide_render = p.name not in names
            if not ob.hide_render:
                pts.append(F.to_blender(p.v))
        pts = np.concatenate(pts)
        look = Vector(F.to_blender(unit(eye)))
        rot = look.to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(math.radians(roll), 3, "Z")
        q = pts @ np.array(rot)
        mid = Vector((q.min(0) + q.max(0)) / 2)
        cam.data.ortho_scale = np.ptp(q[:, :2], axis=0).max() * 1.1
        cam.matrix_world = Matrix.Translation(rot @ (mid + Vector((0, 0, 5)))) @ rot.to_4x4()
        sun.matrix_world = (rot @ Matrix.Rotation(math.radians(-40), 3, "X") @ Matrix.Rotation(math.radians(-25), 3, "Y")).to_4x4()
        s.render.filepath = str(Path(bpy.app.tempdir) / f"{item}.png")
        bpy.ops.render.render(write_still=True)
        out[item] = Image.open(s.render.filepath).convert("RGBA")
    for _p, ob in made:
        ob.hide_render = False
    s.render.film_transparent = False
    return gen_items.sheet(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", type=Path)
    ap.add_argument("--preview", type=Path)
    ap.add_argument("--samples", type=int, default=64)
    a = ap.parse_args()
    pieces = []
    for fn in PIECES:
        p = Piece(fn.__name__, floor=False)
        with p.at(scale=BIG):
            fn(p)
        pieces.append(p)
    density = DENSITY
    while (used := pack(pieces, SIZE, density)) is None:
        density *= 0.98
    print(f"{len(pieces)} pieces, {sum(len(p.charts) for p in pieces)} charts, {density * BIG:.0f} texels/m, rows used {used}/{SIZE}")
    print("  " + ", ".join(f"{p.name} {p.tris()}" for p in pieces))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    logging.disable(logging.INFO)  # (the exporter's chatter)
    ao = F.bake_ao(pieces, SIZE, a.samples)
    # Fingers, nails and palms run into each other: without this their seams
    # come out black.
    soft = channel(pieces, "soft", SIZE)
    ao = soft + (1 - soft) * ao
    for p in pieces:
        p.v = [v / BIG for v in p.v]
    made = [(p, F.add_mesh(p.name, np.array(p.v), p.faces, uvs(p, SIZE), np.array(p.n))) for p in pieces]
    paint = Painter(SIZE, density, GearSwatch)
    n = 0
    for p in pieces:
        for c in p.charts:
            n += 1
            paint.paint(c, n)
    colour, normal = paint.finish(ao)
    show = Path(tempfile.mkdtemp())  # (Blender does read the normals' blue)
    Image.fromarray(colour, "RGBA").save(show / "gear.png")
    Image.fromarray(normal, "RGB").save(show / "gear_n.png")
    normal[..., 2] = (channel(pieces, "metal", SIZE) * 255).round().astype(np.uint8)
    glow = channel(pieces, "glow", SIZE, colour[..., :3]).round().astype(np.uint8)
    tex = a.preview or TEX
    tex.mkdir(parents=True, exist_ok=True)
    Image.fromarray(colour, "RGBA").save(tex / "gear.png")
    Image.fromarray(normal, "RGB").save(tex / "gear_n.png")
    Image.fromarray(glow, "RGB").save(tex / "gear_e.png")
    if not a.preview:
        path = MODELS / "gear.glb"
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE",
                                  export_animations=False, export_tangents=False, export_skins=False, export_apply=False)
        print(f"{path.name} {path.stat().st_size // 1024} KB")
    m = F.show_material("gear", show)
    for _p, ob in made:
        ob.data.materials.append(m)
    icons(made, m).save(tex / "items.png")
    if a.preview:
        F.preview(made, a.preview, 420, cols=4, rows=3)
    if a.blend:
        x = 0.0
        for p, ob in made:  # laid out in a row to look at
            w = np.ptp(np.array(p.v)[:, 0])
            ob.location = (x + w / 2, 0, 0)
            x += w + 0.08
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(a.blend.resolve()), compress=True)


if __name__ == "__main__":
    main()
