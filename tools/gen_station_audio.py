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

    python tools/gen_station_audio.py      (requires scipy and espeak-ng)
"""
import shutil
import subprocess
import tempfile
import wave

import numpy as np
from scipy.signal import resample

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


# --- the Presentadora (2026-12-02: rehecha en clave de emisión rota) -------------------
#
# Her voice is now a broadcast dying on the air: a synthetic hostess's
# reading (espeak-ng, the flat machine voice of an emergency alert, which
# is what the genre sounds like), slowed a little so it drags, doubled by
# a man's voice far below it and a whisper just behind it; through a TV
# set's speaker, crushed, the tape warbling and skipping, the signal
# dropping out into static mid-word, and the 1 kHz line-up tone bleeding
# under the last syllable. The words are there; you read them in the
# subtitle too.

def tts(text: str, voice: str, speed=120, pitch=50) -> np.ndarray:
    """espeak-ng, as a float array at SR (a tool dependency only: the game
    ships the .wav files)."""
    if not shutil.which("espeak-ng"):
        raise SystemExit("gen_station_audio: install espeak-ng (apt install espeak-ng) for the Presentadora's voice")
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        subprocess.run(["espeak-ng", "-v", voice, "-s", str(speed), "-p", str(pitch), "-w", f.name, text], check=True)
        with wave.open(f.name) as w:
            rate = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768.0
    if rate != SR:
        x = resample(x, int(len(x) * SR / rate))
    return x


def _fit(x: np.ndarray, n: int) -> np.ndarray:
    """Stretch (and so pitch) `x` to `n` samples."""
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


def signal_drops(x: np.ndarray, count: int) -> np.ndarray:
    """The signal drops out mid-word: a hole filled with a burst of static
    and the carrier's buzz, then the voice again."""
    y = np.copy(x)
    for _ in range(count):
        at = int(ea.rng.uniform(0.15, 0.85) * len(y))
        m = int(ea.rng.uniform(0.05, 0.14) * SR)
        if at + m >= len(y):
            continue
        t = np.arange(m) / SR
        burst = bp(white(m), 1200, 6000) * 0.7 + np.sign(np.sin(2 * np.pi * 59.94 * t)) * 0.18
        y[at:at + m] = burst * np.hanning(m) ** 0.3
    return y


def broadcast_voice(text: str, slow=1.12, low=0.5, whisper=0.35, drops=2, skips=1, stop=False, tone=True,
                    rev=False, pa=True, pitch=58) -> np.ndarray:
    """The Presentadora's voice: see above. `slow` drags it (and lowers it);
    `low` and `whisper` are how loud the voices under it are."""
    host = tts(text, "es-419+f4", 118, pitch)
    n = int(len(host) * slow)
    v = _fit(host, n) * 0.85
    man = tts(text, "es-419+m7", 118, 0)
    v = v + _fit(man, int(n * 1.0)) * low * 0.9  # (a man an octave down, in step with her)
    if whisper > 0:
        wh = tts(text, "es-419+whisper", 118, 30)
        wh = _fit(wh, n)
        k = int(0.07 * SR)
        v[k:] += wh[:-k] * whisper * 1.6
    v = normalize(v, 1)
    v = ring(v, 37, 0.22)
    v = saturate(v * 1.4, 2.4)
    v = crush(v, 6, 0.45)
    v = bp(v, 300, 3300, 3)  # a TV set's speaker
    for _ in range(skips):
        v = stutter(v, ea.rng.uniform(0.2, 0.7) * len(v) / SR, ea.rng.uniform(0.05, 0.11), int(ea.rng.integers(2, 4)))
    v = signal_drops(v, drops)
    v = tape(v, wow=0.035, flutter=0.006, drags=[(len(v) / SR * ea.rng.uniform(0.4, 0.8), 0.18, 0.25)])
    t = np.arange(len(v)) / SR
    v = v + np.sin(2 * np.pi * 59.94 * t) * 0.04 + hiss(len(v), 0.035)  # mains hum, the tape's hiss
    if tone:
        # The line-up tone, 1 kHz, bleeding in under the end of the line.
        swell = np.clip((t - t[-1] * 0.6) / (t[-1] * 0.4 + 1e-3), 0, 1) ** 2
        v = v + np.sin(2 * np.pi * 1000 * t) * swell * 0.12
    if stop:
        v = tape_stop(v, 0.6)
    if rev:
        v = ea.rev_reverb(v)
    room = ((0.09, 0.4), (0.19, 0.26), (0.31, 0.15), (0.47, 0.08)) if pa else ((0.05, 0.28), (0.12, 0.15), (0.2, 0.07))
    return finish(v, 0.85, 0.45, room)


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


