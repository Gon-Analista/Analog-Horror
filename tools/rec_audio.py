"""What the rec_*.py builders share: reading the recordings, cutting and
layering them, the worn tape, the natural voice, and the finish that gives
every sound the length and the loudness the game was mixed for
(tools/audio_levels.json). Which recording went into which sound is noted as
they are read: the credits table is written from that. See gen_recorded.py.
"""
import base64
import hashlib
import json
import re
import subprocess
import sys
import zlib
from functools import lru_cache, partial
from pathlib import Path

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import iirnotch, lfilter, resample_poly

import gen_entity_audio as ea
from gen_audio import SR, write
from gen_entity_audio import bp, crush, echo, hp, lp, saturate, stutter, tape, tape_stop  # noqa: F401 (for the builders)
from gen_music import reverb

PACKS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
HERE = Path(__file__).resolve().parent
LEVELS = json.loads((HERE / "audio_levels.json").read_text())

# Short name -> (npm package, folder in it, extension)
SHELVES = {
    "oga": ("game-sound-effects", "public/sounds/opengameart/", ".mp3"),
    "rpg": ("game-sound-effects", "public/sounds/rpg-audio/", ".mp3"),
    "hit": ("game-sound-effects", "public/sounds/impact-sounds/", ".mp3"),
    "ui": ("game-sound-effects", "public/sounds/interface-sounds/", ".mp3"),
    "but": ("game-sound-effects", "public/sounds/ui-audio/", ".mp3"),
    "kit": ("sfx-brain-kit", "audio/", ".wav"),
    "fx": ("com.mavrodiev.asset-library", "Sounds/Effects/", ".ogg"),
    "bed": ("com.mavrodiev.asset-library", "Sounds/Soundscape/", ".ogg"),
    "sp": ("supersonic-scsynth-samples", "samples/", ".flac"),
    "vsco1": ("minicut-music-samples-1", "VSCO-2-CE/", ".wav"),
    "vsco2": ("minicut-music-samples-2", "VSCO-2-CE/", ".wav"),
    "vcsl": ("minicut-music-samples-1", "VCSL/Idiophones/Struck Idiophones/", ".wav"),
}

BUILDERS = {}   # sound -> (function, is a loop)
USED = {}       # sound -> the recordings in it
_now = ""


def sound(name: str, loop: bool = False):
    """Registers a builder: it returns the raw sound, build() finishes it."""
    def add(fn):
        BUILDERS[name] = (fn, loop)
        return fn
    return add


def takes(name: str, count: int):
    """The same for <name>, <name>2...: the builder gets the take's index."""
    def add(fn):
        for v in range(count):
            BUILDERS[name + (str(v + 1) if v else "")] = (partial(fn, v), False)
        return fn
    return add


# --- reading ------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _load(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def norm(x: np.ndarray, peak: float = 1.0) -> np.ndarray:
    return x / max(np.abs(x).max(), 1e-9) * peak


def speed(x: np.ndarray, k: float) -> np.ndarray:
    """k under 1: slower and deeper."""
    if k == 1.0:
        return x
    if k > 1.0:
        x = lp(x, min(0.95, 0.9 / k) * SR / 2, 4)
    y = np.interp(np.arange(0, len(x) - 1, k), np.arange(len(x)), x)
    return lp(y, k * 0.96 * SR / 2, 4) if k < 1.0 else y  # (nothing up there but the mirror of what is below)


def rec(name: str, k: float = 1.0, at: float = 0.0, long: float = 0.0) -> np.ndarray:
    """A recording at full level, the silence in front cut off, played at
    speed k. at, long: only that piece of it (seconds of the original)."""
    shelf, _, file = name.partition("/")
    pack, folder, ext = SHELVES[shelf]
    USED.setdefault(_now, set()).add(name)
    x = _load(PACKS / pack / "package" / (folder + file + ext))
    if at or long:
        x = x[int(at * SR):int((at + long) * SR) if long else len(x)]
    x = norm(x)
    if at:
        x[:80] *= np.linspace(0, 1, 80)
    else:
        x = x[int(np.argmax(np.abs(x) > 0.06)):]
    return norm(speed(x, k))


