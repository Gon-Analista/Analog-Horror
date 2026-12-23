class_name EntityModel
extends Node3D
## La Visita in 3D (the game's; the drawings stay for the TV and the end): the
## same creature as the "nueva" drawing, as a stop-motion puppet. Modelled in
## Blender (tools/gen_visita_3d.py -> visita.glb): a starved black body with
## its ribs and spine showing, arms far too long, a second pair it should not
## have, long knuckled fingers with claws, black hair and rags hanging off it,
## and a cracked plaster mask with real holes for the eyes and real teeth,
## whose expressions are blend shapes.
## The joints are plain pivots (LooseRig), moved by the clips of EntityAnim
## (one per Entity.Pose, and a few more). From one to the next nothing
## jumps: each joint carries what was left of the last one and lets go of it
## like a spring, the trunk first, then the arms, the hands and the head
## last, overshooting. On top: it leans into starting, stopping and turning,
## breathes, shudders, and does the odd thing no body does.
## Entity drives it (Entity._present_model); Replay drives a copy.

const MODEL := "res://assets/models/visita.glb"
const FACES := ["smile", "happy", "grin", "beam", "sad", "scream", "open"]
const MASK := "res://assets/textures/visita_mask.png"
const MASK_RED := "res://assets/textures/visita_mask_red.png"  # the lunge
const MASK_NORMAL := "res://assets/textures/visita_mask_n.png"
const BODY := "res://assets/textures/visita_body.png"
const BODY_NORMAL := "res://assets/textures/visita_body_n.png"
const HAIR := "res://assets/textures/entity3d_hair.png"
const SKIN := "res://assets/textures/entity3d_skin.png"  # (the long neck's: EntityNeck)
## Its eye holes, on the head.
const EYE := Vector3(0.0626, 0.172, -0.1)
## The expression of each pose (as in the drawing).
const POSE_FACE := ["smile", "happy", "grin", "beam", "sad", "open", "grin", "smile", "grin", "beam", "scream"]
## The springs a joint goes from one clip to the next with: [how fast
## (rad/s), damping (under 1 it overshoots)].
const SPRINGS := {"pelvis": [15.0, 0.9], "spine": [13.0, 0.75], "neck": [11.0, 0.6], "head": [10.0, 0.5], "leg": [20.0, 1.0], "shin": [20.0, 1.0],
		"arm": [11.0, 0.6], "fore": [10.0, 0.5], "hand": [9.0, 0.42]}
## Its proportions (as modelled): hips this high, the neck this long.
const HIPS := 0.94
const NECK := 0.5
## What each joint hangs from (fingers, hair and rags: see _parent_of).
const PARENTS := {"Spine": "Hips", "Ribs": "Spine", "Neck": "Spine", "Head": "Neck", "Leg": "Hips", "Shin": "Leg",
		"Arm": "Spine", "Fore": "Arm", "Hand": "Fore", "ArmB": "Spine", "ForeB": "ArmB", "Hair": "Head", "Rag": "Spine"}
## The screamer: this much smaller and as much nearer to the lens, which
## looks the same and never has a wall in between.
const LENS_SCALE := 0.4

