class_name PlayerAvatar
extends Node3D
## The body the other players see: one of the four people Canal 9 sent in
## (by player colour), modelled in Blender (tools/gen_crew_3d.py). Grown-up
## proportions, each one a caricature: the camera operator (a belly, a tiny
## cap, a big nose), the sound technician (a beanpole with huge glasses),
## the reporter (a chin, a TV smile that will not go away, a toupee) and
## the intern (a jacket four sizes too big, braces).
## The joke is how they are, never what happens to them: near the entity
## the four of them are plainly terrified.
## The body is skinned to a skeleton whose joints rest at zero rotation;
## the animation turns plain pivots (one per bone, the gear hangs from
## them) and copies them over. The face is shape keys (talk, fear, blink
## and a quirk of each one's own); the eyes are apart, so they look about.

## Your own body's layer (left out of your camera).
const SELF_LAYER := 16  # visual layer 5
## The neck of the local body from the eye (metres): behind it, more so
## looking down (the head goes forward), and never closer than this under it.
const SELF_BACK := 0.14
const SELF_BACK_DOWN := 0.21
const SELF_UNDER := 0.15
const HAND_GRIP := 0.085  # from the wrist to what the hand holds

## How each one moves. stride: leg swing; pace: steps per metre; sway: hips
## side to side; lean: chest (+ back); neck: the head pokes forward.
const GAIT := [
	{"stride": 0.5, "pace": 1.05, "sway": 0.085, "lean": 0.07, "neck": 0.0, "arms": 0.7},
	{"stride": 0.62, "pace": 0.85, "sway": 0.02, "lean": -0.1, "neck": 0.16, "arms": 0.5},
	{"stride": 0.6, "pace": 0.95, "sway": 0.03, "lean": 0.09, "neck": 0.0, "arms": 1.15},
	{"stride": 0.52, "pace": 1.3, "sway": 0.035, "lean": -0.05, "neck": 0.05, "arms": 0.9},
]

var tint := Color(0.85, 0.45, 0.15)
## Hidden while someone watches through this player's eyes (spectating).
var hidden_for_view := false
## The local player's own body (set_self_view), and the height of its eye.
var _self := false
var self_eye := 1.45
## Hidden under a bed or a table: lying face down, the head at the opening.
var lying := false
## ...its feet this far back from the body's position (into the furniture).
var lie_back := 0.7
## Being taken: the death animation is playing (see play_death).
var dying := false
var _death_t := 0.0
var _death_from := Vector3.ZERO
var _death_to := Vector3.ZERO
var _rng := RandomNumberGenerator.new()
var _who := 0
var _skeleton: Skeleton3D
var _joints: Array[Node3D] = []  # one per bone, in the skeleton's order
var _meshes := {}  # name -> MeshInstance3D (Body, Arms, Shins, Face, EyeL, EyeR, Loose)
var _hips: Node3D
var _chest: Node3D
var _head: Node3D
var _arm_r: Node3D
var _arm_l: Node3D
var _fore_r: Node3D
var _fore_l: Node3D
var _hand_r: Node3D
var _hand_l: Node3D
var _leg_r: Node3D
var _leg_l: Node3D
var _shin_r: Node3D
var _shin_l: Node3D
var _hip_height := 0.9
var _neck_height := 1.3
var _tally: MeshInstance3D
var _cam: Node3D
var _light: Node3D
var _phase := 0.0
var _t := 0.0


