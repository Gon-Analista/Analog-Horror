class_name EntityModel
extends Node3D
## La Visita in 3D (the game's; the drawings stay for the TV and the end): the
## same creature as the "nueva" drawing, as a stop-motion puppet. Modelled in
## Blender (tools/gen_visita_3d.py -> visita.glb): a starved black body with
## its ribs and spine showing, arms far too long, a second pair it should not
## have, long knuckled fingers with claws, black hair and rags hanging off it,
## and a cracked plaster mask with real holes for the eyes and real teeth,
## whose expressions are blend shapes.
## The joints are plain pivots (LooseRig), animated by poses (one per
## Entity.Pose) that it moves between in jerks, a few times a second, never
## quite still (it "boils" like the drawing). The head always turns to
## whoever looks at it.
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
## How often it moves to its next held pose (stop-motion), and how much it
## shakes between them.
const STEP_FPS := 10.0
const BOIL := 0.06
## Its proportions (as modelled): hips this high, the neck this long.
const HIPS := 0.94
const NECK := 0.5
## What each joint hangs from (fingers, hair and rags: see _parent_of).
const PARENTS := {"Spine": "Hips", "Ribs": "Spine", "Neck": "Spine", "Head": "Neck", "Leg": "Hips", "Shin": "Leg",
		"Arm": "Spine", "Fore": "Arm", "Hand": "Fore", "ArmB": "Spine", "ForeB": "ArmB", "Hair": "Head", "Rag": "Spine"}
## Unlisted in a pose: the neck juts forward.
const REST := {"neck": Vector3(-0.45, 0, 0)}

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
var _snap_left := 0.0
var _snap_in := 2.0
var _lurch := 0.0
var _wrong := ""
var _finger_twitch := {}
var _mood := ""
var _mood_left := 0.0
var _mood_in := 3.0
var _glance := 0.0
var _head_rot := Vector3.ZERO
var _glance_in := 2.0
var _held := {}       # joint -> rotation being shown (stepped)
var _step_in := 0.0
var _face := -1
var _face_frame := 0
var _face_frame_shown := -1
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
	_set_face("smile", 0)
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
	for m in _meshes:
		m.layers = layers


func set_shadows(on: bool) -> void:
	for m in _meshes:
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if on else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _set_face(face: String, frame: int) -> void:
	var i := maxi(0, FACES.find(face))
	if i == _face and frame == _face_frame_shown:
		return
	_face = i
	_face_frame_shown = frame
	var open := face == "open"
	_face_mat.albedo_texture = load(MASK_RED if open else MASK)
	_face_mat.emission_texture = _face_mat.albedo_texture
	# Swapped whole, like a stop-motion face (it never slides into another),
	# a hair different from one frame to the next.
	for k in range(1, FACES.size()):
		_mask.set("blend_shapes/" + FACES[k], (1.0 if frame == 0 else 0.93) if k == i else 0.0)
	# The lunge: a pinprick of light in each hole.
	for d in _pricks:
		d.visible = open


# --- poses ------------------------------------------------------------------------

