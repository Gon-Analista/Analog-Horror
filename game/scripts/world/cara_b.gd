class_name CaraB
extends Node3D
## La Cara B: the other side of the school, where El Castigado drags whoever
## he catches. The same terrazzo and the same desks, with the lights out for
## ever, and ink coming up from under the floor. It is not a wait: it is
## three traps and a way back, for whoever does it well before the ink is
## over their head.
##   LAS BALDOSAS  the floor holds only where the chalk is, and the chalk
##                 shows in the camcorder's picture alone. Wrong: you go
##                 through, and start it again.
##   EL REPASO     two lamps go over the hall from the far end, like someone
##                 minding a class. Crouch behind the vaulting boxes; in the
##                 light, back to the start. (The others there, facing the
##                 wall, did not make it.)
##   LAS PUERTAS   three doors; behind one of them you can hear one of your
##                 own tapes rewinding. That one is the way back. The wrong
##                 one lets the ink in, and they change places.
## Nothing is explained: a camcorder left filming the floor shows, on its
## monitor, the chalk that eyes do not see; the lamps, when they catch you,
## stop and stare; and a tape rewinding is what you have come here for.
## Every mistake brings the ink up. Crouched, it covers you sooner.
##
## Every machine builds the same one (Run, from the seed), far from the
## school, for each player dragged: the one whose body it is plays it here
## (`play`) and tells Run how it ended; the others only see it over their
## shoulder (`ink` comes from Run).

signal escaped
signal drowned

const APART := 70.0            # one from another, for several people
const FAR := 500.0             # ...and from the school
const TILE := 1.2
const COLS := 5
const ROWS := 9
const TILES_Z := -1.6          # where the floor you have to test starts...
const HALL_Z := -14.0          # ...the hall of the lamps...
const DOORS_Z := -32.0         # ...the three doors...
const END_Z := -40.0           # ...and the end
const HEIGHT := 3.0
## The ink: from under the floor, metres a second (more each time he drags
## you), and what each mistake costs.
const INK_START := -0.55
const INK_RATE := 0.019
const INK_RATE_AGAIN := 0.25
const INK_RATE_MAX := 0.034
const INK_FALL := 0.20
const INK_LIGHT := 0.16
const INK_DOOR := 0.26
## Under it, you have this much air (it comes back twice as fast).
const AIR := 6.0
## Wading: how much of your speed is left, by its depth over the floor.
const WADE := [[0.05, 1.0], [0.45, 0.8], [1.0, 0.58], [1.6, 0.45]]
const BEAM_ANGLE := 11.0
const BEAM_RANGE := 21.0
const BEAM_SWEEP := 27.0
const SEEN_TIME := 0.30

var ink := INK_START
var air := AIR
var trap := 0
var player: Player
var finished := false
## 0..1: how dark to make the local screen (falling, coming back).
var black := 0.0
var rate := INK_RATE

var _rng := RandomNumberGenerator.new()
var _safe := {}                 # Vector2i(col, row) -> true
var _floor_tiles: MultiMesh
var _tiles := {}                # Vector2i -> {node, shape}
var _ink_plane: MeshInstance3D
var _lamps: Array[SpotLight3D] = []
var _doors: Array[BDoor] = []
var _others: Array[CastigadoModel] = []
var _busy := false
var _seen := 0.0
var _t := 0.0
var _level: Level
var _times := 0                 # he has dragged them here before
var _was_under := false
var _bubble_in := 0.0
var _stare := 0.0               # seconds the lamps stay on whoever they caught
var _feed: SubViewport          # what the camcorder left there films
var _feed_at := Vector3.ZERO    # (its screen)
var _feed_in := 0.0
var _swell := 0.0               # ink on its way up, after a mistake

static var _mats := {}


## One of the three doors: E opens it.
class BDoor extends Area3D:
	var home := false
	var world: CaraB
	var sound: AudioStreamPlayer3D

	func prompt() -> String:
		return tr("[E] Abrir la puerta")

	func use() -> void:
		world.open_door(self)


