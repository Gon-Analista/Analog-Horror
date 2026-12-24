class_name FrightTest
extends Node
## Dev: the building's own frights (Frights), in either map.
##   godot --headless --path game -- --smoke --frights-only [--station]
##     their rules: what there is to go off, the calm, the chance, each kind
##   godot --headless --path game -- --smoke --frights-only --rate [--station]
##     several nights of walking about, fast: how often they come
##   godot --path game -- --shots <dir> --frights-only [--station]
##     one of each kind, frame by frame

const KINDS_HOUSE := ["door", "window", "pipe", "tv", "lamp", "thing"]
const KINDS_SCHOOL := ["door", "window", "tv", "lamp"]
const KINDS_STATION := ["door", "pipe", "tv", "lamp", "speaker"]

var _fails := 0
var frights: Frights
var run: Run
var player: Player


func run_test(main: Node, p_frights: Frights, shots_dir: String) -> void:
	frights = p_frights
	run = main.run
	player = main.player
	await get_tree().physics_frame
	if shots_dir != "":
		await _shots(shots_dir)
	elif OS.get_cmdline_user_args().has("--rate"):
		_rate()
	else:
		await _rules()
		print("SMOKE done, %d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)


func _kinds() -> Array:
	return KINDS_STATION if run.level.is_station() else KINDS_SCHOOL if run.level.is_school() else KINDS_HOUSE


func _rules() -> void:
	var kinds := _kinds()
	var have := {}
	for s in frights.spots:
		have[s.kind] = int(have.get(s.kind, 0)) + 1
	_check("frights: a place for each kind %s" % have, kinds.all(func(k: String) -> bool: return have.has(k)) and have.size() == kinds.size(), str(kinds))
	var blocked := PackedStringArray()
	for n in get_tree().get_nodes_in_group("pickups"):
		for tv in run.level.spare_tvs:
			if run.level.cell_of((n as Node3D).global_position) == run.level.cell_of(tv.global_position):
				blocked.append(n.name)
	_check("frights: no television on top of a pickup", blocked.is_empty(), str(blocked))
	frights.set_physics_process(false)
	# Not at first, not with the entity about, nor while the TV is watched.
	_check("frights: none at first", not frights.may(), "")
	frights.rest = 0.0
	var free := frights.may()
	frights.settle = 1.0
	var settling := frights.may()
	frights.settle = 0.0
	run._watchers[1] = true
	var watching := frights.may()
	run._watchers.clear()
	_check("frights: only in a calm moment", free and not settling and not watching, "%s %s %s" % [free, settling, watching])
	var e := run.entity
	var was := [e.state, e.mode, e.global_position]
	e.state = Entity.State.STALKING
	e.mode = Entity.Mode.WANDER
	e.global_position = player.global_position + Vector3(Tuning.FRIGHT_ENTITY_NEAR * 0.5, 0, 0)
	var close := frights.tense([player])
	e.global_position = player.global_position + Vector3(Tuning.FRIGHT_ENTITY_NEAR * 3.0, 0, 0)
	var far := frights.tense([player])
	e.mode = Entity.Mode.CHASE
	var hunting := frights.tense([player])
	if e is Castigado:
		# (He is always at somebody's back: close is his last steps.)
		var boy := e as Castigado
		var before := [boy.phase, boy.step_n]
		boy.phase = Castigado.Phase.STALK
		boy.step_n = 3
		close = frights.tense([player])
		boy.step_n = 0
		far = frights.tense([player])
		boy.phase = Castigado.Phase.CHASE
		hunting = frights.tense([player])
		boy.phase = before[0]
		boy.step_n = before[1]
	e.state = was[0]
	e.mode = was[1]
	e.global_position = was[2]
	_check("frights: none with the entity close or hunting", close and hunting and not far, "close=%s hunting=%s far=%s" % [close, hunting, far])
	# Each kind does what it does, once, and a rest follows it.
	for kind: String in kinds:
		var i := _spot(kind)
		if i < 0:
			_check("frights: %s" % kind, false, "nowhere")
			continue
		var s := frights.spots[i]
		frights.rest = 0.0
		var before: Vector3 = (s.thing as Node3D).global_position if s.thing else Vector3.ZERO
		frights._go(i, 7)
		var on: bool = kind == "tv" and (s.thing as SpareTv).is_on()
		await _wait(1.2)
		var ok := true
		match kind:
			"door":
				ok = not (s.thing as Door).is_open and (s.thing as Door).amount <= 0.0
			"window":
				ok = not (s.thing as HouseWindow).is_open and (s.thing as HouseWindow).amount <= 0.0
			"lamp":
				ok = (s.thing as FlickerLight).dead and (s.thing as FlickerLight).light_energy <= 0.0
			"thing":
				ok = (s.thing as Node3D).global_position.distance_to(before) > 0.3
			"tv":
				await _wait(SpareTv.TIME)
				ok = on and not (s.thing as SpareTv).is_on()
		_check("frights: %s goes off, not twice, and then a long rest" % kind, ok and not frights.can(s) and frights.rest >= Tuning.FRIGHT_REST_MIN and not frights.may(),
				"done=%s again=%s rest=%.0f moved=%.2f" % [ok, frights.can(s), frights.rest, (s.thing as Node3D).global_position.distance_to(before) if s.thing else 0.0])
	frights.rest = 0.0
	while frights.gone_off.size() < Tuning.FRIGHT_MAX and kinds.size() < Tuning.FRIGHT_MAX:
		frights.gone_off.append(kinds[0])  # (fewer kinds here than frights in a night)
	_check("frights: only a few in a night", frights.gone_off.size() >= Tuning.FRIGHT_MAX and not frights.may(), str(frights.gone_off))


## A place of this kind that can go off (for a door or a window, an open one).
func _spot(kind: String) -> int:
	for i in frights.spots.size():
		var s := frights.spots[i]
		if s.kind != kind or s.used:
			continue
		match kind:
			"door":
				if not (s.thing as Door).is_open:
					continue
			"window":
				if not (s.thing as HouseWindow).is_open:
					continue
			"lamp":
				if (s.thing as FlickerLight).dead:
					continue
		return i
	return -1


## Nights of 15 minutes walking from place to place with nobody after you:
## the most there can be of them. The clock is the test's own.
func _rate() -> void:
	frights.set_physics_process(false)
	var level := run.level
	var nights := 12
	var total := 0
	var gaps: Array[float] = []
	var step := Frights.LOOK_EVERY
	for n in nights:
		frights.gone_off.clear()
		frights.rest = randf_range(Tuning.FRIGHT_FIRST_MIN, Tuning.FRIGHT_FIRST_MAX)
		frights._next_for = 0.0
		frights.settle = 0.0
		for s in frights.spots:
			s.used = false
			s.near = false
		var t := 0.0
		var last := 0.0
		var times := PackedStringArray()
		var here := level.nearest_walkable(level.cell_of(player.global_position))
		var way: Array[Vector3i] = []
		var at := level.center(here)
		while t < 900.0:
			if way.is_empty():
				var cells: Array = level.layout.distances(here).keys()
				way = level.path(here, cells[randi() % cells.size()])
				t += randf_range(0.0, 6.0)  # looking about
			var left := Tuning.WALK_SPEED * step
			while left > 0.0 and not way.is_empty():
				var to := level.center(way[0])
				var d := at.distance_to(to)
				if d > left:
					at = at.move_toward(to, left)
					break
				left -= d
				at = to
				here = way.pop_front()
			player.global_position = at
			t += step
			frights._look_in = 0.0
			run.time = t
			var before := frights.gone_off.size()
			frights._rng.randomize()
			frights._physics_process(step)
			if frights.gone_off.size() > before:
				gaps.append(t - last)
				last = t
				times.append("%d:%02d %s" % [int(t) / 60, int(t) % 60, frights.gone_off.back()])
		total += times.size()
		print("FRIGHTS night %d: %s" % [n + 1, ", ".join(times)])
	gaps.sort()
	print("FRIGHTS %.1f a night, %d places; between them %.0f s at least, %.0f in the middle" % [float(total) / nights, frights.spots.size(),
			gaps[0] if not gaps.is_empty() else 0.0, gaps[gaps.size() / 2] if not gaps.is_empty() else 0.0])


# --- pictures -------------------------------------------------------------------------

func _shots(dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir)
	frights.set_physics_process(false)
	run.entity.set_physics_process(false)
	await _wait(1.0)
	for kind: String in _kinds():
		var i := -1
		var from := Vector3i(-1, -1, -1)
		for k in frights.spots.size():
			if frights.spots[k].kind == kind and _ready_to_show(frights.spots[k]):
				from = _view_of(frights.spots[k])
				if from.x >= 0:
					i = k
					break
		if i < 0:
			print("FRIGHTS no view of a ", kind)
			continue
		var s := frights.spots[i]
		var eye := run.level.center(from) + Vector3.UP * 1.6
		var to := s.at - eye
		player.global_position = run.level.center(from)
		player.set_view(atan2(-to.x, -to.z), clampf(atan2(to.y, Vector2(to.x, to.z).length()), -0.8, 0.8))
		await _wait(0.8)
		await _shot(dir, "%s_0" % kind)
		frights._go(i, 3)
		var t0 := Time.get_ticks_msec()
		for ms: int in [60, 200, 330, 500, 1100, 1900]:
			while Time.get_ticks_msec() - t0 < ms:
				await get_tree().process_frame
			await _shot(dir, "%s_%04d" % [kind, ms])
		await _wait(1.0)


func _ready_to_show(s: Frights.Spot) -> bool:
	match s.kind:
		"door":
			return (s.thing as Door).is_open
		"window":
			return (s.thing as HouseWindow).is_open
		"lamp":
			return not (s.thing as FlickerLight).dead
	return true


## A cell a couple of metres off with the place in sight.
func _view_of(s: Frights.Spot) -> Vector3i:
	var level := run.level
	var c := level.cell_of(s.at)
	for want: float in [2.2, 1.6, 2.8]:
		for dz in range(-3, 4):
			for dx in range(-3, 4):
				var n := c + Vector3i(dx, 0, dz)
				var way := level.center(n) - Vector3(s.at.x, level.center(c).y, s.at.z)
				if absf(way.length() - want) > 0.45 or not level.is_walkable(n) or level.char_at(n) in ["D", "U", "S"]:
					continue
				if s.thing is SpareTv and (s.thing as Node3D).global_basis.z.dot(way.normalized()) < 0.75:
					continue
				var q := PhysicsRayQueryParameters3D.create(level.center(n) + Vector3.UP * 1.6, s.at, Tuning.LAYER_WORLD)
				var hit := player.get_world_3d().direct_space_state.intersect_ray(q)
				if hit.is_empty() or s.at.distance_to(hit.position) < 0.3:
					return n
	return Vector3i(-1, -1, -1)


func _shot(dir: String, shot_name: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(dir.path_join(shot_name + ".png"))


func _check(what: String, ok: bool, detail: String) -> void:
	if ok:
		print("SMOKE ok   ", what)
	else:
		_fails += 1
		print("SMOKE FAIL ", what, " (", detail, ")")


func _wait(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout
