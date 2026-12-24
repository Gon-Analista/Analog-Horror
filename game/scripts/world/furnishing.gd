class_name Furnishing
extends RefCounted
## Dresses a Level with the pieces of the FurnitureKit: the furniture of
## the layout (its chars, each with its footprint) and then the things that
## make a room lived in: what is on the tables, on the walls and in the
## corners. Only looks: where you can walk is the layout's, and none of the
## extra things blocks the way, a look or the flash. The same on every
## machine (its own generator, from the house's seed).

const CELL := Level.CELL
const ROOMY := 18
const TABLE_TOP := 0.783
const COUNTER_TOP := 0.915
## How far from the wall a body stops at the shallow pieces. (With a body
## of 0.3 m you never get your feet into the furniture's cell, where the
## entity has no path to you.)
const STAND_OFF := 0.74
const MONITOR_FRAMES := [TvShow.EMPTY, TvShow.STARE_DARK, TvShow.STATIC_A, TvShow.BARS, TvShow.CLOSE, TvShow.STATIC_B, TvShow.STARE]

## What hangs on the walls of each kind of room, in order of preference,
## and how many of them at most (one more for every ROOMY cells of floor).
const ON_WALLS := {
	"living": [["wall_clock", "trinket_shelf", "radiator", "cross", "radiator"], 3],
	"dining": [["trinket_shelf", "radiator", "cross", "wall_clock"], 2],
	"kitchen": [["calendar", "wall_clock"], 2],
	"bedroom": [["wall_mirror", "radiator", "cross", "trinket_shelf"], 2],
	"kid": [["radiator", "trinket_shelf", "calendar"], 2],
	"playroom": [["radiator"], 1],
	"sewing": [["wall_mirror", "calendar", "radiator"], 2],
	"study": [["wall_clock", "radiator", "trinket_shelf", "calendar"], 2],
	"bathroom": [["radiator"], 1],
	"laundry": [["calendar"], 1],
	"storage": [["fuse_box"], 1],
	"hall": [["coats", "radiator", "wall_clock", "cross", "radiator"], 5],
}
const ON_WALLS_STATION := {
	"hall": [["extinguisher", "speaker", "notice_board", "wall_clock", "extinguisher", "speaker", "notice_board"], 7],
	"office": [["notice_board", "wall_clock", "calendar"], 3],
	"breakroom": [["wall_clock", "notice_board"], 2],
	"control": [["wall_clock", "speaker"], 2],
	"transmitter": [["fuse_box", "extinguisher", "fuse_box"], 3],
	"studio": [["speaker", "extinguisher", "fuse_box"], 3],
	"storage": [["fuse_box"], 1],
	"archive": [["extinguisher"], 1],
	"wardrobe": [["coats", "speaker"], 2],
	"dressing": [["coats", "speaker"], 2],
}
const ON_WALLS_SCHOOL := {
	"hall": [["smock_pegs", "school_bell", "smock_pegs_empty", "notice_board", "extinguisher", "smock_pegs", "wall_clock", "smock_pegs_empty", "notice_board",
			"smock_pegs", "extinguisher", "smock_pegs_empty"], 12],
	"classroom": [["cross", "map_roll", "wall_clock", "radiator"], 2],
	"gym": [["wall_bars", "hoop", "wall_bars", "wall_bars", "wall_bars", "hoop", "wall_bars", "wall_bars", "extinguisher"], 4],
	"canteen": [["wall_clock", "cross", "notice_board"], 2],
	"library": [["map_roll", "wall_clock", "radiator"], 2],
	"staff": [["notice_board", "coats", "wall_clock", "calendar"], 3],
	"office": [["cross", "calendar", "wall_clock"], 2],
	"storage": [["fuse_box"], 1],
}
## What stands in the free corners.
const IN_CORNERS := {
	"living": ["floor_lamp", "plant"], "dining": ["plant"], "study": ["floor_lamp"], "bedroom": ["plant", "floor_lamp"],
	"laundry": ["bucket"], "storage": ["bucket"], "hall": ["plant"],
}
const IN_CORNERS_STATION := {
	"office": ["plant"], "breakroom": ["plant", "bucket"], "storage": ["bucket"], "restroom": ["bucket"], "dressing": ["floor_lamp"],
}

