"""What you do and carry, out of real recordings (see gen_recorded.py):
steps, the loose things on the floor, batteries and tapes, the camcorder and
its flash, the television, the menu's click, playing as the Visita."""
import numpy as np

from rec_audio import (SR, bp, cut, ending, fill, hp, hump, lay, loop, looped, lp, norm, rec, room, saturate, silence, snow, sound,
    strikes, t_of, together)

BOARDS = "fx/Footsteps/Footsteps-Floorboards"
CONCRETE = "fx/Footsteps/Footsteps-Concrete-Corridor"


# --- steps ----------------------------------------------------------------------------

@sound("step")
def step():
    """A shoe on the old boards."""
    return together((strikes(BOARDS, 0.18)[1], 1.0), (rec("hit/footstep_wood_001"), 0.35))


@sound("step_wood2")
def step_wood2():
    """Another board, one that gives."""
    x = silence(0.32)
    lay(x, strikes(BOARDS, 0.3)[3])
    lay(x, hump(cut(rec("rpg/creak3", 0.8), 0.24)), 0.05, 0.16)
    return x


@sound("step_tile")
def step_tile():
    return together((strikes(CONCRETE, 0.2, 1.1, 0.4)[2], 1.0), (rec("hit/footstep_concrete_000"), 0.4))


@sound("step_rug")
def step_rug():
    return lp(together((rec("hit/footstep_carpet_000", 0.85), 1.0), (hump(cut(rec("rpg/cloth3", 1.2), 0.18)), 0.2)), 1800)


# --- loose things ---------------------------------------------------------------------------

@sound("prop_can")
def prop_can():
    """A tin can knocked over, rolling a little."""
    x = silence(0.9)
    lay(x, cut(rec("oga/clang-4"), 0.2), 0.0, 0.5)
    lay(x, rec("hit/impactTin_medium_003", 1.25), 0.0, 0.9)
    for k, at in enumerate((0.13, 0.22, 0.3, 0.38, 0.47, 0.57, 0.7)):
        lay(x, rec(f"hit/impactTin_medium_00{k % 5}", 1.5 + 0.05 * k), at, 0.5 * 0.78 ** k)
        lay(x, cut(rec("rpg/metalPot2", 1.6, 0.25, 0.3), 0.08), at, 0.16 * 0.8 ** k)
    return room(x, 0.6, 0.15)


@sound("prop_glass")
def prop_glass():
    """A bottle or a mug knocked on the floor."""
    x = silence(0.7)
    lay(x, rec("hit/impactGlass_medium_003"))
    lay(x, rec("oga/dishes-2", 0.8), 0.0, 0.35)
    lay(x, rec("hit/impactGlass_light_003", 0.9), 0.12, 0.35)
    return room(x, 0.6, 0.12)


@sound("prop_wood")
def prop_wood():
    """A book, a toy block."""
    x = silence(0.35)
    lay(x, rec("rpg/bookPlace1"), 0.0, 0.8)
    lay(x, rec("hit/impactWood_light_002"), 0.0, 0.8)
    lay(x, rec("hit/impactWood_light_000", 1.1), 0.08, 0.35)
    return x


@sound("prop_ball")
def prop_ball():
    x = silence(1.4)
    at, gap, g = 0.0, 0.42, 1.0
    for k in range(7):
        lay(x, rec(f"hit/impactSoft_medium_00{k % 5}", 1.15), at, g)
        lay(x, rec("oga/pop-5", 0.6), at, g * 0.3)
        at, gap, g = at + gap, gap * 0.7, g * 0.62
    return room(x, 0.8, 0.15)


# --- what you pick up --------------------------------------------------------------------------

@sound("pickup")
def pickup():
    x = silence(0.16)
    lay(x, cut(rec("oga/plastic-2", 1.5, 0.1, 0.2), 0.1), 0.0, 0.6)
    lay(x, rec("kit/mechanical/mechanical-switch-light"), 0.065, 0.9)
    return x


