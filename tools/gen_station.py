"""Textures of the furniture of the second night, Canal 9's studios, in the
same pixel-art style and density as the house (128 px per metre,
tools/gen_textures.py, whose helpers this uses). Deterministic: each texture from its own seed.

    python tools/gen_station.py              (all)
    python tools/gen_station.py locker ... (only these)
"""
import sys

import numpy as np

import gen_textures as gt
from gen_textures import K, fbm, grain, grid, posterize, rgb, shade, stretched_noise, wrap_d


def _rng() -> np.random.Generator:
    return gt.rng


def tapes_shelf() -> np.ndarray:
    """1 m of the archive's shelves at 64 x 96 px (three rows of a third of
    a metre, like books.png): the spines of tape boxes, black U-matic cases
    and white VHS sleeves, a coloured dot or a blank label on each, gaps
    where some are missing, one lying flat."""
    h, w = 96, 64
    rng = _rng()
    img = rgb((0.035, 0.033, 0.03), h, w)
    for row in range(3):
        bottom = (row + 1) * 32 - 1
        x = 0
        while x < w:
            umatic = rng.random() < 0.55
            bw = int(rng.integers(4, 6)) if umatic else int(rng.integers(3, 4))
            if x + bw > w:
                bw = w - x
            if rng.random() < 0.08 and x + bw < w - 2:
                x += bw + int(rng.integers(1, 4))
                continue
            bh = int(rng.integers(21, 25)) if umatic else int(rng.integers(17, 20))
            top = bottom - bh
            col = np.array([0.10, 0.10, 0.11]) if umatic else np.array([0.66, 0.64, 0.58])
            col = col * rng.uniform(0.85, 1.1)
            img[top:bottom + 1, x:x + bw] = col
            img[top:bottom + 1, x] *= 0.6
            ly = top + int(rng.integers(3, 6))
            lab = (0.78, 0.76, 0.66) if umatic else (0.30, 0.30, 0.30)
            img[ly:ly + int(rng.integers(5, 10)), x + 1:x + bw - 1] = lab  # the label (blank: never text)
            if rng.random() < 0.6:
                dot = [(0.75, 0.18, 0.14), (0.85, 0.70, 0.15), (0.20, 0.45, 0.75), (0.25, 0.60, 0.30)][int(rng.integers(0, 4))]
                img[bottom - 4:bottom - 2, x + 1:x + min(3, bw - 1)] = dot
            img[top, x:x + bw] *= 1.3  # dust on the tops
            x += bw
    img = shade(img, 0.86 + 0.18 * fbm(h, w, 3, 2))
    img += grain(h, w, 0.03)[..., None]
    return posterize(img, 20)


def locker() -> np.ndarray:
    """Steel lockers: grey-green stove enamel, louvres, dents, rust where
    the paint is chipped at hand height."""
    h, w = 32 * K, 32 * K
    y, x = grid(h, w)
    rng = _rng()
    img = rgb((0.40, 0.45, 0.42), h, w)
    img = shade(img, 0.9 + 0.12 * stretched_noise(h, w, 10, 12, 2))
    img = shade(img, 0.9 + 0.14 * fbm(h, w, 3, 3))
    for _ in range(4):  # dents: a soft dark-light pair
        cx, cy = rng.integers(0, w), rng.integers(0, h)
        d = np.hypot(wrap_d(x, cx, w), wrap_d(y, cy, h))
        img = shade(img, 1 - 0.18 * np.clip(1 - d / (2.5 * K), 0, 1) * np.sign(np.sin(d / K)))
    rust = fbm(h, w, 6, 4) > 0.8
    img[rust] = img[rust] * 0.4 + np.array([0.40, 0.20, 0.08]) * 0.6
    img += grain(h, w, 0.03)[..., None]
    return posterize(img, 22)


def metal() -> np.ndarray:
    """Dark grey painted steel of the racks and the desks in the control
    room: brushed, scratched pale along the edges, a sticker torn off."""
    h, w = 32 * K, 32 * K
    y, x = grid(h, w)
    rng = _rng()
    img = rgb((0.20, 0.21, 0.22), h, w)
    img = shade(img, 0.85 + 0.25 * stretched_noise(h, w, 16, 18, 2))
    img = shade(img, 0.9 + 0.14 * fbm(h, w, 3, 3))
    for _ in range(18):
        sx, sy = rng.integers(0, w), rng.integers(0, h)
        ln = rng.integers(2 * K, 7 * K)
        a = rng.uniform(-0.3, 0.3)
        for i in range(ln):
            img[int(sy + i * a) % h, (sx + i) % w] *= 1.5
    cx, cy = rng.integers(0, w - 6 * K), rng.integers(0, h - 4 * K)
    img[cy:cy + 4 * K, cx:cx + 6 * K] = img[cy:cy + 4 * K, cx:cx + 6 * K] * 0.5 + 0.3
    img += grain(h, w, 0.03)[..., None]
    return posterize(np.clip(img, 0, 1), 22)


# Each with its seed. (The building's surfaces are tools/gen_surfaces.py.)
TEXTURES = {
    "tapes_shelf": (tapes_shelf, 9106),
    "locker": (locker, 9107),
    "metal": (metal, 9108),
}


def main() -> None:
    names = sys.argv[1:]
    print("station textures ->", gt.OUT)
    for name, (make, seed) in TEXTURES.items():
        if names and name not in names:
            continue
        gt.rng = np.random.default_rng(seed)
        gt.save(name, make())


if __name__ == "__main__":
    main()
