class_name SchoolGenerator
extends RefCounted
## The third night: the neighbourhood's school, generated from a seed and
## sized for the tapes to recover, on the same grid as the house
## (HouseLayout, kind "school"), so the Level, the paths, the doors, the
## hiding places and the pickups work the same way.
## One floor, laid out for running: a corridor across the front (the way
## in and out), another along the back under the windows, and two more
## joining them, a ring you can go round with El Castigado behind you; the
## rooms in the two blocks between them, most with two doors to shut.
##   gym        the biggest: a bare floor, wall bars, vaulting boxes; far to
##              see across, nowhere to break its run
##   canteen    long tables to get under, the serving counter
##   classroom  rows of desks, the blackboard, the teacher's table; in the
##              corner of one of them El Castigado stands facing the wall
##              until the first tape is taken
##   library    aisles of shelves
##   staff      the teachers' room · office the headmaster's
##   restroom   tiles, the basins · storage boxes, shelves

const MIN_TAPES := HouseGenerator.MIN_TAPES
const MAX_TAPES := HouseGenerator.MAX_TAPES
## By size, the biggest first (the gym has its own place); the smallest is
## the restroom.
const FIXED: Array[String] = ["canteen", "classroom", "library", "classroom", "staff", "classroom", "office"]
const POOL: Array[String] = ["classroom", "storage", "classroom", "office", "storage"]
## Cells between a corridor's lockers.
const LOCKER_EVERY := 10
## A window every so many cells of outer wall: the back corridor, the rooms.
const WINDOWS_HALL := 4
const WINDOWS_ROOM := 3


static func generate(p_seed: int, tapes: int) -> HouseLayout:
	tapes = clampi(tapes, MIN_TAPES, MAX_TAPES)
	var last: HouseLayout = null
	for attempt in 60:
		var layout := _try(p_seed * 41 + attempt * 5807 + 23, tapes)
		if layout == null:
			continue
		last = layout
		if layout.validate().is_empty() and _complete(layout):
			return layout
	push_error("SchoolGenerator: no valid school for seed %d (%s)" % [p_seed, last.validate() if last else "none"])
	return last


## Every school has its gym, a classroom with its desks and somewhere to hide.
static func _complete(L: HouseLayout) -> bool:
	var types := {}
	for r in L.rooms:
		types[r.type] = true
	return types.has("gym") and types.has("canteen") and types.has("classroom") and types.has("restroom") \
			and L.find_all("d").size() >= 6 and not (L.find_all("t").is_empty() and L.find_all("w").is_empty())


static func _try(p_seed: int, tapes: int) -> HouseLayout:
	var rng := RandomNumberGenerator.new()
	rng.seed = p_seed
	var area := 700.0 + (tapes - MIN_TAPES) * 58.0
	var w := clampi(roundi(sqrt(area * 1.6)), 32, 42)
	var d := clampi(roundi(area / w), 20, 28)
	var L := HouseLayout.new()
	L.kind = "school"
	L.setup(w, d, 1)
	# The ring of corridors, one room (they are one space). Half of the
	# schools are the mirror image.
	var flip := rng.randf() < 0.5
	var spine_x := clampi(roundi(w * 0.4) + rng.randi_range(-1, 1), 10, w - 18)
	var front := Rect2i(1, d - 3, w - 2, 2)
	var hall := HouseGenerator._add_room(L, 0, front, "hall")
	for r: Rect2i in [front, Rect2i(1, 1, w - 2, 2), Rect2i(spine_x, 3, 2, d - 6), Rect2i(w - 3, 3, 2, d - 6)]:
		HouseGenerator._carve(L, 0, _side_of(r, w, flip), hall)
	# The gym at the head of the bigger block, all its width.
	var left := Rect2i(1, 4, spine_x - 2, d - 8)
	var right := Rect2i(spine_x + 3, 4, w - spine_x - 7, d - 8)
	var gym_d := mini(rng.randi_range(7, 8), right.size.y)
	if right.size.y - gym_d < 4:
		gym_d = right.size.y
	var gym := Rect2i(right.position, Vector2i(right.size.x, gym_d))
	var leaves: Array[Rect2i] = [gym]
	_split(left, rng, leaves)
	if gym_d < right.size.y:
		_split(Rect2i(right.position.x, right.position.y + gym_d + 1, right.size.x, right.size.y - gym_d - 1), rng, leaves)
	for i in leaves.size():
		var r := _side_of(leaves[i], w, flip)
		HouseGenerator._carve(L, 0, r, HouseGenerator._add_room(L, 0, r, "gym" if i == 0 else ""))
	if not HouseGenerator._place_doors(L, 0, rng, 1):
		return null
	var exit_x := rng.randi_range(w / 3, (w * 2) / 3)
	L.set_char(Vector3i(exit_x, 0, d - 1), "X")
	var spawn := Vector3i(exit_x, 0, d - 2)
	_assign_types(L, rng)
	for i in L.rooms.size():
		_furnish(L, i, rng)
	_hall_lockers(L, rng, spawn)
	HouseGenerator._hideouts_in_dead_ends(L, rng, true)  # (the only thing that saves you from him: Castigado)
	HouseGenerator._board_doors(L, rng, 1 + (1 if tapes >= 9 else 0), "U")
	_add_windows(L, exit_x)
	_add_lamps(L, rng, _side_of(Rect2i(spine_x, 3, 2, 1), w, flip).position.x, 1 if flip else w - 3)
	L.set_char(spawn, "P")
	if not HouseGenerator._place_spots(L, rng, spawn, tapes):
		return null
	if not _punished_corner(L, rng, spawn):
		return null
	return L


