class_name Level
extends Node3D
## The house, built from a generated HouseLayout: walls, floors, ceilings,
## stairs, furniture, door frames, photos and papers all merged into one
## mesh with a surface per material (few draw calls), one trimesh collider
## for the architecture, a single-surface copy for shadows; ceiling lamps
## and moonlight through the windows. Grid questions (walkable, paths,
## stairs) are answered by the layout. Cells are Vector3i(x, floor, z).

const CELL := 1.0
const HEIGHT := 2.6                 # floor to ceiling
const FLOOR_H := 3.0                # floor to the next floor (0.4 m slab)
const LINTEL := 2.1
const TRANSOM_LINTEL := 1.9          # a door with a broken window over it is lower: a big gap above
const WALL_TEX_WIDTH := 2.0         # metres covered by one repeat of a wall texture
const TV_STAND_HEIGHT := 0.5
const FURNITURE_CHARS := HouseLayout.FURNITURE_CHARS
const DIRS: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]
const LAMP_COLOR := Color(1.0, 0.72, 0.42)
const LAMP_SHADOW_RANGE := 6.5
const MOON_COLOR := Color(0.45, 0.56, 0.9)
const PHOTO_CHANCE := 0.1
const PAPER_CHANCE := 0.12
## Canal 9: the programme's promotional stills, framed along the corridors.
const POSTER_CHANCE := 0.07
## Moonlight of the nearest window casts shadows within this range, with
## the "high" graphics (one spot shadow pass: update_shadows).
const MOON_SHADOW_RANGE := 7.0
## Surface look per material: [roughness, relief]. The relief is a normal
## map derived from the texture's own light and dark (grout, plank gaps,
## stains) at the same texel size, so the flashlight rakes across a pixel-
## art surface instead of a flat print, and glazed or varnished surfaces
## catch a glint. Keys not listed get DEFAULT_LOOK; a key ending in "*"
## matches a prefix. Made once at load; at runtime one or two extra
## texture reads per pixel.
const DEFAULT_LOOK := [0.9, 1.0]
const MATERIAL_LOOK := {
	"floor_tile": [0.32, 2.2],   # glazed: the flashlight glints on it
	"wall_tile": [0.45, 1.0],
	"counter": [0.45, 1.2],
	"enamel": [0.3, 0.6],
	"floor_wood": [0.62, 2.4],   # old varnish, deep plank gaps
	"wood_dark": [0.55, 1.6],
	"wood_trim": [0.5, 1.6],
	"door_exit": [0.55, 1.6],
	"window_frame": [0.6, 1.4],   # old gloss paint, chipped
	"brass": [0.35, 0.8],
	"plastic": [0.5, 0.6],
	"wallpaper*": [0.88, 0.8],   # damp, peeling paper
	"ceiling": [0.95, 0.9],
	"sofa": [1.0, 2.0],
	"bed": [1.0, 1.6],
	"linen": [1.0, 1.4],
	"plush": [1.0, 2.0],
	"rug": [1.0, 2.6],
	"cardboard": [0.9, 1.6],
	"books": [0.8, 1.4],
	"paper": [0.8, 0.0],
	"photos": [0.3, 0.0],        # glossy prints
	"drawing*": [0.85, 0.0],
	# Canal 9's studios (the second night, StationGenerator).
	"wall_block": [0.5, 1.4],     # gloss paint over concrete block: the light slides along it
	"wall_studio": [0.95, 1.6],
	"floor_lino": [0.35, 1.2],    # waxed vinyl tiles
	"floor_studio": [0.7, 0.8],
	"carpet": [1.0, 2.0],
	"ceiling_tiles": [0.95, 1.4],
	"tapes_shelf": [0.6, 1.4],
	"locker": [0.45, 1.2],
	"metal": [0.42, 1.0],
	"door_dock": [0.45, 1.4],
	"husk_*": [1.0, 2.2],
}

var layout: HouseLayout
var width := 0
var depth := 0
var floors := 1
## char -> Array of cells (every char that is not wall or plain floor).
var spots := {}
var lamps: Array[FlickerLight] = []
## Moonlight through the windows (shadowless spots unless near, see
## update_shadows).
var moons: Array[SpotLight3D] = []
## Beds, tables and wardrobes you can hide in (Hide<n>, in build order).
var hide_spots: Array[HideSpot] = []
## Sash windows in the outside walls (Window<n>, in build order); cell -> HouseWindow.
var windows: Array[HouseWindow] = []
var _window_at := {}
## [cell, inward, torn curtain] of each window, made after the walls.
var _window_plan: Array = []
## Doors in the doorways (Door<n>, in build order); cell -> Door.
var doors: Array[Door] = []
var _door_at := {}
## cell -> {axis, face, hinge, transom, open}: decided before the walls.
var _door_plan := {}
var _surfaces := {}  # material key -> SurfaceTool
var _mats := {}      # material key -> StandardMaterial3D
var _decor := RandomNumberGenerator.new()
var _furniture_body: StaticBody3D
## Where bodies bump into the furniture (its whole footprint), on the
## boards' layer: looks and flashes go through it.
var _bump_body: StaticBody3D
## While on, what is drawn goes into surfaces left out of the collision
## mesh (looks and flashes pass through it): the dress forms, the bear.
var _loose := false
const LOOSE := "~loose"
var _boards_body: StaticBody3D
## Loose things on the floor (house only): rigid bodies kicked about.
var clutter: Clutter


func build(p_layout: HouseLayout, decor_seed := 14) -> void:
	layout = p_layout
	width = layout.width
	depth = layout.depth
	floors = layout.floors
	_decor.seed = decor_seed
	_plan_doors(decor_seed)
	_furniture_body = StaticBody3D.new()
	_furniture_body.name = "Furniture"
	_furniture_body.collision_layer = Tuning.LAYER_WORLD
	_furniture_body.collision_mask = 0
	_bump_body = StaticBody3D.new()
	_bump_body.name = "FurnitureFootprints"
	_bump_body.collision_layer = Tuning.LAYER_BOARDS
	_bump_body.collision_mask = 0
	for f in floors:
		for z in depth:
			for x in width:
				_build_cell(Vector3i(x, f, z))
	for s in layout.stairs:
		_build_stairs(s)
	_build_furniture()
	_build_decor()
	if is_station():
		_build_set()
	else:
		_build_facade()
	_commit()
	if not is_station():
		_build_outside()
		_add_air()
	add_child(_furniture_body)
	add_child(_bump_body)
	_build_doors(decor_seed)
	_build_windows()
	if not is_station():
		clutter = Clutter.new()
		clutter.name = "Clutter"
		add_child(clutter)
		clutter.build(self, decor_seed)


## Most doorways get a door, some left open; over some there is a transom
## window with its glass broken (the entity's way through). Decided before
## the walls are built; the same on every machine (from the seed).
func _plan_doors(seed_value: int) -> void:
	_door_plan.clear()
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value * 7919 + 31
	for f in floors:
		for z in depth:
			for x in width:
				var c := Vector3i(x, f, z)
				if char_at(c) != "D":
					continue
				var axis := Vector2i(1, 0) if not _is_solid(char_at(_n(c, Vector2i(1, 0)))) else Vector2i(0, 1)
				if rng.randf() > Tuning.DOOR_CHANCE:
					continue
				_door_plan[c] = {"axis": axis, "face": 1 if rng.randf() < 0.5 else -1, "hinge": 1 if rng.randf() < 0.5 else -1,
						"transom": rng.randf() < Tuning.TRANSOM_CHANCE and not is_station(),  # (the Presentadora cannot climb)
						 "open": rng.randf() < Tuning.DOOR_OPEN_CHANCE}
	# Most have the window, but at least one is a whole door (to shut
	# yourself in behind).
	var solid := _door_plan.keys().filter(func(c: Vector3i) -> bool: return not _door_plan[c].transom)
	if solid.is_empty() and _door_plan.size() > 1:
		var keys := _door_plan.keys()
		_door_plan[keys[rng.randi() % keys.size()]].transom = false


func _build_doors(_seed_value: int) -> void:
	for c: Vector3i in _door_plan:
		var plan: Dictionary = _door_plan[c]
		var door := Door.new()
		door.name = "Door%d" % doors.size()
		door.setup(c, plan.axis, plan.face, plan.hinge, plan.transom, plan.open)
		add_child(door)
		doors.append(door)
		_door_at[c] = door


## The top of the doorway at `c` (lower with a transom over it).
func door_lintel(c: Vector3i) -> float:
	return TRANSOM_LINTEL if _door_plan.get(c, {}).get("transom", false) else LINTEL


## Over the door, the wall is open: a transom window, its frame and the
## last teeth of glass in it; the sill on top of the lintel.
func _add_transom(c: Vector3i, plan: Dictionary) -> void:
	var base := c.y * FLOOR_H
	var axis: Vector2i = plan.axis
	var n := Vector3(axis.x, 0, axis.y) * int(plan.face)
	var across := Vector3(-axis.y, 0, axis.x)
	var face := center(c) + n * (CELL * 0.5 + 0.02)
	var y0 := TRANSOM_LINTEL + 0.1
	var y1 := HEIGHT - 0.06
	var h := y1 - y0
	var thin := func(l: float, d: float, hh: float) -> Vector3:
		return Vector3(l, hh, d) if absf(across.x) > 0.5 else Vector3(d, hh, l)
	# The sill (seen from the room it is the top of the lintel), the top rail
	# and the stiles of the window.
	_box("wood_trim", center(c) + Vector3.UP * (base + TRANSOM_LINTEL + 0.05) - Vector3.UP * base * 0.0, thin.call(CELL, CELL, 0.1))
	_box("wood_trim", face + Vector3.UP * (base + y1 + 0.03), thin.call(CELL, 0.07, 0.06))
	for k: float in [-1.0, 1.0]:
		_box("wood_trim", face + across * k * (CELL * 0.5 - 0.04) + Vector3.UP * (base + y0 + h * 0.5), thin.call(0.08, 0.07, h))
	# Teeth of glass left in the corners.
	var glass := StandardMaterial3D.new()
	glass.albedo_color = Color(0.7, 0.8, 0.85, 0.35)
	glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass.roughness = 0.05
	glass.metallic = 0.3
	glass.cull_mode = BaseMaterial3D.CULL_DISABLED
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var corners := [[-1.0, 0.0], [1.0, 0.0], [-1.0, 1.0], [1.0, 1.0]]
	for corner: Array in corners:
		if _decor.randf() < 0.6:
			continue  # most of the glass is gone
		var sx: float = corner[0]
		var sy: float = corner[1]
		var cx := face + across * sx * (CELL * 0.5 - 0.08) + Vector3.UP * (base + (y0 if sy == 0.0 else y1))
		var a := cx + across * -sx * _decor.randf_range(0.15, 0.35)
		var b := cx + Vector3.UP * (1.0 if sy == 0.0 else -1.0) * _decor.randf_range(0.12, h * 0.8)
		var m := cx + across * -sx * _decor.randf_range(0.05, 0.15) + Vector3.UP * (1.0 if sy == 0.0 else -1.0) * _decor.randf_range(0.05, 0.12)
		for p in [cx, a, m, cx, m, b]:
			st.set_normal(n)
			st.add_vertex(p)
	var shards := MeshInstance3D.new()
	shards.mesh = st.commit()
	shards.material_override = glass
	shards.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(shards)


func door_at(c: Vector3i) -> Door:
	return _door_at.get(c)


func window_at(c: Vector3i) -> HouseWindow:
	return _window_at.get(c)


func _build_windows() -> void:
	for plan: Array in _window_plan:
		var w := HouseWindow.new()
		w.name = "Window%d" % windows.size()
		w.setup(plan[0], plan[1], plan[2])
		add_child(w)
		windows.append(w)
		_window_at[plan[0]] = w


# --- grid queries (the layout answers) ------------------------------------------

func char_at(c: Vector3i) -> String:
	return layout.char_at(c)


func is_walkable(c: Vector3i) -> bool:
	return layout.is_walkable(c)


func cell_of(p: Vector3) -> Vector3i:
	var f := clampi(floori((p.y + 0.8) / FLOOR_H), 0, floors - 1)
	return Vector3i(floori(p.x / CELL), f, floori(p.z / CELL))


func center(c: Vector3i) -> Vector3:
	return Vector3((c.x + 0.5) * CELL, c.y * FLOOR_H, (c.z + 0.5) * CELL)


func nearest_walkable(c: Vector3i) -> Vector3i:
	return layout.nearest_walkable(c)


func path(from: Vector3i, to: Vector3i, avoid := "") -> Array[Vector3i]:
	return layout.path(from, to, avoid)


func spots_of(ch: String) -> Array:
	return spots.get(ch, [])


## Dev: a straight run of `length` walkable cells on the ground floor
## (start, direction), for tests that need room in front of them.
func find_line(length: int) -> Array:
	for z in range(depth - 1, -1, -1):  # from the front: the hallway first
		for x in width:
			for d in DIRS:
				var ok := true
				for i in length:
					if not is_walkable(Vector3i(x + d.x * i, 0, z + d.y * i)):
						ok = false
						break
				if ok:
					return [Vector3i(x, 0, z), d]
	return []


## Only the working lamp nearest the viewer casts shadows: an omni shadow
## re-renders the house six times, so far lamps would cost hundreds of draw
## calls for shadows nobody sees (dev_guidelines §9).
## On a flight of stairs: the end (bottom or top cell) nearer in height;
## NO_CELL-like (-1) when not on stairs.
func stair_end_near(p: Vector3) -> Vector3i:
	var x := floori(p.x / CELL)
	var z := floori(p.z / CELL)
	for s in layout.stairs:
		for c: Vector2i in s.cells:
			if c.x == x and c.y == z and p.y > 0.15 and p.y < FLOOR_H - 0.15:
				return s.top if p.y > FLOOR_H * 0.5 else s.bottom
	return Vector3i(-1, -1, -1)


func update_shadows(viewer: Vector3) -> void:
	var nearest: FlickerLight = null
	var best := LAMP_SHADOW_RANGE
	for lamp in lamps:
		var d := lamp.global_position.distance_to(viewer)
		if not lamp.dead and d < best:
			best = d
			nearest = lamp
	for lamp in lamps:
		lamp.shadow_enabled = lamp == nearest
	# The same for the moonlight with the high graphics: furniture and the
	# window frame cut the shaft in the fog. A spot is one shadow pass.
	var nearest_moon: SpotLight3D = null
	if Settings.graphics == "high":
		var best_moon := MOON_SHADOW_RANGE
		for moon in moons:
			var d := moon.global_position.distance_to(viewer)
			if d < best_moon:
				best_moon = d
				nearest_moon = moon
	for moon in moons:
		moon.shadow_enabled = moon == nearest_moon