const IN_CORNERS_SCHOOL := {
	"office": ["plant"], "staff": ["plant"], "storage": ["bucket"], "restroom": ["bucket"], "canteen": ["bucket"],
}

## Rooms with an old set in a corner (SpareTv), and with a pipe up the wall.
const TV_ROOMS := ["bedroom", "kid", "kitchen", "study", "sewing", "storage", "breakroom", "dressing", "office", "archive", "staff"]
const TV_ROOMS_SCHOOL := ["library", "classroom", "staff", "office", "canteen", "storage"]
const MAX_TVS := 4
const RISER_ROOMS := ["kitchen", "bathroom", "laundry", "storage", "pantry"]

var level: Level
var kit: FurnitureKit
var _rng := RandomNumberGenerator.new()
## Corners and stretches of wall already taken: [cell, side].
var _taken := {}
var _count := {}  # piece family -> how many so far (to alternate its variants)


func _init(p_level: Level, p_kit: FurnitureKit, seed_value: int) -> void:
	level = p_level
	kit = p_kit
	_rng.seed = hash([seed_value, "furnishing"])


# --- placing ---------------------------------------------------------------------------

static func _dir(d: Vector2i) -> Vector3:
	return Vector3(d.x, 0, d.y)


## Turned so that the piece's front (+z) looks along `front`.
static func _facing(front: Vector3) -> Basis:
	return Basis(Vector3.UP, atan2(front.x, front.z))


func _room(c: Vector3i) -> int:
	return level.layout.room_at(c)


func _put(name: String, c: Vector3i, at: Vector3, front: Vector3, solid := false, turn := 0.0) -> void:
	kit.add(name, _room(c), Transform3D(_facing(front) * Basis(Vector3.UP, turn), at), solid)
	if HouseSounds.SOURCE_HEIGHT.has(name):
		level.noisy.append([name, at])
	if name == "speaker":
		level.speakers.append(at + Vector3.UP * 2.2 + front * 0.17)


## Against the wall on side `wall` of cell `c`.
func _put_on_wall(name: String, c: Vector3i, wall: Vector2i, solid := false) -> void:
	_put(name, c, level.center(c) + _dir(wall) * CELL * 0.5, -_dir(wall), solid)


## The next of a family's variants, in turn.
func _next(options: Array) -> String:
	var key: String = options[0]
	_count[key] = int(_count.get(key, _rng.randi() % options.size())) + 1
	return options[_count[key] % options.size()]


## The body-stopping box of a run `r` against `wall`: STAND_OFF deep.
func _bump_run(r: Rect2i, f: int, wall: Vector2i, height: float) -> void:
	var size := Vector3(r.size.x - 0.08, height, r.size.y - 0.08)
	var at := Vector3(r.position.x + r.size.x * 0.5, f * Level.FLOOR_H + height * 0.5, r.position.y + r.size.y * 0.5)
	if wall.x != 0:
		size.x = STAND_OFF
	else:
		size.z = STAND_OFF
	level.add_bump(at + _dir(wall) * (CELL - STAND_OFF) * 0.5, size)


# --- the layout's furniture --------------------------------------------------------------

