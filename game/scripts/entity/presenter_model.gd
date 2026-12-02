class_name PresenterModel
extends Node3D
## La Presentadora in 3D: the hostess of Canal 9's children's quiz, 1989,
## as the last broadcast left her (rehecha el 2026-12-02 para que dé miedo):
## too tall, the neck too long, the arms down past her knees with long
## fingers black at the tips; the blazer, the skirt and the bow faded to
## the grey of a worn tape; a face painted on (pres_face: grey greasepaint,
## two black holes for eyes with a pinprick of light, mascara run down to
## the jaw, the show's red smile pulled up into the cheeks) that never
## moves when she talks; the hand microphone. She is footage: her face
## tears and smears like a bad signal (presenter_face.gdshader) and a
## ghost of her trails behind her, torn in bands
## (presenter_signal.gdshader), both stronger the worse it gets
## (`set_signal`). Running at you she does not run like a person: upright,
## arms pinned to her sides, the head laid over on one shoulder, the legs
## scissoring (RUN).
## Facing -Z, feet at y = 0. A rig of joints (each a merged mesh, shared
## between copies) moved by hand each frame: a brisk walk on her heels,
## presenting (the microphone to her mouth, the other arm out to the
## audience), counting with her hands over her eyes, hunting with her
## arms out, the catch.

enum Pose { DORMANT, IDLE, WALK, PRESENT, COVER, HUNT, LUNGE, RUN }

const HEIGHT := 2.12
const STRIDE := 1.2  # metres a whole walk cycle covers

static var _mats := {}
## Shared by every copy (one Presentadora): the signal's trouble.
static var _signal_mat: ShaderMaterial
static var _face_shader_mat: ShaderMaterial

var _joints := {}
var _phase := 0.0
var _rng := RandomNumberGenerator.new()
var _tilt := Vector3.ZERO
var _tilt_in := 1.0
var pose := Pose.IDLE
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


static func _mat(key: String, tint: Color, scale := 2.0, rough := 0.9) -> StandardMaterial3D:
	var cache := "%s@%s" % [key, tint.to_html()]
	if _mats.has(cache):
		return _mats[cache]
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://assets/textures/%s.png" % key) as Texture2D
	m.albedo_color = tint
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	m.uv1_triplanar = true
	m.uv1_scale = Vector3.ONE * scale
	m.roughness = rough
	m.next_pass = _signal()  # (her ghost, torn in bands)
	_mats[cache] = m
	return m


## The painted face: laid flat on the front of the head, cut out; it
## tears and smears like a bad signal, and shows a little in the dark.
static func _face_mat() -> ShaderMaterial:
	if _face_shader_mat == null:
		_face_shader_mat = ShaderMaterial.new()
		_face_shader_mat.shader = load("res://shaders/presenter_face.gdshader") as Shader
		_face_shader_mat.set_shader_parameter("face", load("res://assets/textures/pres_face.png") as Texture2D)
	return _face_shader_mat


func _joint(name: String, parent: Node3D, at: Vector3) -> Node3D:
	var j := Node3D.new()
	j.name = name
	j.position = at
	parent.add_child(j)
	_joints[name] = j
	return j


func _part(parent: Node3D, mesh: Mesh, m: Material, at: Vector3, basis := Basis()) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = m
	mi.transform = Transform3D(basis, at)
	parent.add_child(mi)


func _seal(j: Node3D) -> void:
	MeshMerge.merge_children(j, [], "presenter_" + String(j.name))


static func _tube(top: float, bottom: float, h: float, segs := 8) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.top_radius = top
	c.bottom_radius = bottom
	c.height = h
	c.radial_segments = segs
	c.rings = 1
	return c


static func _ball(r: float, rings := 6, segs := 10) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = r
	s.height = r * 2.0
	s.rings = rings
	s.radial_segments = segs
	return s


static func _boxm(s: Vector3) -> BoxMesh:
	var b := BoxMesh.new()
	b.size = s
	return b


static func _rot(deg: Vector3) -> Basis:
	return Basis.from_euler(Vector3(deg_to_rad(deg.x), deg_to_rad(deg.y), deg_to_rad(deg.z)))


