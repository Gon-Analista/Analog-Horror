"""Sounds of the second night (Canal 9's studios) and of the Locutor, into
game/assets/audio. Same recipes as the Visita's (tools/gen_entity_audio.py):
everything as if played from a worn tape, nothing clean.

The building: the public address (its chime, its flat announcer reading
the rules), the air of the place at night.
The Presentadora: the hostess of Canal 9's children's quiz, who runs her
game through the building's speakers and her hand microphone. Her voice
is the one first made for the Locutor (who stood here before her), pitched
up: the announcer's reading pushed past breaking, a voice an octave down
under it, a metallic ring, crushed, the feedback whining through the
words, the tape skipping. The words are there; you read them in the
subtitle. Around her, always, the hum of her open microphone.

    python tools/gen_station_audio.py      (requires scipy)
"""
import numpy as np

import gen_entity_audio as ea
from gen_audio import SR, fade, normalize, write
from gen_entity_audio import bp, crush, echo, finish, formant_voice, hiss, hp, lp, ring, saturate, stutter, tape, tape_stop, white


def _seed(k: int) -> None:
    ea.rng = np.random.default_rng(5200 + k)


# --- the building ---------------------------------------------------------------------

def pa_chime(broken=False) -> np.ndarray:
    """The building's public address: the three-note chime before an
    announcement, from ceiling speakers down a concrete corridor, then the
    hum of the open line. Broken: the Locutor's, the notes sagging, the
    last one dragged down like a tape stopping, feedback under it."""
    notes = (659.3, 523.3, 392.0)
    parts = []
    for i, f in enumerate(notes):
        n = int((0.55 if i < 2 else 1.1) * SR)
        k = np.arange(n) / SR
        sag = 1.0 - (0.04 * i + 0.06 * k) if broken else 1.0
        ph = 2 * np.pi * np.cumsum(f * sag * np.ones(n)) / SR
        tone = np.sin(ph) + 0.35 * np.sin(4 * ph) * np.exp(-k * 9) + 0.2 * np.sin(2 * ph)
        parts.append(tone * np.exp(-k * 2.2) * np.clip(k / 0.004, 0, 1))
    x = np.concatenate(parts)
    line = np.arange(int(1.6 * SR)) / SR
    hum = (np.sin(2 * np.pi * 50 * line) * 0.3 + np.sin(2 * np.pi * 150 * line) * 0.15) * 0.25 + hiss(len(line), 0.03)
    x = np.concatenate([x * 0.8, hum * np.clip(1 - line / 1.6, 0, 1)])
    if broken:
        t = np.arange(len(x)) / SR
        x = x + np.sin(2 * np.pi * 2870 * t) * 0.08 * np.clip(t / len(x) * SR, 0, 1)  # the feedback creeping in
        x = ring(x, 47, 0.3)
        x = tape_stop(crush(saturate(x, 2.6), 6, 0.5), 0.9)
    x = bp(saturate(x, 1.8), 350, 4000, 2)  # a cheap ceiling speaker
    x = tape(x, wow=0.006 if not broken else 0.03)
    x = echo(x, ((0.09, 0.4), (0.19, 0.25), (0.31, 0.14), (0.47, 0.08)))
    return finish(x, 0.6, 0.4)


# "Atención, personal del canal nueve..." as heard from the corridor: the
# words are there, you cannot quite make them out.
PA_WORDS = [("_", 0.08), ("a", 0.1), ("t", 0.04), ("e", 0.1), ("n", 0.06), ("s", 0.08), ("i", 0.08), ("o", 0.16), ("n", 0.1), ("_", 0.2),
            ("t", 0.04), ("e", 0.1), ("l", 0.05), ("s", 0.08), ("o", 0.1), ("n", 0.06), ("a", 0.12), ("l", 0.08), ("_", 0.1),
            ("t", 0.04), ("e", 0.08), ("l", 0.06), ("t", 0.04), ("a", 0.12), ("n", 0.06), ("a", 0.12), ("l", 0.1), ("_", 0.1),
            ("n", 0.06), ("u", 0.08), ("e", 0.12), ("v", 0.06), ("e", 0.2), ("_", 0.3),
            ("m", 0.05), ("a", 0.1), ("s", 0.08), ("t", 0.04), ("e", 0.12), ("l", 0.05), ("e", 0.1), ("s", 0.1), ("_", 0.12),
            ("a", 0.08), ("l", 0.06), ("m", 0.06), ("u", 0.1), ("e", 0.1), ("l", 0.06), ("e", 0.24), ("_", 0.2)]


