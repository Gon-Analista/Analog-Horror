class_name EntityAnim
extends RefCounted
## How the Visita moves (EntityModel plays it): one clip per Entity.Pose, and
## a few of its own (Clip). A clip is a function of time and stride that gives
## the whole body for that instant: where the hips are, how every joint is
## turned, where each foot (or hand) is planted. The gaits are driven by the
## metres it has really walked, so a planted foot stays planted at any speed:
## its speed can change without touching anything here.
##
## Angles in radians, sides mirrored by _limb(): x swings a limb forward, and
## out away from the body. Positions in metres, from its feet, facing -Z.

## Clips that are not a pose the host sends: the presentation picks them.
enum Clip { CREEP = 100, STAGGER, GRAB }

## The bones, as modelled.
const HIPS := 0.94
const HIP_X := 0.08
const THIGH := 0.48
const SHIN := 0.44
const SHOULDER := Vector3(0.13, 0.64, 0.0)  # from the hips
const UPPER_ARM := 0.56
const FOREARM := 0.6

## Metres of a whole cycle (two steps), and the part of it a foot is down.
const WALK := [1.35, 0.60]
const CREEP := [1.25, 0.66]
const RUN := [2.4, 0.34]
const GALLOP := [2.3, 0.36]
const CRAWL := [1.0, 0.62]
## The screamer's beats (seconds): it holds, still, then it slams into the
## lens with its mouth torn open, screams, and swallows it.
const GRAB_SLAM := 0.62
const GRAB_SWALLOW := 1.55


static func stride_of(clip: int) -> float:
	match clip:
		Entity.Pose.RUN, Entity.Pose.LUNGE:
			return RUN[0]
		Entity.Pose.GALLOP:
			return GALLOP[0]
		Entity.Pose.CRAWL:
			return CRAWL[0]
		Clip.CREEP:
			return CREEP[0]
	return WALK[0]


## The body at `t` seconds into the clip, `u` (0..1) of a stride, moving at
## `speed`. Keys: hips (position), pelvis/spine/neck/head (rotations),
## arm0.. fore0.. hand0.. (rotations), foot0/foot1 (where the ankle is:
## solved into leg and shin; or leg0/shin0, turned by hand), palm0/palm1 (the
## same for the hands), knee (how far apart the knees), curl0/curl1 (fingers,
## 0 open .. 1 a fist), fan (fingers apart).
static func sample(clip: int, t: float, u: float, speed: float) -> Dictionary:
	match clip:
		Entity.Pose.WALK:
			return _walk(t, u)
		Clip.CREEP:
			return _creep(t, u)
		Entity.Pose.RUN:
			return _run(t, u, speed)
		Entity.Pose.GALLOP:
			return _gallop(u)
		Entity.Pose.CRAWL:
			return _crawl(t, u)
		Entity.Pose.REACH:
			return _reach(t)
		Entity.Pose.TILT:
			return _tilt(t)
		Entity.Pose.PEEK:
			return _peek(t)
		Entity.Pose.CROUCH:
			return _crouch(t)
		Entity.Pose.LUNGE:
			return _lunge(t, u, speed)
		Entity.Pose.STRETCH:
			return _stretch(t)
		Clip.STAGGER:
			return _stagger(t)
		Clip.GRAB:
			return _grab(t)
	return _stand(t)


# --- tools ------------------------------------------------------------------------

static func _limb(side: int, forward: float, out := 0.0, twist := 0.0) -> Vector3:
	var s := -1.0 if side == 0 else 1.0
	return Vector3(forward, twist * s, out * s)


## A curve through [time, value] keys, eased in and out of each.
static func key(t: float, keys: Array) -> float:
	if t <= keys[0][0]:
		return keys[0][1]
	for i in range(1, keys.size()):
		if t < keys[i][0]:
			return lerpf(keys[i - 1][1], keys[i][1], smoothstep(keys[i - 1][0], keys[i][0], t))
	return keys[-1][1]


