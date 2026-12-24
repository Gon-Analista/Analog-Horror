class_name Clutter
extends Node3D
## Loose things left on the floor of the evacuated house (cans, bottles,
## mugs, books, toy blocks, a ball): real rigid bodies that go flying when
## someone walks into them, and that the entity knocks over as it goes by
## (with the naked eye you do not see it: you see the can roll and hear it).
##
## Presentation only (dev_guidelines §3): every machine places the same
## things (from the house's seed) and simulates them itself from what is
## already replicated (the bodies' and the entity's positions), so a can
## may end up a little further on one screen than on another. Nothing here
## is sent over the network and the entity's AI does not hear them (its
## hearing stays the host's: Run / Entity.hear). Their sounds go through
## Sfx.play_3d, so the replay and the player-entity hear them.
##
## They are on their own physics layer (Tuning.LAYER_PROPS): they collide
## with the house and with each other, but bodies walk through them (a can
## never stops you) and looks, cameras and the flash pass them (only
## LAYER_WORLD blocks a look).

const KICK_RADIUS := 0.42     # m from a foot (horizontal)
const KICK_MIN_SPEED := 0.6   # m/s: standing still or turning on the spot does not kick
const KICK_COOLDOWN := 0.35   # s per thing
const ENTITY_KICK := 1.4      # it is heavy and does not look where it steps
const KICK_SHARE := 0.45      # of the foot's speed the thing takes
const KICK_MAX := 3.2         # m/s at most
const FLING := 3.0            # m/s, thrown by nobody (Frights)
const MAX_PER_ROOM := 2
const HIT_SPEED := 0.7        # m/s lost in one step that makes a sound
const DRAW_RANGE := 8.0

## What there can be, per kind: [mesh kind, sound, mass]
const KINDS := {
	"can": ["can", "prop_can", 0.15],
	"bottle": ["bottle", "prop_glass", 0.35],
	"mug": ["mug", "prop_glass", 0.3],
	"book": ["book", "prop_wood", 0.45],
	"block": ["block", "prop_wood", 0.08],
	"ball": ["ball", "prop_ball", 0.12],
}
## What lies about in each kind of room (repeats weigh more).
const BY_ROOM := {
	"kitchen": ["can", "can", "bottle", "mug", "mug"],
	"living": ["bottle", "can", "book", "mug"],
	"dining": ["mug", "bottle", "bottle"],
	"bedroom": ["book", "mug", "bottle"],
	"kid": ["block", "block", "block", "ball", "book"],
	"playroom": ["block", "block", "ball", "block"],
	"study": ["book", "book", "book", "mug"],
	"laundry": ["bottle", "can"],
	"pantry": ["can", "can", "can", "bottle"],
	"storage": ["can", "book", "bottle"],
	"sewing": ["book", "mug"],
	"bathroom": ["bottle"],
	"hall": ["can", "book", "bottle"],
}

static var _meshes := {}

var _props: Array[RigidBody3D] = []
var _cool: PackedFloat32Array = []
var _last_speed: PackedFloat32Array = []
var _sound_cool: PackedFloat32Array = []
var _feet_last := {}  # Node3D -> Vector3 (last position, for its speed)
var _rng := RandomNumberGenerator.new()


## Spreads the things over the house's floors (the same on every machine).
func build(level: Level, seed_value: int) -> void:
	_rng.seed = hash([seed_value, "clutter"])
	var layout := level.layout
	for room: Dictionary in layout.rooms:
		var list: Array = BY_ROOM.get(str(room.type), [])
		if list.is_empty():
			continue
		var r: Rect2i = room.rect
		var f: int = room.floor
		var count := _rng.randi_range(1, MAX_PER_ROOM) if r.get_area() >= 6 else 1
		var cells := _free_cells(level, r, f)
		for i in mini(count, cells.size()):
			var c: Vector3i = cells.pop_at(_rng.randi() % cells.size())
			var kind: String = list[_rng.randi() % list.size()]
			# A few together: a stack of books, a row of cans, scattered blocks.
			var n := 1
			if kind == "block":
				n = 2
			elif kind == "can" and _rng.randf() < 0.35:
				n = 2
			elif kind == "book" and _rng.randf() < 0.4:
				n = 2
			for k in n:
				_add(level, kind, c, k)


## Floor cells of the room by a wall or furniture (where things end up),
## not doorways, stairs or where something is put later.
func _free_cells(level: Level, r: Rect2i, f: int) -> Array[Vector3i]:
	var out: Array[Vector3i] = []
	for z in range(r.position.y, r.end.y):
		for x in range(r.position.x, r.end.x):
			var c := Vector3i(x, f, z)
			if not ".,rLl".contains(level.char_at(c)):
				continue
			var by_something := false
			var by_door := false
			for d in Level.DIRS:
				var ch := level.char_at(c + Vector3i(d.x, 0, d.y))
				if ch == "D" or ch == "U" or ch == "X" or ch == "S":
					by_door = true
				elif HouseLayout.is_solid_char(ch) or HouseLayout.FURNITURE_CHARS.contains(ch):
					by_something = true
			if by_something and not by_door:
				out.append(c)
	return out