func _ready() -> void:
	_who = person()
	var model := (load("res://assets/models/crew_%d.glb" % _who) as PackedScene).instantiate() as Node3D
	add_child(model)
	_skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	for i in _skeleton.get_bone_count():
		var up := _skeleton.get_bone_parent(i)
		_joints.append(_pivot(self if up < 0 else _joints[up], _skeleton.get_bone_rest(i).origin))
	_hips = _joint("Hips")
	_chest = _joint("Chest")
	_head = _joint("Head")
	_arm_l = _joint("ArmL")
	_arm_r = _joint("ArmR")
	_fore_l = _joint("ForeL")
	_fore_r = _joint("ForeR")
	_hand_l = _joint("HandL")
	_hand_r = _joint("HandR")
	_leg_l = _joint("LegL")
	_leg_r = _joint("LegR")
	_shin_l = _joint("ShinL")
	_shin_r = _joint("ShinR")
	_hip_height = _hips.position.y
	_neck_height = _hip_height + _chest.position.y + _head.position.y

	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		var part := String(mi.name)
		_meshes[part] = mi
		mi.material_override = _material(_who, "eyes" if part.begins_with("Eye") else "body" if part in ["Body", "Arms", "Shins"] else "head")
		# Only the big parts cast shadows: every caster is re-drawn in each
		# shadow pass (flashlights, nearby lamps).
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if part in ["Body", "Arms", "Shins", "Face"] else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# The head and what is on it follow the neck; the intern's card, the chest.
	for part: String in ["Face", "EyeL", "EyeR", "Loose"]:
		if _meshes.has(part):
			_hang(_meshes[part], _chest if part == "Loose" and _who == 3 else _head)
	if _meshes.has("Loose"):
		_loose = _meshes["Loose"]
		_loose_rest = _loose.position
	_add_patch(model)

	_cam = GearModels.camcorder()
	_hand_r.add_child(_cam)
	_tally = _cam.get_node("Tally")
	_light = GearModels.flashlight()
	_hand_l.add_child(_light)
	for m in GearModels.meshes(_cam) + GearModels.meshes(_light):
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_quirk_in = _rng.randf_range(4.0, 14.0)
	_pose_arms(0.0, 0.0, 0.0, 0.0)
	_pose_skeleton()


## Feet to the top of the head, lying down with the chin up (metres).
func lying_length() -> float:
	return _neck_height + 0.07


## Which of the four this is (by the player's colour).
func person() -> int:
	var best := 0
	var best_d := INF
	for i in Net.COLORS.size():
		var c: Color = Net.COLORS[i]
		var d := Vector3(c.r - tint.r, c.g - tint.g, c.b - tint.b).length()
		if d < best_d:
			best_d = d
			best = i
	return best


func _joint(bone: String) -> Node3D:
	return _joints[_skeleton.find_bone(bone)]


func _pivot(parent: Node3D, pos: Vector3) -> Node3D:
	var n := Node3D.new()
	n.position = pos
	parent.add_child(n)
	return n


## Moves a piece of the model onto a joint, staying where it is.
func _hang(mi: Node3D, joint: Node3D) -> void:
	var at := mi.position
	var node := joint
	while node != self:
		at -= node.position
		node = node.get_parent() as Node3D
	mi.owner = null
	mi.get_parent().remove_child(mi)
	joint.add_child(mi)
	mi.position = at


## The CANAL 9 patch, on the battery pack.
func _add_patch(model: Node3D) -> void:
	var patch := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(0.15, 0.075)
	patch.mesh = quad
	patch.material_override = _material(0, "patch")
	patch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	model.add_child(patch)
	patch.position = (model.find_child("Patch", true, false) as Node3D).position
	_hang(patch, _chest)
	_meshes["Patch"] = patch


static var _mats := {}


static func _material(who: int, kind: String) -> StandardMaterial3D:
	var key := kind if kind in ["eyes", "patch"] else "%d_%s" % [who, kind]
	if _mats.has(key):
		return _mats[key]
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://assets/textures/crew_%s.png" % key) as Texture2D
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	m.roughness = 0.9
	if kind == "eyes":
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		m.roughness = 0.25  # wet: they catch the light
	elif kind != "patch":
		m.cull_mode = BaseMaterial3D.CULL_DISABLED  # (collars and hair are single sheets)
	if kind == "body":
		m.normal_enabled = true
		m.normal_texture = load("res://assets/textures/crew_%s_n.png" % key) as Texture2D
	_mats[key] = m
	return m


## The skeleton takes the pose of the joints.
func _pose_skeleton() -> void:
	for i in _joints.size():
		_skeleton.set_bone_pose_rotation(i, _joints[i].quaternion)
	_skeleton.set_bone_pose_position(0, _hips.position)