func _build() -> void:
	# The colours of a worn tape: faded, grey, the red gone brown.
	var blazer := _mat("pres_blazer", Color(0.52, 0.58, 0.58), 3.0)
	var skirt := _mat("pres_blazer", Color(0.34, 0.36, 0.38), 3.0)
	var blouse := _mat("linen", Color(0.7, 0.7, 0.66), 3.0)
	var bow := _mat("husk_felt", Color(0.45, 0.06, 0.07), 3.0)
	var skin := _mat("skin", Color(0.86, 0.86, 0.84), 3.0)
	var tips := _mat("plastic", Color(0.05, 0.05, 0.05), 2.0, 0.6)
	var tights := _mat("skin", Color(0.36, 0.33, 0.33), 3.0)
	var hair := _mat("pres_hair", Color(0.42, 0.36, 0.34), 3.0)
	var shoe := _mat("plastic", Color(0.3, 0.06, 0.06), 2.0, 0.3)
	var black := _mat("plastic", Color(0.6, 0.6, 0.6), 2.0, 0.4)
	var chrome := _mat("metal", Color(0.9, 0.9, 0.9), 2.0, 0.3)
	var hips := _joint("hips", self, Vector3(0, 1.0, 0))
	# The pleated skirt to the knee (it hangs from the hips, the legs move in it).
	_part(hips, _tube(0.17, 0.27, 0.5, 12), skirt, Vector3(0, -0.2, 0))
	_seal(hips)
	for side: int in [-1, 1]:
		var s := "l" if side < 0 else "r"
		var thigh := _joint("thigh_" + s, hips, Vector3(side * 0.09, -0.05, 0))
		_part(thigh, _tube(0.065, 0.055, 0.48), tights, Vector3(0, -0.24, 0))
		_seal(thigh)
		var shin := _joint("shin_" + s, thigh, Vector3(0, -0.48, 0))
		_part(shin, _tube(0.05, 0.035, 0.44), tights, Vector3(0, -0.22, 0))
		_seal(shin)
		var foot := _joint("foot_" + s, shin, Vector3(0, -0.45, 0))
		_part(foot, _boxm(Vector3(0.07, 0.05, 0.2)), shoe, Vector3(0, 0.0, -0.05), _rot(Vector3(-14, 0, 0)))  # the heel's tilt
		_part(foot, _boxm(Vector3(0.02, 0.07, 0.02)), shoe, Vector3(0, -0.02, 0.05))  # the heel
		_seal(foot)
	# The blazer, its shoulder pads, the blouse and the bow.
	var spine := _joint("spine", hips, Vector3(0, 0.05, 0))
	_part(spine, _tube(0.17, 0.14, 0.56), blazer, Vector3(0, 0.28, 0), Basis().scaled(Vector3(1.0, 1.0, 0.66)))
	_part(spine, _boxm(Vector3(0.46, 0.08, 0.2)), blazer, Vector3(0, 0.56, 0))  # the shoulder pads
	_part(spine, _boxm(Vector3(0.1, 0.3, 0.02)), blouse, Vector3(0, 0.42, -0.1))
	for side: int in [-1, 1]:
		_part(spine, _boxm(Vector3(0.1, 0.07, 0.04)), bow, Vector3(side * 0.06, 0.55, -0.12), _rot(Vector3(0, 0, side * 16)))
	_part(spine, _boxm(Vector3(0.04, 0.05, 0.05)), bow, Vector3(0, 0.55, -0.125))
	for side: int in [-1, 1]:
		_part(spine, _boxm(Vector3(0.05, 0.16, 0.02)), bow, Vector3(side * 0.03, 0.45, -0.12), _rot(Vector3(0, 0, side * 8)))  # the ends
	_seal(spine)
	for side: int in [-1, 1]:
		var s := "l" if side < 0 else "r"
		var arm := _joint("arm_" + s, spine, Vector3(side * 0.21, 0.54, 0))
		_part(arm, _tube(0.042, 0.036, 0.46), blazer, Vector3(0, -0.23, 0))
		_seal(arm)
		var fore := _joint("fore_" + s, arm, Vector3(0, -0.46, 0))
		_part(fore, _tube(0.036, 0.028, 0.5), blazer, Vector3(0, -0.25, 0))
		_part(fore, _tube(0.026, 0.022, 0.06), skin, Vector3(0, -0.5, 0))  # the bare wrist
		_seal(fore)
		var hand := _joint("hand_" + s, fore, Vector3(0, -0.54, 0))
		_part(hand, _boxm(Vector3(0.055, 0.1, 0.025)), skin, Vector3(0, -0.05, 0))
		for f in 4:
			# Long fingers, a little apart, black at the tips.
			var fx := (f - 1.5) * 0.017
			_part(hand, _tube(0.007, 0.008, 0.19, 5), skin, Vector3(fx, -0.19, 0), _rot(Vector3(0, 0, (f - 1.5) * 4.0)))
			_part(hand, _tube(0.004, 0.007, 0.05, 5), tips, Vector3(fx * 1.3, -0.31, 0), _rot(Vector3(0, 0, (f - 1.5) * 4.0)))
		if side > 0:
			# The microphone in her right hand, out of her fist.
			_part(hand, _tube(0.014, 0.018, 0.13, 6), black, Vector3(0, -0.07, -0.06), _rot(Vector3(-90, 0, 0)))
			_part(hand, _ball(0.032, 4, 8), chrome, Vector3(0, -0.07, -0.14))
		_seal(hand)
	# The neck, the head: the painted face on the front, the perm around it.
	var neck := _joint("neck", spine, Vector3(0, 0.6, 0))
	_part(neck, _tube(0.032, 0.04, 0.24), skin, Vector3(0, 0.12, 0))  # too long
	_seal(neck)
	var head := _joint("head", neck, Vector3(0, 0.23, 0))
	_part(head, _ball(0.5, 8, 12), skin, Vector3(0, 0.13, 0), Basis().scaled(Vector3(0.17, 0.22, 0.18)))
	var face := QuadMesh.new()
	face.size = Vector2(0.24, 0.27)
	_part(head, face, _face_mat(), Vector3(0, 0.13, -0.088), _rot(Vector3(0, 180, 0)))
	_part(head, _ball(0.5, 8, 12), hair, Vector3(0, 0.2, 0.04), Basis().scaled(Vector3(0.27, 0.27, 0.25)))
	for side: int in [-1, 1]:
		_part(head, _ball(0.5, 6, 10), hair, Vector3(side * 0.12, 0.06, 0.04), Basis().scaled(Vector3(0.12, 0.2, 0.18)))
		_part(head, _ball(0.02, 4, 6), chrome, Vector3(side * 0.088, 0.07, -0.01))  # the earrings
	_seal(head)