def pa_voice() -> np.ndarray:
    """An announcement through the ceiling speakers: a flat man's voice,
    reading, the words smeared by the corridor's echo and a speaker that
    buzzes; you get the tone of it, not the words (the subtitle has them)."""
    _seed(70)
    f0 = [(0, 128), (0.2, 122), (0.45, 126), (0.5, 118), (0.75, 124), (1.0, 104)]
    v = formant_voice(PA_WORDS, f0, 1.0, 1.0, stretch=1.0)
    v = bp(normalize(v, 1), 380, 3200, 3)
    v = crush(saturate(v, 2.0), 6, 0.6)
    v = tape(v, wow=0.01)
    hum = np.arange(len(v)) / SR
    v = v + (np.sin(2 * np.pi * 50 * hum) * 0.04 + hiss(len(v), 0.02))
    v = echo(v, ((0.09, 0.45), (0.19, 0.3), (0.31, 0.18), (0.47, 0.1)))
    return finish(fade(v, 20), 0.6, 0.4)


def station_ambience() -> np.ndarray:
    """The building at night (a loop): the hum of the fluorescent ballasts,
    the air handling breathing through the ducts, a relay clicking in a
    rack far off. Seamless."""
    L = 12.0
    n = int(L * SR)
    t = np.arange(n) / SR
    hum = sum(np.sin(2 * np.pi * f * t + ea.rng.random() * 6) * a for f, a in ((100.0, 0.5), (200.0, 0.25), (300.0, 0.12), (50.0, 0.2)))
    hum *= 0.6 + 0.4 * np.sin(2 * np.pi * (1 / L) * t) ** 2
    air = lp(white(n), 500, 2) * (0.8 + 0.2 * np.sin(2 * np.pi * (3 / L) * t)) * 1.4
    x = hum * 0.4 + air
    for _ in range(4):
        at = int(ea.rng.uniform(0.5, L - 0.5) * SR)
        m = int(0.05 * SR)
        x[at:at + m] += bp(white(m), 1500, 4000) * np.exp(-np.arange(m) / (0.006 * SR)) * 0.5
    x = tape(x, wow=0.004, loop=True)
    x = lp(np.tile(x, 3), 3500)[n:2 * n] + hiss(n, 0.004)
    return normalize(x, 0.45)


# --- the Locutor ------------------------------------------------------------------------

def say(text: str) -> list:
    """A rough phoneme run for a Spanish line (formant_voice's alphabet): the
    vowels held, the consonants short, a pause at each space and a longer
    one at the punctuation."""
    seg = [("_", 0.06)]
    for ch in text.lower():
        if ch in "aeiouáéíóú":
            seg.append(("aeiouaeiou"["aeiouáéíóú".index(ch)], 0.11))
        elif ch in "lnmv":
            seg.append((ch, 0.05))
        elif ch == "r":
            seg.append(("l", 0.03))
        elif ch in "sczxf":
            seg.append(("s", 0.07))
        elif ch in "tdpkgbqj":
            seg.append(("t", 0.04))
        elif ch == " ":
            seg.append(("_", 0.07))
        elif ch in ",.?¿!¡:":
            seg.append(("_", 0.22))
    seg.append(("_", 0.15))
    return seg