## `slot`: which of them (the player's order); `times`: how many times he
## has dragged this player here before.
func setup(p_seed: int, slot: int, times: int, level: Level) -> void:
	_rng.seed = p_seed
	_level = level
	_times = times
	rate = minf(INK_RATE_MAX, INK_RATE * (1.0 + INK_RATE_AGAIN * times))
	position = Vector3(FAR + APART * slot, 0.0, 0.0)


func _ready() -> void:
	_plan_tiles()
	_build_rooms()
	_build_tiles()
	_build_monitor()
	_build_hall()
	_build_doors()
	_build_ink()


# --- what it is made of ---------------------------------------------------------------

static func _mat(key: String, tint: Color, rough: float) -> StandardMaterial3D:
	var id := "%s%s" % [key, tint]
	if not _mats.has(id):
		var m := FurnitureKit.painted_material("res://assets/textures/%s" % key)
		m.albedo_color = tint
		m.roughness_texture = null
		m.roughness = rough
		m.uv1_triplanar = true
		m.uv1_world_triplanar = true
		m.uv1_scale = Vector3.ONE * 0.5
		_mats[id] = m
	return _mats[id]


func _wall() -> StandardMaterial3D:
	return _mat("wall_school", Color(0.20, 0.21, 0.27), 0.42)


func _floor() -> StandardMaterial3D:
	return _mat("floor_terrazzo", Color(0.52, 0.53, 0.60), 0.35)


## A box you can stand on, bump into and not see through.
func _box(at: Vector3, size: Vector3, m: Material, solid := true) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = m
	mi.position = at
	add_child(mi)
	if solid:
		_solid(at, size)
	return mi


func _solid(at: Vector3, size: Vector3) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.collision_layer = Tuning.LAYER_WORLD
	body.collision_mask = 0
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	shape.shape = box
	body.add_child(shape)
	body.position = at
	add_child(body)
	return body


## A stretch from z0 to z1 (z1 < z0), `half` wide each side: walls, ceiling
## and, if wanted, the floor.
func _stretch(z0: float, z1: float, half: float, with_floor: bool) -> void:
	var l := z0 - z1
	var mid := (z0 + z1) * 0.5
	for s: float in [-1.0, 1.0]:
		_box(Vector3(s * (half + 0.1), HEIGHT * 0.5 - 0.6, mid), Vector3(0.2, HEIGHT + 1.2, l), _wall())
	_box(Vector3(0, HEIGHT + 0.1, mid), Vector3(half * 2.0, 0.2, l), _mat("wall_school", Color(0.05, 0.05, 0.07), 0.8), false)
	if with_floor:
		_box(Vector3(0, -0.1, mid), Vector3(half * 2.0, 0.2, l), _floor())


## A wall across at `z` with a doorway in the middle.
func _across(z: float, half: float, gap := 1.3) -> void:
	var side := half - gap * 0.5
	for s: float in [-1.0, 1.0]:
		_box(Vector3(s * (gap * 0.5 + side * 0.5), HEIGHT * 0.5, z), Vector3(side, HEIGHT, 0.2), _wall())
	_box(Vector3(0, HEIGHT - 0.4, z), Vector3(gap, 0.8, 0.2), _wall())


func _dim(at: Vector3, color: Color, energy: float, reach: float) -> void:
	var o := OmniLight3D.new()
	o.position = at
	o.light_color = color
	o.light_energy = energy * 1.9
	o.omni_range = reach
	o.shadow_enabled = false
	add_child(o)


func _piece(piece: String, at: Vector3, turn: float, k := 1.0) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = FurnitureKit.piece(piece)
	mi.material_override = FurnitureKit.material(FurnitureKit._sheet_of[piece])
	mi.transform = Transform3D(Basis(Vector3.UP, turn).scaled(Vector3.ONE * k), at)
	add_child(mi)


