"""Generates the sounds of the building's own frights into game/assets/audio
(original synthesis; scripts/world/frights.gd): a door and a window
slamming, something hitting a shut window from outside, a pipe bursting, a
bulb blowing, an old television coming on, a speaker feeding back.

Sudden and near, but all of them under the entity's own (caught.wav).

    python tools/gen_frights.py        (needs scipy)
"""
import numpy as np

from gen_audio import SR, fade, normalize, write
from gen_entity_audio import bp, hp, lp, saturate
from gen_music import reverb
from gen_noises import put, resonate, rng_of, stick_slip, struck, t_of, white


def room(x, peak: float, wet: float = 0.16, tail: float = 0.7) -> np.ndarray:
    x = np.concatenate([x, np.zeros(int(tail * SR))])
    x = hp(reverb(x, 0.9, wet, 3600), 45)
    n = int(0.3 * SR)
    x[-n:] *= np.linspace(1, 0, n) ** 2
    return fade(normalize(saturate(normalize(x, 0.95), 1.6), peak), 2)


def slam(r, low: float, bright: float) -> np.ndarray:
    """Wood meeting wood with all its weight: the crack, then the boom."""
    d = 0.6
    t = t_of(d)
    crack = bp(white(r, d), 500, 5200) * np.exp(-t / 0.011) * 2.6 * bright
    boom = struck([(low, 0.13, 1.5), (low * 1.9, 0.08, 1.0), (low * 3.3, 0.05, 0.7), (low * 6.2, 0.02, 0.5)], d)
    return crack + boom


def door() -> np.ndarray:
    r = rng_of("fright_door")
    x = np.zeros(int(1.0 * SR))
    whoosh = bp(white(r, 0.13), 200, 900) * np.linspace(0, 1, int(0.13 * SR)) ** 2
    put(x, whoosh, 0.0, 0.35)
    put(x, slam(r, 74, 1.0), 0.125, 1.0)
    for at, g in ((0.2, 0.3), (0.265, 0.18), (0.32, 0.1)):  # the latch and the frame, rattling
        put(x, struck([(1450, 0.02, 1.0), (2300, 0.012, 0.7), (320, 0.03, 0.8)], 0.15), at, g)
    return room(x, 0.92)


def pane(r) -> np.ndarray:
    f = r.uniform(1500, 2300)
    return struck([(f, 0.04, 1.0), (f * 1.57, 0.03, 0.7), (f * 2.4, 0.018, 0.4), (420, 0.03, 0.4)], 0.25)


def window() -> np.ndarray:
    """The sash drops like a guillotine; every pane jumps in its putty."""
    r = rng_of("fright_window")
    x = np.zeros(int(1.0 * SR))
    drag = resonate(stick_slip(r, 0.12, lambda u: 260 + 500 * u, 0.3), [(420, 0.2, 3), (1100, 0.2, 2)])
    put(x, drag, 0.0, 0.5)
    put(x, slam(r, 118, 1.1), 0.115, 1.0)
    for k in range(9):
        put(x, pane(r), 0.12 + 0.034 * k + r.uniform(0, 0.02), 0.5 * 0.76 ** k)
    return room(x, 0.9)


def window_hit() -> np.ndarray:
    """A palm against the glass, twice, hard."""
    r = rng_of("fright_window_hit")
    x = np.zeros(int(1.1 * SR))
    for at, g in ((0.0, 1.0), (0.25, 0.75)):
        t = t_of(0.2)
        put(x, struck([(92, 0.09, 1.6), (178, 0.06, 1.0), (330, 0.03, 0.6)], 0.4), at, g)
        put(x, lp(white(r, 0.2), 1800) * np.exp(-t / 0.014), at, g * 1.6)
        for k in range(6):
            put(x, pane(r), at + 0.008 + 0.03 * k + r.uniform(0, 0.015), g * 0.38 * 0.72 ** k)
    return room(x, 0.9)


