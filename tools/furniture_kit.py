"""Modelling and painting helpers for gen_furniture_3d.py.

A piece of furniture is built from bevelled boxes, turned and bent parts
and cushions. Every face of a part is a rectangle of the shared texture
(a "chart") with its real size in metres, so the painter knows what it is
painting (which way is up, how far the floor is, where the edges are) and
the texels stay square and aligned, like the rest of the house.

Axes are the game's: metres, y up, the front of a piece facing +z.

Needs Blender as a Python module: pip install bpy pillow scipy
"""
import math
from contextlib import contextmanager

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter

DENSITY = 128.0  # texels per metre (as the house: gen_textures.py)


def turn(rx=0.0, ry=0.0, rz=0.0):
    """Rotation matrix from degrees about x, then y, then z."""
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    mx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    my = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    mz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return mz @ my @ mx


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# The two axes of a box face as seen from outside: (right, up) per side.
SIDES = {
    "X": ((0, 0, -1), (0, 1, 0)), "x": ((0, 0, 1), (0, 1, 0)),
    "Y": ((1, 0, 0), (0, 0, -1)), "y": ((1, 0, 0), (0, 0, 1)),
    "Z": ((1, 0, 0), (0, 1, 0)), "z": ((-1, 0, 0), (0, 1, 0)),
}
NORMAL = {"X": (1, 0, 0), "x": (-1, 0, 0), "Y": (0, 1, 0), "y": (0, -1, 0), "Z": (0, 0, 1), "z": (0, 0, -1)}