# --- cells ------------------------------------------------------------------

func _is_solid(ch: String) -> bool:
	return HouseLayout.is_solid_char(ch)


func _n(c: Vector3i, d: Vector2i) -> Vector3i:
	return c + Vector3i(d.x, 0, d.y)


## Canal 9's studios (the second night) instead of the house.
func is_station() -> bool:
	return layout != null and layout.kind == "station"


func _floor_key(c: Vector3i) -> String:
	var ch := char_at(c)
	if is_station():
		return _station_floor_key(c, ch)
	if ch == ",":
		return "floor_tile"
	if ch == "r":
		return "rug"
	if ch == ".":
		return "floor_wood"
	var tiles := 0
	var woods := 0
	for d in DIRS:
		var n := char_at(_n(c, d))
		if n == ",":
			tiles += 1
		elif n == "." or n == "r":
			woods += 1
	return "floor_tile" if tiles > woods else "floor_wood"


## The footstep sound of the floor at `p`: the boards, the tiles, a rug
## or carpet (Player and the others' bodies).
func step_sound(p: Vector3) -> String:
	if layout == null:
		return "step"
	var c := cell_of(p)
	if char_at(c) == "S":
		return "step"  # the stairs are wood
	match _floor_key(c):
		"floor_tile", "floor_lino", "floor_studio":
			return "step_tile"
		"rug", "carpet":
			return "step_rug"
	return "step"


func _wall_key(open_cell: Vector3i) -> String:
	if is_station():
		if _floor_key(open_cell) == "floor_tile":
			return "wall_tile"
		return "wall_studio" if layout.room_type_at(open_cell) == "studio" else "wall_block"
	if _floor_key(open_cell) == "floor_tile":
		return "wall_tile"
	match layout.room_type_at(open_cell):
		"kid", "playroom":
			return "wallpaper_kid"
		"bedroom", "sewing":
			return "wallpaper_bed"
		"study":
			return "wallpaper_study"
	return "wallpaper"


func _build_cell(c: Vector3i) -> void:
	var ch := char_at(c)
	var base := c.y * FLOOR_H
	if _is_solid(ch):
		for d in DIRS:
			var n := _n(c, d)
			if not layout.inside(n) or _is_solid(char_at(n)):
				continue
			var key := ("door_dock" if is_station() else "door_exit") if ch == "X" else _wall_key(n)
			# Into the stairwell the wall goes up through the slab.
			var top := base + (FLOOR_H if char_at(n) == "S" and c.y == 0 else HEIGHT)
			if ch == "W":
				_add_window(c, d, key)
				_add_moonlight(c, d)
			else:
				_wall_face(c, d, base, top, key, base)
			if ch != "X":
				_add_wall_trim(c, d, base, top, key)
			if ch == "#" and key.begins_with("wallpaper") and _decor.randf() < PHOTO_CHANCE:
				_add_photo(c, d)
			elif ch == "#" and key == "wall_block" and _decor.randf() < POSTER_CHANCE:
				_add_poster(c, d)
		if ch == "X":
			_add_spot(ch, c)
		return
	if ch != "." and ch != "," and ch != "r":
		_add_spot(ch, c)
	var x0 := c.x * CELL
	var z0 := c.z * CELL
	var x1 := x0 + CELL
	var z1 := z0 + CELL
	var uv := [Vector2(x0, z0), Vector2(x1, z0), Vector2(x1, z1), Vector2(x0, z1)]
	if ch == "S":
		if c.y > 0:
			_stairwell_edges(c)
			# Open from the floor below up to this floor's ceiling.
			_quad("ceiling", [Vector3(x0, base + HEIGHT, z0), Vector3(x1, base + HEIGHT, z0), Vector3(x1, base + HEIGHT, z1), Vector3(x0, base + HEIGHT, z1)], uv, Vector3.DOWN)
		return
	_quad(_floor_key(c), [Vector3(x0, base, z0), Vector3(x1, base, z0), Vector3(x1, base, z1), Vector3(x0, base, z1)], uv, Vector3.UP)
	var top := HEIGHT
	if ch == "D" or ch == "U":
		top = door_lintel(c)
		_add_door_frame(c)
		var plan: Dictionary = _door_plan.get(c, {})
		if plan.get("transom", false):
			# Open over the door (a broken transom window): up to the ceiling.
			top = HEIGHT
			_add_transom(c, plan)
		else:
			# The wall above the doorway, on both sides (without it you look
			# up through the gap into the floor above).
			for d in DIRS:
				var n := _n(c, d)
				if not _is_solid(char_at(n)) and char_at(n) != "S":
					_wall_face(c, d, base + LINTEL, base + HEIGHT, _wall_key(n), base)
		if ch == "U":
			_add_boards(c)
	_quad(_ceiling_key(c), [Vector3(x0, base + top, z0), Vector3(x1, base + top, z0), Vector3(x1, base + top, z1), Vector3(x0, base + top, z1)], uv, Vector3.DOWN)
	if ch == "L" or ch == "l":
		_add_lamp(c, ch == "l")
	if (ch == "." or ch == "r") and _decor.randf() < PAPER_CHANCE:
		_add_papers(c)


func _add_spot(ch: String, c: Vector3i) -> void:
	if not spots.has(ch):
		spots[ch] = []
	spots[ch].append(c)


## Vertical face on the side `d` of cell `c`, seen from the neighbour, from
## height y0 to y1 (world); `base` is the floor the texture starts at.
func _wall_face(c: Vector3i, d: Vector2i, y0: float, y1: float, key: String, base: float) -> void:
	_wall_part(c, d, -0.5, 0.5, y0, y1, key, base)


## Part of that face: from u0 to u1 across it (-0.5 .. 0.5 is all of it).
func _wall_part(c: Vector3i, d: Vector2i, u0: float, u1: float, y0: float, y1: float, key: String, base: float) -> void:
	var n := Vector3(d.x, 0, d.y)
	var mid := Vector3((c.x + 0.5) * CELL, 0.0, (c.z + 0.5) * CELL) + n * CELL * 0.5
	var along := Vector3(-d.y, 0, d.x)
	var a := mid + along * CELL * u0
	var b := mid + along * CELL * u1
	var ua: float
	var ub: float
	if key == "door_exit" or key == "door_dock":
		ua = 0.0
		ub = 1.0
	else:
		ua = (a.z if d.x != 0 else a.x) / WALL_TEX_WIDTH
		ub = (b.z if d.x != 0 else b.x) / WALL_TEX_WIDTH
	var va := 1.0 - (y0 - base) / HEIGHT
	var vb := 1.0 - (y1 - base) / HEIGHT
	_quad(key, [a + Vector3.UP * y0, b + Vector3.UP * y0, b + Vector3.UP * y1, a + Vector3.UP * y1],
			[Vector2(ua, va), Vector2(ub, va), Vector2(ub, vb), Vector2(ua, vb)], n)


# --- stairs ------------------------------------------------------------------------

## A wooden flight on the ground floor (three steps per cell) with a smooth
## ramp as its collision, so walking up feels right.
func _build_stairs(s: Dictionary) -> void:
	var cells: Array = s.cells
	var d: Vector2i = s.dir
	var run := cells.size() * CELL
	var steps := cells.size() * 3
	var rise := FLOOR_H / steps
	var tread := run / steps
	var first: Vector2i = cells[0]
	var start := Vector3(first.x * CELL, 0.0, first.y * CELL)
	var dv := Vector3(d.x, 0, d.y)
	var across := Vector3(absi(d.y), 0, absi(d.x))
	for k in steps:
		var h := (k + 1) * rise
		var along_mid := (k + 0.5) * tread
		var c := start + across * 0.5 * CELL + dv * along_mid
		if d.x < 0 or d.y < 0:
			c = start + Vector3(CELL, 0, CELL) - across * 0.5 * CELL + dv * along_mid
		c.y = h * 0.5
		var size := across * (CELL - 0.04) + Vector3(absf(dv.x), 0, absf(dv.z)) * tread + Vector3.UP * h
		_box("wood_dark", c, size)
		_box("floor_wood", Vector3(c.x, h - 0.015, c.z), Vector3(size.x, 0.03, size.z) + Vector3(absf(dv.x), 0, absf(dv.z)) * 0.02)
	# Collision: one slab along the slope, through the front edge of every
	# tread (one tread earlier, so it meets the floor), so the body glides
	# up instead of catching on each riser.
	var angle := atan2(FLOOR_H, run)
	var length := sqrt(run * run + FLOOR_H * FLOOR_H)
	start -= dv * tread
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(length, 0.12, CELL - 0.04) if d.x != 0 else Vector3(CELL - 0.04, 0.12, length)
	shape.shape = box
	var mid := start + across * 0.5 * CELL + dv * run * 0.5 + Vector3.UP * FLOOR_H * 0.5
	if d.x != 0:
		shape.rotation.z = angle * d.x
	else:
		shape.rotation.x = -angle * d.y
	shape.position = mid - shape.basis.y * 0.06
	_furniture_body.add_child(shape)


## Around the opening upstairs: the edge of the slab seen from below and a
## railing so nobody walks into the hole (except down the stairs).
func _stairwell_edges(c: Vector3i) -> void:
	var base := c.y * FLOOR_H
	for d in DIRS:
		var n := _n(c, d)
		var ch := char_at(n)
		if _is_solid(ch) or ch == "S":
			continue
		# The slab edge, from the ceiling below up to this floor.
		_wall_face(n, -d, base - (FLOOR_H - HEIGHT), base, "ceiling", base - (FLOOR_H - HEIGHT))
		var landing := false
		for s in layout.stairs:
			if s.top == n:
				landing = true
		if landing:
			continue
		var nv := Vector3(d.x, 0, d.y)
		var along := Vector3(absi(d.y), 0, absi(d.x))
		var edge := center(c) + nv * CELL * 0.5
		_box("wood_trim", edge + Vector3.UP * 0.92, along * CELL + Vector3(0.06, 0.06, 0.06) - along * 0.06)
		for k in 4:
			var post := edge + along * ((k + 0.5) / 4.0 - 0.5) * CELL + Vector3.UP * 0.45
			_box("wood_trim", post, Vector3(0.04, 0.9, 0.04))
		var shape := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = along * CELL + Vector3(0.1, 1.0, 0.1) - along * 0.1
		shape.shape = box
		shape.position = edge + Vector3.UP * 0.5
		_bump_body.add_child(shape)  # (a railing: you see between its posts)


# --- geometry helpers -----------------------------------------------------------

func _st(key: String) -> SurfaceTool:
	if _loose:
		key += LOOSE
	if not _surfaces.has(key):
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		_surfaces[key] = st
	return _surfaces[key]


## A quad given in order around its edge; wound clockwise seen from the
## side `n` points to (Godot's front face).
func _quad(key: String, p: Array, uv: Array, n: Vector3) -> void:
	var st := _st(key)
	var order := [0, 1, 2, 0, 2, 3]
	if ((p[1] as Vector3) - p[0]).cross((p[2] as Vector3) - p[0]).dot(n) > 0.0:
		order = [0, 2, 1, 0, 3, 2]
	for i: int in order:
		st.set_normal(n)
		st.set_uv(uv[i])
		st.add_vertex(p[i])


## Axis-aligned box with world-space UVs (1 texture repeat per metre); the
## bottom face is skipped (it rests on something) unless `bottom` (a bed
## frame, a table top: you can look at them from underneath).
func _box(key: String, c: Vector3, s: Vector3, bottom := false) -> void:
	var x0 := c.x - s.x * 0.5
	var x1 := c.x + s.x * 0.5
	var y0 := c.y - s.y * 0.5
	var y1 := c.y + s.y * 0.5
	var z0 := c.z - s.z * 0.5
	var z1 := c.z + s.z * 0.5
	_quad(key, [Vector3(x0, y1, z0), Vector3(x1, y1, z0), Vector3(x1, y1, z1), Vector3(x0, y1, z1)],
			[Vector2(x0, z0), Vector2(x1, z0), Vector2(x1, z1), Vector2(x0, z1)], Vector3.UP)
	var side_x := [Vector2(z0, -y0), Vector2(z1, -y0), Vector2(z1, -y1), Vector2(z0, -y1)]
	_quad(key, [Vector3(x1, y0, z0), Vector3(x1, y0, z1), Vector3(x1, y1, z1), Vector3(x1, y1, z0)], side_x, Vector3.RIGHT)
	_quad(key, [Vector3(x0, y0, z0), Vector3(x0, y0, z1), Vector3(x0, y1, z1), Vector3(x0, y1, z0)], side_x, Vector3.LEFT)
	var side_z := [Vector2(x0, -y0), Vector2(x1, -y0), Vector2(x1, -y1), Vector2(x0, -y1)]
	_quad(key, [Vector3(x0, y0, z1), Vector3(x1, y0, z1), Vector3(x1, y1, z1), Vector3(x0, y1, z1)], side_z, Vector3.BACK)
	_quad(key, [Vector3(x0, y0, z0), Vector3(x1, y0, z0), Vector3(x1, y1, z0), Vector3(x0, y1, z0)], side_z, Vector3.FORWARD)
	if bottom:
		_quad(key, [Vector3(x0, y0, z0), Vector3(x1, y0, z0), Vector3(x1, y0, z1), Vector3(x0, y0, z1)],
				[Vector2(x0, z0), Vector2(x1, z0), Vector2(x1, z1), Vector2(x0, z1)], Vector3.DOWN)


## A flat rectangle on a wall (seen from direction n), for photos and
## drawings; uv_rect picks part of the texture.
func _wall_sheet(key: String, mid: Vector3, n: Vector3, w: float, h: float, uv_rect := Rect2(0, 0, 1, 1)) -> void:
	var along := Vector3(n.z, 0, -n.x)  # the viewer's right
	var a := mid - along * w * 0.5
	var b := mid + along * w * 0.5
	var u0 := uv_rect.position.x
	var u1 := uv_rect.end.x
	var v0 := uv_rect.position.y
	var v1 := uv_rect.end.y
	_quad(key, [a - Vector3.UP * h * 0.5, b - Vector3.UP * h * 0.5, b + Vector3.UP * h * 0.5, a + Vector3.UP * h * 0.5],
			[Vector2(u0, v1), Vector2(u1, v1), Vector2(u1, v0), Vector2(u0, v0)], n)