def pipe() -> np.ndarray:
    """The joint goes with a clang, and the steam behind it (FRIGHT_STEAM)."""
    r = rng_of("fright_pipe")
    d = 4.6
    t = t_of(d)
    x = np.zeros(len(t))
    put(x, struck([(236, 0.3, 1.0), (548, 0.22, 0.9), (1003, 0.14, 0.7), (1567, 0.08, 0.5), (2440, 0.05, 0.4)], 1.2), 0.0, 1.0)
    put(x, bp(white(r, 0.1), 600, 7000) * np.exp(-t_of(0.1) / 0.015), 0.0, 1.8)
    env = np.clip(t / 0.03, 0, 1) * (0.45 + 0.55 * np.exp(-t / 0.7)) * np.clip((3.9 - t) / 1.6, 0, 1)
    gust = 1 + 0.22 * np.sin(2 * np.pi * 9 * t + 2 * np.sin(2 * np.pi * 2.1 * t))
    x += (hp(white(r, d), 2400) * 0.55 + bp(white(r, d), 700, 2000) * 0.5) * env * gust
    for k in range(5):  # what is left in it, dripping
        put(x, struck([(r.uniform(900, 1500), 0.012, 1.0)], 0.06), 3.5 + 0.2 * k + r.uniform(0, 0.08), 0.1)
    return room(x, 0.88, 0.1, 0.4)


def bulb() -> np.ndarray:
    """The filament sings, the glass goes (FlickerLight.SURGE_TIME in), and
    the bits come down."""
    r = rng_of("fright_bulb")
    x = np.zeros(int(1.5 * SR))
    d = 0.32
    t = t_of(d)
    buzz = np.sign(np.sin(2 * np.pi * 100 * t)) * 0.5 + np.sin(2 * np.pi * np.cumsum(1900 + 2600 * (t / d) ** 2) / SR) * 0.4
    put(x, lp(buzz, 5000) * (t / d) ** 1.6, 0.0, 0.4)
    t = t_of(0.3)
    put(x, hp(white(r, 0.3), 350) * np.exp(-t / 0.018) * 2.2 + struck([(170, 0.05, 1.6), (390, 0.03, 0.8)], 0.3), d, 1.0)
    for k in range(18):
        f = r.uniform(2600, 6200)
        put(x, struck([(f, 0.02, 1.0), (f * 1.41, 0.012, 0.6)], 0.12), d + 0.06 + r.exponential(0.09) + 0.02 * k, r.uniform(0.06, 0.28))
    return room(x, 0.9, 0.12)


def tv() -> np.ndarray:
    """The tube thumps on, snow, its whistle; cut dead (SpareTv.TIME)."""
    r = rng_of("fright_tv")
    d = 2.6
    t = t_of(d)
    snow = (hp(white(r, d), 900) * 0.8 + bp(white(r, d), 300, 1500) * 0.6) * np.clip(t / 0.02, 0, 1)
    quiet = np.where((t > 0.9) & (t < 1.45) | (t > 1.75) & (t < 2.05), 0.22, 1.0)
    hum = lp(np.sign(np.sin(2 * np.pi * 50 * t)), 900) * 0.3
    x = snow * lp(quiet, 60) * (0.55 + 0.45 * np.exp(-t / 0.35)) + hum
    put(x, struck([(66, 0.08, 1.8), (150, 0.05, 1.0)], 0.4), 0.0, 1.2)
    x[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    x = np.concatenate([x, np.zeros(int(0.35 * SR))])
    put(x, struck([(720, 0.012, 1.0), (95, 0.05, 1.0)], 0.2), d, 0.7)
    return room(x, 0.8, 0.08, 0.3)


def speaker() -> np.ndarray:
    """An open microphone finds its own loudspeaker."""
    r = rng_of("fright_speaker")
    d = 1.5
    t = t_of(d)
    f = 1180 + 45 * np.exp(-t / 0.2) + 6 * np.sin(2 * np.pi * 5.5 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    howl = (np.sin(ph) + 0.4 * np.sin(2.01 * ph) + 0.2 * np.sin(3.02 * ph)) * np.clip(t / 0.22, 0, 1) ** 1.5
    x = saturate(howl * 1.4, 2.0) + bp(white(r, d), 300, 2600) * 0.12
    x *= np.clip((1.32 - t) / 0.015, 0, 1)
    put(x, struck([(140, 0.05, 1.5), (310, 0.03, 1.0)], 0.12), 0.0, 1.0)
    put(x, struck([(180, 0.04, 1.5), (420, 0.02, 1.0)], 0.12), 1.33, 1.0)
    return room(bp(x, 260, 3400, 1), 0.7, 0.3)


def main() -> None:
    write("fright_door", door())
    write("fright_window", window())
    write("fright_window_hit", window_hit())
    write("fright_pipe", pipe())
    write("fright_bulb", bulb())
    write("fright_tv", tv())
    write("fright_speaker", speaker())


if __name__ == "__main__":
    main()
