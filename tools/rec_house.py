"""The buildings, out of real recordings (see gen_recorded.py): the air of
the house and of Canal 9, lamps, tubes, the fridge, the tap, the clock, the
timber, the pipes, doors and windows, the public address."""
from rec_audio import (SR, bar, bp, crush, cut, echo, ending, far, fill, hp, hump, lay, lay_round, loop, looped, lp, norm, rec,
    reverb, rng_of, room, saturate, say, shape, silence, sound, strikes, takes, tape, tape_stop, together)

ROOM_TONE = "bed/Bed/Bed-Room-Tone"
BUZZ = "bed/Bed/Bed-Room-Tone-Electrical-Buzz"
VENT = "bed/Mid/Mid-Ventilation-Hum"
TUBE = "bed/Details/Detail-Tube-Buzz"
FLICKER = "fx/Interior/Light-Tube-Flicker-On"
SPARK = "fx/Interior/Spark-Zap-Short"


# --- the air --------------------------------------------------------------------------

@sound("house_ambience", loop=True)
def house_ambience():
    """An empty house at night: its room tone, the wind outside it, and far
    off the timber taking the weight."""
    d = 24.0
    x = loop(rec(ROOM_TONE, at=6, long=26), d, 1.0) * 0.8
    x = x + lp(loop(rec("oga/wind-4", 0.55, 1.0, 14.0), d, 1.5), 900) * 0.55
    for at, name, k, g in ((3.2, "rpg/creak1", 0.45, 0.1), (9.7, "rpg/creak2", 0.4, 0.14), (15.1, "oga/ice-2", 0.4, 0.07), (20.4, "rpg/creak3", 0.35, 0.12)):
        lay_round(x, far(rec(name, k), 0.6, 1400), at, g)
    return x


@sound("station_ambience", loop=True)
def station_ambience():
    """The studios at night: the air handling, ballasts, one relay far off."""
    d = 12.0
    x = loop(rec(VENT, 1.15, 4, 16), d, 1.0) * 0.5 + loop(rec(BUZZ, 1.0, 2, 14), d, 1.0) * 0.45
    x = x + loop(rec(ROOM_TONE, 1.4, 20, 19), d, 1.0) * 0.5
    for at, g in ((2.9, 0.12), (3.05, 0.08), (8.4, 0.1)):
        lay_round(x, far(cut(rec("fx/Interior/Switch-Breaker-Household"), 0.3), 0.6, 2200), at, g)
    return looped(lambda y: lp(y, 3800), x)


@sound("drone", loop=True)
def drone():
    """Near her: the air goes thick. A deep hum and something in it."""
    d = 10.0
    x = loop(rec("bed/Bed/Bed-Drone-Deep-Loop", 0.62), d, 1.5) * 0.9
    x = x + loop(rec("sp/ambi_haunted_hum", 0.6, 1.5, 7.0), d, 1.5) * 0.35
    x = x + loop(rec("oga/zombie-2", 0.25), d, 1.0) * 0.12
    return tape(looped(lambda y: lp(y, 1100, 3), x), wow=0.01, loop=True)


@sound("hum", loop=True)
def hum():
    return loop(rec(BUZZ, 1.0, 6, 5), 4.0, 0.5)


@sound("wind_draft", loop=True)
def wind_draft():
    """The night coming in through an open window."""
    x = rec("fx/Weather/Wind-Gust-Corridor", at=3, long=12)
    x = loop(x, 126788 / SR, 1.2)
    return looped(lambda y: lp(y, 2600, 3), x) + loop(rec("oga/wind-1", 0.9, 1.0, 4.5), 126788 / SR, 1.0) * 0.4


# --- lamps and tubes -------------------------------------------------------------------

@sound("lamp_hum", loop=True)
def lamp_hum():
    """A filament on tired mains."""
    return loop(rec(TUBE, 0.8, 3, 4), 4.0, 0.5) + loop(rec("bed/Details/Detail-Neon-Hum", 1.0, 4, 6), 4.0, 0.5) * 0.5


@sound("tube_hum", loop=True)
def tube_hum():
    return loop(rec(TUBE, 1.0, 9, 6), 4.0, 0.5) + looped(lambda y: hp(y, 700), loop(rec(BUZZ, 1.0, 11, 6), 4.0, 0.5)) * 0.5