## Builds the piece of char `ch` over cells `r`; false if it is not one of
## the kit's (Level builds it).
func furnish(ch: String, r: Rect2i, f: int) -> bool:
	var cells := level.cells_of(r, f)
	var c0 := cells[0]
	var kind := level.layout.room_type_at(c0)
	var station := level.is_station()
	var centre := Vector3(r.position.x + r.size.x * 0.5, f * Level.FLOOR_H, r.position.y + r.size.y * 0.5)
	var full := Vector3(r.size.x - 0.08, 0.9, r.size.y - 0.08)
	var wall := level.against_wall(r, f)
	var long := maxi(r.size.x, r.size.y)
	match ch:
		"s":
			_put("sofa_3" if long >= 3 else "sofa_1", c0, centre, -_dir(level.away_from_tv(r)), true)
			_bump(centre, full, 0.86)
		"b":
			_put("bed_iron" if kind == "kid" else _next(["bed_wood", "bed_iron"]), c0, centre, -_dir(level.bed_head(r, f)), true)
			_bump(centre, full, 0.55)
			level.add_hide_spot(ch, r, f, centre + Vector3.UP * 0.275, Vector3(full.x, 0.55, full.z))
		"t":
			_table(r, f, c0, kind, centre, full, wall)
		"k":
			_counter(cells, r, f, kind, wall)
		"h":
			_shelves(cells, r, f, kind, centre, full)
		"w":
			full.y = 2.0 if level.is_house() else 1.9
			var at := centre + Vector3.UP * full.y * 0.5
			var spot := level.add_hide_spot(ch, r, f, at, full)
			# Its doors open where you go in.
			var front := spot.facing if spot else -_dir(wall)
			_put("wardrobe" if level.is_house() else "lockers", c0, centre - front * 0.46, front)
			kit.add_solid_box(at, full)
			level.add_bump(at, full)
		"V":
			_put("tv_stand", c0, centre - _dir(-wall) * 0.46, -_dir(wall), true)
			_bump(centre, full, Level.TV_STAND_HEIGHT)
			level.add_vcr_light(centre + _dir(wall) * 0.46 - _dir(wall) * 0.86 + Vector3.UP * 0.175)
		"c":
			for c in cells:
				_box_pile(c, kind)
		"a":
			_put("bath", c0, centre, -_dir(level.bed_head(r, f)), true)
			_bump(centre, full, 0.62)
		"o":
			_put_on_wall("toilet", c0, wall, true)
			level.add_bump(centre + _dir(wall) * 0.16 + Vector3.UP * 0.39, Vector3(0.46, 0.78, 0.68) if wall.y != 0 else Vector3(0.68, 0.78, 0.46))
		"m":
			for c in cells:
				var name := "fridge" if kind in ["kitchen", "breakroom", "canteen"] else ("rack" if station else "washer")
				_put_on_wall(name, c, wall, true)
				if name == "rack":
					_rack_lights(c, wall)
			_bump_run(r, f, wall, 0.88 if kind == "laundry" else 1.8)
		"d":
			# Facing the blackboard; one here and there as it was left.
			var to: Vector2i = level.layout.rooms[_room(c0)].get("front", Vector2i(0, -1))
			for c in cells:
				var roll := _rng.randf()
				_put("pupil_desk" if roll < 0.6 else ("pupil_desk_b" if roll < 0.82 else "pupil_desk_c"), c, level.center(c), _dir(to), false, _rng.randf_range(-0.06, 0.06))
				level.add_bump(level.center(c) + _dir(to) * 0.05 + Vector3.UP * 0.4, Vector3(0.66, 0.8, 0.7) if to.y != 0 else Vector3(0.7, 0.8, 0.66))
		"y":
			for c in cells:
				var name := _next(["vault_box", "mat_pile", "ball_cart"])
				_put(name, c, level.center(c), level._toward_middle(c), name != "ball_cart", _rng.randf_range(-0.2, 0.2))
				level.add_bump(level.center(c) + Vector3.UP * 0.45, Vector3(0.8, 0.9, 0.7))
		"n" when not station and kind != "playroom":
			# (Not solid: nothing to hide behind, nothing that stops a flash.)
			for c in cells:
				_put("dress_form", c, level.center(c), Vector3.BACK, false, _rng.randf() * TAU)
				level.add_bump(level.center(c) + Vector3.UP * 0.81, Vector3(0.5, 1.62, 0.5))
		"q":
			for c in cells:
				var to := level.set_centre(c) - level.center(c)
				to.y = 0.0
				_put("studio_camera", c, level.center(c), to if to.length() > 0.01 else Vector3.BACK, true)
			_bump(centre, full, 1.5)
		_:
			return false
	return true


func _bump(centre: Vector3, size: Vector3, height: float) -> void:
	level.add_bump(centre + Vector3.UP * height * 0.5, Vector3(size.x, height, size.z))


