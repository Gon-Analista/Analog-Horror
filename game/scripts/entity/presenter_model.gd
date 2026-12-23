class_name PresenterModel
extends Node3D
## La Presentadora in 3D: the hostess of Canal 9's children's quiz, 1989,
## as the last broadcast left her. Modelled in Blender
## (tools/gen_presenter_3d.py -> presenter.glb): too tall, the neck too long,
## the arms down past her knees with long fingers black at the tips; a teal
## blazer with shoulder pads, a pleated skirt and a bow, all faded; dead
## hair to the collar, some of it over one eye; and under the greasepaint a face pulled back over the bone: two sockets
## with a pinprick of light in each, mascara run down to the jaw, the show's
## red smile cut up into the cheeks, with too many teeth, that never moves
## when she talks; the hand microphone. She is footage: her face tears and
## smears like a bad signal (presenter_face.gdshader) and a ghost of her
## trails behind her, torn in bands (presenter_signal.gdshader), both
## stronger the worse it gets (`set_signal`). Running at you she does not
## run like a person: upright, arms pinned to her sides, the head laid over
## on one shoulder, the legs scissoring (RUN).
## Facing -Z, feet at y = 0. Her joints (LooseRig) are moved by hand each
## frame: a brisk walk on her heels, presenting (the microphone to her
## mouth, the other arm out to the audience), counting with her hands over her
## eyes, hunting with her arms out, the catch.

const MODEL := "res://assets/models/presenter.glb"
enum Pose { DORMANT, IDLE, WALK, PRESENT, COVER, HUNT, LUNGE, RUN }

const HEIGHT := 2.12
const STRIDE := 1.2  # metres a whole walk cycle covers

## What each joint hangs from (the limbs' names end in _l or _r).
const PARENTS := {"spine": "hips", "neck": "spine", "head": "neck", "hair": "head", "thigh": "hips", "shin": "thigh", "foot": "shin",
		"arm": "spine", "fore": "arm", "hand": "fore"}

static var _body_mat: StandardMaterial3D
## Shared by every copy (one Presentadora): the signal's trouble.
static var _signal_mat: ShaderMaterial
static var _face_shader_mat: ShaderMaterial

var _rig: LooseRig
var _joints := {}
var _phase := 0.0
var _rng := RandomNumberGenerator.new()
var _tilt := Vector3.ZERO
var _tilt_in := 1.0
var pose := Pose.IDLE
var _lens_light: OmniLight3D
var speed := 0.0


func _ready() -> void:
	_rng.randomize()
	_build()


## Every frame: the pose, how fast she moves, the time step.
func drive(p_pose: int, p_speed: float, delta: float) -> void:
	pose = p_pose
	speed = p_speed
	_phase = fmod(_phase + p_speed * delta / STRIDE, 1.0)
	_tilt_in -= delta
	if _tilt_in <= 0.0:
		# Her head tips to one side now and then, too far, and stays.
		_tilt_in = _rng.randf_range(1.2, 3.5)
		_tilt = Vector3(_rng.randf_range(-6, 6), _rng.randf_range(-10, 10), _rng.randf_range(-24, 24))
	_animate(delta)


## The same frame for a copy (the replay): phase as recorded.
func set_frame(p_pose: int, p_speed: float, p_phase: float) -> void:
	pose = p_pose
	speed = p_speed
	_phase = p_phase
	_animate(1.0)


func phase() -> float:
	return _phase


## How bad her picture is, 0 (a worn tape) .. 1 (the signal tearing):
## her face's tearing and smearing, the ghost trailing her.
static func set_signal(amount: float) -> void:
	if _signal_mat:
		_signal_mat.set_shader_parameter("amount", amount)
	if _face_shader_mat:
		_face_shader_mat.set_shader_parameter("amount", amount)


static func _signal() -> ShaderMaterial:
	if _signal_mat == null:
		_signal_mat = ShaderMaterial.new()
		_signal_mat.shader = load("res://shaders/presenter_signal.gdshader") as Shader
		_signal_mat.render_priority = 1
	return _signal_mat