var _rng := RandomNumberGenerator.new()
var _root: Node3D     # the whole body (hips height, lean)
var _spine: Node3D
var _neck: Node3D
## The neck's own mesh (hidden while the long neck stands in for it, Mode.NECK).
var _neck_mesh: MeshInstance3D
var _head_out := false
var _reach_basis := Basis()
## Charging at you after its head found you: the grin split wide, not the scream.
var grin := false
var _head: Node3D
var _rig: LooseRig
var _mask: MeshInstance3D
var _face_mat: StandardMaterial3D
var _arm: Array[Node3D] = []    # [left, right] shoulders
var _fore: Array[Node3D] = []
var _hand: Array[Node3D] = []
var _fingers: Array = []        # per hand: [finger pivots]
var _leg: Array[Node3D] = []
## A second, thinner pair of arms, lower down the body (it should not have them).
var _arm2: Array[Node3D] = []
var _fore2: Array[Node3D] = []
var _shin: Array[Node3D] = []
var _skin_mat: StandardMaterial3D
var _neck_mat: StandardMaterial3D
var _hair_mat: StandardMaterial3D
var _meshes: Array[GeometryInstance3D] = []
var _hair_locks: Array[Node3D] = []
var _coat: Array[Node3D] = []
var _finger_joints: Array[Node3D] = []
var _head_yaw := 0.0
var _pricks: Array[MeshInstance3D] = []
var _ribs: Node3D
# What makes it wrong to watch: the head snapping to an angle and holding
# it, the body lurching, a joint bending the wrong way for a frame, the
# fingers twitching one by one, its face changing when it should not.
var _snap := Vector3.ZERO
var _snap_now := Vector3.ZERO
var _snap_left := 0.0
var _snap_in := 2.0
var _lurch := 0.0
var _wrong := ""
var _wrong_left := 0.0
var _twitch_in := 0.0
var _finger_twitch := {}
var _mood := ""
var _mood_left := 0.0
var _mood_in := 3.0
var _glance := 0.0
var _glance_now := 0.0
var _head_rot := Vector3.ZERO
var _glance_in := 2.0
# The clip playing: how long for, how far through its stride (0..1), how
# fast it moves; and what is left of the clip before in each joint.
var _clip := -1
var _clip_t := 0.0
var _phase := 0.0
var _cycle_last := INF
var _ahead := 0.0
var _speed := 0.0
var _pitch := 0.0       # leaning into it as it starts, back as it stops
var _pitch_speed := 0.0
var _bank := 0.0        # leaning into its turns
var _yaw_last := 0.0
var _wind := 0.0        # the hair and the rags, dragged behind
var _hitch := 0.0       # the tape skipping: held a moment, then caught up
var _hitch_in := 1.0
var _shudder := 0.0
var _shudder_in := 5.0
var _joints := {}       # name -> pivot
var _springs := {}      # name -> its SPRINGS
var _shown := {}        # name -> the rotation shown (Quaternion)
var _left := {}         # name -> what is left of the clip before (rotation vector)
var _left_speed := {}
var _hips_left := Vector3.ZERO
var _hips_speed := Vector3.ZERO
var _look := Quaternion.IDENTITY  # where its head points in the world, following
var _looking := false
var _face_now := PackedFloat32Array()
var _lens_light: OmniLight3D
var _layers := 1
var _face := -1
var _t := 0.0
## What it showed last (Replay records it).
var shown_yaw := 0.0


## How much its face shows by itself (0..1): the moment before it strikes
## (Entity.face_clear), so the camcorder gets it and not a black smear.
var face_light := 0.0
const FACE_LIGHT := 0.2


func _ready() -> void:
	_rng.seed = 4242
	# Its black: matte, like soot and tar; only the ridges catch a light.
	_skin_mat = StandardMaterial3D.new()
	_skin_mat.albedo_texture = load(BODY)
	_skin_mat.normal_enabled = true
	_skin_mat.normal_texture = load(BODY_NORMAL)
	_skin_mat.normal_scale = 1.2
	_skin_mat.roughness = 0.78
	_skin_mat.metallic_specular = 0.3
	_skin_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	_skin_mat.emission_enabled = true
	_skin_mat.emission = Color.BLACK
	# The long neck is a tube drawn each frame, without texture coordinates.
	_neck_mat = StandardMaterial3D.new()
	_neck_mat.albedo_texture = load(SKIN)
	_neck_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	_neck_mat.uv1_triplanar = true
	_neck_mat.uv1_scale = Vector3(3, 3, 3)
	_neck_mat.emission_enabled = true
	_neck_mat.emission = Color.BLACK
	_hair_mat = StandardMaterial3D.new()
	_hair_mat.albedo_texture = load(HAIR)
	_hair_mat.albedo_color = Color(0.5, 0.45, 0.45)
	_hair_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	_hair_mat.alpha_scissor_threshold = 0.35
	_hair_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_hair_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	_hair_mat.roughness = 0.85
	_hair_mat.metallic_specular = 0.25
	_build()


# --- building ---------------------------------------------------------------------