func set_has_light(on: bool) -> void:
	_light.visible = on


func set_has_camera(on: bool) -> void:
	_cam.visible = on


## Where the flashlight points from (for the beam while being taken).
func light_transform() -> Transform3D:
	return _light.global_transform * Transform3D(Basis(), Vector3(0, 0, -0.12))


## Taken by the entity, seen by the others: they are lifted off the floor,
## shaken like a doll by something that (without a camera) is not there,
## then slammed to the floor at its feet. ~2.6 s, then the body is handed
## over to a Corpse lying right there (Run._leave_corpse).
func play_death(toward: Vector3) -> void:
	dying = true
	_death_t = 0.0
	_death_from = global_position
	var to := toward - global_position
	to.y = 0.0
	_death_to = global_position + (to.normalized() if to.length() > 0.1 else -global_transform.basis.z) * 1.4


func _process(delta: float) -> void:
	_update_face(delta)
	_update_loose(delta)
	if not dying:
		return
	_death_t += delta
	var t := _death_t
	var shake := clampf(t / 0.3, 0.0, 1.0) * (1.0 if t < 1.9 else 0.4)
	# Lifted: up off the floor, the feet dangling.
	var lift := smoothstep(0.0, 1.1, t) * 0.75
	var pos := _death_from + Vector3.UP * lift
	if t > 1.9:  # thrown down at its feet
		var k := smoothstep(1.9, 2.25, t)
		pos = pos.lerp(_death_to + Vector3.UP * 0.1, k)
		rotation.x = lerpf(0.0, -PI / 2, k)
	global_position = pos
	_chest.rotation = Vector3(_rng.randf_range(-0.6, 0.6), _rng.randf_range(-0.5, 0.5), _rng.randf_range(-0.5, 0.5)) * shake
	_head.rotation = Vector3(_rng.randf_range(-0.9, 0.5) - 0.6 * shake, _rng.randf_range(-0.8, 0.8), _rng.randf_range(-0.6, 0.6)) * shake
	for arm in [_arm_r, _arm_l]:
		arm.rotation = Vector3(_rng.randf_range(-1.0, 2.6), 0.0, _rng.randf_range(-1.2, 1.2)) * shake
	_fore_l.rotation.x = _rng.randf_range(-0.5, 1.8) * shake
	_fore_r.rotation.x = _rng.randf_range(-0.5, 1.8) * shake
	for leg in [_leg_l, _leg_r]:
		leg.rotation.x = _rng.randf_range(-0.6, 0.9) * shake
	_shin_l.rotation.x = -_rng.randf_range(0.0, 1.4) * shake
	_shin_r.rotation.x = -_rng.randf_range(0.0, 1.4) * shake
	_pose_skeleton()
	if t > 2.6:
		dying = false
		visible = false


## Limp, for a body on the floor: limbs at odd angles, the head turned.
func pose_dead(rng: RandomNumberGenerator) -> void:
	_fear = 1.0
	_dead = true
	_hips.position.y = _hip_height
	_chest.rotation = Vector3(rng.randf_range(-0.2, 0.3), 0.0, rng.randf_range(-0.2, 0.2))
	_head.rotation = Vector3(rng.randf_range(-0.6, 0.4), rng.randf_range(-1.1, 1.1), rng.randf_range(-0.5, 0.5))
	_arm_r.rotation = Vector3(rng.randf_range(-0.5, 2.8), 0.0, rng.randf_range(-1.5, 0.3))
	_arm_l.rotation = Vector3(rng.randf_range(-0.5, 2.8), 0.0, rng.randf_range(-0.3, 1.5))
	_fore_r.rotation.x = rng.randf_range(0.0, 1.5)
	_fore_l.rotation.x = rng.randf_range(0.0, 1.5)
	_leg_l.rotation.x = rng.randf_range(-0.3, 0.9)
	_leg_r.rotation.x = rng.randf_range(-0.3, 0.9)
	_shin_l.rotation.x = -rng.randf_range(0.0, 1.2)
	_shin_r.rotation.x = -rng.randf_range(0.0, 1.2)
	_pose_skeleton()