## Slow, never quite repeating: -1..1.
static func drift(t: float, rate: float, seed_ := 0.0) -> float:
	return (sin(t * rate + seed_) + sin(t * rate * 1.73 + seed_ * 2.1 + 1.0) * 0.6 + sin(t * rate * 0.41 + seed_ * 0.7) * 0.8) / 2.4


## A foot through its stride: down and carried back under the body at the
## pace it moves, then picked up, swung through and put down again. [z, y].
static func foot(u: float, gait: Array, lift: float) -> Vector2:
	u = fposmod(u, 1.0)
	var duty: float = gait[1]
	var half: float = gait[0] * duty * 0.5
	if u < duty:
		return Vector2(lerpf(-half, half, u / duty), 0.0)
	var v := (u - duty) / (1.0 - duty)
	return Vector2(lerpf(half, -half, v * v * (3.0 - 2.0 * v)), sin(PI * pow(v, 0.8)) * lift)


static func _planted(side: int, z := 0.0, x := HIP_X, y := 0.02) -> Vector3:
	return Vector3(-x if side == 0 else x, y, z)


static func _step(side: int, u: float, gait: Array, lift: float, x := HIP_X, z := 0.0) -> Vector3:
	var f := foot(u, gait, lift)
	return _planted(side, f.x + z, x, 0.02 + f.y)


# --- standing about ---------------------------------------------------------------

## Hanging there: its weight going from one leg to the other, the arms
## swinging after it, a breath too deep, the fingers going one by one.
static func _stand(t: float) -> Dictionary:
	var w := drift(t, 0.7)
	var breath := sin(t * 1.6)
	return {"hips": Vector3(w * 0.05, 0.905 - absf(w) * 0.02, 0.0), "pelvis": Vector3(0, w * 0.06, w * 0.06),
			"spine": Vector3(-0.1 - breath * 0.025, -w * 0.12, -w * 0.09), "neck": Vector3(-0.45 + breath * 0.04, 0, -w * 0.06),
			"head": Vector3(0.05, drift(t, 0.5, 3.0) * 0.12, -0.15 + drift(t, 0.4, 5.0) * 0.14),
			"arm0": _limb(0, 0.04 + drift(t - 0.4, 0.7, 1.0) * 0.09, 0.08), "arm1": _limb(1, 0.0 + drift(t - 0.5, 0.7, 2.0) * 0.09, 0.08),
			"fore0": _limb(0, 0.16 + drift(t - 0.7, 0.7, 1.0) * 0.1), "fore1": _limb(1, 0.12 + drift(t - 0.8, 0.7, 2.0) * 0.1),
			"hand0": _limb(0, 0.15 + drift(t - 1.0, 0.7, 1.0) * 0.18), "hand1": _limb(1, 0.1 + drift(t - 1.1, 0.7, 2.0) * 0.18),
			"foot0": _planted(0, -0.05, 0.1), "foot1": _planted(1, 0.07, 0.1), "curl0": 0.45, "curl1": 0.4}


## An arm out towards you: drawn back first, then all of it, the hand last,
## the fingers opening when it is nearly there; then it strains for more.
static func _reach(t: float) -> Dictionary:
	var a := key(t, [[0.0, 0.0], [0.28, -0.35], [1.1, 1.62], [1.5, 1.5]])
	var elbow := key(t, [[0.0, 0.2], [0.3, 1.3], [1.15, 0.1], [2.0, 0.05]])
	var wrist := key(t, [[0.0, 0.0], [0.4, 0.9], [1.0, 0.7], [1.35, -0.45], [2.0, -0.2]])
	var on := key(t, [[0.2, 0.0], [1.2, 1.0]])
	var strain := sin(t * 23.0) * 0.012 * on + drift(t, 1.3) * 0.05 * on
	return {"hips": Vector3(-0.03 * on, 0.89 - 0.02 * on, -0.09 * on), "pelvis": Vector3(0, 0.22 * on, 0),
			"spine": Vector3(-0.1 - 0.2 * on, 0.3 * on, 0.05 * on), "neck": Vector3(-0.45, 0, 0), "head": Vector3(0.1, 0, 0.32 * on),
			"arm1": _limb(1, a + strain, 0.06), "fore1": _limb(1, elbow), "hand1": _limb(1, wrist + strain * 2.0),
			"arm0": _limb(0, -0.25 * on, 0.12), "fore0": _limb(0, 0.3 + 0.25 * on), "hand0": _limb(0, 0.3),
			"foot0": _planted(0, 0.2 * on, 0.1), "foot1": _planted(1, -0.2 * on, 0.1),
			"curl1": key(t, [[0.0, 0.5], [0.9, 0.75], [1.35, -0.1]]), "curl0": 0.5, "fan": on}