func _build_rooms() -> void:
	# The corner he puts you in: your face to the wall.
	_stretch(4.0, 0.0, 2.0, true)
	_box(Vector3(0, HEIGHT * 0.5, 4.1), Vector3(4.4, HEIGHT, 0.2), _wall())
	_across(-0.1, 3.7)
	# What could have saved you, drawn there: the door; the next time, if
	# there is anybody else, the friend who looks.
	var drawing := Level.chalk_drawing(3 if _times % 2 == 1 and _level.get_parent().find_children("*", "Player", true, false).size() > 1 else 2)
	drawing.position = Vector3(0, 1.5, 3.985)
	drawing.rotation.y = PI
	drawing.scale = Vector3.ONE * 0.8
	add_child(drawing)
	_dim(Vector3(0, 2.3, 2.6), Color(0.55, 0.65, 0.95), 0.5, 4.5)
	# Over the floor you have to test.
	_stretch(0.0, HALL_Z, 3.5, false)
	_box(Vector3(0, -0.1, TILES_Z * 0.5 - 0.05), Vector3(7.0, 0.2, -TILES_Z - 0.1), _floor())
	var after := TILES_Z - TILE * ROWS
	_box(Vector3(0, -0.1, (after + HALL_Z) * 0.5), Vector3(7.0, 0.2, after - HALL_Z), _floor())
	for s: float in [-1.0, 1.0]:  # (the tiles do not reach the walls: a gap of nothing)
		_solid(Vector3(s * 3.4, -1.0, (TILES_Z + after) * 0.5), Vector3(0.2, 0.2, TILE * ROWS))
	_across(HALL_Z, 4.0)
	_dim(Vector3(0, 2.6, -3.5), Color(0.45, 0.55, 0.9), 0.45, 7.0)
	_dim(Vector3(0, 2.6, -10.5), Color(0.45, 0.55, 0.9), 0.45, 7.0)
	_stretch(HALL_Z, DOORS_Z, 4.0, true)
	_across(DOORS_Z, 4.0)
	_stretch(DOORS_Z, END_Z, 4.0, true)
	_box(Vector3(0, HEIGHT * 0.5, END_Z - 0.1), Vector3(8.0, HEIGHT, 0.2), _wall())
	_dim(Vector3(0, 2.5, (DOORS_Z + END_Z) * 0.5), Color(0.55, 0.62, 0.95), 0.5, 7.0)
	# Under all of it, where you go when you go through.
	_solid(Vector3(0, -3.1, -18.0), Vector3(10.0, 0.2, 46.0))


# --- 1: the tiles ---------------------------------------------------------------------

## A way across: a tile at a time forward, now and then along the row.
func _plan_tiles() -> void:
	var col := _rng.randi_range(1, COLS - 2)
	for row in ROWS:
		_safe[Vector2i(col, row)] = true
		if row == ROWS - 1:
			break
		var to := clampi(col + _rng.randi_range(-2, 2), 0, COLS - 1)
		while col != to:
			col += signi(to - col)
			_safe[Vector2i(col, row)] = true


func _tile_at(c: Vector2i) -> Vector3:
	return Vector3((c.x - (COLS - 1) * 0.5) * TILE, -0.1, TILES_Z - (c.y + 0.5) * TILE)


func _build_tiles() -> void:
	# (All the tiles in one draw, and so the chalk.)
	var mesh := BoxMesh.new()
	mesh.size = Vector3(TILE - 0.05, 0.2, TILE - 0.05)
	_floor_tiles = MultiMesh.new()
	_floor_tiles.transform_format = MultiMesh.TRANSFORM_3D
	_floor_tiles.mesh = mesh
	_floor_tiles.instance_count = ROWS * COLS
	var chalk := MultiMesh.new()
	chalk.transform_format = MultiMesh.TRANSFORM_3D
	var q := PlaneMesh.new()
	q.size = Vector2(TILE - 0.14, TILE - 0.14)
	chalk.mesh = q
	chalk.instance_count = _safe.size()
	var marks := 0
	for row in ROWS:
		for col in COLS:
			var c := Vector2i(col, row)
			var i := row * COLS + col
			_floor_tiles.set_instance_transform(i, Transform3D(Basis.IDENTITY, _tile_at(c)))
			_tiles[c] = {"index": i, "body": _solid(_tile_at(c), Vector3(TILE, 0.2, TILE)), "gone": false}
			if _safe.has(c):
				# The chalk: a square drawn on it, for the camcorder only.
				chalk.set_instance_transform(marks, Transform3D(Basis.IDENTITY, _tile_at(c) + Vector3.UP * 0.112))
				marks += 1
	_many(_floor_tiles, _floor())
	_many(chalk, _chalk_square()).layers = Entity.LAYER_MASK


