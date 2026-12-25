class_name ViewModel
extends Node3D
## First-person hands, holding whatever the inventory puts in them (the
## flashlight in the left and the camcorder in the right at first; either
## can be in either hand, or a hand can be empty). Raising the camcorder
## brings it up to the eye from whichever hand holds it (then the view
## becomes the viewfinder). Bob with the steps, sway with the mouse. Quick
## gestures that never stop you: reaching down for something on the floor,
## pocketing a tape or a battery, and (R) sliding one into the camcorder. Only the local
## player has one; it lives on its own visual layer, lit by a tiny fill
## light that touches nothing else.

const LAYER_MASK := 4  # visual layer 3
const SLEEVE_TINT := Color(0.75, 0.75, 0.72)
## The skin of each of the crew, in the order of Net.COLORS (gen_crew_3d.py).
const SKINS := [Color8(222, 168, 138), Color8(178, 124, 92), Color8(236, 184, 152), Color8(138, 94, 68)]

## Poses in the RIGHT hand (the left one is the mirror image): position,
## rotation, and where the sleeve starts and which way the forearm goes from
## there (in the item's space, as the hands of hands.glb: gen_hands_3d.py prints them). Held low and close to the body,
## out to the sides: they frame the view instead of covering it.
const POSES := {
	"camcorder": [Vector3(0.27, -0.235, -0.31), Vector3(0.18, 0.6, -0.15), Vector3(0.0713, -0.0804, 0.0803), Vector3(0.245, -0.735, 0.633)],
	"flashlight": [Vector3(0.2, -0.152, -0.375), Vector3(0.14, 0.06, 0.1), Vector3(0.0625, -0.0837, 0.0762), Vector3(0.359, -0.619, 0.699)],
	"": [Vector3(0.24, -0.23, -0.3), Vector3(0.1, 0.3, 0.0), Vector3(0.0041, 0.0036, 0.125), Vector3(0.121, -0.202, 0.972)],
}
## What the hand brings up from the floor, in an empty hand and in a full one.
const CARRY := Vector3(0.0, -0.034, -0.04)
const CARRY_UNDER := Vector3(0.0, -0.067, -0.045)
## The torch is held tilted, as a wrist holds it; its beam goes where it
## should all the same (the turn of the right hand's one).
const BEAM := Vector3(0.06, 0.14, 0.0)
const CAM_UP := Vector3(0.03, -0.03, -0.16)
const GRAB_TIME := 0.34
const STOW_TIME := 0.2
const INSERT_TIME := 0.62

var raise := 0.0
var tint := SLEEVE_TINT
## side -> {"node", "arm" (hand and sleeve), "models": {item: Node3D}, "item", "carry"}
var _hands := {}
var _sway := Vector2.ZERO
var _bob := 0.0
var _t := 0.0
## The current gesture: "" / "grab" / "stow" / "take" / "insert", how far, which hand, what.
var _act := ""
var _act_t := 0.0
var _act_side := "right"
var _act_kind := ""


func _ready() -> void:
	for side: String in Inventory.HANDS:
		var node := Node3D.new()
		add_child(node)
		var arm := _arm()
		arm.scale.x = 1.0 if side == "right" else -1.0  # the hands are right hands
		node.add_child(arm)
		var models := {"camcorder": GearModels.camcorder(), "flashlight": GearModels.flashlight()}
		for item: String in models:
			node.add_child(models[item])
		var carry := Node3D.new()  # what the hand brings up from the floor
		carry.scale = Vector3.ONE * 0.75
		carry.visible = false  # only during a gesture; else it sits under the held item
		node.add_child(carry)
		carry.add_child(GearModels.battery())
		carry.add_child(GearModels.tape())
		_hands[side] = {"node": node, "arm": arm, "models": models, "item": "-", "carry": carry}
	for m in GearModels.meshes(self):
		m.layers = LAYER_MASK
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var fill := OmniLight3D.new()
	fill.light_cull_mask = LAYER_MASK
	fill.omni_range = 0.9
	fill.light_energy = 0.12
	fill.light_color = Color(0.9, 0.85, 0.8)
	fill.position = Vector3(0, 0.15, -0.1)
	add_child(fill)
	set_hands("flashlight", "camcorder")


## The skin that goes with the jacket's colour.
func _skin() -> Color:
	var i := Net.COLORS.find(tint)
	return SKINS[maxi(i, 0)]


