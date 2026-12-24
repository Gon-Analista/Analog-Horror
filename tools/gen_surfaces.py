"""The big surfaces of both maps: walls, floors and ceilings of the house
and of Canal 9, at the furniture's level of detail (gen_furniture_3d.py):
small patterns, worn by use, with a height map of their own.

    python tools/gen_surfaces.py [name ...] [--out <dir>]

Each writes game/assets/textures/<name>.png (roughness in the alpha) and
<name>_n.png (relief); Level.mat() finds the second one and uses both.
Everything tiles: walls every 4 m across (2.6 m tall, floor to ceiling),
floors and ceilings every 4 m both ways (Level.SURFACE_SIZE).
Deterministic. Needs numpy, pillow and scipy.
"""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

OUT = Path(__file__).resolve().parent.parent / "game" / "assets" / "textures"
D = 128             # texels per metre
SIDE = 4            # metres each repeats in
TALL = 2.6          # metres, floor to ceiling
W = SIDE * D
WALL_H = round(TALL * D)
FINE = 6            # drawn this many times bigger, then reduced


class Surface:
    """A sheet being painted: colour, height (metres) and roughness, with
    its texels' places in metres (x to the right, y down for floors; `up`
    from the floor for walls)."""

    def __init__(self, seed, color, h=W, rough=0.85):
        self.rng = np.random.default_rng(seed)
        self.h, self.w = h, W
        y, x = np.mgrid[0:h, 0:W]
        self.x, self.y = (x + 0.5) / D, (y + 0.5) / D
        self.up = h / D - self.y
        self.wall = h != W
        self.rgb = np.ones((h, W, 3)) * np.array(color, float) / 255
        self.z = np.zeros((h, W))
        self.rough = np.full((h, W), float(rough))

    def noise(self, sy, sx=None):
        """Soft tileable noise, deviation 1; sizes in metres."""
        sx = sy if sx is None else sx
        a = self.rng.standard_normal((self.h, self.w))
        g = gaussian_filter(a, (sy * D, sx * D), mode="wrap")
        return (g - g.mean()) / g.std()

    def cloud(self, size):
        return (self.noise(size) + 0.5 * self.noise(size / 2) + 0.25 * self.noise(size / 4)) / 1.15

    def wrap(self, x):
        """Distance across from `x` metres, round the edge."""
        return (self.x - x + SIDE / 2) % SIDE - SIDE / 2

    def shade(self, m):
        self.rgb *= np.asarray(m)[..., None]

    def tint(self, color, k):
        k = np.clip(k, 0, 1)[..., None]
        self.rgb = self.rgb * (1 - k) + np.array(color, float) / 255 * k

    def stamp(self, draw, tile_w, tile_h):
        """A pattern drawn once, `draw(ImageDraw, texels per metre)` on a
        tile of that size, repeated: its coverage 0..1."""
        s = D * FINE
        tw, th = round(tile_w * D), round(tile_h * D)
        im = Image.new("L", (tw * FINE, th * FINE), 0)
        draw(ImageDraw.Draw(im), s)
        a = np.asarray(im.resize((tw, th), Image.BOX), float) / 255
        return np.tile(a, (self.h // th + 1, self.w // tw + 1))[:self.h, :self.w]

    # --- age ---

    def damp(self, amount=1.0):
        """Water that came through from above and dried: a few stains, their
        edge darker than their inside, thin runs under them."""
        n = self.cloud(0.35)
        if self.wall:
            n = n + 1.4 * np.clip((self.up - 1.9) / 0.7, -1.5, 1)
        inside = np.clip((n - 1.75) / 0.5, 0, 1) * amount
        edge = np.exp(-((n - 1.75) / 0.07) ** 2) * amount
        self.tint((104, 82, 46), 0.34 * inside + 0.4 * edge * np.clip(0.6 + 0.4 * self.noise(0.04), 0, 1))
        self.rough += 0.08 * inside
        if self.wall:
            for _ in range(int(self.rng.integers(4, 8))):
                x, top, run = self.rng.uniform(0, SIDE), self.rng.uniform(0, 0.3), self.rng.uniform(0.3, 1.5)
                dist = np.abs(self.wrap(x) + 0.012 * np.sin(self.y * 9 + x * 7))
                k = np.exp(-(dist / self.rng.uniform(0.006, 0.02)) ** 2) * np.clip((self.y - top) / 0.1, 0, 1) * np.clip(1 - (self.y - top) / run, 0, 1)
                self.tint((78, 62, 38), 0.3 * k * amount)

    def soil(self, amount=1.0):
        """Uneven dust and hands; on walls, darker by the floor and ceiling."""
        self.shade(1 + 0.06 * self.cloud(0.3) + 0.03 * self.noise(0.03))
        if self.wall:
            low = np.clip(1 - self.up / 0.45, 0, 1) ** 1.5
            high = np.clip(1 - self.y / 0.35, 0, 1) ** 1.5
            self.shade(1 - amount * (0.34 * low + 0.26 * high) * np.clip(0.9 + 0.25 * self.noise(0.08), 0, 1.4))

    def cracks(self, count, length=0.9, depth=0.002):
        """Thin cracks that wander and fork."""
        todo = [(self.rng.uniform(0, W), self.rng.uniform(0, self.h), self.rng.uniform(0, 6.28), length * D) for _ in range(count)]
        while todo:
            x, y, a, left = todo.pop()
            while left > 0:
                a += self.rng.normal(0, 0.28)
                x, y, left = x + math.cos(a), y + math.sin(a), left - 1
                i, j = int(y), int(x) % W
                if self.wall and not 0 <= i < self.h:
                    break
                self.rgb[i % self.h, j] *= 0.72
                self.z[i % self.h, j] -= depth
                if self.rng.random() < 0.012:
                    todo.append((x, y, a + self.rng.choice([-0.9, 0.9]), left * 0.5))

    def finish(self, shade=2.2):
        """Colour with the hollows darkened by `shade` (as the furniture's
        baked shade) and the relief's normals."""
        hollow = np.zeros_like(self.z)
        for s in (1.5, 4, 10):
            hollow += np.clip(gaussian_filter(self.z, s, mode="wrap") - self.z, 0, None) / (s / D)
        self.shade(np.clip(1 - shade * hollow, 0.35, 1))
        self.rgb = self.rgb * (1 + self.rng.uniform(-0.035, 0.035, (self.h, self.w, 1)))
        rgb = np.round(np.clip(self.rgb, 0, 1) * 48) / 48
        zz = self.z * D
        gx = (np.roll(zz, -1, 1) - np.roll(zz, 1, 1)) / 2
        gy = np.gradient(zz, axis=0) if self.wall else (np.roll(zz, -1, 0) - np.roll(zz, 1, 0)) / 2
        n = np.stack([-gx, gy, np.ones_like(gx)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        colour = np.concatenate([rgb, np.clip(self.rough, 0.08, 1)[..., None]], -1)
        return (colour * 255).round().astype(np.uint8), ((n * 0.5 + 0.5) * 255).round().astype(np.uint8)


# --- the house: paper and plaster ----------------------------------------------------

STRIP = 0.5  # width of a roll of wallpaper


def paper_age(s, plaster=(150, 141, 120)):
    """Seams between the strips, bubbles where the paste let go, and torn
    edges hanging from a seam with the plaster behind."""
    x = s.x % STRIP
    seam = np.minimum(x, STRIP - x)
    s.shade(1 - 0.22 * (seam < 0.6 / D) * np.clip(0.7 + 0.5 * s.noise(0.15, 0.02), 0, 1))
    lift = np.exp(-(seam / 0.02) ** 2) * np.clip(s.noise(0.2, 0.05), 0, 2)
    s.z += 0.0016 * lift + 0.0012 * np.clip(s.noise(0.07) - 1.0, 0, 2)
    s.shade(1 - 0.05 * lift)
    s.soil()
    s.damp()
    torn = np.zeros((s.h, s.w), bool)
    for _ in range(5):
        at = STRIP * s.rng.integers(0, round(SIDE / STRIP))
        top, long, wide = s.rng.uniform(0.1, 1.0), s.rng.uniform(0.18, 0.5), s.rng.uniform(0.04, 0.12)
        t = (s.y - top) / long
        d = s.wrap(at)
        # A strip torn down from the top: wider as it goes, ragged.
        half = wide * np.clip(t, 0, 1) ** 0.6 * (1 + 0.25 * s.noise(0.02)) * ((t > 0) & (t < 1 + 0.12 * s.noise(0.03)))
        torn |= (d > -0.004) & (d < half)
    grey = np.array(plaster) / 255 * (1 + 0.05 * s.noise(0.05) + 0.04 * s.noise(0.01))[..., None]
    s.rgb = np.where(torn[..., None], grey, s.rgb)
    s.z = np.where(torn, -0.0025 + 0.0004 * s.noise(0.015), s.z)
    s.rough = np.where(torn, 0.97, s.rough)
    rim = gaussian_filter(torn.astype(float), 1.0, mode="wrap") * ~torn
    s.rgb = s.rgb * (1 + 0.5 * np.clip(rim * 2, 0, 1))[..., None]  # the paper's white edge


def petal(d, s, cx, cy, ang, long, wide, fill=255):
    """A pointed leaf from (cx, cy) outwards; angle from straight up."""
    pts = []
    for k in range(25):
        t = k / 24 * 2
        u = t if t <= 1 else 2 - t
        side = wide / 2 * math.sin(math.pi * u ** 0.75) * (1 if t <= 1 else -1)
        px, py = side, -long * u
        pts.append(((cx + px * math.cos(ang) - py * math.sin(ang)) * s, (cy + px * math.sin(ang) + py * math.cos(ang)) * s))
    d.polygon(pts, fill=fill)


def damask(d, s, cx, cy, k=1.0):
    """A palmette over two curling leaves."""
    for a, long, wide in ((0, 0.062, 0.022), (0.55, 0.052, 0.018), (-0.55, 0.052, 0.018), (1.1, 0.044, 0.016), (-1.1, 0.044, 0.016)):
        petal(d, s, cx, cy, a, long * k, wide * k)
    for sg in (-1, 1):
        petal(d, s, cx, cy + 0.012 * k, sg * 2.2, 0.05 * k, 0.017 * k)
        d.arc([(cx + sg * 0.03 * k - 0.02 * k) * s, (cy + 0.015 * k) * s, (cx + sg * 0.03 * k + 0.02 * k) * s, (cy + 0.055 * k) * s], 0, 360, fill=255, width=max(1, int(0.006 * k * s)))
    petal(d, s, cx, cy + 0.03 * k, math.pi, 0.045 * k, 0.014 * k)
    d.ellipse([(cx - 0.008 * k) * s, (cy - 0.004 * k) * s, (cx + 0.008 * k) * s, (cy + 0.014 * k) * s], fill=0)


def ogee(d, s, w, h):
    """The lattice of curves round each palmette, half dropped."""
    for off in (0, 1):
        for sg in (-1, 1):
            pts = [((w / 2 * off + sg * w / 4 * (1 - math.cos(t * 2 * math.pi)) / 1) * s, (t * h) * s) for t in np.linspace(-0.1, 1.1, 60)]
            for dx in (-w, 0, w):
                d.line([(p[0] + dx * s, p[1]) for p in pts], fill=150, width=int(0.007 * s), joint="curve")


def wallpaper():
    """The hall and the living room: green damask, its gilt gone dull."""
    s = Surface(11, (74, 88, 68), WALL_H, 0.86)
    tw, th = 0.25, 0.3125

    def draw(d, k):
        ogee(d, k, tw, th)
        for cx, cy in ((tw / 2, th / 2), (0, 0), (tw, 0), (0, th), (tw, th)):
            damask(d, k, cx, cy, 1.12)
    m = s.stamp(draw, tw, th)
    s.shade(1 + 0.03 * np.sin(s.x * 2 * math.pi / 0.0625))
    rub = np.clip(0.85 + 0.22 * s.cloud(0.25), 0.3, 1.1)
    s.tint((132, 122, 78), 0.62 * m * rub)
    s.z += 0.0005 * m
    s.rough -= 0.2 * m * rub
    paper_age(s)
    return s


def wallpaper_bed():
    """Bedrooms: old rose stripes with a sprig between them."""
    s = Surface(12, (112, 62, 56), WALL_H, 0.88)
    tw, th = 0.125, 0.15625
    band = s.x % tw
    s.shade(np.where(np.abs(band - tw / 2) < 0.024, 0.84, 1.0))
    pin = np.abs(np.abs(band - tw / 2) - 0.027) < 0.45 / D * 1.2

    def sprig(d, k):
        for a, long in ((0, 0.03), (0.8, 0.024), (-0.8, 0.024)):
            petal(d, k, tw / 2, th * 0.45, a, long, 0.011)
        d.line([(tw / 2 * k, th * 0.45 * k), ((tw / 2 + 0.004) * k, th * 0.72 * k)], fill=200, width=int(0.005 * k))
        for sg in (-1, 1):
            petal(d, k, tw / 2, th * 0.64, sg * 1.2, 0.02, 0.009, 200)
    m = s.stamp(sprig, tw, th)
    rub = np.clip(0.85 + 0.22 * s.cloud(0.25), 0.3, 1.1)
    s.tint((168, 136, 100), 0.55 * pin * rub)
    s.tint((176, 146, 112), 0.7 * m * rub)
    s.z += 0.0004 * m
    paper_age(s)
    return s


def wallpaper_kid():
    """The children's rooms: a night sky, with little stars and moons."""
    s = Surface(13, (84, 106, 126), WALL_H, 0.88)
    size = 1.0

    def draw_with(kind):
        rng = np.random.default_rng(5)
        spots = []

        def draw(d, k):
            tries = 0
            while len(spots) < 46 and tries < 4000:
                tries += 1
                x, y = rng.uniform(0.05, size - 0.05, 2)
                if all(math.hypot(x - q[0], y - q[1]) > 0.115 for q in spots):
                    spots.append((x, y, rng.uniform(0, 1), rng.uniform(-0.4, 0.4)))
            for x, y, what, a in spots:
                if what < 0.62 and kind == "star":
                    r = 0.018 + 0.016 * what
                    pts = [((x + math.sin(a + i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.45)) * k, (y - math.cos(a + i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.45)) * k) for i in range(10)]
                    d.polygon(pts, fill=255)
                elif 0.62 <= what < 0.76 and kind == "star":
                    d.ellipse([(x - 0.034) * k, (y - 0.034) * k, (x + 0.034) * k, (y + 0.034) * k], fill=255)
                    d.ellipse([(x - 0.012) * k, (y - 0.04) * k, (x + 0.05) * k, (y + 0.024) * k], fill=0)
                elif what >= 0.76 and kind == "cloud":
                    for dx, dy, r in ((-0.03, 0.004, 0.016), (0, -0.006, 0.024), (0.03, 0.004, 0.017)):
                        d.ellipse([(x + dx - r) * k, (y + dy - r) * k, (x + dx + r) * k, (y + dy + r) * k], fill=255)
                    d.rectangle([(x - 0.036) * k, (y + 0.004) * k, (x + 0.036) * k, (y + 0.02) * k], fill=255)
        return draw
    rub = np.clip(0.88 + 0.2 * s.cloud(0.25), 0.3, 1.1)
    star = s.stamp(draw_with("star"), size, size)
    s.tint((190, 168, 96), 0.85 * star * rub)
    s.tint((150, 160, 162), 0.75 * s.stamp(draw_with("cloud"), size, size) * rub)
    s.z += 0.0004 * star
    paper_age(s)
    # Crayon at a child's height.
    im = Image.new("L", (W, WALL_H), 0)
    d = ImageDraw.Draw(im)
    for _ in range(4):
        x, y, a = s.rng.uniform(20, W - 60), WALL_H - s.rng.uniform(0.35, 0.85) * D, 0.0
        pts = []
        for i in range(60):
            a += s.rng.normal(0.25, 0.5)
            x, y = np.clip(x + 3 * math.cos(a), 4, W - 5), y + 2.4 * math.sin(a)
            pts.append((x, y))
        d.line(pts, fill=200)
    s.tint((116, 44, 40), 0.7 * np.asarray(im, float) / 255)
    return s


def wallpaper_study():
    """The study: dark green, a small gilt trellis."""
    s = Surface(14, (44, 60, 50), WALL_H, 0.84)
    t = 0.125

    def draw(d, k):
        for a, b in (((0, 0), (t, t)), ((t, 0), (0, t))):
            d.line([(a[0] * k, a[1] * k), (b[0] * k, b[1] * k)], fill=140, width=int(0.006 * k))
        for x, y in ((0, 0), (t, 0), (0, t), (t, t), (t / 2, t / 2)):
            d.ellipse([(x - 0.009) * k, (y - 0.009) * k, (x + 0.009) * k, (y + 0.009) * k], fill=255)
        for x, y in ((t / 2, 0.012), (0, t / 2 + 0.012), (t, t / 2 + 0.012)):
            petal(d, k, x, y + 0.012, 0, 0.03, 0.014, 220)
    m = s.stamp(draw, t, t)
    rub = np.clip(0.85 + 0.22 * s.cloud(0.25), 0.3, 1.1)
    s.tint((128, 108, 62), 0.6 * m * rub)
    s.rough -= 0.25 * m * rub
    s.z += 0.0004 * m
    paper_age(s, (128, 122, 104))
    return s


def tiles(s, tw, th, joint=0.004, bevel=0.007, lip=0.0025, half=False, top=None):
    """Lays tiles: number of each, distance to its edge, and their relief."""
    row = np.floor(s.y / th).astype(int)
    x = s.x + (tw / 2 * (row % 2) if half else 0)
    col = np.floor(x / tw).astype(int) % round(SIDE / tw)
    u, v = x % tw, s.y % th
    edge = np.minimum(np.minimum(u, tw - u), np.minimum(v, th - v)) - joint / 2
    n = row * 131 + col
    z = lip * np.clip(edge / bevel, 0, 1) ** 0.6
    return n, edge, z


def each(s, n, lo, hi):
    """A random value for each tile."""
    return s.rng.uniform(lo, hi, int(n.max()) + 1)[n]


def wall_tile():
    """Kitchens and bathrooms: small glazed tiles to 1.3 m, some cracked,
    chipped or gone; oil paint over plaster above."""
    s = Surface(15, (156, 146, 112), WALL_H, 0.6)
    s.z += 0.0006 * s.noise(0.05) + 0.0002 * s.noise(0.01)
    s.shade(1 + 0.05 * s.cloud(0.4))
    # Paint coming off in flakes.
    flake = s.noise(0.035) + 0.5 * s.noise(0.01) + 1.3 * s.cloud(0.4) > 3.9
    s.rgb = np.where(flake[..., None], np.array([0.52, 0.5, 0.44]) * (1 + 0.05 * s.noise(0.01))[..., None], s.rgb)
    s.z -= 0.0018 * flake
    s.rough = np.where(flake, 0.95, s.rough)
    low = s.up < 1.3
    t = Surface(16, (178, 176, 160), WALL_H, 0.24)
    t.y = (1.3 - t.up)  # (rows start at the top of the tiling)
    n, edge, z = tiles(t, 0.125, 0.125, half=False)
    n = n - n.min()
    glaze = each(t, n, 0.9, 1.05)
    t.shade(glaze)
    t.tint((150, 134, 92), np.clip(each(t, n, -0.6, 0.35), 0, 1))
    t.shade(1 + 0.03 * t.noise(0.04))
    tilt = each(t, n, -1, 1) * 0.004 * ((t.x % 0.125) - 0.0625) + each(t, n, -1, 1) * 0.004 * ((t.y % 0.125) - 0.0625)
    t.z = z + tilt * 1.5
    gone = each(t, n, 0, 1) < 0.012
    grout = (edge <= 0) | gone
    t.rgb = np.where(grout[..., None], np.array([0.33, 0.31, 0.26]) * (1 + 0.12 * t.noise(0.02))[..., None], t.rgb)
    t.z = np.where(gone, -0.002 + 0.0006 * t.noise(0.012), t.z)
    t.rough = np.where(grout, 0.95, t.rough)
    broken = each(t, n, 0, 1) < 0.05
    a = each(t, n, 0, 3.14)
    line = np.abs(((t.x % 0.125) - 0.0625) * np.cos(a) + ((t.y % 0.125) - 0.0625) * np.sin(a) + 0.006 * t.noise(0.02)) < 0.45 / D
    hair = broken & line & ~grout
    t.rgb[hair] *= 0.45
    t.z[hair] -= 0.001
    grime = np.clip(1 - np.clip(edge, 0, None) / 0.012, 0, 1) * np.clip(0.4 + 0.5 * t.noise(0.12), 0, 1)
    t.tint((70, 62, 40), 0.45 * grime)
    s.rgb, s.z, s.rough = (np.where(low[..., None], t.rgb, s.rgb), np.where(low, t.z + 0.004, s.z), np.where(low, t.rough, s.rough))
    s.soil(1.1)
    s.damp(0.8)
    return s


def boards(s, rows, tone, spread, gloss=0.45, warm=0.06):
    """Floorboards along x: each its own grain, tone and ends."""
    wide = SIDE / rows
    row = np.floor(s.y / wide).astype(int)
    v = s.y % wide
    grain = np.zeros((s.h, s.w))
    tones = np.ones((s.h, s.w))
    gap = np.minimum(v, wide - v) < 0.9 / D
    nails = np.zeros((s.h, s.w), bool)
    red = np.zeros((s.h, s.w))
    warp = 0.012 * s.noise(0.02, 0.35)
    for r in range(rows):
        m = row == r
        cuts = np.sort((s.rng.uniform(0, SIDE) + np.array([0, s.rng.uniform(1.3, 2.7)])) % SIDE)
        part = np.where((s.x >= cuts[0]) & (s.x < cuts[1]), 1, 0)
        for k in (0, 1):
            q = m & (part == k)
            c, bend = s.rng.uniform(-0.3, 1.3) * wide, s.rng.uniform(0.6, 1.4)
            # Rings cut lengthwise: long narrow ovals round a heart.
            d = np.abs(v - c + warp * bend) + 0.02 * np.sin(s.x * 2 * math.pi / SIDE * s.rng.integers(1, 4) + s.rng.uniform(0, 6))
            grain[q] = np.sin(d[q] * 2 * math.pi / s.rng.uniform(0.013, 0.022))
            tones[q] = s.rng.uniform(1 - spread, 1 + spread)
            red[q] = s.rng.uniform(-warm, warm)
        for c in cuts:
            gap |= m & (np.abs(s.wrap(c)) < 0.6 / D)
            for dx in (-0.03, 0.03):
                for dv in (0.25, 0.75):
                    nails |= m & (np.hypot(s.wrap((c + dx) % SIDE), v - dv * wide) < 0.7 / D)
    fibre = s.noise(0.003, 0.06)
    s.rgb = np.ones_like(s.rgb) * np.array(tone) / 255
    s.shade(tones * (1 + 0.09 * grain + 0.06 * fibre))
    s.rgb *= np.stack([1 + red, 1 + 0 * red, 1 - red], -1)
    for _ in range(rows * 2):  # knots
        kx, ky = s.rng.uniform(0, SIDE), s.rng.uniform(0, SIDE)
        r = np.hypot(s.wrap(kx) / 2.2, s.y - ky)
        s.shade(1 - 0.5 * np.exp(-(r / 0.009) ** 2) - 0.14 * np.exp(-((r - 0.018) / 0.005) ** 2))
    crown = 1 - (2 * v / wide - 1) ** 2  # each board a little cupped
    s.z = 0.0016 * np.clip(crown * 3, 0, 1) + 0.0003 * grain + 0.0003 * fibre + 0.0009 * (tones - 1) / max(spread, 1e-3)
    s.z[gap] = -0.004
    s.shade(np.where(gap, 0.36, 1.0))
    s.shade(np.where(nails, 0.45, 1.0))
    s.z -= 0.0012 * nails
    # The varnish is left where nobody walks.
    worn = np.clip(0.5 + 0.55 * s.cloud(0.45), 0, 1)
    s.tint((126, 104, 78), 0.2 * worn)
    s.rough = 0.92 - gloss * (1 - worn) - 0.04 * grain
    s.rough = np.where(gap, 1.0, s.rough)
    for _ in range(26):  # scratches
        x, y, a, l = s.rng.uniform(0, SIDE), s.rng.uniform(0, SIDE), s.rng.normal(0, 0.5), s.rng.uniform(0.05, 0.3)
        dy = (s.y - y + SIDE / 2) % SIDE - SIDE / 2
        along, off = s.wrap(x) * math.cos(a) + dy * math.sin(a), -s.wrap(x) * math.sin(a) + dy * math.cos(a)
        m = (np.abs(along) < l / 2) & (np.abs(off) < 0.5 / D)
        s.rgb[m] = s.rgb[m] * 1.25 + 0.02


def floor_wood():
    s = Surface(21, (0, 0, 0))
    boards(s, 32, (104, 66, 40), 0.17)
    s.shade(1 + 0.07 * s.cloud(0.5))
    s.damp(0.7)
    return s


def floor_tile():
    """The house's kitchen and bathroom: black and cream encaustic tiles,
    quarter metre, a worn little border on the light ones."""
    s = Surface(22, (170, 160, 132), rough=0.34)
    t = 0.25
    n, edge, z = tiles(s, t, t, joint=0.004, bevel=0.005, lip=0.002)
    i, j = np.floor(s.x / t).astype(int), np.floor(s.y / t).astype(int)
    dark = (i + j) % 2 == 0
    s.rgb = np.where(dark[..., None], np.array([62, 74, 70]) / 255, s.rgb)

    def draw(d, k):
        for x0 in (0, t):
            y0 = t - x0  # the light tiles
            for sg in range(4):
                petal(d, k, x0 + t / 2, y0 + t / 2, sg * math.pi / 2, 0.062, 0.03)
                petal(d, k, x0 + t / 2, y0 + t / 2, sg * math.pi / 2 + math.pi / 4, 0.045, 0.014, 170)
            for m, wd in ((0.018, 0.006),):
                d.rectangle([(x0 + m) * k, (y0 + m) * k, (x0 + t - m) * k, (y0 + t - m) * k], outline=220, width=int(wd * k))
    m = s.stamp(draw, 2 * t, 2 * t) * ~dark
    worn = np.clip(0.55 + 0.5 * s.cloud(0.4), 0, 1)
    s.tint((92, 96, 84), 0.62 * m * (1 - 0.6 * worn))
    s.shade(each(s, n, 0.9, 1.07))
    s.shade(1 + 0.045 * s.noise(0.01) + 0.03 * s.noise(0.05))
    s.z = z + each(s, n, 0, 0.0008)
    s.rough = 0.3 + 0.3 * worn + 0.05 * s.noise(0.02)
    chip = (s.noise(0.014) + 1.7 * np.clip(1 - edge / 0.012, 0, 1) > 2.9)
    s.tint((120, 112, 94), 0.8 * chip)
    s.z -= 0.0018 * chip
    grout = edge <= 0
    s.rgb = np.where(grout[..., None], np.array([0.2, 0.18, 0.15]), s.rgb)
    s.rough = np.where(grout | chip, 0.95, s.rough)
    s.tint((58, 50, 36), 0.4 * np.clip(1 - np.clip(edge, 0, None) / 0.014, 0, 1) * np.clip(0.4 + 0.5 * s.noise(0.1), 0, 1))
    s.cracks(5, 0.5, 0.001)
    s.shade(1 + 0.07 * s.cloud(0.5))
    return s


def ceiling():
    """Lime plaster: trowel marks, stains, cracks, a few flakes gone."""
    s = Surface(23, (142, 136, 122), rough=0.95)
    s.z = 0.0007 * s.noise(0.02, 0.05) + 0.0004 * s.noise(0.006) + 0.001 * s.noise(0.15)
    s.shade(1 + 0.04 * s.cloud(0.5) + 0.02 * s.noise(0.01))
    flake = s.noise(0.05) + 0.8 * s.cloud(0.4) > 2.9
    s.tint((112, 100, 82), 0.8 * flake)
    s.z -= 0.0025 * flake
    s.damp(0.9)
    s.cracks(4, 1.1, 0.0007)
    return s


# --- Canal 9 ------------------------------------------------------------------------

def wall_block():
    """Painted concrete block: gloss green to 1.1 m, cream above."""
    s = Surface(31, (158, 149, 122), WALL_H, 0.6)
    low = s.up < 1.1
    s.rgb = np.where(low[..., None], np.array([56, 84, 72]) / 255, s.rgb)
    s.rough = np.where(low, 0.36, 0.62)
    n, edge, z = tiles(s, 0.4, 0.2, joint=0.004, bevel=0.011, lip=0.0035, half=True)
    n = np.floor(s.y / 0.2).astype(int) * 11 + np.floor((s.x + 0.2 * (np.floor(s.y / 0.2) % 2)) / 0.4).astype(int) % 10
    s.shade(each(s, n, 0.96, 1.035))
    # The block's own open grain, half filled by the paint.
    pore = np.clip(s.noise(0.006) - 1.5, 0, 1.2)
    s.z = z - 0.0006 * pore + 0.0003 * s.noise(0.02)
    s.shade(1 - 0.09 * pore)
    s.shade(1 + 0.03 * s.noise(0.08, 0.02))
    line = np.abs(s.up - 1.1) < 0.02
    s.tint((34, 44, 40), 0.9 * line)
    chip = s.noise(0.016) + 0.6 * s.cloud(0.2) + 0.9 * np.clip(1 - np.abs(s.up - 0.6) / 0.5, 0, 1) > 3.3
    rim = gaussian_filter(chip.astype(float), 1.2, mode="wrap") * ~chip
    s.tint((126, 120, 104), 0.8 * chip)
    s.z -= 0.0012 * chip
    s.rough = np.where(chip, 0.95, s.rough)
    s.shade(1 + 0.25 * rim)
    for _ in range(12):  # trolleys
        x, y, l = s.rng.uniform(0, SIDE), s.rng.uniform(0.25, 0.95), s.rng.uniform(0.1, 0.6)
        m = (np.abs(s.wrap(x)) < l / 2) & (np.abs(s.up - y - 0.03 * s.wrap(x)) < s.rng.uniform(0.5, 1.4) / D)
        s.tint((26, 30, 28) if s.rng.random() < 0.6 else (150, 150, 136), 0.55 * m * np.clip(0.6 + 0.5 * s.noise(0.01, 0.04), 0, 1))
    s.soil()
    s.damp()
    return s


def wall_studio():
    """Acoustic panels painted black: quilted wedges between battens."""
    s = Surface(32, (44, 42, 44), WALL_H, 0.95)
    t = 0.5
    u, v = s.x % t, s.y % t
    batten = np.minimum(np.minimum(u, t - u), np.minimum(v, t - v)) < 0.018
    c = 0.0625
    i, j = np.floor(s.x / t).astype(int), np.floor(s.y / t).astype(int)
    across = np.where((i + j) % 2 == 0, s.x, s.y) % c
    wedge = 1 - np.abs(2 * across / c - 1)
    s.z = np.where(batten, 0.008, 0.011 * wedge)
    s.shade(np.where(batten, 0.8, 0.6 + 0.62 * wedge))
    s.shade(1 + 0.05 * s.noise(0.01))
    n = i + j * 8
    s.shade(each(s, n, 0.86, 1.12))
    hole = (s.noise(0.03) + 0.7 * s.cloud(0.2) > 2.75) & ~batten
    s.tint((92, 76, 44), 0.75 * hole)
    s.z = np.where(hole, 0.002 + 0.001 * s.noise(0.01), s.z)
    s.rough = np.where(batten, 0.6, 0.97)
    s.soil(0.6)
    s.tint((96, 92, 84), 0.1 * np.clip(s.noise(0.06), 0, 2) * (wedge > 0.6))
    return s


def floor_lino():
    """Vinyl tiles: cream with a grey one now and then, waxed for years
    and then not."""
    s = Surface(33, (156, 144, 112), rough=0.3)
    t = 0.25
    n, edge, z = tiles(s, t, t, joint=0.0, bevel=0.003, lip=0.0007)
    i, j = np.floor(s.x / t).astype(int), np.floor(s.y / t).astype(int)
    grey = ((i % 2 == 0) & (j % 2 == 0)) ^ (each(s, n, 0, 1) < 0.05)
    s.rgb = np.where(grey[..., None], np.array([98, 104, 100]) / 255, s.rgb)
    fleck = s.noise(0.008, 0.014)
    s.shade(1 + 0.06 * np.clip(fleck, -1.5, 1.5) * np.where((i + j) % 2, 1, 0.7))
    s.shade(each(s, n, 0.92, 1.05))
    corner = np.maximum(np.minimum(s.x % t, t - s.x % t), np.minimum(s.y % t, t - s.y % t))
    chip = (corner < 0.03 + 0.012 * s.noise(0.015)) & (each(s, n, 0, 1) < 0.09)
    s.tint((52, 46, 38), 0.85 * chip)
    curl = np.clip(1 - edge / 0.03, 0, 1) * (each(s, n, 0, 1) < 0.12)
    s.z = z + 0.0012 * curl - 0.0016 * chip
    worn = np.clip(0.5 + 0.55 * s.cloud(0.5), 0, 1)
    s.rough = np.where(chip, 0.95, 0.24 + 0.4 * worn)
    s.shade(np.where(edge < 0.5 / D, 0.62, 1.0))
    s.tint((66, 58, 42), 0.32 * np.clip(1 - edge / 0.02, 0, 1) * np.clip(0.3 + 0.6 * s.noise(0.1), 0, 1))
    for _ in range(40):  # heels and trolleys
        x, y, a, l = s.rng.uniform(0, SIDE), s.rng.uniform(0, SIDE), s.rng.uniform(0, 3.14), s.rng.uniform(0.04, 0.4)
        dx, dy = s.wrap(x), (s.y - y + SIDE / 2) % SIDE - SIDE / 2
        m = (np.abs(dx * math.cos(a) + dy * math.sin(a)) < l / 2) & (np.abs(-dx * math.sin(a) + dy * math.cos(a) + 0.3 * (dx * math.cos(a) + dy * math.sin(a)) ** 2) < 0.6 / D)
        s.tint((40, 36, 32), 0.45 * m)
    s.shade(1 + 0.06 * s.cloud(0.6))
    s.damp(0.6)
    return s


def floor_studio():
    """The studio: black painted boards, tape marks, camera tracks."""
    s = Surface(34, (0, 0, 0))
    boards(s, 16, (50, 48, 48), 0.1, 0.3, 0.01)
    bare = s.noise(0.02, 0.08) + 0.9 * s.cloud(0.35) > 2.2
    s.tint((104, 82, 58), 0.6 * bare)
    s.rough = np.where(bare, 0.95, s.rough)
    for _ in range(3):  # wheels of the camera pedestals
        x, a, k = s.rng.uniform(0, SIDE), s.rng.uniform(0, 6), int(s.rng.integers(1, 3))
        path = x + 0.35 * np.sin(s.y * 2 * math.pi / SIDE * k + a)
        for off in (-0.2, 0.2):
            m = np.exp(-((s.x - path - off + SIDE / 2) % SIDE - SIDE / 2) ** 2 / 0.012 ** 2)
            s.tint((92, 90, 86), 0.3 * m * np.clip(0.5 + 0.4 * s.noise(0.05), 0, 1))
    for _ in range(9):  # marks: a T of tape
        x, y, q = s.rng.uniform(0, SIDE), s.rng.uniform(0.2, SIDE - 0.2), s.rng.random() < 0.5
        dx, dy = s.wrap(x), s.y - y
        if q:
            dx, dy = dy, dx
        m = ((np.abs(dx) < 0.07) & (np.abs(dy) < 0.013)) | ((np.abs(dx) < 0.013) & (dy > 0) & (dy < 0.09))
        s.tint((150, 48, 40) if s.rng.random() < 0.6 else (172, 160, 120), 0.85 * m * np.clip(0.8 + 0.3 * s.noise(0.01), 0, 1))
    return s


def carpet():
    """Offices: blue-grey loop pile, trodden flat along the ways."""
    s = Surface(35, (58, 64, 78), rough=1.0)
    loop = s.rng.standard_normal((s.h, s.w))
    s.shade(1 + 0.08 * loop + 0.05 * s.noise(0.012))
    k = s.x + s.y, s.x - s.y
    m = (np.abs((k[0] % 0.125) - 0.0625) < 0.006) | (np.abs((k[1] % 0.125) - 0.0625) < 0.006)
    s.tint((104, 92, 66), 0.35 * m * np.clip(0.8 + 0.3 * s.cloud(0.3), 0, 1))
    worn = np.clip(s.cloud(0.45) * 0.5, 0, 1)
    s.tint((78, 74, 70), 0.4 * worn)
    s.z = 0.0011 * loop * (1 - 0.6 * worn) + 0.0008 * s.noise(0.05)
    stain = s.cloud(0.12)
    s.shade(1 - 0.3 * np.clip((stain - 1.7) / 0.3, 0, 1))
    return s


def ceiling_tiles():
    """Mineral tiles in a steel grid, 0.5 m: pinholes and fissures, some
    sagging, some stained, a few gone brown at the edge."""
    s = Surface(36, (150, 146, 132), rough=0.95)
    t = 0.5
    u, v = s.x % t, s.y % t
    edge = np.minimum(np.minimum(u, t - u), np.minimum(v, t - v))
    bar = edge < 0.012
    i, j = np.floor(s.x / t).astype(int), np.floor(s.y / t).astype(int)
    n = i + 8 * j
    s.shade(each(s, n, 0.9, 1.05))
    worm = s.noise(0.005, 0.012) > 2.25
    pin = s.rng.random((s.h, s.w)) < 0.035
    s.shade(np.where(worm, 0.76, np.where(pin, 0.84, 1.0)))
    sag = each(s, n, 0, 1) < 0.16
    dome = np.clip((edge - 0.02) / (t / 2), 0, 1)
    s.z = -0.004 * np.clip((0.02 - edge) / 0.008, 0, 1) - 0.0007 * worm - 0.0004 * pin + 0.012 * sag * dome
    s.damp(1.2)
    old = each(s, n, 0, 1) < 0.14
    s.tint((108, 84, 46), old * (0.22 + 0.25 * np.clip(0.4 + 0.5 * s.cloud(0.12), 0, 1)))
    s.rgb = np.where(bar[..., None], np.array([0.52, 0.52, 0.48]) * (1 + 0.05 * s.noise(0.02))[..., None], s.rgb)
    s.tint((112, 62, 32), 0.7 * bar * np.clip(s.noise(0.05) - 0.8, 0, 1))
    s.z = np.where(bar, 0.004, s.z)
    s.rough = np.where(bar, 0.5, 0.96)
    return s


# --- the school (the third night) ---------------------------------------------------------

def wall_school():
    """Plaster: gloss petrol blue to 1.3 m, limewash above, thirty years of
    shoulders, satchels and pencils along it."""
    s = Surface(41, (164, 157, 134), WALL_H, 0.9)
    low = s.up < 1.3
    s.rgb = np.where(low[..., None], np.array([52, 74, 84]) / 255, s.rgb)
    s.rough = np.where(low, 0.38, 0.9)
    s.z = 0.0007 * s.noise(0.05) + 0.0003 * s.noise(0.012)
    s.shade(1 + 0.035 * s.noise(0.02, 0.05) * np.where(low, 0.6, 1.0))
    s.tint((92, 40, 34), 0.95 * (np.abs(s.up - 1.315) < 0.02))
    # The paint coming off in scabs, the plaster under it going grey.
    where = s.noise(0.022) + 0.8 * s.cloud(0.3) + 0.8 * np.clip(1 - s.up / 0.7, 0, 1)
    chip = low & (where > 2.7)
    rim = gaussian_filter(chip.astype(float), 1.3, mode="wrap") * ~chip
    s.tint((140, 132, 112), 0.85 * chip)
    s.z -= 0.0016 * chip
    s.rough = np.where(chip, 0.97, s.rough)
    s.shade(1 + 0.3 * rim)
    # Rubbed pale at the height of the shoulders, grey hands above the line.
    s.shade(1 + 0.12 * np.exp(-((s.up - 0.95) / 0.16) ** 2) * np.clip(s.cloud(0.25), 0, 1.5))
    s.tint((70, 62, 50), 0.3 * np.exp(-((s.up - 1.42) / 0.1) ** 2) * np.clip(s.cloud(0.12), 0, 1.4))
    for _ in range(46):  # scratched with compasses, or a pencil dragged along
        x, y, l = s.rng.uniform(0, SIDE), s.rng.uniform(0.5, 1.45), s.rng.uniform(0.04, 0.5)
        dx = s.wrap(x)
        m = (np.abs(dx) < l / 2) & (np.abs(s.up - y - s.rng.uniform(-0.25, 0.25) * dx - 0.01 * np.sin(dx * 30)) < 0.55 / D)
        s.tint((150, 146, 128) if y < 1.3 else (72, 68, 60), 0.5 * m)
    s.cracks(5, 1.1)
    s.soil(1.1)
    s.damp(1.1)
    return s


def floor_terrazzo():
    """Terrazzo in 0.4 m slabs: chips of stone in grey cement, polished
    along the way everyone walked."""
    s = Surface(42, (112, 106, 94), rough=0.35)
    t = 0.4
    n, edge, z = tiles(s, t, t, joint=0.002, bevel=0.002, lip=0.0006)
    s.shade(each(s, n, 0.9, 1.06))
    for color, sigma, cut in (((158, 148, 124), 0.0075, 1.15), ((52, 48, 46), 0.006, 1.5), ((104, 58, 44), 0.007, 1.95), ((176, 170, 152), 0.0045, 1.7)):
        s.tint(color, 0.85 * np.clip((s.noise(sigma) - cut) / 0.12, 0, 1))
    worn = np.clip(0.5 + 0.55 * s.cloud(0.5), 0, 1)
    s.rough = 0.22 + 0.42 * worn
    s.z = z
    s.shade(np.where(edge < 0.8 / D, 0.6, 1.0))
    s.cracks(4, 0.8, 0.001)
    s.shade(1 + 0.07 * s.cloud(0.6))
    s.damp(0.7)
    return s


def floor_gym():
    """The gym's boards, varnished, with the courts' lines one over another."""
    s = Surface(43, (0, 0, 0))
    boards(s, 44, (124, 84, 48), 0.1, gloss=0.3)
    wear = np.clip(0.8 + 0.35 * s.noise(0.04), 0.2, 1)
    s.tint((148, 142, 122), 0.7 * wear * (np.abs(s.x - 1.0) < 0.025))
    s.tint((96, 34, 28), 0.7 * wear * (np.abs(s.y - 2.6) < 0.025))
    r = np.hypot(s.x - 2.6, s.y - 1.3)
    s.tint((44, 62, 88), 0.65 * wear * (np.abs(r - 0.9) < 0.022))
    s.shade(1 + 0.07 * s.cloud(0.5))
    s.damp(0.8)
    return s


SURFACES = [wallpaper, wallpaper_bed, wallpaper_kid, wallpaper_study, wall_tile, floor_wood, floor_tile, ceiling,
            wall_block, wall_studio, floor_lino, floor_studio, carpet, ceiling_tiles,
            wall_school, floor_terrazzo, floor_gym]


def drawn_finer(fn, times, path):
    """The same surface at `times` the texels, for a picture seen closer
    than the game does (gen_menu_room.py). Its wear falls elsewhere."""
    global D, W, WALL_H
    old = D, W, WALL_H
    D, W = D * times, W * times
    WALL_H = round(TALL * D)
    Image.fromarray(fn().finish()[0], "RGBA").save(path)
    D, W, WALL_H = old


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for fn in SURFACES:
        if a.names and fn.__name__ not in a.names:
            continue
        colour, normal = fn().finish(1.1 if fn is wall_block else 2.2)
        Image.fromarray(colour, "RGBA").save(a.out / f"{fn.__name__}.png")
        Image.fromarray(normal, "RGB").save(a.out / f"{fn.__name__}_n.png")
        print("  ", fn.__name__, colour.shape[1], "x", colour.shape[0])


if __name__ == "__main__":
    main()