func mat(key: String) -> StandardMaterial3D:
	if _mats.has(key):
		return _mats[key]
	if key == "glass":
		return HouseWindow.glass_material()
	if key.begins_with("glow_") or key == "show_print":
		return _glow_material(key)
	var m := StandardMaterial3D.new()
	var path := "res://assets/textures/%s.png" % key
	var tex := load(path) as Texture2D
	if tex == null:
		push_error("Level: missing %s (run tools/gen_textures.py and import)" % path)
		m.albedo_color = Color.MAGENTA
	m.albedo_texture = tex
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	var look := _look(key)
	m.roughness = look[0]
	if tex and look[1] > 0.0:
		m.normal_enabled = true
		m.normal_texture = _relief(tex, look[1])
	if tex and look[0] < 0.7:
		m.roughness = minf(1.0, look[0] * 1.6)  # times _wear's 0.375..1
		m.roughness_texture = _wear(tex)
		m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
	_mats[key] = m
	return m


static func _look(key: String) -> Array:
	if MATERIAL_LOOK.has(key):
		return MATERIAL_LOOK[key]
	for k: String in MATERIAL_LOOK:
		if k.ends_with("*") and key.begins_with(k.trim_suffix("*")):
			return MATERIAL_LOOK[k]
	return DEFAULT_LOOK


## Normal map from the albedo's brightness (dark = recessed), made once per
## texture at load: the textures are 16-84 px, so this costs nothing.
static func _relief(tex: Texture2D, strength: float) -> Texture2D:
	var img := tex.get_image()
	if img == null:
		return null
	img = img.duplicate()
	if img.is_compressed():
		img.decompress()
	img.clear_mipmaps()
	img.convert(Image.FORMAT_L8)  # height = brightness (Godot reads red only)
	img.convert(Image.FORMAT_RGBA8)
	img.bump_map_to_normal_map(strength)
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


## Roughness that follows the texture on glossy surfaces: the dirty joints,
## gaps and stains (dark) stay matt, the clean glaze or varnish (light)
## shines: 0.375 (white) .. 1 (black), times the material's roughness
## (set to 1.6x its look), so 0.6x .. 1.6x the look's value.
static func _wear(tex: Texture2D) -> Texture2D:
	var img := tex.get_image()
	if img == null:
		return null
	img = img.duplicate()
	if img.is_compressed():
		img.decompress()
	img.clear_mipmaps()
	img.convert(Image.FORMAT_L8)
	var data := img.get_data()
	for k in data.size():
		data[k] = clampi(int(255.0 * (1.6 - data[k] / 255.0)) * 5 / 8, 0, 255)
	img.set_data(img.get_width(), img.get_height(), false, Image.FORMAT_L8, data)
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


func _commit() -> void:
	var arch := ArrayMesh.new()
	for key: String in _surfaces:
		var st := _surfaces[key] as SurfaceTool
		st.generate_tangents()  # for the relief (normal maps)
		st.commit(arch)
		arch.surface_set_name(arch.get_surface_count() - 1, key)
		arch.surface_set_material(arch.get_surface_count() - 1, mat(key.trim_suffix(LOOSE)))
	_surfaces.clear()
	var mi := MeshInstance3D.new()
	mi.name = "House"
	mi.mesh = arch
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	# Shadows are drawn from a copy merged into a single surface: every
	# shadow pass (six per omni lamp) is then one draw call, not one per
	# material.
	var merged := SurfaceTool.new()
	for i in arch.get_surface_count():
		if arch.surface_get_name(i) != "glass":  # (the moon comes through it)
			merged.append_from(arch, i, Transform3D.IDENTITY)
	var caster := MeshInstance3D.new()
	caster.name = "HouseShadow"
	caster.mesh = merged.commit()
	caster.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	add_child(caster)
	_add_occluder(arch)
	var body := StaticBody3D.new()
	body.name = "HouseCollision"
	body.collision_layer = Tuning.LAYER_WORLD
	body.collision_mask = 0
	var solid := SurfaceTool.new()
	for i in arch.get_surface_count():
		if not arch.surface_get_name(i).ends_with(LOOSE):
			solid.append_from(arch, i, Transform3D.IDENTITY)
	var shape := CollisionShape3D.new()
	shape.shape = solid.commit().create_trimesh_shape()
	body.add_child(shape)
	add_child(body)


## Occlusion culling: the walls, floors and ceilings (not the windows) as
## an occluder, so the doors, hiding places, pickups, the TV and the
## furniture behind a wall or on another floor are not drawn (only the
## camera view; project setting rendering/occlusion_culling).
func _add_occluder(arch: ArrayMesh) -> void:
	var verts := PackedVector3Array()
	for i in arch.get_surface_count():
		var key := arch.surface_get_name(i)
		if not (key.begins_with("wall") or key.begins_with("floor") or key.begins_with("ceiling") or key == "rug" or key == "carpet"):
			continue
		verts.append_array(arch.surface_get_arrays(i)[Mesh.ARRAY_VERTEX])
	if verts.is_empty():
		return
	var indices := PackedInt32Array()
	indices.resize(verts.size())
	for k in verts.size():
		indices[k] = k
	var occ := ArrayOccluder3D.new()
	occ.set_arrays(verts, indices)
	var oi := OccluderInstance3D.new()
	oi.name = "HouseOccluder"
	oi.occluder = occ
	add_child(oi)


# --- furniture --------------------------------------------------------------------

## Each connected group of the same furniture char becomes one piece,
## shaped by its type; bodies bump into one box per piece (looks hit what
## is drawn).
func _build_furniture() -> void:
	var seen := {}
	for f in floors:
		for z in depth:
			for x in width:
				var c := Vector3i(x, f, z)
				var ch := char_at(c)
				if not FURNITURE_CHARS.contains(ch) or seen.has(c):
					continue
				var rect := Rect2i(Vector2i(x, z), Vector2i.ONE)
				var stack: Array[Vector3i] = [c]
				seen[c] = true
				while not stack.is_empty():
					var cur: Vector3i = stack.pop_back()
					rect = rect.expand(Vector2i(cur.x, cur.z)).expand(Vector2i(cur.x, cur.z) + Vector2i.ONE)
					for d in DIRS:
						var n := _n(cur, d)
						if char_at(n) == ch and not seen.has(n):
							seen[n] = true
							stack.append(n)
				_furniture_piece(ch, rect, f)


func _furniture_piece(ch: String, r: Rect2i, f: int) -> void:
	var m := 0.04
	var base := f * FLOOR_H
	var x0 := r.position.x * CELL + m
	var z0 := r.position.y * CELL + m
	var x1 := r.end.x * CELL - m
	var z1 := r.end.y * CELL - m
	var cx := (x0 + x1) * 0.5
	var cz := (z0 + z1) * 0.5
	var sx := x1 - x0
	var sz := z1 - z0
	var height := 0.9
	var up := Vector3.UP * base
	match ch:
		"s":
			_sofa(r, cx, cz, sx, sz, x0, z0, x1, z1, up)
		"b":
			var head := _bed_head(r, f)
			height = 0.55
			# On legs, with a dark gap underneath: room to crawl in.
			_box("wood_dark", Vector3(cx, 0.3, cz) + up, Vector3(sx, 0.12, sz), true)
			for lx: float in [x0 + 0.05, x1 - 0.05]:
				for lz: float in [z0 + 0.05, z1 - 0.05]:
					_box("wood_dark", Vector3(lx, 0.12, lz) + up, Vector3(0.07, 0.24, 0.07))
			_box("linen", Vector3(cx, 0.4, cz) + up, Vector3(sx - 0.06, 0.08, sz - 0.06))  # the mattress
			# The blanket, hanging over the sides, folded back at the head.
			# (It stops short of the footboard, and every piece differs a little
			# in size from its neighbours: faces that coincide flicker.)
			var length := sz if head.y != 0 else sx
			var to_head := Vector3(head.x, 0, head.y)
			var cover := length * 0.8 - 0.1
			var blanket_c := _edge(cx, cz, sx, sz, -head, cover, 0.46) + to_head * 0.1
			_box("bed", blanket_c + up, _edge_size(sx + 0.03, sz + 0.03, -head, cover, 0.07))
			_box("bed", blanket_c + Vector3(0, -0.1, 0) + up, _edge_size(sx + 0.05, sz + 0.05, -head, cover - 0.01, 0.13), true)
			# Pillows (two on a double bed), the headboard and a low footboard.
			var across := Vector2i(absi(head.y), absi(head.x))
			var wide := sx if head.y != 0 else sz
			var pillows := 2 if wide > 1.4 else 1
			for k in pillows:
				var off := (k - (pillows - 1) * 0.5) * wide / pillows
				var pc := _edge(cx, cz, sx, sz, head, 0.36, 0.5) + Vector3(across.x, 0, across.y) * off
				_box("linen", pc + up, _edge_size(wide / pillows - 0.12 if across.x != 0 else 0.3, wide / pillows - 0.12 if across.y != 0 else 0.3, head, 0.3, 0.11))
			# Head and foot boards a touch proud of the frame (not flush with it).
			_box("wood_dark", _edge(cx, cz, sx + 0.02, sz + 0.02, head, 0.08, 0.5) + up, _edge_size(sx + 0.02, sz + 0.02, head, 0.08, 1.0))
			_box("wood_trim", _edge(cx, cz, sx + 0.04, sz + 0.04, head, 0.1, 1.02) + up, _edge_size(sx + 0.04, sz + 0.04, head, 0.1, 0.05))
			_box("wood_dark", _edge(cx, cz, sx + 0.02, sz + 0.02, -head, 0.06, 0.32) + up, _edge_size(sx + 0.02, sz + 0.02, -head, 0.06, 0.64))
		"t":
			height = 0.78
			_box("wood_dark", Vector3(cx, 0.75, cz) + up, Vector3(sx, 0.06, sz), true)
			_box("wood_trim", Vector3(cx, 0.785, cz) + up, Vector3(sx - 0.02, 0.01, sz - 0.02))  # the worn top
			for lx: float in [x0 + 0.08, x1 - 0.08]:
				for lz: float in [z0 + 0.08, z1 - 0.08]:
					_box("wood_dark", Vector3(lx, 0.36, lz) + up, Vector3(0.07, 0.72, 0.07))
			# The apron under the top, between the legs.
			for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
				_box("wood_dark", _edge(cx, cz, sx - 0.16, sz - 0.16, d, 0.03, 0.66) + up, _edge_size(sx - 0.16, sz - 0.16, d, 0.03, 0.1))
		"k" when is_station() and _room_type(r, f) == "control":
			height = 0.95
			_console(r, f, cx, cz, sx, sz, up)
		"k":
			height = 0.92
			var front := -_against_wall(r, f)
			_box("wood_dark", Vector3(cx, 0.47, cz) + up, Vector3(sx - 0.04, 0.78, sz - 0.04))
			_box("plastic", Vector3(cx, 0.04, cz) + up - Vector3(front.x, 0, front.y) * 0.05, Vector3(sx - 0.14, 0.08, sz - 0.14))  # toe kick
			_box("counter", Vector3(cx, 0.89, cz) + up, Vector3(sx + 0.03, 0.06, sz + 0.03))
			_cabinet_doors(r, front, cx, cz, sx, sz, 0.12, 0.8, up, true)
			if is_station() and _room_type(r, f) == "dressing":
				_make_up_mirror(r, f, cx, cz, sx, sz, up)
		"w" when is_station():
			height = 1.9
			_lockers(r, f, cx, cz, sx, sz, up)
		"w":
			height = 2.0
			var front := -_against_wall(r, f)
			_box("wood_dark", Vector3(cx, 1.03, cz) + up, Vector3(sx, 1.94, sz))
			_box("plastic", Vector3(cx, 0.04, cz) + up, Vector3(sx - 0.06, 0.08, sz - 0.06))  # plinth
			_box("wood_trim", Vector3(cx, 2.02, cz) + up, Vector3(sx + 0.04, 0.05, sz + 0.04))
			_box("wood_trim", Vector3(cx, 2.06, cz) + up, Vector3(sx + 0.07, 0.03, sz + 0.07))  # the crown
			_cabinet_doors(r, front, cx, cz, sx, sz, 0.12, 1.96, up, false)
		"V":
			height = TV_STAND_HEIGHT
			var front := -_against_wall(r, f)
			_box("wood_dark", Vector3(cx, TV_STAND_HEIGHT - 0.03, cz) + up, Vector3(sx, 0.06, sz))
			_box("wood_dark", Vector3(cx, 0.03, cz) + up, Vector3(sx, 0.06, sz))
			for k: int in [-1, 1]:  # the sides
				var side := Vector2i(-front.y, front.x) * k
				_box("wood_dark", _edge(cx, cz, sx, sz, side, 0.05, TV_STAND_HEIGHT * 0.5) + up, _edge_size(sx, sz, side, 0.05, TV_STAND_HEIGHT))
			_box("wood_dark", _edge(cx, cz, sx, sz, -front, 0.03, TV_STAND_HEIGHT * 0.5) + up, _edge_size(sx, sz, -front, 0.03, TV_STAND_HEIGHT))
			# A VCR on the shelf, its clock blinking 12:00 in the dark.
			var vcr := Vector3(cx, 0.1, cz) + Vector3(front.x, 0, front.y) * 0.03
			_box("plastic", vcr + up, Vector3(0.36 if front.y != 0 else 0.26, 0.08, 0.26 if front.y != 0 else 0.36))
			var led := OmniLight3D.new()
			led.light_color = Color(0.3, 1.0, 0.5)
			led.light_energy = 0.08
			led.omni_range = 0.35
			led.position = vcr + up + Vector3(front.x, 0, front.y) * 0.16
			add_child(led)
		"c":
			# One stack of boxes per cell (side by side they stay apart).
			height = 0.5
			for c in _cells_of(r, f):
				var bx := center(c).x
				var bz := center(c).z
				var ox := _decor.randf_range(-0.12, 0.12)
				var oz := _decor.randf_range(-0.12, 0.12)
				_box("cardboard", Vector3(bx + ox, 0.25, bz + oz) + up, Vector3(0.62, 0.5, 0.5))
				_box("paper", Vector3(bx + ox, 0.503, bz + oz) + up, Vector3(0.62, 0.006, 0.08))  # tape across the flaps
				if _decor.randf() < 0.6:
					_box("cardboard", Vector3(bx - ox, 0.68, bz - oz) + up, Vector3(0.42, 0.36, 0.38))
					_box("paper", Vector3(bx - ox, 0.863, bz - oz) + up, Vector3(0.06, 0.006, 0.38))
					height = 0.86
		"h":
			height = 2.0
			_bookcase(r, f, cx, cz, sx, sz, up)
		"q":
			height = 1.5
			for c in _cells_of(r, f):
				_studio_camera(c)
		"a":
			height = 0.62
			_bath(r, f, cx, cz, sx, sz, x0, z0, x1, z1, up)
		"m":
			# A fridge in the kitchen, a washing machine anywhere else.
			var fridge := _room_type(r, f) in ["kitchen", "breakroom"]
			if is_station() and not fridge:
				height = 1.9
				for c in _cells_of(r, f):
					_rack(center(c), Vector3(-_against_wall(r, f).x, 0, -_against_wall(r, f).y))
				_add_furniture_box(cx, cz, sx, sz, height, base)
				return
			height = 1.75 if fridge else 0.88
			var front := -_against_wall(r, f)
			for c in _cells_of(r, f):
				_appliance(center(c), Vector3(front.x, 0, front.y), fridge)  # (center() is at its floor)
		"n":
			# The show's bear in the playroom; dress forms anywhere else.
			if is_station():
				# The costumes of the show, hung in the wardrobe.
				height = 1.95
				for c in _cells_of(r, f):
					_costume(c)
				_add_furniture_box(cx, cz, sx * 0.7, sz * 0.7, height, base)
				return
			var bear := layout.room_type_at(Vector3i(r.position.x, f, r.position.y)) == "playroom"
			height = 0.98 if bear else 1.62
			# (Loose: not in the collision mesh. Nothing to hide behind,
			# nothing that stops a flash.)
			_loose = true
			for c in _cells_of(r, f):
				if bear:
					_bear(center(c), _toward_middle(c))
				else:
					_dress_form(center(c))
			_loose = false
	# Bodies bump into the whole footprint (its own layer); a look, the
	# camera or the flash is stopped only by the furniture as drawn (the
	# house's collision mesh): under a table, between a bed's legs, past a
	# railing. (Each piece's box used to be solid to looks too: players
	# found a dress form, mostly air, stopping a flash.)
	var full := Vector3(sx, height, sz)
	var at := Vector3(cx, base + height * 0.5, cz)
	if ch in ["n", "c", "m"]:
		# One by one, as big as they are drawn (a dress form is no wider
		# than its shoulders, a box than itself), not the whole cell.
		var w: float = {"n": 0.5, "c": 0.66, "m": 0.74}[ch]
		for c in _cells_of(r, f):
			_collide(_bump_body, center(c) + Vector3.UP * height * 0.5, Vector3(w, height, w))
	else:
		_collide(_bump_body, at, full)
	if ch in ["b", "t", "w"]:
		_add_hide_spot(ch, r, f, at, full)