def strikes(name: str, long: float, k: float = 1.0, gap: float = 0.3, before: float = 0.008) -> list:
    """The separate blows in a long recording (footsteps, ticks), loudest
    first, each cut to `long` seconds."""
    x = rec(name)
    env = uniform_filter1d(np.abs(x), int(0.01 * SR))
    out, taken = [], env.copy()
    for _ in range(24):
        i = int(np.argmax(taken))
        if taken[i] < 0.12 * env.max():
            break
        taken[max(0, i - int(gap * SR)):i + int(gap * SR)] = 0
        start = max(0, i - int(0.04 * SR))
        rise = np.argmax(np.abs(x[start:i + 1]) > 0.25 * np.abs(x[start:i + int(0.02 * SR)]).max())
        a = max(0, start + int(rise) - int(before * SR))
        y = x[a:a + int(long * SR)].copy()
        m = min(len(y), int(0.03 * SR))
        y[-m:] *= np.linspace(1, 0, m)
        out.append(norm(speed(y, k)))
    return out


# --- cutting and layering -----------------------------------------------------------------

def rng_of(name: str) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32(name.encode()))


def t_of(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(seconds * SR))


def lay(x: np.ndarray, y: np.ndarray, at: float = 0.0, gain: float = 1.0) -> None:
    i = int(at * SR)
    m = min(len(y), len(x) - i)
    if m > 0:
        x[i:i + m] += y[:m] * gain


def lay_round(x: np.ndarray, y: np.ndarray, at: float, gain: float = 1.0) -> None:
    """lay() on a loop: what runs past the end comes round to the start."""
    np.add.at(x, (np.arange(len(y)) + int(at * SR)) % len(x), y * gain)


