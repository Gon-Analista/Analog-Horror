"""The Presentadora of Canal 9 (see gen_recorded.py). Nobody is speaking: it
is a station's machine putting words together. A natural voice gives only
the shape of the mouth; what sounds is a dead buzz, the same note for a whole
word and another for the next, as if each had been cut from a different tape,
an octave of itself below and air just behind. No joy, no exclamation marks,
no hurry (as a cheerful hostess she was embarrassing, not frightening: the
user, 2026-12-25). Then the recipe of the Visita's own voice
(gen_visita_audio.py): a metallic ring, crushed, breathed in backwards before
it starts, a dying tape, corridors.

«Canal nueve dice» is not her: it is the station, a man, after a pip. A trap
comes without it, so the ear can tell. Everything else she used to say is a
sound now: the bell, the buzzer, the applause.
"""
import re

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import istft, stft

import gen_entity_audio as ea
from rec_audio import (BUILDERS, SR, bar, bp, crush, cut, echo, ending, fill, lay, loop, looped, lp, norm, rec, reverb, room,
    saturate, say, shape, silence, snow, sound, tape, tape_stop, whispered)
from rec_house import chime

HOSTESS, MAN = 1, 9
HALLS = ((0.09, 0.36), (0.19, 0.24), (0.31, 0.14), (0.47, 0.08))   # down the corridors
CLOSE = ((0.05, 0.25), (0.12, 0.14), (0.2, 0.06))
NOTES = (0.0, -1.0, 0.0, 1.5, -2.0, 0.0, -1.0, -3.0)   # semitones, a word each


def lost_signal(x, count: int):
    """The signal goes for an instant: snow where a piece of a word was."""
    x = x.copy()
    for _ in range(count):
        m = int(ea.rng.uniform(0.04, 0.08) * SR)
        at = int(ea.rng.uniform(0.25, 0.8) * (len(x) - m))
        x[at:at + m] = x[at:at + m] * 0.15 + snow(m + 64)[:m] * np.hanning(m) ** 0.3 * 0.3
    return x


