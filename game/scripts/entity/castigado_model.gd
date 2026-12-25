class_name CastigadoModel
extends Node3D
## El Castigado in 3D: the pupil stood facing the wall one morning of 1989
## whom nobody told he could turn round. Modelled in Blender
## (tools/gen_castigado_3d.py -> castigado.glb): 2.3 m and thin as a coat
## stand, in the striped smock he wore at seven. The face is very nearly a
## boy's; the mouth opens down to his chest ("jaw", a joint like the others).
## Facing -Z, feet at y = 0. How he moves is in CastigadoAnim; here it is put
## on the joints (LooseRig): the feet solved to the floor, every joint on a
## spring of its own, so that the trunk goes first and the arms, the hands and
## the fingers after it, and the head kept on whoever he watches.

const MODEL := "res://assets/models/castigado.glb"
enum Pose { WALL, LURK, SCREAM, RUN, POUND, LUNGE, OBEY }

const HEIGHT := 2.3
const STRIDE := 2.9  # metres a whole running cycle covers
const HIPS := 1.12
## How each kind of joint follows: [how fast (rad/s), how damped (1: no overshoot)].
const SPRINGS := {"pelvis": [26.0, 0.9], "spine": [24.0, 0.75], "chest": [21.0, 0.65], "neck": [20.0, 0.55], "head": [22.0, 0.6], "clav": [20.0, 0.6],
		"arm": [19.0, 0.55], "fore": [17.0, 0.48], "hand": [16.0, 0.42], "fing": [20.0, 0.5], "tips": [17.0, 0.5], "jaw": [30.0, 0.5]}
const SETTLE := 11.0  # how fast the feet and hips go from one clip's place to the next's
const STEP := 1.0 / 60.0  # the springs' own
const LENS_LAYER := 1 << 15  # (the screamer's light falls on him and not on the wall behind)
const JAW := 1.25  # radians, wide open

const PARENTS := {"spine": "hips", "chest": "spine", "neck": "chest", "head": "neck", "jaw": "head", "thigh": "hips", "shin": "thigh", "foot": "shin",
		"clav": "chest", "arm": "clav", "fore": "arm", "hand": "fore", "fing": "hand", "tips": "fing"}

static var _mats := {}

var _rig: LooseRig
var _joints := {}
var _phase := 0.0
var _t := 0.0
var _springs := {}  # joint -> [its spring, the angles shown, how fast they turn]
var _want := {}  # joint -> the angles asked for (radians)
var _place := {}  # hips, foot0, foot1 -> where the clip had it last
var _left := {}  # the same -> what is left of the place it was in when the clip changed
var _clip := -1
var _in := 0.0  # seconds into the clip
var _looking := Quaternion.IDENTITY
## Whose eyes his are on (INF: nobody's), and how near he has come (0..1).
var watch := Vector3.INF
var near := 0.0
## Against the wall: someone is looking at him (`watch`) with their own eyes,
## and his head comes round to them. 0..1, by whoever drives him.
var heed := 0.0
## A flash from too far away: he only turns his face from it. 1..0.
var flinch := 0.0
var pose := Pose.WALL
var speed := 0.0
var _lens_light: OmniLight3D


func _ready() -> void:
	_t = randf() * 8.0  # (no two of them in step)
	var scene := (load(MODEL) as PackedScene).instantiate() as Node3D
	add_child(scene)
	_rig = LooseRig.new(scene, self, _parent_of)
	_joints = _rig.joints
	for m: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		m.layers |= LENS_LAYER
		m.custom_aabb = AABB(Vector3(-1.6, -0.4, -1.8), Vector3(3.2, 3.4, 3.6))  # (his arms go further than at rest)
		m.material_override = material("face" if m.name == "Face" else "body")


## Every frame: the pose, how fast he moves, the time step.
func drive(p_pose: int, p_speed: float, delta: float) -> void:
	_advance(p_pose, p_speed, fmod(_phase + p_speed * delta / STRIDE, 1.0), delta)


## The same frame for a copy (the replay): phase as recorded.
func set_frame(p_pose: int, p_speed: float, p_phase: float) -> void:
	_advance(p_pose, p_speed, p_phase, clampf(get_process_delta_time(), 0.001, 0.1))


## Stood still in a pose, `seconds` into it (for pictures).
func settle(p_pose: int, p_speed: float, seconds: float) -> void:
	for i in int(seconds * 30.0):
		drive(p_pose, p_speed, 1.0 / 30.0)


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
			m.emission_energy_multiplier = 0.45
		_mats[part] = m
	return _mats[part]


