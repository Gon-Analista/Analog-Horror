class_name CastigadoAnim
extends RefCounted
## How El Castigado moves (CastigadoModel plays it), one clip per Pose: the
## whole body as a function of the time since the clip began and of how far
## through its stride he is. As in EntityAnim, a planted foot stays planted at
## any speed; the limbs follow late, on springs, which the model adds.
##
## Angles in radians. For a limb (EntityAnim._limb) x swings it forward and z
## out from the body; for the trunk and the head, x < 0 bends forward.
## Keys: hips (metres), pelvis/spine/chest/neck/head, clav0.. arm0.. fore0..
## hand0.. (0 his left, 1 his right), foot0/foot1 (where the ankle is),
## toe0/toe1 (how the foot is pitched), curl0/curl1 (fingers: 0 straight .. 1
## a claw), jaw (0 shut .. 1 down to his chest), look (0..1: how much the head
## is on whoever he watches, whatever the body does), reach0/reach1 (the same
## for an arm), tilt (the head laid over).

const HIPS := 1.12
const HIP := Vector3(0.075, -0.05, 0.0)  # of a leg, from the hips
const THIGH := 0.485
const SHIN := 0.50
const ANKLE := 0.085
const RUN := [3.8, 0.25]  # metres a whole cycle covers, the part of it a foot is down
## After the scream, seconds into it: his feet on the floor where he stands,
## faster and faster, until he comes (Castigado.SCREAM_TIME).
const STAMPS := [2.7, 3.45, 4.1, 4.65, 5.1, 5.45, 5.72]
const SHUFFLE := [0.5, 0.6]


static func sample(pose: int, t: float, u: float, near: float) -> Dictionary:
	match pose:
		CastigadoModel.Pose.LURK:
			return _lurk(t, near)
		CastigadoModel.Pose.SCREAM:
			return _scream(t)
		CastigadoModel.Pose.RUN:
			return _run(t, u)
		CastigadoModel.Pose.POUND:
			return _pound(t)
		CastigadoModel.Pose.LUNGE:
			return _lunge(t)
		CastigadoModel.Pose.OBEY:
			return _obey(t)
	return _wall(t)


static func _limb(side: int, forward: float, out := 0.0, twist := 0.0) -> Vector3:
	return EntityAnim._limb(side, forward, out, twist)


static func _foot(side: int, z: float, x := 0.085, y := 0.0) -> Vector3:
	return Vector3(-x if side == 0 else x, ANKLE + y, z)


static func _step(side: int, u: float, gait: Array, lift: float, x: float) -> Vector3:
	var f := EntityAnim.foot(u, gait, lift)
	return _foot(side, f.x, x, f.y)


## A shudder that goes through him now and then, all at once: 0 nearly always.
static func jolt(t: float, seed_ := 0.0) -> float:
	var slot := floorf(t / 1.3)
	var at := fposmod(sin(slot * 91.7 + seed_ * 13.1) * 437.5, 1.0)
	if at < 0.35:
		return 0.0
	var since := t - slot * 1.3 - at
	return exp(-since * 13.0) * sin(since * 75.0) if since > 0.0 else 0.0


## Against the wall: his back is all there is to see. The weight goes from a
## leg to the other, the fingers do not stop; and every so often he draws his
## head back, takes his time, and beats it on the wall.
static func _wall(t: float) -> Dictionary:
	var beat := fposmod(t, 8.0)
	var back := 0.0
	var hit := 0.0
	for at: float in [2.2, 3.1, 3.7, 6.6]:
		back += EntityAnim.key(beat, [[at - 0.62, 0.0], [at - 0.12, 1.0], [at - 0.05, 1.0], [at, 0.0]])
		if beat > at:
			hit += exp(-(beat - at) * 9.0) * cos((beat - at) * 40.0)
	var w := EntityAnim.drift(t, 0.6)
	var breath := sin(t * 1.9)
	return {"hips": Vector3(w * 0.045, 1.045 - absf(w) * 0.012, 0.03 * back), "pelvis": Vector3(0, w * 0.05, w * 0.07),
			"spine": Vector3(-0.14 + 0.10 * back, -w * 0.08, -w * 0.08), "chest": Vector3(-0.26 - 0.02 * breath + 0.16 * back - 0.05 * hit, 0, -w * 0.05),
			"neck": Vector3(-0.42 + 0.34 * back - 0.05 * hit, 0, 0.04), "head": Vector3(-0.22 + 0.30 * back - 0.10 * hit, 0.0, 0.07 + 0.05 * w),
			"clav0": _limb(0, 0, 0.16 + 0.03 * breath), "clav1": _limb(1, 0, 0.24 + 0.03 * breath),
			"arm0": _limb(0, 0.10 + 0.05 * w, 0.07), "arm1": _limb(1, 0.16 - 0.05 * w, 0.05), "fore0": _limb(0, 0.14), "fore1": _limb(1, 0.30),
			"hand0": _limb(0, 0.10 + 0.10 * EntityAnim.drift(t, 1.7)), "hand1": _limb(1, 0.25 + 0.16 * EntityAnim.drift(t, 2.3, 2.0)),
			"foot0": _foot(0, 0.05), "foot1": _foot(1, -0.03, 0.095), "curl0": 0.30 + 0.28 * EntityAnim.drift(t, 5.0), "curl1": 0.45 + 0.45 * EntityAnim.drift(t, 6.3, 4.0)}


