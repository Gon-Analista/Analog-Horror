"""Builds the sounds of the third night (the school, El Castigado, the Cara
B) into game/assets/audio out of real CC0 recordings: his shoes, his breath
at your back, the scream, the run that shakes the floor, the door he beats
down; the ink, the floor giving way.

Every source and its licence is in game/assets/audio/SCHOOL_CREDITS.md
(written here). The recordings are not in the repository. To rebuild:

    npm pack game-sound-effects@0.2.2 sfx-brain-kit@1.0.1
    (unpack each .tgz into a folder of its name inside <dir>)
    python tools/gen_school_audio.py <dir>   (needs scipy, ffmpeg, espeak-ng)

El Castigado never speaks (the user, 2026-12-25), he only makes sounds. What
is whispered in the Cara B is no recording of a person: espeak-ng says the
words and only the shape of its mouth is kept, laid over a recorded wind.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, istft, sosfilt, stft

from gen_audio import SR, fade, normalize, write
from gen_music import reverb

PACKS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
CREDITS = Path(__file__).resolve().parent.parent / "game" / "assets" / "audio" / "SCHOOL_CREDITS.md"
SHELVES = {
    "oga": ("game-sound-effects/package/public/sounds/opengameart/", ".mp3"),
    "rpg": ("game-sound-effects/package/public/sounds/rpg-audio/", ".mp3"),
    "hit": ("game-sound-effects/package/public/sounds/impact-sounds/", ".mp3"),
    "kit": ("sfx-brain-kit/package/audio/", ".wav"),
}
RNG = np.random.default_rng(1989)
used: dict[str, list[str]] = {}
_now = ""


def rec(name: str, speed: float = 1.0) -> np.ndarray:
    """A recording ("shelf:name"), at full level, the silence in front cut
    off; a speed under 1 plays it slower and deeper."""
    shelf, file = name.split(":")
    folder, ext = SHELVES[shelf]
    if name not in used.setdefault(_now, []):
        used[_now].append(name)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(PACKS / (folder + file + ext)), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(float)
    if speed != 1.0:
        x = np.interp(np.arange(0, len(x) - 1, speed), np.arange(len(x)), x)
    x = normalize(x, 1.0)
    return x[int(np.argmax(np.abs(x) > 0.05)):]


def _band(x, lo, hi, kind):
    w = [lo, hi] if kind == "band" else (hi if kind == "low" else lo)
    return sosfilt(butter(2, w, kind, fs=SR, output="sos"), x)


def lp(x, f): return _band(x, 0, f, "low")
def hp(x, f): return _band(x, f, 0, "high")
def bp(x, a, b): return _band(x, a, b, "band")


def drive(x, k):
    return np.tanh(normalize(x, 1.0) * k)


def seconds(s): return np.zeros(int(s * SR))


def lay(x, y, at, gain):
    i = int(at * SR)
    y = y[:max(0, len(x) - i)]
    x[i:i + len(y)] += y * gain


def fit(x, s):
    """Cut, or repeated with soft joins, to s seconds."""
    n, j = int(s * SR), int(0.12 * SR)
    out = x.copy()
    while len(out) < n:
        ramp = np.linspace(0, 1, j)
        out = np.concatenate([out[:-j], out[-j:] * (1 - ramp) + x[:j] * ramp, x[j:]])
    return out[:n]


def env(x, points):
    t = np.arange(len(x)) / SR
    return x * np.interp(t, [p[0] for p in points], [p[1] for p in points])


def wobble(x, depth, rate):
    """The pitch wandering, as a worn tape does."""
    n = len(x)
    w = gaussian_filter1d(RNG.standard_normal(n // 64 + 2), SR / 64 / rate)
    w = np.interp(np.arange(n) / 64, np.arange(len(w)), w / w.std())
    return np.interp(np.clip(np.arange(n) + w * depth * SR, 0, n - 1), np.arange(n), x)


def hall(x, tail=1.4, wet=0.3):
    return reverb(np.concatenate([x, seconds(tail)]), tail, wet, 3000)


def loop(x, s, join=0.6):
    """s seconds that go round without a seam."""
    n, j = int(s * SR), int(join * SR)
    x = fit(x, s + join)
    k = np.linspace(0, 1, j)
    out = x[:n].copy()
    out[:j] = x[:j] * np.sqrt(k) + x[n:n + j] * np.sqrt(1 - k)
    return out


def done(x, peak, out=0.25, loud=1.6):
    x = normalize(drive(hp(x, 35), loud), peak)
    n = min(len(x), int(out * SR))
    x[-n:] *= np.linspace(1, 0, n) ** 2
    return fade(x, 2)


def spoken(text, speed, pitch):
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        subprocess.run(["espeak-ng", "-v", "es", "-s", str(speed), "-p", str(pitch), "-w", f.name, text], check=True)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f.name, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def mouthed(words, over):
    """`over` (a recording) saying `words`: only the shape of the mouth, the
    envelope of each instant's spectrum, comes from the voice."""
    n = 1024
    over = fit(over, len(words) / SR)
    _, _, w = stft(words, SR, nperseg=n)
    _, _, o = stft(over, SR, nperseg=n)
    smooth = lambda a: gaussian_filter1d(np.abs(a), 5, axis=0) + 1e-5
    k = smooth(w) / smooth(o)
    _, y = istft(o * np.minimum(k, 400), SR, nperseg=n)
    return normalize(y, 1.0)


