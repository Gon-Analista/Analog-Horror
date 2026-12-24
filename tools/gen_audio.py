"""Writing the game's sounds into game/assets/audio: 22 050 Hz mono WAV. The
sounds themselves are built by gen_recorded.py and gen_frights.py.
"""
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "game" / "assets" / "audio"
SR = 22050


def write(name: str, x: np.ndarray) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    print("  ", name, f"{len(x) / SR:.2f}s")


def normalize(x: np.ndarray, peak: float) -> np.ndarray:
    return x / max(np.abs(x).max(), 1e-6) * peak


def fade(x: np.ndarray, ms: float = 5) -> np.ndarray:
    n = int(ms * SR / 1000)
    x = x.copy()
    x[:n] *= np.linspace(0, 1, n)
    x[-n:] *= np.linspace(1, 0, n)
    return x


def put(buf, x, at: float, gain: float = 1.0) -> None:
    """Adds x to buf, `at` seconds in."""
    i = int(at * SR)
    m = min(len(x), len(buf) - i)
    if m > 0:
        buf[i:i + m] += x[:m] * gain
