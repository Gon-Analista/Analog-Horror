class_name Director
extends RefCounted
## The second mind (host only), the one that does know where everybody is.
## The entity hunts by what it sees and hears; left to itself it can lose
## the team for minutes and the night goes flat. The director watches the
## tension and, when the entity has been away from everyone too long,
## steps in, never by handing over a position:
##   AMBUSH  it guesses where someone is going (the tape they are heading
##           for, or simply the way they are walking) and sends the entity
##           there first, to wait behind a corner of that place.
##   HINT    a vague nudge: "someone, somewhere around there" (a cell a few
##           steps from a player), which the entity goes to investigate.
## And the other way round: it feels how long the entity has been on top of
## the team (`menace`); when it is too much, the entity retreats
## (Entity Mode.RETREAT) and the director only leaves traces of it about.
## Also, when a search comes up empty, it may guess where they went next.

var entity: Entity
var level: Level
var _calm := 0.0
## Seconds of harassment on the team (Tuning.MENACE_FULL: it retreats).
var menace := 0.0
var _trace_in := 0.0
var _rng := RandomNumberGenerator.new()


func setup(p_entity: Entity) -> void:
	entity = p_entity
	level = p_entity.level
	_rng.randomize()
	_calm = _patience() - 10.0  # the first nudge comes soon after it wakes


## Keep out of it for `seconds` (the house is quiet at first).
func hold(seconds: float) -> void:
	_calm = -seconds


## How much the team has had of it: up while it is near someone (twice as
## fast in a chase), slowly down while it is not.
func feel(delta: float, alive: Array[Player]) -> void:
	var near := false
	for p in alive:
		near = near or entity.steps_to(p.global_position) <= Tuning.MENACE_STEPS
	if entity.mode in [Entity.Mode.CHASE, Entity.Mode.STALK, Entity.Mode.CORNER, Entity.Mode.PEEK]:
		menace += delta * 2.0
	elif near:
		menace += delta
	elif menace > 0.0:
		menace = maxf(0.0, menace - delta * Tuning.MENACE_EASE)


func enough() -> bool:
	return menace >= Tuning.MENACE_FULL


## It has just gone away: the first trace in a moment.
func start_traces() -> void:
	_trace_in = Tuning.TRACE_FIRST


## While it is away: now and then something of it near someone, where
## nobody is looking. Never where it is, and never a sound.
func trace(delta: float, alive: Array[Player]) -> void:
	_trace_in -= delta
	if _trace_in > 0.0:
		return
	_trace_in = _rng.randf_range(Tuning.TRACE_MIN, Tuning.TRACE_MAX)
	var p := pick(alive)
	if p == null:
		return
	var walked := _unseen_walk(p, alive) if _rng.randf() < 0.5 else PackedVector3Array()
	if not walked.is_empty():
		entity.trace_steps.rpc(walked)
		return
	var lamp := _lamp_near(p)
	if lamp >= 0:
		entity.trace_lamp.rpc(lamp)


## A lamp in the next room or so from `p` (its index in Level.lamps), or -1.
func _lamp_near(p: Player) -> int:
	var options: Array[int] = []
	for i in level.lamps.size():
		var off := level.lamps[i].global_position - p.global_position
		var far := Vector2(off.x, off.z).length()
		if off.y > 0.0 and off.y < Level.HEIGHT and far > 2.5 and far < 9.0 and (level.lamps[i].pendant or not level.lamps[i].dead):
			options.append(i)
	return options[_rng.randi() % options.size()] if not options.is_empty() else -1


## A few cells in a row near `p`, all out of everyone's view right now:
## they find the footprints later.
func _unseen_walk(p: Player, alive: Array[Player]) -> PackedVector3Array:
	var dist := level.layout.distances(level.nearest_walkable(level.cell_of(p.global_position)))
	var starts: Array[Vector3i] = []
	for c: Vector3i in dist.keys():
		if int(dist[c]) >= 3 and int(dist[c]) <= 12 and not _in_view(c, alive):
			starts.append(c)
	starts.shuffle()
	for from in starts.slice(0, 12):
		var ends := starts.filter(func(c: Vector3i) -> bool: return c.y == from.y and absi(c.x - from.x) + absi(c.z - from.z) in [3, 4, 5, 6])
		if ends.is_empty():
			continue
		var out := PackedVector3Array([level.center(from)])
		for c in level.path(from, ends[_rng.randi() % ends.size()]):
			if level.char_at(c) == "S" or _in_view(c, alive):
				break
			out.append(level.center(c))
		if out.size() >= 3:
			return out
	return PackedVector3Array()


