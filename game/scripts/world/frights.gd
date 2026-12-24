class_name Frights
extends Node3D
## The building startles you, rarely: as someone goes by, a door or an open
## window slams, something hits a shut one from outside, a pipe bursts, a
## television with no power comes on, a bulb blows, a thing on the floor
## goes flying, a speaker shrieks (Canal 9).
##
## The rule is the calm between them, not the scare (Tuning.FRIGHT_*): none
## at first, a long rest after each, only a few in a night, never the same
## kind twice running, no place twice, and most times you go by a place
## nothing happens. And none while the entity is about, for a good while
## after it, or while there is something to attend to (the TV, the
## Presentadora's games, the last run to the door): those moments have their
## own fear, and what comes after them is the rest.
##
## The host rolls (it knows where everyone is) and tells every machine which
## place goes off; each one plays it (dev_guidelines §3). They hurt nobody,
## and the entity does not hear them: a fright never brings it to you.

## A place where something can happen.
class Spot:
	var kind: String
	var at: Vector3
	var thing: Object          # the door, window, lamp... (a loose thing: its body)
	var normal := Vector3.ZERO # out of the wall (pipes)
	var used := false
	## Someone is by it (they have had their chance until they walk away).
	var near := false

const LOOK_EVERY := 0.15
## Walking away this much further than its reach counts as leaving.
const LEAVE := 1.5
## Loud enough to make you jump, under the entity's own (caught.wav).
const DB := -6.0
## A thing goes off within this of whoever passes, by kind.
const REACH := {"door": 2.3, "window": 2.2, "pipe": 2.2, "tv": 2.8, "lamp": 2.3, "thing": 2.0, "speaker": 2.6}

var level: Level
var run: Run
var spots: Array[Spot] = []
## How many have gone off tonight, and the kinds, in order.
var gone_off: Array[String] = []
## Host: seconds until another may come.
var rest := 0.0
## Host: what kind the next is (each as likely, however many places it has),
## and how long before it makes way for another.
var next := ""
var _next_for := 0.0
var _kinds: Array[String] = []
## Host: seconds until the team has got its breath back after the entity.
var settle := 0.0
var _look_in := 0.0
var _rng := RandomNumberGenerator.new()


func setup(p_level: Level, p_run: Run) -> void:
	name = "Frights"  # same path on every machine (RPC)
	level = p_level
	run = p_run


func _ready() -> void:
	_rng.randomize()
	rest = _rng.randf_range(Tuning.FRIGHT_FIRST_MIN, Tuning.FRIGHT_FIRST_MAX)
	# The same list on every machine: all of it is built from the night's seed.
	for d in level.doors:
		_add("door", d.global_position + Vector3.UP * 1.2, d)
	for w in level.windows:
		_add("window", w.global_position + Vector3.UP * 1.4, w)
	for l in level.lamps:
		_add("lamp", l.global_position, l)
	for p: Array in level.pipes:
		_add("pipe", p[0], null).normal = p[1]
	for tv in level.spare_tvs:
		_add("tv", tv.global_position, tv)
	for at in level.speakers:
		_add("speaker", at, null)
	if level.clutter:
		for body in level.clutter.things():
			_add("thing", body.global_position, body)


func _add(kind: String, at: Vector3, thing: Object) -> Spot:
	var s := Spot.new()
	s.kind = kind
	s.at = at
	s.thing = thing
	spots.append(s)
	if not _kinds.has(kind):
		_kinds.append(kind)
	return s


# --- when (host) ----------------------------------------------------------------