## Behind you: bent over you from up there, the shoulders at his ears. The
## head goes over a click at a time; a hand comes out for your shoulder,
## unfolding, and thinks better of it. `near`: 0 across the room .. 1 at your
## neck, bent right down.
static func _lurk(t: float, near: float) -> Dictionary:
	var over := 0.0
	for i in 3:
		over += smoothstep(0.0, 0.055, t - 0.5 - i * 0.42 - (0.5 if i == 2 else 0.0)) * [0.20, 0.24, 0.42][i]
	var breath := sin(t * 2.6)
	var w := EntityAnim.drift(t, 0.8)
	var j := jolt(t, 1.0)
	var out := EntityAnim.key(fposmod(t, 5.6), [[0.5, 0.0], [2.6, 1.0], [3.5, 1.0], [3.68, 0.35], [5.4, 0.0]])
	var grope := sin(t * 11.0) * 0.12 * out
	return {"hips": Vector3(0.05 * w, 1.0 - 0.05 * near, 0.10 + 0.05 * near), "pelvis": Vector3(-0.10, 0.10 * out, 0.05 * w),
			"spine": Vector3(-0.38 - 0.16 * near - 0.02 * breath, 0.10 * out + 0.05 * w, j * 0.08), "chest": Vector3(-0.56 - 0.18 * near - 0.05 * breath, 0.16 * out, 0.08 * over),
			"neck": Vector3(0.10, 0, 0.16 * over + j * 0.10), "head": Vector3(0.45, 0, 0), "look": 1.0, "reach1": 0.92 * out, "tilt": over + 0.07 * w + j * 0.22,
			"clav0": _limb(0, 0, 0.42 + 0.05 * breath, 0.25), "clav1": _limb(1, 0, 0.42 + 0.05 * breath, 0.25 + 0.3 * out),
			"arm0": _limb(0, 0.85 + 0.06 * w, 0.20), "arm1": _limb(1, 0.85 + 0.3 * out + j * 0.1, 0.20),
			"fore0": _limb(0, 1.50 + 0.05 * breath), "fore1": _limb(1, 1.45 - 1.05 * out),
			"hand0": _limb(0, -0.95 + 0.10 * EntityAnim.drift(t, 1.9)), "hand1": _limb(1, -0.90 + 1.0 * out + grope * 0.5),
			"foot0": _foot(0, -0.17, 0.10), "foot1": _foot(1, 0.20, 0.11), "toe1": -0.12,
			"curl0": 0.45 + 0.30 * EntityAnim.drift(t, 4.6), "curl1": 0.62 - 0.55 * out + grope, "jaw": 0.05 + 0.035 * breath + 0.12 * near}