# --- El Castigado -------------------------------------------------------------------

def cas_shoe():
    """One school shoe put down behind you, and the sole that squeaks."""
    x = seconds(0.9)
    lay(x, rec("hit:footstep_concrete_002", 0.86), 0.0, 0.9)
    lay(x, lp(rec("rpg:footstep04", 0.8), 2200), 0.01, 0.5)
    lay(x, bp(rec("oga:chop_food-2", 0.9), 1800, 6000), 0.10, 0.10)
    lay(x, bp(rec("rpg:creak2", 1.5), 900, 5000), 0.14, 0.22)
    return done(hall(x, 1.0, 0.34), 0.62, 0.5, 1.2)


def cas_breath():
    """Through the mouth, near, wet. (A loop.)"""
    x = seconds(7.2)
    for i, at in enumerate((0.1, 1.9, 3.75, 5.4)):
        a = bp(rec("oga:zombie-%d" % (1 + i % 3), 0.62), 250, 4200)[:int(1.25 * SR)]
        a = a * np.hanning(len(a))
        lay(x, a, at, 0.8 if i % 2 else 0.6)
        w = hp(rec("oga:wind-2", 1.7), 700)[:int(0.9 * SR)]
        lay(x, w * np.hanning(len(w)), at + 0.85, 0.45)
    lay(x, bp(rec("oga:squish-2", 0.8), 400, 5000), 3.4, 0.12)
    return normalize(drive(loop(lp(x, 5200), 6.4), 1.3), 0.55)


def cas_near():
    """Behind you: a sob held in behind the teeth, and nails starting on the
    wall. (He never speaks: only sounds.)"""
    x = seconds(2.9)
    for at, name, k, long, g in ((0.0, "oga:zombie-4", 0.85, 0.3, 0.5), (0.42, "oga:zombie-4", 0.95, 0.22, 0.6), (0.78, "oga:zombie-2", 0.8, 0.9, 0.8)):
        a = bp(rec(name, k), 220, 3800)[:int(long * SR)]
        lay(x, a * np.hanning(len(a)) ** 0.6, at, g)
    air = hp(rec("oga:wind-2", 1.7), 900)[:int(0.8 * SR)]
    lay(x, air * np.hanning(len(air)), 1.6, 0.35)
    nails = bp(rec("rpg:drawKnife2", 0.45), 900, 6000)[:int(1.1 * SR)]
    lay(x, nails * np.hanning(len(nails)), 1.5, 0.3)
    return done(hall(wobble(x, 0.0011, 3.0), 1.2, 0.26), 0.66, 0.6, 1.5)


def cas_near2():
    """At your ear: the breath going in, and in, the teeth, and it stops."""
    x = seconds(2.2)
    a = bp(rec("oga:zombie-1", 0.55), 250, 4500)
    a = fit(a, 1.7)[::-1]
    lay(x, a * np.linspace(0.05, 1.0, len(a)) ** 1.6, 0.0, 0.9)
    air = hp(fit(rec("oga:wind-2", 1.9), 1.7), 800)
    lay(x, air * np.linspace(0.0, 1.0, len(air)) ** 2, 0.0, 0.5)
    for k in range(9):
        lay(x, bp(rec("hit:impactWood_light_001", 1.7), 900, 6000)[:int(0.05 * SR)], 0.75 + k * (0.115 - 0.003 * k), 0.25 + 0.04 * k)
    x[int(1.7 * SR):] = 0.0
    lay(x, rec("oga:squish-2", 0.8)[:int(0.15 * SR)], 1.72, 0.25)
    return done(hall(wobble(x, 0.0009, 3.0), 0.7, 0.16), 0.7, 0.5, 1.7)