func _collide(body: StaticBody3D, at: Vector3, size: Vector3) -> void:
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	shape.shape = box
	shape.position = at
	body.add_child(shape)


func _cells_of(r: Rect2i, f: int) -> Array[Vector3i]:
	var out: Array[Vector3i] = []
	for z in range(r.position.y, r.end.y):
		for x in range(r.position.x, r.end.x):
			out.append(Vector3i(x, f, z))
	return out


## From cell `c` towards the middle of its room, along x or z.
func _toward_middle(c: Vector3i) -> Vector3:
	var room := layout.room_at(c)
	if room < 0:
		return Vector3.FORWARD
	var rr: Rect2i = layout.rooms[room].rect
	var to := Vector2(rr.position) + Vector2(rr.size) * 0.5 - Vector2(c.x + 0.5, c.z + 0.5)
	if absf(to.x) > absf(to.y):
		return Vector3(signf(to.x), 0, 0)
	return Vector3(0, 0, signf(to.y) if to.y != 0.0 else 1.0)


## A bookcase: end panels, a back against the wall (books on both faces if
## it stands free, a spine down the middle), shelves a third of a metre
## apart (the rows of the books texture) and the books.
func _bookcase(r: Rect2i, f: int, cx: float, cz: float, sx: float, sz: float, up: Vector3) -> void:
	var wall := _wall_side(r, f)
	var faces: Array[Vector2i] = []
	if wall != Vector2i.ZERO:
		faces = [-wall]
	elif sx >= sz:
		faces = [Vector2i(0, 1), Vector2i(0, -1)]
	else:
		faces = [Vector2i(1, 0), Vector2i(-1, 0)]
	var along_x := faces[0].y != 0
	var ends: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0)]
	if not along_x:
		ends = [Vector2i(0, 1), Vector2i(0, -1)]
	# The station's are steel shelving; tapes in the archive and the store.
	var frame := "metal" if is_station() else "wood_dark"
	var books := "books"
	if is_station() and _room_type(r, f) in ["archive", "storage"]:
		books = "tapes_shelf"
	for e in ends:
		_box(frame, _edge(cx, cz, sx, sz, e, 0.04, 1.0) + up, _edge_size(sx, sz, e, 0.04, 2.0))
	_box("metal" if is_station() else "wood_trim", Vector3(cx, 2.01, cz) + up, Vector3(sx + 0.03, 0.03, sz + 0.03))
	if wall != Vector2i.ZERO:
		_box(frame, _edge(cx, cz, sx, sz, wall, 0.03, 1.0) + up, _edge_size(sx, sz, wall, 0.03, 2.0))
	else:
		_box(frame, Vector3(cx, 1.0, cz) + up, Vector3(0.03, 2.0, sz - 0.08) if not along_x else Vector3(sx - 0.08, 2.0, 0.03))
	var inner_x := sx - 0.09 if along_x else sx
	var inner_z := sz if along_x else sz - 0.09
	for k in 7:  # the bottom, five shelves, under the top
		var y := 0.04 if k == 0 else k / 3.0
		if k == 6:
			y = 1.97
		_box(frame, Vector3(cx, y, cz) + up, Vector3(inner_x, 0.025, inner_z))
	var depth := (sz if along_x else sx) * (0.4 if faces.size() == 2 else 0.75)
	for face in faces:
		# Set back a little from the front edge of the shelves.
		var book := _edge(cx, cz, inner_x, inner_z - 0.04 if along_x else inner_z, face, depth, 1.0) if along_x \
				else _edge(cx, cz, inner_x - 0.04, inner_z, face, depth, 1.0)
		_box(books, book + up, _edge_size(inner_x, inner_z, face, depth, 1.9))


## A clawfoot bath: an enamel shell on brass feet, a skin of grey water
## left standing in it, the taps at the end against the wall.
func _bath(r: Rect2i, f: int, cx: float, cz: float, sx: float, sz: float, x0: float, z0: float, x1: float, z1: float, up: Vector3) -> void:
	var head := _bed_head(r, f)
	_box("enamel", Vector3(cx, 0.15, cz) + up, Vector3(sx - 0.06, 0.06, sz - 0.06), true)
	for d in DIRS:
		# (Each side a touch different in height and the ends a touch short:
		# coinciding faces flicker.)
		var h := 0.48 if d.x != 0 else 0.49
		var ex := sx - (0.004 if d.y != 0 else 0.0)
		var ez := sz - (0.004 if d.x != 0 else 0.0)
		_box("enamel", _edge(cx, cz, ex, ez, d, 0.07, 0.12 + h * 0.5) + up, _edge_size(ex, ez, d, 0.07, h))
	_box("plastic", Vector3(cx, 0.3, cz) + up, Vector3(sx - 0.14, 0.02, sz - 0.14))  # the water
	for lx: float in [x0 + 0.14, x1 - 0.14]:
		for lz: float in [z0 + 0.14, z1 - 0.14]:
			_box("brass", Vector3(lx, 0.06, lz) + up, Vector3(0.07, 0.12, 0.07))
	var taps := _edge(cx, cz, sx, sz, head, 0.12, 0.7)
	_box("brass", taps + up, Vector3(0.05, 0.14, 0.05))
	_box("brass", taps + Vector3(-head.x, 0, -head.y) * 0.05 + Vector3(0, 0.06, 0) + up, Vector3(0.04, 0.03, 0.04) + Vector3(absf(head.x), 0, absf(head.y)) * 0.08)


## A 1980s fridge (two doors, a long handle) or a front-loading washer (the
## round window, the dial), white enamel gone yellow, facing `front`.
func _appliance(c: Vector3, front: Vector3, fridge: bool) -> void:
	var s := 0.7
	var h := 1.75 if fridge else 0.86
	var along := Vector3(absf(front.z), 0, absf(front.x))
	_box("enamel", c + Vector3(0, h * 0.5, 0), Vector3(s, h, s))
	var face := c + front * (s * 0.5 + 0.006)
	if fridge:
		_box("plastic", face + Vector3.UP * 1.22, _sized(along, s - 0.04, 0.012, 0.02))  # between the doors
		_box("plastic", face + front * 0.02 + along * (s * 0.5 - 0.09) + Vector3.UP * 1.48, _sized(along, 0.035, 0.03, 0.34))
		_box("plastic", face + front * 0.02 + along * (s * 0.5 - 0.09) + Vector3.UP * 0.86, _sized(along, 0.035, 0.03, 0.5))
	else:
		_box("plastic", face + Vector3.UP * 0.42, _sized(along, 0.38, 0.012, 0.38))  # the window, dark
		_box("enamel", face + front * 0.008 + Vector3.UP * 0.42, _sized(along, 0.2, 0.01, 0.2))  # its ring of light glass
		_box("plastic", face + Vector3.UP * 0.78, _sized(along, s - 0.06, 0.012, 0.1))  # the control strip
		_box("brass", face + front * 0.015 + along * 0.2 + Vector3.UP * 0.78, _sized(along, 0.06, 0.02, 0.06))  # the dial


## Vecinito as a big plush toy, the show's bear, slumped where a child left
## it: mustard fur, a pale snout, one button eye. The other is gone; a few
## threads hang where it was.
func _bear(c: Vector3, face: Vector3) -> void:
	var side := Vector3(absf(face.z), 0, absf(face.x))
	var lean := side * _decor.randf_range(-0.06, 0.06)
	_box("plush", c + Vector3.UP * 0.25 - face * 0.05, _sized(side, 0.48, 0.42, 0.46))  # the body
	_box("linen", c + Vector3.UP * 0.27 - face * 0.05 + face * 0.212, _sized(side, 0.3, 0.01, 0.3))  # the tummy
	for k: int in [-1, 1]:
		_box("plush", c + Vector3.UP * 0.09 + face * 0.2 + side * 0.13 * k, _sized(side, 0.16, 0.34, 0.16))  # the legs
		_box("linen", c + Vector3.UP * 0.09 + face * 0.372 + side * 0.13 * k, _sized(side, 0.12, 0.01, 0.12))  # the pads
		_box("plush", c + Vector3.UP * 0.3 + face * 0.02 + side * 0.3 * k, _sized(side, 0.12, 0.16, 0.34))  # the arms, limp
	var head := c + Vector3.UP * 0.66 + lean
	_box("plush", head, _sized(side, 0.42, 0.36, 0.36))
	for k: int in [-1, 1]:
		_box("plush", head + Vector3.UP * 0.22 + side * 0.16 * k, _sized(side, 0.12, 0.08, 0.12))  # the ears
	_box("linen", head + face * 0.2 + Vector3.DOWN * 0.07, _sized(side, 0.18, 0.06, 0.12))  # the snout
	_box("plastic", head + face * 0.235 + Vector3.DOWN * 0.04, _sized(side, 0.06, 0.012, 0.04))  # the nose
	_box("plastic", head + face * 0.185 + side * 0.1 + Vector3.UP * 0.05, _sized(side, 0.06, 0.02, 0.06))  # the eye left
	for k in 3:  # where the other eye was
		_box("linen", head + face * 0.183 - side * (0.09 + k * 0.015) + Vector3.UP * (0.03 - k * 0.025), _sized(side, 0.008, 0.008, 0.05))


## A tailor's dress form on a tripod: hips, waist, bust and shoulders in
## stained linen, a wooden knob for a neck. In the dark, in the viewfinder,
## somebody standing there.
func _dress_form(c: Vector3) -> void:
	var turn := _decor.randf() < 0.5
	var side := Vector3(1, 0, 0) if turn else Vector3(0, 0, 1)
	var other := Vector3(side.z, 0, side.x)
	_box("wood_dark", c + Vector3.UP * 0.02, _sized(side, 0.52, 0.05, 0.03))
	_box("wood_dark", c + Vector3.UP * 0.021, _sized(other, 0.52, 0.05, 0.031))
	_box("wood_dark", c + Vector3.UP * 0.5, Vector3(0.035, 0.96, 0.035))
	_box("dressform", c + Vector3.UP * 1.04, _sized(side, 0.34, 0.24, 0.2))   # the hips
	_box("dressform", c + Vector3.UP * 1.2, _sized(side, 0.26, 0.18, 0.13))   # the waist
	_box("dressform", c + Vector3.UP * 1.38, _sized(side, 0.36, 0.25, 0.23))  # the bust
	_box("dressform", c + Vector3.UP * 1.53, _sized(side, 0.42, 0.18, 0.07))  # the shoulders
	_box("wood_trim", c + Vector3.UP * 1.61, Vector3(0.08, 0.09, 0.08))   # the neck


## A sofa: wooden feet, the frame, seat cushions side by side, back
## cushions against the back, the armrests.
func _sofa(r: Rect2i, cx: float, cz: float, sx: float, sz: float, x0: float, z0: float, x1: float, z1: float, up: Vector3) -> void:
	var back := _away_from_tv(r)
	var side := Vector2i(-back.y, back.x)
	for lx: float in [x0 + 0.07, x1 - 0.07]:
		for lz: float in [z0 + 0.07, z1 - 0.07]:
			_box("wood_dark", Vector3(lx, 0.04, lz) + up, Vector3(0.06, 0.08, 0.06))
	_box("sofa", Vector3(cx, 0.17, cz) + up, Vector3(sx, 0.18, sz))
	_box("sofa", _edge(cx, cz, sx, sz, back, 0.2, 0.47) + up, _edge_size(sx, sz, back, 0.2, 0.78))
	for k: int in [-1, 1]:
		_box("sofa", _edge(cx, cz, sx, sz, side * k, 0.14, 0.33) + up, _edge_size(sx, sz, side * k, 0.14, 0.5))
	var length := sx if side.x != 0 else sz
	var depth := sz if back.y != 0 else sx
	var inner := length - 0.28
	var n := clampi(roundi(inner / 0.6), 1, 3)
	var along := Vector3(absf(side.x), 0, absf(side.y))
	var to_back := Vector3(back.x, 0, back.y)
	for k in n:
		var off := -inner * 0.5 + (k + 0.5) * inner / n
		var l := inner / n - 0.025
		var seat := Vector3(cx, 0.32, cz) + along * off - to_back * 0.1
		_box("sofa", seat + up, _sized(along, l, depth - 0.24, 0.12))
		var rest := Vector3(cx, 0.55, cz) + along * off + to_back * (depth * 0.5 - 0.27)
		_box("sofa", rest + up, _sized(along, l, 0.14, 0.34))