func _add(level: Level, kind: String, c: Vector3i, k: int) -> void:
	var spec: Array = KINDS[kind]
	var body := RigidBody3D.new()
	body.name = "Prop%d" % _props.size()
	body.collision_layer = Tuning.LAYER_PROPS
	body.collision_mask = Tuning.LAYER_WORLD | Tuning.LAYER_PROPS
	body.mass = float(spec[2])
	body.can_sleep = true
	body.continuous_cd = true  # small and quick: never through a wall
	body.linear_damp = 0.4 if kind != "ball" else 0.15
	body.angular_damp = 0.8 if kind != "ball" else 0.2
	var pm := PhysicsMaterial.new()
	pm.friction = 0.7 if kind != "ball" else 0.5
	pm.bounce = 0.25 if kind != "ball" else 0.55
	pm.rough = false
	body.physics_material_override = pm
	var mesh_info: Array = _mesh(kind)
	var mi := MeshInstance3D.new()
	mi.name = "Mesh"
	mi.mesh = mesh_info[0]
	# No shadow: each thing would be a draw call in every shadow pass (six
	# for a lamp's), for a shadow a few centimetres long.
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.visibility_range_end = DRAW_RANGE  # (small things: not worth a draw call further off)
	mi.visibility_range_end_margin = 1.0
	mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	body.add_child(mi)

	var shape := CollisionShape3D.new()
	shape.shape = mesh_info[1]
	body.add_child(shape)
	body.set_meta("sound", spec[1])
	# Where in the cell: towards the wall or the furniture it is by.
	var p := level.center(c)
	var pull := Vector3.ZERO
	for d in Level.DIRS:
		var ch := level.char_at(c + Vector3i(d.x, 0, d.y))
		if HouseLayout.is_solid_char(ch) or HouseLayout.FURNITURE_CHARS.contains(ch):
			pull += Vector3(d.x, 0, d.y)
	p += pull.limit_length(1.0) * Level.CELL * 0.28
	p += Vector3(_rng.randf_range(-0.18, 0.18), 0.0, _rng.randf_range(-0.18, 0.18))
	var half: float = mesh_info[2]
	var basis := Basis(Vector3.UP, _rng.randf() * TAU)
	var lying := (kind == "can" or kind == "bottle") and _rng.randf() < 0.4
	if lying:  # already knocked over
		basis = basis * Basis(Vector3.RIGHT, PI / 2)
		half = mesh_info[3]
	if kind == "book" or kind == "block":
		p.y += k * half * 2.05  # stacked
		basis = Basis(Vector3.UP, _rng.randf() * TAU)
	elif k > 0:
		p += Vector3(_rng.randf_range(-0.15, 0.15), 0, _rng.randf_range(-0.15, 0.15))
	body.transform = Transform3D(basis, p + Vector3.UP * (half + 0.005))
	body.sleeping = true
	add_child(body)
	_props.append(body)
	_cool.append(0.0)
	_last_speed.append(0.0)
	_sound_cool.append(0.0)


## The meshes and shapes, shared by every copy (one draw call per kind in
## view: the renderer instances identical meshes): [mesh, shape, half
## height standing, half height lying].
static func _mesh(kind: String) -> Array:
	if _meshes.has(kind):
		return _meshes[kind]
	var m := StandardMaterial3D.new()
	var mesh: PrimitiveMesh
	var shape: Shape3D
	var half := 0.05
	var lying := 0.05
	match kind:
		"can":
			var cy := CylinderMesh.new()
			cy.top_radius = 0.033
			cy.bottom_radius = 0.033
			cy.height = 0.12
			cy.radial_segments = 8
			cy.rings = 1
			mesh = cy
			var cs := CylinderShape3D.new()
			cs.radius = 0.033
			cs.height = 0.12
			shape = cs
			half = 0.06
			lying = 0.033
			m.albedo_color = Color(0.55, 0.16, 0.12)  # a faded red label
			m.metallic = 0.7
			m.roughness = 0.35
		"bottle":
			var cy := CylinderMesh.new()
			cy.top_radius = 0.014
			cy.bottom_radius = 0.036
			cy.height = 0.26
			cy.radial_segments = 8
			cy.rings = 2
			mesh = cy
			var cs := CylinderShape3D.new()
			cs.radius = 0.034
			cs.height = 0.26
			shape = cs
			half = 0.13
			lying = 0.035
			m.albedo_color = Color(0.1, 0.22, 0.12)  # dark green glass
			m.roughness = 0.08
			m.metallic_specular = 0.8
		"mug":
			var cy := CylinderMesh.new()
			cy.top_radius = 0.042
			cy.bottom_radius = 0.038
			cy.height = 0.095
			cy.radial_segments = 8
			cy.rings = 1
			mesh = cy
			var cs := CylinderShape3D.new()
			cs.radius = 0.041
			cs.height = 0.095
			shape = cs
			half = 0.0475
			lying = 0.041
			m.albedo_color = Color(0.78, 0.74, 0.62)  # stained china
			m.roughness = 0.25
		"book":
			var bx := BoxMesh.new()
			bx.size = Vector3(0.16, 0.035, 0.22)
			mesh = bx
			var bs := BoxShape3D.new()
			bs.size = bx.size
			shape = bs
			half = 0.0175
			lying = half
			m.albedo_color = Color(0.32, 0.18, 0.12)
			m.roughness = 0.8
		"block":
			var bx := BoxMesh.new()
			bx.size = Vector3(0.06, 0.06, 0.06)
			mesh = bx
			var bs := BoxShape3D.new()
			bs.size = bx.size
			shape = bs
			half = 0.03
			lying = half
			m.albedo_color = Color(0.62, 0.48, 0.2)  # old varnished wood, the paint gone
			m.roughness = 0.6
		"ball":
			var sp := SphereMesh.new()
			sp.radius = 0.09
			sp.height = 0.18
			sp.radial_segments = 10
			sp.rings = 5
			mesh = sp
			var ss := SphereShape3D.new()
			ss.radius = 0.09
			shape = ss
			half = 0.09
			lying = half
			m.albedo_color = Color(0.6, 0.12, 0.1)  # a red rubber ball
			m.roughness = 0.55
	mesh.material = m
	_meshes[kind] = [mesh, shape, half, lying]
	return _meshes[kind]