def cut(x: np.ndarray, seconds: float, out: float = 0.03) -> np.ndarray:
    y = x[:int(seconds * SR)].copy()
    m = min(len(y), int(out * SR))
    y[len(y) - m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2
    return y


def shape(x: np.ndarray, points) -> np.ndarray:
    """Volume along the sound: [(seconds, gain)]."""
    at, g = zip(*points)
    return x * np.interp(np.arange(len(x)) / SR, at, g)


def hump(x: np.ndarray, power: float = 1.0) -> np.ndarray:
    return x * np.sin(np.linspace(0, np.pi, len(x))) ** power


def join(*parts, lap: float = 0.05) -> np.ndarray:
    """One after the other, crossfaded."""
    out = parts[0]
    for p in parts[1:]:
        m = min(int(lap * SR), len(out), len(p))
        w = np.linspace(0, 1, m) ** 0.5
        out = np.concatenate([out[:len(out) - m], out[len(out) - m:] * w[::-1] + p[:m] * w, p[m:]])
    return out


def fill(x: np.ndarray, seconds: float, lap: float = 0.08) -> np.ndarray:
    """Made as long as needed, forwards and backwards by turns."""
    out, k = x, 1
    lap = min(lap, len(x) / SR * 0.4)
    while len(out) < seconds * SR:
        out = join(out, x[::-1] if k % 2 else x, lap=lap)
        k += 1
    return out[:int(seconds * SR)]


def loop(x: np.ndarray, seconds: float, lap: float = 0.5) -> np.ndarray:
    """A loop without a seam: what comes after the end is melted into the start."""
    n, m = int(round(seconds * SR)), int(lap * SR)
    x = fill(x, seconds + lap + 0.01, min(lap, 0.3))
    y = x[:n].copy()
    w = np.linspace(0, 1, m) ** 0.5
    y[:m] = y[:m] * w + x[n:n + m] * w[::-1]
    return y


def looped(fn, x: np.ndarray) -> np.ndarray:
    """A filter run on a loop without a click at the seam."""
    n = len(x)
    return fn(np.tile(x, 3))[n:2 * n]


def envelope(x: np.ndarray, ms: float = 25) -> np.ndarray:
    return norm(uniform_filter1d(np.abs(x), int(ms * SR / 1000)))


def steady(x: np.ndarray, how: float = 0.6) -> np.ndarray:
    """What is said softly brought up to the rest, as a broadcast does."""
    env = np.sqrt(np.maximum(uniform_filter1d(x ** 2, int(0.25 * SR)), 0.0))
    return norm(x * np.maximum(env / env.max(), 0.06) ** -how)


def shadow(voice: np.ndarray, other: np.ndarray) -> np.ndarray:
    """Another throat saying it too: `other` opens and shuts with the voice."""
    return norm(fill(other, len(voice) / SR + 0.01)[:len(voice)] * envelope(voice, 40))


def together(*layers) -> np.ndarray:
    """[(sound, gain)] from the same start, as long as the longest."""
    x = np.zeros(max(len(y) for y, _ in layers))
    for y, g in layers:
        x[:len(y)] += y * g
    return x


def bar(note: float, seconds: float, ring: float = 0.45) -> np.ndarray:
    """One metal bar struck (the second one of a real doorbell), at any
    pitch (Hz) and left to ring."""
    x = rec("oga/doorbell-1", 1.0, 0.285, 0.5)
    for hz in (525.0, 4195.0):   # (the first bar, still sounding)
        b, a = iirnotch(hz, 12, SR)
        x = lfilter(b, a, x)
    x = speed(norm(x), note / 441.0)
    strike = int(0.03 * SR)
    tail = x[strike:int(len(x) * 0.8)]
    env = uniform_filter1d(np.abs(tail), int(0.03 * SR)) + 1e-3
    flat = fill(tail / env * env[0], seconds + 0.1, len(tail) / SR * 0.35)
    k = np.arange(len(flat)) / SR
    return norm(cut(np.concatenate([x[:strike], flat * np.exp(-k / ring)]), seconds, seconds * 0.3))


# --- rooms and tape ------------------------------------------------------------------------

def room(x, size: float = 0.8, wet: float = 0.18, dull: float = 4000, tail: float = 0.4) -> np.ndarray:
    return reverb(np.concatenate([x, silence(tail)]), size, wet, dull)


def far(x, wet: float = 0.4, dull: float = 2600, tail: float = 0.9) -> np.ndarray:
    """Somewhere else in the building."""
    return lp(room(x, 1.4, wet, 2400, tail), dull)


def snow(n: int) -> np.ndarray:
    """An untuned television."""
    piece = rec("kit/digital/digital-static")
    rain = rec("oga/rain-1", 1.6, 1.0, 12.0)
    return norm(fill(piece, n / SR + 0.01)[:n] * 0.7 + hp(fill(rain, n / SR + 0.01)[:n], 1500) * 0.7)


def vcr(x, wow: float = 0.02, dull: float = 4200, drops: int = 1, drags=(), noise: float = 0.012, drive: float = 1.5,
        is_loop: bool = False) -> np.ndarray:
    """A tape played too many times: it wavers and drags, the top is gone,
    the sound drops out, and the tape itself is heard."""
    x = tape(norm(x), wow=wow, flutter=0.004, drags=drags, loop=is_loop)
    chain = lambda y: lp(saturate(y, drive), dull, 3)
    x = looped(chain, x) if is_loop else chain(x)
    x = ea.dropouts(x, drops, is_loop)
    under = snow(len(x) + SR // 2)
    under = loop(under, len(x) / SR, 0.3)[:len(x)] if is_loop else under[:len(x)]
    return x + lp(under, 6500) * noise


def worn(x, wow: float = 0.03, dull: float = 2600, drops: int = 2, drags=(), metal: float = 0.32, metal_hz: float = 41, bits: int = 6,
        grit: float = 0.5, hiss: float = 0.03, copies: int = 2, is_loop: bool = False) -> np.ndarray:
    """The Visita's tape: a copy of a copy of something nobody should have
    recorded. A metallic ring under the voice, crushed, then recorded over
    again: each copy wanders in pitch, shudders, drags, chokes and loses its
    top; the sound drops out for an instant and the tape hisses and hums
    from beginning to end. Without this she is only a good recording."""
    n = len(x)
    t = np.arange(n) / SR
    r = ea.rng = rng_of(_now + " tape")   # (the same tape each time, whatever was built before)
    x = norm(x)
    if metal:
        hz = round(metal_hz * n / SR) * SR / n if is_loop else metal_hz
        x = x * (1 - metal) + x * np.sin(2 * np.pi * hz * t) * metal * 1.4
    x = crush(saturate(norm(x), 2.4), bits, grit)
    for copy in range(copies):
        rate = np.ones(n)   # (whole turns in the length: a loop closes)
        for hz, depth in ((0.45, wow), (1.1, wow * 0.6), (2.7, wow * 0.25), (7.3, 0.0045), (11.0, 0.003)):
            rate += depth * np.sin(2 * np.pi * max(1, round(hz * r.uniform(0.8, 1.25) * n / SR)) * t * SR / n + r.uniform(0, 6.28))
        for at, depth, width in drags if copy == 0 else ():
            rate -= depth * np.exp(-((t - at) / width) ** 2)
        pos = np.cumsum(np.maximum(rate, 0.1))
        pos *= (n - 1) / pos[-1]
        x = np.interp(pos, np.arange(n), x, **({"period": n} if is_loop else {}))
        chain = lambda y: lp(hp(saturate(y + bp(y, 700, 1900, 1) * 0.5, 1.7), 150), dull * (1.3 if copy < copies - 1 else 1.0), 3)
        x = norm(looped(chain, x) if is_loop else chain(x))
    x = ea.dropouts(x, drops, is_loop)
    gate = np.ones(n)
    for _ in range(drops * 2):   # the oxide gone from a stretch of tape: a hole, not a fade
        at, long = int(r.uniform(0.08, 0.9) * n), int(r.uniform(0.012, 0.045) * SR)
        gate[at:at + long] = r.uniform(0.05, 0.3)
    x *= uniform_filter1d(gate, int(0.003 * SR), mode="wrap" if is_loop else "nearest")
    under = snow(n + SR // 2)
    under = loop(under, n / SR, 0.3)[:n] if is_loop else under[:n]
    under = looped(lambda y: hp(lp(y, 6000), 1200), under) if is_loop else hp(lp(under, 6000), 1200)
    turns = round(50 * n / SR) * SR / n if is_loop else 50.0
    hum = sum(g * np.sin(2 * np.pi * turns * k * t) for k, g in ((1, 0.3), (2, 1.0), (3, 0.6), (6, 0.25)))
    floor = norm(under) * hiss * 2.2 * (1 + 0.35 * gate) + hum * hiss * 0.22
    if not is_loop:
        floor *= np.minimum(1, np.minimum(t / 0.06, (t[-1] - t) / 0.15))
    return x + floor


def target() -> int:
    """How long the sound being built has to be, in samples."""
    return LEVELS[_now]["samples"]


def ending(x, seconds: float = 0.4) -> np.ndarray:
    m = min(len(x), int(seconds * SR))
    x = x.copy()
    x[len(x) - m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2
    return x


# --- the natural voice -------------------------------------------------------------------------

_tts = None


def _voice_model():
    """Supertonic 3 (OpenRAIL-M), unpacked from the three npm packages that
    carry it in pieces."""
    global _tts
    if _tts is not None:
        return _tts
    import sherpa_onnx as so
    d = PACKS / "supertonic"
    if not d.exists():
        d.mkdir()
        listing = (PACKS / "donki-lle-voice-multi/package/voice.js").read_text()
        for name, f in json.loads(listing[listing.index("{"):listing.rindex("}") + 1])["files"].items():
            data = b""
            for part in f["parts"]:
                m = re.match(r"@3sln/(donki-lle-voice-multi(?:-\d)?)@[\d.]+/(c/\d+\.js)$", part)
                piece = (PACKS / m[1] / "package" / m[2]).read_text()
                data += base64.b64decode(piece[piece.index('"') + 1:piece.rindex('"')])
            (d / Path(name).name).write_bytes(data)
    f = lambda n: str(d / n)
    _tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(num_threads=1, supertonic=so.OfflineTtsSupertonicModelConfig(
        duration_predictor=f("duration_predictor.onnx"), text_encoder=f("text_encoder.onnx"), vector_estimator=f("vector_estimator.onnx"),
        vocoder=f("vocoder.onnx"), tts_json=f("tts.json"), unicode_indexer=f("unicode_indexer.bin"), voice_style=f("voice.bin")))))
    return _tts


def _read_aloud(text: str, who: int, pace: float) -> np.ndarray:
    """One phrase. The model now and then leaves a hole in one: of a few
    readings, the one with the least silence in it stays."""
    key = hashlib.sha1(f"{text}|{who}|{pace:.2f}".encode()).hexdigest()[:16]
    kept = PACKS / "voice-cache" / f"{key}.npy"
    if kept.exists():
        return np.load(kept, allow_pickle=False)
    import sherpa_onnx as so
    g = so.GenerationConfig()
    g.sid, g.num_steps, g.speed, g.extra = who, 16, pace, {"lang": "es"}
    best, hole = None, 9.0
    for _ in range(4):
        a = _voice_model().generate(text, g)
        x = resample_poly(np.array(a.samples, float), SR, a.sample_rate)
        env = uniform_filter1d(np.abs(x), int(0.02 * SR))
        loud = np.flatnonzero(env > 0.06 * env.max())
        x = norm(x[max(0, loud[0] - 200):loud[-1] + int(0.06 * SR)])
        gap = np.diff(loud).max() / SR
        if gap < hole:
            best, hole = x, gap
        if hole < 0.16:
            break
    kept.parent.mkdir(exist_ok=True)
    np.save(kept, best)
    return best


def drawn_out(x: np.ndarray, k: float) -> np.ndarray:
    """k times as long, at the same pitch."""
    if k <= 1.02:
        return x
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"atempo={1 / k:.3f}", "-f", "f32le", "-"],
        input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def say(text: str, who: int, seconds: float = 0.0, pitch: float = 1.0) -> np.ndarray:
    """A line read by voice `who`, lasting about `seconds`. pitch under 1:
    the whole throat bigger, without the words getting any slower. Phrase by
    phrase, each in its share of the time: two voices saying the same line
    keep together, and time left over goes into the pauses."""
    USED.setdefault(_now, set()).add("voz")
    if not seconds:
        return norm(speed(_read_aloud(text, who, 1.0), pitch))
    parts = [p.strip() for p in re.findall(r"[^.!?,:]+[.!?,:]*", text) if re.search(r"\w", p)]
    share = np.array([len(re.sub(r"\W", "", p)) + 1.5 for p in parts])
    slots = seconds * share / share.sum()
    out = np.zeros(int((seconds + 0.6) * SR))
    end = 0
    for p, slot, at in zip(parts, slots, np.cumsum(slots) - slots):
        room_for = slot - (0.08 if len(parts) > 1 else 0.0)
        pace = round(float(np.clip(len(_read_aloud(p, who, 1.0)) / SR / (room_for * pitch), 0.8, 1.7)), 2)
        x = _read_aloud(p, who, pace)
        x = drawn_out(x, min(1.45, room_for * pitch * SR / len(x)))
        x = speed(x, float(np.clip(len(x) / SR / room_for, pitch * 0.85, pitch * 1.15)))   # (the last bit by dragging the tape)
        x = steady(x, 0.25)
        lay(out, x, at)
        end = max(end, int(at * SR) + len(x))
    return norm(out[:end])


def whispered(x: np.ndarray) -> np.ndarray:
    """The same words with no voice in them, only air."""
    w, h = 512, 128
    r = rng_of("whisper")
    win = np.hanning(w)
    x = np.concatenate([np.zeros(w), x, np.zeros(w)])
    y = np.zeros(len(x))
    for i in range(0, len(x) - w, h):
        S = np.abs(np.fft.rfft(x[i:i + w] * win))
        y[i:i + w] += np.fft.irfft(S * np.exp(2j * np.pi * r.random(len(S)))) * win
    return norm(hp(y[w:-w], 700))


# --- the finish --------------------------------------------------------------------------------

def loudness(x: np.ndarray, is_loop: bool = False) -> float:
    """How loud it is to the ear, in dB (after ITU-R BS.1770): the low end
    counts for less; a short sound counts by its loudest 0.4 s."""
    b, a = [1.53512486, -2.69169619, 1.19839281], [1.0, -1.69065929, 0.73248077]  # (at 48 kHz)
    y = resample_poly(np.concatenate([x, x]) if is_loop else x, 320, 147)
    y = lfilter([1.0, -2.0, 1.0], [1.0, -1.99004745, 0.99007225], lfilter(b, a, y))
    if is_loop:
        return 10 * np.log10(np.mean(y[len(y) // 2:] ** 2) + 1e-12)
    m = int(0.4 * 48000)
    p = uniform_filter1d(np.concatenate([np.zeros(m), y ** 2, np.zeros(m)]), m)[::480]
    return 10 * np.log10(p[p > p.max() * 0.1].mean() + 1e-12)


def held(x: np.ndarray, peak: float, is_loop: bool = False) -> np.ndarray:
    """Nothing over `peak`: the gain dips around what would be."""
    g = np.minimum(1.0, peak / np.maximum(np.abs(x), 1e-9))
    if g.min() >= 1.0:
        return x
    m, mode = int(0.006 * SR), "wrap" if is_loop else "nearest"
    return np.clip(x * uniform_filter1d(minimum_filter1d(g, 2 * m + 1, mode=mode), m, mode=mode), -peak, peak)


def build(name: str) -> dict:
    """Builds one sound, to the length and loudness of the one it replaces."""
    global _now
    _now = name
    USED[name] = set()
    fn, is_loop = BUILDERS[name]
    ea.rng = rng_of(name)
    x = np.asarray(fn(), float)
    assert np.isfinite(x).all() and np.abs(x).max() > 0, name
    want = LEVELS[name]
    n = want["samples"]
    if is_loop:
        assert len(x) == n, (name, len(x), n)
        x = looped(lambda y: hp(y, 20), x)
    else:
        x = np.concatenate([x, np.zeros(max(0, n - len(x)))])[:n]
        x = hp(x, 20)
        x[:32] *= np.linspace(0, 1, 32)
        x = ending(x, min(0.25, n / SR * 0.12))
    x = norm(x, 0.7)
    for _ in range(6):
        x = held(x * 10 ** ((want["loudness"] - loudness(x, is_loop)) / 20), 0.97, is_loop)
    write(name, x)
    return {"name": name, "want": want["loudness"], "got": round(loudness(x, is_loop), 1), "used": sorted(USED[name])}
