class_name EntityNeck
extends Node3D
## La Visita's neck when it hunts with it (Entity Mode.NECK): standing
## still, it lets its neck out and the head goes looking for you on its own,
## along the ceiling, through doorways (under the lintel, or over a shut door
## through its broken transom), up to two rooms away, then down to where
## your face would be. Black and wet and knotted with vertebrae, quills
## bristling off it. Silent (user 2026-12-11): it searches and stalks without
## a sound.
## Only the camcorder sees it (visual layer 2, like the rest of it).
## Presentation only, on every machine, from what Entity replicates
## (`neck_path`, `neck_reach`, `neck_look`). The geometry helpers are static:
## the host follows the same curve to know where the head is.

## Heights (from the floor of the cell): along the ceiling in rooms, ducking
## under a lintel, over a shut door through its broken window, and the head
## hanging down at the end, at the height of a face.
const ROOM_Y := 2.3
const LINTEL_GAP := 0.26
const DOOR_REACH := 0.72  # cells from the middle of a doorway to where it is down at its height
const TRANSOM_Y := 2.25
const TIP_Y := 1.6
## Clearance kept from walls when the route is straightened (string pulling).
const CLEARANCE := 0.22
## Thick at the body, thinner towards the head; this many sides.
const RADIUS_BASE := 0.065
const RADIUS_TIP := 0.04
const SIDES := 6
const RING_EVERY := 0.08
const SUBDIV := 6
## Room for the head (its mask is 0.31 wide and 0.57 tall, hanging a little
## under the point it is held at): the way is moved off whatever it would
## go through (walls, frames, furniture, lamps), a point every SETTLE_EVERY.
const HEAD_RADIUS := 0.17
const HEAD_TALL := 0.56
const HEAD_DOWN := 0.05
const SETTLE_EVERY := 0.3
const LAMP_ROOM := 0.42
## It sways slowly, like something hanging in water; never jerks.
const SWAY := 0.035
const SWAY_SPEED := 0.9

var _mesh := ImmediateMesh.new()
var _tube: MeshInstance3D
var _mat: StandardMaterial3D
var _t := 0.0
## Scratch (nothing allocated each frame once warm).
var _pts := PackedVector3Array()
var _dist := PackedFloat32Array()
var _ring := PackedVector3Array()
var _norm := PackedVector3Array()
var _prev_ring := PackedVector3Array()
var _prev_norm := PackedVector3Array()


func _ready() -> void:
	# It is drawn in the world's own coordinates: from the origin, not from
	# where the body was the first time (the neck was drawn that far off,
	# through the walls: user 2026-12-25).
	top_level = true
	global_transform = Transform3D.IDENTITY
	_tube = MeshInstance3D.new()
	_tube.mesh = _mesh
	_tube.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_tube)
	_ring.resize(SIDES)
	_norm.resize(SIDES)
	_prev_ring.resize(SIDES)
	_prev_norm.resize(SIDES)


func set_material(skin: StandardMaterial3D) -> void:
	_mat = skin.duplicate() as StandardMaterial3D
	_mat.cull_mode = BaseMaterial3D.CULL_DISABLED  # (the quills are single faces)
	# Wet: black like the rest of it, but a torch catches it all along.
	_mat.roughness = 0.38
	_mat.metallic_specular = 0.7
	_mat.albedo_color = Color(0.62, 0.56, 0.56)
	_tube.material_override = _mat


func set_layers(layers: int) -> void:
	_tube.layers = layers


func hide_neck() -> void:
	_tube.visible = false


# --- the route (shared by the host and the presentation) ----------------------------