## A table (you hide under it) and what was left on it; at the ones in the
## middle of a room, two chairs on the side you do not crawl in from.
func _table(r: Rect2i, f: int, c0: Vector3i, kind: String, centre: Vector3, full: Vector3, wall: Vector2i) -> void:
	var long_x := r.size.x >= r.size.y
	var by_wall := level.wall_side(r, f) != Vector2i.ZERO
	var front := -_dir(wall)
	if not by_wall or (wall.x == 0) != long_x:
		front = Vector3.BACK if long_x else Vector3.RIGHT
	var name := "table_1"
	if maxi(r.size.x, r.size.y) >= 2:
		name = "canteen_table" if kind == "canteen" else "desk_steel" if kind == "office" else ("desk" if kind in ["study", "sewing"] else "table_2")
	_put(name, c0, centre, front, true)
	full.y = 0.78
	_bump(centre, full, full.y)
	var spot := level.add_hide_spot("t", r, f, centre + Vector3.UP * full.y * 0.5, full)
	var along := front.cross(Vector3.UP)
	var top := centre + Vector3.UP * TABLE_TOP
	match kind:
		"kitchen", "dining":
			_put("set_table", c0, top, front)
		"canteen":
			if _rng.randf() < 0.5:
				_put("trays", c0, top + along * _rng.randf_range(-0.5, 0.5), front, false, _rng.randf_range(-0.4, 0.4))
		"classroom":
			_put("papers", c0, top + along * 0.4, front, false, 0.2)
			if _rng.randf() < 0.4:
				_put("table_lamp", c0, top - along * 0.6 - front * 0.2, front)
		"breakroom", "staff":
			_put("papers", c0, top + along * 0.5, front, false, 0.3)
		"study":
			_put("typewriter", c0, top, front)
			_put("table_lamp", c0, top + along * 0.68 - front * 0.22, front)
			_put("papers", c0, top - along * 0.55, front, false, 0.15)
		"sewing":
			_put("sewing_machine", c0, top + along * 0.15, front, false, 0.1)
			_put("table_lamp", c0, top - along * 0.7 - front * 0.2, front)
		"office":
			_put("telephone", c0, top + along * 0.66 - front * 0.12, front, false, -0.25)
			_put(_next(["typewriter", "table_lamp"]), c0, top + along * 0.05, front)
			_put("papers", c0, top - along * 0.5, front, false, -0.2)
	if name == "table_2" and not by_wall and kind != "classroom":
		var side := front
		if spot and absf(spot.facing.dot(front)) > 0.5:
			side = -spot.facing
		for k: float in [-0.46, 0.46]:
			var turn := _rng.randf_range(-0.22, 0.22)
			_put("chair", c0, centre + side * 0.4 + front.cross(Vector3.UP) * k, -side, false, turn)


## A run of worktops, one piece a cell: kitchen units with cabinets over
## them, a basin and its mirror, the control room's desk...
func _counter(cells: Array[Vector3i], r: Rect2i, f: int, kind: String, wall: Vector2i) -> void:
	var height := 0.92
	var n := cells.size()
	if n == 2 and not kind in ["kitchen", "breakroom", "bathroom", "restroom", "laundry", "dressing", "control"]:
		var mid := (level.center(cells[0]) + level.center(cells[1])) * 0.5
		_put("sideboard", cells[0], mid + _dir(wall) * 0.5, -_dir(wall), true)
		_bump_run(r, f, wall, height)
		return
	for i in n:
		var c := cells[i]
		# (Nothing goes over a window.)
		var plain := level.char_at(c + Vector3i(wall.x, 0, wall.y)) == "#"
		match kind:
			"bathroom", "restroom":
				_put_on_wall("vanity", c, wall, true)
				if plain:
					_put_on_wall("wall_mirror", c, wall)
			"dressing":
				_put_on_wall("makeup_counter", c, wall, true)
				if plain:
					_put_on_wall("makeup_mirror", c, wall)
					_mirror_bulbs(c, wall)
			"control":
				_put_on_wall("console", c, wall, true)
				_monitors(c, wall)
				height = 0.95
			"laundry":
				_put_on_wall("counter_sink", c, wall, true)
			_:
				var unit: String = ["counter_sink", "stove", "counter_drawers", "counter_doors"][i % 4]
				_put_on_wall(unit, c, wall, true)
				if plain:
					_put_on_wall({"stove": "hood", "counter_sink": "wall_shelf_kitchen"}.get(unit, "wall_cabinet"), c, wall)
	_bump_run(r, f, wall, height)


