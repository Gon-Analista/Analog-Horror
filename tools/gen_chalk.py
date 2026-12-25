"""The drawings on the school's blackboards (the third night): what a child
who knew El Castigado left there in chalk, without a word. They are how the
player learns him (Level._build_boards), so each one is a rule:

    0  your eyes on him: he screams.  The camera on him: he turns to the wall
    1  he comes up behind you, nearer each time
    2  he screams in one room; you are already in a wardrobe in another; and
       he runs past it

    python tools/gen_chalk.py [--preview <png>]

One sheet, a drawing under another, white on nothing: chalk.png.
Needs numpy and pillow. Then import the project (godot --headless --import).
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "game" / "assets" / "textures" / "chalk.png"
W, H = 460, 190  # of a drawing: 2.3 x 0.95 m of blackboard
K = 3  # drawn this much bigger


class Board:
    def __init__(self, seed):
        self.img = Image.new("L", (W * K, H * K), 0)
        self.d = ImageDraw.Draw(self.img)
        self.r = random.Random(seed)

    def line(self, pts, w=2.6, a=235):
        """A child's stroke: it wanders, and presses more in some places."""
        out = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 7))
            for i in range(n):
                t = i / n
                out.append((x0 + (x1 - x0) * t + self.r.uniform(-0.8, 0.8), y0 + (y1 - y0) * t + self.r.uniform(-0.8, 0.8)))
        out.append(pts[-1])
        for p, q in zip(out, out[1:]):
            self.d.line([(p[0] * K, p[1] * K), (q[0] * K, q[1] * K)], fill=int(a * self.r.uniform(0.75, 1.0)), width=int(w * K))

    def ring(self, x, y, rx, ry=None, w=2.4, a=235, turns=1.08):
        ry = ry or rx
        s = self.r.uniform(0, 6)
        n = 26
        self.line([(x + math.cos(s + i / n * math.tau * turns) * rx, y + math.sin(s + i / n * math.tau * turns) * ry) for i in range(n + 1)], w, a)

    def fill(self, x, y, rx, ry, a=225):
        """Scribbled in."""
        n = int(ry * 1.3)
        pts = []
        for i in range(n + 1):
            v = -1 + 2 * i / n
            half = rx * math.sqrt(max(0.0, 1 - v * v))
            pts.append((x + (half if i % 2 else -half), y + v * ry))
        self.line(pts, 2.6, a)

    def dashes(self, p, q, step=11, w=2.2):
        n = int(math.hypot(q[0] - p[0], q[1] - p[1]) / step)
        for i in range(n):
            t0, t1 = i / n, (i + 0.55) / n
            self.line([(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in (t0, t1)], w)

    # --- who is in them ---------------------------------------------------

    def kid(self, x, foot, face=1, run=False, camera=False, look=True, size=1.0):
        """Small, round-headed; `face`: which way (1 right)."""
        s = size
        head = foot - 62 * s
        self.ring(x, head, 14 * s)
        if look:
            self.ring(x + 5 * s * face, head - 2 * s, 5 * s, w=2.0)
            self.fill(x + 6.5 * s * face, head - 2 * s, 1.8 * s, 2.2 * s)
        self.line([(x, head + 14 * s), (x, foot - 22 * s)])
        if run:
            self.line([(x, foot - 22 * s), (x + 15 * s * face, foot - 13 * s), (x + 13 * s * face, foot)])
            self.line([(x, foot - 22 * s), (x - 10 * s * face, foot - 10 * s), (x - 24 * s * face, foot - 9 * s)])
            self.line([(x - 16 * s, head + 24 * s), (x, head + 20 * s), (x + 17 * s, head + 14 * s)])
        else:
            self.line([(x - 9 * s, foot), (x, foot - 22 * s), (x + 9 * s, foot)])
            if camera:
                self.line([(x, head + 21 * s), (x + 17 * s * face, head + 10 * s)])
            else:
                self.line([(x - 13 * s, head + 32 * s), (x, head + 20 * s), (x + 13 * s, head + 32 * s)])
        if camera:  # (it covers the eyes)
            a, b = x + 9 * s * face, x + 31 * s * face
            self.line([(a, head - 10 * s), (b, head - 10 * s), (b, head + 8 * s), (a, head + 8 * s), (a, head - 10 * s)], 3.0)
            self.line([(b, head - 6 * s), (b + 8 * s * face, head - 9 * s), (b + 8 * s * face, head + 7 * s), (b, head + 4 * s)], 3.0)

    def him(self, x, foot, face=-1, mode="stand", size=1.0, a=235):
        """Tall, thin, the long wet hair, the striped smock, the hands."""
        s = size
        head = foot - 142 * s
        hip = foot - 58 * s
        back = mode == "back"
        self.ring(x, head, 12 * s, 16 * s, a=a)
        if back:
            self.fill(x, head, 11 * s, 15 * s, a)  # (all hair: he has no face to see)
        else:
            for i in range(-3, 4):
                self.line([(x + i * 3.4 * s, head - 15 * s), (x + i * 4.6 * s, head - (2 if abs(i) > 1 else 8) * s)], 2.2, a)
            for e in (-4.5, 4.5):
                self.fill(x + (e + face * 2) * s, head - 1 * s, 2.2 * s, 2.6 * s, a)
            if mode in ("scream", "run"):
                self.fill(x + face * 2 * s, head + 17 * s, 7.5 * s, 14 * s, a)
        top = head + (32 if mode in ("scream", "run") else 17) * s
        self.line([(x - 9 * s, top), (x - 15 * s, hip), (x + 15 * s, hip), (x + 9 * s, top), (x - 9 * s, top)], a=a)
        for k in range(1, 5):
            y = top + (hip - top) * k / 5
            self.line([(x - (9 + 6 * k / 5) * s, y), (x + (9 + 6 * k / 5) * s, y)], 1.8, int(a * 0.75))
        if mode == "run":
            self.line([(x - 5 * s, hip), (x + 24 * s * face, hip + 26 * s), (x + 20 * s * face, foot)], a=a)
            self.line([(x + 5 * s, hip), (x - 20 * s * face, hip + 26 * s), (x - 42 * s * face, foot - 14 * s)], a=a)
            hands = [(x + 52 * s * face, top + 8 * s), (x + 46 * s * face, top + 26 * s)]
        elif mode == "scream":
            self.line([(x - 6 * s, hip), (x - 9 * s, foot)], a=a)
            self.line([(x + 6 * s, hip), (x + 9 * s, foot)], a=a)
            hands = [(x - 34 * s, top - 24 * s), (x + 34 * s, top - 24 * s)]
        else:
            self.line([(x - 6 * s, hip), (x - 6 * s, foot)], a=a)
            self.line([(x + 6 * s, hip), (x + 6 * s, foot)], a=a)
            hands = [(x - 20 * s, hip + 16 * s), (x + 20 * s, hip + 16 * s)]
        for i, h in enumerate(hands):
            side = -1 if i == 0 else 1
            self.line([(x + side * 9 * s, top + 3 * s), h], a=a)
            for f in (-0.5, 0.0, 0.5):
                g = math.atan2(h[1] - top, h[0] - x) + f
                self.line([h, (h[0] + math.cos(g) * 9 * s, h[1] + math.sin(g) * 9 * s)], 1.8, a)

    def noise(self, x, y, r0, r1, n=9, span=(0, math.tau)):
        """The lines a scream comes out with."""
        for i in range(n):
            g = span[0] + (span[1] - span[0]) * (i + 0.5) / n
            self.line([(x + math.cos(g) * r0, y + math.sin(g) * r0), (x + math.cos(g) * r1, y + math.sin(g) * r1)], 2.2)

    def door(self, x, foot, h=128, w=40):
        self.line([(x - w / 2, foot), (x - w / 2, foot - h), (x + w / 2, foot - h), (x + w / 2, foot), (x - w / 2, foot)], 3.4)
        self.line([(x - w / 2 + 7, foot - h + 9), (x + w / 2 - 7, foot - h + 9), (x + w / 2 - 7, foot - 70), (x - w / 2 + 7, foot - 70), (x - w / 2 + 7, foot - h + 9)], 1.8)
        self.fill(x - w / 2 + 8, foot - 56, 2.6, 3)

    # --- ...and the chalk itself ---------------------------------------------

    def done(self, seed):
        m = np.asarray(self.img.resize((W, H), Image.LANCZOS), np.float32) / 255
        rng = np.random.default_rng(seed)
        grain = rng.random((H, W))
        coarse = np.asarray(Image.fromarray((rng.random((H // 5, W // 5)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
        a = m * np.clip(0.45 + 0.8 * grain, 0, 1) * (0.62 + 0.5 * coarse)
        # What the duster left of it.
        smear = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), np.float32) / 255
        a = np.clip(a + smear * 0.12 * (0.5 + coarse), 0, 1)
        out = np.zeros((H, W, 4), np.uint8)
        out[..., :3] = (226, 226, 214)
        out[..., 3] = (a * 255).astype(np.uint8)
        return out


def eyes_or_camera():
    b = Board(3)
    f = 178
    b.kid(38, f)
    b.dashes((60, f - 64), (142, f - 126))
    b.him(172, f, mode="scream")
    b.noise(174, f - 128, 34, 47, 11, (-math.pi * 0.98, -0.02 * math.pi))
    b.line([(230, 14), (229, 182)], 2.2, 150)
    b.kid(268, f, camera=True, look=False)
    b.dashes((318, f - 66), (372, f - 100))
    b.him(402, f, mode="back")
    b.line([(432, 12), (432, f), (452, f + 6)], 3.6)  # (the wall)
    for y in range(30, 170, 20):
        b.line([(433, y), (446, y - 9)], 1.8, 130)
    return b.done(3)


def behind():
    b = Board(8)
    f = 178
    b.him(58, f - 26, 1, size=0.62, a=120)
    b.him(152, f - 14, 1, size=0.80, a=170)
    b.him(272, f, 1, size=1.0)
    b.kid(352, f)
    for x in (92, 112, 196, 216, 314):  # his shoes, on the way to you
        b.ring(x, f + 3, 6, 2.6, 2.0, 190)
    return b.done(8)


def hidden_in_time():
    b = Board(12)
    f = 178
    b.him(62, f, mode="scream", size=0.92)
    b.noise(63, f - 118, 32, 45, 11, (-math.pi * 0.98, -0.02 * math.pi))
    for x in (124, 131):  # the wall between his room and the next
        b.line([(x, 10), (x + 1, f)], 3.0)
    # The wardrobe, and who is in it.
    b.line([(168, f), (168, 62), (242, 62), (242, f), (168, f)], 3.6)
    b.kid(205, f - 6, look=False, size=0.95)
    for y in range(74, 172, 12):
        b.line([(173, y), (190, y)], 1.6, 140)
        b.line([(220, y), (237, y)], 1.6, 140)
    b.him(352, f, 1, mode="run")
    for y in (44, 60, 96):  # (gone by)
        b.line([(280, f - y), (306, f - y)], 2.0, 170)
    return b.done(12)


def main():
    sheet = np.concatenate([eyes_or_camera(), behind(), hidden_in_time()])
    Image.fromarray(sheet, "RGBA").save(OUT)
    print("wrote", OUT, sheet.shape)
    if "--preview" in sys.argv:
        im = Image.fromarray(sheet, "RGBA")
        bg = Image.new("RGBA", im.size, (38, 52, 46, 255))
        bg.alpha_composite(im)
        bg.convert("RGB").save(sys.argv[sys.argv.index("--preview") + 1])


if __name__ == "__main__":
    main()