## The points its neck goes through: from `base` (where it leaves the body)
## up to the ceiling, along `cells` (its route, cell by cell) straightened
## wherever the ceiling is clear (it goes across a room in one line, not
## cell by cell), straight through each doorway, and down to the head over
## the last cell.
static func route(level: Level, base: Vector3, cells: Array[Vector3i]) -> PackedVector3Array:
	var out := PackedVector3Array()
	out.append(base)
	if cells.is_empty():
		return out
	# Every cell's point, and which must be kept: doorways and the cells
	# either side of them (it goes through a doorway square, not across its
	# corner), and the last cell.
	var pts: Array[Vector3] = []
	var keep: Array[bool] = []
	for i in cells.size():
		var c := cells[i]
		var y := ROOM_Y
		var door := level.char_at(c) == "D"
		if door:
			var d := level.door_at(c)
			y = level.door_lintel(c) - LINTEL_GAP
			if d and not d.is_open and d.transom:
				y = TRANSOM_Y  # through the broken window over it
		var at := level.center(c) + Vector3.UP * y
		var beside := (i > 0 and level.char_at(cells[i - 1]) == "D") or (i < cells.size() - 1 and level.char_at(cells[i + 1]) == "D")
		# Already down as it comes to the lintel, and still so just past it
		# (or the top of the head goes through it).
		if door and i > 0:
			pts.append(at + (level.center(cells[i - 1]) - level.center(c)) * DOOR_REACH)
			keep.append(true)
		pts.append(at)
		keep.append(door or beside or i == cells.size() - 1)
		if door and i < cells.size() - 1:
			pts.append(at + (level.center(cells[i + 1]) - level.center(c)) * DOOR_REACH)
			keep.append(true)
	# Up from the body to the ceiling, a little ahead of it.
	var ahead := Vector3(pts[0].x - base.x, 0.0, pts[0].z - base.z)
	ahead = ahead.normalized() if ahead.length() > 0.01 else Vector3.FORWARD
	var rise := Vector3(base.x, lerpf(base.y, level.center(cells[0]).y + ROOM_Y, 0.75), base.z) + ahead * 0.25
	out.append(rise)
	# String pulling: from each point, on to the furthest point it can reach
	# in a clear line under the ceiling (never past a point it must keep).
	var space := level.get_world_3d().direct_space_state
	var from := rise
	var i := 0
	while i < pts.size():
		var j := i
		while not keep[j] and j + 1 < pts.size() and _clear(space, from, pts[j + 1]):
			j += 1
		out.append(pts[j])
		from = pts[j]
		i = j + 1
	# The head hangs down at the end: over the last cell first (a little
	# back the way it came), then straight down.
	var last := out.size() - 1
	var tip := out[last]
	var before := out[last - 1]
	var back := Vector3(before.x - tip.x, 0.0, before.z - tip.z)
	back = back.normalized() * minf(0.3, back.length() * 0.5) if back.length() > 0.01 else Vector3.ZERO
	out[last] = tip + back
	out.append(Vector3(tip.x, level.center(cells[cells.size() - 1]).y + TIP_Y, tip.z))
	return out


## A clear line under the ceiling from `a` to `b`, with room either side.
static func _clear(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3) -> bool:
	if absf(a.y - b.y) > 0.05:
		return false  # (a doorway's dip is never cut across)
	var dir := b - a
	var side := Vector3(dir.z, 0.0, -dir.x).normalized() * CLEARANCE
	for off: Vector3 in [Vector3.ZERO, side, -side]:
		var q := PhysicsRayQueryParameters3D.create(a + off, b + off, Tuning.LAYER_WORLD)
		if not space.intersect_ray(q).is_empty():
			return false
	return true


## The way `points` go, close enough together to bend round things, with
## the head clear of them all along. The first `held` points stay.
static func settle(level: Level, points: PackedVector3Array, held := 2) -> PackedVector3Array:
	var smooth := curve(points)
	var total := length_of(smooth)
	var start := length_of(smooth.slice(0, (held - 1) * SUBDIV + 1))
	var out := points.slice(0, held)
	var steps := maxi(1, ceili((total - start) / SETTLE_EVERY))
	for i in range(1, steps + 1):
		out.append(point_at(smooth, lerpf(start, total, float(i) / steps)))
	var q := head_query()
	var space := level.get_world_3d().direct_space_state
	for turn in 3:
		for i in range(held, out.size()):
			var free := _push_off(level, space, q, out[i])
			if _open(space, out[i - 1], free):
				out[i] = free
		if turn < 2:
			for i in range(held, out.size() - 1):  # (no kinks where it was moved)
				var eased := out[i].lerp((out[i - 1] + out[i + 1]) * 0.5, 0.35)
				if _open(space, out[i - 1], eased) and _open(space, eased, out[i + 1]):
					out[i] = eased
	return out


static func head_query() -> PhysicsShapeQueryParameters3D:
	var shape := CapsuleShape3D.new()
	shape.radius = HEAD_RADIUS
	shape.height = HEAD_TALL
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = shape
	q.collision_mask = Tuning.LAYER_WORLD
	return q


## Is there room for its head at `at`?
static func fits(space: PhysicsDirectSpaceState3D, q: PhysicsShapeQueryParameters3D, at: Vector3) -> bool:
	q.transform = Transform3D(Basis(), at + Vector3.DOWN * HEAD_DOWN)
	return space.intersect_shape(q, 1).is_empty()


static func _open(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3) -> bool:
	return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, Tuning.LAYER_WORLD)).is_empty()


