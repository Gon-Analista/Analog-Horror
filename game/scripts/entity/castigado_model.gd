class_name CastigadoModel
extends Node3D
## El Castigado in 3D: the pupil stood facing the wall one morning of 1989
## whom nobody told he could turn round. Modelled in Blender
## (tools/gen_castigado_3d.py -> castigado.glb): 2.3 m and thin as a coat
## stand, in the striped smock he wore at seven; the back of his head is
## what you see of him. His face was worn flat against the plaster: two
## round eyes with no lids, a crack for a mouth, and the crack opens down
## to his chest ("jaw", a joint like the others).
## Facing -Z, feet at y = 0. The joints (LooseRig) are moved by hand each
## frame: against his wall, rocking; behind you, dead still, his head laid
## over; the scream; the run, the arms trailing behind him; beating a door.

const MODEL := "res://assets/models/castigado.glb"
enum Pose { WALL, LURK, SCREAM, RUN, POUND, LUNGE }

const HEIGHT := 2.3
const STRIDE := 2.9  # metres a whole running cycle covers
const HIPS := 1.12

const PARENTS := {"spine": "hips", "neck": "spine", "head": "neck", "jaw": "head", "thigh": "hips", "shin": "thigh", "foot": "shin",
		"arm": "spine", "fore": "arm", "hand": "fore"}

static var _mats := {}

var _rig: LooseRig
var _joints := {}
var _phase := 0.0
var _t := 0.0
var _rng := RandomNumberGenerator.new()
var _twitch := Vector3.ZERO
var _twitch_in := 1.0
var pose := Pose.WALL
var speed := 0.0
var _lens_light: OmniLight3D


func _ready() -> void:
	_rng.randomize()
	var scene := (load(MODEL) as PackedScene).instantiate() as Node3D
	add_child(scene)
	_rig = LooseRig.new(scene, self, _parent_of)
	_joints = _rig.joints
	for m: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		m.material_override = material("face" if m.name == "Face" else "body")


## Every frame: the pose, how fast he moves, the time step.
func drive(p_pose: int, p_speed: float, delta: float) -> void:
	pose = p_pose as Pose
	speed = p_speed
	_t += delta
	_phase = fmod(_phase + p_speed * delta / STRIDE, 1.0)
	_twitch_in -= delta
	if _twitch_in <= 0.0:
		_twitch_in = _rng.randf_range(0.6, 3.0)
		_twitch = Vector3(_rng.randf_range(-5, 5), _rng.randf_range(-8, 8), _rng.randf_range(-7, 7))
	_animate(delta)


## The same frame for a copy (the replay): phase as recorded.
func set_frame(p_pose: int, p_speed: float, p_phase: float) -> void:
	pose = p_pose as Pose
	speed = p_speed
	_phase = p_phase
	_animate(1.0)


func phase() -> float:
	return _phase


static func material(part: String) -> StandardMaterial3D:
	if not _mats.has(part):
		var m := StandardMaterial3D.new()
		m.albedo_texture = load("res://assets/textures/castigado_%s.png" % part) as Texture2D
		m.normal_enabled = true
		m.normal_texture = load("res://assets/textures/castigado_%s_n.png" % part) as Texture2D
		m.normal_scale = 1.2
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
		m.roughness = 0.85
		m.metallic_specular = 0.3
		if part == "face":
			# The whites of his eyes, a little, in the dark.
			m.emission_enabled = true
			m.emission = Color.BLACK
			m.emission_texture = load("res://assets/textures/castigado_face_e.png") as Texture2D
			m.emission_energy_multiplier = 0.32
		_mats[part] = m
	return _mats[part]


static func _parent_of(bone: String) -> String:
	var p := bone.split("_")
	var parent: String = PARENTS.get(p[0], "")
	return parent + "_" + p[1] if parent in ["thigh", "shin", "arm", "fore"] else parent


