"""Filters and the worn tape: wow and flutter, drags, dropouts, saturation, the
tape skipping or stopping. What makes a recording sound like real analog
horror (Mandela Catalogue, Local 58). The sounds are in gen_recorded.py.
"""
import numpy as np
from scipy.signal import butter, lfilter

from gen_audio import SR

rng = np.random.default_rng(1410)


def lp(x, hz, order=2):
    b, a = butter(order, hz / (SR / 2), "low")
    return lfilter(b, a, x)


def hp(x, hz, order=2):
    b, a = butter(order, hz / (SR / 2), "high")
    return lfilter(b, a, x)


def bp(x, lo, hi, order=2):
    b, a = butter(order, [lo / (SR / 2), hi / (SR / 2)], "band")
    return lfilter(b, a, x)


def tape(x, wow=0.012, flutter=0.003, drags=(), loop=False):
    """Variable tape speed. `drags` = [(time_s, depth, width_s)] moments
    where the tape slows down and the pitch sinks. For loops the speed
    curve is periodic so the seam stays clean."""
    n = len(x)
    length = n / SR
    t = np.arange(n) / SR
    fw = max(1, round(0.55 * length)) / length if loop else 0.55
    ff = max(1, round(6.5 * length)) / length if loop else 6.5
    rate = 1 + wow * np.sin(2 * np.pi * fw * t + 1.3) + flutter * np.sin(2 * np.pi * ff * t)
    rate += 0.004 * np.sin(2 * np.pi * (fw * 3.0) * t + 0.4)
    for at, depth, width in drags:
        rate -= depth * np.exp(-((t - at) / width) ** 2)
    pos = np.cumsum(rate)
    pos *= (n - 1) / pos[-1]
    idx = np.arange(n)
    if loop:
        return np.interp(pos, idx, x, period=n)
    return np.interp(pos, idx, x)


def dropouts(x, count, loop=False):
    env = np.ones(len(x))
    t = np.arange(len(x))
    for _ in range(count):
        c = rng.integers(0, len(x))
        w = int(rng.uniform(0.05, 0.2) * SR)
        d = np.abs(t - c)
        if loop:
            d = np.minimum(d, len(x) - d)
        env -= 0.85 * np.exp(-(d / w) ** 4)
    return x * np.clip(env, 0.1, 1)


def saturate(x, drive=1.8):
    return np.tanh(x * drive) / np.tanh(drive)


def crush(x, bits=7, mix=0.5):
    q = 2 ** (bits - 1)
    return x * (1 - mix) + np.round(x * q) / q * mix


def echo(x, taps=((0.11, 0.35), (0.23, 0.2), (0.37, 0.1))):
    y = np.copy(x)
    for delay, gain in taps:
        k = int(delay * SR)
        y[k:] += x[:-k] * gain
    return y


def tape_stop(x, seconds=0.7):
    """The last stretch slows down and sinks, like a tape stopping."""
    n = int(seconds * SR)
    if n >= len(x):
        return x
    head, tail = x[:-n], x[-n:]
    t = np.linspace(0, 1, n)
    speed = (1 - t) ** 1.6 * 0.95 + 0.05
    pos = np.cumsum(speed)
    pos = pos / pos[-1] * (n - 1) * 0.55
    return np.concatenate([head, np.interp(pos, np.arange(n), tail) * (1 - t * 0.6)])


def stutter(v, at=0.0, length=0.16, times=2):
    """The tape skips: a scrap repeated before it goes on."""
    i0 = int(at * SR)
    chunk = v[i0:i0 + int(length * SR)]
    return np.concatenate([v[:i0]] + [chunk * (0.8 + 0.1 * k) for k in range(times)] + [v[i0:]])