## Cabinet doors on the front of a counter or a wardrobe: panels standing
## a little proud, with a gap between them and a brass handle each.
func _cabinet_doors(r: Rect2i, front: Vector2i, cx: float, cz: float, sx: float, sz: float, y0: float, y1: float, up: Vector3, knobs: bool) -> void:
	var width := sx if front.y != 0 else sz
	var n := maxi(1, roundi(width / 0.5))
	var along := Vector3(absf(front.y), 0, absf(front.x))
	var out := Vector3(front.x, 0, front.y)
	var face := Vector3(cx, (y0 + y1) * 0.5, cz) + out * ((sz if front.y != 0 else sx) * 0.5 + 0.006)
	var door_w := width / n
	for k in n:
		var off := -width * 0.5 + (k + 0.5) * door_w
		var c := face + along * off
		var s := _sized(along, door_w - 0.03, 0.012, y1 - y0 - 0.03)
		_box("wood_trim", c + up, s)
		var hinge_left := k % 2 == 0
		var handle_off := (door_w * 0.5 - 0.06) * (1.0 if hinge_left else -1.0)
		var handle := c + along * handle_off + out * 0.012
		if knobs:
			handle.y = y1 - 0.12
			_box("brass", handle + up, _sized(along, 0.03, 0.02, 0.03))
		else:
			handle.y = (y0 + y1) * 0.5 + 0.1
			_box("brass", handle + up, _sized(along, 0.015, 0.02, 0.18))


## A box size given its length along `along` (an x or z unit vector).
func _sized(along: Vector3, l: float, d: float, h: float) -> Vector3:
	return Vector3(l, h, d) if along.x > 0.5 else Vector3(d, h, l)


## You crawl in from the free cell next to it nearest the middle of the
## room (not the bed's head, not a doorway).
func _add_hide_spot(ch: String, r: Rect2i, f: int, centre: Vector3, size: Vector3) -> void:
	var best := Vector3i(-1, -1, -1)
	var best_dir := Vector2i.ZERO
	var best_score := INF
	var room := layout.room_at(Vector3i(r.position.x, f, r.position.y))
	var mid := Vector2(r.get_center())
	if room >= 0:
		var rr: Rect2i = layout.rooms[room].rect
		mid = Vector2(rr.position) + Vector2(rr.size) * 0.5
	for z in range(r.position.y, r.end.y):
		for x in range(r.position.x, r.end.x):
			for d in DIRS:
				var n := Vector3i(x + d.x, f, z + d.y)
				if r.has_point(Vector2i(n.x, n.z)) or not is_walkable(n) or char_at(n) == "D":
					continue
				var score := Vector2(n.x + 0.5, n.z + 0.5).distance_to(mid)
				if score < best_score:
					best_score = score
					best = n
					best_dir = d
	if best.x < 0:
		return
	var spot := HideSpot.new()
	spot.name = "Hide%d" % hide_spots.size()
	var kind := HideSpot.Kind.BED if ch == "b" else (HideSpot.Kind.TABLE if ch == "t" else HideSpot.Kind.WARDROBE)
	spot.setup(kind, centre, size, best, Vector3(best_dir.x, 0, best_dir.y))
	add_child(spot)
	hide_spots.append(spot)


## The hiding place whose access cell is `c` (the entity looks in from there).
func hide_spots_at(c: Vector3i) -> Array[HideSpot]:
	var out: Array[HideSpot] = []
	for s in hide_spots:
		if s.access == c:
			out.append(s)
	return out


## Centre of a slab of `thick` metres along side `d` of a footprint.
func _edge(cx: float, cz: float, sx: float, sz: float, d: Vector2i, thick: float, y: float) -> Vector3:
	return Vector3(cx + d.x * (sx - thick) * 0.5, y, cz + d.y * (sz - thick) * 0.5)


func _edge_size(sx: float, sz: float, d: Vector2i, thick: float, h: float) -> Vector3:
	return Vector3(thick if d.x != 0 else sx, h, thick if d.y != 0 else sz)


## The side facing away from the TV (a sofa's back), north if there is none.
func _away_from_tv(r: Rect2i) -> Vector2i:
	if is_station():
		# The show's sofa: its back to the flats, facing the rug and the cameras.
		var rug := _set_centre(Vector3i(r.position.x, 0, r.position.y))
		var away := Vector2(r.position) + Vector2(r.size) * 0.5 - Vector2(rug.x, rug.z)
		if away.length() < 0.01:
			return Vector2i(0, -1)
		if absf(away.x) > absf(away.y):
			return Vector2i(int(signf(away.x)), 0)
		return Vector2i(0, int(signf(away.y)))
	var tvs := layout.find_all("V")
	if tvs.is_empty():
		return Vector2i(0, -1)
	var to := Vector2(tvs[0].x, tvs[0].z) - Vector2(r.get_center())
	if absf(to.x) > absf(to.y):
		return Vector2i(-int(signf(to.x)), 0)
	return Vector2i(0, -int(signf(to.y)))


## A side whose cells all touch a wall (a bed's head).
## A bed's head: one of its short ends, the one against a wall if any.
func _bed_head(r: Rect2i, f: int) -> Vector2i:
	if r.size.x == r.size.y:
		return _against_wall(r, f)
	var ends: Array[Vector2i] = [Vector2i(0, -1), Vector2i(0, 1)]
	if r.size.x > r.size.y:
		ends = [Vector2i(-1, 0), Vector2i(1, 0)]
	for d in ends:
		var ok := true
		for z in range(r.position.y, r.end.y):
			for x in range(r.position.x, r.end.x):
				var edge := (d.x < 0 and x == r.position.x) or (d.x > 0 and x == r.end.x - 1) 						or (d.y < 0 and z == r.position.y) or (d.y > 0 and z == r.end.y - 1)
				if edge and not _is_solid(char_at(Vector3i(x + d.x, f, z + d.y))):
					ok = false
		if ok:
			return d
	return ends[0]


## The side against a wall, or ZERO if it stands free.
func _wall_side(r: Rect2i, f: int) -> Vector2i:
	var d := _against_wall(r, f)
	if d != Vector2i(0, -1):
		return d
	for z in range(r.position.y, r.end.y):
		for x in range(r.position.x, r.end.x):
			if z == r.position.y and not _is_solid(char_at(Vector3i(x, f, z - 1))):
				return Vector2i.ZERO
	return d


func _against_wall(r: Rect2i, f: int) -> Vector2i:
	for d: Vector2i in [Vector2i(0, -1), Vector2i(-1, 0), Vector2i(1, 0), Vector2i(0, 1)]:
		var ok := true
		for z in range(r.position.y, r.end.y):
			for x in range(r.position.x, r.end.x):
				var edge := (d.x < 0 and x == r.position.x) or (d.x > 0 and x == r.end.x - 1) \
						or (d.y < 0 and z == r.position.y) or (d.y > 0 and z == r.end.y - 1)
				if edge and not _is_solid(char_at(Vector3i(x + d.x, f, z + d.y))):
					ok = false
		if ok:
			return d
	return Vector2i(0, -1)


# --- details ----------------------------------------------------------------------

## Wooden frame round the doorway, on one side only (the door's, or the
## first open one): two frames a metre apart looked like a double door.
func _add_door_frame(c: Vector3i) -> void:
	var lintel := door_lintel(c)
	var side := Vector2i.ZERO
	if _door_plan.has(c):
		side = _door_plan[c].axis * int(_door_plan[c].face)
	for d in DIRS:
		if _is_solid(char_at(_n(c, d))):
			continue
		if side == Vector2i.ZERO:
			side = d
		if d != side:
			continue
		var n := Vector3(d.x, 0, d.y)
		var face := center(c) + n * (CELL * 0.5 + 0.02)
		var along := Vector3(-d.y, 0, d.x)
		for k: float in [-1.0, 1.0]:
			var post := face + along * k * (CELL * 0.5 - 0.04) + Vector3.UP * lintel * 0.5
			_box("wood_trim", post, Vector3(0.08 if d.y != 0 else 0.06, lintel, 0.06 if d.y != 0 else 0.08))
		var beam := face + Vector3.UP * (lintel + 0.05)
		_box("wood_trim", beam, Vector3(CELL if d.y != 0 else 0.06, 0.1, 0.06 if d.y != 0 else CELL))


## Planks nailed across a doorway from 1 m up: only crouching gets you
## under them. The entity does not care (it is a drawing).
func _add_boards(c: Vector3i) -> void:
	var d := Vector2i(1, 0) if not _is_solid(char_at(_n(c, Vector2i(1, 0)))) else Vector2i(0, 1)
	var across := Vector3(CELL if d.y != 0 else 0.04, 0, 0.04 if d.y != 0 else CELL)
	var mid := center(c)
	for k in 3:
		var h := 1.08 + k * 0.33 + _decor.randf_range(-0.04, 0.04)
		var w := 1.0 - (0.18 if k == 1 else 0.0)
		var size := Vector3(across.x * w if d.y != 0 else 0.04, 0.12, across.z * w if d.x != 0 else 0.04)
		_box("wood_trim" if k % 2 == 0 else "wood_dark", mid + Vector3.UP * h, size)
	var top := 1.0
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(CELL if d.y != 0 else 0.12, LINTEL - top, 0.12 if d.y != 0 else CELL)
	shape.shape = box
	shape.position = mid + Vector3.UP * (top + (LINTEL - top) * 0.5)
	# (Its own layer: a body bumps into it, a look goes between the boards.)
	if _boards_body == null:
		_boards_body = StaticBody3D.new()
		_boards_body.name = "Boards"
		_boards_body.collision_layer = Tuning.LAYER_BOARDS
		_boards_body.collision_mask = 0
		add_child(_boards_body)
	_boards_body.add_child(shape)
	var hint := CrouchHint.new()
	var hint_shape := CollisionShape3D.new()
	hint_shape.shape = box
	hint.add_child(hint_shape)
	hint.position = shape.position
	add_child(hint)


## A framed family photo on the face `d` of wall cell `c`.
func _add_photo(c: Vector3i, d: Vector2i) -> void:
	var n := Vector3(d.x, 0, d.y)
	var along := Vector3(-d.y, 0, d.x)
	var mid := center(c) + n * (CELL * 0.5) + along * _decor.randf_range(-0.2, 0.2) + Vector3.UP * _decor.randf_range(1.35, 1.65)
	var w := _decor.randf_range(0.34, 0.46)
	var h := w * 1.25
	_box("wood_trim", mid + n * 0.02, Vector3(w if d.y != 0 else 0.04, h, 0.04 if d.y != 0 else w))
	var q := _decor.randi() % 4
	var uv := Rect2((q % 2) * 0.5, (q / 2) * 0.5, 0.5, 0.5)
	_wall_sheet("photos", mid + n * 0.041, n, w - 0.06, h - 0.06, uv)


func _build_decor() -> void:
	for item: Dictionary in layout.decor:
		var c: Vector3i = item.cell
		var d: Vector2i = item.dir
		var n := -Vector3(d.x, 0, d.y)  # faces back into the room
		var mid := center(c) + Vector3(d.x, 0, d.y) * (CELL * 0.5 - 0.004) + Vector3.UP * 1.15
		_wall_sheet(item.tex, mid, n, 0.32, 0.4)


## A couple of loose sheets of paper on the floor.
func _add_papers(c: Vector3i) -> void:
	for i in _decor.randi_range(1, 2):
		var p := center(c) + Vector3(_decor.randf_range(-0.3, 0.3), 0.003 + i * 0.001, _decor.randf_range(-0.3, 0.3))
		var rot := _decor.randf() * TAU
		var ax := Vector3(cos(rot), 0, sin(rot)) * 0.105
		var az := Vector3(-sin(rot), 0, cos(rot)) * 0.14
		_quad("paper", [p - ax - az, p + ax - az, p + ax + az, p - ax + az],
				[Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)], Vector3.UP)


func _add_lamp(c: Vector3i, dead: bool) -> void:
	if is_station():
		_add_tube_lamp(c, dead)
		return
	var p := center(c)
	# Each kind of room has its own light: warm amber where the family sat,
	# cold green-white tubes in the kitchen and bathroom, a dim reddish
	# glow in the bedrooms, a sickly yellow in the hall, a bare bulb in the
	# storeroom.
	var kind := layout.room_type_at(c)
	var tone := LAMP_COLOR
	var power := 1.0
	var tube := false
	match kind:
		"living":
			tone = Color(1.0, 0.64, 0.36)
			power = 1.1
		"kitchen", "bathroom":
			tone = Color(0.78, 0.95, 0.86)
			power = 0.95
			tube = true
		"bedroom", "kid", "playroom", "sewing":
			tone = Color(1.0, 0.5, 0.32)
			power = 0.7
		"laundry":
			tone = Color(0.78, 0.95, 0.86)
			power = 0.85
			tube = true
		"study", "dining":
			tone = Color(1.0, 0.66, 0.4)
			power = 0.75
		"hall":
			tone = Color(0.96, 0.82, 0.5)
			power = 0.8
		_:
			tone = Color(1.0, 0.76, 0.5)
			power = 0.6
	power *= _decor.randf_range(0.8, 1.15)
	var light := FlickerLight.new()
	var fitting := MeshInstance3D.new()
	fitting.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	fitting.set_instance_shader_parameter("tone", tone)
	light.fitting = fitting
	if tube:
		# A strip fitting flat on the ceiling: a metal tray and its tube.
		fitting.mesh = _lamp_fitting(true)
		fitting.position = p + Vector3.UP * HEIGHT
		fitting.rotation.y = (absi(hash(c)) % 2) * PI / 2
		add_child(fitting)
		light.position = p + Vector3.UP * (HEIGHT - 0.32)
		add_child(light)
	else:
		# A pendant: a cord from the ceiling, an enamel shade and a bare
		# bulb under it. It hangs from `pivot`, which swings (FlickerLight).
		var pivot := Node3D.new()
		pivot.position = p + Vector3.UP * HEIGHT
		add_child(pivot)
		fitting.mesh = _lamp_fitting(false)
		pivot.add_child(fitting)
		light.position = Vector3.DOWN * (PENDANT_DROP - 0.02)
		light.pendant = pivot
		pivot.add_child(light)
	light.light_color = tone
	light.omni_range = 4.2
	light.omni_attenuation = 1.6
	light.light_volumetric_fog_energy = 0.5
	light.base_energy = power
	light.fluorescent = tube
	# The cone of light down onto the floor: dark corners round it, and a
	# shaft through the dust in the air.
	var cone := SpotLight3D.new()
	cone.light_color = tone
	cone.spot_range = HEIGHT + 0.6
	cone.spot_angle = 52.0
	cone.spot_attenuation = 0.9
	cone.spot_angle_attenuation = 1.6
	cone.light_volumetric_fog_energy = 2.2
	cone.shadow_enabled = false
	cone.distance_fade_enabled = true
	cone.distance_fade_begin = 14.0
	cone.rotation.x = -PI / 2
	light.add_child(cone)
	light.spot = cone
	light.shadow_enabled = false  # turned on near the viewer: update_shadows()
	light.distance_fade_enabled = true
	light.distance_fade_begin = 14.0
	light.dead = dead
	lamps.append(light)