func _build() -> void:
	var scene := (load(MODEL) as PackedScene).instantiate() as Node3D
	add_child(scene)
	_rig = LooseRig.new(scene, self, _parent_of)
	var joints := _rig.joints
	_root = joints["Hips"]
	_spine = joints["Spine"]
	_ribs = joints["Ribs"]
	_neck = joints["Neck"]
	_head = joints["Head"]
	for i in 2:
		var side := -1.0 if i == 0 else 1.0
		_leg.append(joints["Leg%d" % i])
		_shin.append(joints["Shin%d" % i])
		_arm.append(joints["Arm%d" % i])
		_fore.append(joints["Fore%d" % i])
		_hand.append(joints["Hand%d" % i])
		_arm2.append(joints["ArmB%d" % i])
		_fore2.append(joints["ForeB%d" % i])
		var fingers: Array[Node3D] = []
		for f in 5:
			var finger: Node3D = joints["Finger%d_%d_0" % [i, f]]
			finger.rotation.z = (-0.25 + f * 0.17) * side if f < 4 else 0.9 * -side
			fingers.append(finger)
			for seg: int in [1, 2]:
				_finger_joints.append(joints["Finger%d_%d_%d" % [i, f, seg]])
		_fingers.append(fingers)
	for bone: String in joints:
		if bone.begins_with("Hair"):
			_hair_locks.append(joints[bone])
		elif bone.begins_with("Rag"):
			_coat.append(joints[bone])
	for m: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		_meshes.append(m)
		match String(m.name):
			"Mask":
				_mask = m
			"OwnNeck":
				_neck_mesh = m
				m.material_override = _skin_mat
			"Locks":
				m.material_override = _hair_mat
			_:
				m.material_override = _skin_mat
	# The mask: old plaster, matte where the glaze is gone.
	_mask.reparent(_head, false)
	_mask.transform = Transform3D.IDENTITY
	_face_mat = StandardMaterial3D.new()
	_face_mat.normal_enabled = true
	_face_mat.normal_texture = load(MASK_NORMAL)
	_face_mat.normal_scale = 1.3
	_face_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_face_mat.roughness = 0.8
	_face_mat.metallic_specular = 0.35
	_face_mat.emission_enabled = true
	_face_mat.emission_energy_multiplier = 0.05
	_mask.material_override = _face_mat
	# Behind the eye holes, only dark (it looked better without eyes:
	# user 2026-10-27); in the lunge, a pinprick of light deep in each.
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.albedo_color = Color(1.0, 0.95, 0.85)
	for side: float in [-1.0, 1.0]:
		var prick := MeshInstance3D.new()
		var dot := SphereMesh.new()
		dot.radius = 0.004
		dot.height = 0.008
		dot.radial_segments = 6
		dot.rings = 3
		prick.mesh = dot
		prick.material_override = glow
		prick.position = EYE * Vector3(side, 1, 1)
		prick.visible = false
		_head.add_child(prick)
		_meshes.append(prick)
		_pricks.append(prick)
	_joints = {"pelvis": _root, "spine": _spine, "neck": _neck, "head": _head, "leg0": _leg[0], "leg1": _leg[1], "shin0": _shin[0], "shin1": _shin[1],
			"arm0": _arm[0], "arm1": _arm[1], "fore0": _fore[0], "fore1": _fore[1], "hand0": _hand[0], "hand1": _hand[1],
			"arm2_0": _arm2[0], "arm2_1": _arm2[1], "fore2_0": _fore2[0], "fore2_1": _fore2[1]}
	for k: String in _joints:
		_springs[k] = SPRINGS[k.rstrip("0123_")]
		_left[k] = Vector3.ZERO
		_left_speed[k] = Vector3.ZERO
	_face_now.resize(FACES.size())
	_set_face("smile")
	_rig.sync()


## "Shin1" hangs from "Leg1", "Finger0_2_1" from "Finger0_2_0", "Hair3" from the head.
static func _parent_of(bone: String) -> String:
	if bone.begins_with("Finger"):
		var p := bone.split("_")
		return "%s_%s_%d" % [p[0], p[1], int(p[2]) - 1] if p[2] != "0" else "Hand" + p[0].right(1)
	var kind := bone.rstrip("0123456789")
	var parent: String = PARENTS.get(kind, "")
	return parent + bone.substr(kind.length()) if parent in ["Leg", "Arm", "Fore", "ArmB"] else parent


func set_layers(layers: int) -> void:
	_layers = layers
	for m in _meshes:
		m.layers = layers


func set_shadows(on: bool) -> void:
	for m in _meshes:
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if on else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## Its face goes to `face`: quickly, not at once (`delta`; INF: at once).
func _set_face(face: String, delta := INF) -> void:
	var i := maxi(0, FACES.find(face))
	if i != _face:
		_face = i
		var open := face == "open"
		_face_mat.albedo_texture = load(MASK_RED if open else MASK)
		_face_mat.emission_texture = _face_mat.albedo_texture
		# The lunge: a pinprick of light in each hole.
		for d in _pricks:
			d.visible = open
	for k in range(1, FACES.size()):
		var want := 1.0 if k == i else 0.0
		var now := move_toward(_face_now[k], want, delta * (16.0 if face == "open" or face == "scream" else 9.0))
		if now != _face_now[k]:
			_face_now[k] = now
			_mask.set("blend_shapes/" + FACES[k], now)


# --- moving ------------------------------------------------------------------------

