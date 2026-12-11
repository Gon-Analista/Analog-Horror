"""The sounds of La Visita's neck (Entity Mode.NECK, 2026-12-11): it stands
still and lets its neck out, and the head goes looking for you along the
ceiling, rooms away. With the naked eye you only hear it, so the sound is
the scare: sinew stretching, cartilage, vertebrae cracking one by one, all
through the same dying tape as the rest of it.

    python tools/gen_neck_audio.py      (needs numpy, scipy)

Writes into game/assets/audio:
    neck_creak  loop: the neck coming along the ceiling (from its head)
    neck_crack  the vertebrae going, as it starts and at each doorway
    neck_found  its head has found you: a wet click, a breath drawn in
    neck_snap   the neck whipping back into the body
    neck_glare  (only the one found) the blow of being looked at
"""
import numpy as np

from gen_audio import SR, fade, normalize, write
from gen_entity_audio import bp, echo, formant_voice, hiss, hp, lp, saturate, tape, vhs_chain

rng = np.random.default_rng(1211)


def white(n):
    return rng.random(n) * 2 - 1


def pop(length=0.05, bright=4500, body=120):
    """One vertebra: a hard dry crack with a little knock under it."""
    m = int(length * SR)
    tt = np.arange(m) / SR
    crack = bp(white(m), 1200, bright) * np.exp(-tt * 140)
    knock = np.sin(2 * np.pi * body * tt) * np.exp(-tt * 45) * 0.6
    return crack * 1.8 + knock


def add(x, at, y, gain=1.0):
    k = int(at * SR)
    m = min(len(y), len(x) - k)
    if m > 0:
        x[k:k + m] += y[:m] * gain


def stretch_creak(n, seed_rate=55.0):
    """Stick-slip of something rubbery and alive being pulled: pulses at a
    slowly wandering rate, through a low resonant band (no wood: sinew)."""
    t = np.arange(n) / SR
    rate = seed_rate + 30 * np.sin(2 * np.pi * 0.35 * t + 1.0) + 18 * np.sin(2 * np.pi * 0.9 * t)
    phase = np.cumsum(rate) / SR
    pulses = np.diff(np.floor(phase), prepend=0.0)
    creak = bp(lp(pulses, 900, 1), 160, 620) * 14
    groan = bp(white(n), 90, 260) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t)) * 0.6
    return creak + groan


def neck_creak():
    n = int(4.0 * SR)
    x = stretch_creak(n)
    # Wet clicks of cartilage, and now and then a vertebra.
    for _ in range(26):
        add(x, rng.uniform(0, 3.9), pop(0.025, 3000, 200), rng.uniform(0.15, 0.4))
    for _ in range(5):
        add(x, rng.uniform(0, 3.8), pop(0.06), rng.uniform(0.5, 0.9))
    # Something wet moving inside it.
    t = np.arange(n) / SR
    x += lp(white(n), 350) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.6 * t + 2.0)) ** 3 * 1.2
    # A seamless loop: the tape's speed curve is periodic, and the ends are
    # crossfaded.
    x = vhs_chain(saturate(x, 1.4), wow=0.02, loop=True, cutoff=3000, drops=1)
    k = int(0.25 * SR)
    head = x[:k].copy()
    x = x[k:]
    x[-k:] = x[-k:] * np.linspace(1, 0, k) + head * np.linspace(0, 1, k)
    return normalize(x, 0.7)


def neck_crack():
    n = int(0.9 * SR)
    x = np.zeros(n)
    at = 0.02
    for i in range(6):
        add(x, at, pop(0.06, 4800 - i * 300, 110 + i * 12), 1.0 - i * 0.08)
        at += rng.uniform(0.05, 0.13)
    t = np.arange(n) / SR
    x += stretch_creak(n, 80.0) * np.exp(-t * 3) * 0.5
    x = echo(saturate(x, 1.8), ((0.05, 0.3), (0.11, 0.15)))
    x = tape(x, wow=0.02) + hiss(n, 0.01)
    return fade(normalize(lp(x, 6500), 0.9), 4)


def neck_found():
    """Found: everything stops. A wet click of the mouth opening, then a
    long breath drawn in through the teeth that rises and rises, a tiny
    giggle caught in it. Close, through the dying tape."""
    n = int(1.7 * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    add(x, 0.0, pop(0.04, 6000, 300), 1.2)
    add(x, 0.09, pop(0.03, 5000, 260), 0.6)
    draw = bp(white(n), 900, 5000) * np.clip((t - 0.12) / 1.2, 0, 1) ** 1.5 * np.where(t < 1.45, 1.0, np.exp(-(t - 1.45) * 30))
    x += draw * 0.9
    giggle = formant_voice([("h", 0.04), ("e", 0.08), ("_", 0.05), ("h", 0.04), ("e", 0.08)], [(0, 520), (1, 610)], 1.0, 1.15, whisper=True)
    add(x, 0.55, normalize(giggle, 1), 0.35)
    x = tape(saturate(x, 1.6), wow=0.035, drags=((1.3, 0.25, 0.12),)) + hiss(n, 0.012)
    return fade(normalize(lp(x, 7000), 0.9), 6)


def neck_snap():
    """The neck whipping back: a ratchet of vertebrae, faster and faster
    and lower, a whoosh, and the head slamming home."""
    n = int(1.0 * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    at, gap = 0.0, 0.07
    while at < 0.55:
        add(x, at, pop(0.04, 4000, 140), 0.8)
        at += gap
        gap = max(0.018, gap * 0.82)
    whoosh = bp(white(n), 300, 2500) * np.exp(-((t - 0.45) / 0.18) ** 2) * 0.9
    x += whoosh
    m = int(0.35 * SR)
    tm = np.arange(m) / SR
    add(x, 0.6, np.sin(2 * np.pi * (70 * np.exp(-tm * 8) + 40) * tm) * np.exp(-tm * 10) + lp(white(m), 500) * np.exp(-tm * 25) * 2, 1.0)
    x = tape(saturate(x, 2.0), wow=0.02, drags=((0.5, 0.3, 0.1),)) + hiss(n, 0.01)
    return fade(normalize(lp(x, 6500), 0.95), 4)


def neck_glare():
    """Only for the one it found: a low blow in the chest and the tape
    under it groaning down, a burst of static."""
    n = int(1.3 * SR)
    t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * (48 * np.exp(-t * 2) + 26) * t) * np.exp(-t * 3.5)
    groan = np.sin(2 * np.pi * np.cumsum(220 * np.exp(-t * 2.2) + 35) / SR) * np.exp(-t * 2) * 0.35
    static = hp(white(n), 1500) * np.exp(-t * 7) * 0.5
    x = saturate(boom * 1.3 + groan + static, 2.2)
    return fade(normalize(lp(x, 5000), 0.9), 5)


def main() -> None:
    write("neck_creak", neck_creak())
    write("neck_crack", neck_crack())
    write("neck_found", neck_found())
    write("neck_snap", neck_snap())
    write("neck_glare", neck_glare())


if __name__ == "__main__":
    main()