## Its head goes over on one side, tooth by tooth like a ratchet, far too far;
## the rest of it follows a little.
static func _tilt(t: float) -> Dictionary:
	var clicks := 0.0
	for i in 4:  # (each click a little later than it should be)
		clicks += smoothstep(0.0, 0.05, t - 0.25 - i * 0.32 - (0.35 if i == 3 else 0.0)) * [0.22, 0.24, 0.28, 0.56][i]
	var w := drift(t, 0.6)
	return {"hips": Vector3(-0.04 * clicks, 0.9, 0), "pelvis": Vector3(0, 0, -0.06 * clicks), "spine": Vector3(-0.08, 0.08 * w, 0.1 * clicks),
			"neck": Vector3(-0.25, 0, 0.42 * clicks), "head": Vector3(0, 0.08 * w, 1.1 * clicks),
			"arm0": _limb(0, 0.05 + w * 0.05, 0.1), "arm1": _limb(1, 0.02 - w * 0.05, 0.06 + 0.1 * clicks), "fore0": _limb(0, 0.15), "fore1": _limb(1, 0.25),
			"hand0": _limb(0, 0.2), "hand1": _limb(1, 0.35 * clicks), "foot0": _planted(0, -0.04, 0.1), "foot1": _planted(1, 0.05, 0.1), "curl0": 0.45, "curl1": 0.3}


## Leaning in at you, hands hooked round the edge by its face, finger after
## finger; it comes in, a little too far, and settles.
static func _peek(t: float) -> Dictionary:
	var on := key(t, [[0.0, 0.25], [0.35, 1.14], [0.7, 1.0]])
	var w := drift(t, 0.9)
	return {"hips": Vector3(0.0, 0.9, 0.0), "spine": Vector3(-0.7 * on, 0.06 * w, 0.05 * w), "neck": Vector3(-0.5, 0, 0), "head": Vector3(-0.3, 0, 0.22 * on + 0.08 * w),
			"arm0": _limb(0, 1.0 * on, 0.55), "arm1": _limb(1, 1.0 * on, 0.55), "fore0": _limb(0, 1.9), "fore1": _limb(1, 1.9),
			"hand0": _limb(0, 0.45 + 0.1 * w), "hand1": _limb(1, 0.45 - 0.1 * w), "foot0": _planted(0, -0.12, 0.13), "foot1": _planted(1, 0.16, 0.13),
			"curl0": key(t, [[0.2, -0.2], [0.6, 0.5]]), "curl1": key(t, [[0.35, -0.2], [0.8, 0.5]]), "fan": 1.0}