## Each frame: the pose to hold (Entity.Pose or EntityAnim.Clip), how far along a walk or
## gallop it is (`cycle`, metres walked), where it faces (`yaw`), who
## looks at it (`eye`), on the ceiling or not, its tint (how lit it is, the
## burn, the rage) and size; `jerky` when it runs at you (the tape
## skips); `aware` when it is after them (only then does its head turn to
## whoever looks: otherwise it looks where it goes, and about); `talking`
## while its voice plays (the mask's mouth works).
func drive(delta: float, p: int, cycle: float, yaw: float, eye: Vector3, ceiling: bool, tint: Color, size: float, jerky: bool,
		aware := false, talking := false) -> void:
	_t += delta
	shown_yaw = yaw
	scale = Vector3.ONE * size
	_advance(delta, p, cycle, yaw, jerky)
	_twitches(delta)
	_set_face(_face_for(p, aware, talking, eye), delta)
	var want := _ceiling() if ceiling else EntityAnim.sample(p, _clip_t, _phase, _speed)
	# Starting, stopping, turning: the trunk goes with it, the neck a little
	# the other way.
	var shiver := sin(_t * 71.0) * 0.05 * _shudder
	if not ceiling:
		want.spine = want.get("spine", Vector3.ZERO) + Vector3(_pitch + shiver, 0.0, _bank + shiver)
		want.neck = want.get("neck", Vector3.ZERO) - Vector3(_pitch * 0.5 - shiver, 0.0, _bank * 0.5)
	if ceiling:
		# Pressed flat against it, its face hanging down at you.
		rotation = Vector3(-PI / 2, yaw, 0.0)
		position = Vector3(0.0, Level.HEIGHT - 0.3, 0.0) - Basis(Vector3.UP, yaw) * Vector3(0, 0, -1.0)
	else:
		rotation = Vector3(0.0, yaw, _lurch)
		position = Vector3.ZERO
	# The second arms: folded up against it, fingers working, reaching when
	# the others reach (a beat late), twitching on their own.
	for side in 2:
		var main: Vector3 = want.get("arm%d" % side, Vector3.ZERO)
		var out := -0.45 if side == 0 else 0.45
		want["arm2_%d" % side] = main * 0.6 + Vector3(0.55 + sin(_t * 2.3 + side) * 0.18, 0.0, out)
		want["fore2_%d" % side] = Vector3(1.3 + sin(_t * 3.1 + side * 2.0) * 0.25, 0.0, 0.0)
	_show(delta, p + (1000 if ceiling else 0), want)
	var lean := -_spine.rotation.x
	# It breathes: the ribs swell, slow and too deep.
	_ribs.scale = Vector3(1.0 + sin(_t * 1.6) * 0.05, 1.0, 1.0 + sin(_t * 1.6) * 0.09)
	# Fingers: each a little after the one before, twitching one by one.
	var fan: float = want.get("fan", 0.0)
	for h in 2:
		var curl: float = want.get("curl%d" % h, 0.45)
		var side := -1.0 if h == 0 else 1.0
		for i in 5:
			var late := minf(1.0, delta * (20.0 - i * 2.5))
			var tw: float = _finger_twitch.get(h * 5 + i, 0.0)
			var f: Node3D = _fingers[h][i]
			f.rotation.x = lerpf(f.rotation.x, curl - 0.1 + tw, late)
			if i < 4:
				f.rotation.z = lerpf(f.rotation.z, (-0.25 + i * 0.17) * side * (1.0 + 0.7 * fan), late)
			for seg in 2:
				var k: Node3D = _finger_joints[(h * 5 + i) * 2 + seg]
				k.rotation.x = lerpf(k.rotation.x, 0.1 + curl * 1.1 + tw * 0.8, late * 0.8)
	# The head: after you, it turns to you in the world (a head on a bent
	# neck still holds itself upright to look at you); otherwise it looks
	# where it goes, and glances about. Either way, now and then it snaps
	# over to an angle and holds it.
	_head_yaw = yaw
	var look_at_you := eye != Vector3.INF and (aware or ceiling) and p != EntityAnim.Clip.STAGGER
	var to_eye := eye - _head.global_position if eye != Vector3.INF else Vector3.ZERO
	if look_at_you and to_eye.length() > 0.1 and absf(to_eye.normalized().y) < 0.97:
		var look := Basis.looking_at(to_eye, Vector3.UP)
		var posed := _head.global_basis.orthonormalized()
		var keep := 0.55 if p == Entity.Pose.TILT else 0.2
		var q := Quaternion(look).slerp(Quaternion(posed), keep)
		if not _looking:
			_look = Quaternion(posed)
		_look = _look.slerp(q, 1.0 - exp(-delta * 13.0))
		_head.global_basis = Basis(_look).scaled(Vector3.ONE * size)
	elif not ceiling and p != EntityAnim.Clip.STAGGER:
		_glance_now = lerpf(_glance_now, _glance, 1.0 - exp(-delta * 7.0))
		_head.rotate_object_local(Vector3.UP, _glance_now)
	_looking = look_at_you
	# (Over in two or three frames, and let go of slowly.)
	_snap_now = _snap_now.lerp(_snap if _snap_left > 0.0 else Vector3.ZERO, 1.0 - exp(-delta * (32.0 if _snap_left > 0.0 else 8.0)))
	if _snap_now.length() > 0.002:
		_head.rotate_object_local(Vector3.FORWARD, _snap_now.z)
		_head.rotate_object_local(Vector3.RIGHT, _snap_now.x)
	var f := -_head.global_basis.z
	_head_yaw = atan2(-f.x, -f.z)
	# The hair and the coat hang straight down whatever the body does (bent
	# over, on all fours, upside down on the ceiling), and stir.
	var hang := lerpf(1.0, 0.45, clampf((lean - 0.5) / 0.7, 0.0, 1.0))
	for i in _hair_locks.size():
		_hang(_hair_locks[i], _head_yaw, sin(_t * 1.7 + i * 1.3) * 0.05 - _wind, size, 1.0, 0.6 if ceiling else 0.45)
	for i in _coat.size():
		_hang(_coat[i], yaw, sin(_t * 1.3 + i) * 0.05 - _wind, size, hang, 0.35)
	_rig.sync()
	# The burn and the rage show as a red glow in the black; otherwise it is
	# just black.
	var red := maxf(0.0, tint.r - maxf(tint.g, tint.b) * 1.2)
	_skin_mat.emission = Color(red, red * 0.12, red * 0.08) * 0.6
	_face_mat.albedo_color = Color(minf(1.0, 0.5 + tint.r * 1.2), minf(1.0, 0.5 + tint.g * 1.2), minf(1.0, 0.5 + tint.b * 1.2))
	_face_mat.emission_energy_multiplier = lerpf(0.03 + tint.v * 0.12, FACE_LIGHT, face_light)


