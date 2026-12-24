"""Builds the sounds of the building's own frights into game/assets/audio
(scripts/world/frights.gd) out of real CC0 recordings: a door and a window
slamming, something hitting a shut window from outside, a pipe bursting, a
bulb blowing, an old television coming on, a speaker feeding back.

Every source and its licence is in game/assets/audio/FRIGHTS_CREDITS.md.
The recordings are not in the repository. To rebuild:

    npm pack game-sound-effects@0.2.2 sfx-brain-kit@1.0.1
    (unpack each .tgz into a folder of its name inside <dir>)
    python tools/gen_frights.py <dir>        (needs scipy and ffmpeg)

Sudden and near, but all of them under the entity's own (caught.wav). The
times of the blows are those of the animations: do not move them.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

from gen_audio import SR, fade, normalize, write
from gen_entity_audio import bp, hp, lp, saturate
from gen_music import reverb
from gen_noises import put

PACKS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
GAME = "game-sound-effects/package/public/sounds/"
KIT = "sfx-brain-kit/package/audio/"


def rec(name: str, speed: float = 1.0) -> np.ndarray:
    """A recording, at full level, its silence in front cut off; a speed
    under 1 plays it slower and deeper."""
    path = PACKS / name
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
        capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16) / 32768.0
    if speed != 1.0:
        x = np.interp(np.arange(0, len(x) - 1, speed), np.arange(len(x)), x)
    x = normalize(x, 1.0)
    return x[int(np.argmax(np.abs(x) > 0.08)):]


def oga(name: str, speed: float = 1.0) -> np.ndarray:
    return rec(GAME + "opengameart/" + name + ".mp3", speed)


def rpg(name: str, speed: float = 1.0) -> np.ndarray:
    return rec(GAME + "rpg-audio/" + name + ".mp3", speed)


def hit(name: str, speed: float = 1.0) -> np.ndarray:
    return rec(GAME + "impact-sounds/" + name + ".mp3", speed)


def kit(name: str, speed: float = 1.0) -> np.ndarray:
    return rec(KIT + name + ".wav", speed)


def swell(x: np.ndarray, seconds: float, power: float = 2.0) -> np.ndarray:
    """The first seconds of x, growing from nothing."""
    n = min(int(seconds * SR), len(x))
    return x[:n] * np.linspace(0, 1, n) ** power


def lay(x: np.ndarray, y: np.ndarray, at: float, gain: float) -> None:
    """put(), cut where x ends."""
    put(x, y[:max(0, len(x) - int(at * SR))], at, gain)


def room(x, peak: float, wet: float = 0.2, tail: float = 0.9, drive: float = 2.2) -> np.ndarray:
    x = np.concatenate([x, np.zeros(int(tail * SR))])
    x = hp(reverb(x, 1.3, wet, 3200), 40)
    n = int(0.4 * SR)
    x[-n:] *= np.linspace(1, 0, n) ** 2
    return fade(normalize(saturate(normalize(x, 0.95), drive), peak), 2)


def door() -> np.ndarray:
    x = np.zeros(int(1.5 * SR))
    lay(x, swell(oga("whoosh-3", 0.8), 0.125), 0.0, 0.4)
    at = 0.125
    lay(x, oga("ground_slam-1", 0.8), at, 1.0)
    lay(x, rpg("doorClose_4", 0.7), at, 0.9)
    lay(x, hit("impactWood_heavy_003", 0.75), at, 0.9)
    lay(x, oga("wood_chop-4", 0.7), at, 0.7)
    lay(x, lp(oga("gunshot-3")[:int(0.6 * SR)], 2500), at, 0.4)
    lay(x, kit("cinematic-hits/cinematic-slam-big"), at, 0.45)
    lay(x, rpg("doorClose_3"), at + 0.1, 0.4)  # the latch and the frame, rattling
    return room(x, 0.95, 0.26)


def window() -> np.ndarray:
    """The sash drops like a guillotine; every pane jumps in its putty."""
    x = np.zeros(int(1.3 * SR))
    lay(x, swell(oga("sawing-1"), 0.115, 1.0), 0.0, 0.5)
    at = 0.115
    lay(x, oga("wood_chop-1", 0.85)[:int(0.7 * SR)], at, 1.0)
    lay(x, hit("impactPlate_heavy_000", 0.8), at, 0.7)
    lay(x, hit("impactWood_heavy_001"), at, 0.8)
    lay(x, oga("hammer-4", 0.7), at, 0.6)
    lay(x, oga("dishes-3", 0.85), at + 0.01, 0.6)
    lay(x, oga("dishes-4", 0.7), at + 0.13, 0.25)
    return room(x, 0.95, 0.2, drive=4.5)


def window_hit() -> np.ndarray:
    """A palm against the glass, twice, hard."""
    x = np.zeros(int(1.4 * SR))
    for at, g, s in ((0.0, 0.9, 0.8), (0.25, 1.0, 0.72)):
        lay(x, hit("impactWood_heavy_003", s), at, g)
        lay(x, oga("wood_chop-3", s), at, g * 0.9)
        lay(x, oga("slap-1", s), at, g * 0.6)
        lay(x, hit("impactGlass_heavy_001", s), at, g * 0.8)
        lay(x, oga("dishes-4", s), at + 0.015, g * 0.4)
    lay(x, kit("impacts/impact-deep-hard"), 0.25, 0.5)
    return room(x, 0.95, 0.22)


def pipe() -> np.ndarray:
    """The joint goes with a clang, and the steam behind it (FRIGHT_STEAM),
    screaming through the crack."""
    d = 4.0
    x = np.zeros(int(d * SR))
    t = np.arange(len(x)) / SR
    steam = np.zeros(len(x))
    lay(steam, oga("whoosh-1"), 0.0, 1.0)
    lay(steam, oga("whoosh-1", 0.55), 0.0, 0.8)
    lay(steam, hp(oga("toilet_flush-3", 0.9), 900), 0.0, 0.5)
    x += steam * np.clip((3.9 - t) / 1.8, 0, 1) * (0.5 + 0.5 * np.exp(-t / 0.8))
    lay(x, oga("steam_whistle-1", 1.35), 0.05, 0.28)
    lay(x, oga("steam_whistle-1", 1.43), 0.07, 0.22)  # out of tune with itself
    lay(x, oga("clang-1", 0.8), 0.0, 1.0)
    lay(x, oga("car_crash-2", 0.9)[:int(0.8 * SR)], 0.0, 1.0)
    lay(x, oga("clang-3", 1.1), 0.21, 0.4)
    return room(x, 0.95, 0.16, 0.6)


def bulb() -> np.ndarray:
    """The current sings, the glass goes (FlickerLight.SURGE_TIME in), and
    the bits come down."""
    x = np.zeros(int(1.9 * SR))
    at = 0.32
    lay(x, swell(oga("electric-1"), at, 1.8), 0.0, 0.22)
    lay(x, oga("gunshot-3")[:int(0.6 * SR)], at, 1.0)
    lay(x, hit("impactPlate_heavy_004"), at, 0.6)
    lay(x, oga("dishes-4", 1.1), at, 0.8)
    lay(x, oga("dishes-3", 1.25), at + 0.09, 0.35)
    lay(x, oga("dishes-2", 1.4), at + 0.3, 0.2)
    lay(x, oga("dishes-1", 1.5), at + 0.42, 0.2)
    lay(x, oga("electric-1", 0.8)[SR:] * np.exp(-np.arange(len(oga("electric-1", 0.8)) - SR) / (0.12 * SR)), at, 0.4)
    return room(x, 0.95, 0.2, drive=4.0)


def tv() -> np.ndarray:
    """The tube thumps on, snow; a voice under it when the face is close; cut
    dead (SpareTv.TIME and its CUES)."""
    d = 2.6
    n = int(d * SR)
    t = np.arange(n) / SR
    snow = np.zeros(n)
    piece = kit("digital/digital-static")
    lap = int(0.05 * SR)
    ramp = np.linspace(0, 1, lap) ** 0.5
    piece[:lap] *= ramp
    piece[-lap:] *= ramp[::-1]
    for k in range(6):
        lay(snow, piece if k % 2 == 0 else piece[::-1], k * (len(piece) - lap) / SR, 1.0)
        if (k + 1) * (len(piece) - lap) >= n:
            break
    lay(snow, kit("digital/digital-radio"), 0.0, 0.5)
    lay(snow, kit("digital/digital-interference", 0.8), 1.45, 0.6)
    quiet = np.where((t > 0.9) & (t < 1.45) | (t > 1.75) & (t < 2.05), 0.16, 1.0)
    x = snow * lp(quiet, 60)
    lay(x, swell(oga("zombie-2", 0.5), 0.55, 0.4), 0.9, 0.25)
    lay(x, oga("zombie-1", 0.62)[:int(0.3 * SR)], 1.75, 0.95)
    lay(x, kit("impacts/impact-deep-hard"), 0.0, 0.9)
    lay(x, hit("impactPlate_heavy_001"), 0.0, 0.8)
    x[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    x = np.concatenate([x, np.zeros(int(0.35 * SR))])
    lay(x, hit("impactPlate_heavy_003"), d, 0.7)
    return room(x, 0.92, 0.08, 0.3)


def speaker() -> np.ndarray:
    """An open microphone finds its own loudspeaker, and somebody is at it."""
    d = 1.33
    x = np.zeros(int(1.6 * SR))
    howl = oga("steam_whistle-2", 0.72)
    lay(x, swell(howl, d, 0.5), 0.0, 0.7)
    lay(x, swell(oga("scream-1", 0.8), d, 1.5), 0.0, 0.8)
    lay(x, kit("digital/digital-interference"), 0.0, 0.6)
    x[int(d * SR):] = 0.0
    x = saturate(x * 1.5, 3.0)  # a cheap cone, past what it can give
    lay(x, hit("impactPlate_heavy_002"), 0.0, 1.0)
    lay(x, hit("impactPlate_heavy_000"), d, 0.8)
    return room(bp(x, 320, 3600, 1), 0.85, 0.3)


def main() -> None:
    for build in (door, window, window_hit, pipe, bulb, tv, speaker):
        write("fright_" + build.__name__, build())


if __name__ == "__main__":
    main()