## Squatting, knees up by its head, the hands on the floor, rocking.
static func _crouch(t: float) -> Dictionary:
	var rock := sin(t * 2.1)
	var down := key(t, [[0.0, 0.8], [0.4, 0.36], [0.6, 0.4]])
	return {"hips": Vector3(0, down, 0.1 + rock * 0.025), "pelvis": Vector3(-0.1, 0, 0), "spine": Vector3(-0.62 - rock * 0.06, drift(t, 0.6) * 0.1, 0), "neck": Vector3(-0.35, 0, 0),
			"head": Vector3(-0.1 + rock * 0.05, 0, 0.25 * drift(t, 0.5, 2.0)), "foot0": _planted(0, -0.12, 0.17), "foot1": _planted(1, -0.12, 0.17), "knee": 0.55,
			"arm0": _limb(0, 0.75, 0.05), "arm1": _limb(1, 0.6, 0.05), "fore0": _limb(0, 0.35 + rock * 0.05), "fore1": _limb(1, 0.6 + rock * 0.05),
			"hand0": _limb(0, -0.4), "hand1": _limb(1, 0.5), "curl0": 0.1, "curl1": 0.5 + 0.3 * sin(t * 6.0), "fan": 0.5}


## Found out, staring: still, but something winding up in it: it sinks and
## leans at you, the arms drawing in, shaking harder and harder.
static func _stretch(t: float) -> Dictionary:
	var up := smoothstep(0.0, 1.7, t)
	var shake := sin(t * 41.0) * 0.02 * up * up + sin(t * 29.0) * 0.014 * up
	return {"hips": Vector3(0, 0.9 - 0.13 * up, 0.04 * up), "spine": Vector3(-0.15 - 0.3 * up + shake, 0, shake), "neck": Vector3(-1.0 + 0.15 * up, 0, 0), "head": Vector3(0.25, 0, 0.1 + 0.3 * up + shake * 2.0),
			"arm0": _limb(0, -0.1 - 0.5 * up + shake, 0.08 + 0.2 * up), "arm1": _limb(1, -0.1 - 0.5 * up - shake, 0.08 + 0.2 * up),
			"fore0": _limb(0, 0.2 + 0.9 * up), "fore1": _limb(1, 0.2 + 0.9 * up), "hand0": _limb(0, 0.2 - 0.6 * up), "hand1": _limb(1, 0.2 - 0.6 * up),
			"foot0": _planted(0, -0.16 * up, 0.11), "foot1": _planted(1, 0.2 * up, 0.11), "curl0": 0.4 + 0.3 * up, "curl1": 0.4 + 0.3 * up, "fan": up}


# --- on the move ------------------------------------------------------------------

## A walk with something wrong with it: the left foot is put down, the right
## one dragged after it; the hips drop over it, the long arms swing late, the
## hands later still; and the head does not move at all.
static func _walk(t: float, u: float) -> Dictionary:
	var a := u * TAU
	return {"hips": Vector3(-0.045 * sin(a), 0.862 - 0.024 * cos(a * 2.0) - 0.02 * maxf(0.0, sin(a)), 0.0),
			"pelvis": Vector3(0, -0.13 * cos(a), -0.05 - 0.08 * sin(a)), "spine": Vector3(-0.17 - 0.03 * cos(a * 2.0 - 0.6), 0.22 * cos(a - 0.3), 0.05 + 0.1 * sin(a - 0.3)),
			"neck": Vector3(-0.42 + 0.03 * cos(a * 2.0 - 0.6), -0.06 * cos(a - 0.3), 0.02 * sin(a)), "head": Vector3(0.04, -0.05 * cos(a - 0.3), -0.04 * sin(a - 0.3) + 0.1 * drift(t, 0.4)),
			"foot0": _step(0, u, WALK, 0.1, 0.07), "foot1": _step(1, u + 0.46, WALK, 0.025, 0.1),
			"arm0": _limb(0, -0.02 - 0.3 * cos(a - 0.55), 0.09), "arm1": _limb(1, 0.02 + 0.2 * cos(a - 0.75), 0.07),
			"fore0": _limb(0, 0.28 - 0.2 * cos(a - 1.2)), "fore1": _limb(1, 0.2 + 0.14 * cos(a - 1.5)),
			"hand0": _limb(0, 0.1 - 0.32 * cos(a - 1.9)), "hand1": _limb(1, 0.1 + 0.25 * cos(a - 2.2)), "curl0": 0.4 + 0.12 * sin(a - 2.0), "curl1": 0.5}


