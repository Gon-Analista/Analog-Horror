class_name Door
extends Area3D
## A door in a doorway (a "D" cell of the house), hinged at one post of the
## frame on one side; it swings 90 degrees into the passage. E opens or
## closes it (Run asks the host). Over some there is a transom window with
## its glass broken (Level builds it): the entity does not open those doors,
## it goes through the window, along the ceiling, and leaves them shut.
## No abusing it: it cannot be worked while it swings or right after
## (COOLDOWN), and it will not close on anyone standing in it or with the
## entity close by (it holds it). The entity opens a closed door in its way
## (slowly, creaking). Closed, the panel blocks the way, sight, the voice
## and the flash (it is on the world layer).
## The area itself is what the player's ray finds (prompt()).

const SWING_TIME := 0.5
const ENTITY_SWING_TIME := 1.1
const COOLDOWN := 0.9
const HELD_TIME := 0.5
const SLAM_TIME := 0.13
const WIDTH := 0.9
const HEIGHT := 2.04
const THICK := 0.045

var cell := Vector3i.ZERO
## The passage runs along `axis` (x or z); the panel sits at the face on
## `face` (+1/-1 along it) and is hinged on `hinge` (+1/-1 across it).
var axis := Vector2i(1, 0)
var face := 1
var hinge := 1
## A broken window over it: the entity's way through when it is shut.
var transom := false
var is_open := false
## 0 closed .. 1 open (animated on every machine).
var amount := 0.0
var _swing := SWING_TIME
## Someone holding it from the other side: seconds of it left.
var _held := 0.0
var _cool := 0.0
var _pivot: Node3D
var _open_angle := 0.0
## Which way it opens: into the passage (-1) or into the room on its side (+1),
## away from whoever opens it.
var swing := -1
var _angle_in := 0.0
var _angle_out := 0.0
## Room to open into the room: the floor beside the doorway on the hinge
## side is clear (else it always opens into the passage, never blocking).
var _can_open_out := false
var _leaf_shape: CollisionShape3D
var _audio: AudioStreamPlayer3D


func setup(p_cell: Vector3i, p_axis: Vector2i, p_face: int, p_hinge: int, p_transom: bool, start_open: bool) -> void:
	cell = p_cell
	axis = p_axis
	face = p_face
	hinge = p_hinge
	transom = p_transom
	is_open = start_open
	amount = 1.0 if start_open else 0.0


func _ready() -> void:
	add_to_group("doors")
	collision_layer = Tuning.LAYER_INTERACT
	collision_mask = 0
	monitoring = false
	var level := get_parent() as Level
	var n := Vector3(axis.x, 0, axis.y) * face
	var across := Vector3(-axis.y, 0, axis.x)
	position = level.center(cell)
	if is_open:
		swing = -1
	# The interact box: the whole doorway.
	# The interact box: a slab on the leaf's side of the doorway (not the
	# whole cell: it got in the way of looking at things past it).
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(0.9, HEIGHT, 0.3) if axis.y != 0 else Vector3(0.3, HEIGHT, 0.9)
	shape.shape = box
	shape.position = Vector3.UP * HEIGHT * 0.5 + n * 0.32
	add_child(shape)
	# The pivot at the hinge, just inside the frame on the `face` side.
	_pivot = Node3D.new()
	_pivot.position = n * (Level.CELL * 0.5 - 0.07) + across * hinge * (WIDTH * 0.5 + 0.01)
	add_child(_pivot)
	var closed_dir := -across * hinge      # from the hinge to the latch, closed
	_angle_in = closed_dir.signed_angle_to(-n, Vector3.UP)   # open into the passage
	_angle_out = closed_dir.signed_angle_to(n, Vector3.UP)   # ...or into the room
	_open_angle = _angle_in
	var front := cell + Vector3i(axis.x, 0, axis.y) * face
	var side := Vector3i(-axis.y, 0, axis.x) * hinge
	var out := Vector3i(axis.x, 0, axis.y) * face
	_can_open_out = true
	for c: Vector3i in [front, front + side, front + out, front + out + side]:
		if not level.is_walkable(c) or level.char_at(c) in ["D", "U", "S"]:
			_can_open_out = false
	var h := HEIGHT - (Level.LINTEL - Level.TRANSOM_LINTEL if transom else 0.0)
	var body := AnimatableBody3D.new()
	body.collision_layer = Tuning.LAYER_WORLD
	body.collision_mask = 0
	body.sync_to_physics = false  # (it follows the pivot at once; true left it behind)
	_pivot.add_child(body)
	var bshape := CollisionShape3D.new()
	var bbox := BoxShape3D.new()
	bbox.size = _sized(closed_dir, WIDTH, THICK, h)
	bshape.shape = bbox
	bshape.position = closed_dir * WIDTH * 0.5 + Vector3.UP * h * 0.5
	body.add_child(bshape)
	_leaf_shape = bshape
	_build_panel(level, body, closed_dir)
	_audio = AudioStreamPlayer3D.new()
	_audio.bus = "Effects"
	_audio.unit_size = 3.0
	_audio.position = Vector3.UP * 1.2
	add_child(_audio)
	_apply()