@takes("lamp_tick", 3)
def lamp_tick(v):
    """The current jumping a bad contact."""
    x = silence(0.3)
    ticks = strikes(FLICKER, 0.05, 1.0, 0.12)
    for k, (at, g) in enumerate((((0.0, 0.7), (0.05, 0.4), (0.07, 1.0), (0.16, 0.6)), ((0.0, 1.0), (0.03, 0.5), (0.09, 0.5), (0.13, 0.8), (0.17, 0.4)),
            ((0.0, 1.0), (0.04, 0.5)))[v]):
        lay(x, ticks[(k + 2 * v) % len(ticks)], at, g)
        lay(x, cut(rec(SPARK), 0.04), at, g * 0.3)
    return x


@takes("tube_tink", 2)
def tube_tink(v):
    """The starter trying: glass and tray go tink, the gas buzzes and dies."""
    x = silence(0.7)
    for k, (at, g) in enumerate((((0.0, 0.6), (0.15, 1.0), (0.32, 0.7)), ((0.0, 1.0), (0.13, 0.6)))[v]):
        lay(x, rec(f"hit/impactGlass_light_00{k + v}", 1.35), at, g)
        lay(x, cut(rec("hit/impactTin_medium_000", 1.7), 0.08), at, g * 0.4)
        lay(x, hump(cut(rec(BUZZ, 1.0, 5 + k, 0.2), 0.11)), at + 0.01, 0.3 * g)
    return x


@takes("lamp_creak", 2)
def lamp_creak(v):
    """The hook a hanging lamp swings from."""
    x = silence((0.75, 0.62)[v])
    lay(x, hump(cut(rec("rpg/creak3", (0.75, 0.9)[v]), 0.5), 0.6), 0.04)
    lay(x, cut(rec("oga/chain-2", 0.5), 0.3), 0.1, 0.12)
    return room(x, 0.4, 0.15)


# --- the kitchen ------------------------------------------------------------------------

@sound("fridge_hum", loop=True)
def fridge_hum():
    """An old compressor and its casing."""
    d = 6.0
    return loop(rec(VENT, 1.62, 5, 14), d, 0.8) + looped(lambda y: bp(y, 180, 1400), loop(rec(BUZZ, 0.5, 4, 5), d, 0.8)) * 0.4


@sound("fridge_stop")
def fridge_stop():
    """The compressor gives up: it shudders, the bottles in it clink."""
    x = silence(1.5)
    lay(x, ending(tape_stop(cut(rec(VENT, 1.62, 5, 3), 0.8), 0.7), 0.15), 0.0, 0.5)
    for k in range(6):
        lay(x, lp(rec(f"hit/impactTin_medium_00{k % 5}", 0.5), 900), 0.02 + 0.075 * k + 0.01 * k * k, 0.8 * 0.82 ** k)
    lay(x, rec("oga/dishes-1", 1.0, 0.9, 0.5), 0.12, 0.16)
    lay(x, rec("hit/impactGlass_light_002", 0.9), 0.4, 0.1)
    return room(x, 0.6, 0.15)


@takes("drip", 3)
def drip(v):
    """A drop in the sink."""
    x = silence(0.7)
    lay(x, rec("fx/Interior/Drip-Single", (1.0, 1.22, 0.85)[v]))
    if v == 1:
        lay(x, rec("fx/Interior/Drip-Single", 1.7), 0.09, 0.3)
    return room(x, 0.7, 0.28, 5000)


@sound("clock_tick", loop=True)
def clock_tick():
    x = silence(2.0)
    lay(x, cut(rec("oga/clock_tick-3"), 0.2), 0.04)
    lay(x, cut(rec("oga/clock_tick-4", 0.88), 0.2), 1.04, 0.9)
    return x


# --- timber, pipes, walls ----------------------------------------------------------------

@takes("settle", 3)
def settle(v):
    """The house's timber: a beam takes the weight slowly, or lets go."""
    x = silence(1.3)
    if v != 1:
        lay(x, lp(hump(cut(rec(("rpg/creak1", "", "rpg/creak2")[v], 0.55), 1.0), 0.5), 1800), 0.0, 0.8)
    if v != 0:
        at = 0.0 if v == 1 else 0.8
        lay(x, cut(rec("fx/Impacts/Wood-Crack", 0.55), 0.7, 0.4), at)
        lay(x, rec("hit/impactPlank_medium_003", 0.6), at, 0.7)
    return far(x, 0.4, 2600)


@takes("pipe_knock", 2)
def pipe_knock(v):
    """Hot water gone from a pipe: it shrinks and knocks on its brackets."""
    x = silence(1.9)
    for k, at in enumerate(((0.0, 0.38, 0.74), (0.0, 0.24, 0.6, 0.86, 1.2))[v]):
        lay(x, cut(rec(("oga/clang-1", "oga/clang-3")[k % 2], 0.62 + 0.03 * k), 0.6, 0.4), at, (0.6, 1.0, 0.75, 0.9, 0.6)[k])
        lay(x, rec(f"hit/impactMetal_heavy_00{k}", 0.6), at, 0.5)
    return far(x, 0.35, 2200)