## Stalking: low, the knees coming up high, each foot set down as if the
## floor could hear it; the hands held up at its chest, hanging from the
## wrists, the fingers never still.
static func _creep(t: float, u: float) -> Dictionary:
	var a := u * TAU
	return {"hips": Vector3(-0.05 * sin(a), 0.70 - 0.035 * cos(a * 2.0), 0.06), "pelvis": Vector3(-0.1, -0.12 * cos(a), -0.05 * sin(a)),
			"spine": Vector3(-0.55 - 0.05 * cos(a * 2.0 - 0.5), 0.18 * cos(a - 0.3), 0.06 * sin(a)), "neck": Vector3(-0.5 + 0.08 * cos(a * 2.0 - 0.7), -0.06 * cos(a), 0),
			"head": Vector3(0.55, -0.08 * cos(a), 0.14 * drift(t, 0.7)), "knee": 0.18,
			"foot0": _step(0, u, CREEP, 0.24, 0.1), "foot1": _step(1, u + 0.5, CREEP, 0.24, 0.1),
			"arm0": _limb(0, 0.55 - 0.16 * cos(a - 0.4), 0.18), "arm1": _limb(1, 0.55 + 0.16 * cos(a - 0.4), 0.18),
			"fore0": _limb(0, 1.75 - 0.12 * cos(a - 0.9)), "fore1": _limb(1, 1.75 + 0.12 * cos(a - 0.9)),
			"hand0": _limb(0, -1.0 + 0.18 * sin(t * 2.3)), "hand1": _limb(1, -1.0 + 0.18 * sin(t * 2.0 + 1.0)),
			"curl0": 0.35 + 0.25 * sin(t * 3.7), "curl1": 0.35 + 0.25 * sin(t * 4.3 + 2.0), "fan": 0.5}


## After you: bent into it, both feet off the floor between strides, the
## chest wrenched round by each one, the arms tearing at the air by turns.
## It starts by throwing its chest open, the arms back, and then going.
static func _run(t: float, u: float, speed: float) -> Dictionary:
	var a := u * TAU
	var fast := clampf((speed - 2.5) / 3.5, 0.0, 1.0)
	var burst := key(t, [[0.0, 0.0], [0.14, 1.0], [0.42, 0.0]])
	var claw0 := cos(a - 0.5)
	var claw1 := -claw0
	return {"hips": Vector3(-0.03 * sin(a), 0.83 - (0.045 + 0.02 * fast) * cos((u - RUN[1] * 0.5) * 2.0 * TAU), 0.0),
			"pelvis": Vector3(-0.12, -0.24 * cos(a), -0.08 * sin(a)),
			"spine": Vector3(-0.36 - 0.16 * fast + 0.75 * burst + 0.07 * cos(a * 2.0), 0.38 * cos(a - 0.35), 0.1 * sin(a - 0.3)),
			"neck": Vector3(-0.35 - 0.2 * burst, -0.12 * cos(a - 0.35), 0), "head": Vector3(0.3 + 0.1 * cos(a * 2.0 - 1.0), -0.12 * cos(a - 0.5), 0.12 * sin(a - 0.8)),
			"foot0": _step(0, u, RUN, 0.34, 0.06, 0.08), "foot1": _step(1, u + 0.5, RUN, 0.34, 0.06, 0.08), "knee": 0.06,
			"arm0": _limb(0, 1.35 - 0.55 * claw0 - 1.9 * burst, 0.28 + 0.5 * burst), "arm1": _limb(1, 1.35 - 0.55 * claw1 - 1.9 * burst, 0.28 + 0.5 * burst),
			"fore0": _limb(0, 0.55 + 0.45 * cos(a - 1.3)), "fore1": _limb(1, 0.55 - 0.45 * cos(a - 1.3)),
			"hand0": _limb(0, 0.1 + 0.6 * cos(a - 1.9)), "hand1": _limb(1, 0.1 - 0.6 * cos(a - 1.9)),
			"curl0": 0.25 + 0.4 * cos(a - 2.2), "curl1": 0.25 - 0.4 * cos(a - 2.2), "fan": 1.0}