class Piece:
    """One model: triangles and quads with their normals and charts."""

    def __init__(self, name, wall=False, floor=True):
        self.name = name
        self.wall = wall    # stands against a wall (at z = 0): shaded by it
        self.floor = floor
        self.v, self.n = [], []
        self.faces = []     # vertex indices
        self.uv = []        # per corner: metres inside the chart
        self.chart = []     # per face
        self.copy = []      # per face: 0, 1 (shares its chart with an earlier part), 2 (the back of a sheet)
        self.charts = []
        self._m = [(np.eye(3), np.zeros(3))]

    @contextmanager
    def at(self, pos=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
        m, t = self._m[-1]
        r = turn(*rot) * scale
        self._m.append((m @ r, m @ np.asarray(pos, float) + t))
        yield self
        self._m.pop()

    def _verts(self, v, n):
        m, t = self._m[-1]
        base = len(self.v)
        self.v += list(np.asarray(v, float) @ m.T + t)
        self.n += list(unit(np.asarray(n, float) @ m.T))
        return base

    def _new_chart(self, w, h, up, centre, kind, color, opt):
        """`up`: the chart's up axis, `centre`: a point of it (both local)."""
        m, t = self._m[-1]
        scale = np.linalg.norm(m[:, 0])
        u = unit(m @ np.asarray(up, float))
        c = m @ np.asarray(centre, float) + t
        self.charts.append(dict(w=w * scale, h=h * scale, scale=scale, kind=kind, color=color, upright=u[1] > 0.8, y=c[1] - h * scale * 0.5, **opt))
        return len(self.charts) - 1

    def _face(self, idx, uv, chart):
        s = self.charts[chart]["scale"]
        self.faces.append(tuple(int(i) for i in idx))
        self.uv.append([(a * s, b * s) for a, b in uv])
        self.chart.append(chart)
        self.copy.append(0)

    def again(self, faces, pos=(0, 0, 0), rot=(0, 0, 0)):
        """The faces `faces` (their numbers) once more, moved, with the
        same texture."""
        m, t = turn(*rot), np.asarray(pos, float)
        back = {}
        for f in faces:
            for i in self.faces[f]:
                if i not in back:
                    back[i] = len(self.v)
                    self.v.append(m @ self.v[i] + t)
                    self.n.append(m @ self.n[i])
        for f in faces:
            self.faces.append(tuple(back[i] for i in self.faces[f]))
            self.uv.append(self.uv[f])
            self.chart.append(self.chart[f])
            self.copy.append(1)

    # --- parts ---

    def box(self, c, s, kind, color, b=0.008, rot=(0, 0, 0), skip="", **opt):
        """A box with bevelled edges (b metres; shaded round). `skip`: sides
        never seen (X x Y y Z z: capital is the positive side)."""
        s = np.asarray(s, float)
        h = s * 0.5
        b = min(b, s.min() * 0.45)
        sides = [k for k in "YyXxZz" if k not in skip]
        bevelled = lambda p, q: b > 0 and p in sides and q in sides
        axes = {k: tuple(np.array(a, float) for a in SIDES[k]) for k in sides}
        side_at = lambda d: next(k for k in "XYZxyz" if np.allclose(NORMAL[k], d))
        with self.at(c, rot):
            local, corner, chart = {}, {}, {}

            def add(idx, k):
                r, u = axes[k]
                self._face(idx, [(local[i] @ r + abs(r @ h), local[i] @ u + abs(u @ h)) for i in idx], chart[k])

            def add_outwards(idx, k):
                p = [local[i] for i in idx]
                add(idx if np.cross(p[1] - p[0], p[2] - p[0]) @ sum(p) > 0 else idx[::-1], k)

            for k in sides:
                n = np.array(NORMAL[k], float)
                r, u = axes[k]
                chart[k] = self._new_chart(2 * abs(r @ h), 2 * abs(u @ h), u, n * h, kind, color, opt)
                quad = []
                for sr, su in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = n * h
                    near = (side_at(r * sr), side_at(u * su))
                    for d, q in zip((r * sr, u * su), near):
                        p = p + d * (abs(d @ h) - (b if bevelled(k, q) else 0))
                    i = self._verts([p], [n])
                    local[i] = p
                    corner[k, frozenset(near)] = i
                    quad.append(i)
                add(quad, k)
            if b <= 0:
                return
            for i, k in enumerate(sides):
                for q in sides[i + 1:]:
                    if k.lower() == q.lower():
                        continue
                    ax = next(a for a in "XYZ" if a not in (k.upper(), q.upper()))
                    add_outwards([corner[k, frozenset((q, ax))], corner[k, frozenset((q, ax.lower()))],
                                  corner[q, frozenset((k, ax.lower()))], corner[q, frozenset((k, ax))]], k)
            for y in "Yy":
                for x in "Xx":
                    for z in "Zz":
                        if all(a in sides for a in (x, y, z)):
                            add_outwards([corner[y, frozenset((x, z))], corner[x, frozenset((y, z))], corner[z, frozenset((x, y))]], y)

    def _grid(self, p, n, uv, kind, color, up, opt, size, flip=False):
        """A sheet of points p[i][j] (i up, j right)."""
        a, b = p.shape[:2]
        ch = self._new_chart(size[0], size[1], up, p.reshape(-1, 3).mean(0), kind, color, opt)
        base = self._verts(p.reshape(-1, 3), n.reshape(-1, 3))
        for i in range(a - 1):
            for j in range(b - 1):
                q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                pts = [p[k] for k in q]
                if np.linalg.norm(pts[0] - pts[1]) < 1e-6:
                    q = [q[0], q[2], q[3]]
                elif np.linalg.norm(pts[2] - pts[3]) < 1e-6:
                    q = [q[0], q[1], q[2]]
                if flip:
                    q = q[::-1]
                self._face([base + i2 * b + j2 for i2, j2 in q], [tuple(uv[k]) for k in q], ch)

    def lathe(self, c, prof, kind, color, seg=10, rot=(0, 0, 0), squash=1.0, caps="", ripple=None, **opt):
        """A turned part: profile [(radius, y)...] from the bottom up. A
        point given twice makes a crisp edge. `caps`: "Y" and/or "y".
        `ripple(angle, y)` -> factor on the radius (cloth)."""
        pr = np.asarray(prof, float)
        step = np.linalg.norm(np.diff(pr, axis=0), axis=1)
        along = np.concatenate([[0], np.cumsum(step)])
        rmax = pr[:, 0].max()
        w, h = 2 * math.pi * rmax, along[-1]
        ang = np.linspace(0, 2 * math.pi, seg + 1)
        p = np.zeros((len(pr), seg + 1, 3))
        n = np.zeros_like(p)
        for i, (r, y) in enumerate(pr):
            tan = np.zeros(2)
            if i > 0 and step[i - 1] > 1e-7:
                tan += (pr[i] - pr[i - 1]) / step[i - 1]
            if i < len(pr) - 1 and step[i] > 1e-7:
                tan += (pr[i + 1] - pr[i]) / step[i]
            f = np.array([ripple(a, y) for a in ang]) if ripple else np.ones(seg + 1)
            p[i] = np.stack([np.sin(ang) * r * f, np.full(seg + 1, y), np.cos(ang) * r * squash * f], -1)
            n[i] = np.stack([np.sin(ang) * tan[1], np.full(seg + 1, -tan[0]), np.cos(ang) * tan[1] / squash], -1)
        uv = np.stack(np.meshgrid(ang / (2 * math.pi) * w, along), -1)
        with self.at(c, rot):
            self._grid(p, n, uv, kind, color, (0, 1, 0), opt, (w, h))
            for k in caps:
                r, y = pr[-1] if k == "Y" else pr[0]
                sg = 1 if k == "Y" else -1
                ring = np.stack([np.sin(ang[:-1]) * r, np.full(seg, y), np.cos(ang[:-1]) * r * squash], -1)
                if ripple:
                    ring *= np.array([[ripple(a, y), 1, ripple(a, y)] for a in ang[:-1]])
                ch = self._new_chart(2 * r, 2 * r * squash, (0, 0, -1), (0, y, 0), kind, color, dict(opt, disc=True))
                base = self._verts(ring, np.tile([0, sg, 0], (seg, 1)))
                idx = list(range(seg))[::sg]
                self._face([base + i for i in idx], [(ring[i, 0] + r, r * squash - sg * ring[i, 2]) for i in idx], ch)

    def tube(self, pts, r, kind, color, seg=6, caps=False, **opt):
        """A bent rod through the points."""
        pts = np.asarray(pts, float)
        r = np.broadcast_to(np.asarray(r, float), (len(pts),))
        step = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        d = unit(np.diff(pts, axis=0))
        t = unit(np.concatenate([d[:1], d[:-1] + d[1:], d[-1:]]))
        ref = np.array([0, 0, 1.0]) if abs(d[0] @ [0, 0, 1]) < 0.9 else np.array([1.0, 0, 0])
        ang = np.linspace(0, 2 * math.pi, seg + 1)
        p, n = [], []
        for i in range(len(pts)):
            a = unit(np.cross(ref, t[i]))
            b = np.cross(t[i], a)
            ref = b
            ring = np.outer(np.cos(ang), b) - np.outer(np.sin(ang), a)
            p.append(pts[i] + ring * r[i])
            n.append(ring)
        along = np.concatenate([[0], np.cumsum(step)])
        w = 2 * math.pi * r.max()
        uv = np.stack(np.meshgrid(ang / (2 * math.pi) * w, along), -1)
        self._grid(np.array(p), np.array(n), uv, kind, color, d[0], opt, (w, along[-1]))
        if caps:
            for i, sg in ((0, -1), (-1, 1)):
                ch = self._new_chart(2 * r[i], 2 * r[i], (0, 1, 0), pts[i], kind, color, opt)
                ring = p[i][:-1]
                base = self._verts(ring, np.tile(t[i] * sg, (seg, 1)))
                idx = list(range(seg))[::sg]
                self._face([base + k for k in idx], [(r[i] + math.cos(ang[k]) * r[i], r[i] + math.sin(ang[k]) * r[i]) for k in idx], ch)

    def cushion(self, c, s, kind, color, round_=0.05, puff=0.02, seg=(4, 2, 3), rot=(0, 0, 0), skip="", wave=0.0, **opt):
        """A stuffed box: rounded all over, swollen in the middle of each
        side by `puff`; `wave` makes its outline irregular (metres)."""
        h = np.asarray(s, float) * 0.5
        rr = min(round_, h.min() * 0.98)
        rng = np.random.default_rng(int(abs(np.dot(c, [91, 57, 23])) * 1000) % 99991)
        ph = rng.uniform(0, 6.28, 6)

        def surf(q):
            a = q * h
            core = np.clip(a, -(h - rr), h - rr)
            p = core + unit(a - core + q * 1e-6) * rr
            m = np.clip(1 - np.abs(q), 0, 1) ** 0.7
            swell = np.stack([m[..., 1] * m[..., 2], m[..., 0] * m[..., 2], m[..., 0] * m[..., 1]], -1)
            p = p + np.sign(q) * swell * puff * (np.abs(q) > 0.999)
            if wave:
                p = p + wave * np.stack([np.sin(p[..., 1] * 17 + p[..., 2] * 11 + ph[0]), np.sin(p[..., 0] * 13 + p[..., 2] * 9 + ph[1]),
                                         np.sin(p[..., 0] * 15 + p[..., 1] * 7 + ph[2])], -1)
            return p
        with self.at(c, rot):
            for k in "YyXxZz":
                if k in skip:
                    continue
                n0 = np.array(NORMAL[k], float)
                r, u = (np.array(a, float) for a in SIDES[k])
                nr, nu = int(abs(r @ seg)), int(abs(u @ seg))
                # Points closer together towards the edges, where it is round.
                soft = lambda m: np.sin(np.linspace(-math.pi / 2, math.pi / 2, m + 1))
                g = np.stack(np.meshgrid(soft(nr), soft(nu)), -1)
                q = n0 + g[..., :1] * r + g[..., 1:] * u
                p = surf(q)
                e = 1e-3
                du = surf(q + r * e * np.where(g[..., :1] > 0, -1, 1)) - p
                dv = surf(q + u * e * np.where(g[..., 1:] > 0, -1, 1)) - p
                nn = np.cross(du * np.where(g[..., :1] > 0, -1, 1), dv * np.where(g[..., 1:] > 0, -1, 1))
                # On the rim: straight out of the rounding (shared by the sides).
                a = q * h
                out = unit(a - np.clip(a, -(h - rr), h - rr) + n0 * 1e-9)
                rim = (np.abs(g) > 0.999).any(-1, keepdims=True)
                nn = np.where(rim, out, unit(nn))
                w, l = 2 * abs(r @ h), 2 * abs(u @ h)
                uv = (g + 1) * 0.5 * [w, l]
                self._grid(p, nn, uv, kind, color, u, opt, (w, l))

    def sheet(self, fn, nu, nv, size, kind, color, up=(0, 1, 0), both=False, **opt):
        """Cloth or paper: fn(u, v) -> point, u and v in 0..1 (right, up)."""
        u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1))
        f = lambda a, b: np.array([[fn(x, y) for x, y in zip(r, s)] for r, s in zip(a, b)], float)
        p, e = f(u, v), 1e-3
        n = unit(np.cross(f(u + e, v) - f(u - e, v), f(u, v + e) - f(u, v - e)))
        uv = np.stack([u, v], -1) * size
        self._grid(p, n, uv, kind, color, up, opt, size)
        if both:
            start = len(self.faces) - nu * nv
            back = len(self.v)
            first = back - n.size // 3
            self.v += self.v[first:back]
            self.n += [-m for m in self.n[first:back]]
            for i in range(start, start + nu * nv):
                self.faces.append(tuple(k + back - first for k in self.faces[i][::-1]))
                self.uv.append(self.uv[i][::-1])
                self.chart.append(self.chart[i])
                self.copy.append(2)

    def tris(self):
        return sum(len(f) - 2 for f in self.faces)