@sound("wall_scratch")
def wall_scratch():
    """Something small, busy inside the wall."""
    r = rng_of("wall_scratch")
    x = silence(2.2)
    at = 0.0
    for name in ("kit/foley/foley-wood-slide", "oga/sawing-2", "kit/foley/foley-plastic-slide"):
        for _ in range(int(r.integers(3, 6))):
            y = hump(cut(rec(name, r.uniform(1.0, 1.5), 0.12, 0.3), 0.08))
            lay(x, y, at, r.uniform(0.4, 1.0))
            at += len(y) / SR + r.uniform(0.0, 0.03)
        at += r.uniform(0.2, 0.36)
    return far(x, 0.18, 2600, 0.4)


@sound("window_rattle")
def window_rattle():
    """A gust leans on a loose pane."""
    x = silence(3.4)
    lay(x, rec("oga/wind-3", 0.6), 0.1, 0.9)
    r = rng_of("window_rattle")
    at = 0.9
    while at < 2.0:
        lay(x, cut(rec(f"hit/impactGlass_heavy_00{r.integers(0, 5)}", r.uniform(1.1, 1.3)), 0.12), at, r.uniform(0.06, 0.2))
        lay(x, cut(rec("rpg/doorClose_3", 1.2), 0.09), at, r.uniform(0.05, 0.16))
        at += r.uniform(0.06, 0.16)
    return lp(room(x, 0.7, 0.15), 3600)


@takes("duct", 2)
def duct(v):
    """Sheet metal over the ceiling bowing back as the air stops."""
    x = silence(1.6)
    for k, at in enumerate(((0.0, 0.36), (0.0, 0.14, 0.62))[v]):
        lay(x, rec(f"hit/impactMetal_heavy_00{k + 2 * v}", 0.42), at, 0.8 ** k)
        lay(x, cut(rec("rpg/metalPot1", 0.45), 0.7, 0.4), at, 0.5 * 0.8 ** k)
    return far(x, 0.45, 1900)


@takes("relay", 2)
def relay(v):
    """A relay in some cabinet nobody has switched off."""
    x = silence(0.7)
    for k, at in enumerate(((0.0, 0.11), (0.0, 0.09, 0.37))[v]):
        lay(x, cut(rec("fx/Interior/Switch-Breaker-Household", 1.3 + 0.1 * k), 0.14), at, (1.0, 0.7, 0.85)[k])
    return far(x, 0.25, 3600, 0.3)


@sound("power_down")
def power_down():
    """The breaker goes and the whole house runs down."""
    x = silence(1.8)
    lay(x, cut(rec("fx/Interior/Switch-Breaker-Heavy"), 0.5), 0.0, 1.0)
    lay(x, rec("kit/impacts/impact-deep-hard"), 0.0, 0.6)
    lay(x, tape_stop(cut(rec(BUZZ, 1.0, 3, 3), 1.7), 1.6), 0.02, 0.55)
    return room(x, 1.0, 0.2, 3000)


# --- doors and windows --------------------------------------------------------------------

@sound("door_open")
def door_open():
    x = silence(0.5)
    lay(x, cut(rec("rpg/doorOpen_1"), 0.35), 0.0, 0.8)
    lay(x, lp(hump(cut(rec("rpg/creak3", 0.9), 0.35)), 2500), 0.12, 0.25)
    return x


@sound("door_close")
def door_close():
    """The swing, and the leaf into its frame 0.2 s in."""
    x = silence(0.5)
    lay(x, hump(cut(rec("oga/whoosh-3", 0.6), 0.2)), 0.0, 0.08)
    lay(x, rec("hit/impactWood_heavy_002", 0.85), 0.2, 0.9)
    lay(x, cut(rec("rpg/doorClose_4"), 0.3), 0.18, 0.8)
    return x


@sound("door_creak")
def door_creak():
    """Hers: the same door, pushed slowly by something patient."""
    x = silence(1.5)
    lay(x, cut(rec("rpg/creak1", 0.42), 1.35, 0.3), 0.02, 0.8)
    lay(x, cut(rec("rpg/creak2", 0.6), 1.2, 0.3), 0.25, 0.6)
    return lp(room(x, 1.0, 0.22, 3000), 4500)