func _many(multi: MultiMesh, material: Material) -> MultiMeshInstance3D:
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = multi
	mi.material_override = material
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3(-COLS * TILE, -4.0, TILES_Z - (ROWS + 1) * TILE), Vector3(COLS * TILE * 2.0, 5.0, (ROWS + 2) * TILE))
	add_child(mi)
	return mi


static func _chalk_square() -> StandardMaterial3D:
	if not _mats.has("chalk"):
		var img := Image.create(48, 48, false, Image.FORMAT_RGBA8)
		var rng := RandomNumberGenerator.new()
		rng.seed = 5
		for y in 48:
			for x in 48:
				var edge := mini(mini(x, y), mini(47 - x, 47 - y))
				var on := edge in [2, 3, 4] or absi(x - y) < 2 and edge > 8 or absi(47 - x - y) < 2 and edge > 8
				img.set_pixel(x, y, Color(0.92, 0.94, 0.86, rng.randf_range(0.45, 1.0) if on and rng.randf() > 0.12 else 0.04))
		var m := StandardMaterial3D.new()
		m.albedo_texture = ImageTexture.create_from_image(img)
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.no_depth_test = true  # (through the ink as well)
		m.albedo_color = Color(0.75, 0.9, 0.8)
		_mats["chalk"] = m
	return _mats["chalk"]


## Before the first tile, a set on a crate and a camcorder on top of it,
## still filming the floor: on its screen the chalk is there. (To one side,
## away from where the way across begins.)
func _build_monitor() -> void:
	var first := 0
	for c: Vector2i in _safe:
		if c.y == 0:
			first = maxi(first, c.x)
	var side := -1.0 if first > COLS / 2 else 1.0
	var at := Vector3(side * 0.98, 0.0, -1.22)
	var turn := atan2(-at.x, 2.4 - at.z)  # (its face to whoever comes in)
	var out := Vector3(sin(turn), 0.0, cos(turn))
	_box(at + Vector3.UP * 0.41, Vector3(0.46, 0.82, 0.46), _mat("floor_wood", Color(0.34, 0.32, 0.32), 0.7), false)
	_solid(at + Vector3.UP * 0.65, Vector3(0.44, 1.3, 0.44))
	var tube := at + Vector3.UP * 1.006 + out * 0.24
	_piece("monitor", tube, turn)
	_feed_at = to_global(tube)
	_feed = SubViewport.new()
	_feed.size = Vector2i(140, 108)
	_feed.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_feed)
	var glass := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = SpareTv.SIZE
	glass.mesh = quad
	glass.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_texture = _feed.get_texture()
	m.albedo_color = Color(1.5, 1.65, 1.6)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	glass.material_override = m
	glass.position = tube - out * 0.010
	glass.rotation.y = turn
	add_child(glass)
	_dim(tube + out * 0.4, TvBroadcast.LIGHT_FEED, 0.35, 1.8)
	var cam := GearModels.camcorder()
	cam.position = at + Vector3.UP * 1.30
	add_child(cam)
	(cam.get_node("Tally") as Node3D).visible = true
	var eye := Camera3D.new()
	eye.fov = 74.0
	eye.far = 14.0
	eye.cull_mask = 1 | Entity.LAYER_MASK
	_feed.add_child(eye)
	# (From somewhat higher than it stands: the squares have to be read.)
	var from := to_global(Vector3(at.x * 0.5, 2.3, at.z - 0.2))
	eye.look_at_from_position(from, to_global(Vector3(0.0, 0.0, TILES_Z - TILE * 1.7)), Vector3.UP)
	cam.look_at(to_global(Vector3(0.0, 0.0, TILES_Z - TILE * 2.2)), Vector3.UP)


