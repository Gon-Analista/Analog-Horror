"""The show's tune, the loop buffer it is written into and the reverb of every
sound. The music is played in rec_music.py.
"""
import numpy as np
from scipy.signal import lfilter

from gen_audio import SR
from gen_entity_audio import lp
MELODY = [72, 76, 79, 76, 77, 81, 79, None, 76, 79, 84, 83, 81, 77, 79, None,
          72, 76, 79, 76, 77, 74, 71, 72]


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


class Track:
    """A loop buffer: anything that runs past the end wraps to the start."""

    def __init__(self, seconds: float):
        self.n = int(seconds * SR)
        self.buf = np.zeros(self.n)

    def add(self, sig: np.ndarray, at: float, gain: float = 1.0) -> None:
        idx = (np.arange(len(sig)) + int(at * SR)) % self.n
        np.add.at(self.buf, idx, sig * gain)


def reverb(x: np.ndarray, size: float = 1.0, wet: float = 0.3, damp_hz: float = 4000) -> np.ndarray:
    """Freeverb-like: parallel feedback combs, then allpasses."""
    out = np.zeros_like(x)
    for d_ms, g in ((29.7, 0.84), (37.1, 0.83), (41.1, 0.82), (43.7, 0.81)):
        d = int(d_ms * size * SR / 1000)
        a = np.zeros(d + 1)
        a[0], a[d] = 1.0, -g
        out += lfilter([1.0], a, np.concatenate([np.zeros(d), x])[: len(x)])
    out = lp(out, damp_hz)
    for d_ms, g in ((5.0, 0.7), (1.7, 0.7)):
        d = int(d_ms * SR / 1000)
        b = np.zeros(d + 1)
        a = np.zeros(d + 1)
        b[0], b[d] = -g, 1.0
        a[0], a[d] = 1.0, -g
        out = lfilter(b, a, out)
    return x * (1 - wet) + out * wet * 0.25