def announcer(text: str, f0=105.0, fall=0.82, ask=False, skips=2, pa=False, fscale=0.96) -> np.ndarray:
    """The announcer's flat reading voice, broken: the man an octave down
    under it, a metallic ring, crushed, squeezed through a horn (a narrow
    band, saturated), the horn's feedback whining up through the words, the
    tape skipping and sagging, a tape stop at the end. A question rises at
    its end (and sinks again, wrong). pa: down the corridors (more echo)."""
    seg = say(text)
    end = f0 * (1.25 if ask else fall)
    curve = [(0, f0 * 1.04), (0.3, f0), (0.55, f0 * 1.03), (0.8, f0 * 0.97), (0.93, end), (1.0, end * (0.7 if ask else 0.9))]
    host = formant_voice(seg, curve, 1.0, fscale, stretch=1.15)
    low = formant_voice(seg, curve, 0.5, fscale * 0.83, stretch=1.15)
    v = normalize(host, 1) * 0.72 + normalize(low, 1) * 0.42
    v = ring(v, 63, 0.35)
    v = crush(saturate(v, 3.0), 5, 0.55)
    v = bp(v, 450, 2900, 3)  # the horn
    v = saturate(v * 1.6, 2.2)
    n = len(v)
    t = np.arange(n) / SR
    # Feedback: a whine that swells through the words and falls back.
    whine = np.sin(2 * np.pi * (2870 + 40 * np.sin(2 * np.pi * 0.7 * t)) * t)
    swell = np.clip(np.sin(np.pi * t / max(t[-1], 0.1)) ** 3, 0, 1)
    v = v + whine * swell * 0.09
    for _ in range(skips):
        v = stutter(v, ea.rng.uniform(0.15, 0.8) * len(v) / SR, ea.rng.uniform(0.06, 0.14), int(ea.rng.integers(2, 4)))
    v = tape(v, wow=0.03, drags=[(len(v) / SR * ea.rng.uniform(0.3, 0.7), 0.25, 0.3)])
    v = v + np.sin(2 * np.pi * 50 * np.arange(len(v)) / SR) * 0.05 + hiss(len(v), 0.03)
    v = tape_stop(v, 0.5)
    room = ((0.09, 0.45), (0.19, 0.3), (0.31, 0.18), (0.47, 0.1)) if pa else ((0.05, 0.3), (0.12, 0.18), (0.2, 0.08))
    return finish(v, 0.8, 0.5, room)


# The Presentadora's lines, in the same broken voice pitched up, the
# hostess's bright reading (the game shows each as a subtitle;
# key -> text, f0, rising).
LINES = {
    "pr_hello": ("buenas noches, ninos! bienvenidos al concurso de canal nueve!", 210, False),
    "pr_simon": ("canal nueve dice:", 220, False),
    "pr_freeze": ("todos quietos!", 215, False),
    "pr_crouch": ("agachate!", 225, False),
    "pr_stand": ("de pie!", 220, False),
    "pr_light_on": ("enciende la linterna!", 212, False),
    "pr_light_off": ("apaga la linterna!", 212, False),
    "pr_look": ("mirame!", 230, False),
    "pr_raise": ("levanta la camara!", 214, False),
    "pr_hide_out": ("sal de tu escondite!", 205, False),
    "pr_good": ("muy bien! diez puntos!", 235, False),
    "pr_fail": ("ha perdido! vamos a por el!", 225, False),
    "pr_find": ("escondite! contad hasta diez y buscadme!", 218, False),
    "pr_giggle": ("ji ji ji.", 260, True),
    "pr_found": ("me has encontrado!", 228, True),
    "pr_quiet": ("silencio en el plato!", 205, False),
    "pr_seek": ("escondeos! cuento hasta quince!", 215, False),
    "pr_ready": ("lista o no, alla voy!", 222, True),
    "pr_seek_found": ("te encontre!", 240, True),
    "pr_ad": ("pausa publicitaria. volvemos enseguida.", 200, False),
    "pr_dark": ("se ha ido la luz! que emocion!", 230, False),
    "pr_end": ("fin del programa. no se vayan.", 195, False),
}


def applause() -> np.ndarray:
    """Canned applause off a worn tape, too long, cut off dead."""
    n = int(2.4 * SR)
    x = np.zeros(n)
    for _ in range(260):
        at = int(ea.rng.uniform(0, 2.2) * SR)
        m = int(0.03 * SR)
        x[at:at + m] += bp(white(m), 900, 4000) * np.exp(-np.arange(m) / (0.004 * SR)) * ea.rng.uniform(0.3, 1.0)
    t = np.arange(n) / SR
    x *= np.clip(t / 0.3, 0, 1)
    x = tape(saturate(x * 2.0, 1.6), wow=0.02)
    x[int(2.15 * SR):] = 0.0  # cut off
    return finish(lp(x, 4000), 0.6, 0.3)