## The entity, which kicks things too (Run sets it; the players' bodies
## are found by their group).
var entity: Node3D


func _physics_process(delta: float) -> void:
	var speeds := {}
	var feet: Array[Node3D] = []
	for n in get_tree().get_nodes_in_group("players"):
		feet.append(n as Node3D)
	if entity:
		feet.append(entity)
	for foot in feet:
		if not is_instance_valid(foot) or not foot.is_inside_tree():
			continue
		var at := foot.global_position
		var last: Vector3 = _feet_last.get(foot, at)
		_feet_last[foot] = at
		var v := (at - last) / maxf(delta, 0.001)
		v.y = 0.0
		if v.length() > 12.0:
			continue  # (a jump: spawned, flashed away and back)
		speeds[foot] = v
	for i in _props.size():
		var body := _props[i]
		_cool[i] = maxf(0.0, _cool[i] - delta)
		_sound_cool[i] = maxf(0.0, _sound_cool[i] - delta)
		var p := body.global_position
		if _cool[i] <= 0.0:
			for foot: Node3D in speeds:
				var v: Vector3 = speeds[foot]
				var s := v.length()
				if s < KICK_MIN_SPEED or not _can_kick(foot):
					continue
				var f := foot.global_position
				if absf(p.y - f.y) > 0.6:
					continue
				var off := Vector3(p.x - f.x, 0.0, p.z - f.z)
				if off.length() > KICK_RADIUS:
					continue
				var dir := (v.normalized() * 0.7 + off.normalized() * 0.3).normalized()
				# The speed it takes off with: a little under the foot's (a
				# kick, not a shot), more from the entity, and a cap.
				var dv := minf(s * KICK_SHARE * (ENTITY_KICK if foot is Entity else 1.0), KICK_MAX)
				body.apply_central_impulse((dir + Vector3.UP * 0.2) * dv * body.mass)
				body.apply_torque_impulse(Vector3(_rng.randf_range(-1, 1), _rng.randf_range(-1, 1), _rng.randf_range(-1, 1)) * dv * body.mass * 0.01)
				_cool[i] = KICK_COOLDOWN
				_sound(body, i, minf(1.0, s / 4.0))
				break
		# Hitting something (the floor, a wall, another thing): it sounds.
		var now := body.linear_velocity.length()
		if _last_speed[i] - now > HIT_SPEED:
			_sound(body, i, minf(1.0, (_last_speed[i] - now) / 3.0))
		_last_speed[i] = now


## The things, in the order they were put (the same on every machine).
func things() -> Array[RigidBody3D]:
	return _props


## Every machine (Frights): it goes flying across the floor by itself.
func fling(body: RigidBody3D, angle: float) -> void:
	var i := _props.find(body)
	body.sleeping = false
	body.apply_central_impulse(Vector3(cos(angle) * FLING, 1.3, sin(angle) * FLING) * body.mass)
	body.apply_torque_impulse(Vector3(sin(angle), 0.3, -cos(angle)) * body.mass * 0.03)
	_cool[i] = KICK_COOLDOWN
	_sound(body, i, 1.0)


func _can_kick(foot: Node3D) -> bool:
	if foot is Player:
		var pl := foot as Player
		return pl.alive and not pl.is_hidden()
	if foot is Entity:
		var e := foot as Entity
		return e.state != Entity.State.DORMANT and not e.gone
	return true


func _sound(body: RigidBody3D, i: int, strength: float) -> void:
	if _sound_cool[i] > 0.0:
		return
	_sound_cool[i] = 0.12
	Sfx.play_3d(self, body.global_position, str(body.get_meta("sound")), lerpf(-20.0, -6.0, strength), 0.0)