## A few pictures a second, for whoever is there, and only at that trap.
func _film(delta: float) -> void:
	_feed_in -= delta
	if _feed_in <= 0.0 and player and trap == 1:
		_feed_in = 0.2
		_feed.render_target_update_mode = SubViewport.UPDATE_ONCE


func is_safe(c: Vector2i) -> bool:
	return _safe.has(c)


func tile_of(local: Vector3) -> Vector2i:
	return Vector2i(floori(local.x / TILE + COLS * 0.5), floori((TILES_Z - local.z) / TILE))


func _walk_tiles(at: Vector3) -> void:
	if at.y > 0.25:
		return  # (in the air)
	var c := tile_of(at)
	if not _tiles.has(c) or _safe.has(c) or _tiles[c].gone:
		return
	_drop_tile(c)
	_fail("fell", Vector3(0, 0, -0.9), INK_FALL, 0.55)


func _drop_tile(c: Vector2i) -> void:
	var t: Dictionary = _tiles[c]
	t.gone = true
	(t.body as Node).queue_free()
	Sfx.play_3d(self, to_global(_tile_at(c)), "b_crack", 2.0)
	var tw := create_tween()
	tw.tween_method(func(y: float) -> void: _floor_tiles.set_instance_transform(t.index, Transform3D(Basis(Vector3.RIGHT, y * -0.25), _tile_at(c) + Vector3.UP * y)), 0.0, -3.0, 0.7) \
			.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)


# --- 2: the lamps -----------------------------------------------------------------------

func _build_hall() -> void:
	# Something to be behind, on alternate sides.
	var side := 1.0 if _rng.randf() < 0.5 else -1.0
	for i in 5:
		var z := HALL_Z - 2.6 - i * 3.0
		var x := side * _rng.randf_range(0.6, 2.0)
		side = -side
		for o: float in [-0.52, 0.52]:
			_piece("vault_box", Vector3(x + o, 0, z), _rng.randf_range(-0.05, 0.05), 1.22)
		_solid(Vector3(x, 0.585, z), Vector3(2.08, 1.17, 0.66))
	for s: float in [-1.0, 1.0]:
		var lamp := SpotLight3D.new()
		lamp.position = Vector3(s * 2.6, 2.45, DOORS_Z + 0.45)
		lamp.spot_range = BEAM_RANGE
		lamp.spot_angle = BEAM_ANGLE
		lamp.spot_attenuation = 0.5
		lamp.light_color = Color(1.0, 0.93, 0.74)
		lamp.light_energy = 7.0
		lamp.light_volumetric_fog_energy = 5.0
		lamp.shadow_enabled = true
		add_child(lamp)
		_lamps.append(lamp)
		var eye := _box(lamp.position + Vector3(0, 0, 0.02), Vector3(0.22, 0.22, 0.1), _bulb(), false)
		eye.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Those who stayed.
	for k in 4:
		var other := CastigadoModel.new()
		var s := -1.0 if k % 2 == 0 else 1.0
		other.position = Vector3(s * 3.72, 0, HALL_Z - 3.6 - k * 3.6)
		other.rotation.y = -s * PI * 0.5
		other.scale = Vector3.ONE * _rng.randf_range(0.62, 0.86)
		add_child(other)
		_others.append(other)


static func _bulb() -> StandardMaterial3D:
	if not _mats.has("bulb"):
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color(1.0, 0.95, 0.8)
		_mats["bulb"] = m
	return _mats["bulb"]


## Where the lamps look at `t`: across the hall and back, each at its pace.
func _sweep(t: float) -> void:
	for i in _lamps.size():
		var w := sin(t * [0.55, 0.42][i] + i * 1.9)
		_lamps[i].rotation = Vector3(deg_to_rad(-9.0 + 3.0 * sin(t * 0.31 + i)), PI + deg_to_rad(BEAM_SWEEP) * w - (_lamps[i].position.x * 0.10), 0.0)