static func _body() -> StandardMaterial3D:
	if _body_mat == null:
		_body_mat = StandardMaterial3D.new()
		_body_mat.albedo_texture = load("res://assets/textures/presenter_body.png") as Texture2D
		_body_mat.albedo_color = Color(0.7, 0.66, 0.64)  # (the colours of a worn tape)
		_body_mat.normal_enabled = true
		_body_mat.normal_texture = load("res://assets/textures/presenter_body_n.png") as Texture2D
		_body_mat.normal_scale = 1.2
		_body_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
		_body_mat.roughness = 0.85
		_body_mat.metallic_specular = 0.3
		_body_mat.next_pass = _signal()  # (her ghost, torn in bands)
	return _body_mat


## The painted face, laid flat over the front of her head; it tears and smears like a bad signal, and shows a little in the dark.
static func _face_mat() -> ShaderMaterial:
	if _face_shader_mat == null:
		_face_shader_mat = ShaderMaterial.new()
		_face_shader_mat.shader = load("res://shaders/presenter_face.gdshader") as Shader
		_face_shader_mat.set_shader_parameter("face", load("res://assets/textures/presenter_face.png") as Texture2D)
		_face_shader_mat.set_shader_parameter("relief", load("res://assets/textures/presenter_face_n.png") as Texture2D)
	return _face_shader_mat


func _build() -> void:
	var scene := (load(MODEL) as PackedScene).instantiate() as Node3D
	add_child(scene)
	_rig = LooseRig.new(scene, self, _parent_of)
	_joints = _rig.joints
	for m: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		m.material_override = _face_mat() if m.name == "Face" else _body()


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
	var moving := speed > 0.15
	# The microphone always near her mouth, unless she hunts or counts.
	var mic := {"arm_r": Vector3(49, 22, 36), "fore_r": Vector3(141, 0, 0), "hand_r": Vector3(-43, -4, -36)}
	match pose:
		Pose.DORMANT:
			t = {"spine": Vector3(-2, 0, 0), "head": Vector3(-10, 0, 18), "arm_l": Vector3(10, 0, 12), "fore_l": Vector3(70, 0, 0),
					"arm_r": Vector3(10, 0, -12), "fore_r": Vector3(70, 0, 0)}  # hands clasped in front, waiting for the cue
		Pose.PRESENT:
			t = mic.duplicate()
			t.merge({"spine": Vector3(4, 10, 0), "head": _tilt * 0.5, "arm_l": Vector3(20, 0, -70), "fore_l": Vector3(20, 0, 0), "hand_l": Vector3(0, 0, -20)})
		Pose.COVER:
			# Counting, her hands over her eyes, the head bowed.
			t = {"head": Vector3(-14, 0, 0), "arm_l": Vector3(57, -39, -19), "fore_l": Vector3(140, 0, 0), "hand_l": Vector3(-19, -10, 14),
					"arm_r": Vector3(61, 38, 14), "fore_r": Vector3(139, 0, 0), "hand_r": Vector3(-22, 25, -3)}
		Pose.HUNT:
			var a := 34.0 * s
			t = {"spine": Vector3(-18, 0, 0), "head": Vector3(14, 0, 0) + _tilt * 0.3,
					"thigh_l": Vector3(a, 0, 0), "thigh_r": Vector3(-a, 0, 0),
					"shin_l": Vector3(-maxf(0.0, -c) * 50.0, 0, 0), "shin_r": Vector3(-maxf(0.0, c) * 50.0, 0, 0),
					"arm_l": Vector3(78 + 8 * s, 0, -6), "fore_l": Vector3(10, 0, 0), "arm_r": Vector3(74 - 8 * s, 0, 6), "fore_r": Vector3(14, 0, 0)}
			drop = 0.03 + absf(s) * 0.02
		Pose.RUN:
			# Not a person running: upright, still from the waist up, the
			# arms pinned to her sides, the head laid over on her shoulder
			# and smiling at you; only the legs go, scissoring, too fast.
			var a := 42.0 * s
			t = {"spine": Vector3(2, 0, 0), "neck": Vector3(0, 0, 38), "head": Vector3(4, 0, 46),
					"thigh_l": Vector3(a, 0, 0), "thigh_r": Vector3(-a, 0, 0),
					"shin_l": Vector3(-maxf(0.0, -c) * 20.0, 0, 0), "shin_r": Vector3(-maxf(0.0, c) * 20.0, 0, 0),
					"arm_l": Vector3(0, 0, -3), "arm_r": Vector3(0, 0, 3), "fore_l": Vector3(0, 0, 0), "fore_r": Vector3(0, 0, 0),
					"hand_l": Vector3(0, 0, 0), "hand_r": Vector3(0, 0, 0)}
			drop = 0.0
		Pose.LUNGE:
			t = {"spine": Vector3(-28, 0, 0), "head": Vector3(22, 0, 26), "arm_l": Vector3(96, 10, -10), "arm_r": Vector3(96, -10, 10),
					"fore_l": Vector3(16, 0, 0), "fore_r": Vector3(16, 0, 0), "thigh_l": Vector3(-26, 0, 0), "shin_l": Vector3(-28, 0, 0)}
			drop = 0.1
		_:
			t = mic.duplicate()
			if moving:
				# Brisk, on her heels, the free arm swinging, the hips too.
				var a := 26.0 * s
				t.merge({"spine": Vector3(-3, 6 * s, 0), "head": _tilt * 0.3, "thigh_l": Vector3(a, 0, 0), "thigh_r": Vector3(-a, 0, 0),
						"shin_l": Vector3(-maxf(0.0, -c) * 36.0, 0, 0), "shin_r": Vector3(-maxf(0.0, c) * 36.0, 0, 0),
						"arm_l": Vector3(-14 * s, 0, -4), "fore_l": Vector3(14, 0, 0)})
				drop = absf(s) * 0.02
			else:
				t.merge({"head": _tilt, "arm_l": Vector3(0, 0, -6), "fore_l": Vector3(10, 0, 0)})
	for name: String in _joints:
		if name == "hair":
			continue  # (it hangs: _hang_hair)
		var j: Node3D = _joints[name]
		var want: Vector3 = t.get(name, Vector3.ZERO)
		var rad := Vector3(deg_to_rad(want.x), deg_to_rad(want.y), deg_to_rad(want.z))
		j.rotation = j.rotation.lerp(rad, k) if delta < 1.0 else rad
	var hips: Node3D = _joints["hips"]
	hips.position.y = lerpf(hips.position.y, 1.0 - drop, k)
	_hang_hair(clampf(delta * 6.0, 0.0, 1.0))
	_rig.sync()