## Binary space partition with bigger rooms than the house's: classrooms of
## 5 to 9 cells a side, and here and there a small one (min 4).
static func _split(r: Rect2i, rng: RandomNumberGenerator, out: Array[Rect2i]) -> void:
	var can_v := r.size.x >= 9
	var can_h := r.size.y >= 9
	var area := r.get_area()
	if (not can_v and not can_h) or (area <= 64 and maxi(r.size.x, r.size.y) <= 10 and rng.randf() < 0.75):
		out.append(r)
		return
	if can_v and (not can_h or r.size.x > r.size.y or (r.size.x == r.size.y and rng.randf() < 0.5)):
		var s := rng.randi_range(r.position.x + 4, r.end.x - 5)
		_split(Rect2i(r.position.x, r.position.y, s - r.position.x, r.size.y), rng, out)
		_split(Rect2i(s + 1, r.position.y, r.end.x - s - 1, r.size.y), rng, out)
	else:
		var s := rng.randi_range(r.position.y + 4, r.end.y - 5)
		_split(Rect2i(r.position.x, r.position.y, r.size.x, s - r.position.y), rng, out)
		_split(Rect2i(r.position.x, s + 1, r.size.x, r.end.y - s - 1), rng, out)


static func _side_of(r: Rect2i, w: int, flip: bool) -> Rect2i:
	return Rect2i(w - r.end.x, r.position.y, r.size.x, r.size.y) if flip else r


static func _assign_types(L: HouseLayout, rng: RandomNumberGenerator) -> void:
	var ids: Array[int] = []
	for i in L.rooms.size():
		if L.rooms[i].type == "":
			ids.append(i)
	ids.sort_custom(func(a: int, b: int) -> bool: return HouseGenerator._area(L.rooms[a]) > HouseGenerator._area(L.rooms[b]))
	var pool := POOL.duplicate()
	HouseGenerator._shuffle(pool, rng)
	for k in ids.size():
		if k == ids.size() - 1:
			L.rooms[ids[k]].type = "restroom"
		else:
			L.rooms[ids[k]].type = FIXED[k] if k < FIXED.size() else pool[(k - FIXED.size()) % pool.size()]
	for i in ids:
		if L.rooms[i].type == "restroom":
			var rect: Rect2i = L.rooms[i].rect
			for z in range(rect.position.y, rect.end.y):
				for x in range(rect.position.x, rect.end.x):
					if L.char_at(Vector3i(x, 0, z)) == ".":
						L.set_char(Vector3i(x, 0, z), ",")