func _physics_process(delta: float) -> void:
	if not multiplayer.is_server() or run.phase != Run.Phase.PLAYING or run.time <= 0.0:
		return
	rest -= delta
	settle -= delta
	_look_in -= delta
	if _look_in > 0.0:
		return
	_look_in = LOOK_EVERY
	if rest <= 0.0:
		_next_for -= LOOK_EVERY
		if _next_for <= 0.0:
			_choose()
	var crew := _crew()
	if tense(crew):
		settle = Tuning.FRIGHT_SETTLE
	for i in spots.size():
		var s := spots[i]
		if s.used:
			continue
		if s.kind == "thing":
			s.at = (s.thing as Node3D).global_position  # (it gets kicked about)
		var by := _passing(s, crew)
		if by == null or s.near:
			s.near = by != null
			continue
		s.near = true
		if s.kind != next or not may() or not can(s) or not _sees(by, s):
			continue
		if _rng.randf() < Tuning.FRIGHT_CHANCE:
			_go.rpc(i, _rng.randi())


## The next kind: any that still has a place it can go off, but the last one.
func _choose() -> void:
	_next_for = Tuning.FRIGHT_PATIENCE
	var could: Array[String] = _kinds.filter(func(k: String) -> bool: return k != next and spots.any(func(s: Spot) -> bool: return s.kind == k and can(s)))
	next = could[_rng.randi() % could.size()] if not could.is_empty() else ""


## Those it can happen to: on their feet and in the open.
func _crew() -> Array[Player]:
	return run.alive_players().filter(func(p: Player) -> bool: return p.peer_id != run.entity_peer and not p.is_hidden() and not p.seated)


## Is this a moment for one at all?
func may() -> bool:
	return rest <= 0.0 and settle <= 0.0 and gone_off.size() < Tuning.FRIGHT_MAX and run.tapes_got < run.tapes_needed \
			and not run.anyone_watching()


## The entity is after someone or close by, or the Presentadora is playing.
func tense(crew: Array[Player]) -> bool:
	var e := run.entity
	if e.state == Entity.State.DORMANT:
		return false
	if e is Castigado:
		# (Always at somebody's back: only when it is in earnest.)
		var c := e as Castigado
		return e.state == Entity.State.FEEDING or c.phase in [Castigado.Phase.SCREAM, Castigado.Phase.CHASE] or c.step_n >= 2
	if e.state == Entity.State.FEEDING or e.mode in [Entity.Mode.CHASE, Entity.Mode.STALK, Entity.Mode.CORNER, Entity.Mode.PEEK, Entity.Mode.FLANK]:
		return true
	if e is Presenter and (e as Presenter).game != Presenter.Game.NONE:
		return true
	return not e.gone and crew.any(func(p: Player) -> bool: return p.global_position.distance_to(e.global_position) < Tuning.FRIGHT_ENTITY_NEAR)


## Who is going by `s` (null: nobody).
func _passing(s: Spot, crew: Array[Player]) -> Player:
	var reach: float = REACH[s.kind] + (LEAVE if s.near else 0.0)
	for p in crew:
		var off := s.at - p.global_position
		if off.y > -0.5 and off.y < Level.HEIGHT and Vector2(off.x, off.z).length() < reach:
			return p
	return null


## Is there anything there that can still do it, and is it its turn?
func can(s: Spot) -> bool:
	if s.used or (not gone_off.is_empty() and gone_off.back() == s.kind) or gone_off.count(s.kind) >= Tuning.FRIGHT_MAX_KIND:
		return false
	match s.kind:
		"door":
			var d := s.thing as Door
			return d.is_open and d.ready_to_move() and not _in_doorway(d)
		"window":
			return (s.thing as HouseWindow).ready_to_move()
		"lamp":
			return not (s.thing as FlickerLight).dead
	return true


func _in_doorway(d: Door) -> bool:
	if level.cell_of(run.entity.global_position) == d.cell:
		return true
	return run.players.values().any(func(p: Player) -> bool: return p.alive and level.cell_of(p.global_position) == d.cell)


## In the same room, nothing in between (not on the other side of a wall).
func _sees(p: Player, s: Spot) -> bool:
	var eye := p.global_position + Vector3.UP * Tuning.STAND_HEIGHT
	var hit := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(eye, s.at, Tuning.LAYER_WORLD))
	return hit.is_empty() or s.at.distance_to(hit.position) < 0.6