def cas_scream():
    """He has been seen. It starts as air and ends as the whole corridor."""
    x = seconds(2.9)
    voice = wobble(rec("oga:scream-1", 0.80), 0.0008, 9.0)
    lay(x, env(fit(voice, 2.7), [(0, 0.0), (0.18, 0.8), (0.5, 1.0), (2.3, 1.0), (2.7, 0.0)]), 0.05, 1.0)
    lay(x, env(fit(rec("oga:scream-1", 0.52), 2.6), [(0, 0.0), (0.5, 0.8), (2.6, 0.7)]), 0.12, 0.85)
    lay(x, env(fit(rec("oga:roar-3", 0.75), 2.6), [(0, 0.2), (0.7, 1.0), (2.6, 0.6)]), 0.1, 0.8)
    lay(x, bp(fit(rec("oga:steam_whistle-2", 0.93), 2.2), 1500, 7000), 0.45, 0.22)
    lay(x, rec("kit:impacts/impact-deep-hard"), 0.0, 0.8)
    return done(hall(x, 1.5, 0.28), 0.97, 0.9, 3.4)


def cas_relay():
    x = seconds(1.2)
    lay(x, env(fit(rec("oga:scream-1", 0.92), 1.1), [(0, 0.3), (0.08, 1.0), (0.9, 1.0), (1.1, 0.0)]), 0.0, 1.0)
    lay(x, rec("oga:roar-1", 0.8), 0.0, 0.8)
    return done(hall(x, 1.1, 0.25), 0.95, 0.6, 3.2)


def cas_grab():
    """His face at yours."""
    x = seconds(1.9)
    lay(x, fit(rec("oga:roar-5", 0.72), 1.8), 0.0, 0.9)
    lay(x, fit(rec("oga:scream-1", 0.62), 1.7), 0.08, 0.9)
    lay(x, rec("kit:cinematic-hits/cinematic-slam-massive"), 0.0, 0.7)
    lay(x, rec("oga:splash-3", 0.55), 1.0, 0.5)
    return done(hall(x, 0.9, 0.2), 0.97, 0.6, 3.4)


def cas_step():
    """Running: far too heavy for something that thin."""
    x = seconds(0.55)
    lay(x, rec("oga:ground_slam-3", 0.82), 0.0, 0.8)
    lay(x, lp(rec("kit:impacts/impact-deep-firm", 0.9), 400), 0.0, 1.0)
    lay(x, rec("hit:footstep_concrete_000", 0.7), 0.005, 0.55)
    lay(x, hp(rec("hit:impactPlate_heavy_002", 0.8), 600), 0.02, 0.16)
    return done(hall(x, 0.6, 0.22), 0.95, 0.4, 2.6)


def cas_chase():
    """Under his steps: the breath torn out of him and a floor that hums. (A loop.)"""
    x = seconds(6.0)
    lay(x, fit(lp(rec("kit:booms-and-bass/bass-rumble-long", 0.9), 160), 6.0), 0.0, 0.9)
    for i in range(12):
        a = bp(rec("oga:zombie-%d" % (1 + i % 5), 1.15), 300, 5000)[:int(0.34 * SR)]
        lay(x, a * np.hanning(len(a)), 0.1 + i * 0.47, 0.75 if i % 2 else 0.5)
    lay(x, bp(fit(rec("oga:roar-2", 0.45), 6.0), 90, 900), 0.0, 0.35)
    return normalize(drive(loop(x, 5.4), 2.0), 0.72)


def cas_pound():
    x = seconds(0.5)
    lay(x, rec("hit:impactWood_heavy_002", 0.72), 0.0, 0.9)
    lay(x, rec("hit:impactPlate_heavy_001", 0.85), 0.0, 0.5)
    lay(x, rec("oga:ground_slam-1", 0.9), 0.0, 0.5)
    return done(hall(x, 0.8, 0.26), 0.92, 0.5, 2.4)


def cas_burst():
    """The door goes."""
    x = seconds(1.3)
    lay(x, rec("oga:wood_chop-4", 0.7), 0.0, 0.8)
    lay(x, rec("kit:cinematic-hits/cinematic-slam-big"), 0.0, 0.8)
    lay(x, rec("oga:car_crash-2", 0.9)[:SR], 0.02, 0.45)
    lay(x, rec("oga:clang-2", 0.7), 0.12, 0.35)
    return done(hall(x, 1.2, 0.26), 0.97, 0.7, 2.8)