## The lamps look down the hall (+z), at whoever is in it.
func lit_by_lamp(point: Vector3) -> bool:
	for lamp in _lamps:
		var to := point - lamp.global_position
		if to.length() > BEAM_RANGE or (-lamp.global_basis.z).dot(to.normalized()) < cos(deg_to_rad(BEAM_ANGLE * 0.9)):
			continue
		var q := PhysicsRayQueryParameters3D.create(lamp.global_position, point, Tuning.LAYER_WORLD)
		if get_world_3d().direct_space_state.intersect_ray(q).is_empty():
			return true
	return false


func _mind_lamps(delta: float) -> void:
	var eye := player.camera.global_position
	var chest := player.global_position + Vector3.UP * (0.55 if player.crouching else 1.1)
	_seen = _seen + delta if lit_by_lamp(eye) or lit_by_lamp(chest) else maxf(0.0, _seen - delta)
	if _seen > SEEN_TIME:
		_seen = 0.0
		Sfx.play(self, "b_seen", -2.0)
		_fail("seen", Vector3(0, 0, HALL_Z - 0.8), INK_LIGHT, 0.35)


# --- 3: the doors ---------------------------------------------------------------------------

func _build_doors() -> void:
	var mid := (DOORS_Z + END_Z) * 0.5
	for at: Array in [[Vector3(-3.98, 0, mid), PI * 0.5], [Vector3(0, 0, END_Z + 0.02), 0.0], [Vector3(3.98, 0, mid), -PI * 0.5]]:
		var d := BDoor.new()
		d.world = self
		d.position = at[0]
		d.rotation.y = at[1]
		d.collision_layer = Tuning.LAYER_INTERACT
		d.collision_mask = 0
		d.monitoring = false
		var shape := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = Vector3(1.0, Door.HEIGHT, 0.3)
		shape.shape = box
		shape.position.y = Door.HEIGHT * 0.5
		d.add_child(shape)
		var leaf := MeshInstance3D.new()
		leaf.mesh = FurnitureKit.piece("door_station")
		leaf.material_override = FurnitureKit.material()
		leaf.position = Vector3(-Door.WIDTH * 0.5, 0, 0.04)
		d.add_child(leaf)
		d.sound = AudioStreamPlayer3D.new()
		d.sound.bus = "Effects"
		d.sound.unit_size = 1.3
		d.sound.max_distance = 9.0
		d.sound.position = Vector3(0, 1.3, -0.2)
		d.add_child(d.sound)
		add_child(d)
		_doors.append(d)
	_deal_doors()


## Which is which (again after every mistake).
func _deal_doors() -> void:
	var home := _rng.randi() % _doors.size()
	var wrong := ["b_whispers", "cas_breath"]
	for i in _doors.size():
		var d := _doors[i]
		d.home = i == home
		d.sound.stream = Sfx.get_stream("tape_whir" if d.home else wrong.pop_back(), true)
		d.sound.volume_db = 0.0 if d.home else -3.0
		d.sound.play()


func home_door() -> BDoor:
	for d in _doors:
		if d.home:
			return d
	return null


func open_door(d: BDoor) -> void:
	if finished or _busy or player == null or trap != 3:
		return
	if d.home:
		finished = true
		_busy = true
		Sfx.play(self, "door_open", -2.0)
		escaped.emit()
		return
	Sfx.play_3d(self, d.global_position + Vector3.UP * 1.5, "cas_relay", 2.0)
	_deal_doors()
	_fail("door", Vector3(0, 0, DOORS_Z - 0.8), INK_DOOR, 0.7)


# --- the ink ----------------------------------------------------------------------------------