## You looked. He folds in on himself, and it comes up through him: the back
## arched, the arms wrenched away, the mouth giving way; it shakes him to the
## feet. Then he comes down, both hands out, and stamps: a foot, the other,
## harder and sooner each time, all of him giving at the knees. And he runs.
static func _scream(t: float) -> Dictionary:
	var coil := EntityAnim.key(t, [[0.0, 0.0], [0.08, 1.0], [0.11, 1.0], [0.20, 0.0]])
	var up := EntityAnim.key(t, [[0.09, 0.0], [0.22, 1.15], [0.40, 0.95], [1.45, 1.0], [2.15, 0.0]])
	var down := EntityAnim.key(t, [[1.45, 0.0], [2.25, 1.0]])
	var on := smoothstep(0.11, 0.20, t)
	var shake := on * (0.55 + 0.45 * sin(t * 6.5) * sin(t * 6.5)) * (sin(t * 47.0) + 0.7 * sin(t * 71.0 + 1.0)) * 0.6
	var rattle := on * sin(t * 59.0 + 2.0)
	# In the middle of it, his own head in his hands; and he throws them off.
	var hold := EntityAnim.key(t, [[0.50, 0.0], [0.82, 1.0], [1.30, 1.0], [1.48, 0.0]])
	var wide := up * (1.0 - hold)
	var writhe := sin(t * 5.6) * 0.24 * up
	var stamp := absf(sin(t * 5.2)) * up * 0.06
	var lift := [0.0, 0.0]
	var blow := 0.0
	for i in STAMPS.size():
		var at: float = STAMPS[i]
		var rise := minf(0.42, (at - float(STAMPS[i - 1])) * 0.8) if i > 0 else 0.42
		lift[i % 2] += EntityAnim.key(t, [[at - rise, 0.0], [at - 0.07, 1.0], [at, 0.0]])
		if t > at:
			blow = exp(-(t - at) * 8.0) * cos((t - at) * 16.0) * (0.5 + 0.5 * i / STAMPS.size())
	var lean: float = lift[1] - lift[0]
	var wind: float = lift[0] + lift[1]  # (gathering himself up for the next)
	var pant := sin(t * 9.0) * down
	var worse := smoothstep(2.5, 5.7, t)  # he can hardly be held
	var j := jolt(t * (1.0 + worse), 3.0) * down
	return {"hips": Vector3(0.02 * shake, 0.99 - 0.12 * coil + 0.05 * up - 0.13 * down - 0.16 * blow + 0.09 * wind, 0.10 * up + 0.14 * down), "pelvis": Vector3(0.10 * up - 0.14 * down, 0.03 * shake + 0.12 * lean, 0.03 * rattle + 0.10 * lean),
			"spine": Vector3(-0.22 - 0.45 * coil + 0.46 * wide - 0.12 * hold - 0.26 * down - 0.22 * blow + 0.16 * wind, writhe + 0.18 * lean + 0.05 * shake, 0.04 * rattle), "chest": Vector3(-0.25 - 0.40 * coil + 0.50 * wide - 0.20 * hold - 0.42 * down - 0.34 * blow + 0.30 * wind + 0.05 * pant, writhe * 0.8 + 0.05 * rattle - 0.16 * lean, writhe * 0.7 + 0.06 * shake),
			"neck": Vector3(-0.15 - 0.40 * coil + 0.22 * up + 0.05 * shake, 0, 0.10 * rattle), "head": Vector3(-0.1 - 0.5 * coil + 0.10 * up, 0, 0),
			"look": 0.55 + 0.45 * down - 0.55 * coil, "tilt": 0.20 * shake + 0.10 * rattle + (0.28 - 0.75 * lean) * down + 0.35 * j,
			"clav0": _limb(0, 0, 0.30 + 0.25 * coil + 0.10 * up, 0.5 * coil - 0.55 * up + 0.4 * down), "clav1": _limb(1, 0, 0.30 + 0.25 * coil + 0.10 * up, 0.5 * coil - 0.55 * up + 0.4 * down),
			"arm0": _limb(0, 0.25 + 0.55 * coil - 0.85 * wide + 2.15 * hold + 0.80 * down + 0.06 * shake - 0.95 * wind + 0.55 * blow + 0.4 * j, 0.10 + 0.95 * wide + 0.35 * hold + 0.25 * down + 0.30 * wind), "arm1": _limb(1, 0.25 + 0.55 * coil - 0.70 * wide + 2.05 * hold + 1.00 * down - 0.06 * shake - 0.55 * wind + 0.75 * blow - 0.4 * j, 0.10 + 0.80 * wide + 0.35 * hold + 0.25 * down + 0.30 * wind),
			"fore0": _limb(0, 0.40 + 1.30 * coil + 0.20 * wide + 1.75 * hold + 0.40 * down + 1.10 * wind - 0.35 * blow), "fore1": _limb(1, 0.40 + 1.30 * coil + 0.45 * wide + 1.85 * hold + 0.20 * down + 1.30 * wind - 0.20 * blow),
			"hand0": _limb(0, -0.20 - 0.75 * wide + 0.45 * hold + 0.12 * rattle), "hand1": _limb(1, -0.20 - 0.75 * wide + 0.45 * hold - 0.12 * rattle),
			"foot0": _foot(0, -0.15 - 0.10 * down, 0.12, stamp + 0.50 * lift[0]), "foot1": _foot(1, 0.16 + 0.12 * down, 0.12, 0.50 * lift[1]), "toe1": -0.3 * down,
			"curl0": 0.65 * coil + 0.15 + 0.10 * rattle + 0.35 * hold + (0.35 + 0.5 * wind - 0.4 * blow) * down, "curl1": 0.65 * coil + 0.15 - 0.10 * rattle + 0.35 * hold + 0.35 * down, "jaw": on * (0.92 + 0.08 * rattle - 0.15 * down - 0.45 * wind + 0.10 * pant)}