@sound("grab")
def grab():
    """A hand on something: cloth, and it is off the shelf."""
    x = silence(0.22)
    lay(x, cut(rec("rpg/cloth2", 1.3), 0.2), 0.0, 0.5)
    lay(x, cut(rec("rpg/bookPlace2", 1.3), 0.12), 0.1, 0.7)
    return x


@sound("tape_pocket")
def tape_pocket():
    """A cassette's rattle, and into the pocket."""
    x = silence(0.3)
    lay(x, cut(rec("oga/plastic-2", 1.2), 0.2), 0.02, 0.7)
    lay(x, rec("kit/foley/foley-plastic-touch"), 0.04, 0.8)
    lay(x, cut(rec("rpg/cloth4", 1.4), 0.2), 0.1, 0.6)
    return x


@sound("battery_insert")
def battery_insert():
    """The lid, the battery against its spring, the lid again."""
    x = silence(0.62)
    lay(x, cut(rec("oga/reload-4"), 0.25), 0.04, 0.55)
    lay(x, rec("kit/foley/foley-plastic-slide", 1.6), 0.18, 0.3)
    lay(x, cut(rec("rpg/metalLatch", 1.1), 0.2), 0.4, 0.8)
    lay(x, rec("kit/mechanical/mechanical-latch-light"), 0.43, 0.7)
    return x


@sound("click")
def click():
    """The menu's: one key of an old remote control."""
    return cut(rec("kit/mechanical/mechanical-switch-light", 1.2), 0.03, 0.01)


# --- the camcorder ------------------------------------------------------------------------------

@sound("rec_beep")
def rec_beep():
    """REC. (A camcorder's beep is an electronic tone; this one goes through
    its loudspeaker.)"""
    t = t_of(0.09)
    tone = np.sin(2 * np.pi * 2000 * t) * np.clip(np.minimum(t, 0.09 - t) / 0.006, 0, 1)
    return together((bp(saturate(tone, 2.0), 900, 5000, 1), 1.0), (cut(rec("kit/mechanical/mechanical-switch-light"), 0.03, 0.01), 0.3))


@sound("tape_whir", loop=True)
def tape_whir():
    """A cassette turning in its machine."""
    x = loop(rec("sp/loop_3d_printer", 0.6, 0.5, 3.0), 3.0, 0.6)
    y = loop(rec("bed/Bed/Bed-Room-Tone-Electrical-Buzz", 1.3, 7, 5), 3.0, 0.5)
    return looped(lambda z: bp(z, 90, 2400, 1), x * 0.7 + y * 0.5)


@sound("flash_fire")
def flash_fire():
    """The shutter and the tube going off at once."""
    x = silence(0.55)
    lay(x, cut(rec("oga/camera-2", 1.0, 0.05), 0.3), 0.0, 0.7)
    lay(x, rec("fx/Interior/Spark-Zap-Short"), 0.0, 0.9)
    lay(x, cut(rec("fx/Interior/Switch-Breaker-Heavy"), 0.3), 0.0, 0.8)
    lay(x, lp(cut(rec("oga/gunshot-3"), 0.3), 3500), 0.0, 0.35)
    lay(x, cut(rec("oga/electric-1", 1.2, 1.0, 1.0), 0.5, 0.45), 0.03, 0.18)
    return room(saturate(x, 1.8), 0.5, 0.12, 6000, 0.17)


@sound("flash_charge")
def flash_charge():
    """The capacitor filling up again: a glass rubbed until it sings, higher
    and higher."""
    n = int(1.6 * SR)
    glass = fill(rec("sp/ambi_glass_rub", 1.0, 0.7, 1.6), 24.0)
    u = np.linspace(0, 1, n)
    at = np.cumsum(3.0 + 5.2 * u ** 0.8)
    x = np.interp(at, np.arange(len(glass)), lp(glass, 1300, 4))
    x = norm(x) * (0.35 + 0.65 * u) + hp(cut(rec("oga/electric-1", 1.4, 1, 3), 1.6), 3000) * 0.08
    return ending(x, 0.09)