# --- the texture ----------------------------------------------------------------------

def pack(pieces, size, density):
    """A place in the texture (whole texels) for every chart, tallest
    first in rows; None if they do not fit."""
    todo = []
    for p in pieces:
        for c in p.charts:
            d = density * c.get("fine", 1.0)
            c["pw"], c["ph"] = max(2, round(c["w"] * d)), max(2, round(c["h"] * d))
            # (Long thin charts lie down: rows waste less.)
            c["lie"] = c["ph"] > c["pw"]
            todo.append(c)
    pad = 2
    dims = lambda c: (c["ph"], c["pw"]) if c["lie"] else (c["pw"], c["ph"])
    todo.sort(key=lambda c: (-dims(c)[1], -dims(c)[0]))
    shelves = []  # [y, height, x]
    top = 0
    for c in todo:
        w, h = dims(c)
        best = None
        for s in shelves:
            if h <= s[1] and s[2] + w + pad <= size and (best is None or s[1] < best[1]):
                best = s
        if best is None:
            if top + h + pad > size:
                return None
            best = [top, h, 0]
            shelves.append(best)
            top += h + pad
        c["x"], c["y0"] = best[2] + 1, best[0] + 1
        best[2] += w + pad
    return top


def uvs(piece, size):
    """Per face corner: texture coordinates (v up, as Blender)."""
    out = []
    for uv, k in zip(piece.uv, piece.chart):
        c = piece.charts[k]
        for a, b in uv:
            u, v = a / c["w"] * c["pw"], b / c["h"] * c["ph"]
            x, y = (c["x"] + v, c["y0"] + u) if c["lie"] else (c["x"] + u, c["y0"] + c["ph"] - v)
            out.append((x / size, 1 - y / size))
    return np.array(out)