## The nearest place to `at` (a few small pushes) where the head touches nothing.
static func _push_off(level: Level, space: PhysicsDirectSpaceState3D, q: PhysicsShapeQueryParameters3D, at: Vector3) -> Vector3:
	var p := at
	for lamp in level.lamps:
		if lamp.pendant:
			var off := p - lamp.pendant.global_position
			var flat := Vector2(off.x, off.z)
			if off.y < 0.1 and off.y > -1.2 and flat.length() < LAMP_ROOM:
				flat = flat.normalized() * LAMP_ROOM if flat.length() > 0.02 else Vector2(LAMP_ROOM, 0.0)
				p = Vector3(lamp.pendant.global_position.x + flat.x, p.y, lamp.pendant.global_position.z + flat.y)
	for i in 8:
		q.transform = Transform3D(Basis(), p + Vector3.DOWN * HEAD_DOWN)
		var hit := space.get_rest_info(q)
		if hit.is_empty():
			break
		var n: Vector3 = hit.normal
		var middle := p + Vector3.DOWN * HEAD_DOWN
		if n.dot(middle - (hit.point as Vector3)) < 0.0:
			n = -n
		p += n * 0.05
	return p


## The smooth curve through `points` (centripetal Catmull-Rom, SUBDIV per
## span: no loops or overshoot at tight corners).
static func curve(points: PackedVector3Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	var n := points.size()
	if n < 2:
		return points.duplicate()
	for i in n - 1:
		var p1 := points[i]
		var p2 := points[i + 1]
		var p0 := points[i - 1] if i > 0 else p1 - (p2 - p1)
		var p3 := points[i + 2] if i + 2 < n else p2 + (p2 - p1)
		var t0 := 0.0
		var t1 := t0 + sqrt(maxf(0.0001, p0.distance_to(p1)))
		var t2 := t1 + sqrt(maxf(0.0001, p1.distance_to(p2)))
		var t3 := t2 + sqrt(maxf(0.0001, p2.distance_to(p3)))
		for k in SUBDIV:
			var t := lerpf(t1, t2, float(k) / SUBDIV)
			var a1 := p0 * (t1 - t) / (t1 - t0) + p1 * (t - t0) / (t1 - t0)
			var a2 := p1 * (t2 - t) / (t2 - t1) + p2 * (t - t1) / (t2 - t1)
			var a3 := p2 * (t3 - t) / (t3 - t2) + p3 * (t - t2) / (t3 - t2)
			var b1 := a1 * (t2 - t) / (t2 - t0) + a2 * (t - t0) / (t2 - t0)
			var b2 := a2 * (t3 - t) / (t3 - t1) + a3 * (t - t1) / (t3 - t1)
			out.append(b1 * (t2 - t) / (t2 - t1) + b2 * (t - t1) / (t2 - t1))
	out.append(points[n - 1])
	return out


static func length_of(c: PackedVector3Array) -> float:
	var l := 0.0
	for i in range(1, c.size()):
		l += c[i].distance_to(c[i - 1])
	return l


## The point `dist` metres along the curve (clamped to its ends).
static func point_at(c: PackedVector3Array, dist: float) -> Vector3:
	if c.is_empty():
		return Vector3.ZERO
	var left := maxf(0.0, dist)
	for i in range(1, c.size()):
		var seg := c[i].distance_to(c[i - 1])
		if left <= seg and seg > 0.0:
			return c[i - 1].lerp(c[i], left / seg)
		left -= seg
	return c[c.size() - 1]


## Which way the curve goes `dist` metres along.
static func dir_at(c: PackedVector3Array, dist: float) -> Vector3:
	var a := point_at(c, dist - 0.2)
	var b := point_at(c, dist)
	return (b - a).normalized() if a.distance_to(b) > 0.001 else Vector3.FORWARD


# --- drawing ---------------------------------------------------------------------

## Each frame while the neck is out: from `base` (where the body's neck is
## now) along `c` up to `to` metres. `tint` as the body's (the burn shows as
## red in the black).
func drive(delta: float, c: PackedVector3Array, to: float, base: Vector3, tint: Color, shown: bool) -> void:
	_t += delta
	_pts.clear()
	_dist.clear()
	_pts.append(base)
	_dist.append(0.0)
	var lead := base.distance_to(c[0]) if not c.is_empty() else 0.0
	var s := 0.0
	while s < to:
		_pts.append(point_at(c, s))
		_dist.append(lead + s)
		s += RING_EVERY
	_pts.append(point_at(c, to))
	_dist.append(lead + to)
	var n := _pts.size()
	var total := _dist[n - 1]
	if n < 3 or total < 0.05:
		hide_neck()
		return
	_tube.visible = true
	_mat.emission = Color(maxf(0.0, tint.r - maxf(tint.g, tint.b) * 1.2), 0.0, 0.0) * 0.5
	# A slow sway along it, held still at both ends (stuck to the body,
	# holding the head), like something hanging in water.
	for i in range(1, n - 1):
		var d := _dist[i]
		var env := clampf(d / 1.0, 0.0, 1.0) * clampf((total - d) / 1.0, 0.0, 1.0)
		var dir := (_pts[i + 1] - _pts[i - 1]).normalized()
		var side := dir.cross(Vector3.UP)
		side = side.normalized() if side.length() > 0.01 else Vector3.RIGHT
		_pts[i] += side * sin(d * 1.3 - _t * SWAY_SPEED) * SWAY * env + Vector3.UP * sin(d * 0.9 - _t * SWAY_SPEED * 0.7) * SWAY * 0.6 * env
	_mesh.clear_surfaces()
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	var ref := Vector3.UP
	for i in n:
		var d := _dist[i]
		var dir := (_pts[mini(n - 1, i + 1)] - _pts[maxi(0, i - 1)]).normalized()
		# A frame carried along the curve (no twisting).
		var u := ref.cross(dir)
		if u.length() < 0.05:
			u = Vector3.RIGHT.cross(dir)
		u = u.normalized()
		var v := dir.cross(u).normalized()
		ref = v
		var r := lerpf(RADIUS_BASE, RADIUS_TIP, clampf(d / maxf(total, 0.1), 0.0, 1.0))
		r *= 1.0 + 0.4 * pow(absf(sin(d * PI / 0.12)), 10.0)  # knotted with vertebrae
		for k in SIDES:
			var a := TAU * k / SIDES
			var nrm := u * cos(a) + v * sin(a)
			_ring[k] = _pts[i] + nrm * r
			_norm[k] = nrm
		if i > 0:
			for k in SIDES:
				var k2 := (k + 1) % SIDES
				_tri(_prev_ring[k], _prev_norm[k], _ring[k], _norm[k], _ring[k2], _norm[k2])
				_tri(_prev_ring[k], _prev_norm[k], _ring[k2], _norm[k2], _prev_ring[k2], _prev_norm[k2])
		for k in SIDES:
			_prev_ring[k] = _ring[k]
			_prev_norm[k] = _norm[k]
		# Quills bristling off it, always the same ones (fixed by how far
		# along they are), swept back towards the body.
		var slot := int(d / 0.3)
		if i > 0 and int(_dist[i - 1] / 0.3) != slot and d > 0.4 and d < total - 0.3:
			var a := _hash(slot) * TAU
			var out := u * cos(a) + v * sin(a)
			var root := _pts[i] + out * r * 0.8
			var tip := root + (out * 0.9 - dir * 0.6).normalized() * lerpf(0.07, 0.16, _hash(slot + 77))
			var wide := dir * 0.02
			_tri(root - wide, out, root + wide, out, tip, out)
	_mesh.surface_end()
	_tube.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shown else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


static func _hash(i: int) -> float:
	return fposmod(sin(float(i) * 12.9898 + 4.1) * 43758.5453, 1.0)


func _tri(a: Vector3, na: Vector3, b: Vector3, nb: Vector3, c: Vector3, nc: Vector3) -> void:
	_mesh.surface_set_normal(na)
	_mesh.surface_add_vertex(a)
	_mesh.surface_set_normal(nb)
	_mesh.surface_add_vertex(b)
	_mesh.surface_set_normal(nc)
	_mesh.surface_add_vertex(c)


## How far along the curve the point nearest to `p` is (flat distance).
static func nearest_along(c: PackedVector3Array, p: Vector3) -> float:
	var best := INF
	var at := 0.0
	var run := 0.0
	for i in range(1, c.size()):
		var a := c[i - 1]
		var b := c[i]
		var ab := Vector3(b.x - a.x, 0.0, b.z - a.z)
		var seg := a.distance_to(b)
		var t := 0.0
		if ab.length_squared() > 0.0001:
			t = clampf(Vector3(p.x - a.x, 0.0, p.z - a.z).dot(ab) / ab.length_squared(), 0.0, 1.0)
		var q := a.lerp(b, t)
		var d := Vector2(q.x - p.x, q.z - p.z).length()
		if d < best:
			best = d
			at = run + seg * t
		run += seg
	return at