## After you: thrown forward from the hips, one arm out at you with the hand
## opening and shutting, the other left to flail; a long leg and a bad one;
## every stride wrenches the whole of him round. And the head does not move:
## it is on you.
static func _run(t: float, u: float) -> Dictionary:
	var a := u * TAU
	var burst := EntityAnim.key(t, [[0.0, 0.0], [0.12, 1.0], [0.38, 0.0]])
	var land := cos((u - RUN[1] * 0.5) * 2.0 * TAU)
	var claw := sin(a * 2.0 - 0.8)
	return {"hips": Vector3(-0.045 * sin(a), 0.905 - 0.062 * land - 0.03 * maxf(0.0, sin(a)), 0.0), "pelvis": Vector3(-0.20, -0.30 * cos(a), -0.10 * sin(a)),
			"spine": Vector3(-0.40 - 0.08 * land, 0.34 * cos(a - 0.3), 0.10 * sin(a - 0.3)), "chest": Vector3(-0.42 + 0.10 * cos(a * 2.0 - 0.9) + 0.30 * burst, 0.30 * cos(a - 0.6), 0.16 * sin(a - 0.6)),
			"neck": Vector3(0.12, 0, 0.10 * sin(a - 0.9)), "head": Vector3(0.6, 0, 0), "look": 1.0, "reach1": (0.80 + 0.18 * claw) * (1.0 - burst) * smoothstep(0.1, 0.5, t), "tilt": 0.24 + 0.16 * sin(a - 1.0) + 0.05 * sin(t * 33.0),
			"clav0": _limb(0, 0, 0.30, -0.45 * cos(a)), "clav1": _limb(1, 0, 0.35, 0.45),
			"arm0": _limb(0, -0.55 - 0.85 * cos(a - 0.4), 0.45 + 0.30 * sin(a)), "arm1": _limb(1, 2.15 + 0.26 * cos(a - 0.4) - 1.2 * burst, 0.10),
			"fore0": _limb(0, 0.65 + 0.55 * cos(a - 1.2)), "fore1": _limb(1, 0.42 + 0.30 * cos(a - 1.0)),
			"hand0": _limb(0, 0.10 + 0.85 * cos(a - 1.9), 0.2 * sin(a)), "hand1": _limb(1, -0.55 + 0.30 * claw),
			"foot0": _step(0, u, RUN, 0.44, 0.07), "foot1": _step(1, u + 0.47, RUN, 0.26, 0.11), "toe0": _toe(u), "toe1": _toe(u + 0.47),
			"curl0": 0.35 + 0.35 * cos(a - 2.4), "curl1": 0.42 + 0.42 * claw, "jaw": 0.70 + 0.16 * land + 0.05 * sin(t * 41.0)}


## The foot through a stride: pushes off on its toes, comes through hanging.
static func _toe(u: float) -> float:
	u = fposmod(u, 1.0)
	return EntityAnim.key(u, [[0.0, 0.25], [0.08, 0.0], [0.20, 0.0], [0.34, -0.85], [0.60, -0.95], [0.92, 0.30], [1.0, 0.25]])


