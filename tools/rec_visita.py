"""The Visita, out of real recordings and a natural voice (see
gen_recorded.py). Her words are read by a natural voice, made bigger than a
person's and lower, with other throats opening and shutting along with it (a
dead man's groan, a beast's growl, a child just off the note), and all of it
on a tape played too many times. Screams, cries and breath are recordings of
people and animals slowed until you cannot tell which. What she says is hard
to make out on purpose; nothing is ever cut off, it dies in the room.
"""
import numpy as np

import rec_music
from rec_audio import (LEVELS, SR, bp, cut, echo, ending, fill, hp, hump, join, lay, lp, norm, rec, reverb, rng_of, room, saturate,
    say, shadow, shape, silence, snow, sound, speed, strikes, stutter, takes, tape, target, tape_stop, together, vcr,
    whispered, worn)

HALL = ((0.13, 0.3), (0.27, 0.2), (0.41, 0.13), (0.58, 0.08))
LOW, OLD, GIRL = 4, 9, 1   # the voices that read for her


def breathed_in(x, amount: float = 0.5):
    """Her own echo, coming before her."""
    x = np.concatenate([silence(0.05), x, silence(0.45)])
    y = reverb(x[::-1], 1.3, 0.8, 2500)[::-1]
    return x + norm(y) * amount * np.abs(x).max()


def her(text: str, seconds: float, deep: float = 0.72, child: float = 0.28, beast: float = 0.4, before: float = 0.22, who: int = LOW):
    """A line as she says it."""
    v = say(text, who, seconds, deep)
    n = len(v)
    man = say(text, OLD, seconds, 0.62)
    kid = say(text, GIRL, seconds, 1.12)
    x = v * 0.9
    lay(x, man, 0.02, 0.36)
    lay(x, tape(kid, wow=0.05), 0.035, child)
    x += shadow(v, rec("oga/zombie-2", 0.55)) * beast * 0.6
    x += shadow(v, rec("oga/roar-2", 0.9)) * beast * 0.3
    x = hp(x, 170) + bp(x, 1500, 4200, 1) * 0.6   # (thin and close, no boom; the consonants, to the front)
    x = saturate(norm(x), 1.9)
    return breathed_in(x[:n], before) if before else x