static func _furnish(L: HouseLayout, room: int, rng: RandomNumberGenerator) -> void:
	var r: Dictionary = L.rooms[room]
	var rect: Rect2i = r.rect
	match r.type:
		"classroom":
			_furnish_classroom(L, room, rng)
		"gym":
			# What was left out against the walls; the middle stays bare.
			var placed := 0
			var want := rng.randi_range(4, 6)
			for k in 30:
				if placed >= want:
					break
				var side := HouseGenerator._side(r, rng.randi_range(0, 3))
				var c := side[rng.randi_range(1, side.size() - 2)]
				if not HouseGenerator._next_to(L, c, "y") and HouseGenerator._try_place(L, room, [c], "y"):
					placed += 1
			for c in HouseGenerator._corners(r, rng):
				if HouseGenerator._try_place(L, room, [c], "w"):
					break
		"canteen":
			HouseGenerator._corner_row(L, room, "k", 4, 2, "m", rng)
			# Long tables in rows, an aisle round each.
			var long_x := rect.size.x >= rect.size.y
			var length := rect.size.x if long_x else rect.size.y
			var across := rect.size.y if long_x else rect.size.x
			var a := 1
			while a <= across - 2:
				var b := 1
				while b <= length - 3:
					var cells: Array[Vector3i] = []
					for i in 2:
						cells.append(Vector3i(rect.position.x + b + i, 0, rect.position.y + a) if long_x else Vector3i(rect.position.x + a, 0, rect.position.y + b + i))
					HouseGenerator._try_place(L, room, cells, "t")
					b += 3
				a += 2 if across < 6 else 3
		"library":
			StationGenerator._furnish_archive(L, room, rng)
			for c in HouseGenerator._corners(r, rng):
				if HouseGenerator._try_place(L, room, [c], "w"):
					break
		"staff":
			var c := Vector3i(rect.position.x + rect.size.x / 2 - 1, 0, rect.position.y + rect.size.y / 2)
			if mini(rect.size.x, rect.size.y) >= 4:
				HouseGenerator._try_place(L, room, [c, c + Vector3i(1, 0, 0)], "t")
			for side in HouseGenerator._sides_shuffled(rng):
				if HouseGenerator._wall_run(L, room, side, "h", 2, 3, rng):
					break
			for k in HouseGenerator._corners(r, rng):
				if HouseGenerator._try_place(L, room, [k], "w"):
					break
		"office":
			for side in HouseGenerator._sides_shuffled(rng):
				var cells := HouseGenerator._side(r, side)
				if cells.size() >= 4 and HouseGenerator._try_place(L, room, [cells[1], cells[2]], "t"):
					break
			for side in HouseGenerator._sides_shuffled(rng):
				if HouseGenerator._wall_run(L, room, side, "h", 2, 3, rng):
					break
		"restroom":
			for side in HouseGenerator._sides_shuffled(rng):
				if HouseGenerator._wall_run(L, room, side, "k", 1, 3, rng):
					break
			HouseGenerator._add_toilet(L, room)
		"storage":
			HouseGenerator._boxes(L, room, rng, rng.randi_range(2, 4))
			for side in HouseGenerator._sides_shuffled(rng):
				if HouseGenerator._wall_run(L, room, side, "h", 2, 3, rng):
					break


## The blackboard on a wall with no door in it (`front`: the way to it), the
## teacher's table by it, the pupils' desks in rows facing it, a cupboard.
static func _furnish_classroom(L: HouseLayout, room: int, rng: RandomNumberGenerator) -> void:
	var r: Dictionary = L.rooms[room]
	var rect: Rect2i = r.rect
	var best := -1
	var best_score := -INF
	for side in HouseGenerator._sides_shuffled(rng):
		var cells := HouseGenerator._side(r, side)
		var plain := 0
		for c in cells:
			var beyond := L.char_at(c - HouseGenerator._inward(side))
			plain += 1 if beyond == "#" else -4
		# The board at the end of the long way, if it can be.
		var deep := rect.size.y if side < 2 else rect.size.x
		var score := plain * 0.5 + deep
		if score > best_score:
			best_score = score
			best = side
	var inward := HouseGenerator._inward(best)
	r["front"] = Vector2i(-inward.x, -inward.z)
	var front := HouseGenerator._side(r, best)
	var n := front.size()
	# (A cell off the wall: the teacher walks behind it.)
	var at := clampi(rng.randi_range(1, 2), 0, maxi(0, n - 3))
	if n >= 4:
		HouseGenerator._try_place(L, room, [front[at] + inward, front[at + 1] + inward], "t")
	var deep := rect.size.y if best < 2 else rect.size.x
	var row := 3
	while row <= deep - 1:
		var i := 0 if n % 2 == 1 else (1 if rng.randf() < 0.5 else 0)
		while i < n:
			if rng.randf() < 0.9:
				HouseGenerator._try_place(L, room, [front[i] + inward * row], "d")
			i += 2
		row += 2 if deep < 9 else 2
	for c in HouseGenerator._corners(r, rng):
		if HouseGenerator._try_place(L, room, [c], "w"):
			break


## Along the back corridor and in the rooms on the outer walls, evenly, as
## a school has them: the moon comes in through them.
static func _add_windows(L: HouseLayout, exit_x: int) -> void:
	for x in range(2, L.width - 2):
		_window(L, Vector3i(x, 0, 0), Vector3i(0, 0, 1), x, WINDOWS_HALL)
		if absi(x - exit_x) > 2:
			_window(L, Vector3i(x, 0, L.depth - 1), Vector3i(0, 0, -1), x, WINDOWS_HALL * 2)
	for z in range(4, L.depth - 4):
		_window(L, Vector3i(0, 0, z), Vector3i(1, 0, 0), z, WINDOWS_ROOM)
		_window(L, Vector3i(L.width - 1, 0, z), Vector3i(-1, 0, 0), z, WINDOWS_ROOM)


