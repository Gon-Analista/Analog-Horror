class_name EntityNeck
extends Node3D
## La Visita's neck when it hunts with it (Entity Mode.NECK): standing
## still, it lets its neck out and the head goes looking for you on its own,
## along the ceiling, through doorways (under the lintel, or over a shut door
## through its broken transom), up to two rooms away, then down to where
## your face would be. Black and wet and knotted with vertebrae, things
## swallowed down it, quills bristling off it.
## Only the camcorder sees it (visual layer 2, like the rest of it); with the
## naked eye you only hear it: the creak and crack of it coming along the
## ceiling (`creak`, at the head).
## Presentation only, on every machine, from what Entity replicates
## (`neck_path`, `neck_reach`, `neck_look`). The geometry helpers are static:
## the host follows the same curve to know where the head is.

## Heights (from the floor of the cell): along the ceiling in rooms, ducking
## under a lintel, over a shut door through its broken window, and the head
## hanging down at the end, at the height of a face.
const ROOM_Y := 2.32
const LINTEL_GAP := 0.2
const TRANSOM_Y := 2.25
const TIP_Y := 1.6
## Thick at the body, thinner towards the head; this many sides.
const RADIUS_BASE := 0.07
const RADIUS_TIP := 0.042
const SIDES := 6
const RING_EVERY := 0.09
const SUBDIV := 4
## Stop-motion like the rest of it: the curl of the neck jumps on a few
## times a second, never smoothly.
const STEP_FPS := 9.0
const WOBBLE := 0.09
## Something swallowed travelling down it while it reaches.
const GULP_SPEED := 2.4

var _mesh := ImmediateMesh.new()
var _tube: MeshInstance3D
var _mat: StandardMaterial3D
var _rng := RandomNumberGenerator.new()
var _t := 0.0
var _step_in := 0.0
var _phase := Vector3.ZERO
var _phase_to := Vector3.ZERO
var _gulp := -1.0
## The creak of it coming along the ceiling, from the head (heard with the
## naked eye too: the one thing you get without a camera).
var creak := AudioStreamPlayer3D.new()
## Scratch arrays (nothing allocated each frame once warm).
var _pts := PackedVector3Array()
var _dist := PackedFloat32Array()


func _ready() -> void:
	top_level = true
	_rng.seed = 919
	_tube = MeshInstance3D.new()
	_tube.mesh = _mesh
	_tube.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_tube)
	creak.stream = Sfx.get_stream("neck_creak", true)
	creak.bus = "Effects"
	creak.unit_size = 2.4
	creak.max_distance = 18.0
	creak.max_db = 8.0
	creak.volume_db = 4.0
	add_child(creak)


func set_material(skin: StandardMaterial3D) -> void:
	_mat = skin.duplicate() as StandardMaterial3D
	_mat.cull_mode = BaseMaterial3D.CULL_DISABLED  # (the quills are single faces)
	_mat.uv1_triplanar = true
	# Wet: black like the rest of it, but a torch catches it all along.
	_mat.roughness = 0.38
	_mat.metallic_specular = 0.7
	_mat.albedo_color = Color(0.62, 0.56, 0.56)
	_tube.material_override = _mat


func set_layers(layers: int) -> void:
	_tube.layers = layers


func set_shadows(on: bool) -> void:
	_tube.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if on else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func hide_neck() -> void:
	_tube.visible = false
	if creak.playing:
		creak.stop()
	_gulp = -1.0


# --- the route (shared by the host and the presentation) ----------------------------

## The points its neck goes through: from `base` (where it leaves the body)
## up to the ceiling, along `cells` (its route, cell by cell) and down to the
## head at the last one.
static func route(level: Level, base: Vector3, cells: Array[Vector3i]) -> PackedVector3Array:
	var out := PackedVector3Array()
	out.append(base)
	for i in cells.size():
		var c := cells[i]
		var at := level.center(c)
		var y := ROOM_Y
		if level.char_at(c) == "D":
			var door := level.door_at(c)
			var lintel := level.door_lintel(c)
			y = lintel - LINTEL_GAP
			if door and not door.is_open and door.transom:
				y = TRANSOM_Y  # through the broken window over it
		if i == cells.size() - 1:
			y = TIP_Y
		elif i == cells.size() - 2:
			y = lerpf(y, TIP_Y, 0.35)
		out.append(at + Vector3.UP * y)
	return out


## The smooth curve through `points` (Catmull-Rom, SUBDIV per span).
static func curve(points: PackedVector3Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	var n := points.size()
	if n < 2:
		return points.duplicate()
	for i in n - 1:
		var p0 := points[maxi(0, i - 1)]
		var p1 := points[i]
		var p2 := points[i + 1]
		var p3 := points[mini(n - 1, i + 2)]
		for k in SUBDIV:
			var t := float(k) / SUBDIV
			var t2 := t * t
			var t3 := t2 * t
			out.append(0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3))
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
	var a := point_at(c, dist - 0.15)
	var b := point_at(c, dist + 0.15)
	return (b - a).normalized() if a.distance_to(b) > 0.001 else Vector3.FORWARD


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


# --- drawing ---------------------------------------------------------------------