def garbled(x, scrap: float = 0.2, sense: float = 0.3):
    """The tune of what she says without the words: every scrap of it (in
    seconds) is turned round where it stands, and under that only the vowels
    of the real line. From about 0.15 s a scrap, nobody follows speech."""
    n, m = int(scrap * SR), int(0.02 * SR)
    y = np.zeros(len(x) + n + 2 * m)
    ramp = np.linspace(0, 1, m)
    for at in range(0, len(x), n):
        piece = x[at:at + n + m][::-1].copy()
        k = min(m, len(piece) // 2)
        piece[:k] *= ramp[:k]
        piece[len(piece) - k:] *= ramp[:k][::-1]
        y[at:at + len(piece)] += piece
    y = y[:len(x)]
    return norm(norm(y) + norm(lp(x, 520, 4)) * sense)


def on_tape(x, wow=0.03, dull=3600, drops=1, drag=0.6, stop=0.0, hall=HALL, tail=0.8, metal=0.32, metal_hz=41, grit=0.5):
    x = echo(np.concatenate([x, silence(tail)]), hall)   # (the room is on the tape too)
    x = ending(lp(hp(reverb(x, 1.2, 0.13, 3000), 180), 6000), tail * 0.8)
    spoken = len(x) / SR - tail
    runs_on = (stop + tail * 0.6) * 0.45 if stop else 0.0   # (what stopping it eats)
    x = np.concatenate([x, np.zeros(max(0, target() + int(runs_on * SR) - len(x)))])   # the tape is still turning when she is done
    x = worn(x, wow * 1.25, dull * 0.62, drops + 1, [(spoken * drag, 0.32, 0.28)] if drag else (), metal, metal_hz, grit=grit)
    if stop:
        x = tape_stop(x, stop + tail * 0.6)
    return x


# --- what she says --------------------------------------------------------------------

@takes("voice_line", 2)
def voice_line(v):
    """¡Te estoy viendo!, backwards: you know the tune, never the words."""
    x = her("¡Te estoy viendo!", (2.6, 3.0)[v], (0.75, 0.66)[v], (0.25, 0.4)[v], before=0)
    if v == 1:
        x = stutter(x, 0.05, 0.16, 3)
    x = tape_stop(np.concatenate([reverb(np.concatenate([x, silence(0.7)]), 1.5, 0.4, 2600)]), 0.5)[::-1]
    return on_tape(x, (0.03, 0.05)[v], 3400, tail=0.9)


@takes("voice_reverse", 2)
def voice_reverse(v):
    """The television's last cut: the line again, slower, the wrong way round."""
    x = her(("¡Te estoy viendo!", "¿Dónde estás?")[v], (2.9, 3.4)[v], (0.58, 0.52)[v], 0.2, 0.55, before=0)
    x = reverb(np.concatenate([x, silence(0.9)]), 1.8, 0.45, 2200)[::-1]
    return on_tape(x, 0.055, 2500, 2, tail=(0.8, 1.2)[v])


@sound("voice_whisper")
def voice_whisper():
    """Right behind you, several of them, not quite words."""
    x = silence(2.6)
    for k, (text, who) in enumerate((("No te des vuelta, vecinito, estoy acá", 5), ("te estoy viendo, te estoy viendo siempre", GIRL), ("vení conmigo a jugar un ratito", LOW))):
        w = whispered(say(text, who, 2.2 - 0.12 * k, (0.8, 0.95, 0.7)[k]))
        lay(x, w[::-1] if k != 0 else w, 0.13 * k, (1.0, 0.6, 0.7)[k])
    for at, name in ((0.3, "oga/eat-1"), (1.2, "oga/eat-4"), (2.0, "oga/squish-3")):
        lay(x, hump(cut(rec(name, 0.9), 0.09)), at, 0.13)
    x *= 0.55 + 0.45 * np.sin(2 * np.pi * 0.4 * np.arange(len(x)) / SR + 1.0) ** 2
    return worn(room(x, 0.3, 0.1, 5000, 0.0), 0.03, 3600, 1, metal=0.25, hiss=0.035)


@takes("voice_where", 3)
def voice_where(v):
    """¿Dónde estás?, sung out as in hide-and-seek: the tune is there, the
    words are not (the player has to doubt it)."""
    x = her(("¿Dónde estás?", "¿Dónde... estás...?", "¿¡Dónde estás!?")[v], (1.75, 2.6, 1.4)[v], (0.78, 0.62, 0.92)[v], (0.3, 0.25, 0.45)[v], before=0)
    x = breathed_in(garbled(x, (0.19, 0.23, 0.17)[v]), 0.4)
    return on_tape(x, (0.04, 0.055, 0.035)[v], 3400, stop=(0.5, 0.9, 0.4)[v], tail=1.1)


NUMBERS = ("Uno", "Dos", "Tres", "Cuatro", "Cinco", "Seis", "Siete", "Ocho", "Nueve", "Diez")


@takes("voice_count", 2)
def voice_count(v):
    """To ten: each number later and lower, the tape dragging more and more;
    or (the second take) faster and faster, impatient."""
    x = silence((13.9, 8.4)[v])
    at = 0.02
    for k, word in enumerate(NUMBERS):
        if v == 0:
            y = her(word + ".", 0.62 + 0.035 * k, 0.86 - 0.036 * k, 0.3 - 0.02 * k, 0.2 + 0.05 * k, before=0.2)
            step = 1.02 + 0.075 * k
        else:
            y = her(word + "!", 0.72 - 0.02 * k, 0.72 + 0.024 * k, 0.15 + 0.05 * k, 0.35, before=0.15)
            step = 1.02 - 0.05 * k
        y = vcr(y, 0.02 + 0.006 * k, 3700 - 130 * k, 0, noise=0.0)
        lay(x, y, at, 0.8 + 0.02 * k)
        at += step
    return on_tape(x, 0.012, 4200, 2, drag=0, tail=0.6)


@takes("voice_ready", 2)
def voice_ready(v):
    """¡Allá voy!"""
    x = her(("¡Allá voy!", "Allá... voy...")[v], (1.25, 2.3)[v], (0.82, 0.6)[v], (0.35, 0.25)[v])
    return on_tape(x, 0.035, 3600, stop=(0.0, 0.8)[v], drag=0.85, tail=1.1)


@takes("voice_lost", 2)
def voice_lost(v):
    """¿Dónde te has metido?, sing-song, close to cross."""
    x = her(("¿Dónde te has metido?", "¿Dónde... te has... metido?")[v], (1.75, 2.5)[v], (0.8, 0.62)[v], 0.25, (0.3, 0.55)[v])
    return on_tape(x, 0.04, 3500, stop=(0.0, 0.9)[v], drag=0.85, tail=1.1)


@takes("voice_found", 2)
def voice_found(v):
    """¡Te encontré!, delighted."""
    x = her(("¡Te encontré!", "¡Te... encontré!")[v], (1.2, 1.65)[v], (0.98, 0.74)[v], (0.55, 0.45)[v], 0.45)
    if v == 1:
        x = stutter(x, 0.1, 0.12, 2)
    return on_tape(x, 0.022, 4000, drag=0.9, tail=1.0)


# --- without words ------------------------------------------------------------------------

def hummed(notes, seconds):
    """A shut mouth held on one note after another. notes in Hz (0: breath)."""
    raw = say("Mmmmmmm", GIRL)
    raw = raw[int(0.35 * SR):int(1.35 * SR)]
    seg = raw * np.hanning(len(raw))
    S = np.abs(np.fft.rfft(seg, 1 << 17))
    f = np.fft.rfftfreq(1 << 17, 1 / SR)
    near = (f > 150) & (f < 330)
    own = f[near][np.argmax(S[near])]
    parts = []
    for note in notes:
        if note == 0:
            parts.append(silence(seconds * 0.7))
            continue
        y = fill(raw, seconds * 1.4 * max(1.0, note / own) + 0.2, 0.2)
        y = speed(y, note / own)[:int((seconds + 0.08) * SR)]
        parts.append(y * np.minimum(1, np.minimum(np.arange(len(y)), np.arange(len(y))[::-1]) / (0.07 * SR)))
    out = join(*parts, lap=0.07)
    return norm(out)


@takes("voice_hum", 2)
def voice_hum(v):
    """The show's tune with her mouth shut, slow and off the note: she is
    walking about and does not know where you are."""
    notes = ([196, 220, 247, 196, 262, 247, 220, 0, 196, 220, 247, 294, 262, 233, 220],
             [220, 208, 196, 0, 175, 165, 196, 185, 0, 147, 139, 131])[v]
    d = (0.5, 0.47)[v]
    high = hummed([n * 0.72 for n in notes], d)
    low = hummed([n * 0.36 for n in notes], d)
    x = together((high, 0.7), (low, 0.8))
    x += shadow(x, lp(rec("oga/zombie-2", 0.4), 700)) * 0.22
    return on_tape(saturate(norm(x), 1.6), (0.045, 0.065)[v], 2600, 2, drag=0.55, stop=(0.0, 1.0)[v], tail=0.9)


@takes("voice_giggle", 2)
def voice_giggle(v):
    """A child's giggle in a throat far too big."""
    child = rec("oga/laugh-2", (0.74, 0.6)[v])
    voice = say("Ji, ji, ji, ji, ji.", GIRL, (1.7, 2.4)[v], (0.85, 0.66)[v])
    x = together((child, 0.75), (voice, 0.6))
    x = cut(x, (1.95, 2.7)[v], 0.2)
    x += shadow(x, rec("oga/zombie-4", 0.6)) * 0.14
    return on_tape(saturate(norm(x), 1.3), 0.03, 4600, tail=0.8)


@takes("laugh", 2)
def laugh(v):
    """Playing with the bodies."""
    x = together((rec("oga/laugh-1", (0.85, 0.62)[v]), 0.9), (say("¡Ja, ja, ja, ja, ja!", (7, 9)[v], (1.6, 2.1)[v], (0.72, 0.62)[v]), 0.7),
        (rec("oga/laugh-2", (0.8, 0.62)[v]), 0.35))
    x = cut(x, (1.65, 2.3)[v], 0.2)
    x += shadow(x, rec("oga/roar-3", 0.8)) * 0.22
    return on_tape(saturate(norm(x), 1.6), 0.035, 4200, tail=0.6, stop=(0.0, 0.5)[v])


def wail(name: str, k: float, seconds: float):
    """One long cry, sliding down and breaking at the end."""
    y = rec(name, k)
    y = cut(y, seconds, 0.7)
    t = np.linspace(0, 1, len(y))
    pos = np.cumsum(1.06 - 0.22 * t ** 1.5)
    y = np.interp(pos, np.arange(len(y)), y, right=0.0)
    return norm(y * np.minimum(1, t / 0.08) * np.clip((1 - t) / 0.25, 0, 1) ** 0.6)


@takes("voice_cry", 2)
def voice_cry(v):
    """Crying in pain, somewhere in the house: long wails that never hurry,
    a breath drawn between them."""
    x = silence((9.4, 13.4)[v])
    plan = (((0.0, "oga/cat-3", 0.52, 3.6), (4.7, "oga/cat-2", 0.36, 3.7)),
            ((0.0, "oga/cat-2", 0.4, 3.4), (4.5, "oga/cat-3", 0.46, 4.0), (9.3, "oga/cat-2", 0.34, 3.7)))[v]
    for at, name, k, d in plan:
        w = wail(name, k, d)
        lay(x, w, at + 0.5, 0.8)
        lay(x, wail("oga/sheep-2", 0.36, min(d, 2.2)), at + 0.9, 0.22)
        lay(x, shadow(w, lp(rec("oga/zombie-2", 0.5), 900)), at + 0.5, 0.28)
        lay(x, hump(cut(rec("oga/horse-1", 0.8, 0.2, 0.9), 0.55)), at, 0.12)
    return on_tape(saturate(norm(x), 1.4), 0.03, 3200, tail=1.1)


@takes("voice_moan", 2)
def voice_moan(v):
    """Pain, long and low, the voice going to pieces."""
    x = silence((2.9, 3.4)[v])
    lay(x, cut(rec(("oga/cow-1", "oga/zombie-1")[v], (0.52, 0.66)[v]), 2.6, 0.7), 0.0, 0.7)
    lay(x, cut(rec("oga/zombie-2", (0.7, 0.56)[v]), 2.4, 0.6), 0.15, 0.7)
    lay(x, wail("oga/cat-3", 0.42, 2.6), 0.25, 0.4)
    return on_tape(saturate(norm(x), 1.9), 0.045, 2800, stop=0.6, drag=0.7, tail=0.7)


@takes("voice_frustrated", 2)
def voice_frustrated(v):
    """She has lost you: through her teeth; or a long no that cracks."""
    x = silence((1.55, 1.6)[v])
    if v == 0:
        for at, name, k, g in ((0.0, "oga/zombie-3", 0.95, 0.8), (0.42, "oga/dog-3", 0.55, 0.8), (0.72, "oga/zombie-4", 0.85, 1.0)):
            lay(x, rec(name, k), at, g)
        lay(x, hump(cut(rec("oga/horse-1", 0.75), 0.7)), 0.95, 0.35)
    else:
        no = her("¡Nooooo!", 1.25, 0.8, 0.35, 0.6, before=0)
        lay(x, no, 0.0, 0.9)
        lay(x, cut(rec("oga/scream-1", 0.42), 1.2, 0.4), 0.1, 0.35)
    return on_tape(saturate(norm(x), 3.0), 0.03, 3600, tail=0.6)


@takes("voice_agony", 2)
def voice_agony(v):
    """The flash burns her: her own low voice for an instant, and out of it
    a woman's scream, shrill, that breaks, chokes and sinks."""
    x = silence((2.75, 3.1)[v])
    lay(x, her("¡Oh!", 0.4, 0.55, 0.1, 0.7, before=0), 0.0, 0.55)
    at = 0.32
    top = rec("oga/scream-1", (1.02, 0.9)[v])
    mate = rec("oga/scream-1", (1.075, 0.97)[v])
    d = len(top) / SR
    s = together((top, 0.9), (mate, 0.5))
    girl = say("¡Aaaaaaah!", GIRL, d * 0.95, 1.35)
    lay(s, girl, 0.02, 0.45)
    k = np.arange(len(s)) / SR
    s *= 1 - 0.8 * np.exp(-((k - d * 0.5) / 0.03) ** 2)   # it breaks
    lay(x, s, at, 1.0)
    lay(x, wail("oga/cat-1", 0.6, 1.4), at + d * 0.7, 0.45)
    lay(x, shadow(s, rec("oga/cooking-4")), at, 0.12)
    return on_tape(saturate(norm(x), 2.0), 0.025, 6500, drag=0.8, stop=0.4, tail=0.6)


@takes("voice_hunger", 2)
def voice_hunger(v):
    """Found lying in wait: no words, a starved roar, as if she had wanted
    you for hours; the breath ragged after it."""
    x = silence((1.95, 2.25)[v])
    lay(x, cut(rec("oga/horse-1", 1.0)[::-1], 0.24, 0.02), 0.0, 0.35)
    lay(x, rec(("oga/roar-3", "oga/roar-2")[v], (1.35, 1.2)[v]), 0.2, 0.8)
    lay(x, cut(rec("oga/scream-1", (0.5, 0.44)[v]), (1.2, 1.5)[v], 0.4), 0.22, 0.75)
    lay(x, cut(rec("oga/zombie-1", 0.9), 1.4, 0.4), 0.22, 0.7)
    for at in ((1.45, 1.7), (1.72, 1.98))[v]:
        lay(x, hump(cut(rec("oga/horse-1", 1.0, 0.3, 0.5), 0.2)), at, 0.4)
    return on_tape(saturate(norm(x), 3.0), 0.02, 4500, drag=0, tail=0.35)


def torn(v: int, d: float, k: float):
    """Several throats at once, low, strained until they tear."""
    base = cut(rec("oga/scream-1", 0.46 * k), d, 0.16)
    x = together((base, 1.0), (cut(rec("oga/scream-1", 0.435 * k), d, 0.16), 0.7), (cut(rec("oga/scream-1", 0.3 * k), d, 0.2), 0.55),
        (cut(rec("oga/zombie-1", 0.8 * k), d, 0.16), 0.7), (cut(rec("oga/roar-3", 1.0 * k), d, 0.16), 0.75))
    x = saturate(norm(x), 5.0)
    x *= np.minimum(1, np.arange(len(x)) / (0.03 * SR))
    return norm(lp(x, 3200, 2))


@takes("chase_scream", 3)
def chase_scream(v):
    """Running at you: low, torn, in bursts with a gasp between them."""
    x = silence((2.45, 2.55, 1.05)[v])
    at = 0.0
    for k, d in enumerate(((1.15, 0.9), (0.95, 1.2), (0.95,))[v]):
        lay(x, torn(v, d, (1.0, 0.92, 1.1)[v] * (1.0 + 0.08 * k)), at)
        at += d + 0.06
        if at < len(x) / SR - 0.4:
            lay(x, hump(cut(rec("oga/horse-1", 0.95)[::-1], 0.22)), at, 0.4)
        at += 0.24
    x = echo(np.concatenate([x, silence(0.25)]), ((0.08, 0.25), (0.17, 0.14), (0.3, 0.07)))
    return worn(saturate(norm(x), 3.0), 0.02, 4600, 1, metal=0.28, metal_hz=33, bits=5, grit=0.45, hiss=0.03, copies=1)


@sound("wake_cry")
def wake_cry():
    """She is in the house: one scream, low and in agony, as if it said
    ¡LIBERTAD!; a man's groan grinds under it, a woman's cry breaks over it,
    a choked sob, a gasp. Far off, through the walls. Then nothing."""
    x = silence(4.4)
    v = say("¡Libertaaaaad!", 7, 2.3, 0.92)
    k = np.arange(len(v)) / SR
    for at in (1.0, 1.28, 1.6, 1.85):
        v = v * (1 - 0.65 * np.exp(-((k - at) / 0.035) ** 2))   # the breath knocked out of it
    lay(x, v, 0.0, 0.9)
    lay(x, cut(rec("oga/scream-1", 0.44), 2.0, 0.7), 0.45, 0.6)
    lay(x, cut(rec("oga/zombie-2", 0.8), 1.9, 0.6), 0.6, 0.5)
    lay(x, wail("oga/cat-3", 0.85, 1.9), 0.8, 0.4)
    lay(x, shadow(v, rec("oga/roar-2", 1.1)), 0.0, 0.5)
    for at, g in ((2.65, 0.3), (2.9, 0.36)):
        lay(x, cut(rec("oga/dog-3", 0.62), 0.2, 0.1), at, g * 0.5)
        lay(x, cut(rec("oga/cat-1", 0.6, 0.1, 0.3), 0.22, 0.12), at, g)
    lay(x, hump(cut(rec("oga/horse-1", 0.8)[::-1], 0.5)), 3.25, 0.2)
    x = saturate(norm(x), 3.0)
    x = echo(np.concatenate([x, silence(0.7)]), ((0.21, 0.36), (0.43, 0.24), (0.7, 0.14)))
    return worn(reverb(x, 1.7, 0.4, 2600), 0.035, 2500, 2, [(1.9, 0.3, 0.3)], metal_hz=47, hiss=0.025)


# --- her body ---------------------------------------------------------------------------------

def near(x, tail: float = 0.35):
    """In the room with you, on the same worn tape as her voice."""
    x = hp(room(norm(x), 0.7, 0.14, 3200, tail), 110)
    return worn(x, 0.018, 4600, 1, metal=0.2, metal_hz=57, bits=6, grit=0.4, hiss=0.022)


@takes("visita_bones", 3)
def visita_bones(v):
    """A run of joints going one after another."""
    r = rng_of(f"bones{v}")
    snaps = strikes("oga/twig_snap-1", 0.09, 0.62, 0.03) + strikes("oga/twig_snap-2", 0.09, 0.62, 0.05) + strikes("oga/ice-2", 0.1, 0.6, 0.08)
    x = silence(1.5)
    at = 0.0
    for _ in range((7, 4, 10)[v]):
        g = r.uniform(0.4, 1.0)
        lay(x, snaps[r.integers(len(snaps))], at, g)
        lay(x, cut(rec("hit/impactWood_light_001", r.uniform(0.9, 1.4)), 0.07), at, g * 0.45)
        lay(x, hump(cut(rec("oga/squish-4", 0.9), 0.08)), at + 0.02, g * 0.18)
        at += r.uniform(0.035, 0.1) if r.random() < 0.7 else r.uniform(0.18, 0.32)
    return near(x)


@takes("visita_nails", 2)
def visita_nails(v):
    """Long nails drawn along the wall, catching in the plaster."""
    d = (2.4, 1.7)[v]
    x = silence(d)
    for k, (name, s) in enumerate((("rpg/drawKnife2", 0.42), ("oga/sawing-1", 1.25), ("kit/foley/foley-glass-slide", 0.55), ("rpg/drawKnife3", 0.38))):
        y = fill(hp(rec(name, s), 700), d - 0.1 * k, 0.1)
        y = y * (0.55 + 0.45 * np.sign(np.sin(np.cumsum(2 * np.pi * (17 + 5 * k + 9 * np.sin(np.arange(len(y)) / SR * (3 + k))) / SR))))   # catching
        lay(x, lp(y, 7000) * np.clip(np.minimum(np.arange(len(y)), np.arange(len(y))[::-1]) / (0.25 * SR), 0, 1), 0.07 * k, (0.7, 0.8, 0.7, 0.6)[k])
    press = rng_of(f"nails{v}").uniform(0.35, 1.0, 9)
    return near(bp(x * np.interp(np.arange(len(x)) / len(x), np.linspace(0, 1, 9), press), 900, 6500, 1))


@takes("visita_throat", 2)
def visita_throat(v):
    """Air let out through a throat that no longer closes."""
    d = (2.3, 3.0)[v]
    x = silence(d)
    croak = rec("oga/frog-1", (0.34, 0.27)[v])
    lay(x, cut(croak, d, 0.6), 0.0, 0.9)
    lay(x, cut(rec("oga/frog-2", 0.36), d, 0.6), 0.25, 0.5)
    lay(x, cut(rec("oga/zombie-2", 0.42), d, 0.8), 0.0, 0.4)
    lay(x, hump(fill(bp(rec("oga/whoosh-3", 0.6), 500, 3000), d)), 0.0, 0.12)
    return near(hp(x, 260) + bp(x, 900, 3000, 1) * 1.6)


@takes("visita_teeth", 2)
def visita_teeth(v):
    """Chattering, then ground together."""
    r = rng_of(f"teeth{v}")
    x = silence(2.3)
    at = 0.0
    for k in range((17, 11)[v]):
        name = ("vcsl/Woodblock/wood_click_pp_rr1", "vcsl/Woodblock/wood_click_f_rr2", "vcsl/Claves/Claves1_Hit_v2_rr1_Mid")[k % 3]
        lay(x, cut(rec(name, r.uniform(1.2, 1.5)), 0.05), at, r.uniform(0.35, 1.0))
        at += r.uniform(0.055, 0.085) if r.random() < 0.88 else r.uniform(0.18, 0.3)
    lay(x, hump(cut(rec("oga/ice-1", 0.7, 0.3), 0.85), 0.7), at + 0.06, 0.5)
    return near(x)


@takes("visita_murmur", 2)
def visita_murmur(v):
    """Several people talking at once inside her, backwards."""
    x = silence(3.2)
    lines = ("No abras la puerta, por favor, no abras", "Mamá, ¿dónde estás? Tengo frío", "Apagá la tele, apagá la tele", "Todavía estamos acá adentro")
    for k, text in enumerate(lines):
        y = say(text, (7, GIRL, 6, 2)[k], 2.6 - 0.1 * k, (0.82, 0.9, 0.78, 0.86)[k] * (1.0, 0.92)[v])[::-1]
        lay(x, together((whispered(y), 0.8), (y, 0.22)), 0.13 * ((k + v) % 4), (1.0, 0.75, 0.7, 0.6)[k])
    crowd = rec("oga/crowd-1", 0.7, 2 + 4 * v, 3)[::-1]
    lay(x, cut(crowd, 3.1, 0.5), 0.0, 0.22)
    return near(x * np.sin(np.linspace(0, np.pi, len(x))) ** 0.6, 0.6)


def air(d: float, k: float, wet: float):
    """A breath: real air, with something loose in the way."""
    x = hump(fill(rec("oga/whoosh-1", k, 0.05, 1.2), d), 1.2)
    x += hump(fill(rec("oga/horse-1", k * 0.9, 0.2, 0.9), d), 1.2) * wet
    return norm(x)


@takes("visita_sniff", 2)
def visita_sniff(v):
    """She smells for you: short draws, closer together, then lets it out."""
    x = silence(2.6)
    at = 0.0
    n = (4, 3)[v]
    for k in range(n):
        d = 0.17 + 0.02 * k + (0.14 if k == n - 1 else 0)
        lay(x, bp(air(d, 0.62 + 0.05 * k, 0.4), 700, 5000, 1), at, 0.6 + 0.12 * k)
        at += d + (0.12, 0.08, 0.06, 0.05)[k]
    lay(x, lp(air(0.95, 0.4, 0.9), 1600), at + 0.18, 0.7)
    lay(x, cut(rec("oga/frog-1", 0.33), 0.8, 0.4), at + 0.25, 0.14)
    return near(x)


@takes("visita_pant", 2)
def visita_pant(v):
    """Running: ragged breath, in and out."""
    x = silence(1.7)
    for k in range(3):
        at = (0.52, 0.5)[v] * k
        lay(x, bp(air(0.2, 0.7 + 0.04 * v, 0.3), 700, 4500, 1), at, 0.7)
        lay(x, lp(air(0.28, 0.45, 1.0), 2400), at + 0.22, 1.0)
        lay(x, hump(cut(rec("oga/zombie-4", 0.8 + 0.05 * k), 0.28)), at + 0.22, 0.4)
    return near(x)


@sound("visita_burn")
def visita_burn():
    """The flash: tape and skin on a hot plate."""
    x = silence(2.6)
    lay(x, shape(cut(rec("oga/cooking-4", 1.0, 0.8, 3.0), 2.6, 0.8), ((0, 1), (0.6, 0.6), (2.6, 0.15))), 0.0, 0.8)
    lay(x, rec("oga/splash-5"), 0.0, 0.3)
    lay(x, tape_stop(cut(rec("sp/vinyl_backspin", 0.8), 1.2), 0.9), 0.0, 0.3)
    lay(x, cut(rec("oga/zombie-3", 0.7), 0.9, 0.5), 0.05, 0.3)
    return near(x)


@sound("neck_breath", loop=True)
def neck_breath():
    """On the back of your neck, for as long as it stays there: slow, wet,
    too deep, close and dry."""
    n = LEN_NECK
    x = np.zeros(n)
    at = 0.0
    for k in range(2):
        a, b = 1.25 + 0.15 * k, 1.7 - 0.1 * k
        lay(x, bp(air(a, 0.42, 0.25), 500, 4000, 1), at, 0.55)
        at += a + 0.18
        lay(x, lp(air(b, 0.3, 0.8), 1900), at, 0.8)
        lay(x, hump(cut(rec("oga/frog-1", 0.27 + 0.03 * k), b * 0.9, 0.5)), at + 0.1, 0.3)
        lay(x, hump(cut(lp(rec("oga/zombie-2", 0.42), 800), b)), at, 0.28)
        at += b + 0.5 + 0.2 * k
    return worn(x, 0.015, 3800, 1, metal=0.2, metal_hz=33, grit=0.35, hiss=0.02, is_loop=True)


LEN_NECK = LEVELS["neck_breath"]["samples"]


@sound("entity_step")
def entity_step():
    """Something very heavy trying to be quiet on old boards."""
    x = silence(0.7)
    lay(x, rec("hit/impactSoft_heavy_002", 0.55), 0.0, 1.0)
    lay(x, strikes("fx/Footsteps/Footsteps-Floorboards", 0.35, 0.6)[0], 0.0, 0.7)
    lay(x, hump(cut(rec("rpg/creak2", 0.5), 0.45)), 0.08, 0.16)
    return lp(room(saturate(x, 1.5), 0.8, 0.15, 2000, 0.0), 2200)


@sound("body_thud")
def body_thud():
    """A body on the floor: heavy, dull, an arm after it."""
    x = silence(0.6)
    lay(x, rec("hit/impactSoft_heavy_000", 0.6))
    lay(x, cut(rec("fx/Impacts/Thud-Heavy-Dirt", 0.9, 0.42, 0.5), 0.5), 0.0, 0.7)
    lay(x, rec("rpg/dropLeather", 0.8), 0.0, 0.4)
    lay(x, rec("hit/impactSoft_medium_002", 0.7), 0.17, 0.5)
    return saturate(norm(x), 1.6)


# --- filmed, and what comes of it -------------------------------------------------------------------

@sound("filmed_sting")
def filmed_sting():
    """The camcorder catches her: her song slows and dies like a tape
    stopped by hand, over a blow."""
    n = int(1.4 * SR)
    t = np.arange(n) / SR
    song = np.roll(rec_music.song(), -int(4.0 * SR))
    rate = np.clip(1.0 - t / 0.85, 0.0, 1.0) ** 1.6
    x = np.interp(np.cumsum(rate), np.arange(len(song)), song) * np.clip(rate * 3, 0, 1)
    lay(x, rec("kit/cinematic-hits/cinematic-drum-big", 0.8), 0.0, 0.5)
    lay(x, rec("kit/mechanical/mechanical-latch-heavy"), 0.0, 0.35)
    lay(x, rec("kit/mechanical/mechanical-switch-heavy", 0.8), 0.82, 0.25)
    return worn(saturate(norm(x), 1.5), 0.02, 3000, 1, metal=0.15, hiss=0.03)


@sound("break_free")
def break_free():
    """Filmed, and she moves anyway: the tape snaps, a wet grunt."""
    x = silence(0.8)
    lay(x, rec("sp/perc_snap"), 0.0, 0.8)
    lay(x, cut(rec("oga/twig_snap-1", 0.8, 0.1), 0.2), 0.0, 0.5)
    lay(x, cut(rec("sp/vinyl_scratch", 0.8), 0.33), 0.03, 0.45)
    lay(x, rec("oga/zombie-5", 0.75), 0.05, 0.9)
    lay(x, cut(rec("oga/squish-1", 0.7), 0.4), 0.12, 0.2)
    return worn(saturate(norm(x), 2.2), 0.03, 4200, 1, metal=0.3, hiss=0.03)


@sound("rage")
def rage():
    """All the tapes are gone. She screams, climbing, and the song runs
    backwards under it."""
    d = 3.0
    n = int(d * SR)
    x = np.zeros(n)
    k = np.linspace(0, 1, n)
    src = fill(rec("oga/scream-1", 1.0, 0.15, 1.1), 6.0, 0.12)
    for base, g in ((0.42, 1.0), (0.44, 0.7), (0.24, 0.7)):
        x += np.interp(np.cumsum(base * (1 + 0.9 * k ** 1.5)), np.arange(len(src)), src) * g
    lay(x, fill(rec("oga/roar-2", 0.9), 2.8, 0.3), 0.0, 0.9)
    lay(x, fill(rec("oga/zombie-1", 0.8), 2.6, 0.3), 0.1, 0.6)
    song = rec_music.song()[::-1]
    x += np.interp(np.arange(n) * 2.2, np.arange(len(song)), song) * 0.7
    lay(x, rec("kit/cinematic-hits/cinematic-slam-massive"), 0.0, 1.0)
    lay(x, rec("fx/Moments/Boom-Low-Distant"), 0.0, 0.8)
    x = worn(saturate(norm(x), 4.0), 0.03, 4200, 1, metal=0.25, metal_hz=61, bits=5, hiss=0.02, copies=1) * np.clip((d - np.arange(n) / SR) / 0.7, 0, 1)
    return saturate(echo(x, ((0.13, 0.4), (0.29, 0.25), (0.47, 0.15))), 3.4)


@sound("caught")
def caught():
    """She takes you (Tuning.SCREAMER_TIME long; the lunge 0.6 s in): a blow
    into the whole speaker, her scream in the lens, her song racing under
    it, the tape tearing, and stopped dead. The loudest thing in the game."""
    n = int(1.9 * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for at, g in ((0.0, 1.0), (0.6, 1.0)):
        lay(x, rec("kit/cinematic-hits/cinematic-slam-massive"), at, 1.0 * g)
        lay(x, rec("oga/ground_slam-1", 0.7), at, 0.9 * g)
        lay(x, cut(rec("oga/car_crash-1", 0.9), 0.5, 0.3), at, 0.7 * g)
        lay(x, cut(rec("sp/perc_impact1", 0.8), 0.6, 0.3), at, 0.6 * g)
    scream = together((rec("oga/scream-1", 0.98), 1.0), (rec("oga/scream-1", 0.8), 0.8), (rec("oga/scream-1", 0.52), 0.9), (rec("oga/scream-1", 0.47), 0.6),
        (rec("oga/roar-3", 1.2), 0.9))
    lay(x, cut(scream, 0.54, 0.04), 0.03, 0.8)
    lay(x, fill(scream[int(0.2 * SR):int(1.2 * SR)], 1.25), 0.6, 1.25)
    lay(x, her("¡Te estoy viendo!", 1.1, 0.95, 0.7, 0.6, before=0), 0.6, 0.6)
    song = rec_music.song()
    x += np.interp(np.arange(n) * 1.9, np.arange(len(song)), song) * 0.7
    x += snow(n) * (np.sin(2 * np.pi * 18 * t) > 0.2) * 0.3
    x = worn(saturate(norm(x), 5.0), 0.02, 5200, 0, metal=0.28, metal_hz=61, bits=5, hiss=0.03, copies=1)
    x = saturate(tape_stop(x, 0.35), 2.6) * np.interp(t, [0, 0.3, 0.56, 0.6, 1.9], [1, 0.9, 0.35, 1, 1])   # (a breath before the lunge)
    x[:40] *= np.linspace(0, 1, 40)
    return x


# --- what she does to them -----------------------------------------------------------------------------

@sound("death_scream")
def death_scream():
    """Somebody being taken: dry, close, choked off."""
    x = silence(1.9)
    s = together((rec("oga/scream-1", 0.72), 1.0), (rec("oga/scream-1", 0.76), 0.35))
    man = say("¡Aaaaaah! ¡No!", 5, 1.5, 1.05)
    lay(x, cut(s, 1.62, 0.05), 0.0, 1.0)
    lay(x, cut(man, 1.6, 0.05), 0.0, 0.6)
    lay(x, cut(rec("oga/zombie-5", 1.0), 0.2, 0.1), 1.6, 0.35)
    return saturate(norm(x), 2.4)


@sound("death_gore")
def death_gore():
    """Cloth, joints, something wet, and the weight let go."""
    x = silence(2.4)
    lay(x, cut(rec("rpg/clothBelt2", 0.8), 0.6), 0.12, 0.5)
    lay(x, cut(rec("rpg/knifeSlice", 0.75), 0.6), 0.3, 0.4)
    snaps = strikes("oga/twig_snap-1", 0.12, 0.6, 0.03) + strikes("oga/ice-1", 0.2, 0.6, 0.1)
    for k, at in enumerate((0.55, 0.8, 1.05, 1.2, 1.5)):
        lay(x, snaps[k % len(snaps)], at, 1.0)
        lay(x, rec("hit/impactPunch_heavy_00%d" % (k % 5), 0.75), at, 0.6)
    for k, at in enumerate((0.6, 0.88, 1.12, 1.35, 1.6, 1.78)):
        lay(x, rec(f"oga/squish-{k % 5 + 1}", 0.62), at, 0.65)
    lay(x, rec("hit/impactSoft_heavy_003", 0.55), 2.02, 1.0)
    lay(x, rec("rpg/dropLeather", 0.8), 2.02, 0.4)
    return saturate(norm(x), 1.8)