## At a door: the fists, the shoulder, the forehead, no two the same.
static func _pound(t: float) -> Dictionary:
	const EVERY := 0.42
	var n := int(t / EVERY)
	var v := fposmod(t, EVERY) / EVERY
	var strike := EntityAnim.key(v, [[0.0, 1.0], [0.55, 0.0], [0.80, 0.0], [1.0, 1.0]])
	var kick := exp(-v * 9.0) * cos(v * 30.0)
	var kind: int = [0, 1, 0, 2, 1, 0, 2, 2][n % 8]
	var left := strike if kind != 1 else 0.35
	var right := strike if kind != 0 else 0.35
	var both := 1.0 if kind == 2 else 0.35
	return {"hips": Vector3(0.0, 0.99 - 0.05 * strike, 0.12 - 0.13 * strike * both), "pelvis": Vector3(-0.08, 0.16 * (left - right), 0),
			"spine": Vector3(-0.05 - 0.32 * strike * both, 0.22 * (left - right), 0.05 * kick), "chest": Vector3(0.06 - 0.42 * strike * both + 0.08 * kick, 0.25 * (left - right), 0),
			"neck": Vector3(0.05 - 0.50 * strike * both, 0, 0.10 * kick), "head": Vector3(0.10 - 0.25 * strike * both, 0.18 * (right - left), 0.24 * sin(t * 2.6) + 0.10 * kick),
			"clav0": _limb(0, 0, 0.75 - 0.35 * left, 0.2), "clav1": _limb(1, 0, 0.75 - 0.35 * right, 0.2),
			"arm0": _limb(0, 2.65 - 1.05 * left, 0.22), "arm1": _limb(1, 2.65 - 1.05 * right, 0.22), "fore0": _limb(0, 1.05 - 0.70 * left), "fore1": _limb(1, 1.05 - 0.70 * right),
			"hand0": _limb(0, -0.55 + 0.35 * left + 0.2 * kick), "hand1": _limb(1, -0.55 + 0.35 * right + 0.2 * kick), "foot0": _foot(0, -0.20, 0.11), "foot1": _foot(1, 0.26, 0.12), "toe1": -0.45,
			"curl0": 0.75 - 0.45 * left, "curl1": 0.75 - 0.45 * right, "jaw": 0.35 + 0.35 * strike}


## On you: the arms round both sides of the picture, and they close.
static func _lunge(t: float) -> Dictionary:
	var on := EntityAnim.key(t, [[0.0, 0.0], [0.15, 1.1], [0.30, 1.0]])
	var shake := sin(t * 43.0) * 0.05
	return {"hips": Vector3(0, 0.98, 0.05), "spine": Vector3(-0.15 - 0.20 * on, 0, shake), "chest": Vector3(-0.15 - 0.30 * on, shake, 0), "neck": Vector3(0.05, 0, 0), "head": Vector3(0.35, 0, shake),
			"clav0": _limb(0, 0, 0.35, 0.6 * on), "clav1": _limb(1, 0, 0.35, 0.6 * on),
			"arm0": _limb(0, 0.5 + 1.05 * on + shake, 0.85 - 0.35 * on), "arm1": _limb(1, 0.5 + 1.05 * on - shake, 0.85 - 0.35 * on),
			"fore0": _limb(0, 0.95 - 0.25 * on, -0.45 * on), "fore1": _limb(1, 0.95 - 0.25 * on, -0.45 * on), "hand0": _limb(0, 0.25 * on), "hand1": _limb(1, 0.25 * on),
			"foot0": _foot(0, -0.30), "foot1": _foot(1, 0.34), "toe1": -0.4, "curl0": 0.10 + 0.55 * on + shake, "curl1": 0.10 + 0.55 * on - shake, "jaw": 0.9 * on}


## Filmed: he shrinks, a child told off. The body goes round first, in small
## steps, the arms held to his sides; the head goes last, off you.
static func _obey(t: float) -> Dictionary:
	var small := smoothstep(0.0, 0.25, t)
	var a := t * 1.8 * TAU
	return {"hips": Vector3(0.03 * sin(a), 1.0 - 0.03 * small, 0.04), "pelvis": Vector3(-0.05, 0, 0.05 * sin(a)), "spine": Vector3(-0.22 * small, 0, -0.05 * sin(a - 0.3)),
			"chest": Vector3(-0.42 * small, 0, 0), "neck": Vector3(-0.35 * small, 0, 0), "head": Vector3(-0.35, 0, 0), "look": 1.0 - smoothstep(0.25, 0.65, t), "tilt": 0.35 * (1.0 - small),
			"clav0": _limb(0, 0, 0.55 * small, 0.35), "clav1": _limb(1, 0, 0.55 * small, 0.35), "arm0": _limb(0, 0.10, -0.02), "arm1": _limb(1, 0.10, -0.02), "fore0": _limb(0, 0.35), "fore1": _limb(1, 0.35),
			"hand0": _limb(0, 0.2), "hand1": _limb(1, 0.2), "foot0": _foot(0, 0.03, 0.08, 0.05 * maxf(0.0, sin(a))), "foot1": _foot(1, -0.02, 0.08, 0.05 * maxf(0.0, -sin(a))),
			"curl0": 0.85, "curl1": 0.85, "jaw": 0.0}