func show_body(on: bool) -> void:
	hidden_for_view = not on


## Your own body, for you (see inside).
func set_self_view() -> void:
	# Your own body, seen from inside it: the shins and the boots
	# when you look down, and its shadow. Not the head (the eye is in it)
	# nor the arms (the first-person hands are drawn instead): those go on
	# the layer your camera leaves out (the TV's camera still films them).
	# Set back a little, so the chest is in front of the eye, not around it.
	for part: Node3D in [_head, _arm_l, _arm_r]:
		for m in GearModels.meshes(part):
			m.layers = SELF_LAYER
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var arms: MeshInstance3D = _meshes["Arms"]
	arms.layers = SELF_LAYER
	arms.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# The rest down to the knees too (the eye sits right over it: from up
	# here it would only be a big shape over your feet), but its shadow stays.
	for part: String in ["Patch"]:
		(_meshes[part] as MeshInstance3D).layers = SELF_LAYER
	if _who == 3:
		_loose.layers = SELF_LAYER
	_self = true


## speed: horizontal m/s; pitch: where the head looks (radians, + up);
## raise: camcorder 0 lowered .. 1 at the eye.
## crouch: 0 standing .. 1 crouched (knees bent, hips low, leaning in).
func animate(delta: float, speed: float, pitch: float, raise: float, filming: bool, crouch := 0.0) -> void:
	_t += delta
	if lying and not _self:
		# Flat on the floor, face down, the head towards the opening (the
		# body goes back into the furniture), arms in front.
		rotation.x = -PI / 2
		position = Vector3(0.0, 0.13, lie_back)
		speed = 0.0
		crouch = 0.0
	elif rotation.x != 0.0 and not dying and not _self:
		rotation.x = 0.0
		position = Vector3.ZERO
	var gait: Dictionary = GAIT[_who]
	var walk := clampf(speed / 3.0, 0.0, 1.0)
	var run := clampf((speed - 2.6) / 1.4, 0.0, 1.0)
	var f := smoothstep(0.0, 1.0, _fear_shown)
	_phase += delta * (4.0 + speed * 2.2) * float(gait.pace) * (1.0 if walk > 0.05 else 0.0)
	var swing := sin(_phase) * float(gait.stride) * walk * (1.0 + 0.25 * run)
	var c := smoothstep(0.0, 1.0, crouch)
	_leg_l.rotation.x = swing * (1.0 - c * 0.5) + 1.25 * c
	_leg_r.rotation.x = -swing * (1.0 - c * 0.5) + 1.25 * c
	# The foot lifts as the leg comes forward.
	_shin_l.rotation.x = -1.85 * c - maxf(0.0, cos(_phase)) * (0.55 + 0.35 * run) * walk
	_shin_r.rotation.x = -1.85 * c - maxf(0.0, -cos(_phase)) * (0.55 + 0.35 * run) * walk
	# Frightened, the knees knock (the intern's most of all).
	var knock := f * (1.0 - walk) * (1.0 - c) * (0.09 if _who == 3 else 0.03)
	var shiver := sin(_t * 31.0) * 0.35
	_leg_l.rotation.z = knock * (1.0 + shiver)
	_leg_r.rotation.z = -knock * (1.0 - shiver)
	_hips.position.y = _hip_height * lerpf(1.0, 0.52, c) - absf(cos(_phase)) * 0.03 * walk
	_hips.rotation.z = sin(_phase) * float(gait.sway) * walk
	_hips.rotation.y = swing * 0.12
	var breath := sin(_t * lerpf(1.6, 5.0, f)) * lerpf(0.012, 0.022, f)
	_chest.rotation = Vector3(float(gait.lean) * (1.0 - f) - 0.08 * walk - 0.12 * run - 0.15 * raise - 0.35 * c - 0.08 * f + breath,
			-swing * 0.2, -_hips.rotation.z * 0.8)
	var k := smoothstep(0.0, 1.0, raise)
	# The head looks where they look; it shakes with fear, and the sound
	# technician's goes back and forth like a hen's.
	var peck := sin(_phase * 2.0) * 0.07 * walk if _who == 1 else 0.0
	_head.rotation = Vector3(clampf(pitch, -0.9, 0.9) * 0.7 - float(gait.neck) * 0.4 + peck + _nod, sin(_t * 37.0) * 0.022 * f, _tilt + sin(_t * 29.0) * 0.016 * f)
	_pose_arms(swing * float(gait.arms), pitch, k, f)
	_tally.visible = filming and fmod(_t, 1.0) < 0.6
	if lying:
		# The face up to look out, the arms stretched out in front, the
		# chest flat.
		_hips.rotation = Vector3.ZERO
		_chest.rotation = Vector3.ZERO
		_leg_l.rotation.z = 0.0
		_leg_r.rotation.z = 0.0
		_head.rotation.x = 1.2 + clampf(pitch, -0.4, 0.4) * 0.5
		# Elbows out to the sides on the floor, hands under the chin.
		_reach(_arm_l, _fore_l, _hand_l, _head.position + Vector3(-0.1, 0.1, -0.07), Vector3(-1.0, 0.2, 0.0))
		_reach(_arm_r, _fore_r, _hand_r, _head.position + Vector3(0.12, 0.1, -0.07), Vector3(1.0, 0.2, 0.0))
		_hold(_cam, _arm_r, _fore_r, _hand_r, Basis(Vector3.RIGHT, PI / 2), Vector3(-0.07, 0.0, 0.0))
		_hold(_light, _arm_l, _fore_l, _hand_l, Basis(Vector3.RIGHT, PI / 2), Vector3.ZERO)
	if _self:
		_under_the_eye(pitch)
	_pose_skeleton()