## The screamer (EntityAnim's beats, like the Visita's): her painted face at
## the lens of `cam`, `t` seconds in. It does not change: it only comes.
func hold_to_lens(cam: Transform3D, t: float, flicker: float) -> void:
	var at := EntityAnim.grab_face(t)
	var size := EntityModel.LENS_SCALE
	var far := float(at[0]) * 0.7  # (her face is smaller than the mask)
	var facing := cam.basis.orthonormalized() * Basis(Vector3.UP, PI)
	global_transform = Transform3D(facing.scaled(Vector3.ONE * size), cam.origin)
	var head: Node3D = _joints["head"]
	head.global_basis = (facing * Basis.from_euler(Vector3(at[3], at[4], at[5]))).scaled(Vector3.ONE * size)
	global_position += cam * (Vector3(at[1], at[2], -far) * size) - head.global_transform * Vector3(0, 0.12, -0.1)
	_hang_hair(1.0)
	_rig.sync()
	if _lens_light == null:
		_lens_light = EntityAnim.lens_light(self, 1)
	EntityAnim.aim_lens_light(_lens_light, cam, far * 0.2, flicker)


func let_go_of_lens() -> void:
	if _lens_light and _lens_light.visible:
		_lens_light.visible = false
		transform = Transform3D.IDENTITY


## Her hair falls towards the floor however she holds her head, a little
## late; not all the way, or it would go through her neck.
func _hang_hair(k: float) -> void:
	var head: Node3D = _joints["head"]
	var down := head.global_basis.orthonormalized().inverse() * Vector3.DOWN
	var fall := Quaternion.IDENTITY
	if down.y < 0.99:  # (not upside down)
		fall = Quaternion.IDENTITY.slerp(Quaternion(Vector3.DOWN, down), 0.7)
	var hair: Node3D = _joints["hair"]
	hair.quaternion = hair.quaternion.slerp(fall, k)