## Each frame while the neck is out: from `base` (where the body's neck is
## now) along `c` from `from` to `to` metres. `moving`: it is reaching or
## pulling back (the creak, the gulps). `tint` as the body's (the burn, the
## rage show as red in the black).
func drive(delta: float, c: PackedVector3Array, from: float, to: float, base: Vector3, moving: bool, tint: Color, shown: bool) -> void:
	_t += delta
	_step_in -= delta
	if _step_in <= 0.0:
		_step_in = 1.0 / STEP_FPS * _rng.randf_range(0.7, 1.6)
		_phase_to = Vector3(_rng.randf_range(0, TAU), _rng.randf_range(0, TAU), _rng.randf_range(0.8, 1.3))
	_phase = _phase.lerp(_phase_to, minf(1.0, delta * 20.0))
	to = maxf(to, from)
	# The points: the body's own neck, then the curve.
	_pts.clear()
	_dist.clear()
	_pts.append(base)
	_dist.append(0.0)
	var start := point_at(c, from)
	var lead := base.distance_to(start)
	var s := from
	while s < to:
		_pts.append(point_at(c, s))
		_dist.append(lead + s - from)
		s += RING_EVERY
	_pts.append(point_at(c, to))
	_dist.append(lead + to - from)
	var total := _dist[_dist.size() - 1]
	if _pts.size() < 2 or total < 0.05:
		hide_neck()
		return
	_tube.visible = true
	_mat.emission = Color(maxf(0.0, tint.r - maxf(tint.g, tint.b) * 1.2), 0.0, 0.0) * 0.5
	# Something swallowed going down it, now and then, while it moves.
	if moving and _gulp < 0.0 and _rng.randf() < delta * 0.7:
		_gulp = 0.0
	if _gulp >= 0.0:
		_gulp += delta * GULP_SPEED
		if _gulp > total:
			_gulp = -1.0
	# It writhes: each point pushed sideways and up and down, never at the
	# ends (stuck to the body, holding the head).
	var n := _pts.size()
	for i in n:
		var d := _dist[i]
		var env := clampf(d / 0.8, 0.0, 1.0) * clampf((total - d) / 0.6, 0.0, 1.0)
		var dir := (_pts[mini(n - 1, i + 1)] - _pts[maxi(0, i - 1)]).normalized()
		var side := dir.cross(Vector3.UP)
		side = side.normalized() if side.length() > 0.01 else Vector3.RIGHT
		var up := side.cross(dir).normalized()
		var w := WOBBLE * _phase.z * env
		_pts[i] += side * sin(d * 1.9 + _phase.x) * w + up * sin(d * 2.7 + _phase.y) * w * 0.6
	_mesh.clear_surfaces()
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	var prev_ring := PackedVector3Array()
	var prev_norm := PackedVector3Array()
	var ref := Vector3.UP
	var quill_at := 0.2
	for i in n:
		var d := _dist[i]
		var dir := (_pts[mini(n - 1, i + 1)] - _pts[maxi(0, i - 1)]).normalized()
		if absf(dir.dot(ref)) > 0.95:
			ref = Vector3.RIGHT
		var u := dir.cross(ref).normalized()
		var v := dir.cross(u).normalized()
		ref = v  # (carried along: no twist)
		var r := lerpf(RADIUS_BASE, RADIUS_TIP, clampf(d / maxf(total, 0.1), 0.0, 1.0))
		# Knotted with vertebrae, and swollen where something goes down it.
		r *= 1.0 + 0.45 * pow(absf(sin(d * PI / 0.11)), 10.0)
		if _gulp >= 0.0:
			r *= 1.0 + 1.1 * exp(-pow((d - _gulp) / 0.22, 2.0))
		var ring := PackedVector3Array()
		var norm := PackedVector3Array()
		for k in SIDES:
			var a := TAU * k / SIDES
			var nrm := u * cos(a) + v * sin(a)
			ring.append(_pts[i] + nrm * r)
			norm.append(nrm)
		if not prev_ring.is_empty():
			for k in SIDES:
				var k2 := (k + 1) % SIDES
				_tri(prev_ring[k], prev_norm[k], ring[k], norm[k], ring[k2], norm[k2])
				_tri(prev_ring[k], prev_norm[k], ring[k2], norm[k2], prev_ring[k2], prev_norm[k2])
		prev_ring = ring
		prev_norm = norm
		# Quills bristling off it (thin black spikes, swept back to the body).
		if d >= quill_at and d < total - 0.25:
			quill_at = d + _rng.randf_range(0.18, 0.4)
			var a := _rng.randf() * TAU
			var out := u * cos(a) + v * sin(a)
			var root := _pts[i] + out * r * 0.8
			var tip := root + (out * 0.9 - dir * 0.6).normalized() * _rng.randf_range(0.07, 0.17)
			var wide := dir * 0.022
			_tri(root - wide, out, root + wide, out, tip, out)
	_mesh.surface_end()
	# The creak: from the head, while it reaches or pulls back.
	creak.global_position = _pts[n - 1]
	if moving and not creak.playing:
		creak.play(_rng.randf() * 2.0)
	elif not moving and creak.playing:
		creak.stop()
	_tube.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shown else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _tri(a: Vector3, na: Vector3, b: Vector3, nb: Vector3, c: Vector3, nc: Vector3) -> void:
	_mesh.surface_set_normal(na)
	_mesh.surface_add_vertex(a)
	_mesh.surface_set_normal(nb)
	_mesh.surface_add_vertex(b)
	_mesh.surface_set_normal(nc)
	_mesh.surface_add_vertex(c)