# --- what (everyone) --------------------------------------------------------------

@rpc("authority", "call_local", "reliable")
func _go(i: int, seed_value: int) -> void:
	var s := spots[i]
	s.used = true
	gone_off.append(s.kind)
	_next_for = 0.0
	var r := RandomNumberGenerator.new()
	r.seed = seed_value
	rest = r.randf_range(Tuning.FRIGHT_REST_MIN, Tuning.FRIGHT_REST_MAX)
	match s.kind:
		"door":
			(s.thing as Door).slam()
		"window":
			(s.thing as HouseWindow).slam()
		"lamp":
			(s.thing as FlickerLight).burst()
		"pipe":
			_burst_pipe(s)
		"tv":
			(s.thing as SpareTv).come_on()
		"thing":
			# (Out into the room, not at the wall it lies by.)
			var body := s.thing as RigidBody3D
			var way := level._toward_middle(level.cell_of(body.global_position))
			level.clutter.fling(body, atan2(way.z, way.x) + r.randf_range(-0.5, 0.5))
		"speaker":
			Sfx.play_3d(level, s.at, "fright_speaker", DB - 4.0)


## A joint gives: steam across the passage, thinning out in a few seconds.
func _burst_pipe(s: Spot) -> void:
	Sfx.play_3d(level, s.at, "fright_pipe", DB)
	var steam := CPUParticles3D.new()
	steam.amount = 60
	steam.lifetime = 1.1
	steam.explosiveness = 0.0
	steam.direction = (s.normal + Vector3.DOWN * 0.35).normalized()
	steam.spread = 13.0
	steam.initial_velocity_min = 2.2
	steam.initial_velocity_max = 3.4
	steam.damping_min = 2.0
	steam.damping_max = 3.0
	steam.gravity = Vector3.UP * 0.5  # (hot: it rises as it slows)
	steam.angle_max = 360.0
	var grow := Curve.new()
	grow.add_point(Vector2(0, 0.12))
	grow.add_point(Vector2(1, 1.0))
	steam.scale_amount_curve = grow
	var fade := Gradient.new()
	fade.set_color(0, Color(0.85, 0.9, 0.92, 0.5))
	fade.set_color(1, Color(0.8, 0.85, 0.88, 0.0))
	steam.color_ramp = fade
	steam.mesh = _puff()
	steam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	level.add_child(steam)
	steam.global_position = s.at
	await get_tree().create_timer(Tuning.FRIGHT_STEAM).timeout
	steam.emitting = false
	await get_tree().create_timer(steam.lifetime + 0.2).timeout
	steam.queue_free()


static var _puff_mesh: QuadMesh


## A soft round puff, lit by whatever lights the room (a flashlight in it
## turns it white; in the dark you only hear it).
static func _puff() -> QuadMesh:
	if _puff_mesh:
		return _puff_mesh
	var soft := Gradient.new()
	soft.set_color(0, Color(1, 1, 1, 1))
	soft.set_color(1, Color(1, 1, 1, 0))
	var tex := GradientTexture2D.new()
	tex.gradient = soft
	tex.width = 32
	tex.height = 32
	tex.fill = GradientTexture2D.FILL_RADIAL
	tex.fill_from = Vector2(0.5, 0.5)
	tex.fill_to = Vector2(1.0, 0.5)
	var m := StandardMaterial3D.new()
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = tex
	m.vertex_color_use_as_albedo = true
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.billboard_keep_scale = true
	m.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT_WRAP
	m.roughness = 1.0
	m.metallic_specular = 0.0
	_puff_mesh = QuadMesh.new()
	_puff_mesh.size = Vector2(0.8, 0.8)
	_puff_mesh.material = m
	return _puff_mesh