def ann_hum() -> np.ndarray:
    """Around him, always (a loop): the hum of an open line through a horn,
    the feedback whine never quite gone, crackle in the cable. Seamless."""
    L = 4.0
    n = int(L * SR)
    t = np.arange(n) / SR
    hum = np.sin(2 * np.pi * 50 * t) * 0.5 + np.sin(2 * np.pi * 100 * t) * 0.35 + np.sin(2 * np.pi * 150 * t) * 0.2
    whine = np.sin(2 * np.pi * 2875 * t) * (0.05 + 0.04 * np.sin(2 * np.pi * (1 / L) * t) ** 2)
    x = saturate(hum * 0.6, 1.6) + whine
    for _ in range(14):
        at = int(ea.rng.uniform(0, L - 0.02) * SR)
        m = int(ea.rng.uniform(0.004, 0.02) * SR)
        x[at:at + m] += white(m) * ea.rng.uniform(0.2, 0.6)
    x = bp(np.tile(x, 3), 70, 4000, 2)[n:2 * n]
    return normalize(x, 0.5)


def ann_step() -> np.ndarray:
    """A dress shoe on lino and concrete: the heel's click, the sole after
    it, unhurried and heavy."""
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    heel = bp(white(n), 1800, 6000) * np.exp(-t / 0.006) * 1.2
    thud = lp(white(n), 260, 2) * np.exp(-t / 0.05) * 3.0 + np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.04) * 0.6
    sole = np.zeros(n)
    k = int(0.07 * SR)
    sole[k:] = bp(white(n - k), 400, 2400) * np.exp(-np.arange(n - k) / SR / 0.03) * 0.5
    x = heel + thud + sole
    return finish(echo(x, ((0.07, 0.25), (0.15, 0.12))), 0.7, 0.2)


def ann_screech() -> np.ndarray:
    """Taking someone: the horn howls, feedback climbing, and under it the
    voice's last word torn apart."""
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    f = 1800 + 2200 * (t / t[-1]) ** 0.6
    howl = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.5 * np.sin(4 * np.pi * np.cumsum(f) / SR)
    howl = saturate(howl * 2.0, 2.5) * np.clip(t / 0.05, 0, 1)
    word = announcer("aire!", 90, 0.6, skips=3)
    m = min(len(word), n)
    x = howl * 0.6
    x[:m] += word[:m] * 0.8
    x = crush(x, 5, 0.6)
    return finish(bp(x, 300, 5000, 2), 0.9, 0.3)


def ann_wake() -> np.ndarray:
    """Waking at the desk: the horn's power coming on, a pop, the hum
    swelling up, a short whine."""
    n = int(2.4 * SR)
    t = np.arange(n) / SR
    pop = lp(white(n), 400, 2) * np.exp(-t / 0.03) * 3.0
    hum = (np.sin(2 * np.pi * 50 * t) + 0.5 * np.sin(2 * np.pi * 100 * t)) * np.clip(t / 1.2, 0, 1) * 0.5
    whine = np.sin(2 * np.pi * 2870 * t) * np.clip((t - 1.1) / 0.5, 0, 1) * np.exp(-np.clip(t - 1.8, 0, None) * 5) * 0.25
    x = saturate(pop + hum + whine, 1.8)
    return finish(bp(x, 50, 4500, 2), 0.8, 0.4)


def main() -> None:
    _seed(7)
    write("pa_chime", pa_chime())
    _seed(9)
    write("ann_chime", pa_chime(broken=True))
    _seed(8)
    write("station_ambience", station_ambience())
    write("pa_voice", pa_voice())
    for i, (name, (text, f0, ask)) in enumerate(LINES.items()):
        _seed(100 + i)
        write(name, announcer(text, f0, ask=ask, pa=True, fscale=1.17))
    _seed(30)
    write("pr_applause", applause())
    _seed(20)
    write("ann_hum", ann_hum())
    _seed(21)
    write("ann_step", ann_step())
    _seed(23)
    write("ann_screech", ann_screech())
    _seed(24)
    write("ann_wake", ann_wake())


if __name__ == "__main__":
    main()