def cas_turn():
    """He obeys: a sole turning on the terrazzo, his forehead on the plaster, a sob."""
    x = seconds(1.6)
    lay(x, bp(rec("oga:sawing-2", 0.6), 300, 4000)[:int(0.5 * SR)], 0.0, 0.4)
    lay(x, bp(rec("rpg:creak1", 1.2), 500, 5000), 0.1, 0.35)
    lay(x, rec("hit:impactSoft_heavy_001", 0.8), 0.62, 0.8)
    sob = mouthed(spoken("ah, ah, ah", 150, 30), bp(rec("oga:zombie-4", 1.2), 250, 4500))
    lay(x, sob, 0.75, 0.5)
    return done(hall(x, 1.2, 0.3), 0.6, 0.6, 1.3)


# --- the school -----------------------------------------------------------------------

def school_ambience():
    """Rain on a flat roof, wind in the shutters, a clock nobody stopped. (A loop.)"""
    x = seconds(26.0)
    lay(x, fit(lp(rec("oga:rain-2", 0.8), 2600), 26.0), 0.0, 0.34)
    lay(x, fit(bp(rec("oga:wind-3", 0.6), 80, 1200), 26.0), 0.0, 0.40)
    for i in range(23):
        lay(x, bp(rec("oga:clock_tick-1"), 800, 6000)[:int(0.25 * SR)], 0.8 + i * 1.08, 0.035)
    for at, name, k in ((6.4, "hit:impactMetal_light_001", 0.10), (14.9, "rpg:creak3", 0.09), (20.2, "hit:impactWood_light_002", 0.10)):
        lay(x, reverb(np.concatenate([lp(rec(name, 0.6), 1800), seconds(1.4)]), 1.6, 0.7, 2000), at, k)
    return normalize(loop(x, 24.0, 1.6), 0.5)


# --- the Cara B ------------------------------------------------------------------------

def b_ambience():
    """The same school from under the ink. (A loop.)"""
    x = seconds(20.0)
    lay(x, fit(lp(rec("kit:booms-and-bass/bass-rumble-long", 0.6), 110), 20.0), 0.0, 0.7)
    lay(x, fit(bp(rec("oga:water_flow-1", 0.4), 80, 700), 20.0), 0.0, 0.5)
    lay(x, fit(bp(rec("oga:crowd-1", 0.35), 120, 800), 20.0), 0.0, 0.22)  # a playground, very far down
    for i, at in enumerate((2.2, 7.9, 12.4, 17.0)):
        lay(x, reverb(np.concatenate([lp(rec("kit:everyday-props/props-drip", 0.6), 2400), seconds(1.8)]), 2.0, 0.7, 2200), at, 0.25)
    return normalize(drive(loop(x, 18.0, 1.6), 1.2), 0.55)


def b_whispers():
    """Behind a wrong door: a class going over its lines. (A loop.)"""
    x = seconds(6.6)
    for i, (at, line) in enumerate(((0.0, "no me daré la vuelta"), (0.9, "está detrás de mí"), (2.3, "no me daré la vuelta"), (3.4, "no le miraré a los ojos"), (4.6, "no me daré la vuelta"))):
        lay(x, mouthed(spoken(line, 118 + 9 * i, 30 + 12 * i), hp(rec("oga:wind-1", 1.6 + 0.1 * i), 500)), at, 0.6)
    return normalize(loop(bp(x, 300, 6500), 6.0), 0.5)


def b_swell():
    """The ink coming up a hand at once."""
    x = seconds(2.2)
    lay(x, lp(rec("oga:ocean_wave-2", 0.7), 1500)[:int(2.1 * SR)], 0.0, 0.7)
    lay(x, lp(rec("oga:splash-2", 0.45), 2000), 0.05, 0.7)
    lay(x, rec("oga:bubbles-3", 0.5), 0.5, 0.45)
    lay(x, lp(rec("kit:booms-and-bass/boom-drop-medium"), 300), 0.0, 0.6)
    return done(x, 0.75, 0.9, 1.6)


def b_crack():
    """The floor gives, and something falls a long way."""
    x = seconds(1.7)
    lay(x, rec("oga:ice-2", 0.7), 0.0, 0.8)
    lay(x, rec("hit:impactMining_003", 0.7), 0.0, 0.8)
    lay(x, rec("oga:ground_slam-2", 0.8), 0.03, 0.6)
    lay(x, lp(rec("oga:splash-5", 0.6), 2500), 0.62, 0.7)
    return done(hall(x, 0.9, 0.22), 0.85, 0.6, 2.0)