static func _window(L: HouseLayout, c: Vector3i, inward: Vector3i, k: int, every: int) -> void:
	if posmod(k, every) != 1 or L.char_at(c) != "#" or not HouseGenerator._floor_char(L.char_at(c + inward)):
		return
	var room := L.room_at(c + inward)
	var r: Dictionary = L.rooms[room]
	if r.type == "restroom" or r.get("front", Vector2i.ZERO) == Vector2i(-inward.x, -inward.z):
		return  # (not behind the blackboard)
	L.set_char(c, "W")


## Tubes along the corridors, one or two in the middle of each room; many
## of them dead.
static func _add_lamps(L: HouseLayout, rng: RandomNumberGenerator, spine_x: int, side_x: int) -> void:
	var spots: Array[Vector3i] = []
	for x in range(3, L.width - 2, 6):
		spots.append(Vector3i(x, 0, L.depth - 2))
		spots.append(Vector3i(x + 1, 0, 2))
	for z in range(7, L.depth - 5, 6):
		spots.append(Vector3i(spine_x + (z / 6) % 2, 0, z))
		spots.append(Vector3i(side_x + (z / 6) % 2, 0, z + 1))
	for i in L.rooms.size():
		var r: Dictionary = L.rooms[i]
		if r.type == "hall":
			continue
		var rect: Rect2i = r.rect
		var wants := PackedVector2Array([Vector2(0.5, 0.5)])
		if rect.get_area() > 60:
			wants = [Vector2(0.27, 0.5), Vector2(0.73, 0.5)]
			if rect.size.x < rect.size.y:
				wants = [Vector2(0.5, 0.27), Vector2(0.5, 0.73)]
		for want in wants:
			var mid := Vector2(rect.position) + Vector2(rect.size) * want - Vector2(0.5, 0.5)
			var best := Vector3i(-1, -1, -1)
			for z in range(rect.position.y, rect.end.y):
				for x in range(rect.position.x, rect.end.x):
					var c := Vector3i(x, 0, z)
					if L.char_at(c) in [".", ","] and (best.x < 0 or Vector2(x, z).distance_to(mid) < Vector2(best.x, best.z).distance_to(mid)):
						best = c
			if best.x >= 0:
				spots.append(best)
	for c in spots:
		if HouseGenerator._floor_char(L.char_at(c)):
			var hall: bool = L.rooms[L.room_at(c)].type == "hall"
			L.set_char(c, "l" if rng.randf() < (0.3 if hall else 0.35) else "L")


## Lockers along the corridors, one every so often, never two in sight of each
## other for long: from anywhere there is one round some corner.
static func _hall_lockers(L: HouseLayout, rng: RandomNumberGenerator, spawn: Vector3i) -> void:
	var cells: Array[Vector3i] = []
	for z in L.depth:
		for x in L.width:
			var c := Vector3i(x, 0, z)
			if L.room_type_at(c) == "hall" and HouseGenerator._next_to(L, c, "#") and _steps(c, spawn) > 2:
				cells.append(c)
	HouseGenerator._shuffle(cells, rng)
	var put: Array[Vector3i] = []
	for c in cells:
		if put.all(func(o: Vector3i) -> bool: return _steps(c, o) >= LOCKER_EVERY) and HouseGenerator._try_place(L, L.room_at(c), [c], "w"):
			# (Not leaving a pocket between it and the wall.)
			if HouseLayout.DIRS.any(func(d: Vector2i) -> bool: return L.is_walkable(c + Vector3i(d.x, 0, d.y)) and L.neighbours(c + Vector3i(d.x, 0, d.y)).size() <= 1):
				L.set_char(c, ".")
			else:
				put.append(c)


static func _steps(a: Vector3i, b: Vector3i) -> int:
	return absi(a.x - b.x) + absi(a.z - b.z)


## The entity's spot: a corner (or a stretch of bare wall) of the classroom
## furthest from the door, where it stands facing the wall.
static func _punished_corner(L: HouseLayout, rng: RandomNumberGenerator, spawn: Vector3i) -> bool:
	var dist := L.distances(spawn, "U")
	var best := Vector3i(-1, -1, -1)
	var best_score := -INF
	for i in L.rooms.size():
		if L.rooms[i].type != "classroom":
			continue
		var fronts := HouseGenerator._door_fronts(L, i)
		var corners := HouseGenerator._corners(L.rooms[i], rng)
		var cells := corners.duplicate()
		for side in 4:
			cells.append_array(HouseGenerator._side(L.rooms[i], side))
		for c: Vector3i in cells:
			if not L.char_at(c) in [".", ","] or fronts.has(c) or not dist.has(c):
				continue
			var score := float(dist[c]) + (30.0 if corners.has(c) else 0.0)
			if score > best_score:
				best_score = score
				best = c
	if best.x < 0:
		return false
	for c in L.find_all("E"):
		L.set_char(c, ".")
	L.set_char(best, "E")
	return true