func _build_ink() -> void:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/ink.gdshader") as Shader
	var noise := FastNoiseLite.new()
	noise.frequency = 0.02
	var tex := NoiseTexture2D.new()
	tex.noise = noise
	tex.seamless = true
	tex.as_normal_map = true
	tex.bump_strength = 6.0
	tex.width = 128
	tex.height = 128
	m.set_shader_parameter("ripples", tex)
	var plane := PlaneMesh.new()
	plane.size = Vector2(9.0, 45.0)
	_ink_plane = MeshInstance3D.new()
	_ink_plane.mesh = plane
	_ink_plane.material_override = m
	_ink_plane.position = Vector3(0, ink, -18.0)
	_ink_plane.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_ink_plane)


## How fast you can go in it.
func wade() -> float:
	var out: float = WADE[0][1]
	for i in range(1, WADE.size()):
		out = lerpf(out, WADE[i][1], clampf(inverse_lerp(WADE[i - 1][0], WADE[i][0], ink), 0.0, 1.0))
	return out


# --- whoever is in it ----------------------------------------------------------------------------

## This machine's player, stood in the corner, their face to the wall.
func play(p: Player) -> void:
	player = p
	black = 1.0
	_put(Vector3(0, 0.02, 3.2), PI)
	trap = 1


func _put(local: Vector3, turn: float) -> void:
	player.global_position = to_global(local)
	player.set_view(turn)


## A mistake: the dark, the ink up, and back to where the trap starts.
func _fail(why: String, back_to: Vector3, cost: float, after: float) -> void:
	if _busy or finished:
		return
	_busy = true
	_stare = after + 0.25 if why == "seen" else 0.0
	_swell += cost
	Sfx.play(self, "b_swell", -4.0)
	await get_tree().create_timer(after).timeout
	black = 1.0
	await get_tree().create_timer(0.25).timeout
	if finished or player == null or not is_inside_tree():
		return
	_put(back_to + Vector3.UP * 0.02, 0.0)
	_busy = false


func _process(delta: float) -> void:
	if _stare > 0.0 and player:
		_stare -= delta
		for lamp in _lamps:
			var on := lamp.global_transform.looking_at(player.camera.global_position, Vector3.UP).basis.get_rotation_quaternion()
			lamp.global_basis = Basis(lamp.global_basis.get_rotation_quaternion().slerp(on, minf(1.0, delta * 14.0)))
	else:
		_t += delta
		_sweep(_t)
	_film(delta)
	_ink_plane.position.y = ink
	for i in _others.size():
		if (Engine.get_process_frames() + i) % 3 == 0:
			_others[i].drive(CastigadoModel.Pose.WALL, 0.0, delta * 3.0)
	if player and not _busy:
		black = maxf(0.0, black - delta * 1.1)


func _physics_process(delta: float) -> void:
	if player == null or finished:
		return
	var up := minf(_swell, delta * 0.35)
	_swell -= up
	ink += rate * delta + up
	player.wade = wade()
	var at := to_local(player.global_position)
	trap = maxi(trap, 1 if at.z > HALL_Z else 2 if at.z > DOORS_Z else 3)
	if not _busy:
		if at.z < TILES_Z and at.z > TILES_Z - TILE * ROWS:
			_walk_tiles(at)
		elif at.z < HALL_Z - 1.4 and at.z > DOORS_Z:
			_mind_lamps(delta)
	if at.y < -2.6 and not _busy:  # (down a hole left by a tile that went before)
		_fail("fell", Vector3(0, 0, -0.9), INK_FALL, 0.1)
	# Under it.
	var under := player.camera.global_position.y - global_position.y < ink + 0.04
	air = clampf(air - delta if under else air + delta * 2.0, 0.0, AIR)
	if under:
		_bubble_in -= delta
		if _bubble_in <= 0.0:
			_bubble_in = _rng.randf_range(0.7, 1.3)
			Sfx.play(self, "b_bubbles", -6.0)
	elif _was_under:
		Sfx.play(self, "b_gasp", -4.0)
	_was_under = under
	if air <= 0.0:
		finished = true
		drowned.emit()


func is_under() -> bool:
	return _was_under and not finished