def b_seen():
    """The light on you: a pointer on a desk, once."""
    x = seconds(0.9)
    lay(x, rec("oga:slap-1", 0.8), 0.0, 0.9)
    lay(x, rec("hit:impactWood_heavy_000", 0.95), 0.0, 0.8)
    lay(x, rec("kit:impacts/impact-deep-hard"), 0.0, 0.5)
    return done(hall(x, 1.4, 0.36), 0.88, 0.7, 2.0)


def b_bubbles():
    x = seconds(1.0)
    lay(x, lp(rec("oga:bubbles-1", 0.8), 1800), 0.0, 0.8)
    lay(x, lp(rec("oga:swim-1", 0.6), 900), 0.0, 0.5)
    return done(x, 0.55, 0.4, 1.2)


def b_gasp():
    x = seconds(0.9)
    lay(x, lp(rec("oga:splash-1", 0.9), 4000), 0.0, 0.5)
    a = mouthed(spoken("jaaa", 90, 40), hp(rec("oga:wind-2", 1.8), 500))
    lay(x, a, 0.08, 0.7)
    return done(x, 0.6, 0.3, 1.3)


def b_drown():
    x = seconds(2.6)
    for at, name, s in ((0.0, "oga:bubbles-4", 0.7), (0.5, "oga:bubbles-2", 0.55), (1.2, "oga:bubbles-5", 0.4)):
        lay(x, lp(rec(name, s), 1500), at, 0.7)
    lay(x, lp(fit(rec("oga:zombie-5", 0.5), 2.0), 700), 0.2, 0.5)
    lay(x, lp(rec("kit:booms-and-bass/bass-sub-drop-long"), 200), 0.3, 0.8)
    return done(x, 0.85, 1.0, 1.7)


def b_back():
    """Out: a breath, air, a door that shuts behind you."""
    x = seconds(2.2)
    lay(x, rec("kit:reverse-whooshes/reverse-whoosh-long-soft"), 0.0, 0.6)
    lay(x, rec("rpg:doorClose_3", 0.8), 1.15, 0.9)
    lay(x, lp(rec("hit:impactPlate_heavy_003", 0.8), 1800), 1.16, 0.5)
    return done(hall(x, 1.2, 0.3), 0.75, 0.7, 1.5)


SOUNDS = {
    "cas_shoe": cas_shoe, "cas_breath": cas_breath, "cas_near": cas_near,
    "cas_near2": cas_near2, "cas_scream": cas_scream, "cas_relay": cas_relay, "cas_grab": cas_grab,
    "cas_step": cas_step, "cas_chase": cas_chase, "cas_pound": cas_pound, "cas_burst": cas_burst, "cas_turn": cas_turn,
    "school_ambience": school_ambience, "b_ambience": b_ambience, "b_whispers": b_whispers, "b_swell": b_swell, "b_crack": b_crack,
    "b_seen": b_seen, "b_bubbles": b_bubbles, "b_gasp": b_gasp, "b_drown": b_drown, "b_back": b_back,
}
HEAD = """# La tercera noche (el colegio, El Castigado, la Cara B): origen y licencia de las grabaciones

Los sonidos de esta tabla se montan con `tools/gen_school_audio.py` a partir de estas grabaciones. Todas son **CC0 1.0** (dominio público): permiten uso comercial, streaming y monetización, sin obligación de citar.

| Paquete (npm) | Versión | Clave en la tabla | Autores | Licencia declarada |
|---|---|---|---|---|
| [game-sound-effects](https://www.npmjs.com/package/game-sound-effects) | 0.2.2 | `oga` (opengameart), `rpg` (rpg-audio), `hit` (impact-sounds) | Kenney (kenney.nl) y autores de OpenGameArt | CC0 1.0 para los sonidos (README y LICENSE del paquete) |
| [sfx-brain-kit](https://www.npmjs.com/package/sfx-brain-kit) | 1.0.1 | `kit` | SFX Kit, de Wyzowl | CC0-1.0 (package.json) |

Los susurros (`b_whispers`, y los sollozos de `cas_turn` y `b_gasp`) no son de nadie: espeak-ng las dice y solo se conserva la forma de la boca, puesta sobre un rugido o un viento grabados.

| Sonido | Grabaciones |
|---|---|
"""


def main():
    global _now
    for name, build in SOUNDS.items():
        _now = name
        write(name, build())
    CREDITS.write_text(HEAD + "".join("| `%s` | %s |\n" % (n, ", ".join(sorted(used[n]))) for n in SOUNDS))


if __name__ == "__main__":
    main()