def pr_chase() -> np.ndarray:
    """Around her while she runs at you (a loop, seamless): the line-up
    tone gone wrong, beating against itself and sagging, the 59.94 Hz
    buzz of a picture with no sync, bursts of snow, and under it a pulse
    like a heart through a speaker cone. Loud enough to know she is near,
    from where."""
    L = 4.0
    n = int(L * SR)
    t = np.arange(n) / SR
    sag = 1.0 - 0.03 * (0.5 + 0.5 * np.sin(2 * np.pi * (1 / L) * t)) ** 3
    ph = 2 * np.pi * np.cumsum(1000 * sag) / SR
    ph2 = 2 * np.pi * np.cumsum(1006 * sag) / SR
    tone = (np.sin(ph) + np.sin(ph2)) * 0.25
    tone *= 0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 2.0 * t))  # stuttering on and off
    buzz = np.sign(np.sin(2 * np.pi * 59.94 * t)) * 0.12
    snow = np.zeros(n)
    for _ in range(10):
        at = int(ea.rng.uniform(0, L - 0.2) * SR)
        m = int(ea.rng.uniform(0.04, 0.18) * SR)
        snow[at:at + m] += bp(white(m), 1500, 7000) * np.hanning(m) * ea.rng.uniform(0.3, 0.8)
    beat = np.zeros(n)
    for k in range(int(L * 2)):
        for d in (0.0, 0.16):
            at = int((k * 0.5 + d) * SR)
            m = int(0.12 * SR)
            if at + m <= n:
                tt = np.arange(m) / SR
                beat[at:at + m] += np.sin(2 * np.pi * 48 * tt) * np.exp(-tt / 0.04) * (1.0 if d == 0 else 0.7)
    x = saturate(tone + buzz + snow + beat * 0.9, 1.8)
    x = bp(np.tile(x, 3), 40, 5000, 2)[n:2 * n]
    x = tape(x, wow=0.02, loop=True)
    return normalize(x, 0.6)


def pr_skip() -> np.ndarray:
    """She skips frames: the tape's chirp as the heads lose track, a stab of
    snow, the picture back."""
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    chirp = np.sin(2 * np.pi * np.cumsum(3800 - 3000 * t / t[-1]) / SR) * np.exp(-t / 0.08) * 0.5
    snow = bp(white(n), 1000, 7000) * np.exp(-t / 0.12) * 0.9
    thump = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.05) * 0.8
    x = saturate(chirp + snow + thump, 2.0)
    return finish(x, 0.8, 0.15, ((0.04, 0.2),))


def pr_pause() -> np.ndarray:
    """The flash freezes her: a VCR's pause, the clunk of the mechanism,
    the heads whining on the still frame, the picture's buzz."""
    n = int(2.4 * SR)
    t = np.arange(n) / SR
    clunk = lp(white(n), 500, 2) * np.exp(-t / 0.03) * 3.0 + np.sin(2 * np.pi * 90 * t) * np.exp(-t / 0.05)
    whine = np.sin(2 * np.pi * (2400 + 30 * np.sin(2 * np.pi * 7 * t)) * t) * 0.12 * np.clip((t - 0.08) / 0.1, 0, 1)
    buzz = np.sign(np.sin(2 * np.pi * 59.94 * t)) * 0.08
    x = (clunk + whine + buzz + hiss(n, 0.05)) * np.clip((2.4 - t) / 0.3, 0, 1)
    return finish(saturate(x, 1.6), 0.7, 0.2, ((0.05, 0.2),))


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
    for i, (name, (text, opts)) in enumerate(LINES.items()):
        _seed(100 + i)
        write(name, broadcast_voice(text, **opts))
    _seed(40)
    write("pr_chase", pr_chase())
    _seed(41)
    write("pr_skip", pr_skip())
    _seed(42)
    write("pr_pause", pr_pause())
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