## Your own body hangs from your eye: wherever the pose leaves the neck, it
## goes behind and under it, so you look down your chest and never into it.
func _under_the_eye(pitch: float) -> void:
	var neck := _hips.transform * (_chest.transform * _head.position)
	var back := lerpf(SELF_BACK, SELF_BACK_DOWN, smoothstep(0.3, 1.2, -pitch))
	position = Vector3(-neck.x, minf(0.0, self_eye - SELF_UNDER - neck.y), back - neck.z)


## The arms. Right: swings, or lifts the camcorder to the eye (k = 1).
## Left: the elbow bent, the flashlight held in front, aimed roughly where
## they look; it sways with the walk. The gear always points where the head
## points, whatever the arm does.
func _pose_arms(swing: float, pitch: float, k: float, f: float) -> void:
	var level := _chest.basis.inverse()
	var shake := Vector3(sin(_t * 33.0), sin(_t * 41.0 + 1.0), sin(_t * 27.0 + 2.0)) * 0.03 * f
	_arm_r.rotation = Vector3(-swing * 0.8 + 0.1, 0.0, 0.06)
	_fore_r.rotation = Vector3(0.45 + absf(swing) * 0.4, 0.0, 0.0)
	if k > 0.0:
		var rest := _arm_r.quaternion
		var bent := _fore_r.rotation.x
		# The viewfinder at the right eye, the hand on the side of the camcorder.
		var eye := (_meshes["EyeR"] as MeshInstance3D).position
		var grip := _head.position + _head.basis * (eye + Vector3(0.1, 0.015, -0.115))
		_reach(_arm_r, _fore_r, _hand_r, grip, Vector3(0.75, -1.0, 0.1))
		_arm_r.quaternion = rest.slerp(_arm_r.quaternion, k)
		_fore_r.rotation.x = lerpf(bent, _fore_r.rotation.x, k)
	_hold(_cam, _arm_r, _fore_r, _hand_r, level * Basis(Vector3.RIGHT, pitch * 0.7 * k), Vector3(-0.07, 0.0, 0.0))
	_arm_l.rotation = Vector3(0.35 + pitch * 0.45 + swing * 0.25 + shake.x, 0.0, -0.1 + shake.z)
	_fore_l.rotation = Vector3(0.95 + pitch * 0.35 + shake.y, 0.0, 0.0)
	_hold(_light, _arm_l, _fore_l, _hand_l, level * Basis(Vector3.RIGHT, pitch), Vector3.ZERO)