## The clip's clocks: its time, its stride (by the metres walked: `cycle`),
## and what starting, stopping and turning do to the trunk.
func _advance(delta: float, p: int, cycle: float, yaw: float, jerky: bool) -> void:
	var walked := cycle - _cycle_last
	_cycle_last = cycle
	if walked < 0.0 or walked > 1.5:
		walked = 0.0  # (put somewhere else, or a copy starting)
	# (A replay gets it in steps, a dozen a second: smoothed, so it glides.)
	_ahead += walked
	var now := _ahead * (1.0 - exp(-delta * 18.0))
	_ahead -= now
	var speed_was := _speed
	_speed = lerpf(_speed, now / maxf(delta, 0.0001), 1.0 - exp(-delta * 12.0))
	# Running at you the tape skips now and then: held, then caught up.
	_hitch_in -= delta
	if jerky and _hitch_in <= 0.0:
		_hitch_in = _rng.randf_range(0.5, 1.6)
		_hitch = _rng.randf_range(0.05, 0.1)
	if _hitch > 0.0:
		_hitch -= delta
		_ahead += now
	else:
		_phase = fposmod(_phase + now / EntityAnim.stride_of(p), 1.0)
		_clip_t += delta
	var push := clampf((_speed - speed_was) / maxf(delta, 0.0001), -12.0, 12.0) * 0.035
	_pitch_speed += ((-push - _pitch) * 90.0 - _pitch_speed * 11.0) * minf(delta, 0.04)
	_pitch += _pitch_speed * minf(delta, 0.04)
	var turning := clampf(angle_difference(_yaw_last, yaw) / maxf(delta, 0.0001), -4.0, 4.0)
	_yaw_last = yaw
	_bank = lerpf(_bank, turning * 0.07, 1.0 - exp(-delta * 7.0))
	_wind = lerpf(_wind, clampf(_speed * 0.13, 0.0, 0.75), 1.0 - exp(-delta * 5.0))