@sound("window_slide")
def window_slide():
    x = silence(0.9)
    lay(x, shape(cut(rec("oga/sawing-2", 0.8), 0.75, 0.05), ((0, 0), (0.06, 1), (0.6, 0.7), (0.75, 0))), 0.0, 0.45)
    lay(x, rec("kit/foley/foley-wood-slide", 0.85), 0.05, 0.6)
    lay(x, rec("rpg/doorClose_3", 0.9, 0.0, 0.3), 0.02, 0.3)
    lay(x, rec("hit/impactWood_medium_001", 0.9), 0.72, 0.8)
    return room(x, 0.6, 0.12)


@sound("window_shut")
def window_shut():
    x = silence(0.7)
    lay(x, shape(cut(rec("oga/sawing-2", 0.95), 0.28, 0.02), ((0, 0.2), (0.28, 1))), 0.0, 0.2)
    lay(x, rec("hit/impactWood_heavy_001", 0.85), 0.28, 1.0)
    lay(x, cut(rec("hit/impactGlass_heavy_001"), 0.3), 0.29, 0.35)
    lay(x, cut(rec("rpg/metalLatch"), 0.2), 0.42, 0.3)
    return room(x, 0.6, 0.12)


# --- the public address -------------------------------------------------------------------

def ceiling_speaker(x):
    """A cheap horn, and the concrete corridor it hangs in."""
    x = bp(saturate(norm(x), 1.8), 340, 3800, 2)
    return echo(x, ((0.09, 0.42), (0.19, 0.27), (0.31, 0.16), (0.47, 0.09)))


def chime(sag: float):
    """Three notes on a real bell, over the open line."""
    x = silence(4.2)
    line = cut(rec(BUZZ, 1.0, 3, 5), 4.1, 1.5)
    lay(x, line, 0.0, 0.05)
    for k, note in enumerate((659.3, 523.3, 392.0)):
        note *= 1.0 - sag * k
        lay(x, bar(note, (0.8, 0.8, 2.6)[k], 0.7), 0.55 * k)
        lay(x, bar(note * 2, 0.5, 0.15), 0.55 * k, 0.15)
    return x


@sound("pa_chime")
def pa_chime():
    return ceiling_speaker(tape(chime(0.0), wow=0.004))


@sound("ann_chime")
def ann_chime():
    """Hers: the notes sagging, the line howling, the last one dragged down."""
    x = tape(chime(0.035), wow=0.03, drags=[(1.5, 0.35, 0.4)])
    lay(x, shape(fill(rec("oga/steam_whistle-2", 1.9, 0.6, 1.4), 3.6), ((0, 0), (3.0, 0.16), (3.6, 0))), 0.4)
    lay(x, rec("kit/digital/digital-interference"), 1.9, 0.25)
    return ceiling_speaker(tape_stop(crush(saturate(x, 2.2), 7, 0.4), 1.2))


@sound("pa_voice")
def pa_voice():
    """The building's announcer, down the corridors: the tone of it, not the
    words (the subtitle has them)."""
    v = say("Atención, personal del Canal Nueve. Último aviso: apaguen los monitores.", 6, 4.7)
    x = silence(5.35)
    lay(x, v, 0.05)
    x += cut(rec(BUZZ, 1.0, 3, 6), 5.35)[:len(x)] * 0.05
    return ceiling_speaker(lp(reverb(x, 1.8, 0.45, 2200), 2600))


# --- mechanics of the studio --------------------------------------------------------------

@sound("ann_wake")
def ann_wake():
    """At the desk something is switched on: the pop, the hum swelling up,
    a howl beginning in the loudspeaker."""
    x = silence(2.8)
    lay(x, cut(rec("fx/Interior/Switch-Breaker-Heavy"), 0.4), 0.0, 0.7)
    lay(x, rec("kit/impacts/impact-deep-hard"), 0.0, 0.6)
    lay(x, shape(cut(rec(BUZZ, 1.0, 3, 4), 2.5), ((0, 0), (0.2, 0.2), (1.3, 1), (2.2, 0.8), (2.5, 0))), 0.0, 0.7)
    lay(x, shape(cut(rec("oga/steam_whistle-1", 1.5), 1.2), ((0, 0), (0.6, 1), (0.8, 0.8), (1.2, 0))), 1.1, 0.55)
    return bp(room(saturate(x, 1.8), 1.0, 0.25), 60, 4500, 1)


@sound("ann_step")
def ann_step():
    """A dress shoe on lino over concrete, unhurried and heavy."""
    heel = strikes("fx/Footsteps/Footsteps-Concrete-Corridor", 0.35, 0.85, 0.4)[0]
    return room(together((heel, 1.0), (lp(rec("hit/footstep_concrete_001", 0.7), 900), 0.6)), 1.3, 0.22, 3500)