## The air of the house: drifting wisps and a mist on the floor, seen in
## the lights' beams (`shaders/house_fog.gdshader`). One FogVolume over the
## whole house; it only adds to the environment's volumetric fog, so it
## costs nothing extra in draw calls (it is evaluated in the fog's froxels).
func _add_air() -> void:
	var noise := FastNoiseLite.new()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.frequency = 0.06
	noise.fractal_octaves = 2
	var tex := NoiseTexture3D.new()
	tex.width = 48
	tex.height = 48
	tex.depth = 48
	tex.seamless = true
	tex.noise = noise
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/house_fog.gdshader")
	m.set_shader_parameter("noise_tex", tex)
	m.set_shader_parameter("storey", FLOOR_H)
	var vol := FogVolume.new()
	vol.name = "Air"
	vol.shape = RenderingServer.FOG_VOLUME_SHAPE_BOX
	vol.size = Vector3(width * CELL, floors * FLOOR_H, depth * CELL)
	vol.position = Vector3(width * CELL * 0.5, floors * FLOOR_H * 0.5 - 0.2, depth * CELL * 0.5)
	vol.material = m
	add_child(vol)


## How far a pendant's bulb hangs under the ceiling (above a doorway's
## lintel: nobody walks into it).
const PENDANT_DROP := 0.5


static var _fittings := {}


## A house lamp's fitting as one mesh (one draw call, shared by every lamp):
## a pendant (ceiling rose, cord, enamel shade open below, bare bulb) or a
## strip (metal tray, tube). Its origin is on the ceiling. The colours are
## in the vertex colour; the bulb's alpha is 1 (shaders/lamp_fitting).
static func _lamp_fitting(tube: bool) -> ArrayMesh:
	if _fittings.has(tube):
		return _fittings[tube]
	var metal := Color(0.32, 0.3, 0.26, 0.0)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	if tube:
		var tray := BoxMesh.new()
		tray.size = Vector3(1.0, 0.05, 0.16)
		_fitting_part(st, tray, Transform3D(Basis(), Vector3.DOWN * 0.025), metal)
		var glass := CylinderMesh.new()
		glass.top_radius = 0.025
		glass.bottom_radius = 0.025
		glass.height = 0.9
		glass.radial_segments = 6
		glass.rings = 1
		_fitting_part(st, glass, Transform3D(Basis(Vector3.BACK, PI / 2), Vector3.DOWN * 0.07), Color(0.86, 0.95, 0.9, 1.0))
	else:
		var rose := CylinderMesh.new()
		rose.top_radius = 0.07
		rose.bottom_radius = 0.06
		rose.height = 0.03
		rose.radial_segments = 8
		rose.rings = 1
		_fitting_part(st, rose, Transform3D(Basis(), Vector3.DOWN * 0.015), metal)
		var cord := CylinderMesh.new()
		cord.top_radius = 0.008
		cord.bottom_radius = 0.008
		cord.height = PENDANT_DROP - 0.12
		cord.radial_segments = 4
		cord.rings = 1
		_fitting_part(st, cord, Transform3D(Basis(), Vector3.DOWN * cord.height * 0.5), metal)
		var shade := CylinderMesh.new()
		shade.top_radius = 0.05
		shade.bottom_radius = 0.2
		shade.height = 0.17
		shade.radial_segments = 10
		shade.rings = 1
		shade.cap_bottom = false
		_fitting_part(st, shade, Transform3D(Basis(), Vector3.DOWN * (PENDANT_DROP - 0.05)), Color(0.36, 0.42, 0.34, 0.0))  # old green enamel
		var globe := SphereMesh.new()
		globe.radius = 0.055
		globe.height = 0.11
		globe.radial_segments = 8
		globe.rings = 4
		_fitting_part(st, globe, Transform3D(Basis(), Vector3.DOWN * PENDANT_DROP), Color(0.85, 0.8, 0.7, 1.0))
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/lamp_fitting.gdshader")
	st.set_material(m)
	var mesh := st.commit()
	_fittings[tube] = mesh
	return mesh


static func _fitting_part(st: SurfaceTool, mesh: PrimitiveMesh, xf: Transform3D, color: Color) -> void:
	var arrays := mesh.get_mesh_arrays()
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	for i in index:
		st.set_color(color)
		st.set_normal((xf.basis * normals[i]).normalized())
		st.add_vertex(xf * verts[i])


## Cold moonlight falling through the window of wall cell `c` into the
## room on side `d`: a spot with the window frame as projector that draws a
## shaft in the fog; only the nearest one casts shadows (high graphics).
func _add_moonlight(c: Vector3i, d: Vector2i) -> void:
	var n := Vector3(d.x, 0, d.y)
	var window := center(c) + n * CELL * 0.5
	var spot := SpotLight3D.new()
	spot.light_color = MOON_COLOR
	spot.light_energy = 1.6
	spot.spot_range = 7.0
	spot.spot_angle = 24.0
	spot.light_projector = load("res://assets/textures/window_cookie.png")
	spot.light_volumetric_fog_energy = 2.0
	spot.shadow_enabled = false  # turned on near the viewer: update_shadows()
	spot.shadow_bias = 0.04
	spot.shadow_normal_bias = 1.5
	spot.distance_fade_enabled = true
	spot.distance_fade_begin = 16.0
	add_child(spot)
	moons.append(spot)
	spot.global_position = window - n * 0.8 + Vector3.UP * 2.4
	spot.look_at(window + n * 2.2 + Vector3.UP * 0.1, Vector3.UP)



# --- windows, trim and the outside ------------------------------------------------

## A sash window in the wall face of cell `c` seen from side `d`: the wall
## round a real opening, its plaster reveal (the wall shows REVEAL deep),
## the box frame, the upper sash and its glass, the casing, the inside sill
## and apron, a curtain rod and, under some, a radiator. The lower sash
## and the curtains are the HouseWindow (they move); the opening is blocked
## (nobody climbs out).
func _add_window(c: Vector3i, d: Vector2i, wall_key: String) -> void:
	var base := c.y * FLOOR_H
	var W := HouseWindow
	var hw := W.HALF_W
	_wall_part(c, d, -0.5, 0.5, base, base + W.SILL_Y, wall_key, base)
	_wall_part(c, d, -0.5, 0.5, base + W.HEAD_Y, base + HEIGHT, wall_key, base)
	_wall_part(c, d, -0.5, -hw, base + W.SILL_Y, base + W.HEAD_Y, wall_key, base)
	_wall_part(c, d, hw, 0.5, base + W.SILL_Y, base + W.HEAD_Y, wall_key, base)
	var n := Vector3(d.x, 0, d.y)
	var along := Vector3(-d.y, 0, d.x)
	var o := center(c) + n * CELL * 0.5
	# local (across, up, into the room) -> world
	var at := func(u: float, y: float, z: float) -> Vector3:
		return o + along * u + Vector3.UP * y + n * z
	var size := func(su: float, sy: float, sz: float) -> Vector3:
		return Vector3(absf(along.x) * su + absf(n.x) * sz, sy, absf(along.z) * su + absf(n.z) * sz)
	var box := func(key: String, u: float, y: float, z: float, su: float, sy: float, sz: float) -> void:
		_box(key, at.call(u, y, z), size.call(su, sy, sz))
	# The reveal: plaster on the jambs, the soffit and under the sill.
	var r := W.REVEAL
	for s: float in [-1.0, 1.0]:
		_quad("ceiling", [at.call(s * hw, W.SILL_Y, 0.0), at.call(s * hw, W.SILL_Y, -r), at.call(s * hw, W.HEAD_Y, -r), at.call(s * hw, W.HEAD_Y, 0.0)],
				[Vector2(0, 1.2), Vector2(r, 1.2), Vector2(r, 0), Vector2(0, 0)], -along * s)
	_quad("ceiling", [at.call(-hw, W.HEAD_Y, 0.0), at.call(hw, W.HEAD_Y, 0.0), at.call(hw, W.HEAD_Y, -r), at.call(-hw, W.HEAD_Y, -r)],
			[Vector2(0, 0), Vector2(0.84, 0), Vector2(0.84, r), Vector2(0, r)], Vector3.DOWN)
	_quad("ceiling", [at.call(-hw, W.SILL_Y, 0.0), at.call(hw, W.SILL_Y, 0.0), at.call(hw, W.SILL_Y, -r), at.call(-hw, W.SILL_Y, -r)],
			[Vector2(0, 0), Vector2(0.84, 0), Vector2(0.84, r), Vector2(0, r)], Vector3.UP)
	# The box frame the sashes run in, and the sill outside, sloping off.
	var fz := -(W.LOWER_DEPTH + W.UPPER_DEPTH) * 0.5
	var fd := W.UPPER_DEPTH - W.LOWER_DEPTH + W.SASH_THICK + 0.04
	for s: float in [-1.0, 1.0]:
		box.call("window_frame", s * (hw - 0.025), (W.SILL_Y + W.HEAD_Y) * 0.5, fz, 0.05, W.HEAD_Y - W.SILL_Y, fd)
	box.call("window_frame", 0.0, W.HEAD_Y - 0.025, fz, hw * 2.0, 0.05, fd)
	box.call("window_frame", 0.0, W.SILL_Y + 0.02, fz, hw * 2.0, 0.04, fd)
	box.call("window_frame", 0.0, W.SILL_Y - 0.01, -r - 0.02, hw * 2.0 + 0.12, 0.05, 0.16)
	# The upper sash (it stays put).
	var frame := func(p: Vector3, sz: Vector3) -> void:
		box.call("window_frame", p.x, p.y, p.z - W.UPPER_DEPTH, sz.x, sz.y, sz.z)
	var pane := func(x0: float, x1: float, y0: float, y1: float) -> void:
		var z := -W.UPPER_DEPTH
		_quad("glass", [at.call(x0, y0, z), at.call(x1, y0, z), at.call(x1, y1, z), at.call(x0, y1, z)],
				[Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)], n)
	W.add_sash(frame, pane, W.SASH_TOP - W.SASH_H, false)
	# Inside: the casing round the opening (proud of the wall, a cap on the
	# head), the sill board you could lean on and the apron under it.
	for s: float in [-1.0, 1.0]:
		box.call("window_frame", s * (hw + 0.035), (W.SILL_Y + W.HEAD_Y + 0.08) * 0.5, 0.01, 0.07, W.HEAD_Y + 0.08 - W.SILL_Y, 0.02)
	box.call("window_frame", 0.0, W.HEAD_Y + 0.045, 0.011, hw * 2.0 + 0.16, 0.09, 0.022)
	box.call("window_frame", 0.0, W.HEAD_Y + 0.1, 0.018, hw * 2.0 + 0.2, 0.022, 0.036)
	box.call("window_frame", 0.0, W.SILL_Y - 0.018, -0.03, hw * 2.0 + 0.2, 0.036, 0.2)
	box.call("window_frame", 0.0, W.SILL_Y - 0.08, 0.01, hw * 2.0 + 0.1, 0.09, 0.02)
	# The curtain rod on two brackets, a knob at each end.
	box.call("wood_dark", 0.0, W.ROD_Y + 0.02, W.CURTAIN_OUT, hw * 2.0 + 0.5, 0.025, 0.025)
	for s: float in [-1.0, 1.0]:
		box.call("brass", s * (hw + 0.27), W.ROD_Y + 0.02, W.CURTAIN_OUT, 0.045, 0.045, 0.045)
		box.call("brass", s * (hw + 0.18), W.ROD_Y + 0.02, W.CURTAIN_OUT * 0.5, 0.02, 0.02, W.CURTAIN_OUT)
	# A cast-iron radiator under about half of them.
	var room := c + Vector3i(d.x, 0, d.y)
	if is_walkable(room) and _decor.randf() < 0.5:
		var cols := 9
		var rw := 0.66
		for k in cols:
			var u := -rw * 0.5 + (k + 0.5) * rw / cols
			box.call("enamel", u, 0.1 + 0.25, 0.1, rw / cols - 0.018, 0.5, 0.11)
		box.call("enamel", 0.0, 0.14, 0.1, rw, 0.035, 0.07)
		box.call("enamel", 0.0, 0.56, 0.1, rw, 0.035, 0.07)
		for s: float in [-1.0, 1.0]:
			box.call("enamel", s * (rw * 0.5 - 0.04), 0.05, 0.1, 0.05, 0.1, 0.09)
		box.call("brass", rw * 0.5 + 0.03, 0.2, 0.1, 0.05, 0.03, 0.03)  # the valve
		var rshape := CollisionShape3D.new()
		var rbox := BoxShape3D.new()
		rbox.size = size.call(rw, 0.6, 0.14)
		rshape.shape = rbox
		rshape.position = at.call(0.0, 0.3, 0.1)
		_furniture_body.add_child(rshape)
	# Nobody climbs out: the opening is shut to bodies even when it is open.
	var shape := CollisionShape3D.new()
	var block := BoxShape3D.new()
	block.size = size.call(hw * 2.0, W.HEAD_Y - W.SILL_Y, 0.08)
	shape.shape = block
	shape.position = at.call(0.0, (W.SILL_Y + W.HEAD_Y) * 0.5, -W.UPPER_DEPTH)
	_bump_body.add_child(shape)  # (shut to bodies, not to looks)
	_window_plan.append([c, d, _decor.randf() < 0.3])