def mouth(voice, note: float, words: int, air: float = 0.3):
    """`voice` said by a buzz: its own pitch thrown away, one flat note to
    each word (about: they are cut where the voice is quietest)."""
    n = len(voice)
    level = gaussian_filter1d(np.abs(voice), 0.02 * SR)
    cuts = [0]
    for k in range(1, words):
        a, b = int((k - 0.4) / words * n), int((k + 0.4) / words * n)
        cuts.append(max(cuts[-1] + 1, a + int(np.argmin(level[a:b]))))
    hz = np.zeros(n)
    for k, (a, b) in enumerate(zip(cuts, cuts[1:] + [n])):
        hz[a:b] = note * 2 ** (NOTES[k % len(NOTES)] / 12)
    hz[int(0.8 * n):] *= np.linspace(1.0, 0.9, n - int(0.8 * n))   # it runs down
    ph = np.cumsum(hz) / SR
    buzz = (2 * (ph % 1.0) - 1) * 0.7 + (2 * ((ph * 1.006) % 1.0) - 1) * 0.35 + (2 * ((ph * 0.5) % 1.0) - 1) * 0.45
    buzz = buzz + ea.rng.standard_normal(n) * air
    size = 1024
    _, _, V = stft(voice, SR, nperseg=size, noverlap=size * 3 // 4)
    _, _, B = stft(buzz, SR, nperseg=size, noverlap=size * 3 // 4)
    even = lambda S: gaussian_filter1d(np.abs(S), 4.0, axis=0) + 1e-4
    m = min(V.shape[1], B.shape[1])
    _, y = istft(B[:, :m] / even(B[:, :m]) * even(V[:, :m]), SR, nperseg=size, noverlap=size * 3 // 4)
    y = norm(np.concatenate([y, np.zeros(n)])[:n])
    for c in cuts[1:]:   # the splice
        y[max(0, c - 60):c + 60] *= 1 - 0.8 * np.hanning(len(y[max(0, c - 60):c + 60]))
    return y


def on_air(text: str, body: float, note: float = 138.0, who: int = HOSTESS, drops: int = 1, stop: bool = False, before: float = 0.5, halls=HALLS,
        tail: float = 0.8, lang: str = "es"):
    """body: seconds of words. Everything has its own room before and after
    it: on the loudspeakers one clip follows another, never over it."""
    voice = say(text, who, body, 0.96, lang)
    words = len(re.findall(r"\w+", text))
    x = mouth(voice, note, words) + whispered(voice) * 0.16
    n = len(x)
    t = np.arange(n) / SR
    x = norm(x) * (0.8 + 0.2 * np.sin(2 * np.pi * 37 * t))
    x = crush(saturate(norm(x), 2.2), 6, 0.4)
    x = bp(x, 260, 3300, 2)   # a ceiling loudspeaker
    x = norm(x + bp(x, 1200, 3000, 1) * 0.7)
    x = lost_signal(x, drops)
    x = np.concatenate([silence(before), x, silence(0.15)])
    if before > 0.2:   # breathed in, backwards
        y = norm(reverb(x[::-1], 1.3, 0.85, 2400)[::-1])
        x = x + y * 0.4
    n = len(x)
    x = tape(x, wow=0.022, flutter=0.005, drags=[(n / SR * 0.7, 0.16, 0.25)])
    x += snow(n + 64)[:n] * 0.035 + fill(rec("bed/Bed/Bed-Room-Tone-Electrical-Buzz", 1.0, 3, 6), n / SR + 0.01)[:n] * 0.06
    if stop:
        x = tape_stop(x, 0.7)
    return ending(echo(lp(np.concatenate([x, silence(tail)]), 4200, 3), halls), 0.35)


# What she says (the game shows each as a subtitle; StationNight.text_for):
# key -> (text, in English, seconds of words, options). The game plays
# <key>_en to whoever plays in English (Sfx.spoken). «Kill», not «turn off»:
# through this voice "on" and "off" sound the same.
LINES = {
    "pr_hello": ("Buenas noches, niños. Obedezcan, solo si Canal Nueve lo dice.", "Good evening, children. Obey, only if Channel Nine says so.",
        5.6, {"stop": True, "before": 0.7}),
    "pr_freeze": ("Todos quietos.", "Everybody freeze.", 1.15, {}),
    "pr_crouch": ("Agáchate.", "Crouch down.", 0.95, {}),
    "pr_stand": ("De pie.", "Stand up.", 0.8, {}),
    "pr_light_on": ("Enciende la linterna.", "Turn on your flashlight.", 1.4, {}),
    "pr_light_off": ("Apaga la linterna.", "Kill your flashlight.", 1.35, {}),
    "pr_look": ("Mírame.", "Look at me.", 0.9, {}),
    "pr_raise": ("Levanta la cámara.", "Raise your camera.", 1.35, {}),
    "pr_hide_out": ("Sal de tu escondite.", "Come out of hiding.", 1.4, {}),
    "pr_find": ("Escondite. Contad hasta diez, y buscadme.", "Hide and seek. Count to ten, and come find me.", 3.6, {}),
    "pr_quiet": ("Silencio en el plató.", "Quiet on the set.", 1.7, {"before": 0.3, "tail": 0.6}),
    "pr_tag": ("Pilla pilla. Corred, niños.", "Tag. Run, children.", 2.7, {}),
    "pr_end": ("Fin del programa. No se vayan.", "End of the show. Do not leave.", 3.6, {"stop": True, "before": 0.7}),
}
for _name, (_es, _en, _body, _how) in LINES.items():
    if _name[3:] in ("freeze", "crouch", "stand", "light_on", "light_off", "look", "raise", "hide_out"):
        _how = {"before": 0.12, "drops": 0, "tail": 0.6, **_how}   # (to be understood, and quickly)
    BUILDERS[_name] = ((lambda text=_es, body=_body, how=_how: on_air(text, body, **how)), False)
    BUILDERS[_name + "_en"] = ((lambda text=_en, body=_body, how=_how: on_air(text, body, lang="en", **how)), False)


def station_says(text: str, lang: str):
    """The station itself: a pip, and a man who is only reading."""
    x = on_air(text, 1.35, 78.0, MAN, 0, before=0.24, tail=0.1, lang=lang)
    t = np.arange(int(0.13 * SR)) / SR
    lay(x, np.sin(2 * np.pi * 1000 * t) * np.minimum(1, np.minimum(t, t[-1] - t) / 0.004), 0.02, 0.22)
    return x


def closing(text: str, lang: str):
    """The same man, as the night begins: the building's own chime, still in
    tune, and the notice of every night. Nobody has touched a tape yet."""
    x = silence(8.6)
    lay(x, echo(bp(saturate(norm(chime(0.0)), 1.6), 300, 3800, 2), HALLS), 0.0, 0.45)
    lay(x, on_air(text, 5.0, 78.0, MAN, 0, before=0.24, lang=lang), 2.0, 1.0)
    return ending(x, 0.4)


for _tail, _lang, _simon, _close in (
        ("", "es", "Canal Nueve dice.", "Atención. Canal Nueve va a cerrar. Deben retirarse."),
        ("_en", "en", "Channel Nine says.", "Attention. Channel Nine is closing. You must leave.")):
    BUILDERS["pr_simon" + _tail] = ((lambda text=_simon, lang=_lang: station_says(text, lang)), False)
    BUILDERS["pr_close" + _tail] = ((lambda text=_close, lang=_lang: closing(text, lang)), False)


@sound("pr_giggle")
def pr_giggle():
    """She has hidden, and cannot help it: no words, no throat either."""
    girl = cut(rec("oga/laugh-2", 0.7), 2.6, 0.3)
    x = mouth(girl, 175.0, 5, 0.4) * 0.8 + bp(girl, 300, 3000, 1) * 0.3
    x = crush(saturate(norm(x), 2.0), 6, 0.4)
    x = np.concatenate([silence(0.6), x, silence(0.6)])
    x = x + norm(reverb(x[::-1], 1.5, 0.85, 2400)[::-1]) * 0.5
    x = tape_stop(tape(bp(x, 260, 3300, 2), wow=0.035, drags=[(2.0, 0.25, 0.3)]), 0.9)
    return ending(echo(np.concatenate([x, silence(0.7)]), CLOSE), 0.4)


@sound("pr_good")
def pr_good():
    """Right: the show's bell, once, on a tape that has run down."""
    x = silence(1.6)
    lay(x, bar(1318.5 * 0.8, 1.3, 0.5), 0.05, 0.9)
    lay(x, bar(1046.5 * 0.8, 1.3, 0.5), 0.05, 0.4)
    return echo(lp(tape(bp(crush(saturate(x, 1.6), 7, 0.3), 300, 4000, 2), wow=0.03, drags=[(0.7, 0.2, 0.3)]), 3800), HALLS)


@sound("pr_fail")
def pr_fail():
    """Wrong: the buzzer, held too long, and it sinks."""
    d = 1.5
    t = np.arange(int(d * SR)) / SR
    hz = 98 * np.interp(t, [0, 0.8, d], [1, 1, 0.62])
    ph = np.cumsum(hz) / SR
    x = np.sign(np.sin(2 * np.pi * ph)) * 0.6 + np.sign(np.sin(2 * np.pi * ph * 1.414)) * 0.4
    x += fill(rec("kit/digital/digital-interference", 0.8), d)[:len(x)] * 0.4
    x = bp(crush(saturate(x, 2.5), 5, 0.5), 180, 3000, 2) * np.minimum(1, np.minimum(t / 0.005, (d - t) / 0.12))
    return ending(echo(np.concatenate([x, silence(0.6)]), HALLS), 0.4)


@sound("pr_ready")
def pr_ready():
    """She has counted. Her microphone opens: breath, then the howl climbs."""
    x = silence(2.2)
    lay(x, rec("kit/mechanical/mechanical-switch-heavy"), 0.0, 0.6)
    air = bp(rec("oga/horse-1", 0.6), 300, 3000, 1)
    lay(x, cut(air[::-1], 1.0, 0.05), 0.15, 0.5)
    src = fill(rec("oga/steam_whistle-2", 1.0, 0.4, 1.7), 6.0, 0.1)
    m = int(1.25 * SR)
    u = np.linspace(0, 1, m)
    lay(x, np.interp(np.cumsum(0.7 + 1.1 * u ** 1.5), np.arange(len(src)), src) * u ** 1.5 * np.clip((1 - u) / 0.04, 0, 1), 0.7, 0.8)
    x = bp(crush(saturate(norm(x), 2.4), 6, 0.4), 260, 3600, 2)
    return ending(echo(np.concatenate([x, silence(0.6)]), HALLS), 0.4)


@sound("pr_ad")
def pr_ad():
    """The break: canned applause cut dead, and the line-up tone over
    nobody."""
    x = silence(5.0)
    lay(x, pr_applause(), 0.0, 1.0)
    t = np.arange(int(2.4 * SR)) / SR
    tone = np.sin(2 * np.pi * 1000 * t) * np.minimum(1, np.minimum(t / 0.01, (2.4 - t) / 0.5))
    lay(x, tape(tone, wow=0.01, drags=[(2.0, 0.2, 0.3)]), 2.35, 0.13)
    return ending(x, 0.4)


@sound("pr_applause")
def pr_applause():
    """Canned applause, too long, cut dead."""
    x = cut(rec("oga/applause-1", 0.93, 1.0, 5.0), 2.15, 0.004) * np.clip(np.arange(int(2.15 * SR)) / (0.3 * SR), 0, 1)
    x = lp(tape(saturate(norm(x), 2.0), wow=0.025), 4400)
    x = np.concatenate([x, silence(0.55)])
    lay(x, rec("kit/mechanical/mechanical-switch-heavy"), 2.15, 0.35)
    return room(x, 0.6, 0.12, 3000, 0.0)


@sound("pr_skip")
def pr_skip():
    """She jumps frames: the heads lose the tape and find it."""
    x = silence(0.62)
    lay(x, cut(rec("sp/vinyl_scratch", 1.5), 0.2), 0.0, 0.8)
    lay(x, shape(snow(int(0.4 * SR)), ((0, 1), (0.08, 0.7), (0.4, 0))), 0.0, 0.6)
    lay(x, rec("kit/impacts/impact-deep-hard"), 0.0, 0.5)
    lay(x, rec("kit/mechanical/mechanical-switch-heavy"), 0.16, 0.5)
    return saturate(norm(x), 1.8)


@sound("pr_pause")
def pr_pause():
    """The flash freezes her: a VCR on pause, the clunk of it, the heads
    whining over one still frame."""
    x = silence(2.6)
    lay(x, rec("kit/mechanical/mechanical-latch-heavy", 0.8), 0.0, 1.0)
    lay(x, cut(rec("oga/reload-4", 0.8), 0.3), 0.0, 0.6)
    still = fill(rec("sp/ambi_glass_rub", 3.2, 0.7, 1.6), 2.3, 0.08) * 0.22
    still += fill(rec("bed/Bed/Bed-Room-Tone-Electrical-Buzz", 1.2, 3, 4), 2.3) * 0.4 + snow(int(2.3 * SR)) * 0.16
    still = norm(still) * (0.8 + 0.2 * np.sign(np.sin(2 * np.pi * 12.5 * np.arange(len(still)) / SR)))
    lay(x, still * np.clip((2.3 - np.arange(len(still)) / SR) / 0.35, 0, 1), 0.1, 0.4)
    return echo(saturate(x, 1.6), ((0.05, 0.2),))


@sound("pr_chase", loop=True)
def pr_chase():
    """Around her while she runs at you: the dead channel's tone (a pure
    one, as channels send it) beating out of tune with itself, snow coming
    in bursts, and a heart under it."""
    d = 4.0
    n = int(d * SR)
    t = np.arange(n) / SR
    sag = 1.0 - 0.03 * (0.5 + 0.5 * np.sin(2 * np.pi * t / d)) ** 3
    a = np.round(np.cumsum(1000 * sag)[-1] / SR) / (np.cumsum(1000 * sag)[-1] / SR)
    ph = 2 * np.pi * np.cumsum(1000 * sag * a) / SR
    gate = np.interp(t % 0.5, [0, 0.004, 0.25, 0.254, 0.5], [0.2, 1, 1, 0.2, 0.2])
    x = (np.sin(ph) + np.sin(ph + 2 * np.pi * 6 * t)) * 0.2 * gate
    x += loop(rec("kit/digital/digital-interference", 0.9), d, 0.1) * 0.22
    for _ in range(9):
        m = int(ea.rng.uniform(0.05, 0.18) * SR)
        lay(x, snow(m + 64)[:m] * np.hanning(m), ea.rng.uniform(0, d - 0.2), ea.rng.uniform(0.25, 0.6))
    for k in range(8):
        lay(x, cut(rec("oga/heartbeat-1", 1.1), 0.15, 0.08), k * 0.5, 1.0)
        lay(x, cut(rec("oga/heartbeat-1", 1.2), 0.13, 0.08), k * 0.5 + 0.17, 0.65)
    return tape(looped(lambda y: saturate(bp(y, 40, 5000, 1), 1.8), x), wow=0.02, loop=True)


@sound("ann_hum", loop=True)
def ann_hum():
    """Around her, always: the open line of her microphone, a howl that never
    quite goes."""
    x = loop(rec("bed/Bed/Bed-Room-Tone-Electrical-Buzz", 0.85, 2, 5), 4.0, 0.5)
    howl = loop(fill(rec("oga/steam_whistle-2", 2.1, 0.8, 1.2), 4.6, 0.15), 4.0, 0.5)
    x = x + howl * 0.05 * (0.6 + 0.4 * np.sin(2 * np.pi * np.arange(len(x)) / len(x)) ** 2)
    ticks = cut(rec("fx/Interior/Spark-Zap-Short"), 0.05)
    for _ in range(6):
        lay(x, ticks, ea.rng.uniform(0, 3.9), ea.rng.uniform(0.05, 0.2))
    return looped(lambda y: bp(y, 70, 4200, 1), x)


@sound("ann_screech")
def ann_screech():
    """She takes somebody: the loudspeaker howls, and somebody inside it."""
    n = int(1.65 * SR)
    src = fill(rec("oga/steam_whistle-2", 1.0, 0.4, 1.7), 8.0, 0.1)
    u = np.linspace(0, 1, n)
    x = norm(np.interp(np.cumsum(1.7 + 2.0 * u ** 0.6), np.arange(len(src)), src)) * 0.55
    lay(x, cut(rec("oga/scream-1", 0.9), 1.6, 0.1), 0.0, 0.7)
    lay(x, fill(rec("kit/digital/digital-interference"), 1.6), 0.0, 0.3)
    x = bp(crush(saturate(norm(x), 4.0), 6, 0.4), 300, 5000, 1)
    x[:300] *= np.linspace(0, 1, 300)
    return echo(np.concatenate([ending(x, 0.05), silence(0.27)]), CLOSE)