## At your face: bent down over you, both arms round you. On the move its
## legs keep running under it.
static func _lunge(t: float, u: float, speed: float) -> Dictionary:
	var on := key(t, [[0.0, 0.0], [0.16, 1.12], [0.32, 1.0]])
	var shake := sin(t * 37.0) * 0.03
	var out := {"hips": Vector3(0, 0.84, 0.05), "spine": Vector3(-0.2 - 0.55 * on, 0.05 * sin(t * 11.0), shake), "neck": Vector3(-0.4, 0, 0), "head": Vector3(0.35, 0, shake),
			"arm0": _limb(0, 0.6 + 1.5 * on + shake, 0.95 - 0.35 * on), "arm1": _limb(1, 0.6 + 1.5 * on - shake, 0.95 - 0.35 * on),
			"fore0": _limb(0, 0.5 + 0.3 * on), "fore1": _limb(1, 0.5 + 0.3 * on), "hand0": _limb(0, -0.4 + 0.8 * on), "hand1": _limb(1, -0.4 + 0.8 * on),
			"foot0": _planted(0, -0.3, 0.1), "foot1": _planted(1, 0.35, 0.1), "curl0": 0.15, "curl1": 0.15, "fan": 1.0}
	if speed > 0.4:
		var legs := _run(1.0, u, speed)
		for k: String in ["hips", "pelvis", "foot0", "foot1", "knee"]:
			out[k] = legs[k]
	return out


## On all fours, too fast: the hands thrown out together, the back folding,
## the feet landing past where the hands were.
static func _gallop(u: float) -> Dictionary:
	var a := u * TAU
	return {"hips": Vector3(0, 0.6 + 0.07 * sin(a + 0.6), 0.25), "pelvis": Vector3(-0.15 * sin(a), 0, 0), "spine": Vector3(-1.25 - 0.15 * sin(a + 0.4), 0.05 * sin(a), 0),
			"neck": Vector3(0.5, 0, 0), "head": Vector3(0.6 + 0.15 * sin(a), 0, 0.1 * sin(a)),
			"palm0": _step(0, u, GALLOP, 0.3, 0.2, -0.55), "palm1": _step(1, u - 0.12, GALLOP, 0.3, 0.2, -0.55),
			"foot0": _step(0, u + 0.45, GALLOP, 0.26, 0.15, 0.2), "foot1": _step(1, u + 0.35, GALLOP, 0.26, 0.15, 0.2), "knee": 0.3, "curl0": 0.0, "curl1": 0.0, "fan": 1.0}


## Flat on its belly: a hand slapped down far ahead, the weight hauled up to
## it, then the other; the legs trail and kick like a frog's.
static func _crawl(t: float, u: float) -> Dictionary:
	var a := u * TAU
	return {"hips": Vector3(0.05 * sin(a), 0.2 + 0.015 * sin(a * 2.0), 0.35), "pelvis": Vector3(0, 0.2 * cos(a), 0), "spine": Vector3(-1.38, 0.0, 0.22 * cos(a)),
			"neck": Vector3(0.45, 0, 0), "head": Vector3(0.75, 0, 0.18 * sin(a) + 0.1 * drift(t, 0.8)),
			"palm0": _step(0, u, CRAWL, 0.14, 0.32, -0.62), "palm1": _step(1, u + 0.5, CRAWL, 0.14, 0.32, -0.62),
			"leg0": _limb(0, -1.45, 0.25 + 0.2 * sin(a)), "leg1": _limb(1, -1.45, 0.25 - 0.2 * sin(a)),
			"shin0": _limb(0, -0.1, -0.15), "shin1": _limb(1, -0.1, -0.15), "curl0": 0.1, "curl1": 0.1, "fan": 0.8}


