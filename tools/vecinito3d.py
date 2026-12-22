"""The shape of Vecinito, shared by gen_vecinito_3d.py (the game's models) and
gen_tv.py (the programme): a man-sized mascot costume, 1989, made cheaply
and worn for years. Matted mustard fur, a head like a drum that does not
quite meet the body, a cream muzzle with the smile sewn on in black thread,
loose plastic eyes, a red felt bow, stuffed white gloves.

`Figure` works out where every part goes for a pose and hands them back as
pieces (what each is made of -> its clay): nothing is skinned, each pose is
sculpted where it stands, so the cloth folds where that pose folds it.

Metres, y up, facing -z, feet on y = 0 (sculpt3d's axes).
"""
import math

import numpy as np

from sculpt3d import Clay

# What each piece is made of.
FUR, FELT, GLOVE, BOW, INSIDE, EYE, PUPIL, NOSE, THREAD, SOLE, EAR, STUFFING, TOOTH, BUTTON, SKIN = range(1, 16)

SIDES = ((-1.0, "l"), (1.0, "r"))
UPPER, FORE = 0.36, 0.36
EYE_AT = np.array([0.118, 0.345, -0.243])
EYE_R = 0.068


def rot(x=0.0, y=0.0, z=0.0):
    """Degrees. +x: the top goes forward (towards -z); +z: towards its right (+x)."""
    x, y, z = -math.radians(x), math.radians(y), -math.radians(z)
    rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return ry @ rx @ rz


class At:
    """A frame in space: turns and places the volumes written in it."""

    def __init__(self, r=np.eye(3), o=(0, 0, 0)):
        self.r, self.o = np.asarray(r, float), np.asarray(o, float)

    def __call__(self, p):
        return np.asarray(p, float) @ self.r.T + self.o

    def then(self, r=np.eye(3), o=(0, 0, 0)):
        return At(self.r @ r, self(o))

    def ball(self, c, p, r, k=0.012, cut=False, turn=None):
        c.ball(self(p), r, k, cut, self.r if turn is None else self.r @ turn)

    def chain(self, c, pts, radii, k=0.012, cut=False):
        c.chain([self(p) for p in pts], radii, k, cut)

    def front(self, clay, x, y):
        """z (in this frame) of the clay met coming from the front."""
        z = np.linspace(-0.6, 0.2, 500)
        return float(z[np.argmax(clay.at(self(np.stack([np.full(500, x), np.full(500, y), z], 1))) < 0)])


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