## Shelves, one a cell; the free-standing rows, back to back.
func _shelves(cells: Array[Vector3i], r: Rect2i, f: int, kind: String, centre: Vector3, full: Vector3) -> void:
	var family := ["bookcase_a", "bookcase_b"]
	if level.is_school():
		family = ["bookcase_a", "bookcase_b"] if kind == "library" else (["pantry_shelf"] if kind == "storage" else ["office_shelf"])
	elif level.is_station():
		family = ["tape_shelf_a", "tape_shelf_b"] if kind in ["archive", "storage"] else ["office_shelf"]
	elif kind in ["pantry", "storage"]:
		family = ["pantry_shelf"]
	var wall := level.wall_side(r, f)
	for c in cells:
		if wall != Vector2i.ZERO:
			_put_on_wall(_next(family), c, wall, true)
			continue
		var out := Vector3.BACK if r.size.x >= r.size.y else Vector3.RIGHT
		_put(_next(family), c, level.center(c), out, true)
		_put(_next(family), c, level.center(c), -out, true)
	if wall != Vector2i.ZERO:
		_bump_run(r, f, wall, 2.0)
	else:
		_bump(centre, full, 2.0)


func _box_pile(c: Vector3i, kind: String) -> void:
	var at := level.center(c)
	var height := 0.5
	if kind in ["kid", "playroom"] and int(_count.get("toy_box", 0)) < 2:
		_count["toy_box"] = int(_count.get("toy_box", 0)) + 1
		_put("toy_box", c, at, level._toward_middle(c), true, _rng.randf_range(-0.15, 0.15))
	elif _rng.randf() < 0.4:
		_put("box_open", c, at, Vector3.BACK, true, _rng.randf() * TAU)
	else:
		_put("box_taped", c, at, Vector3.BACK, true, _rng.randi_range(0, 3) * PI / 2 + _rng.randf_range(-0.2, 0.2))
		if _rng.randf() < 0.65:
			_put("box_small", c, at + Vector3(_rng.randf_range(-0.06, 0.06), 0.503, _rng.randf_range(-0.05, 0.05)), Vector3.BACK, true, _rng.randf() * TAU)
			height = 0.84
	level.add_bump(at + Vector3.UP * height * 0.5, Vector3(0.66, height, 0.66))


# --- the lights of the station's machines (they glow: the Level's own materials) ----------

func _on_wall_point(c: Vector3i, wall: Vector2i, p: Vector3) -> Vector3:
	return level.center(c) + _dir(wall) * CELL * 0.5 + _facing(-_dir(wall)) * p


## Rows of LEDs over the knobs of a rack.
func _rack_lights(c: Vector3i, wall: Vector2i) -> void:
	for y: float in [0.685, 1.265, 1.755]:
		for k in _rng.randi_range(1, 4):
			var key := ["glow_red", "glow_green", "glow_amber"][_rng.randi() % 3] as String
			level._box(key, _on_wall_point(c, wall, Vector3(-0.24 + k * 0.045, y, 0.698)), Vector3.ONE * 0.014)


## Two monitors on the desk's shelf, still showing the programme (a frozen
## frame each), and the lamps of the panel.
func _monitors(c: Vector3i, wall: Vector2i) -> void:
	var out := -_dir(wall)
	for x: float in [-0.25, 0.25]:
		var at := _on_wall_point(c, wall, Vector3(x, 1.112, 0.43))
		_put("monitor", c, at, out, false, _rng.randf_range(-0.03, 0.03))
		var frame: int = MONITOR_FRAMES[_rng.randi() % MONITOR_FRAMES.size()]
		var uv := Rect2(float(frame * TvShow.FRAME.x) / 9600.0, 0, float(TvShow.FRAME.x) / 9600.0, 1)
		level._wall_sheet("glow_show", at - out * 0.015, out, 0.35, 0.27, uv)
	for k in 12:
		if _rng.randf() < 0.5:
			var p := Vector3(-0.44 + 0.08 * k, 0.0, 0.0)
			level._box("glow_red" if _rng.randf() < 0.3 else "glow_green", _on_wall_point(c, wall, Vector3(p.x, 0.832, 0.325)), Vector3(0.014, 0.01, 0.014))