## Joint rotations (radians) of each pose, and the body: hips height,
## lean, neck length. Unlisted joints are at rest.
static func _pose(p: int, cycle: float) -> Dictionary:
	var s := sin(cycle)
	var c := cos(cycle)
	match p:
		Entity.Pose.REACH:  # one arm out towards you, the fingers spread
			return {"arm1": -Vector3(-1.5, 0, -0.1), "fore1": -Vector3(-0.2, 0, 0), "arm0": -Vector3(0.1, 0, 0.15),
					"head": Vector3(0.1, 0, 0.2), "lean": 0.15, "spread": 1.0}
		Entity.Pose.TILT:  # the head on its side, far too far
			return {"head": Vector3(0, 0, 1.25), "neck": Vector3(0, 0, 0.5), "arm0": -Vector3(0, 0, 0.1), "arm1": -Vector3(0, 0, -0.1), "lean": 0.05}
		Entity.Pose.PEEK:  # bent forward, the hands by its face
			return {"lean": 0.7, "neck": Vector3(-0.5, 0, 0), "head": Vector3(-0.3, 0, 0), "arm0": Vector3(1.0, 0, -0.55), "arm1": Vector3(1.0, 0, 0.55),
					"fore0": Vector3(1.9, 0, 0), "fore1": Vector3(1.9, 0, 0), "hips": 1.0, "leg0": -Vector3(-0.5, 0, 0), "leg1": -Vector3(-0.5, 0, 0),
					"shin0": -Vector3(0.9, 0, 0), "shin1": -Vector3(0.9, 0, 0), "spread": 1.0}
		Entity.Pose.CROUCH:  # squatting, knees up by its head, arms hanging to the floor
			return {"hips": 0.55, "leg0": -Vector3(-2.2, 0, 0.3), "leg1": -Vector3(-2.2, 0, -0.3), "shin0": -Vector3(2.5, 0, 0), "shin1": -Vector3(2.5, 0, 0),
					"lean": 0.5, "arm0": -Vector3(-0.3, 0, 0.2), "arm1": -Vector3(-0.3, 0, -0.2), "head": Vector3(-0.2, 0, 0.2)}
		Entity.Pose.LUNGE:  # at your face: arms flung wide, the head down at you
			return {"hips": 0.9, "lean": 0.75, "neck": Vector3(-0.4, 0, 0), "head": Vector3(0.35, 0, 0),
					"arm0": -Vector3(-2.4, 0, 0.9), "arm1": -Vector3(-2.4, 0, -0.9), "fore0": -Vector3(-0.6, 0, 0), "fore1": -Vector3(-0.6, 0, 0),
					"leg0": -Vector3(-0.6, 0, 0), "leg1": -Vector3(0.3, 0, 0), "shin0": -Vector3(0.8, 0, 0), "shin1": -Vector3(0.4, 0, 0), "spread": 1.0}
		Entity.Pose.CRAWL:  # flat on its belly, dragging itself on its arms
			return {"hips": 0.22, "lean": 1.45, "neck": Vector3(-1.1, 0, 0), "head": Vector3(-0.2, 0, 0),
					"arm0": -Vector3(-2.6 + s * 0.4, 0, 0.3), "arm1": -Vector3(-2.6 - s * 0.4, 0, -0.3), "fore0": -Vector3(-0.8, 0, 0), "fore1": -Vector3(-0.8, 0, 0),
					"leg0": -Vector3(0.1, 0, 0.15), "leg1": -Vector3(0.1, 0, -0.15), "spread": 0.6}
		Entity.Pose.WALK:  # long stiff steps, the arms dangling, swinging late
			return {"leg0": -Vector3(-0.5 * s, 0, 0), "leg1": -Vector3(0.5 * s, 0, 0), "shin0": -Vector3(maxf(0.0, c) * 0.7, 0, 0), "shin1": -Vector3(maxf(0.0, -c) * 0.7, 0, 0),
					"arm0": -Vector3(0.35 * s, 0, 0.08), "arm1": -Vector3(-0.35 * s, 0, -0.08), "lean": 0.12, "hips": 1.0 - absf(c) * 0.03,
					"head": Vector3(0, 0, 0.12 * s)}
		Entity.Pose.GALLOP:  # on all fours, too fast, the back arched
			return {"hips": 0.78, "lean": 1.25, "neck": Vector3(-0.9, 0, 0),
					"arm0": -Vector3(-1.4 + s * 0.8, 0, 0.1), "arm1": -Vector3(-1.4 + s * 0.8, 0, -0.1), "fore0": -Vector3(-0.2, 0, 0), "fore1": -Vector3(-0.2, 0, 0),
					"leg0": -Vector3(-0.9 - s * 0.8, 0, 0), "leg1": -Vector3(-0.9 - s * 0.8, 0, 0), "shin0": -Vector3(1.4, 0, 0), "shin1": -Vector3(1.4, 0, 0)}
		Entity.Pose.STRETCH:  # stock still, leaning, staring (its neck only grows out in Mode.NECK: user 2026-12-11)
			return {"lean": 0.2, "neck": Vector3(-1.2, 0, 0), "head": Vector3(0.25, 0, 0.1), "arm0": -Vector3(0, 0, 0.05), "arm1": -Vector3(0, 0, -0.05)}
		Entity.Pose.RUN:  # upright, arms out at you, the knees high
			return {"leg0": -Vector3(-1.0 * s, 0, 0), "leg1": -Vector3(1.0 * s, 0, 0), "shin0": -Vector3(maxf(0.0, c) * 1.4, 0, 0), "shin1": -Vector3(maxf(0.0, -c) * 1.4, 0, 0),
					"arm0": -Vector3(-1.4 + s * 0.3, 0, 0.35), "arm1": -Vector3(-1.4 - s * 0.3, 0, -0.35), "fore0": -Vector3(-0.3, 0, 0), "fore1": -Vector3(-0.3, 0, 0),
					"lean": 0.35, "hips": 0.97 - absf(c) * 0.05, "head": Vector3(0.2, 0, 0), "spread": 1.0}
	# STAND: hanging there, arms down to its knees, the head a little on one side.
	return {"head": Vector3(0.05, 0, -0.15), "arm0": -Vector3(0.05, 0, 0.08), "arm1": -Vector3(0.05, 0, -0.08), "lean": 0.08}