# --- burnt ------------------------------------------------------------------------

## The flash in its face: the head knocked back, the hands flung up over it,
## doubling over, shaking it off.
static func _stagger(t: float) -> Dictionary:
	var hit := key(t, [[0.0, 0.0], [0.09, 1.0], [0.4, 0.1], [0.6, 0.0]])
	var fold := key(t, [[0.12, 0.0], [0.5, 1.0], [1.4, 0.8]])
	var shake := sin(t * 31.0) * 0.16 * fold + sin(t * 47.0) * 0.05
	return {"hips": Vector3(sin(t * 5.0) * 0.06, 0.9 - 0.18 * fold, 0.22 * hit + 0.05), "pelvis": Vector3(0.1 * hit, 0.12 * sin(t * 4.0), 0),
			"spine": Vector3(0.45 * hit - 0.5 * fold, 0.3 * hit + 0.1 * sin(t * 7.0), shake * 0.4), "neck": Vector3(0.5 * hit - 0.5, 0, shake * 0.5), "head": Vector3(0.6 * hit + 0.3 * fold, shake, shake),
			"arm0": _limb(0, 0.85 + 0.25 * fold + 0.2 * hit, 0.6 * hit - 0.05), "arm1": _limb(1, 0.7 + 0.25 * fold - 0.1 * hit, 0.8 * hit - 0.05),
			"fore0": _limb(0, 2.25 - 0.9 * hit), "fore1": _limb(1, 2.35 - 1.1 * hit), "hand0": _limb(0, 0.5 + shake), "hand1": _limb(1, 0.5 - shake),
			"foot0": _planted(0, 0.28, 0.12), "foot1": _planted(1, -0.1, 0.14), "knee": 0.15, "curl0": 0.3, "curl1": 0.3, "fan": 1.0}


# --- the screamer -----------------------------------------------------------------

## Its body while it has you (EntityModel.hold_to_lens puts its face at the
## lens): the hands come round both sides of the picture and close on it.
static func _grab(t: float) -> Dictionary:
	var near := key(t, [[0.0, 0.0], [0.45, 0.75], [GRAB_SLAM, 0.6], [GRAB_SLAM + 0.08, 1.0]])
	var on := smoothstep(GRAB_SLAM, GRAB_SLAM + 0.08, t)
	var shake := (sin(t * 43.0) + sin(t * 61.0)) * 0.05 * on
	return {"hips": Vector3(0, 0.9, 0), "spine": Vector3(-0.55, shake * 0.4, shake), "neck": Vector3(-0.4, 0, 0),
			"arm0": _limb(0, 1.35 + 0.35 * near + shake, 0.75 - 0.25 * near), "arm1": _limb(1, 1.3 + 0.4 * near - shake, 0.75 - 0.25 * near),
			"fore0": _limb(0, 0.9 - 0.35 * near, -0.5 * near), "fore1": _limb(1, 0.9 - 0.35 * near, -0.5 * near),
			"hand0": _limb(0, 0.2 + 0.5 * on, -0.2), "hand1": _limb(1, 0.2 + 0.5 * on, -0.2),
			"foot0": _planted(0, -0.2), "foot1": _planted(1, 0.2), "curl0": 0.1 + 0.45 * on + shake, "curl1": 0.1 + 0.45 * on - shake, "fan": 1.0}