## Puts every joint where the clip wants it, plus what is left of the clip
## before (see SPRINGS); then the feet (and hands) where they are planted.
func _show(delta: float, clip: int, want: Dictionary) -> void:
	var changed := clip != _clip
	var first := _clip < 0
	if changed:
		_clip = clip
		_clip_t = 0.0
		if clip == EntityAnim.Clip.GRAB:
			first = true  # (it is on you: no getting there)
	var hips: Vector3 = want.get("hips", Vector3(0, HIPS, 0))
	if changed:
		_hips_left = Vector3.ZERO if first else _root.position - hips
	var step := minf(delta, 0.04)
	_hips_speed += (-_hips_left * 160.0 - _hips_speed * 20.0) * step
	_hips_left += _hips_speed * step
	_root.position = hips + _hips_left
	for k: String in ["pelvis", "spine", "neck", "head"]:
		_turn(k, Quaternion.from_euler(want.get(k, Vector3.ZERO)), changed, first, step)
	_head_rot = _head.rotation
	var knee: float = want.get("knee", 0.05)
	for side in 2:
		var out := (-1.0 if side == 0 else 1.0)
		if want.has("foot%d" % side):
			var from := _root.transform * _leg[side].position
			var r := EntityAnim.reach(from, want["foot%d" % side], EntityAnim.THIGH, EntityAnim.SHIN, Vector3(knee * out, 0.0, -1.0), 1.0)
			var thigh := _root.basis.inverse() * r[0]
			_turn("leg%d" % side, thigh.get_rotation_quaternion(), changed, first, step)
			_turn("shin%d" % side, (r[0].inverse() * r[1]).get_rotation_quaternion(), changed, first, step)
		else:
			_turn("leg%d" % side, Quaternion.from_euler(want.get("leg%d" % side, Vector3.ZERO)), changed, first, step)
			_turn("shin%d" % side, Quaternion.from_euler(want.get("shin%d" % side, Vector3.ZERO)), changed, first, step)
		if want.has("palm%d" % side):
			var chest := _root.transform * _spine.transform
			var r := EntityAnim.reach(chest * _arm[side].position, want["palm%d" % side], EntityAnim.UPPER_ARM, EntityAnim.FOREARM, Vector3(0.7 * out, 0.4, 1.0), -1.0)
			_turn("arm%d" % side, (chest.basis.inverse() * r[0]).get_rotation_quaternion(), changed, first, step)
			_turn("fore%d" % side, (r[0].inverse() * r[1]).get_rotation_quaternion(), changed, first, step)
			# (The hand flat on the floor, whatever the arm does.)
			var palm := Basis(Vector3.RIGHT, 1.25)
			_turn("hand%d" % side, (r[1].inverse() * palm).get_rotation_quaternion(), changed, first, step)
		else:
			for part: String in ["arm%d", "fore%d", "hand%d"]:
				_turn(part % side, Quaternion.from_euler(want.get(part % side, Vector3.ZERO)), changed, first, step)
		for part: String in ["arm2_%d", "fore2_%d"]:
			_turn(part % side, Quaternion.from_euler(want.get(part % side, Vector3.ZERO)), changed, first, step)


## One joint to `to`, letting go of what is left of the clip before.
func _turn(k: String, to: Quaternion, changed: bool, first: bool, step: float) -> void:
	if k == _wrong and _wrong_left > 0.0:
		to = to.inverse()  # a joint bent the wrong way, for an instant
	var left: Vector3 = _left[k]
	if changed:
		left = Vector3.ZERO if first else _turn_vector((_shown[k] as Quaternion) * to.inverse())
		_left_speed[k] = Vector3.ZERO
	var spring: Array = _springs[k]
	var rate: float = spring[0]
	var v: Vector3 = _left_speed[k] + (-left * rate * rate - (_left_speed[k] as Vector3) * 2.0 * rate * float(spring[1])) * step
	left += v * step
	_left[k] = left
	_left_speed[k] = v
	var angle := left.length()
	var q := (Quaternion(left / angle, angle) * to if angle > 0.0005 else to).normalized()
	_shown[k] = q
	(_joints[k] as Node3D).quaternion = q


## A rotation as its axis times its angle, the short way round.
static func _turn_vector(q: Quaternion) -> Vector3:
	if q.w < 0.0:
		q = -q
	var angle := q.get_angle()
	return q.get_axis() * angle if angle > 0.0005 else Vector3.ZERO


## Flat against the ceiling, going along it hand over hand like a lizard.
func _ceiling() -> Dictionary:
	var a := _phase * TAU
	var go := clampf(_speed, 0.0, 1.0)
	var s := sin(a) * 0.45 * go
	return {"hips": Vector3.ZERO, "pelvis": Vector3(0, 0, 0.16 * cos(a) * go), "spine": Vector3(0, 0, -0.3 * cos(a) * go),
			"arm0": Vector3(1.6, 0, -1.3 + s), "arm1": Vector3(1.6, 0, 1.3 + s), "fore0": Vector3(1.0 - s, 0, 0), "fore1": Vector3(1.0 + s, 0, 0),
			"hand0": Vector3(-0.5, 0, 0), "hand1": Vector3(-0.5, 0, 0), "leg0": Vector3(-0.4, 0, -0.6 + s), "leg1": Vector3(-0.4, 0, 0.6 + s),
			"shin0": Vector3(1.3 + s, 0, 0), "shin1": Vector3(1.3 - s, 0, 0), "head": Vector3(-0.6, 0, 0), "neck": Vector3(-0.9, 0, 0),
			"curl0": 0.2, "curl1": 0.2, "fan": 1.0}