## The skirting board at the foot of a wall face (wallpapered walls; the
## tiles go down to the floor) and a plaster cornice where it meets the
## ceiling. A touch longer than the face, so outside corners close.
func _add_wall_trim(c: Vector3i, d: Vector2i, base: float, top: float, key: String) -> void:
	var n := Vector3(d.x, 0, d.y)
	var along := Vector3(-d.y, 0, d.x)
	var o := center(c) + n * CELL * 0.5
	var size := func(su: float, sy: float, sz: float) -> Vector3:
		return Vector3(absf(along.x) * su + absf(n.x) * sz, sy, absf(along.z) * su + absf(n.z) * sz)
	if key.begins_with("wallpaper"):
		_box("wood_dark", o + n * 0.011 + Vector3.UP * 0.095, size.call(CELL + 0.044, 0.19, 0.022))
		_box("wood_dark", o + n * 0.016 + Vector3.UP * 0.192, size.call(CELL + 0.064, 0.016, 0.032))
	if is_equal_approx(top, base + HEIGHT) and not is_station():
		_box("ceiling", o + n * 0.02 + Vector3.UP * (top - 0.045), size.call(CELL + 0.08, 0.09, 0.04))
		_box("ceiling", o + n * 0.033 + Vector3.UP * (top - 0.012), size.call(CELL + 0.13, 0.024, 0.066))


## What the windows look out on: the house's outer walls (the wall shows
## HouseWindow.REVEAL deep), the lawn round it and, OUTSIDE_FAR away all
## round, the night (trees, a fence, the neighbours' lit window, the sky)
## and the lawn (the grass at the foot of the same picture).
## Unlit and dim (the moon is in the texture); a node of its own, so the
## occlusion culling skips it when no window is in view.
const OUTSIDE_FAR := 9.0
const OUTSIDE_TEX := 16.0   # metres covered by outside.png each way
const GROUND_Y := -0.3


func _build_outside() -> void:
	var st_far := SurfaceTool.new()
	st_far.begin(Mesh.PRIMITIVE_TRIANGLES)
	var w := width * CELL
	var dp := depth * CELL
	var R := OUTSIDE_FAR
	var top := GROUND_Y + OUTSIDE_TEX
	var ring := [Vector3(-R, 0, -R), Vector3(w + R, 0, -R), Vector3(w + R, 0, dp + R), Vector3(-R, 0, dp + R)]
	var u := 0.0
	for i in 4:
		var a: Vector3 = ring[i]
		var b: Vector3 = ring[(i + 1) % 4]
		var len := a.distance_to(b) / OUTSIDE_TEX
		var p := [a + Vector3.UP * GROUND_Y, b + Vector3.UP * GROUND_Y, b + Vector3.UP * top, a + Vector3.UP * top]
		var uv := [Vector2(u, 1), Vector2(u + len, 1), Vector2(u + len, 0), Vector2(u, 0)]
		var inward := ((Vector3(w * 0.5, 0, dp * 0.5) - (a + b) * 0.5) * Vector3(1, 0, 1)).normalized()
		_quad_into(st_far, p, uv, inward)
		u += len
	# The lawn: the grass at the foot of the same picture (one draw call).
	var g := [Vector3(-R, GROUND_Y, -R), Vector3(w + R, GROUND_Y, -R), Vector3(w + R, GROUND_Y, dp + R), Vector3(-R, GROUND_Y, dp + R)]
	_quad_into(st_far, g, g.map(func(v: Vector3) -> Vector2: return Vector2(v.x / OUTSIDE_TEX, 0.996)), Vector3.UP)
	var mesh := ArrayMesh.new()
	st_far.commit(mesh)
	mesh.surface_set_material(0, _night_material("outside"))
	var mi := MeshInstance3D.new()
	mi.name = "Outside"
	mi.mesh = mesh
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


## The house's outer walls, seen only through the windows (the wall shows
## HouseWindow.REVEAL deep there), with a hole at each window; part of the
## house mesh (its dark wood surface: no draw call of its own).
func _build_facade() -> void:
	var r := HouseWindow.REVEAL
	for f in floors:
		var y0 := f * FLOOR_H + (GROUND_Y if f == 0 else 0.0)
		var y1 := (f + 1) * FLOOR_H
		for side in 4:
			var count := width if side < 2 else depth
			for k in count:
				var cc: Vector3i
				var d: Vector2i  # into the house
				match side:
					0: cc = Vector3i(k, f, 0); d = Vector2i(0, 1)
					1: cc = Vector3i(k, f, depth - 1); d = Vector2i(0, -1)
					2: cc = Vector3i(0, f, k); d = Vector2i(1, 0)
					_: cc = Vector3i(width - 1, f, k); d = Vector2i(-1, 0)
				var n := Vector3(d.x, 0, d.y)
				var along := Vector3(-d.y, 0, d.x)
				var o := center(cc) + n * (CELL * 0.5 - r)
				o.y = 0.0
				# Clipped at the corners, where two outer walls meet.
				var lo := -0.5
				var hi := 0.5
				if k == 0:
					lo = 0.5 - r
				if k == count - 1:
					hi = -0.5 + r
				var faces: Array = []
				if char_at(cc) == "W":
					var hw := HouseWindow.HALF_W
					var base := f * FLOOR_H
					faces = [[lo, hi, y0, base + HouseWindow.SILL_Y], [lo, hi, base + HouseWindow.HEAD_Y, y1],
							[lo, -hw, base + HouseWindow.SILL_Y, base + HouseWindow.HEAD_Y], [hw, hi, base + HouseWindow.SILL_Y, base + HouseWindow.HEAD_Y]]
				else:
					faces = [[lo, hi, y0, y1]]
				for fc: Array in faces:
					var a := o + along * float(fc[0])
					var b := o + along * float(fc[1])
					_quad("wood_dark", [a + Vector3.UP * fc[2], b + Vector3.UP * fc[2], b + Vector3.UP * fc[3], a + Vector3.UP * fc[3]],
							[Vector2(0, fc[2]), Vector2(1, fc[2]), Vector2(1, fc[3]), Vector2(0, fc[3])], -n)


func _night_material(key: String) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://assets/textures/%s.png" % key)
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	m.texture_repeat = true
	return m


static func _quad_into(st: SurfaceTool, p: Array, uv: Array, n: Vector3) -> void:
	var order := [0, 1, 2, 0, 2, 3]
	if ((p[1] as Vector3) - p[0]).cross((p[2] as Vector3) - p[0]).dot(n) > 0.0:
		order = [0, 2, 1, 0, 3, 2]
	for i: int in order:
		st.set_normal(n)
		st.set_uv(uv[i])
		st.add_vertex(p[i])


# --- Canal 9 (the second night) ---------------------------------------------------

func _room_type(r: Rect2i, f: int) -> String:
	return layout.room_type_at(Vector3i(r.position.x, f, r.position.y))


func _station_floor_key(c: Vector3i, ch: String) -> String:
	if ch == ",":
		return "floor_tile"
	if ch == "r":
		return "rug"  # the show's own rug, on the set
	match layout.room_type_at(c):
		"studio":
			return "floor_studio"
		"office", "control":
			return "carpet"
		"restroom":
			return "floor_tile"
	return "floor_lino"


func _ceiling_key(c: Vector3i) -> String:
	if not is_station():
		return "ceiling"
	# The studio has no ceiling to speak of: black paint, a lighting grid.
	return "metal" if layout.room_type_at(c) == "studio" else "ceiling_tiles"


## Flat emissive colours (keys "glow_<name>"): the LEDs of the racks, the
## bulbs round the mirrors, the monitors' pictures.
func _glow_material(key: String) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	match key:
		"glow_red":
			m.albedo_color = Color(0.9, 0.12, 0.08)
			m.emission = Color(1.0, 0.1, 0.05)
			m.emission_energy_multiplier = 1.6
		"glow_green":
			m.albedo_color = Color(0.2, 0.9, 0.3)
			m.emission = Color(0.2, 1.0, 0.35)
			m.emission_energy_multiplier = 1.2
		"glow_amber":
			m.albedo_color = Color(1.0, 0.7, 0.2)
			m.emission = Color(1.0, 0.6, 0.15)
			m.emission_energy_multiplier = 1.0
		"glow_bulb":
			m.albedo_color = Color(1.0, 0.88, 0.7)
			m.emission = Color(1.0, 0.8, 0.55)
			m.emission_energy_multiplier = 1.4
		"glow_tube":
			m.albedo_color = Color(0.86, 0.95, 0.9)
			m.emission = Color(0.8, 0.95, 0.88)
			m.emission_energy_multiplier = 0.0  # set by its FlickerLight
		"show_print":
			# A still of the programme printed on paper: not lit, faded.
			m.albedo_texture = load(TvShow.SHEET) as Texture2D
			m.albedo_color = Color(0.8, 0.76, 0.66)
			m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
			m.roughness = 0.5
			_mats[key] = m
			return m
		"glow_show":
			# The monitors in the control room, still showing the tape: a
			# frame of the programme, frozen.
			m.albedo_texture = load(TvShow.SHEET) as Texture2D
			m.albedo_color = Color(0.08, 0.08, 0.08)
			m.emission_enabled = true
			m.emission_texture = m.albedo_texture
			m.emission = Color(0.55, 0.62, 0.75)
			m.emission_energy_multiplier = 0.35
			m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	if key != "glow_show":
		m.emission_enabled = true
	m.roughness = 0.4
	_mats[key] = m
	return m


## A collision box for a piece built of separate parts.
func _add_furniture_box(cx: float, cz: float, sx: float, sz: float, h: float, base: float) -> void:
	var shape := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(sx, h, sz)
	shape.shape = bs
	shape.position = Vector3(cx, base + h * 0.5, cz)
	_furniture_body.add_child(shape)


## The middle of the set: the rug in the studio (the room of `c`); the
## room's middle if it has none.
func _set_centre(c: Vector3i) -> Vector3:
	var room := layout.room_at(c)
	var sum := Vector3.ZERO
	var n := 0
	for rc in layout.find_all("r"):
		if layout.room_at(rc) == room:
			sum += center(rc)
			n += 1
	if n > 0:
		return sum / n
	if room >= 0:
		var rr: Rect2i = layout.rooms[room].rect
		return Vector3(rr.position.x + rr.size.x * 0.5, 0, rr.position.y + rr.size.y * 0.5)
	return center(c)


## The mixing desk in the control room: a steel body, a sloping panel of
## faders and knobs, and the monitors along the back, still showing the
## programme (a frozen frame each).
func _console(r: Rect2i, f: int, cx: float, cz: float, sx: float, sz: float, up: Vector3) -> void:
	var front := -_against_wall(r, f)
	var out := Vector3(front.x, 0, front.y)
	var along := Vector3(absf(front.y), 0, absf(front.x))
	var length := sx if front.y != 0 else sz
	var deep := sz if front.y != 0 else sx
	_box("metal", Vector3(cx, 0.36, cz) + up, Vector3(sx - 0.04, 0.72, sz - 0.04))
	_box("plastic", Vector3(cx, 0.75, cz) + out * 0.08 + up, _sized(along, length, deep - 0.16, 0.06))  # the panel
	_box("metal", Vector3(cx, 0.73, cz) + out * (deep * 0.5 - 0.04) + up, _sized(along, length + 0.02, 0.08, 0.04))  # the arm rest
	var n := maxi(2, int(length / 0.12))
	for k in n:
		var at := Vector3(cx, 0.79, cz) + along * (-length * 0.5 + (k + 0.5) * length / n)
		_box("metal", at + out * (0.05 + _decor.randf_range(-0.1, 0.1)) + up, _sized(along, 0.025, 0.05, 0.03))  # a fader
		if _decor.randf() < 0.5:
			_box("glow_red" if _decor.randf() < 0.3 else "glow_green", at - out * 0.18 + up, Vector3(0.012, 0.01, 0.012))
	# The monitors, along the back on a shelf.
	var shelf := Vector3(cx, 0.95, cz) - out * (deep * 0.5 - 0.2) + up
	_box("metal", shelf, _sized(along, length, 0.36, 0.04))
	var frames := [TvShow.EMPTY, TvShow.STARE_DARK, TvShow.STATIC_A, TvShow.BARS, TvShow.CLOSE, TvShow.STATIC_B, TvShow.STARE]
	var count := maxi(1, int(length / 0.55))
	for k in count:
		var at := shelf + along * (-length * 0.5 + (k + 0.5) * length / count) + Vector3.UP * 0.22
		_box("plastic", at, _sized(along, 0.44, 0.36, 0.38))
		var frame: int = frames[_decor.randi() % frames.size()]
		var uv := Rect2(float(frame * TvShow.FRAME.x) / 9600.0, 0, float(TvShow.FRAME.x) / 9600.0, 1)
		_wall_sheet("glow_show", at + out * 0.181, out, 0.34, 0.26, uv)


## A bank of steel lockers, against the wall: vents, a gap between doors.
func _lockers(r: Rect2i, f: int, cx: float, cz: float, sx: float, sz: float, up: Vector3) -> void:
	var front := -_against_wall(r, f)
	var out := Vector3(front.x, 0, front.y)
	var along := Vector3(absf(front.y), 0, absf(front.x))
	var length := sx if front.y != 0 else sz
	var deep := sz if front.y != 0 else sx
	_box("locker", Vector3(cx, 0.98, cz) + up, Vector3(sx, 1.8, sz))
	_box("metal", Vector3(cx, 0.04, cz) + up, Vector3(sx - 0.04, 0.08, sz - 0.04))
	_box("metal", Vector3(cx, 1.895, cz) + up, Vector3(sx + 0.02, 0.03, sz + 0.02))
	var n := maxi(1, roundi(length / 0.4))
	var face := Vector3(cx, 0, cz) + out * (deep * 0.5 + 0.004) + up
	for k in n:
		var at := face + along * (-length * 0.5 + (k + 0.5) * length / n)
		if k > 0:
			_box("plastic", face + along * (-length * 0.5 + k * length / n) + Vector3.UP * 0.98, _sized(along, 0.012, 0.006, 1.76))
		for v in 3:  # the louvres
			_box("plastic", at + Vector3.UP * (1.66 - v * 0.05), _sized(along, 0.2, 0.006, 0.014))
		_box("metal", at + along * (0.13 if k % 2 == 0 else -0.13) + Vector3.UP * 1.0 + out * 0.01, _sized(along, 0.025, 0.02, 0.12))  # the latch