## Each frame: the pose to hold (Entity.Pose), how far along a walk or
## gallop it is (`cycle`, metres walked), where it faces (`yaw`), who
## looks at it (`eye`), on the ceiling or not, its tint (how lit it is, the
## burn, the rage) and size; `jerky` when it runs at you (the stride
## jumps); `aware` when it is after them (only then does its head turn to
## whoever looks: otherwise it looks where it goes, and about); `talking`
## while its voice plays (the mask's mouth works).
func drive(delta: float, p: int, cycle: float, yaw: float, eye: Vector3, ceiling: bool, tint: Color, size: float, jerky: bool,
		aware := false, talking := false) -> void:
	_t += delta
	shown_yaw = yaw
	scale = Vector3.ONE * size
	var stride := cycle / (0.5 if p == Entity.Pose.GALLOP else 0.85) * PI
	var want := _pose(p, stride)
	# Stop-motion: it moves to its pose in held steps, a little off each
	# time; now and then it freezes, then jumps on.
	_step_in -= delta
	var step := _step_in <= 0.0
	if step:
		_step_in = 1.0 / STEP_FPS * (_rng.randf_range(0.6, 2.2) if jerky else _rng.randf_range(0.8, 1.3))
		if _rng.randf() < 0.05:
			_step_in += _rng.randf_range(0.25, 0.6)  # a held frame, too long
		_face_frame = (_face_frame + 1) % 2
		# A frame with a joint bent the wrong way.
		_wrong = ["shin0", "shin1", "fore0", "fore1", "neck", "fore2_0", "fore2_1"][_rng.randi() % 7] if _rng.randf() < 0.08 else ""
		for i in 10:
			_finger_twitch[i] = _rng.randf_range(-0.5, 0.6) if _rng.randf() < 0.25 else 0.0
	_twitches(delta)
	_set_face(_face_for(p, aware, talking, eye), _face_frame)
	# Ceiling: pressed flat against it, its face hanging down at you.
	if ceiling:
		want = {"arm0": -Vector3(-1.6, 0, 1.3), "arm1": -Vector3(-1.6, 0, -1.3), "fore0": -Vector3(-1.0, 0, 0), "fore1": -Vector3(-1.0, 0, 0),
				"leg0": -Vector3(0.4, 0, 0.6), "leg1": -Vector3(0.4, 0, -0.6), "shin0": -Vector3(-1.3, 0, 0), "shin1": -Vector3(-1.3, 0, 0),
				"head": Vector3(-0.6, 0, 0), "neck": Vector3(-0.9, 0, 0), "spread": 1.0}
		rotation = Vector3(-PI / 2, yaw, 0.0)
		position = Vector3(0.0, Level.HEIGHT - 0.3, 0.0) - Basis(Vector3.UP, yaw) * Vector3(0, 0, -1.0)
		_root.position.y = 0.0
	else:
		rotation = Vector3(0.0, yaw, _lurch)
		position = Vector3.ZERO
	# The second arms: folded up against it, fingers working, reaching when
	# the others reach (a beat late), twitching on their own.
	for side in 2:
		var main: Vector3 = want.get("arm%d" % side, REST.get("arm%d" % side, Vector3.ZERO))
		var out := -0.45 if side == 0 else 0.45
		want["arm2_%d" % side] = main * 0.6 + Vector3(0.55 + sin(_t * 2.3 + side) * 0.18, 0.0, out)
		want["fore2_%d" % side] = Vector3(1.3 + sin(_t * 3.1 + side * 2.0) * 0.25, 0.0, 0.0)
	var joints := {"leg0": _leg[0], "leg1": _leg[1], "shin0": _shin[0], "shin1": _shin[1], "arm0": _arm[0], "arm1": _arm[1],
			"fore0": _fore[0], "fore1": _fore[1], "neck": _neck, "head": _head,
			"arm2_0": _arm2[0], "arm2_1": _arm2[1], "fore2_0": _fore2[0], "fore2_1": _fore2[1]}
	for k: String in joints:
		var target: Vector3 = want.get(k, REST.get(k, Vector3.ZERO))
		if step:
			target += Vector3(_rng.randf_range(-1, 1), _rng.randf_range(-1, 1), _rng.randf_range(-1, 1)) * BOIL
			if k == _wrong:
				target = -target * 1.3 + Vector3(0.4 if k.begins_with("shin") else -0.4, 0, 0)
			_held[k] = target
		var held: Vector3 = _held.get(k, target)
		if k == "head":
			# (Kept apart: the look, the glances and the snaps go on top of it
			# each frame, never into it.)
			_head_rot = _head_rot.lerp(held, minf(1.0, delta * (30.0 if jerky else 16.0)))
			_head.rotation = _head_rot
			continue
		var node: Node3D = joints[k]
		node.rotation = node.rotation.lerp(held, minf(1.0, delta * (30.0 if jerky else 16.0)))
	var lean: float = want.get("lean", 0.0)
	_spine.rotation.x = lerpf(_spine.rotation.x, -lean, minf(1.0, delta * 12.0))
	if not ceiling:
		_root.position.y = lerpf(_root.position.y, HIPS * float(want.get("hips", 1.0)), minf(1.0, delta * 12.0))
	# It breathes: the ribs swell, slow and too deep.
	_ribs.scale = Vector3(1.0 + sin(_t * 1.6) * 0.05, 1.0, 1.0 + sin(_t * 1.6) * 0.09)
	var neck_len: float = want.get("neck_len", 1.0)
	_neck.scale.y = lerpf(_neck.scale.y, neck_len, minf(1.0, delta * 3.0))
	_head.scale = Vector3.ONE / Vector3(1.0, _neck.scale.y, 1.0)  # (the head keeps its shape)
	# Fingers: curled at rest, spread wide when it reaches; twitching.
	var spread: float = want.get("spread", 0.0)
	for h in 2:
		for i in 5:
			var f: Node3D = _fingers[h][i]
			var tw: float = _finger_twitch.get(h * 5 + i, 0.0)
			f.rotation.x = lerpf(f.rotation.x, lerpf(0.45, -0.15, spread) + tw, minf(1.0, delta * 18.0))
	for j in _finger_joints.size():
		var k: Node3D = _finger_joints[j]
		k.rotation.x = lerpf(k.rotation.x, lerpf(0.55, 0.1, spread) + float(_finger_twitch.get(j % 10, 0.0)) * 0.8, minf(1.0, delta * 18.0))
	# The head: after you, it turns to you in the world (a head on a bent
	# neck still holds itself upright to look at you); otherwise it looks
	# where it goes, and glances about. Either way, now and then it snaps
	# over to an angle and holds it.
	_head_yaw = yaw
	var look_at_you := eye != Vector3.INF and (aware or ceiling)
	var to_eye := eye - _head.global_position if eye != Vector3.INF else Vector3.ZERO
	if look_at_you and to_eye.length() > 0.1 and absf(to_eye.normalized().y) < 0.97:
		var look := Basis.looking_at(to_eye, Vector3.UP)
		var posed := _head.global_basis.orthonormalized()
		var keep := 0.55 if p == Entity.Pose.TILT else 0.15
		var q := Quaternion(look).slerp(Quaternion(posed), keep)
		_head.global_basis = Basis(q).scaled(Vector3.ONE * size)
	elif not ceiling:
		_head.rotate_object_local(Vector3.UP, _glance)
	if _snap_left > 0.0:
		_head.rotate_object_local(Vector3.FORWARD, _snap.z)
		_head.rotate_object_local(Vector3.RIGHT, _snap.x)
	var f := -_head.global_basis.z
	_head_yaw = atan2(-f.x, -f.z)
	# The hair and the coat hang straight down whatever the body does (bent
	# over, on all fours, upside down on the ceiling), and stir.
	var hang := lerpf(1.0, 0.45, clampf((lean - 0.5) / 0.7, 0.0, 1.0))
	for i in _hair_locks.size():
		_hang(_hair_locks[i], _head_yaw, sin(_t * 1.7 + i * 1.3) * 0.05, size, 1.0, 0.6 if ceiling else 0.45)
	for i in _coat.size():
		_hang(_coat[i], yaw, sin(_t * 1.3 + i) * 0.05, size, hang, 0.35)
	_rig.sync()
	# The burn and the rage show as a red glow in the black; otherwise it is
	# just black.
	var red := maxf(0.0, tint.r - maxf(tint.g, tint.b) * 1.2)
	_skin_mat.emission = Color(red, red * 0.12, red * 0.08) * 0.6
	_face_mat.albedo_color = Color(minf(1.0, 0.5 + tint.r * 1.2), minf(1.0, 0.5 + tint.g * 1.2), minf(1.0, 0.5 + tint.b * 1.2))
	_face_mat.emission_energy_multiplier = lerpf(0.03 + tint.v * 0.12, FACE_LIGHT, face_light)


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
	_glance_in -= delta
	if _glance_in <= 0.0:
		_glance_in = _rng.randf_range(1.5, 4.5)
		_glance = _rng.randf_range(-1.1, 1.1) if _rng.randf() < 0.6 else 0.0


## Its face: the pose's own; while it talks, the mouth working (open,
## shut); after you and close, the grin splits wide; and now and then,
## for a moment, an expression it should not have.
func _face_for(p: int, aware: bool, talking: bool, eye: Vector3) -> String:
	var face: String = POSE_FACE[clampi(p, 0, POSE_FACE.size() - 1)]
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
			_head.scale = Vector3.ONE / Vector3(1.0, _neck.scale.y, 1.0)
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
	_set_face("beam" if look != Vector3.INF else "smile", _face_frame)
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