## A hand and a sleeve reaching back towards the shoulder.
func _arm() -> Node3D:
	var arm := Node3D.new()
	var hand := MeshInstance3D.new()
	hand.name = "Hand"
	hand.material_override = GearModels.hand_material(_skin())
	arm.add_child(hand)
	var sleeve := MeshInstance3D.new()
	sleeve.name = "Sleeve"
	sleeve.mesh = GearModels.sleeve_mesh()
	sleeve.material_override = GearModels.gear_material(tint)
	arm.add_child(sleeve)
	return arm


## What each hand holds (from the inventory, every frame).
func set_hands(left: String, right: String) -> void:
	for side: String in Inventory.HANDS:
		var item := left if side == "left" else right
		var h: Dictionary = _hands[side]
		if h.item == item:
			continue
		h.item = item
		for key: String in h.models:
			(h.models[key] as Node3D).visible = key == item
		# The hand as it grips this item (an empty one is open, to reach).
		var pose: Array = POSES.get(item, POSES[""])
		var arm: Node3D = h.arm
		(arm.get_node("Hand") as MeshInstance3D).mesh = GearModels.hand_mesh(item if POSES.has(item) else "")
		(arm.get_node("Sleeve") as Node3D).transform = Transform3D(Basis.looking_at(-(pose[3] as Vector3)), pose[2])
		# What it brings up from the floor goes under what it already holds.
		(h.carry as Node3D).position = CARRY if item == "" else CARRY_UNDER


## Reaching down for something (Run, when a pickup is ours): "tape",
## "battery", "camcorder"... Quick, and it never stops you moving.
func play_grab(kind: String) -> void:
	_act = "grab"
	_act_t = 0.0
	_act_kind = kind
	_act_side = ""  # chosen on the next frame, with the hands as they are then
	Sfx.play(self, "grab", -8.0, randf_range(0.95, 1.08))


## A spare battery out of the pocket and into the camcorder (Run, on R).
func play_reload() -> void:
	_act = "take"
	_act_t = 0.0
	_act_kind = "battery"
	_act_side = ""


## The hand to grab with: an empty one, else the one without the camcorder.
func _free_side() -> String:
	for side: String in ["right", "left"]:
		if _hands[side].item == "":
			return side
	return "left" if _hands["right"].item == "camcorder" else "right"


## How far the view dips while reaching down (Player adds it to the eye).
func dip() -> float:
	return 0.05 * sin(PI * clampf(_act_t / GRAB_TIME, 0.0, 1.0)) if _act == "grab" else 0.0


func _cam_side() -> String:
	for side: String in Inventory.HANDS:
		if _hands[side].item == "camcorder":
			return side
	return ""


## Called by the player every frame.
func animate(delta: float, p_raise: float, speed: float, look_delta: Vector2, filming: bool) -> void:
	_t += delta
	raise = p_raise
	_sway = _sway.lerp(look_delta * 0.6, minf(1.0, delta * 8.0))
	_sway = _sway.limit_length(0.06)
	if speed > 0.3:
		_bob += delta * speed * 2.6
	var bob := Vector3(sin(_bob) * 0.012, -absf(cos(_bob)) * 0.014, 0.0) * (1.0 - raise)
	var sway := Vector3(-_sway.x, _sway.y, 0.0)
	var k := smoothstep(0.0, 1.0, raise)
	# Looking down, the hands go round the chest, not through it.
	var down := smoothstep(0.6, 1.3, asin(clampf(global_basis.z.normalized().y, -1.0, 1.0))) * (1.0 - k)
	_advance(delta)
	for side: String in Inventory.HANDS:
		var h: Dictionary = _hands[side]
		var node: Node3D = h.node
		var sgn := 1.0 if side == "right" else -1.0
		var item: String = h.item
		var pose: Array = POSES.get(item, POSES[""])
		var pos: Vector3 = _mirror(pose[0], sgn)
		var rot: Vector3 = _mirror_rot(pose[1], sgn)
		if item == "camcorder":
			pos = pos.lerp(_mirror(CAM_UP, sgn), k)
			rot = rot.lerp(Vector3.ZERO, k)
		else:  # out of the way of the viewfinder
			pos += Vector3(0.05 * sgn, -0.08, 0.05) * k
			rot += Vector3(0.2, -0.15 * sgn, 0.0) * k
		pos += bob * (1.0 if side == "right" else 1.2) + sway
		pos += Vector3(0.05 * sgn, 0.07, -0.03) * down
		var gesture := _gesture(side, sgn)
		node.position = pos + gesture[0]
		node.rotation = rot + gesture[1]
		# An empty hand is only seen while it does something.
		node.visible = (item != "" or (_act != "" and side == _act_side)) and not (item == "camcorder" and raise >= 0.93)
		(h.arm as Node3D).visible = node.visible
	for side: String in Inventory.HANDS:
		var tally := (_hands[side].models["camcorder"] as Node3D).get_node("Tally") as Node3D
		tally.visible = filming and fmod(_t, 1.0) < 0.6