class Painter:
    """Colour, relief and roughness of every chart, by what it is made of."""

    def __init__(self, size, density, swatch=None):
        """`swatch`: a Swatch with more materials (gen_gear_3d.py)."""
        self.size, self.density = size, density
        self.swatch = swatch or Swatch
        self.rgb = np.zeros((size, size, 3), np.float32)
        self.rough = np.ones((size, size), np.float32)
        self.normal = np.zeros((size, size, 3), np.float32)
        self.normal[..., 2] = 1
        self.used = np.zeros((size, size), bool)

    def paint(self, c, seed):
        rng = np.random.default_rng(seed)
        w, h = c["pw"], c["ph"]
        kind = c["kind"]
        col = np.array(c["color"], float) / 255
        rgb = np.broadcast_to(col, (h, w, 3)).copy()
        d = self.density * c.get("fine", 1.0)
        S = self.swatch(rng, w, h, d, c)
        height = np.zeros((h, w))
        rough = np.full((h, w), 0.8)
        rgb, height, rough = getattr(S, "k_" + kind)(rgb, height, rough)
        rgb, rough = S.age(rgb, rough, c.get("wear", S.WEAR.get(kind, 0.5)), c.get("dirt", S.DIRT.get(kind, 0.5)))
        # Fine grain and few levels, like the rest of the textures.
        rgb = rgb * (1 + rng.uniform(-0.035, 0.035, (h, w, 1)))
        gy, gx = np.gradient(height * d) if min(w, h) > 1 else (height * 0, height * 0)
        nrm = unit(np.stack([-gx, gy, np.ones((h, w))], -1))
        if c["lie"]:
            # Turned a quarter: chart up is texture right, chart right is
            # texture down.
            rgb, rough = rgb[::-1].transpose(1, 0, 2), rough[::-1].T
            nrm = nrm[::-1].transpose(1, 0, 2)
            nrm = np.stack([nrm[..., 1], -nrm[..., 0], nrm[..., 2]], -1)
        a, b = rgb.shape[:2]
        y, x = c["y0"], c["x"]
        box = (slice(y, y + a), slice(x, x + b))
        self.rgb[box], self.rough[box], self.normal[box], self.used[box] = rgb, rough, nrm, True

    def finish(self, ao):
        """Darkens the folds and corners and fills the gaps between charts
        with their nearest texel (for the mipmaps)."""
        rgb = self.rgb * (0.25 + 0.75 * np.clip(ao, 0, 1) ** 1.2)[..., None]
        i = distance_transform_edt(~self.used, return_distances=False, return_indices=True)
        rgb, rough, nrm = rgb[i[0], i[1]], self.rough[i[0], i[1]], self.normal[i[0], i[1]]
        rgb = np.round(np.clip(rgb, 0, 1) * 48) / 48
        colour = np.concatenate([rgb, np.clip(rough, 0.05, 1)[..., None]], -1)
        return (colour * 255).round().astype(np.uint8), ((nrm * 0.5 + 0.5) * 255).round().astype(np.uint8)


