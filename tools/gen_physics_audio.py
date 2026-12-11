"""Sounds of the loose things on the floor (Clutter) and the footsteps on
each kind of floor (Player, 2026-12-11). Original synthesis, safe for
streaming; deterministic.

    python tools/gen_physics_audio.py      (needs numpy, scipy)

Writes into game/assets/audio:
    prop_can    a tin can knocked over, rolling a little
    prop_glass  a bottle or a mug: a dull glassy knock and its ring
    prop_wood   a book, a toy block: a dry knock
    prop_ball   a rubber ball bouncing
    step_tile   a footstep on the kitchen / bathroom tiles (hard, a click)
    step_rug    a footstep on a rug (soft, muffled)
    step_wood2  another footstep on the old boards, with a creak now and then
(`step`, the boards, stays as gen_audio.py makes it.)
"""
import numpy as np
from scipy.signal import butter, lfilter

from gen_audio import SR, fade, normalize, write

rng = np.random.default_rng(1212)


def white(n):
    return rng.random(n) * 2 - 1


def bp(x, lo, hi, order=2):
    b, a = butter(order, [lo / (SR / 2), min(hi / (SR / 2), 0.99)], "band")
    return lfilter(b, a, x)


def lp(x, hz, order=2):
    b, a = butter(order, hz / (SR / 2), "low")
    return lfilter(b, a, x)


def t_of(seconds):
    return np.arange(int(seconds * SR)) / SR


def modes(t, freqs, decays, gains):
    """A struck object: a few damped resonances."""
    out = np.zeros_like(t)
    for f, d, g in zip(freqs, decays, gains):
        out += np.sin(2 * np.pi * f * t + rng.random() * 6) * np.exp(-t * d) * g
    return out


def place(x, at, y, gain=1.0):
    k = int(at * SR)
    m = min(len(y), len(x) - k)
    if m > 0:
        x[k:k + m] += y[:m] * gain


def room(x, amount=0.18):
    """A small empty room: a few short reflections, darker each time."""
    out = x.copy()
    for ms, g in ((17, 0.5), (29, 0.35), (43, 0.25), (61, 0.15)):
        k = int(ms * SR / 1000)
        out[k:] += lp(x[:-k], 3000) * g * amount * 3
    return out


def prop_can():
    t = t_of(0.9)
    x = np.zeros_like(t)
    hit = modes(t_of(0.25), [1850, 2640, 3900, 5200], [35, 45, 60, 80], [1, 0.7, 0.5, 0.3])
    hit += bp(white(len(hit)), 2000, 7000) * np.exp(-t_of(0.25) * 90) * 0.8
    place(x, 0.0, hit)
    place(x, 0.13, hit * 0.5)
    # Rolling: a rattle that slows down.
    roll_t = t_of(0.6)
    rate = 26 * np.exp(-roll_t * 2.2)
    phase = np.cumsum(rate) / SR
    ticks = (np.sin(2 * np.pi * phase) > 0.93).astype(float)
    roll = bp(white(len(roll_t)), 1500, 5000) * (0.25 + ticks) * np.exp(-roll_t * 3.2) * 0.35
    place(x, 0.22, roll)
    return fade(normalize(room(x), 0.75), 3)


def prop_glass():
    t = t_of(0.7)
    x = np.zeros_like(t)
    knock = lp(white(int(0.03 * SR)), 1800) * np.exp(-t_of(0.03) * 120) * 1.5
    ring = modes(t_of(0.6), [1320, 2900, 4420, 6100], [9, 14, 20, 30], [0.5, 0.35, 0.25, 0.12])
    place(x, 0.0, knock)
    place(x, 0.004, ring)
    place(x, 0.11, knock * 0.4)
    place(x, 0.113, ring * 0.3)
    return fade(normalize(room(x), 0.7), 3)


def prop_wood():
    t = t_of(0.35)
    x = np.zeros_like(t)
    hit = modes(t_of(0.2), [310, 720, 1450], [40, 60, 90], [1, 0.5, 0.3])
    hit += lp(white(len(hit)), 2500) * np.exp(-t_of(0.2) * 110) * 0.9
    place(x, 0.0, hit)
    place(x, 0.07, hit * 0.35)
    return fade(normalize(room(x), 0.7), 3)


def prop_ball():
    t = t_of(1.4)
    x = np.zeros_like(t)
    bounce = modes(t_of(0.12), [180, 410], [55, 80], [1, 0.4]) + lp(white(int(0.12 * SR)), 900) * np.exp(-t_of(0.12) * 70) * 0.5
    at, gap, g = 0.0, 0.42, 1.0
    while at < 1.25 and g > 0.06:
        place(x, at, bounce, g)
        at += gap
        gap *= 0.7
        g *= 0.62
    return fade(normalize(room(x, 0.25), 0.7), 3)


def footstep(seconds, body_hz, body_decay, click, click_band, soft):
    t = t_of(seconds)
    heel = lp(white(len(t)), soft) * np.exp(-t * 38) * 2.2
    body = np.sin(2 * np.pi * body_hz * t) * np.exp(-t * body_decay) * 0.6
    x = heel + body
    if click > 0:
        c = bp(white(len(t)), *click_band) * np.exp(-t * 160) * click
        x += c
    # The toe, a moment after the heel.
    toe = np.zeros_like(t)
    place(toe, 0.055, lp(white(len(t)), soft * 0.8) * np.exp(-t * 55) * 1.1)
    return x + toe


def step_tile():
    x = footstep(0.2, 140, 45, 1.4, (2500, 7500), 3200)
    return fade(normalize(room(x, 0.3), 0.7), 2)


def step_rug():
    x = footstep(0.2, 70, 35, 0.0, (1, 2), 700)
    return fade(normalize(x, 0.55), 2)


def step_wood2():
    x = footstep(0.32, 95, 30, 0.3, (1200, 3000), 1600)
    # A board giving a little under the weight.
    t = t_of(0.32)
    f = 420 + 90 * np.sin(2 * np.pi * 3 * t)
    creak = bp(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * (white(len(t)) * 0.3 + 1), 500, 2400)
    env = np.clip((t - 0.04) * 12, 0, 1) * np.exp(-np.clip(t - 0.04, 0, None) * 14)
    x += creak * env * 0.12
    return fade(normalize(room(x, 0.2), 0.7), 2)


def main() -> None:
    write("prop_can", prop_can())
    write("prop_glass", prop_glass())
    write("prop_wood", prop_wood())
    write("prop_ball", prop_ball())
    write("step_tile", step_tile())
    write("step_rug", step_rug())
    write("step_wood2", step_wood2())


if __name__ == "__main__":
    main()
