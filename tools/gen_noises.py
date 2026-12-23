"""Generates the small noises into game/assets/audio (original synthesis):

  the Visita's body (scripts/entity/entity_noises.gd): bones, nails on the
      wall, the throat, teeth, a murmur that is not words, sniffing at a
      hiding place, panting as it runs, the flash burning it
  the building (scripts/world/house_sounds.gd): lamps and tubes, the fridge,
      a tap, a clock, wood, pipes, something in the wall, wind at a window,
      and for the station the ducts and relays

    python tools/gen_noises.py        (needs scipy)

Everything is seeded per sound: adding one does not change the others.
"""
import zlib

import numpy as np

from gen_audio import SR, fade, normalize, write
from gen_entity_audio import bp, echo, formant_voice, hp, lp, saturate, tape
from gen_music import reverb


def rng_of(name: str) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32(name.encode()))


def t_of(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def white(r, seconds: float) -> np.ndarray:
    return r.random(int(seconds * SR)) * 2 - 1


def put(buf, x, at: float, gain: float = 1.0) -> None:
    i = int(at * SR)
    m = min(len(x), len(buf) - i)
    if m > 0:
        buf[i:i + m] += x[:m] * gain


def struck(modes, seconds: float) -> np.ndarray:
    """Something hit: [(Hz, decay seconds, gain)] ringing together."""
    t = t_of(seconds)
    x = sum(g * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, d, g in modes)
    return x * np.minimum(1, t / 0.0008)


def stick_slip(r, seconds: float, rate, jitter: float = 0.25) -> np.ndarray:
    """Friction: little releases, `rate` of them per second (a function of
    0..1), never quite even."""
    x = np.zeros(int(seconds * SR))
    at = 0.0
    while at < seconds:
        i = int(at * SR)
        if i < len(x):
            x[i] = r.uniform(0.5, 1.0)
        at += max(0.002, 1.0 / rate(at / seconds) * (1 + r.normal(0, jitter)))
    return x


def resonate(x, bands) -> np.ndarray:
    """Pulses through resonances: [(Hz, relative width, gain)]."""
    return sum(g * bp(x, f * (1 - w), f * (1 + w), 1) for f, w, g in bands)


def loop_noise(r, n: int, lo: float, hi: float) -> np.ndarray:
    """Noise in a band that loops without a seam (built in the frequency domain)."""
    f = np.fft.rfftfreq(n, 1 / SR)
    mag = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return normalize(np.fft.irfft(mag * np.exp(2j * np.pi * r.random(len(f))), n), 1)


def body(x, peak: float, wet: float = 0.14, tail: float = 0.35) -> np.ndarray:
    """The finish of everything its body does: near, a little of the room,
    the same worn tape as its voice, no boom."""
    x = np.concatenate([np.zeros(int(0.01 * SR)), x, np.zeros(int(tail * SR))])
    x = hp(reverb(x, 0.7, wet, 3000), 140)
    x = lp(tape(saturate(normalize(x, 0.9), 1.5), wow=0.008), 6500)
    return fade(normalize(x, peak), 12)


# --- the Visita's body -------------------------------------------------------------

def crack(r, size: float) -> np.ndarray:
    """One joint going: a dry snap, the knock of the bone, something wet."""
    d = 0.09
    t = t_of(d)
    snap = bp(white(r, d), 1100, 4800) * np.exp(-t / r.uniform(0.002, 0.005)) * 4.5
    knock = struck([(r.uniform(260, 420) / size, 0.012, 0.8), (r.uniform(700, 1100) / size, 0.007, 0.7)], d)
    wet = bp(white(r, d), 500, 1700) * np.exp(-((t - 0.022) / 0.012) ** 2) * 0.5
    return snap + knock + wet


def bones(v: int) -> np.ndarray:
    """A run of joints going one after the other, up something with too many."""
    r = rng_of(f"bones{v}")
    x = np.zeros(int(1.5 * SR))
    at = 0.02
    for k in range((7, 4, 10)[v]):
        put(x, crack(r, r.uniform(0.8, 1.5)), at, r.uniform(0.35, 1.0))
        at += r.uniform(0.035, 0.1) if r.random() < 0.7 else r.uniform(0.18, 0.32)
    return body(x, 0.7)


def nails(v: int) -> np.ndarray:
    """Four long nails drawn along the wall, catching in the plaster."""
    r = rng_of(f"nails{v}")
    d = (2.4, 1.7)[v]
    t = t_of(d)
    x = np.zeros(len(t))
    for k in range(4):
        base = r.uniform(70, 130)
        wob = r.uniform(0, 6.3)
        p = stick_slip(r, d, lambda u: base * (1 + 0.5 * np.sin(5 * u + wob)) + 25, 0.35)
        nail = resonate(p, [(r.uniform(900, 1300), 0.15, 5), (r.uniform(2100, 2900), 0.12, 6), (r.uniform(3500, 4600), 0.1, 3)])
        nail += bp(white(r, d), 1800, 4200) * 0.05
        gate = np.clip((t - 0.07 * k) / 0.15, 0, 1) * np.clip((d - 0.12 * k - t) / 0.4, 0, 1)
        x += nail * gate * r.uniform(0.6, 1.0)
    press = np.interp(t, np.linspace(0, d, 9), r.uniform(0.35, 1.0, 9))
    return body(x * press, 0.6)


def throat(v: int) -> np.ndarray:
    """Air let out through a throat that no longer closes: the cords open
    one click at a time, slower and slower."""
    r = rng_of(f"throat{v}")
    d = (2.3, 3.0)[v]
    t = t_of(d)
    p = stick_slip(r, d, (lambda u: 34 - 22 * u ** 0.7) if v == 0 else (lambda u: 15 + 24 * np.sin(np.pi * u) ** 2), 0.16)
    x = np.zeros(len(t))
    for f, dec, g in ((480, 0.006, 0.8), (980, 0.005, 1.1), (2350, 0.003, 1.2)):
        x += np.convolve(p, struck([(f, dec, g)], 0.07))[:len(t)]
    air = bp(white(r, d), 500, 2600) * (0.05 + 0.12 * np.sin(np.pi * t / d))
    env = np.clip(t / 0.12, 0, 1) * np.clip((d - t) / 0.5, 0, 1)
    return body((x + air) * env, 0.65)


def teeth(v: int) -> np.ndarray:
    """Its teeth: chattering, then ground together."""
    r = rng_of(f"teeth{v}")
    x = np.zeros(int(2.3 * SR))
    at = 0.03
    for k in range((17, 11)[v]):
        f = r.uniform(1900, 2600)
        put(x, struck([(f, 0.004, 1.0), (f * 1.63, 0.003, 0.6), (720, 0.006, 0.4)], 0.05), at, r.uniform(0.3, 1.0))
        at += r.uniform(0.055, 0.085) if r.random() < 0.88 else r.uniform(0.18, 0.3)
    d = 0.85
    t = t_of(d)
    grind = resonate(stick_slip(r, d, lambda u: 55 + 60 * u, 0.4), [(640, 0.2, 4), (1450, 0.15, 5), (2700, 0.12, 2)])
    put(x, normalize(grind * np.sin(np.pi * t / d) ** 0.7, 1), at + 0.06, 0.45)
    return body(x, 0.6)


def murmur(v: int) -> np.ndarray:
    """Several people whispering at once from inside it, backwards."""
    r = rng_of(f"murmur{v}")
    d = 2.8
    x = np.zeros(int((d + 0.4) * SR))
    for k, size in enumerate((1.0, 0.82, 1.2, 0.9)):
        seg, total = [("_", 0.05)], 0.05
        while total < d - 0.15 * k - 0.3:
            for ph, lo, hi in (("thsvnml"[r.integers(7)], 0.04, 0.08), ("aeiou"[r.integers(5)], 0.07, 0.19)):
                s = r.uniform(lo, hi)
                seg.append((ph, s))
                total += s
            if r.random() < 0.22:
                seg.append(("_", 0.09))
                total += 0.09
        w = formant_voice(seg, [(0, 100), (1, 100)], 1.0, size * (1.0 if v == 0 else 0.93), whisper=True, stretch=1.0)[::-1]
        put(x, hp(normalize(w, 1), 900, 1), 0.13 * k, (1.0, 0.7, 0.5, 0.6)[k])
    t = np.arange(len(x)) / len(x)
    x *= np.sin(np.pi * t) ** 0.6
    return body(x, 0.6, 0.25, 0.6)


def breath(r, d: float, lo: float, hi: float, wet: float) -> np.ndarray:
    """Air drawn or let go, with something loose in the way (`wet`)."""
    t = t_of(d)
    flap = np.convolve(stick_slip(r, d, lambda u: 32 + 12 * u, 0.3), np.exp(-t_of(0.02) / 0.006))[:len(t)]
    return bp(white(r, d), lo, hi) * np.sin(np.pi * t / d) ** 1.2 * (1 - wet + wet * 1.8 * flap)


def sniff(v: int) -> np.ndarray:
    """It smells for you: short draws, closer together, then lets it out."""
    r = rng_of(f"sniff{v}")
    x = np.zeros(int(2.6 * SR))
    at = 0.03
    for k in range((4, 3)[v]):
        d = r.uniform(0.15, 0.24) + (0.16 if k == (3, 2)[v] else 0)
        put(x, breath(r, d, 900 + 120 * k, 4600, 0.25), at, 0.6 + 0.12 * k)
        at += d + r.uniform(0.05, 0.13)
    put(x, breath(r, 0.95, 260, 1500, 0.6), at + 0.18, 0.6)
    return body(x, 0.6, 0.1)


def pant(v: int) -> np.ndarray:
    """Running: ragged breath, in and out, through that throat."""
    r = rng_of(f"pant{v}")
    x = np.zeros(int(1.7 * SR))
    at = 0.02
    for k in range(3):
        put(x, breath(r, 0.2, 800, 3600, 0.35), at, 0.7)
        put(x, breath(r, 0.27, 280, 1900, 0.75), at + 0.22, 1.1)
        at += r.uniform(0.49, 0.55)
    return body(x, 0.7, 0.1)


def burn() -> np.ndarray:
    """The flash: tape and skin on a hot plate, shrivelling."""
    r = rng_of("burn")
    d = 2.6
    t = t_of(d)
    sizzle = hp(white(r, d), 2200) * np.exp(-t / 0.7) * 0.5
    pops = resonate(stick_slip(r, d, lambda u: 170 * (1 - u) ** 2 + 6, 0.9), [(1500, 0.3, 3), (3300, 0.25, 5)]) * np.exp(-t / 1.1)
    f = 520 * np.exp(-t * 1.5) + 60
    melt = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.05 * np.sin(2 * np.pi * 7 * t))) / SR) * np.exp(-t / 0.6) * 0.25
    return body((sizzle + pops + melt) * np.minimum(1, t / 0.02), 0.6)