## Angles in degrees for this frame, eased in.
func _animate(delta: float) -> void:
	var k := clampf(delta * 10.0, 0.0, 1.0)
	var s := sin(_phase * TAU)
	var c := cos(_phase * TAU)
	var t := {}
	var drop := 0.0
	var forward := 0.0
	match pose:
		Pose.WALL:
			# His forehead on the plaster, rocking so little that you doubt it.
			var rock := sin(_t * 1.1) * 1.2
			t = {"spine": Vector3(-5 + rock, 0, 0), "neck": Vector3(-14, 0, 0), "head": Vector3(-12 - rock, 0, 3),
					"arm_l": Vector3(0, 0, -2), "arm_r": Vector3(0, 0, 2), "hand_l": Vector3(8, 0, 0), "hand_r": Vector3(8, 0, 0)}
		Pose.LURK:
			# Behind you: all of him still but his head, laid over to see you
			# better, and one hand on its way.
			var breath := sin(_t * 2.0)
			t = {"spine": Vector3(-7 - breath, 0, 2), "neck": Vector3(-16, 0, 12), "head": Vector3(14, 0, 24) + _twitch * 0.5,
					"arm_l": Vector3(4, 0, -4), "fore_l": Vector3(14, 0, 0), "arm_r": Vector3(24 + breath * 2.0, 0, 3), "fore_r": Vector3(46, 0, 0),
					"hand_r": Vector3(-30, 0, 0), "jaw": Vector3(-3 - breath, 0, 0)}
		Pose.SCREAM:
			# From the belly: thrown back, the mouth giving way, shaking.
			var shake := sin(_t * 61.0)
			t = {"spine": Vector3(10 + shake * 1.5, 0, 0), "neck": Vector3(-20, 0, sin(_t * 37.0) * 4.0), "head": Vector3(20 + shake * 2.0, sin(_t * 43.0) * 5.0, 0),
					"jaw": Vector3(-46 - sin(_t * 71.0) * 3.0, 0, 0), "arm_l": Vector3(-14, 0, -22 - shake * 2.0), "arm_r": Vector3(-14, 0, 22 + shake * 2.0),
					"fore_l": Vector3(26, 0, 0), "fore_r": Vector3(26, 0, 0), "hand_l": Vector3(-38, 0, 0), "hand_r": Vector3(-38, 0, 0)}
			k = clampf(delta * 16.0, 0.0, 1.0)
		Pose.RUN:
			# All legs: the body thrown forward from the hips, the head out in
			# front with the mouth open, the arms left behind.
			var a := 54.0 * s
			var lag := 10.0 * c
			t = {"spine": Vector3(-30 + 4.0 * absf(c), 9.0 * s, 0), "neck": Vector3(-14, 0, 5.0 * s), "head": Vector3(40, -9.0 * s, 9.0 * s) + _twitch * 0.6,
					"jaw": Vector3(-38 - 6.0 * absf(c), 0, 0),
					"thigh_l": Vector3(a + 10, 0, 0), "thigh_r": Vector3(-a + 10, 0, 0),
					"shin_l": Vector3(-12 - maxf(0.0, -c) * 88.0, 0, 0), "shin_r": Vector3(-12 - maxf(0.0, c) * 88.0, 0, 0),
					"foot_l": Vector3(14.0 * s, 0, 0), "foot_r": Vector3(-14.0 * s, 0, 0),
					"arm_l": Vector3(-34 + lag, 0, -14), "arm_r": Vector3(-34 - lag, 0, 14), "fore_l": Vector3(8, 0, 0), "fore_r": Vector3(8, 0, 0),
					"hand_l": Vector3(-20 + lag, 0, 0), "hand_r": Vector3(-20 - lag, 0, 0)}
			drop = 0.12 + absf(s) * 0.07
			forward = 0.10
		Pose.POUND:
			# Both arms on the door, one after the other.
			var hit := absf(sin(_t * 9.0))
			var other := absf(cos(_t * 9.0))
			t = {"spine": Vector3(-14, 0, 0), "neck": Vector3(-12, 0, 0), "head": Vector3(20, 0, 14 * sin(_t * 7.0)), "jaw": Vector3(-30, 0, 0),
					"arm_l": Vector3(120 - 50 * hit, 0, -8), "arm_r": Vector3(120 - 50 * other, 0, 8), "fore_l": Vector3(50, 0, 0), "fore_r": Vector3(50, 0, 0)}
			k = clampf(delta * 18.0, 0.0, 1.0)
		Pose.LUNGE:
			t = {"spine": Vector3(-22, 0, 0), "neck": Vector3(-10, 0, 0), "head": Vector3(26, 0, 0), "jaw": Vector3(-46, 0, 0),
					"arm_l": Vector3(92, 12, -8), "arm_r": Vector3(92, -12, 8), "fore_l": Vector3(18, 0, 0), "fore_r": Vector3(18, 0, 0)}
			drop = 0.08
	for name: String in _joints:
		var j: Node3D = _joints[name]
		var want: Vector3 = t.get(name, Vector3.ZERO)
		var rad := Vector3(deg_to_rad(want.x), deg_to_rad(want.y), deg_to_rad(want.z))
		j.rotation = j.rotation.lerp(rad, k) if delta < 1.0 else rad
	var hips: Node3D = _joints["hips"]
	hips.position.y = lerpf(hips.position.y, HIPS - drop, k)
	hips.position.z = lerpf(hips.position.z, forward, k)
	_rig.sync()


## The screamer (EntityAnim's beats, like the others'): the flat face at the
## lens of `cam`, `t` seconds in; at the slam the mouth goes.
func hold_to_lens(cam: Transform3D, t: float, flicker: float) -> void:
	var at := EntityAnim.grab_face(t)
	var size := EntityModel.LENS_SCALE
	var far := float(at[0]) * 0.62
	var facing := cam.basis.orthonormalized() * Basis(Vector3.UP, PI)
	global_transform = Transform3D(facing.scaled(Vector3.ONE * size), cam.origin)
	var open := smoothstep(EntityAnim.GRAB_SLAM - 0.05, EntityAnim.GRAB_SLAM + 0.12, t)
	(_joints["jaw"] as Node3D).rotation = Vector3(deg_to_rad(-2.0 - 46.0 * open - sin(t * 71.0) * 3.0 * open), 0.0, 0.0)
	var head: Node3D = _joints["head"]
	head.global_basis = (facing * Basis.from_euler(Vector3(at[3], at[4], at[5]))).scaled(Vector3.ONE * size)
	global_position += cam * (Vector3(at[1], at[2], -far) * size) - head.global_transform * Vector3(0, 0.085 - 0.02 * open, -0.09)
	_rig.sync()
	if _lens_light == null:
		_lens_light = EntityAnim.lens_light(self, 1)
	EntityAnim.aim_lens_light(_lens_light, cam, far * 0.2, flicker)


func let_go_of_lens() -> void:
	if _lens_light and _lens_light.visible:
		_lens_light.visible = false
		transform = Transform3D.IDENTITY