class Figure:
    """hips: their height; lean, turn: of the body (degrees); head: (pitch,
    yaw, roll); lift: the head pulled off the shoulders; hands: per side
    {at, fingers, palm, curl, spread, pole} or None (no glove); legs: per
    side, (hip pitch, knee bend); empty: nobody inside, 0..1."""

    def __init__(self, hips=0.82, lean=0.0, sway=0.0, turn=0.0, head=(0, 0, 0), lift=0.0, hands=None, legs=((0, 0), (0, 0)), empty=0.0,
                 pupils=((0.1, 0.1), (0.1, 0.1)), at=(0, 0, 0), torn=False, mouth_open=0.0, loose_eye=False, toes=0.0, pupil=0.030):
        self.p = {}
        self.empty, self.torn, self.mouth_open, self.loose_eye = empty, torn, mouth_open, loose_eye
        self.pupils, self.toes, self.pupil = pupils, toes, pupil
        root = At(rot(y=turn), at)
        self.hips = root.then(o=(0, hips, 0))
        self.spine = self.hips.then(rot(x=lean, z=sway))
        self.head = self.spine.then(rot(*head), (0.012, 0.80 + lift, -0.01))
        self.legs, self.hands = legs, hands or {}

    def piece(self, name, tag):
        return self.p.setdefault(name, (tag, Clay()))[1]

    def build(self, legs=True, body=True):
        if body:
            self._trunk()
            for i, (s, n) in enumerate(SIDES):
                if legs:
                    self._leg(s, n, *self.legs[i])
                if self.hands.get(n):
                    self._arm(s, n, self.hands[n])
        self._head()
        return self.p

    # --- the suit ---------------------------------------------------------------

    def _trunk(self):
        c, at, e = self.piece("trunk", FUR), self.spine, self.empty
        thin = 1 - 0.34 * e
        at.ball(c, (0, 0.30, 0.01), (0.325 - 0.02 * e, 0.40, 0.275 * thin), 0.05)
        at.ball(c, (0, 0.13, -0.015), (0.345 - 0.03 * e, 0.27, 0.300 * thin), 0.08)   # the padding has slid down
        at.ball(c, (0, 0.55, 0.0), (0.265, 0.155, 0.195 * thin), 0.08)
        for s, _n in SIDES:
            at.ball(c, (0.255 * s, 0.565, 0.0), (0.115, 0.115, 0.115), 0.07)
        # The neck: a hole with a rolled edge, and nothing to see down it.
        ring = [(0.165 * math.sin(a), 0.705 - 0.012 * math.cos(a), 0.135 * math.cos(a)) for a in np.linspace(0, math.tau, 17)]
        at.chain(c, ring, 0.024, 0.02)
        at.ball(c, (0, 0.76, 0), (0.135, 0.115, 0.108), 0.015, cut=True)
        at.ball(self.piece("gap", INSIDE), (0, 0.69, 0), (0.137, 0.075, 0.110))
        # The belly: a patch of cream felt, sewn on.
        b = self.piece("belly", FELT)
        at.ball(b, (0, 0.265, -0.062 * thin), (0.262, 0.315, 0.252 * thin), 0.01)
        # The bow.
        c = self.piece("bow", BOW)
        z = at.front(self.p["trunk"][1], 0.0, 0.645) - 0.012
        for s, _n in SIDES:
            t = rot(z=-10 * s + 5)
            at.ball(c, (0.080 * s, 0.642 + 0.004 * s, z - 0.012), (0.074, 0.050, 0.026), 0.01, turn=t)
            at.ball(c, (0.118 * s, 0.645 + 0.004 * s, z - 0.030), (0.036, 0.020, 0.016), 0.01, True, t)
            for u in (-0.016, 0.0, 0.016):
                at.chain(c, [(0.02 * s, 0.642 + 0.3 * u, z - 0.030), (0.085 * s, 0.644 + u, z - 0.036)], [0.007, 0.003], 0.008)
        at.ball(c, (0, 0.642, z - 0.020), (0.024, 0.030, 0.024), 0.004)
        # Down the back, the zip: open a hand's width.
        zc = self.piece("zip", INSIDE)
        pts = []
        for y in np.linspace(0.62, 0.10, 9):
            zz = np.linspace(0.6, 0.0, 400)
            hit = self.p["trunk"][1].at(at(np.stack([np.zeros(400), np.full(400, y), zz], 1))) < 0
            pts.append((0.0, y, float(zz[np.argmax(hit)]) - 0.002))
        at.chain(zc, pts, [0.004, 0.020, 0.030, 0.034, 0.028, 0.016, 0.007, 0.005, 0.004], 0.01)

    def _leg(self, s, n, pitch, knee):
        c = self.piece("leg_" + n, FUR)
        hip = At(self.hips.r @ rot(x=-pitch, z=1.5 * s), self.hips((0.165 * s, 0.03, 0)))
        kn = hip.then(rot(x=knee), (0, -0.40, 0))
        e = self.empty
        hip.chain(c, [(0, 0.0, 0), (0.006 * s, -0.20, 0), (0, -0.40, 0)], [0.158, 0.146 - 0.02 * e, 0.122 - 0.022 * e], 0.05)
        kn.chain(c, [(0, 0, 0), (0, -0.13, 0.01), (0, -0.27, 0.005)], [0.122 - 0.022 * e, 0.128 - 0.015 * e, 0.140], 0.04)
        for y, r in ((-0.215, 0.139), (-0.272, 0.146)):  # the legs are too long: they gather over the feet
            ring = [(r * math.sin(a) * 0.86, y + 0.006 * math.sin(2 * a + s), r * math.cos(a) * 0.86) for a in np.linspace(0, math.tau, 13)]
            kn.chain(c, ring, 0.024, 0.03)
        foot = At(self.hips.r @ rot(x=self.toes, y=-9 * s), kn((0, -0.345, 0)))
        f = self.piece("foot_" + n, FUR)
        foot.ball(f, (0, -0.005, -0.075), (0.142, 0.098, 0.215), 0.03)
        for t in (-0.055, 0.0, 0.055):
            foot.ball(f, (t, 0.012, -0.262 + abs(t) * 0.4), (0.040, 0.055, 0.045), 0.012)
        foot.ball(f, (0, -0.36, -0.07), (3.0, 0.30, 3.0), 0.008, True)
        foot.ball(self.piece("sole_" + n, SOLE), (0, -0.050, -0.082), (0.132, 0.020, 0.206))

    def _arm(self, s, n, h):
        sh = self.spine((0.300 * s, 0.560, 0))
        to = np.asarray(h["at"], float)
        d = to - sh
        ln = np.linalg.norm(d)
        k = max(1.0, ln / (UPPER + FORE) * 1.002)
        a, b = UPPER * k, FORE * k
        x = (a * a - b * b + ln * ln) / (2 * ln)
        pole = np.asarray(h.get("pole", (0.6 * s, -1.0, 0.2)), float)
        pole = unit(pole - unit(d) * (pole @ unit(d)))
        el = sh + unit(d) * x + pole * math.sqrt(max(0.0, a * a - x * x))
        c, e = self.piece("arm_" + n, FUR), self.empty
        c.chain([sh, (sh + el) / 2, el], [0.116, 0.108 - 0.015 * e, 0.100 - 0.015 * e], 0.03)
        c.chain([el, (el + to) / 2, to - unit(to - el) * 0.075], [0.100 - 0.015 * e, 0.099 - 0.01 * e, 0.082], 0.03)
        if h.get("fingers") is not None:
            glove(self.piece("glove_" + n, GLOVE), self.piece("seams_" + n, THREAD), s, to, h["fingers"], h["palm"], h.get("curl", 0.15), h.get("spread", 1.0),
                  1 - 0.35 * e)

    # --- the head ---------------------------------------------------------------

    def _head(self):
        at, c = self.head, self.piece("head", FUR)
        at.ball(c, (0, 0.27, 0.0), (0.318, 0.282, 0.285), 0.03)
        at.ball(c, (0, 0.17, -0.02), (0.300, 0.170, 0.262), 0.06)  # heavy in the jowls
        at.ball(c, (0.16, 0.50, 0.02), (0.075, 0.05, 0.09), 0.09, True)  # a dent: it has been dropped
        for s, _n in SIDES:
            at.chain(c, [(0.060 * s, 0.440, -0.225), (0.165 * s, 0.430, -0.205)], [0.030, 0.024], 0.04)  # over the eyes, a brow
            at.ball(c, EYE_AT * [s, 1, 1] + [0, 0, -0.045], (0.080, 0.080, 0.050), 0.025, True)
        ring = [(0.178 * math.sin(a), 0.012, 0.150 * math.cos(a)) for a in np.linspace(0, math.tau, 17)]
        at.chain(c, ring, 0.026, 0.02)
        at.ball(c, (0, -0.02, 0), (0.150, 0.06, 0.122), 0.012, True)
        at.ball(self.piece("rim", INSIDE), (0, 0.022, 0), (0.152, 0.030, 0.124))
        for s, _n in SIDES:
            # The right one has lost its wire.
            tilt = rot(z=(24 if s < 0 else 50) * s, x=0 if s < 0 else 12)
            o = np.array([0.232 * s, 0.500 if s < 0 else 0.482, 0.03])
            ear = at.then(tilt, o)
            ear.ball(c, (0, 0.045, 0), (0.105, 0.098, 0.050), 0.03)
            ear.ball(c, (0, 0.050, -0.052), (0.066, 0.062, 0.032), 0.01, True)
            ear.ball(self.piece("ears", EAR), (0, 0.050, -0.010), (0.068, 0.064, 0.021))
        # The muzzle, in felt.
        m = self.piece("muzzle", FELT)
        at.ball(m, (0.006, 0.165, -0.235), (0.168, 0.118, 0.118), 0.02)
        at.ball(m, (0.058, 0.185, -0.285), (0.088, 0.075, 0.075), 0.05)
        at.ball(m, (-0.048, 0.183, -0.285), (0.088, 0.075, 0.075), 0.05)
        nose = self.piece("nose", NOSE)
        at.ball(nose, (0.004, 0.243, -0.345), (0.052, 0.036, 0.034))
        self._mouth(at, m)
        self._eyes(at)

    def smile(self, t):
        return 0.006 + 0.112 * t, 0.112 + 0.052 * np.abs(t) ** 2.0

    def _mouth(self, at, m):
        t = np.linspace(-1, 1, 21)
        x, y = self.smile(t)
        o = self.mouth_open
        line = [(a, b, at.front(m, a, b)) for a, b in zip(x, y)]
        th = self.piece("thread", THREAD)
        if o <= 0 and not self.torn:
            at.chain(m, [(a, b, c + 0.001) for a, b, c in line], 0.0075, 0.006, True)
            at.chain(th, [(a, b, c + 0.001) for a, b, c in line], 0.0046, 0.001)
        else:  # the seam has gone: a slit, and dark behind it
            gape = 0.034 * max(o, 0.75 if self.torn else 0)
            for a, b, c, q in [(*l, q) for l, q in zip(line, t)]:
                at.ball(m, (a, b - 0.4 * gape * (1 - q * q), c), (0.013, gape * (1 - 0.92 * q * q) + 0.003, 0.11), 0.002, True)
            at.ball(self.p["head"][1], (0.006, 0.125, -0.285), (0.142, 0.080, 0.100), 0.01, True)
            at.ball(self.piece("throat", INSIDE), (0.006, 0.125, -0.215), (0.140, 0.085, 0.05))
        rng = np.random.default_rng(5)
        for i, q in enumerate(np.linspace(-0.92, 0.92, 10)):
            if self.torn and 1 < i < 9 and i != 5:
                continue
            a, b = self.smile(q)
            slope = math.atan2(0.104 * q, 0.112)
            u = np.array([-math.sin(slope), math.cos(slope)]) * (0.017 + 0.036 * o * (1 - q * q)) + rng.uniform(-0.004, 0.004, 2)
            if o > 0 and i in (4, 5):  # (snapped)
                continue
            pts = []
            low = np.array([0, 0.014 * o * (1 - q * q)])
            for w in (-1, -0.4, 0.4, 1):
                px, py = np.array([a, b]) - low + u * w
                pts.append((px, py, min(at.front(m, px, py), at.front(m, a, b + 0.03 * o)) - (0.003 if abs(w) < 1 else -0.003)))
            at.chain(th, pts, 0.0036, 0.001)
        if self.torn:
            # Teeth, a person's, in there.
            tc = self.piece("teeth", TOOTH)
            for q in np.linspace(-0.72, 0.72, 13):
                a, b = self.smile(q)
                at.ball(tc, (a, b - 0.004, at.front(m, a, b + 0.045) + 0.036 + rng.uniform(-0.002, 0.003)), (0.0062, 0.0125 * rng.uniform(0.8, 1.2), 0.005), 0.0004)

    def _eyes(self, at):
        for i, (s, _n) in enumerate(SIDES):
            o = EYE_AT * [s, 1, 1] + [0, 0.004 * s, 0]
            e = at.then(rot(y=-10 * s, x=-4), o)
            if self.torn and s > 0:  # only the hole it was glued in
                at.ball(self.p["head"][1], o + [0, 0, -0.01], (0.070, 0.066, 0.060), 0.012, True)
                at.ball(self.piece("socket", INSIDE), o + [0, 0, 0.040], (0.080, 0.076, 0.030))
                continue
            if self.loose_eye and s < 0:  # off its glue, on a thread
                at.ball(self.piece("socket", INSIDE), o + [0, 0, 0.004], (0.060, 0.058, 0.020))
                down = self.head.r.T @ np.array([0, -1.0, 0])
                hang = np.array(o) + [0, 0, -0.035] + down * 0.115
                hang[2] = min(hang[2], -0.345)
                at.chain(self.piece("thread", THREAD), [o + [0, 0.0, -0.012], (np.array(o) + hang) / 2 + [0, 0, -0.012], hang], 0.0030, 0.001)
                e = at.then(rot(x=38, y=24, z=30), hang)
            e.ball(self.piece("eyes", EYE), (0, 0, 0), (EYE_R, EYE_R, 0.036), 0.001)
            px, py = self.pupils[i]
            # The pupil rolls loose under the dome.
            d = np.array([px, py]) * 0.036
            e.ball(self.piece("pupils", PUPIL), (d[0], d[1], -0.036 * math.sqrt(max(0.05, 1 - (d @ d) / EYE_R ** 2)) + 0.0035), (self.pupil, self.pupil, 0.0065), 0.001)