func _in_view(c: Vector3i, alive: Array[Player]) -> bool:
	var at := level.center(c)
	for p in alive:
		var eye := p.camera.global_position
		if at.distance_to(eye) < 2.0:
			return true
		if entity.sees_floor(p, at):
			return true
	return false


func tick(delta: float, alive: Array[Player]) -> void:
	if entity.engaged(alive):
		_calm = 0.0
		return
	_calm += delta
	if _calm < _patience():
		return
	_calm = 0.0
	var p := pick(alive)
	if p == null:
		return
	if _rng.randf() < Tuning.DIRECTOR_AMBUSH and _ambush(p):
		return
	entity.hint(vague(p))


## A search found nobody (or nobody came to an ambush): most of the time it
## guesses where they went and sets another.
func search_failed(alive: Array[Player]) -> void:
	var p := pick(alive)
	if p and _rng.randf() < Tuning.DIRECTOR_AMBUSH_AGAIN:
		_ambush(p)


func _patience() -> float:
	var t := lerpf(Tuning.DIRECTOR_PATIENCE, Tuning.DIRECTOR_PATIENCE_MIN, entity.aggression())
	return t + (6.0 if Net.is_solo() else 0.0)


## Whoever is alone first (more fun to stalk), else anyone not hiding.
func pick(alive: Array[Player]) -> Player:
	var open: Array[Player] = []
	for p in alive:
		if not p.is_hidden():
			open.append(p)
	if open.is_empty():
		return null
	for p in open:
		if entity.is_alone(p, alive):
			return p
	return open[_rng.randi() % open.size()]


func _ambush(p: Player) -> bool:
	var dest := predict(p)
	return dest.x >= 0 and entity.ambush(p, dest)


## Where `p` is going: the tape they seem to be heading for (close, and in
## the direction they walk), or else the place 6-10 steps ahead of them.
func predict(p: Player) -> Vector3i:
	var vel := entity.velocity_of(p)
	var heading := Vector3(vel.x, 0.0, vel.z)
	var moving := heading.length() > 0.5
	if moving:
		heading = heading.normalized()
	var from := level.nearest_walkable(level.cell_of(p.global_position))
	var dist := level.layout.distances(from)
	var best := Vector3i(-1, -1, -1)
	var best_score := INF
	for node in entity.get_tree().get_nodes_in_group("pickups"):
		var pk := node as Pickup
		if pk.kind != Pickup.Kind.TAPE:
			continue
		var c := level.nearest_walkable(level.cell_of(pk.global_position))
		if not dist.has(c):
			continue
		var steps := int(dist[c])
		if steps < 4 or steps > 20:
			continue
		var to := pk.global_position - p.global_position
		to.y = 0.0
		var align := heading.dot(to.normalized()) if moving else 0.0
		var score := steps * (1.6 - align)
		if score < best_score:
			best_score = score
			best = c
	if best.x >= 0 or not moving:
		return best
	for c: Vector3i in dist.keys():
		var steps := int(dist[c])
		if steps < 6 or steps > 10:
			continue
		var to := level.center(c) - p.global_position
		to.y = 0.0
		var score := -heading.dot(to.normalized())
		if score < best_score:
			best_score = score
			best = c
	return best


## Somewhere 2-4 steps from them: the right area, not the spot.
func vague(p: Player) -> Vector3:
	var from := level.nearest_walkable(level.cell_of(p.global_position))
	var dist := level.layout.distances(from)
	var options: Array[Vector3i] = []
	for c: Vector3i in dist.keys():
		if int(dist[c]) >= 2 and int(dist[c]) <= 4:
			options.append(c)
	if options.is_empty():
		return level.center(from)
	return level.center(options[_rng.randi() % options.size()])