## The screamer, every frame after drive(GRAB): its face at the lens of
## `cam`, `t` seconds in, and a light on it (nothing else lights it: it is
## in the dark, a hand from the camera).
func hold_to_lens(cam: Transform3D, t: float, flicker: float) -> void:
	_set_face("open" if t >= EntityAnim.GRAB_SLAM else "beam")
	var at := EntityAnim.grab_face(t)
	var facing := cam.basis.orthonormalized() * Basis(Vector3.UP, PI)
	global_transform = Transform3D(facing.scaled(Vector3.ONE * LENS_SCALE), cam.origin)
	_head.global_basis = (facing * Basis.from_euler(Vector3(at[3], at[4], at[5]))).scaled(Vector3.ONE * LENS_SCALE)
	var face := _head.global_transform * Vector3(0, 0.1, -0.1)
	global_position += cam * (Vector3(at[1], at[2], -float(at[0])) * LENS_SCALE) - face
	for i in _hair_locks.size():
		_hang(_hair_locks[i], atan2(-_head.global_basis.z.x, -_head.global_basis.z.z) + PI, 0.0, LENS_SCALE, 1.0, 0.3)
	_rig.sync()
	if _lens_light == null:
		_lens_light = EntityAnim.lens_light(self, _layers)
	EntityAnim.aim_lens_light(_lens_light, cam, at[0], flicker)
	_face_mat.albedo_color = Color(0.85, 0.85, 0.85)
	_face_mat.emission_energy_multiplier = 0.06


func let_go_of_lens() -> void:
	if _lens_light:
		_lens_light.visible = false


## The wrongness between poses: the head snapping to an angle and holding
## it, the whole body lurching sideways, the head glancing about.
func _twitches(delta: float) -> void:
	_snap_in -= delta
	_snap_left -= delta
	if _snap_in <= 0.0:
		_snap_in = _rng.randf_range(1.2, 4.0)
		_snap_left = _rng.randf_range(0.15, 0.9)
		_snap = Vector3(_rng.randf_range(-0.35, 0.35), 0.0, _rng.randf_range(0.6, 1.3) * (-1.0 if _rng.randf() < 0.5 else 1.0))
	_lurch = move_toward(_lurch, 0.0, delta * 1.5)
	if _rng.randf() < delta * 0.25:
		_lurch = _rng.randf_range(-0.18, 0.18)
	_shudder = maxf(0.0, _shudder - delta * 1.8)
	_shudder_in -= delta
	if _shudder_in <= 0.0:
		_shudder_in = _rng.randf_range(4.0, 10.0)
		_shudder = 1.0
	_wrong_left -= delta
	_twitch_in -= delta
	if _twitch_in <= 0.0:
		_twitch_in = _rng.randf_range(0.08, 0.2)
		for i in 10:
			_finger_twitch[i] = _rng.randf_range(-0.4, 0.5) if _rng.randf() < 0.2 else 0.0
		# An instant with a joint bent the wrong way.
		if _rng.randf() < 0.03:
			_wrong = ["shin0", "shin1", "fore0", "fore1", "fore2_0", "fore2_1"][_rng.randi() % 6]
			_wrong_left = 0.07
	_glance_in -= delta
	if _glance_in <= 0.0:
		_glance_in = _rng.randf_range(1.5, 4.5)
		_glance = _rng.randf_range(-1.1, 1.1) if _rng.randf() < 0.6 else 0.0


## Its face: the pose's own; while it talks, the mouth working (open,
## shut); after you and close, the grin splits wide; and now and then,
## for a moment, an expression it should not have.
func _face_for(p: int, aware: bool, talking: bool, eye: Vector3) -> String:
	if p == EntityAnim.Clip.STAGGER:
		return "scream"
	var face: String = "smile" if p == EntityAnim.Clip.CREEP else ("open" if p == EntityAnim.Clip.GRAB else POSE_FACE[clampi(p, 0, POSE_FACE.size() - 1)])
	if face == "open":
		return face
	if grin:
		return "beam"
	if talking:
		return "scream" if int(_t * 7.0) % 2 == 0 else face
	if aware and eye != Vector3.INF and eye.distance_to(_head.global_position) < 4.0 and face != "scream":
		return "beam"
	_mood_in -= get_process_delta_time()
	_mood_left -= get_process_delta_time()
	if _mood_in <= 0.0:
		_mood_in = _rng.randf_range(2.0, 6.0)
		_mood_left = _rng.randf_range(0.25, 1.2)
		_mood = ["sad", "grin", "happy", "smile", "beam"][_rng.randi() % 5]
	if _mood_left > 0.0:
		return _mood
	return face


