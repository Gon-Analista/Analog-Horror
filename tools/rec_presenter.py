"""The Presentadora of Canal 9, out of a natural voice and real recordings
(see gen_recorded.py): a television hostess whose broadcast is dying on the
air. She drags, a man reads along far below her and a whisper just behind,
all through a set's small loudspeaker; the tape warbles and skips, words
fall into snow, and the line-up tone comes in under the last syllable. The
words are there; the subtitle has them too.
"""
import numpy as np

import gen_entity_audio as ea
from rec_audio import (BUILDERS, LEVELS, SR, bp, crush, cut, echo, ending, fill, lay, loop, looped, lp, norm, rec, reverb, room,
    saturate, say, shape, silence, snow, sound, steady, stutter, tape, tape_stop, whispered)

HOSTESS, MAN = 1, 9
HALLS = ((0.09, 0.36), (0.19, 0.24), (0.31, 0.14), (0.47, 0.08))   # down the corridors
CLOSE = ((0.05, 0.25), (0.12, 0.14), (0.2, 0.06))


def lost_signal(x, count: int):
    """The signal goes for an instant: snow where a piece of a word was."""
    x = x.copy()
    for _ in range(count):
        m = int(ea.rng.uniform(0.05, 0.12) * SR)
        at = int(ea.rng.uniform(0.2, 0.8) * (len(x) - m))
        x[at:at + m] = x[at:at + m] * 0.1 + snow(m + 64)[:m] * np.hanning(m) ** 0.3 * 0.3
    return x


def on_air(text: str, seconds: float, slow=1.12, whisper=0.35, drops=2, skips=1, stop=False, tone=True, rev=False, pa=True):
    """seconds: all of it, the room's tail included."""
    body = seconds - (0.95 if pa else 0.8)
    drag = 1.0 / (1.0 + (slow - 1.0) * 0.75)   # (dragged: lower as well as slower)
    host = steady(say(text, HOSTESS, body, drag))
    n = len(host)
    x = host * 0.9
    lay(x, steady(say(text, MAN, body, drag * 0.86)), 0.0, 0.34)
    lay(x, whispered(host), 0.07, whisper * 0.6)
    x = bp(crush(saturate(norm(x), 2.0), 7, 0.25), 300, 3900, 2)   # a set's loudspeaker
    x = norm(x + bp(x, 1400, 3600, 1) * 0.8)
    for _ in range(skips):
        x = stutter(x, ea.rng.uniform(0.2, 0.7) * n / SR, ea.rng.uniform(0.05, 0.1), int(ea.rng.integers(1, 3)))
    x = lost_signal(x, drops)
    x = tape(x, wow=0.028, flutter=0.005, drags=[(len(x) / SR * ea.rng.uniform(0.45, 0.8), 0.18, 0.22)])
    t = np.arange(len(x)) / SR
    x += snow(len(x) + 64)[:len(x)] * 0.03 + fill(rec("bed/Bed/Bed-Room-Tone-Electrical-Buzz", 1.0, 3, 6), len(x) / SR + 0.01)[:len(x)] * 0.05
    if tone:
        x += np.sin(2 * np.pi * 1000 * t) * np.clip((t / t[-1] - 0.6) / 0.4, 0, 1) ** 2 * 0.1
    if stop:
        x = tape_stop(x, 0.6)
    if rev:
        y = np.concatenate([silence(0.3), x])
        x = y + norm(reverb(y[::-1], 1.3, 0.8, 2600)[::-1]) * 0.35
    x = ending(lp(x, 5200, 3), 0.2)
    x = echo(np.concatenate([x, silence(0.9)]), HALLS if pa else CLOSE)
    return x