## Two-bone reach: the hand's grip to `target` (from the chest joint), the
## elbow towards `pole`.
func _reach(arm: Node3D, fore: Node3D, hand: Node3D, target: Vector3, pole: Vector3) -> void:
	var to := target - arm.position
	var a := fore.position.length()
	var b := hand.position.length() + HAND_GRIP
	var d := clampf(to.length(), absf(a - b) + 0.01, a + b - 0.005)
	var dir := to.normalized()
	var out := (pole - dir * pole.dot(dir)).normalized()
	var angle := acos(clampf((a * a + d * d - b * b) / (2.0 * a * d), -1.0, 1.0))
	var upper := dir * cos(angle) + out * sin(angle)
	var lower := (dir * d - upper * a).normalized()
	var z := -(lower - upper * lower.dot(upper)).normalized()
	arm.basis = Basis((-upper).cross(z), -upper, z)
	fore.rotation = Vector3(upper.angle_to(lower), 0.0, 0.0)


## The gear in the fist: turned to `aim` (in the chest's space), the wrist
## giving half way. `side`: the gear's middle from the hand.
func _hold(gear: Node3D, arm: Node3D, fore: Node3D, hand: Node3D, aim: Basis, side: Vector3) -> void:
	var turn := (arm.basis * fore.basis).inverse() * aim
	hand.quaternion = Quaternion.IDENTITY.slerp(turn.get_rotation_quaternion(), 0.45)
	gear.basis = hand.basis.inverse() * turn
	gear.position = Vector3(0.0, -HAND_GRIP, 0.0) + gear.basis * side


## 0 calm-ish (worried) .. 1 terrified.
func set_fear(f: float) -> void:
	_fear = f


## How loud they are speaking into the mic right now (0..1): the mouth.
func set_voice(level: float) -> void:
	_voice_level = level


# --- the face -------------------------------------------------------------------
# Shape keys: "fear" (brows up, eyes like plates, the pupils small), "talk"
# follows how loud they speak into the mic, "blink", and now and then, when
# nothing is wrong, a "quirk": the operator yawns, the technician is not
# convinced, the reporter smiles at a camera that is not there and the
# intern shows every tooth he has. Only looks, made up on each machine.

const QUIRK_TIME := [2.6, 2.2, 1.7, 1.9]

var _fear := 0.0
var _fear_shown := 0.0
var _dead := false
var _voice_level := 0.0
var _mouth_open := 0.0
var _blink_in := 3.0
var _blink_left := 0.0
var _look := Vector2.ZERO
var _look_to := Vector2.ZERO
var _look_in := 1.0
var _quirk_in := 8.0
var _quirk_t := -1.0
var _tilt := 0.0
var _nod := 0.0