## Moves the whole puppet so its face is at `at` (Vector3.INF: back to its
## feet). For the lunge and the hiding place, where the face must be.
## Where its soot boils off (EntitySoot), in the world: the head, the
## spine, every joint of the long limbs, the hands and the feet. Fills
## `into` (sized by EntitySoot) so nothing is allocated each time.
func soot_points(into: PackedVector3Array) -> void:
	var at := [_head.to_global(Vector3(0, 0.15, 0)), _neck.global_position, _spine.to_global(Vector3(0, 0.2, 0)),
			_spine.to_global(Vector3(0, 0.5, 0)), _root.global_position]
	for i in 2:
		at.append(_arm[i].global_position)
		at.append(_fore[i].global_position)
		at.append(_hand[i].to_global(Vector3(0, -0.12, 0)))
		at.append(_hand[i].to_global(Vector3(0, -0.3, 0)))  # the long fingers
		at.append(_fore2[i].global_position)
		at.append(_shin[i].global_position)
		at.append(_shin[i].to_global(Vector3(0, -0.44, -0.06)))  # the feet
	for i in mini(at.size(), into.size()):
		into[i] = at[i]


const SOOT_POINTS := 19


## Where its neck leaves the body (the long neck starts here, Mode.NECK).
func neck_base() -> Vector3:
	return _neck.global_position


func skin_material() -> StandardMaterial3D:
	return _neck_mat


## Mode.NECK: its head is out on the end of the long neck, at `tip`,
## looking along `dir` (or at `look` when it has found someone: then its
## grin splits). Vector3.INF: back on its
## body. Call after drive() each frame.
func reach_head(tip: Vector3, dir: Vector3, look: Vector3, size: float) -> void:
	var out := tip != Vector3.INF
	if out != _head_out:
		_head_out = out
		_neck_mesh.visible = not out
		if not out:
			# Back on its own neck, where it belongs (drive() only turns it).
			_head.position = Vector3(0, NECK, 0)
			_head.rotation = _head_rot
			_reach_basis = Basis()
			_rig.sync()
	if not out:
		return
	# Searching, it looks slowly from side to side, a little down (where
	# you would be); found you, it turns its face to you and holds it.
	var face := look - tip if look != Vector3.INF else dir
	if look == Vector3.INF:
		face = Vector3(face.x, 0.0, face.z)
		face = (face.normalized() if face.length() > 0.05 else -_head.global_basis.z).rotated(Vector3.UP, sin(_t * 0.55) * 1.1)
		face.y = -0.35
	face = face.normalized()
	if absf(face.y) > 0.95:
		face = Vector3(face.x + 0.2, face.y, face.z).normalized()
	var want := Basis.looking_at(face, Vector3.UP)
	if _reach_basis == Basis():
		_reach_basis = want
	_reach_basis = _reach_basis.slerp(want, minf(1.0, get_process_delta_time() * (9.0 if look != Vector3.INF else 3.0))).orthonormalized()
	_head.global_transform = Transform3D(_reach_basis.scaled(Vector3.ONE * size), tip - _reach_basis.y * 0.12 * size)
	_set_face("beam" if look != Vector3.INF else "smile")
	var f := -_head.global_basis.z
	for i in _hair_locks.size():
		_hang(_hair_locks[i], atan2(-f.x, -f.z), sin(_t * 1.7 + i * 1.3) * 0.05, size, 1.0, 0.45)
	_rig.sync()


func anchor_face(at: Vector3, weight := 1.0) -> void:
	if at == Vector3.INF:
		return
	var face := _head.global_position + _head.global_transform.basis.y * 0.07
	position += (at - face) * weight  # (the entity itself is never turned nor scaled)


## A lock of hair (or a rag) hanging from where it grows, half way to straight
## down in the world, whatever the body under it is doing.
func _hang(pivot: Node3D, yaw: float, sway: float, size: float, length: float, weight := 0.55) -> void:
	var down := Basis.from_euler(Vector3(sway, yaw, 0.0))
	var grown := (pivot.get_parent() as Node3D).global_basis.orthonormalized()
	pivot.global_basis = grown.slerp(down, weight).scaled(Vector3(size, size * length, size))