## Where its face is, in front of the lens, at `t`: [how far (m, at its real
## size), across, up, nod, turn, roll], and how much it shakes.
static func grab_face(t: float) -> Array:
	var on := smoothstep(GRAB_SLAM, GRAB_SLAM + 0.05, t)
	var rage := on * (1.0 - 0.5 * smoothstep(GRAB_SWALLOW, GRAB_SWALLOW + 0.2, t))
	var far := key(t, [[0.0, 1.3], [0.1, 0.72], [GRAB_SLAM - 0.08, 0.60], [GRAB_SLAM, 0.68], [GRAB_SLAM + 0.07, 0.38], [GRAB_SLAM + 0.2, 0.52],
			[1.05, 0.50], [1.1, 0.40], [1.3, 0.48], [GRAB_SWALLOW, 0.46], [GRAB_SWALLOW + 0.25, 0.2]])
	var roll := key(t, [[0.0, 0.0], [0.16, 0.0], [0.5, 0.38], [GRAB_SLAM, 0.42], [GRAB_SLAM + 0.08, -0.16]]) + rage * (sin(t * 52.0) * 0.12 + sin(t * 33.0) * 0.08)
	var nod := key(t, [[0.0, -0.3], [0.12, 0.0], [GRAB_SLAM, 0.12], [GRAB_SLAM + 0.07, -0.1], [GRAB_SWALLOW, 0.0], [GRAB_SWALLOW + 0.25, 0.35]]) + rage * sin(t * 45.0) * 0.07
	# (Screaming, a little high in the picture: its mouth is what is in the middle.)
	return [far, rage * sin(t * 57.0) * 0.022, on * 0.025 + rage * sin(t * 39.0) * 0.02, nod, rage * sin(t * 36.0) * 0.13, roll]


## How much of the picture the interference takes during the screamer: a jolt
## as it gets you, the picture clean for its face, a jolt when it slams, and
## all of it at the end (the signal dies).
static func grab_static(t: float, total: float) -> float:
	var v := 0.07
	v = maxf(v, 0.9 * (1.0 - smoothstep(0.03, 0.12, t)))
	v = maxf(v, 0.55 * (1.0 - smoothstep(0.0, 0.07, absf(t - GRAB_SLAM))))
	v = maxf(v, 0.3 * (1.0 - smoothstep(0.0, 0.05, absf(t - 1.08))))
	return maxf(v, smoothstep(total - 0.2, total, t))


## The only light on a face held to the lens (it is in the dark, a hand from
## the camera), for what is drawn on `layers`.
static func lens_light(parent: Node3D, layers: int) -> OmniLight3D:
	var light := OmniLight3D.new()
	light.light_cull_mask = layers
	light.light_color = Color(1.0, 0.95, 0.84)
	light.omni_range = 1.6
	light.light_volumetric_fog_energy = 0.0
	light.top_level = true
	parent.add_child(light)
	return light


## From one side and a little low: half the face in the dark, and none of it
## down its throat. (The nearer it is, the less: it does not burn out.)
static func aim_lens_light(light: OmniLight3D, cam: Transform3D, far: float, flicker: float) -> void:
	light.visible = true
	light.global_position = cam * Vector3(-0.17, -0.05, -0.06)
	light.light_energy = (0.22 + 0.52 * far) * lerpf(0.62, 0.3, flicker)


## A two-bone limb from `from` to `to` (as far as it goes), bending towards
## `bend`; `side` 1 bends like a knee, -1 like an elbow. Returns the two
## bones' bases (hanging down their -Y).
static func reach(from: Vector3, to: Vector3, a: float, b: float, bend: Vector3, side: float) -> Array[Basis]:
	var along := to - from
	var d := clampf(along.length(), absf(a - b) + 0.02, a + b - 0.002)
	along = along.normalized() if along.length() > 0.001 else Vector3.DOWN
	var pole := bend - along * bend.dot(along)
	pole = pole.normalized() if pole.length() > 0.001 else Vector3.FORWARD
	var on := (a * a + d * d - b * b) / (2.0 * d)
	var mid := along * on + pole * sqrt(maxf(0.0, a * a - on * on))
	var hinge := along.cross(pole).normalized() * side
	return [_bone(mid / a, hinge), _bone((along * d - mid) / b, hinge)]


static func _bone(dir: Vector3, hinge: Vector3) -> Basis:
	var y := -dir.normalized()
	return Basis(hinge, y, hinge.cross(y))