func _update_face(delta: float) -> void:
	var before := _fear_shown
	_fear_shown = move_toward(_fear_shown, _fear, delta * 3.0)
	if _who == 2 and before < 0.35 and _fear_shown >= 0.35:
		_hop_speed = 1.1  # the toupee leaves without him
	var f := smoothstep(0.0, 1.0, _fear_shown)
	# Glances: now and then the eyes dart somewhere (quicker when afraid).
	_look_in -= delta
	if _look_in <= 0.0:
		_look_in = _rng.randf_range(0.6, 2.5) * (1.0 - 0.6 * f)
		_look_to = Vector2(_rng.randf_range(-1.0, 1.0), _rng.randf_range(-0.6, 0.5))
	_look = _look.lerp(_look_to, minf(1.0, delta * 14.0))
	_blink_in -= delta
	if _blink_in <= 0.0:
		_blink_in = _rng.randf_range(2.0, 5.5)
		_blink_left = 0.12 if _who != 0 else 0.3  # (the operator could fall asleep)
	_blink_left -= delta
	# The mouth: what they say into the mic opens it.
	_mouth_open = move_toward(_mouth_open, clampf(_voice_level * 2.2, 0.0, 1.0), delta * 12.0)
	# The quirk: only calm and quiet.
	var quirk := 0.0
	if _quirk_t >= 0.0:
		_quirk_t += delta
		var length: float = QUIRK_TIME[_who]
		quirk = smoothstep(0.0, 0.3, _quirk_t) * (1.0 - smoothstep(length - 0.35, length, _quirk_t))
		if _quirk_t >= length or f > 0.3:
			_quirk_t = -1.0
			_quirk_in = _rng.randf_range(9.0, 24.0)
	elif not _dead and f < 0.1:
		_quirk_in -= delta
		if _quirk_in <= 0.0:
			_quirk_t = 0.0
	quirk *= (1.0 - f) * (1.0 - _mouth_open)
	_tilt = quirk * [0.0, 0.2, -0.12, 0.0][_who]
	_nod = quirk * [0.28, -0.06, 0.05, 0.0][_who]
	var closed := _blink_left > 0.0 and f < 0.8 and quirk < 0.2
	var head: MeshInstance3D = _meshes["Face"]
	_shape(head, "fear", f)
	_shape(head, "talk", _mouth_open * (1.0 - 0.6 * f))
	_shape(head, "blink", (1.0 if closed else 0.0) * (1.0 - f))
	_shape(head, "quirk", quirk)
	for part: String in ["EyeL", "EyeR"]:
		var eye: MeshInstance3D = _meshes[part]
		_shape(eye, "fear", f)
		eye.rotation = Vector3(_look.y * 0.2, -_look.x * 0.36, 0.0) * (1.0 if not _dead else 0.0)


static func _shape(mi: MeshInstance3D, shape: String, value: float) -> void:
	mi.set_blend_shape_value(mi.find_blend_shape_by_name(shape), value)


# --- the piece that goes its own way ----------------------------------------------
# The technician's ponytail and the intern's card swing behind the movement
# (a damped spring); the reporter's toupee jumps when he is scared, stays
# up while it lasts and comes down more or less where it was.

var _loose: MeshInstance3D
var _loose_rest := Vector3.ZERO
var _loose_was := Vector3.ZERO
var _loose_speed := Vector3.ZERO
var _swing := Vector2.ZERO        # about x and z
var _swing_speed := Vector2.ZERO
var _hop := 0.0
var _hop_speed := 0.0


func _update_loose(delta: float) -> void:
	if _loose == null or delta <= 0.0:
		return
	var parent := _loose.get_parent() as Node3D
	delta = minf(delta, 0.05)
	var at := parent.global_transform * _loose_rest
	var speed := (at - _loose_was) / delta
	if at.distance_to(_loose_was) > 1.0:  # placed somewhere else
		speed = Vector3.ZERO
		_loose_speed = Vector3.ZERO
	_loose_was = at
	var push := parent.global_basis.inverse() * (speed - _loose_speed)
	_loose_speed = speed
	_swing_speed += Vector2(push.z, -push.x) * (3.0 if _who != 2 else 0.8)
	_swing_speed += (-_swing * 90.0 - _swing_speed * 7.0) * delta
	_swing = (_swing + _swing_speed * delta).clampf(-0.9, 0.9)
	var turn := Vector3(_swing.x, 0.0, _swing.y)
	if _who == 3:
		turn.x = maxf(turn.x, -0.05)  # (never into the chest)
	elif _who == 2:
		_hop_speed -= 6.0 * delta
		_hop = maxf(0.0, _hop + _hop_speed * delta)
		if _hop == 0.0:
			_hop_speed = 0.0
		var f := smoothstep(0.2, 1.0, _fear_shown)
		# Hinged at the back, like a lid.
		turn += Vector3(0.38 * f + _hop * 1.5, 0.0, 0.1 * f + (0.35 if _dead else 0.0))
	var pivot := Vector3(0.0, 0.0, 0.1) if _who == 2 else Vector3.ZERO
	var b := Basis.from_euler(turn)
	_loose.transform = Transform3D(b, _loose_rest + pivot - b * pivot + Vector3.UP * _hop)