## Angles in degrees for this frame, eased in.
func _animate(delta: float) -> void:
	var k := clampf(delta * 10.0, 0.0, 1.0)
	var s := sin(_phase * TAU)
	var c := cos(_phase * TAU)
	var t := {}
	var drop := 0.0
	var moving := speed > 0.15
	# The microphone always near her mouth, unless she hunts or counts.
	var mic := {"arm_r": Vector3(36, 0, 14), "fore_r": Vector3(118, 0, 0), "hand_r": Vector3(-10, 0, 0)}
	match pose:
		Pose.DORMANT:
			t = {"spine": Vector3(-2, 0, 0), "head": Vector3(-10, 0, 18), "arm_l": Vector3(10, 0, 12), "fore_l": Vector3(70, 0, 0),
					"arm_r": Vector3(10, 0, -12), "fore_r": Vector3(70, 0, 0)}  # hands clasped in front, waiting for the cue
		Pose.PRESENT:
			t = mic.duplicate()
			t.merge({"spine": Vector3(4, 10, 0), "head": _tilt * 0.5, "arm_l": Vector3(20, 0, -70), "fore_l": Vector3(20, 0, 0), "hand_l": Vector3(0, 0, -20)})
		Pose.COVER:
			# Counting, her hands over her eyes, the head bowed.
			t = {"head": Vector3(-14, 0, 0), "arm_l": Vector3(54, 0, 18), "fore_l": Vector3(124, 0, 0), "hand_l": Vector3(10, 0, 0),
					"arm_r": Vector3(54, 0, -18), "fore_r": Vector3(124, 0, 0), "hand_r": Vector3(10, 0, 0)}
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
		var j: Node3D = _joints[name]
		var want: Vector3 = t.get(name, Vector3.ZERO)
		var rad := Vector3(deg_to_rad(want.x), deg_to_rad(want.y), deg_to_rad(want.z))
		j.rotation = j.rotation.lerp(rad, k) if delta < 1.0 else rad
	var hips: Node3D = _joints["hips"]
	hips.position.y = lerpf(hips.position.y, 1.0 - drop, k)