## The leaf (FurnitureKit): panelled wood in the house, steel in the
## station. The mesh hangs from its hinge towards +x; every leaf shares it.
func _build_panel(level: Level, body: Node3D, along: Vector3) -> void:
	var leaf := MeshInstance3D.new()
	leaf.name = "Leaf"
	leaf.mesh = FurnitureKit.piece("door_station" if not level.is_house() else ("door_house_low" if transom else "door_house"))
	leaf.material_override = FurnitureKit.material()
	leaf.rotation.y = atan2(-along.z, along.x)
	body.add_child(leaf)


func _sized(along: Vector3, l: float, d: float, h: float) -> Vector3:
	return Vector3(l, h, d) if absf(along.x) > 0.5 else Vector3(d, h, l)


func prompt() -> String:
	if is_open:
		return tr("[E] Cerrar la puerta")
	return tr("[E] Abrir la puerta")


## Can it be opened or closed right now (not swinging, not just used)?
func ready_to_move() -> bool:
	return _cool <= 0.0 and (amount <= 0.0 or amount >= 1.0)


## Closed enough to stand in the way (the entity waits for more than this).
func blocks() -> bool:
	return amount < 0.75


## Which way to open it, for someone at `from`: away from them.
func swing_from(from: Vector3) -> int:
	var n := Vector3(axis.x, 0, axis.y) * face
	return -1 if (from - global_position).dot(n) > 0.0 or not _can_open_out else 1


## Host -> everyone: open or close it. `slow`: the entity, creaking.
## `toward`: when opening, -1 into the passage, +1 into the room (see swing_from).
@rpc("authority", "call_local", "reliable")
func set_open(on: bool, slow := false, toward := -1) -> void:
	if on == is_open:
		return
	is_open = on
	if on and amount <= 0.0:
		swing = toward
		_open_angle = _angle_in if swing < 0 else _angle_out
	_swing = ENTITY_SWING_TIME if slow else SWING_TIME
	_cool = COOLDOWN + _swing
	_audio.stream = Sfx.get_stream("door_creak" if slow else ("door_open" if on else "door_close"))
	_audio.volume_db = 0.0 if slow else -4.0
	_audio.play()
	# The air it pushes rocks the hanging lamps nearby a little.
	var level := get_parent() as Level
	if level:
		for lamp in level.lamps:
			if lamp.global_position.distance_to(global_position) < 3.5:
				lamp.nudge(0.12 if on else 0.2)


## Host -> everyone: something on the other side will not let it be shut. It
## gives a little, and is pulled back.
@rpc("authority", "call_local", "reliable")
func held() -> void:
	if _held > 0.0:
		return
	_held = HELD_TIME
	Sfx.play_3d(self, global_position + Vector3.UP * 1.1, "window_rattle", 0.0)


## Every machine (Frights): it slams shut by itself.
func slam() -> void:
	if not is_open:
		return
	is_open = false
	_swing = SLAM_TIME
	_cool = COOLDOWN + _swing
	Sfx.play_3d(self, global_position + Vector3.UP * 1.2, "fright_door", Frights.DB)
	var level := get_parent() as Level
	for lamp in level.lamps:
		if lamp.global_position.distance_to(global_position) < 5.0:
			lamp.nudge(0.7)


func _process(delta: float) -> void:
	_cool = maxf(0.0, _cool - delta)
	var target := 1.0 if is_open else 0.0
	if amount != target:
		amount = move_toward(amount, target, delta / _swing)
		_apply()
	elif _held > 0.0:
		_held = maxf(0.0, _held - delta)
		_apply()
		if _pivot:
			_pivot.rotation.y *= 1.0 - 0.22 * absf(sin(_held * 19.0)) * _held / HELD_TIME


func _apply() -> void:
	if _leaf_shape:
		# Open (or nearly), the leaf stands against the wall: nothing to
		# bump into in the passage.
		_leaf_shape.set_deferred("disabled", amount > 0.6)
	if _pivot:
		var k := amount * amount * (3.0 - 2.0 * amount)
		_pivot.rotation.y = _open_angle * k