static func _parent_of(bone: String) -> String:
	var p := bone.split("_")
	var parent: String = PARENTS.get(p[0], "")
	return parent + "_" + p[1] if p.size() > 1 and not parent in ["hips", "chest"] else parent


func _advance(p_pose: int, p_speed: float, p_phase: float, delta: float) -> void:
	pose = p_pose as Pose
	speed = p_speed
	_phase = p_phase
	_t += delta
	_in += delta
	var fresh := _clip < 0
	var changed := _clip != p_pose
	if changed:
		_clip = p_pose
		_in = 0.0
	var clip := CastigadoAnim.sample(p_pose, _t if p_pose == Pose.WALL else _in, _phase, near)
	# Where the clip wants the hips and the feet; from where they were, not at once.
	for k: String in ["hips", "foot0", "foot1"]:
		var at: Vector3 = clip[k]
		if fresh:
			_left[k] = Vector3.ZERO
		elif changed:
			_left[k] = (_place[k] as Vector3) + (_left[k] as Vector3) - at
		else:
			_left[k] = (_left[k] as Vector3) * exp(-SETTLE * delta)
		_place[k] = at
	for name: String in ["pelvis", "spine", "chest", "neck", "head"]:
		_want[name] = clip.get(name, Vector3.ZERO)
	for i in 2:
		var s := "_l" if i == 0 else "_r"
		for name: String in ["clav", "arm", "fore", "hand"]:
			_want[name + s] = clip.get(name + str(i), Vector3.ZERO)
		# (A shoulder brought forward does not carry the arm across him.)
		_want["arm" + s] -= Vector3(0, 0.8 * (_want["clav" + s] as Vector3).y, 0)
		var curl: float = clip.get("curl%d" % i, 0.3)
		_want["fing" + s] = Vector3(1.15 * curl - 0.12, 0, 0)
		_want["tips" + s] = Vector3(1.35 * curl, 0, 0)
	if p_pose == Pose.WALL and heed > 0.0 and watch != Vector3.INF and is_inside_tree():
		# Up off the wall and round, from the waist: over the shoulder nearer to them.
		var side := -1.0 if (global_transform.affine_inverse() * watch).x > 0.0 else 1.0
		_want["spine"] = (_want["spine"] as Vector3).lerp(Vector3(0.0, 0.22 * side, 0.0), heed)
		_want["chest"] = (_want["chest"] as Vector3).lerp(Vector3(-0.04, 0.38 * side, 0.0), heed)
		_want["neck"] = (_want["neck"] as Vector3).lerp(Vector3(-0.02, 0.45 * side, 0.0), heed)
	_want["jaw"] = Vector3(-JAW * float(clip.get("jaw", 0.0)), 0, 0)
	var steps := clampi(ceili(delta / STEP), 1, 8)
	for name: String in _want:
		_follow(name, _want[name], minf(delta, 0.13) / steps, steps, fresh)
	_put(clip, delta, fresh)
	_rig.sync()


func _follow(name: String, want: Vector3, step: float, steps: int, fresh: bool) -> void:
	if fresh:
		_springs[name] = [SPRINGS[name.get_slice("_", 0)], want, Vector3.ZERO]
	var s: Array = _springs[name]
	var rate: float = s[0][0]
	var damp: float = 2.0 * rate * float(s[0][1])
	var at: Vector3 = s[1]
	var v: Vector3 = s[2]
	for i in steps:
		v += ((want - at) * rate * rate - v * damp) * step
		at += v * step
	s[1] = at
	s[2] = v
	if name != "pelvis" and name != "head":
		(_joints[name] as Node3D).rotation = at