# Her lines (the game shows each as a subtitle; StationNight.text_for):
# key -> text, extra options for broadcast_voice.
LINES = {
    "pr_hello": ("¡Buenas noches, niños! Bienvenidos al concurso de Canal Nueve.", {"stop": True}),
    "pr_simon": ("Canal Nueve dice:", {"tone": False, "drops": 0, "skips": 0}),
    "pr_freeze": ("¡Todos quietos!", {"drops": 1}),
    "pr_crouch": ("¡Agáchate!", {"drops": 1}),
    "pr_stand": ("¡De pie!", {"drops": 1}),
    "pr_light_on": ("¡Enciende la linterna!", {}),
    "pr_light_off": ("¡Apaga la linterna!", {}),
    "pr_look": ("¡Mírame!", {"slow": 1.25, "drops": 1}),
    "pr_raise": ("¡Levanta la cámara!", {}),
    "pr_hide_out": ("¡Sal de tu escondite!", {}),
    "pr_good": ("¡Muy bien! Diez puntos.", {}),
    "pr_fail": ("Ha perdido. Vamos a por él.", {"slow": 1.22, "stop": True}),
    "pr_find": ("¡Escondite! Contad hasta diez, y buscadme.", {}),
    "pr_giggle": ("Ji, ji, ji, ji.", {"slow": 1.3, "rev": True, "tone": False, "pa": False}),
    "pr_found": ("Me has encontrado.", {"slow": 1.2, "pa": False}),
    "pr_quiet": ("Silencio en el plató.", {"slow": 1.2, "whisper": 0.6}),
    "pr_tag": ("¡Pilla pilla! Corred, niños. Corred.", {"slow": 1.15}),
    "pr_ready": ("Lista o no. Allá voy.", {"slow": 1.3, "pa": False, "stop": True}),
    "pr_gotcha": ("Te pillé.", {"slow": 1.35, "pa": False, "rev": True}),
    "pr_seen": ("Te veo.", {"slow": 1.4, "pa": False, "rev": True, "drops": 1}),
    "pr_seen2": ("Concursante. No corras.", {"slow": 1.3, "pa": False, "drops": 1}),
    "pr_hiding": ("No se vale esconderse.", {"slow": 1.3, "pa": False, "whisper": 0.7}),
    "pr_where": ("¿Dónde te has metido?", {"slow": 1.25, "pa": False, "whisper": 0.6, "stop": True}),
    "pr_ad": ("Pausa publicitaria. Volvemos enseguida.", {"stop": True}),
    "pr_dark": ("¡Se ha ido la luz! ¡Qué emoción!", {}),
    "pr_end": ("Fin del programa. No se vayan.", {"slow": 1.3, "stop": True}),
}


def _register() -> None:
    for name, (text, how) in LINES.items():
        if name == "pr_giggle":
            continue
        BUILDERS[name] = ((lambda name=name, text=text, how=how: on_air(text, LEVELS[name]["samples"] / SR, **how)), False)


_register()


@sound("pr_giggle")
def pr_giggle():
    """She has hidden, and cannot help it."""
    x = on_air("Ji, ji, ji, ji. Ji, ji, ji, ji, ji.", 5.6, slow=1.3, tone=False, pa=False, rev=True)
    girl = bp(rec("oga/laugh-2", 0.86), 300, 3800, 2)
    lay(x, tape(girl, wow=0.03), 0.45, 0.4)
    return echo(x, CLOSE)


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
    """She takes somebody: the loudspeaker howls, and the last word is torn."""
    n = int(1.65 * SR)
    src = fill(rec("oga/steam_whistle-2", 1.0, 0.4, 1.7), 8.0, 0.1)
    u = np.linspace(0, 1, n)
    x = norm(np.interp(np.cumsum(1.7 + 2.0 * u ** 0.6), np.arange(len(src)), src)) * 0.55
    lay(x, cut(rec("oga/scream-1", 0.9), 1.6, 0.1), 0.0, 0.7)
    lay(x, say("¡En el aire!", HOSTESS, 1.2, 0.85), 0.05, 0.6)
    lay(x, fill(rec("kit/digital/digital-interference"), 1.6), 0.0, 0.3)
    x = bp(crush(saturate(norm(x), 4.0), 6, 0.4), 300, 5000, 1)
    x[:300] *= np.linspace(0, 1, 300)
    return echo(np.concatenate([ending(x, 0.05), silence(0.27)]), CLOSE)