@sound("tinnitus")
def tinnitus():
    """After the flash in your own face: what is left ringing."""
    x = bp(rec("sp/perc_bell", 1.0, 0.25, 1.1), 4500, 9000, 2)
    x = fill(x * np.exp(np.arange(len(x)) / SR * 1.8), 2.2, 0.35)
    return x * np.exp(-np.arange(len(x)) / SR * 1.5)


# --- the television ---------------------------------------------------------------------------------

@sound("static", loop=True)
def static():
    return loop(snow(int(2.6 * SR)), 2.0, 0.4)


@sound("tv_tone", loop=True)
def tv_tone():
    """The line-up tone for a second (a pure tone: it is what a channel
    sends), then the dead channel's hiss; out of a small loudspeaker."""
    n = 4 * SR
    t = np.arange(n) / SR
    on = np.clip(np.minimum(t, 1.0 - t) / 0.01, 0, 1)
    x = np.sin(2 * np.pi * 960 * t) * on * 0.6 + loop(snow(int(4.6 * SR)), 4.0, 0.4) * 0.045
    x += loop(rec("bed/Bed/Bed-Room-Tone-Electrical-Buzz", 1.0, 3, 5), 4.0, 0.4) * 0.03
    return looped(lambda y: bp(saturate(y, 1.6), 200, 5000, 1), x)


@sound("intrusion_buzz", loop=True)
def intrusion_buzz():
    """The hijacked signal: the mains tearing through the picture."""
    x = loop(rec("bed/Bed/Bed-Room-Tone-Electrical-Buzz", 0.8, 2, 4), 3.0, 0.5)
    y = loop(rec("kit/digital/digital-interference", 0.8), 3.0, 0.1) * 0.6 + loop(snow(int(3.6 * SR)), 3.0, 0.4) * 0.15
    return looped(lambda z: saturate(z * 2.0, 3.0), x + y)


@sound("van_horn")
def van_horn():
    """The van outside: come on."""
    x = silence(1.3)
    horn = rec("oga/car_horn-1", 0.93)
    long = fill(horn[int(0.05 * SR):int(0.15 * SR)], 0.36, 0.03)
    for at in (0.0, 0.52):
        lay(x, cut(horn, 0.08, 0.02), at)
        lay(x, cut(long, 0.36, 0.05), at + 0.06)
    return room(x, 1.2, 0.15, 3000, 0.0)


# --- playing as the Visita ------------------------------------------------------------------------------

@sound("pilot_heart")
def pilot_heart():
    """Somebody's heart, through the wall."""
    x = silence(0.7)
    beat = rec("oga/heartbeat-1", 0.95)
    lay(x, cut(beat, 0.18, 0.08), 0.0, 1.0)
    lay(x, cut(rec("oga/heartbeat-1", 1.0, 0.17, 0.2), 0.2, 0.1), 0.2, 0.75)
    return saturate(x, 2.0)


@sound("pilot_sense")
def pilot_sense():
    """She listens: everything drawn towards her, and stops."""
    x = rec("sp/ambi_dark_woosh", 0.9)[::-1]
    y = rec("oga/zombie-2", 0.6)[::-1]
    out = silence(1.6)
    lay(out, x[max(0, len(x) - len(out)):] * np.linspace(0, 1, min(len(x), len(out))) ** 1.5, 0.0)
    lay(out, fill(y, 1.6) * np.linspace(0, 1, len(out)) ** 2.5, 0.0, 0.35)
    return out


@sound("pilot_land")
def pilot_land():
    x = silence(0.4)
    lay(x, rec("hit/impactSoft_heavy_001", 0.7))
    lay(x, cut(rec("fx/Impacts/Thud-Heavy-Dirt", 0.8, 0.45, 0.4), 0.35), 0.0, 0.5)
    return x