func _put(clip: Dictionary, delta: float, fresh: bool) -> void:
	var hips: Node3D = _joints["hips"]
	hips.position = (_place["hips"] as Vector3) + (_left["hips"] as Vector3)
	hips.rotation = _springs["pelvis"][1]
	for i in 2:
		var s := "_l" if i == 0 else "_r"
		var from := hips.position + hips.basis * (CastigadoAnim.HIP * Vector3(-1.0 if i == 0 else 1.0, 1, 1))
		var to: Vector3 = (_place["foot%d" % i] as Vector3) + (_left["foot%d" % i] as Vector3)
		var leg := EntityAnim.reach(from, to, CastigadoAnim.THIGH, CastigadoAnim.SHIN, Vector3(-0.12 if i == 0 else 0.12, 0, -1), 1.0)
		(_joints["thigh" + s] as Node3D).basis = hips.basis.inverse() * leg[0]
		(_joints["shin" + s] as Node3D).basis = leg[0].inverse() * leg[1]
		(_joints["foot" + s] as Node3D).basis = leg[1].inverse() * Basis(Vector3.RIGHT, float(clip.get("toe%d" % i, 0.0)))
	# The head: as the clip has it, or on whoever he watches.
	var neck: Node3D = _joints["neck"]
	var head: Node3D = _joints["head"]
	var trunk := hips.basis * (_joints["spine"] as Node3D).basis * (_joints["chest"] as Node3D).basis * neck.basis
	var want := trunk * Basis.from_euler(_springs["head"][1])
	var look: float = clip.get("look", 0.0) if watch != Vector3.INF else 0.0
	if pose == Pose.WALL:
		look = heed if watch != Vector3.INF else 0.0
	look *= 1.0 - 0.8 * flinch
	if look > 0.0 and is_inside_tree():
		head.basis = Basis.IDENTITY
		var to_eye := global_transform.affine_inverse() * watch - global_transform.affine_inverse() * (head.global_position + Vector3.UP * 0.1)
		if to_eye.length() > 0.1 and absf(to_eye.normalized().y) < 0.97:
			want = want.orthonormalized().slerp(Basis.looking_at(to_eye), clampf(look, 0.0, 1.0))
	for i in 2:
		_reach(i, float(clip.get("reach%d" % i, 0.0)))
	want = want.orthonormalized() * Basis(Vector3.BACK, float(clip.get("tilt", 0.0)) + 0.8 * flinch)
	var turn := want.get_rotation_quaternion()
	_looking = turn if fresh else _looking.slerp(turn, 1.0 - exp(-delta * 24.0))
	# (As far as a neck goes, and a bit more.)
	var own := (trunk.orthonormalized().inverse() * Basis(_looking)).get_rotation_quaternion()
	var angle := own.get_angle()
	angle = angle if angle <= PI else TAU - angle
	head.basis = Basis(own if angle < 1.9 else Quaternion.IDENTITY.slerp(own, 1.9 / angle))


## An arm out at whoever he watches, whatever the trunk under it does; `far`:
## 0 as the clip has it .. 1 straight at them.
func _reach(i: int, far: float) -> void:
	if far <= 0.01 or watch == Vector3.INF or not is_inside_tree():
		return
	var s := "_l" if i == 0 else "_r"
	var arm: Node3D = _joints["arm" + s]
	var fore: Node3D = _joints["fore" + s]
	var here := global_transform.affine_inverse()
	var from := here * arm.global_position
	var to := here * watch + Vector3.DOWN * 0.25 - from
	to = from + to.normalized() * minf(to.length() - 0.15, 1.0)
	var out := Vector3(-0.5 if i == 0 else 0.5, -1, 0)
	var bones := EntityAnim.reach(from, to, 0.50, 0.57, out, -1.0)
	var trunk := (here.basis * (arm.get_parent() as Node3D).global_basis).orthonormalized()
	arm.quaternion = arm.quaternion.slerp((trunk.inverse() * bones[0]).get_rotation_quaternion(), far)
	fore.quaternion = fore.quaternion.slerp((bones[0].inverse() * bones[1]).get_rotation_quaternion(), far)


## The screamer (EntityAnim's beats, like the others'): the flat face at the
## lens of `cam`, `t` seconds in; at the slam the mouth goes.
func hold_to_lens(cam: Transform3D, t: float, flicker: float) -> void:
	var at := EntityAnim.grab_face(t)
	var size := EntityModel.LENS_SCALE
	var far := float(at[0]) * 0.62
	var facing := cam.basis.orthonormalized() * Basis(Vector3.UP, PI)
	global_transform = Transform3D(facing.scaled(Vector3.ONE * size), cam.origin)
	var open := smoothstep(EntityAnim.GRAB_SLAM - 0.05, EntityAnim.GRAB_SLAM + 0.12, t)
	(_joints["jaw"] as Node3D).rotation = Vector3(-0.02 - (JAW + sin(t * 71.0) * 0.05) * open, 0.0, 0.0)
	var head: Node3D = _joints["head"]
	head.global_basis = (facing * Basis.from_euler(Vector3(at[3], at[4], at[5]))).scaled(Vector3.ONE * size)
	global_position += cam * (Vector3(at[1], at[2], -far) * size) - head.global_transform * Vector3(0, 0.085 - 0.02 * open, -0.09)
	_rig.sync()
	if _lens_light == null:
		_lens_light = EntityAnim.lens_light(self, LENS_LAYER)
	EntityAnim.aim_lens_light(_lens_light, cam, far * 0.2, flicker)


func let_go_of_lens() -> void:
	if _lens_light and _lens_light.visible:
		_lens_light.visible = false
		transform = Transform3D.IDENTITY