## The bulbs round a make-up mirror, most of them dead.
func _mirror_bulbs(c: Vector3i, wall: Vector2i) -> void:
	for k in 5:
		level._box("glow_bulb" if _rng.randf() < 0.25 else "enamel", _on_wall_point(c, wall, Vector3(-0.4 + 0.2 * k, 1.82, 0.08)), Vector3.ONE * 0.045)


# --- the rest of the room ------------------------------------------------------------------

## Things on the free walls and in the free corners of every room (after
## the furniture and the pictures).
func dress_rooms() -> void:
	var station := level.is_station()
	var school := level.is_school()
	for i in level.layout.rooms.size():
		var room: Dictionary = level.layout.rooms[i]
		var kind := str(room.type)
		_dress_walls(i, room, (ON_WALLS_SCHOOL if school else (ON_WALLS_STATION if station else ON_WALLS)).get(kind, []))
		_dress_corners(i, room, (IN_CORNERS_SCHOOL if school else (IN_CORNERS_STATION if station else IN_CORNERS)).get(kind, []))
	# What the frights use (their own generator: the rest stays as it was).
	_rng.seed = hash([_rng.seed, "frights"])
	for i in level.layout.rooms.size():
		var kind := str(level.layout.rooms[i].type)
		if kind in (TV_ROOMS_SCHOOL if school else TV_ROOMS) and level.spare_tvs.size() < MAX_TVS:
			_spare_tv(i)
		if kind in RISER_ROOMS and level.is_house():
			_riser(i)


func _dress_walls(i: int, room: Dictionary, wanted: Array) -> void:
	if wanted.is_empty():
		return
	var free: Array = []
	var r: Rect2i = room.rect
	# (The station's corridors are one room of two rectangles.)
	if str(room.type) == "hall":
		r = Rect2i(0, 0, level.width, level.depth)
	for c in level.cells_of(r, int(room.floor)):
		if _room(c) != i or not level.is_walkable(c):
			continue
		for d in Level.DIRS:
			if _free_wall(c, d):
				free.append([c, d])
	HouseGenerator._shuffle(free, _rng)
	var used: Array[Vector3] = []
	var left := int(wanted[1]) + (0 if str(room.type) == "hall" else r.get_area() / ROOMY)
	for name: String in wanted[0]:
		if left <= 0:
			return
		for spot: Array in free:
			var c: Vector3i = spot[0]
			var at := level.center(c)
			if used.any(func(p: Vector3) -> bool: return p.distance_to(at) < 1.9):
				continue
			_put_on_wall(name, c, spot[1])
			_taken[c] = true
			used.append(at)
			left -= 1
			break


## A plain stretch of wall with nothing on it, away from doors (a leaf
## opens against it).
func _free_wall(c: Vector3i, d: Vector2i) -> bool:
	if level.is_dressed(c, d) or level.char_at(c) in ["D", "U", "S", "P"]:
		return false
	var side := Vector3i(-d.y, 0, d.x)
	var wall := c + Vector3i(d.x, 0, d.y)
	for k in [-1, 0, 1]:
		if level.char_at(wall + side * k) != "#":
			return false
		if level.char_at(c + side * k) in ["D", "U", "S", "X"]:
			return false
	return true