class Big:
    """Clay whose sizes are all multiplied."""

    def __init__(self, clay, k):
        self.clay, self.k = clay, k

    def ball(self, c, r, k=0.012, cut=False, turn=None):
        self.clay.ball(c, np.asarray(r) * self.k, k * self.k, cut, turn)

    def bone(self, a, b, ra, rb=None, k=0.012):
        self.clay.bone(a, b, ra * self.k, (ra if rb is None else rb) * self.k, k * self.k)

    def chain(self, pts, radii, k=0.012):
        self.clay.chain(pts, np.asarray(radii) * self.k, k * self.k)


def glove(c, seams, s, wrist, fingers, palm, curl=0.15, spread=1.0, full=1.0, size=1.28):
    """A stuffed glove: three fat fingers and a thumb. `fingers`: where they
    point; `palm`: where the palm looks; `s`: which hand (+1 the right)."""
    big = Big(c, size), Big(seams, size)
    c, seams = big
    v = unit(fingers)
    w = np.asarray(palm, float)
    w = unit(w - v * (w @ v))
    u = np.cross(v, w) * s

    def P(a, b, d=0.0):
        return np.asarray(wrist, float) + (u * a + v * b + w * d) * size
    frame = np.stack([u, v, w], 1)
    if np.linalg.det(frame) < 0:
        frame[:, 0] *= -1
    th = 0.043 * full
    c.ball(P(0, 0.070), (0.074, 0.078, th), 0.02, turn=frame)
    c.ball(P(0.030, 0.045, 0.012), (0.045, 0.050, 0.034 * full), 0.02, turn=frame)
    r = 0.0285 * (0.75 + 0.25 * full)
    for i, a in enumerate((-0.049, 0.0, 0.049)):
        ang = a / 0.049 * 0.20 * spread
        ln = (0.050, 0.056, 0.052)[i]
        p, bend, pts = np.array([a, 0.118 - abs(a) * 0.15, 0.0]), 0.0, []
        for _k in range(4):
            pts.append(P(*p))
            bend += curl * 0.75
            p = p + np.array([math.sin(ang) * math.cos(bend), math.cos(ang) * math.cos(bend), math.sin(bend)]) * ln * 0.62
        c.chain(pts, [r, r * 1.04, r * 1.0, r * 0.90], 0.008)
    ta = 0.55 + 0.35 * spread
    q = [P(0.046, 0.030, 0.008), P(0.046 + 0.046 * math.sin(ta), 0.030 + 0.050 * math.cos(ta), 0.012 + 0.02 * curl),
         P(0.046 + 0.088 * math.sin(ta), 0.030 + 0.096 * math.cos(ta), 0.016 + 0.05 * curl)]
    c.chain(q, [0.034, 0.030, 0.026], 0.014)
    for i in range(12):  # the rolled cuff
        a0, a1 = math.tau * i / 12, math.tau * (i + 1) / 12
        c.bone(P(0.074 * math.sin(a0), -0.012, 0.062 * math.cos(a0)), P(0.074 * math.sin(a1), -0.012, 0.062 * math.cos(a1)), 0.021, k=0.012)
    for a in (-0.030, 0.0, 0.030):  # three sewn lines on the back
        z = -th * math.sqrt(1 - (a / 0.074) ** 2)
        seams.chain([P(a, 0.040, z * 0.93 - 0.002), P(a, 0.070, z - 0.002), P(a, 0.102, z * 0.88 - 0.003)], 0.0036, 0.001)