class Swatch:
    WEAR = dict(wood=0.6, painted=1.0, metal=0.5, brass=0.5, enamel=0.5, fabric=0.35, linen=0.2, leather=0.6, plastic=0.4, cardboard=0.5)

    DIRT = dict(enamel=0.22, metal=0.4)

    def __init__(self, rng, w, h, d, c):
        self.rng, self.w, self.h, self.d, self.c = rng, w, h, d, c
        self.y, self.x = np.mgrid[0:h, 0:w]            # texels from the top left
        self.u, self.v = (self.x + 0.5) / d, (h - self.y - 0.5) / d  # metres from the bottom left

    def noise(self, sigma, sx=None):
        """Soft noise, about -2..2; sigma in metres (down, across)."""
        s = (sigma * self.d, (sigma if sx is None else sx) * self.d)
        a = self.rng.standard_normal((self.h + 8, self.w + 8))
        g = gaussian_filter(a, np.minimum(s, 60), mode="wrap")[4:-4, 4:-4]
        return (g - g.mean()) / max(g.std(), 1e-6) if g.size > 4 else g * 0

    def age(self, rgb, rough, wear, dirt):
        """Rubbed edges, stains, and grime near the floor."""
        w, h, d = self.w, self.h, self.d
        c = self.c
        if min(w, h) >= 4 and not c.get("disc"):
            edge = np.minimum(np.minimum(self.x, w - 1 - self.x), np.minimum(self.y, h - 1 - self.y)) / d
            k = np.clip(1 - edge / 0.012, 0, 1) * np.clip(0.45 + 0.6 * self.noise(0.03), 0, 1) * wear
            rgb = rgb + (rgb * 0.75 + 0.07) * k[..., None] * 0.8
        if min(w, h) >= 6:
            blot = np.clip(self.noise(0.09) - 0.55, 0, 1.2) * dirt
            rgb = rgb * (1 - 0.42 * blot[..., None]) * (1 - np.array([0.0, 0.05, 0.14]) * blot[..., None])
            rough = rough + 0.2 * blot
            rgb = rgb * (1 + 0.07 * self.noise(0.05))[..., None]
        if c["upright"]:
            low = np.clip(1 - (c["y"] + self.v) / 0.22, 0, 1)
            rgb = rgb * (1 - 0.45 * dirt * low * np.clip(0.8 + 0.4 * self.noise(0.03), 0, 1.3))[..., None]
        return np.clip(rgb, 0, 1), rough

    # --- materials: (rgb, height in metres, roughness) ---

    def _grain(self, along_u):
        """Wood rings: 0..1, stretched along the grain, with knots."""
        a, b = (self.v, self.u) if along_u else (self.u, self.v)
        off = self.rng.uniform(0, 9)
        warp = self.noise(0.05, 0.3) if along_u else self.noise(0.3, 0.05)
        r = a + 0.012 * warp + 0.01 * np.sin(b * 5 + off)
        for _ in range(self.rng.poisson(self.w * self.h / self.d ** 2 * 1.5)):
            ka, kb = self.rng.uniform(0, a.max() + 1e-6), self.rng.uniform(0, b.max() + 1e-6)
            q = np.exp(-(((a - ka) / 0.03) ** 2 + ((b - kb) / 0.07) ** 2))
            r = r + 0.03 * q
        return 0.5 + 0.5 * np.sin((r + off) * 2 * math.pi / 0.032)

    def k_wood(self, rgb, z, rough):
        along_u = self.c.get("grain", "u" if self.w >= self.h else "v") == "u"
        g = self._grain(along_u)
        fibre = self.noise(0.004, 0.08) if along_u else self.noise(0.08, 0.004)
        t = 0.8 + 0.28 * g + 0.07 * fibre
        line = np.clip(0.18 - g, 0, 1) / 0.18
        rgb = rgb * (t * (1 - 0.3 * line))[..., None]
        z = z - 0.0008 * line + 0.0002 * fibre
        gloss = self.c.get("gloss", 0.5)
        return rgb, z, 0.95 - gloss * (0.75 - 0.4 * line)

    def k_painted(self, rgb, z, rough):
        """Old gloss paint over wood, chipped to it."""
        streak = self.noise(0.12, 0.01) if self.h > self.w else self.noise(0.01, 0.12)
        rgb = rgb * (1 + 0.05 * streak)[..., None]
        edge = np.minimum(np.minimum(self.x, self.w - 1 - self.x), np.minimum(self.y, self.h - 1 - self.y)) / self.d
        chip = self.noise(0.014) + 1.3 * np.clip(1 - edge / 0.02, 0, 1) > 2.35
        bare = np.array(self.c.get("under", (84, 56, 34))) / 255 * (0.8 + 0.3 * self._grain(self.w >= self.h))[..., None]
        rgb = np.where(chip[..., None], bare, rgb)
        return rgb, z - 0.0012 * chip, np.where(chip, 0.9, 0.42)

    def k_fabric(self, rgb, z, rough):
        """Upholstery; `stripe`: metres between its ribs."""
        s = self.c.get("stripe", 0.0)
        weave = ((self.x + self.y) % 2) * 1.0
        rgb = rgb * (0.94 + 0.1 * weave)[..., None]
        z = z + 0.0006 * weave
        if s:
            k = np.sin(self.u * 2 * math.pi / s)
            rgb = rgb * (1 + 0.24 * np.where(k > 0.15, 1, -1) * 0.55)[..., None]
            z = z + 0.0015 * k
        if "stain" in self.c:
            m = self.noise(0.1) > 1.15
            rgb = np.where(m[..., None], rgb * 0.62, rgb)
        fold = self.noise(0.05, 0.02)
        return rgb * (1 + 0.05 * fold)[..., None], z + 0.0014 * fold, rough * 0 + 1.0

    def k_linen(self, rgb, z, rough):
        fold = self.noise(0.14, 0.025) if self.c.get("folds", "v") == "v" else self.noise(0.025, 0.14)
        rgb = rgb * (1 + 0.07 * fold)[..., None]
        stain = np.clip(self.noise(0.08) - 1.1, 0, 1)
        rgb = rgb * (1 - stain[..., None] * [0.12, 0.24, 0.5])
        return rgb, z + 0.0025 * fold, rough * 0 + 1.0

    def k_quilt(self, rgb, z, rough):
        """A patchwork blanket."""
        s = self.c.get("patch", 0.16)
        iu, iv = (self.u / s).astype(int), (self.v / s).astype(int)
        tones = np.array(self.c["tones"], float) / 255
        pick = (iu * 7 + iv * 13 + iu * iv * 3) % len(tones)
        rgb = tones[pick]
        fu, fv = (self.u / s) % 1, (self.v / s) % 1
        seam = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv)) * s
        kind = (iu + iv * 2) % 3
        dots = (np.hypot(((self.u / 0.04) % 1) - 0.5, ((self.v / 0.04) % 1) - 0.5) < 0.25) & (kind == 1)
        bars = (np.sin(self.u * 2 * math.pi / 0.04) > 0.3) & (kind == 2)
        rgb = rgb * np.where(dots | bars, 1.25, 1.0)[..., None]
        rgb = rgb * np.where(seam < 0.006, 0.62, 1.0)[..., None]
        z = z + 0.006 * np.clip(seam / 0.05, 0, 1) ** 0.5 + 0.002 * self.noise(0.04)
        return rgb * (0.95 + 0.08 * ((self.x + self.y) % 2))[..., None], z, rough * 0 + 1.0

    def k_metal(self, rgb, z, rough):
        """Painted steel, scratched, rusting where the paint went."""
        rgb = rgb * (1 + 0.05 * self.noise(0.004, 0.1))[..., None]
        rust = self.noise(0.022) + 0.5 * self.noise(0.1) > self.c.get("rust", 2.4)
        ring = gaussian_filter(rust.astype(float), 1.2)
        rgb = np.where(rust[..., None], np.array([0.36, 0.2, 0.11]) * (0.8 + 0.25 * self.rng.random((self.h, self.w, 1))), rgb * (1 - 0.35 * ring[..., None]))
        if self.c.get("ribs"):  # (a stack of film cans)
            gap = (self.v % self.c["ribs"]) < 0.009
            rgb = np.where(gap[..., None], rgb * 0.4, rgb)
        return rgb, z - 0.0008 * rust, np.where(rust, 0.95, self.c.get("rough", 0.42))

    def k_brass(self, rgb, z, rough):
        t = self.noise(0.03)
        rgb = rgb * (1 - 0.22 * np.clip(t, 0, 2))[..., None]
        return rgb, z, 0.32 + 0.15 * np.clip(t, 0, 2)

    def k_enamel(self, rgb, z, rough):
        yellow = np.clip(self.noise(0.2) * 0.5 + 0.3, 0, 1)
        rgb = rgb * (1 - yellow[..., None] * [0.02, 0.07, 0.2])
        chip = self.noise(0.008) > 3.1
        rgb = np.where(chip[..., None], [0.13, 0.12, 0.12], rgb)
        if self.c["upright"] and self.h > 20:  # rust running down
            for _ in range(self.rng.poisson(0.7 * self.w / self.d)):
                x0, top = self.rng.uniform(0, self.w), self.rng.uniform(0, 0.5) * self.h
                run = np.exp(-((self.x - x0) / 1.2) ** 2) * np.clip((self.y - top) / 6, 0, 1) * np.exp(-np.clip(self.y - top, 0, None) / (0.25 * self.d))
                rgb = rgb * (1 - run[..., None] * [0.3, 0.5, 0.65])
        return rgb, z - 0.001 * chip, np.where(chip, 0.8, 0.28)

    def k_plastic(self, rgb, z, rough):
        return rgb * (1 + 0.05 * self.noise(0.01))[..., None], z, rough * 0 + self.c.get("rough", 0.45)

    def k_glass(self, rgb, z, rough):
        """Dark glass with a slanted gleam, or a dusty mirror."""
        k = (self.u * 0.6 + self.v) / max(self.h / self.d, 1e-3)
        gleam = np.exp(-(((k - 0.95) / 0.07) ** 2)) + 0.6 * np.exp(-(((k - 1.15) / 0.03) ** 2))
        rgb = rgb + 0.1 * gleam[..., None]
        dust = np.clip(self.noise(0.05), 0, 2)
        return rgb * (1 + 0.15 * dust)[..., None], z, 0.12 + 0.12 * dust

    def k_leather(self, rgb, z, rough):
        crack = np.abs(self.noise(0.012)) < 0.1
        rgb = rgb * np.where(crack, 0.75, 1)[..., None] * (1 + 0.08 * self.noise(0.04))[..., None]
        return rgb, z - 0.0008 * crack, rough * 0 + 0.5

    def k_cardboard(self, rgb, z, rough):
        rgb = rgb * (1 + 0.05 * np.sin(self.u * 2 * math.pi / 0.02) + 0.05 * self.noise(0.05))[..., None]
        return rgb, z + 0.0006 * self.noise(0.03), rough * 0 + 0.92

    def k_paper(self, rgb, z, rough):
        """`lines`: rows of illegible writing."""
        if self.c.get("lines"):
            m = 0.12 * self.w
            row = (self.y % 3 == 1) & (self.x > m) & (self.x < self.w - m) & (self.y > 0.1 * self.h) & (self.y < 0.9 * self.h)
            ink = row & (self.rng.random((self.h, self.w)) < 0.75)
            rgb = np.where(ink[..., None], rgb * 0.45, rgb)
        return rgb * (1 + 0.04 * self.noise(0.04))[..., None], z, rough * 0 + 0.85

    def k_laminate(self, rgb, z, rough):
        """A speckled worktop, ringed by cups."""
        s = self.rng.random((self.h, self.w))
        rgb = np.where((s < 0.07)[..., None], rgb * 0.6, np.where((s > 0.94)[..., None], rgb * 1.25, rgb))
        for _ in range(self.rng.poisson(5 * self.w * self.h / self.d ** 2)):
            r = np.hypot(self.u - self.rng.uniform(0, self.w / self.d), self.v - self.rng.uniform(0, self.h / self.d))
            rgb = np.where((np.abs(r - 0.04) < 0.005)[..., None] & (self.rng.random((self.h, self.w, 1)) < 0.7), rgb * 0.7, rgb)
        return rgb, z, 0.42 + 0.1 * self.noise(0.05)

    def k_books(self, rgb, z, rough):
        """Spines side by side; `tones`, `label`: how many carry one."""
        tones = np.array(self.c["tones"], float) / 255
        x = 0
        while x < self.w:
            n = int(self.rng.integers(*self.c.get("thick", (3, 7))))
            k = slice(x, min(self.w, x + n))
            t = tones[self.rng.integers(len(tones))] * self.rng.uniform(0.75, 1.15)
            rgb[:, k] = t
            bulge = np.sin((np.arange(k.stop - k.start) + 0.5) / n * math.pi)
            z[:, k] = 0.004 * bulge
            rgb[:, k] *= (0.55 + 0.5 * bulge)[None, :, None]
            if self.rng.random() < self.c.get("label", 0.5) and self.h > 10 and n > 2:
                y0 = int(self.h * self.rng.uniform(0.15, 0.3))
                l = max(2, int(self.h * self.c.get("label_h", 0.1)))
                rgb[y0:y0 + l, x + 1 if n > 3 else x:k.stop - 1] = np.array(self.c.get("ink", (178, 160, 106))) / 255
            x += n
        return rgb, z, rough * 0 + 0.75

    def k_leaf(self, rgb, z, rough):
        mid = np.abs(self.u * self.d - self.w / 2) < 0.8
        rgb = rgb * (1 + 0.25 * np.sin(self.v * 90) * 0.4)[..., None]
        return np.where(mid[..., None], rgb * 1.35, rgb), z, rough * 0 + 0.8

    def k_picture(self, rgb, z, rough):
        """Something drawn by a function: `draw(swatch)` -> rgb."""
        return self.c["draw"](self, rgb), z, rough * 0 + self.c.get("rough", 0.5)
