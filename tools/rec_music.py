"""The music, played by recorded instruments (VSCO 2 CE: an upright piano,
cellos, violins, a bass drum) instead of a synthesizer, see gen_recorded.py.
The notes are the ones it always had (the tune is in gen_music.py).

  menu_theme  "Fin de emisión": slow piano chords, strings, the show's tune
              far away on a bell; nostalgic and wrong. A loop of 60 s
  show_theme  ¡Te estoy viendo! as it was broadcast. A loop of 16 s
  jingle      the same tune in the empty house: the music box and the piano
              on a dying tape, the last bar twisted (her song)
"""
from functools import lru_cache

import numpy as np

import rec_audio
from gen_music import MELODY, Track, hz
from rec_audio import (SR, bar, bp, crush, cut, hp, loop, looped, lp, norm, rec, reverb, saturate, say, silence, snow, sound, vcr)

# (MIDI note, the sample's name)
PIANO = [(21 + 2 * k, ("vsco1" if k <= 20 else "vsco2") + f"/Keys/Upright Piano/Player_dyn2_rr1_{k:03d}") for k in range(4, 40, 2)]
CELLO = [(24 + 12 * o + {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[n], f"vsco2/Strings/Cello Section/susvib/susvib_{n}{o}_v1_1")
    for n, o in (("C", 1), ("E", 1), ("G", 1), ("B", 1), ("D", 2), ("F", 2), ("A", 2), ("C", 3), ("E", 3), ("G", 3), ("B", 3), ("D", 4))]
VIOLIN = [(24 + 12 * o + {"C": 0, "D": 2, "E": 4, "F#": 6, "G": 7, "A": 9, "B": 11}[n], f"vsco2/Strings/Violin Section/susVib/VlnEns_susVib_{n}{o}_v1")
    for n, o in (("G", 2), ("B", 2), ("D", 3), ("F#", 3), ("A", 3), ("C", 4), ("E", 4), ("G", 4), ("B", 4))]


@lru_cache(maxsize=None)
def _note(kind: str, midi: float, seconds: float) -> np.ndarray:
    table = {"piano": PIANO, "cello": CELLO, "violin": VIOLIN}[kind]
    root, name = min(table, key=lambda s: abs(s[0] - midi))
    return cut(rec(name, 2 ** ((midi - root) / 12)), seconds, min(0.5, seconds * 0.3))


def play(kind: str, midi: float, seconds: float) -> np.ndarray:
    _note(kind, midi, seconds)
    table = {"piano": PIANO, "cello": CELLO, "violin": VIOLIN}[kind]
    rec_audio.USED.setdefault(rec_audio._now, set()).add(min(table, key=lambda s: abs(s[0] - midi))[1])
    return _note(kind, midi, seconds)


def bow(kind: str, midi: float, seconds: float, rise: float = 1.2, fall: float = 1.5) -> np.ndarray:
    """A held string note, in and out slowly."""
    y = play(kind, midi, seconds)
    t = np.arange(len(y)) / SR
    return y * np.clip(t / rise, 0, 1) * np.clip((seconds - t) / fall, 0, 1)


def bell(midi: float, seconds: float = 2.0) -> np.ndarray:
    """A music box: a small steel bar, and the piano's string with it."""
    pin = bar(hz(midi), seconds, 0.35)
    string = hp(play("piano", midi, seconds), min(hz(midi) * 0.7, 3000))
    x = silence(seconds + 0.01)
    x[:len(pin)] += pin[:len(x)] * 0.8
    x[:len(string)] += string[:len(x)] * 0.5
    return norm(x)


def menu_theme_raw():
    beat = 60 / 64
    bar = beat * 4
    chords = [[60, 64, 67, 71], [57, 60, 64, 67], [53, 57, 60, 64], [53, 56, 60, 62],
              [52, 55, 59, 62], [50, 53, 57, 60], [55, 60, 62, 65], [55, 59, 62, 65]]
    roots = [36, 33, 29, 29, 28, 26, 31, 31]
    tr = Track(len(chords) * 2 * bar)
    r = rec_audio.rng_of("menu")
    for b in range(len(chords) * 2):
        ch, t0 = chords[b % len(chords)], b * bar
        tr.add(bow("cello", ch[0] - 12, bar + 1.2), t0, 0.26)
        tr.add(bow("cello", ch[2], bar + 1.2), t0, 0.16)
        tr.add(bow("violin", ch[1] + 12, bar + 1.2, 1.8), t0, 0.07 if b < 8 else 0.12)
        tr.add(play("piano", roots[b % 8] + 12, bar), t0, 0.5)
        for k, at in enumerate((0.0, beat * 1.5, beat * 2.0, beat * 3.5)):
            for i, m in enumerate(ch):
                tr.add(play("piano", m, beat * 2.6), t0 + at + i * 0.014 + r.uniform(0, 0.008), (0.42, 0.22, 0.34, 0.2)[k] * r.uniform(0.85, 1.0))
    for i, m in enumerate(MELODY):   # the show's tune, far away, in the second half
        if m is not None:
            tr.add(lp(bell(m + 12, 2.4), 3000), len(chords) * bar + i * beat * 0.75, 0.3)
    return norm(tr.buf)


@sound("menu_theme", loop=True)
def menu_theme():
    x = looped(lambda y: reverb(y, 1.6, 0.4, 3800), menu_theme_raw())
    return vcr(x, 0.007, 6000, 2, [(len(x) / SR * 0.71, 0.06, 0.6)], 0.006, 1.3, True)


@sound("show_theme", loop=True)
def show_theme():
    beat = 0.5
    bar = beat * 4
    chords = [[60, 64, 67], [57, 60, 64], [53, 57, 60], [55, 59, 62]] * 2
    roots = [48, 45, 41, 43] * 2
    tr = Track(len(chords) * bar)
    kick, snare = cut(rec("sp/drum_bass_soft"), 0.4), cut(rec("sp/drum_snare_soft"), 0.3)
    hat, block = cut(rec("sp/drum_cymbal_closed"), 0.12), cut(rec("vcsl/Woodblock/wood_click_f_rr1"), 0.15)
    for b, ch in enumerate(chords):
        t0, r = b * bar, roots[b]
        for k, m in enumerate((r, r + 7, r + 12, r + 7)):
            tr.add(play("piano", m, beat * 0.9), t0 + k * beat, 0.6)
            tr.add(cut(play("cello", m, 0.35), 0.3, 0.12), t0 + k * beat, 0.25)
        for k in range(4):
            for m in ch:
                tr.add(play("piano", m + 12, beat * 0.42), t0 + (k + 0.5) * beat, 0.26)
            tr.add(kick if k % 2 == 0 else snare, t0 + k * beat, 0.55 if k % 2 == 0 else 0.3)
        for k in range(8):
            tr.add(hat, t0 + k * beat * 0.5, 0.12 if k % 2 else 0.07)
        tr.add(block, t0 + 3.5 * beat, 0.2)
        tr.add(block, t0 + 3.75 * beat, 0.16)
    for rep in range(2):
        for i, m in enumerate(MELODY):
            if m is not None:
                tr.add(bell(m + 12, 1.1), rep * 4 * bar + i * beat * 0.5, 0.65)
    tr.add(say("¡Te estoy viendo!", 2, 1.25, 1.06), 0.1, 0.9)
    x = looped(lambda y: bp(saturate(reverb(y, 0.6, 0.14), 1.5), 150, 6500), norm(tr.buf))
    return x + loop(snow(int(16.6 * SR)), 16.0, 0.4) * 0.004


@lru_cache(maxsize=None)
def _song() -> np.ndarray:
    step, slow = 0.5, 12 * np.log2(0.82)   # the tape runs slow
    notes = MELODY + [66, None, 63, None]
    tr = Track(len(notes) * step)
    for i, m in enumerate(notes):
        if m is None:
            continue
        tr.add(bell(m + 12 + slow, 2.4), i * step, 0.8)
        tr.add(play("piano", m + slow, 1.6), i * step + 0.01, 0.35)
    for b, r in enumerate([48, 45, 41, 43, 48, 45, 41, 42]):
        tr.add(play("piano", r + slow, 1.7), b * len(notes) * step / 8, 0.38)
    x = looped(lambda y: crush(reverb(y, 2.2, 0.5, 2700), 8, 0.2), norm(tr.buf))
    was, rec_audio.ea.rng = rec_audio.ea.rng, rec_audio.rng_of("jingle")   # (the same song whoever asks for it first)
    x = norm(vcr(x, 0.022, 3200, 3, [(10.2, 0.28, 0.45), (3.1, 0.08, 0.2)], 0.012, 1.7, True))
    rec_audio.ea.rng = was
    return x


def song() -> np.ndarray:
    """Her song, for the sounds that carry it."""
    rec_audio.USED.setdefault(rec_audio._now, set()).add("(la canción, ver `jingle`)")
    return _song()


@sound("jingle", loop=True)
def jingle():
    return _song()