## A studio camera on its pedestal: a weighted base on three castors, the
## column, the pan head and the camera body with its hood, pointed at the
## set. Off: its red tally light is dark.
func _studio_camera(c: Vector3i) -> void:
	var p := center(c)
	var to := _set_centre(c) - p
	to.y = 0.0
	var aim := to.normalized() if to.length() > 0.01 else Vector3.FORWARD
	if absf(aim.x) > absf(aim.z):
		aim = Vector3(signf(aim.x), 0, 0)
	else:
		aim = Vector3(0, 0, signf(aim.z))
	var side := Vector3(absf(aim.z), 0, absf(aim.x))
	_box("metal", p + Vector3.UP * 0.08, Vector3(0.62, 0.1, 0.62))
	for k in 3:
		var a := TAU * k / 3.0
		_box("plastic", p + Vector3(cos(a) * 0.26, 0.035, sin(a) * 0.26), Vector3(0.07, 0.07, 0.07))
	_box("metal", p + Vector3.UP * 0.62, Vector3(0.12, 1.0, 0.12))
	_box("metal", p + Vector3.UP * 1.13, Vector3(0.22, 0.04, 0.22))  # the steering ring
	var body := p + Vector3.UP * 1.3 + aim * 0.05
	_box("plastic", body, _sized(side, 0.3, 0.5, 0.3))
	_box("metal", body + aim * 0.34, _sized(side, 0.22, 0.2, 0.22))  # the lens
	_box("plastic", body + aim * 0.45 + Vector3.UP * 0.0, _sized(side, 0.26, 0.04, 0.26))  # its hood
	_box("plastic", body - aim * 0.2 + Vector3.UP * 0.22, _sized(side, 0.24, 0.2, 0.16))  # the viewfinder
	_box("metal", body - aim * 0.5 + Vector3.DOWN * 0.08, _sized(aim.abs(), 0.5, 0.03, 0.03))  # the pan bar
	_box("plastic", body + Vector3.UP * 0.16 + aim * 0.2, Vector3(0.03, 0.02, 0.03))  # the tally, off


## A 19-inch rack of transmitter gear: steel, rows of panels, a few LEDs
## still lit (the only thing in the building that never went off).
func _rack(p: Vector3, front: Vector3) -> void:
	var along := Vector3(absf(front.z), 0, absf(front.x))
	_box("metal", p + Vector3.UP * 0.95, Vector3(0.82, 1.9, 0.82))
	var face := p + front * 0.412
	var y := 0.18
	while y < 1.75:
		var h := [0.09, 0.13, 0.18, 0.27][_decor.randi() % 4] as float
		_box("plastic", face + Vector3.UP * (y + h * 0.5), _sized(along, 0.7, 0.012, h - 0.015))
		for k in _decor.randi_range(0, 3):
			var key := ["glow_red", "glow_green", "glow_amber"][_decor.randi() % 3] as String
			_box(key, face + front * 0.008 + along * (-0.3 + k * 0.05) + Vector3.UP * (y + h * 0.5), Vector3(0.015, 0.012, 0.015))
		y += h
	_box("metal", face + Vector3.UP * 1.84, _sized(along, 0.78, 0.02, 0.08))


## A costume of Vecinito hung on its hook, empty: a plain prop.
func _costume(c: Vector3i) -> void:
	var m := HuskModel.new()
	m.name = "Costume%d_%d" % [c.x, c.z]
	m.setup(HuskModel.Pose.SLUMP, false)
	m.position = center(c)
	var face := _toward_middle(c)
	m.rotation.y = atan2(-face.x, -face.z) + _decor.randf_range(-0.15, 0.15)
	add_child(m)
	_hook(center(c))


## A wire hook down from the ceiling, holding a costume up by the head.
func _hook(p: Vector3) -> void:
	var top := HEIGHT
	_box("metal", p + Vector3.UP * (top - 0.33), Vector3(0.014, 0.66, 0.014))
	_box("metal", p + Vector3.UP * (top - 0.67), Vector3(0.05, 0.014, 0.014))


## Round the make-up mirror: a dark glass on the wall over the counter, and
## the bulbs, most of them dead.
func _make_up_mirror(r: Rect2i, f: int, cx: float, cz: float, sx: float, sz: float, up: Vector3) -> void:
	var wall := _against_wall(r, f)
	var out := Vector3(-wall.x, 0, -wall.y)
	var along := Vector3(absf(wall.y), 0, absf(wall.x))
	var length := sx if wall.y != 0 else sz
	var deep := sz if wall.y != 0 else sx
	var mid := Vector3(cx, 1.45, cz) - out * (deep * 0.5 - 0.01) + up
	_box("plastic", mid, _sized(along, length - 0.2, 0.012, 0.7))
	var n := maxi(3, int(length / 0.22))
	for k in n:
		var key := "glow_bulb" if _decor.randf() < 0.2 else "enamel"
		_box(key, mid + out * 0.03 + along * (-(length - 0.3) * 0.5 + k * (length - 0.3) / (n - 1)) + Vector3.UP * 0.4, Vector3(0.06, 0.06, 0.06))


## The set of the show in the studio: the flats of its living room behind
## the sofa (wallpaper in front, bare braces behind), a doorway flat with
## nothing behind it, and the lighting grid overhead with its lamps aimed
## at the set.
func _build_set() -> void:
	for room: int in layout.rooms.size():
		if str(layout.rooms[room].type) != "studio":
			continue
		var rr: Rect2i = layout.rooms[room].rect
		var sofa: Array[Vector3i] = []
		for c in layout.find_all("s"):
			if layout.room_at(c) == room:
				sofa.append(c)
		if not sofa.is_empty():
			var rect := Rect2i(Vector2i(sofa[0].x, sofa[0].z), Vector2i.ONE)
			for c in sofa:
				rect = rect.expand(Vector2i(c.x, c.z)).expand(Vector2i(c.x, c.z) + Vector2i.ONE)
			var back := _away_from_tv(rect)
			var out := Vector3(back.x, 0, back.y)
			var along := Vector3(absf(back.y), 0, absf(back.x))
			var length := float(rect.size.x if back.y != 0 else rect.size.y)
			var mid := Vector3(rect.position.x + rect.size.x * 0.5, 0, rect.position.y + rect.size.y * 0.5)
			var edge := mid + out * ((rect.size.y if back.y != 0 else rect.size.x) * 0.5 + 0.08)
			var h := 2.3
			# The flat: a frame of battens, painted canvas on the front.
			_box("wood_trim", edge + Vector3.UP * h * 0.5, _sized(along, length, 0.06, h))
			_wall_sheet("wallpaper", edge - out * 0.031 + Vector3.UP * h * 0.5, -out, length, h, Rect2(0, 0, length / WALL_TEX_WIDTH, h / HEIGHT))
			_box("wood_dark", edge - out * 0.035 + Vector3.UP * 0.06, _sized(along, length, 0.02, 0.12))  # painted skirting
			for k in int(length) + 1:  # the braces behind, and their weights
				var at := edge + along * (-length * 0.5 + k * length / maxf(1.0, int(length)))
				_box("wood_dark", at + out * 0.3 + Vector3.UP * 0.9, Vector3(0.04, 1.6, 0.04))
				_box("wood_dark", at + out * 0.25, _sized(out.abs(), 0.5, 0.06, 0.05))
				_box("metal", at + out * 0.45 + Vector3.UP * 0.06, Vector3(0.16, 0.12, 0.16))
			_add_furniture_box(edge.x, edge.z, length if along.x > 0.5 else 0.06, 0.06 if along.x > 0.5 else length, h, 0.0)
			# A picture on the set's wall, the one on the tape.
			_wall_sheet("photos", edge - out * 0.035 + Vector3.UP * 1.5, -out, 0.5, 0.4, Rect2(0, 0, 0.5, 0.5))
		# The lighting grid: pipes across the room, and lamps hung off them.
		var target := _set_centre(Vector3i(rr.position.x, 0, rr.position.y))
		_ghost_light(target)
		var y := HEIGHT - 0.25
		var x := rr.position.x + 1.5
		while x < rr.end.x - 1.0:
			_box("metal", Vector3(x, y, rr.position.y + rr.size.y * 0.5), Vector3(0.05, 0.05, rr.size.y - 0.4))
			for z in [rr.position.y + 1.5, rr.end.y - 1.5]:
				var lamp := Vector3(x, y - 0.2, z)
				if lamp.distance_to(Vector3(target.x, lamp.y, target.z)) < 1.6:
					continue
				_box("metal", lamp + Vector3.UP * 0.12, Vector3(0.03, 0.16, 0.03))
				var aim := (Vector3(target.x, 0, target.z) - Vector3(lamp.x, 0, lamp.z)).normalized()
				_box("plastic", lamp, Vector3(0.26, 0.26, 0.26))
				_box("metal", lamp + aim * 0.16 + Vector3.DOWN * 0.04, Vector3(0.2, 0.2, 0.2) - aim.abs() * 0.16)  # the barn doors
			x += 2.0



## The station's lights: fluorescent tubes in a steel box with a diffuser,
## cold green-white, stuttering; in the studio only the dim work light
## over the floor (the show's lamps are off).
func _add_tube_lamp(c: Vector3i, dead: bool) -> void:
	var p := center(c)
	var kind := layout.room_type_at(c)
	var studio := kind == "studio"
	var long_x := is_walkable(_n(c, Vector2i(1, 0))) or is_walkable(_n(c, Vector2i(-1, 0)))
	var size := Vector3(1.2, 0.06, 0.28) if long_x else Vector3(0.28, 0.06, 1.2)
	if studio:
		size = Vector3(0.4, 0.1, 0.4)
	_box("metal", p + Vector3.UP * (HEIGHT - 0.03), size + Vector3(0.04, 0, 0.04))
	var diffuser := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(size.x - 0.06, 0.01, size.z - 0.06)
	diffuser.mesh = bm
	diffuser.position = p + Vector3.UP * (HEIGHT - 0.065)
	diffuser.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var bulb := StandardMaterial3D.new()
	var tone := Color(0.8, 0.95, 0.88)
	var power := 0.95
	match kind:
		"hall":
			power = 0.85
		"studio":
			tone = Color(1.0, 0.7, 0.45)
			power = 0.85
		"control", "transmitter":
			tone = Color(0.72, 0.86, 1.0)
			power = 0.7
		"office", "breakroom", "dressing":
			power = 0.9
		_:
			power = 0.75
	power *= _decor.randf_range(0.8, 1.1)
	bulb.albedo_color = tone
	bulb.emission_enabled = true
	bulb.emission = tone
	diffuser.material_override = bulb
	add_child(diffuser)
	var light := FlickerLight.new()
	light.position = p + Vector3.UP * (HEIGHT - 0.3)
	light.light_color = tone
	light.omni_range = 4.6
	light.omni_attenuation = 1.5
	light.light_volumetric_fog_energy = 0.4
	light.base_energy = power
	light.fluorescent = not studio
	var cone := SpotLight3D.new()
	cone.light_color = tone
	cone.spot_range = HEIGHT + 0.6
	cone.spot_angle = 60.0
	cone.spot_attenuation = 0.9
	cone.spot_angle_attenuation = 1.4
	cone.light_volumetric_fog_energy = 1.8
	cone.shadow_enabled = false
	cone.distance_fade_enabled = true
	cone.distance_fade_begin = 14.0
	cone.rotation.x = -PI / 2
	light.add_child(cone)
	light.spot = cone
	light.shadow_enabled = false  # turned on near the viewer: update_shadows()
	light.distance_fade_enabled = true
	light.distance_fade_begin = 14.0
	light.dead = dead
	light.bulb = bulb
	add_child(light)
	lamps.append(light)


## The ghost light: a bare bulb on a stand, left burning on the empty set
## (an old theatre habit). It is a lamp like the others: it dies with the
## power.
func _ghost_light(at: Vector3) -> void:
	var p := at + Vector3(0.35, 0, 0.35)
	_box("metal", p + Vector3.UP * 0.02, Vector3(0.36, 0.04, 0.36))
	_box("metal", p + Vector3.UP * 0.8, Vector3(0.035, 1.56, 0.035))
	_box("metal", p + Vector3.UP * 1.62, Vector3(0.1, 0.03, 0.1))
	for k in 4:  # the wire cage round the bulb
		var a := TAU * k / 4.0
		_box("metal", p + Vector3(cos(a) * 0.07, 1.72, sin(a) * 0.07), Vector3(0.01, 0.2, 0.01))
	_add_furniture_box(p.x, p.z, 0.3, 0.3, 1.8, 0.0)
	var bulb := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.05
	sm.height = 0.12
	sm.radial_segments = 8
	sm.rings = 4
	bulb.mesh = sm
	bulb.position = p + Vector3.UP * 1.71
	bulb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var glow := StandardMaterial3D.new()
	glow.albedo_color = Color(1.0, 0.85, 0.6)
	glow.emission_enabled = true
	glow.emission = Color(1.0, 0.75, 0.45)
	bulb.material_override = glow
	add_child(bulb)
	var light := FlickerLight.new()
	light.position = p + Vector3.UP * 1.71
	light.light_color = Color(1.0, 0.72, 0.45)
	light.omni_range = 6.0
	light.omni_attenuation = 1.4
	light.light_volumetric_fog_energy = 0.8
	light.base_energy = 0.9
	light.shadow_enabled = false
	light.distance_fade_enabled = true
	light.distance_fade_begin = 16.0
	light.bulb = glow
	add_child(light)
	lamps.append(light)


## A framed still of the programme on a corridor wall (Canal 9): Vecinito
## and the set, the cover, the opening; never the frames that went wrong.
func _add_poster(c: Vector3i, d: Vector2i) -> void:
	var n := Vector3(d.x, 0, d.y)
	var mid := center(c) + n * (CELL * 0.5) + Vector3.UP * 1.5
	var w := 0.56
	var h := 0.42
	_box("metal", mid + n * 0.012, Vector3(w if d.y != 0 else 0.024, h, 0.024 if d.y != 0 else w))
	var frames := [TvShow.COVER_A, TvShow.COVER_B, TvShow.OPEN_A, TvShow.PART, TvShow.LEAN, TvShow.SEEK_A]
	var frame: int = frames[_decor.randi() % frames.size()]
	var uv := Rect2(float(frame * TvShow.FRAME.x) / 9600.0, 0, float(TvShow.FRAME.x) / 9600.0, 1)
	_wall_sheet("show_print", mid + n * 0.025, n, w - 0.05, h - 0.05, uv)