func _advance(delta: float) -> void:
	if _act == "":
		return
	if _act_side == "":
		_act_side = _free_side()
		var hand: Node3D = _hands[_act_side].carry
		hand.get_child(0).visible = _act_kind == "battery"
		hand.get_child(1).visible = _act_kind == "tape"
		hand.visible = false
	_act_t += delta
	var carry: Node3D = _hands[_act_side].carry
	match _act:
		"grab":
			# The thing appears in the hand at the bottom of the reach.
			carry.visible = _act_t > GRAB_TIME * 0.45 and _act_kind in ["battery", "tape"]
			if _act_t >= GRAB_TIME:
				_act_t = 0.0
				if _act_kind in ["battery", "tape"]:
					_act = "stow"
					Sfx.play(self, "tape_pocket", -8.0)
				else:
					_end_act()
		"stow":
			# Left in the pocket at the bottom: the hand comes back without it.
			carry.visible = _act_t < STOW_TIME * 0.5
			if _act_t >= STOW_TIME:
				_end_act()
		"take":
			# The other way round: it comes up from the pocket with it.
			carry.visible = _act_t > STOW_TIME * 0.5
			if _act_t >= STOW_TIME:
				Sfx.play(self, "battery_insert", -6.0)
				_act_t = 0.0
				if _cam_side() != "" and raise < 0.1:
					_act = "insert"
				else:
					_end_act()
		"insert":
			(_hands[_act_side].carry as Node3D).visible = _act_t < INSERT_TIME * 0.45
			if _act_t >= INSERT_TIME or raise > 0.1:
				_end_act()


func _end_act() -> void:
	_act = ""
	_act_t = 0.0
	for side: String in Inventory.HANDS:
		(_hands[side].carry as Node3D).visible = false


## Extra offset (position, rotation) of a hand for the current gesture.
func _gesture(side: String, sgn: float) -> Array:
	var none := [Vector3.ZERO, Vector3.ZERO]
	match _act:
		"grab":
			if side != _act_side:
				return none
			var c := sin(PI * clampf(_act_t / GRAB_TIME, 0.0, 1.0))
			# Forward and towards the middle, the hand turned down to the floor
			# (not further: the forearm behind it would come up into view).
			return [Vector3(-0.13 * sgn, -0.02, -0.12) * c, Vector3(-0.35, 0.25 * sgn, 0.0) * c]
		"stow", "take":
			if side != _act_side:
				return none
			var c := clampf(_act_t / STOW_TIME, 0.0, 1.0)
			return [Vector3(0.05 * sgn, -0.25, 0.1) * sin(PI * c), Vector3(0.5, 0.0, 0.0) * sin(PI * c)]
		"insert":
			var c := sin(PI * clampf(_act_t / INSERT_TIME, 0.0, 1.0))
			if side == _cam_side():
				# The camcorder comes to the middle, turned to show its side.
				return [Vector3(-0.17 * sgn, 0.06, -0.04) * c, Vector3(0.1, -0.9 * sgn, 0.25 * sgn) * c]
			if side == _act_side:
				# The battery goes in at its back.
				return [Vector3(-0.15 * sgn, 0.08, -0.02) * c, Vector3(-0.2, 0.4 * sgn, 0.0) * c]
	return none


func _mirror(v: Vector3, sgn: float) -> Vector3:
	return Vector3(v.x * sgn, v.y, v.z)


func _mirror_rot(r: Vector3, sgn: float) -> Vector3:
	return Vector3(r.x, r.y * sgn, r.z * sgn)


## Where the beam starts (the flashlight's lamp), in global space; from the
## middle of the view if no hand holds it.
func light_transform() -> Transform3D:
	for side: String in Inventory.HANDS:
		if _hands[side].item == "flashlight":
			var sgn := 1.0 if side == "right" else -1.0
			var held := Basis.from_euler(_mirror_rot(POSES["flashlight"][1], sgn))
			var beam := held.inverse() * Basis.from_euler(_mirror_rot(BEAM, sgn))
			return (_hands[side].node as Node3D).global_transform * Transform3D(beam, Vector3(0, 0, -0.12))
	return global_transform * Transform3D(Basis(), Vector3(-0.2, -0.2, -0.3))