func _dress_corners(i: int, room: Dictionary, wanted: Array) -> void:
	var r: Rect2i = room.rect
	var f: int = room.floor
	var corners: Array = []
	for sx: int in [-1, 1]:
		for sz: int in [-1, 1]:
			corners.append([Vector3i(r.position.x if sx < 0 else r.end.x - 1, f, r.position.y if sz < 0 else r.end.y - 1), Vector2i(sx, sz)])
	HouseGenerator._shuffle(corners, _rng)
	for name: String in wanted:
		for spot: Array in corners:
			var c: Vector3i = spot[0]
			var s: Vector2i = spot[1]
			if _room(c) != i or not level.char_at(c) in [".", ","] or not _free_wall(c, Vector2i(s.x, 0)) and not _free_wall(c, Vector2i(0, s.y)):
				continue
			if level.char_at(c + Vector3i(s.x, 0, 0)) != "#" or level.char_at(c + Vector3i(0, 0, s.y)) != "#":
				continue
			if level.char_at(c + Vector3i(-s.x, 0, 0)) in ["D", "U"] or level.char_at(c + Vector3i(0, 0, -s.y)) in ["D", "U"]:
				continue
			_put(name, c, level.center(c) + Vector3(s.x, 0, s.y) * 0.27, Vector3(s.x, 0, s.y), false, 0.0 if name == "bucket" else _rng.randf() * TAU)
			_taken[c] = true
			corners.erase(spot)
			break


## A little set on a crate in a free corner of room `i`, turned to the room.
func _spare_tv(i: int) -> void:
	for spot in _room_walls(i):
		var c: Vector3i = spot[0]
		var d: Vector2i = spot[1]
		var side := Vector2i(-d.y, d.x)
		for s: Vector2i in [side, -side]:
			if level.char_at(c + Vector3i(s.x, 0, s.y)) != "#":
				continue
			# (Room to walk round it: it does stop you.)
			var past := c - Vector3i(d.x + s.x, 0, d.y + s.y)
			if not level.is_walkable(past) or not level.is_walkable(c - Vector3i(d.x, 0, d.y)) or not level.is_walkable(c - Vector3i(s.x, 0, s.y)):
				continue
			var out := (-_dir(d) - _dir(s)).normalized()
			var at := level.center(c) + (_dir(d) + _dir(s)) * 0.26
			level._box("wood_dark", at + Vector3.UP * 0.21, Vector3(0.46, 0.42, 0.46))
			level.add_bump(at + Vector3.UP * 0.4, Vector3(0.42, 0.8, 0.42))
			var tube := at + Vector3.UP * 0.606 + out * 0.24
			_put("monitor", c, tube, out)
			var tv := SpareTv.new()
			tv.name = "SpareTv%d" % level.spare_tvs.size()
			tv.transform = Transform3D(_facing(out), tube - out * 0.012)
			level.add_child(tv)
			level.spare_tvs.append(tv)
			_taken[c] = true
			return


## A pipe from floor to ceiling with a joint at chest height.
func _riser(i: int) -> void:
	for spot in _room_walls(i):
		var c: Vector3i = spot[0]
		var out := -_dir(spot[1])
		var foot := level.center(c) - out * (CELL * 0.5 - 0.07)
		level.riser("metal", foot, Level.HEIGHT, 0.035)
		for y: float in [0.5, 1.45, 2.2]:
			level.riser("metal", foot + Vector3.UP * (y - 0.045), 0.09, 0.052)
		level.pipes.append([foot + Vector3.UP * 1.45 + out * 0.06, out])
		_taken[c] = true
		return


## The bare stretches of wall of room `i`, shuffled: [cell, side].
func _room_walls(i: int) -> Array:
	var room: Dictionary = level.layout.rooms[i]
	var out: Array = []
	for c in level.cells_of(room.rect, int(room.floor)):
		if _room(c) != i or _taken.has(c) or not level.char_at(c) in [".", ","]:
			continue
		for d in Level.DIRS:
			if not level.is_dressed(c, d) and level.char_at(c + Vector3i(d.x, 0, d.y)) == "#" and not _by_door(c):
				out.append([c, d])
	HouseGenerator._shuffle(out, _rng)
	return out


func _by_door(c: Vector3i) -> bool:
	return Level.DIRS.any(func(d: Vector2i) -> bool: return level.char_at(c + Vector3i(d.x, 0, d.y)) in ["D", "U", "S", "X"])