# --- the building -------------------------------------------------------------------

def far(x, peak: float, wet: float = 0.35, dull: float = 2600, tail: float = 0.8) -> np.ndarray:
    """Somewhere else in the building: through a wall and down a passage."""
    x = np.concatenate([np.zeros(int(0.01 * SR)), x, np.zeros(int(tail * SR))])
    x = lp(reverb(x, 1.3, wet, 2200), dull)
    n = int(0.25 * SR)
    x[-n:] *= np.linspace(1, 0, n) ** 2
    return fade(normalize(x, peak), 4)


def lamp_hum() -> np.ndarray:
    """A filament on tired mains: a small dull hum and the wire singing."""
    r = rng_of("lamp_hum")
    n = int(4 * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in
            ((100, 0.7, 0), (200, 0.7, 1), (300, 0.6, 2), (400, 0.4, 0.5), (600, 0.26, 3), (900, 0.12, 1)))
    sing = loop_noise(r, n, 1700, 2300) * (0.6 + 0.4 * np.sin(2 * np.pi * 100 * t)) * 0.16
    return normalize((x + sing) * (1 + 0.12 * np.sin(2 * np.pi * 0.5 * t) * np.sin(2 * np.pi * 0.75 * t)), 0.4)


def tube_hum() -> np.ndarray:
    """A fluorescent tube's ballast: a flat electric buzz, a loose plate in it."""
    r = rng_of("tube_hum")
    n = int(4 * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for k in range(1, 28):
        f = 100.0 * k
        a = (1 / k ** 0.8) * (1 + 1.8 * np.exp(-((f - 1200) / 350) ** 2))
        x += a * np.sin(2 * np.pi * f * t + r.uniform(0, 6.3)) * (1 + 0.25 * np.sin(2 * np.pi * r.integers(1, 9) * 0.25 * t))
    x += loop_noise(r, n, 2000, 5000) * np.maximum(0, np.sin(2 * np.pi * 100 * t)) ** 3 * 0.6
    return normalize(x, 0.4)


def lamp_tick(v: int) -> np.ndarray:
    """The current jumping a bad contact as the lamp dips."""
    r = rng_of(f"lamp_tick{v}")
    x = np.zeros(int(0.3 * SR))
    at = 0.004
    for k in range((5, 9, 3)[v]):
        d = 0.012
        t = t_of(d)
        put(x, bp(white(r, d), 1400, 7500) * np.exp(-t / r.uniform(0.0008, 0.003)), at, r.uniform(0.25, 1.0))
        at += r.exponential(0.022) + 0.004
    t = t_of(0.3)
    x += np.sign(np.sin(2 * np.pi * 100 * t)) * np.exp(-t / 0.04) * 0.05
    return fade(normalize(lp(x, 7000), 0.5), 2)


def tube_tink(v: int) -> np.ndarray:
    """The starter trying: the tube's glass and tray go tink."""
    r = rng_of(f"tube_tink{v}")
    x = np.zeros(int(0.7 * SR))
    at = 0.004
    for k in range((3, 2)[v]):
        f = r.uniform(2050, 2350)
        put(x, struck([(f, 0.035, 1.0), (f * 1.52, 0.02, 0.5), (f * 2.3, 0.012, 0.3), (430, 0.02, 0.35)], 0.2), at, r.uniform(0.5, 1.0))
        t = t_of(0.09)
        buzz = lp(np.sign(np.sin(2 * np.pi * 100 * t)), 2500) * np.sin(np.pi * t / 0.09)
        put(x, buzz, at + 0.01, 0.16)
        at += r.uniform(0.1, 0.2)
    return fade(normalize(x, 0.5), 3)


def lamp_creak(v: int) -> np.ndarray:
    """The hook a hanging lamp swings from."""
    r = rng_of(f"lamp_creak{v}")
    d = (0.55, 0.42)[v]
    t = t_of(d)
    p = stick_slip(r, d, (lambda u: 150 - 70 * u) if v == 0 else (lambda u: 95 + 80 * u), 0.08)
    x = resonate(p, [(760, 0.08, 4), (1240, 0.07, 5), (2050, 0.06, 3)]) * np.sin(np.pi * t / d) ** 1.3
    return fade(normalize(echo(np.concatenate([x, np.zeros(int(0.2 * SR))]), ((0.03, 0.2), (0.07, 0.1))), 0.45), 5)


def fridge_hum() -> np.ndarray:
    """An old compressor: the motor and its casing rattling a little."""
    r = rng_of("fridge_hum")
    n = int(6 * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in
            ((50, 0.7, 0), (100, 1.0, 1), (150, 0.5, 2), (200, 0.45, 0), (300, 0.25, 1), (350, 0.15, 2), (500, 0.08, 0)))
    x *= 1 + 0.18 * np.sin(2 * np.pi * 1.5 * t) * np.sin(2 * np.pi * (1 / 3) * t)
    x += loop_noise(r, n, 250, 900) * (0.6 + 0.4 * np.sin(2 * np.pi * 25 * t)) * 0.35
    return normalize(x, 0.45)


def fridge_stop() -> np.ndarray:
    """The compressor giving up: it shudders, and the bottles in it clink."""
    r = rng_of("fridge_stop")
    d = 1.5
    t = t_of(d)
    x = np.zeros(len(t))
    at = 0.01
    for k in range(8):
        put(x, struck([(95, 0.05, 1.0), (180, 0.04, 0.6), (410, 0.02, 0.3)], 0.25), at, 0.85 ** k)
        at += 0.07 + 0.012 * k
    for k in range(4):
        f = r.uniform(2300, 3300)
        put(x, struck([(f, 0.05, 1.0), (f * 1.7, 0.03, 0.4)], 0.25), 0.05 + 0.12 * k + r.uniform(0, 0.04), 0.13 * 0.8 ** k)
    return fade(normalize(x, 0.5), 5)


def drip(v: int) -> np.ndarray:
    """A drop into a sink with some water in it: the bubble rings upward."""
    r = rng_of(f"drip{v}")
    d = 0.09
    t = t_of(d)
    f0 = (980, 1230, 840)[v]
    x = np.zeros(int(0.7 * SR))
    put(x, bp(white(r, 0.004), 2000, 7000), 0.003, 0.35)
    put(x, np.sin(2 * np.pi * np.cumsum(f0 * (1 + 5.5 * t)) / SR) * np.exp(-t / 0.018), 0.014, 1.0)
    if v == 1:
        put(x, np.sin(2 * np.pi * np.cumsum(f0 * 1.4 * (1 + 6 * t)) / SR) * np.exp(-t / 0.012), 0.085, 0.4)
    return fade(normalize(reverb(x, 0.8, 0.3, 4500), 0.5), 2)


def clock_tick() -> np.ndarray:
    """A cheap wall clock: tick, tock (a loop of two seconds)."""
    x = np.zeros(int(2 * SR))
    for at, f in ((0.05, 2500), (1.05, 2050)):
        put(x, struck([(f, 0.006, 1.0), (f * 1.8, 0.003, 0.6), (620, 0.012, 0.5)], 0.08), at)
        put(x, struck([(f * 0.8, 0.004, 1.0)], 0.04), at + 0.028, 0.35)
    return normalize(x, 0.5)


def settle(v: int) -> np.ndarray:
    """The house's timber: a beam lets go, or takes the weight slowly."""
    r = rng_of(f"settle{v}")
    x = np.zeros(int(1.4 * SR))
    if v != 1:
        d = 0.8
        t = t_of(d)
        p = stick_slip(r, d, lambda u: 28 + 34 * u, 0.22)
        put(x, normalize(resonate(p, [(290, 0.12, 5), (520, 0.1, 5), (940, 0.1, 2)]) * np.sin(np.pi * t / d) ** 1.5, 1), 0.02, 0.6)
    if v != 0:
        put(x, struck([(150, 0.05, 1.0), (275, 0.035, 1.0), (460, 0.02, 1.0), (820, 0.012, 0.9)], 0.4), 0.05 if v == 1 else 0.85, 1.0)
        put(x, struck([(190, 0.03, 1.0), (390, 0.02, 0.6)], 0.3), 0.19 if v == 1 else 1.02, 0.3)
    return far(x, 0.5)


def pipe_knock(v: int) -> np.ndarray:
    """Hot water gone from a pipe: it shrinks and knocks on its brackets."""
    r = rng_of(f"pipe_knock{v}")
    x = np.zeros(int(1.9 * SR))
    at = 0.02
    for k in range((3, 5)[v]):
        f = 208 * r.uniform(0.985, 1.015)
        put(x, struck([(f, 0.13, 1.0), (f * 2.32, 0.1, 0.7), (f * 4.25, 0.06, 0.4), (f * 6.63, 0.03, 0.25)], 0.6), at, r.uniform(0.35, 0.9))
        at += r.uniform(0.16, 0.42)
    return far(x, 0.5, 0.3, 2200)


def wall_scratch() -> np.ndarray:
    """Something small, busy inside the wall."""
    r = rng_of("wall_scratch")
    x = np.zeros(int(2.2 * SR))
    at = 0.03
    for burst in range(3):
        for k in range(int(r.integers(4, 8))):
            d = r.uniform(0.03, 0.055)
            t = t_of(d)
            put(x, bp(white(r, d), 900, 3800) * np.sin(np.pi * t / d) ** 2, at, r.uniform(0.4, 1.0))
            at += d + r.uniform(0.01, 0.03)
        at += r.uniform(0.18, 0.4)
    return far(x, 0.45, 0.15, 2400, 0.4)


def window_rattle() -> np.ndarray:
    """A gust leans on a loose pane."""
    r = rng_of("window_rattle")
    d = 3.2
    t = t_of(d)
    env = np.exp(-((t - 1.3) / 0.7) ** 2)
    x = bp(white(r, d), 260, 1000) * env * (0.8 + 0.2 * np.sin(2 * np.pi * 3 * t))
    at = 0.85
    while at < 2.0:
        f = r.uniform(900, 1150)
        put(x, struck([(f, 0.012, 1.0), (f * 2.1, 0.008, 0.5), (310, 0.02, 0.5)], 0.1), at, r.uniform(0.08, 0.26))
        at += r.uniform(0.045, 0.14)
    return far(x, 0.5, 0.15, 3200, 0.3)


def duct(v: int) -> np.ndarray:
    """Sheet metal over the ceiling: the air stops and the duct bows back."""
    r = rng_of(f"duct{v}")
    x = np.zeros(int(1.6 * SR))
    for k, at in enumerate(((0.02, 0.34), (0.02, 0.13, 0.62))[v]):
        f = r.uniform(118, 150)
        put(x, struck([(f, 0.16, 1.0), (f * 1.83, 0.12, 0.8), (f * 3.4, 0.07, 0.6), (f * 6.1, 0.03, 0.35)], 0.8), at, 0.75 ** k)
    return far(x, 0.5, 0.4, 2000)


def relay(v: int) -> np.ndarray:
    """A relay in some cabinet nobody has switched off."""
    r = rng_of(f"relay{v}")
    x = np.zeros(int(0.7 * SR))
    for at in ((0.01, 0.12), (0.01, 0.09, 0.38))[v]:
        f = r.uniform(1500, 1900)
        put(x, struck([(f, 0.005, 1.0), (f * 2.2, 0.003, 0.6), (380, 0.012, 0.7)], 0.08), at, r.uniform(0.6, 1.0))
    return far(x, 0.45, 0.2, 3600, 0.3)


def takes(name: str, fn, n: int) -> None:
    """<name>.wav, <name>2.wav..."""
    for v in range(n):
        write(name + (str(v + 1) if v else ""), fn(v))


def main() -> None:
    takes("visita_bones", bones, 3)
    takes("visita_nails", nails, 2)
    takes("visita_throat", throat, 2)
    takes("visita_teeth", teeth, 2)
    takes("visita_murmur", murmur, 2)
    takes("visita_sniff", sniff, 2)
    takes("visita_pant", pant, 2)
    write("visita_burn", burn())
    write("lamp_hum", lamp_hum())
    write("tube_hum", tube_hum())
    takes("lamp_tick", lamp_tick, 3)
    takes("tube_tink", tube_tink, 2)
    takes("lamp_creak", lamp_creak, 2)
    write("fridge_hum", fridge_hum())
    write("fridge_stop", fridge_stop())
    takes("drip", drip, 3)
    write("clock_tick", clock_tick())
    takes("settle", settle, 3)
    takes("pipe_knock", pipe_knock, 2)
    write("wall_scratch", wall_scratch())
    write("window_rattle", window_rattle())
    takes("duct", duct, 2)
    takes("relay", relay, 2)


if __name__ == "__main__":
    main()
