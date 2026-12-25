class_name SoloTest
extends Node
## Dev: a night played alone by a stand-in for a person (it drives your own
## body), to see how La Visita comes at you: head on, or from an ambush,
## from behind, after looking for you with its neck. It walks about with the
## flashlight on; when it hears it close it stops, turns to it with the
## camcorder up, flashes it if it can or runs, and goes on once it has been
## out of sight for a moment. Being caught only counts. Prints SOLO lines:
##   godot --headless --fixed-fps 60 --path game res://scenes/main.tscn -- --solo-test [--seed 7] [--seconds 300]

const TURN := 4.4          # rad/s
const HEARS := 6.5         # metres it hears it walk from
const REACTION := 0.5      # with it in the picture this long, it fires
const FORGET := 2.0        # out of sight this long, it lowers the camcorder
const SHORT := 3.0         # going round you for less than this looks like dithering
const QUIET := [Entity.Mode.STALK, Entity.Mode.LURK, Entity.Mode.AMBUSH, Entity.Mode.NECK, Entity.Mode.RETREAT, Entity.Mode.FLANK]

var _me: Player
var _entity: Entity
var _level: Level
var _path: Array[Vector3i] = []
var _wait := 0.0
var _rng := RandomNumberGenerator.new()


func run_test(main: Node) -> void:
	var run: Run = main.run
	_me = main.player
	_entity = main.entity
	_level = run.level
	var args := OS.get_cmdline_user_args()
	var length := float(args[args.find("--seconds") + 1]) if args.has("--seconds") else 300.0
	_rng.seed = 11
	await get_tree().create_timer(0.5).timeout
	_me.net_god = true
	_me.set_physics_process(false)
	_me.has_camera = true
	_me.inventory.set_slot("right", "camcorder")
	run._wake_entity.rpc()
	_entity.cry()
	var starts := {}       # how each chase began (mode before) -> times
	var head_on := 0       # chases begun with you looking at it, more than 3 m off
	var short := 0
	var flanks: Array[float] = []
	var necks := 0
	var finds := 0
	var caught := 0
	var flashes := 0
	var last := _entity.mode
	var last_phase := _entity.neck_phase
	var since := 0.0
	var alert := 0.0
	var in_picture := 0.0
	var flash_cd := 0.0
	var running := false
	var times := {}
	var t := 0.0
	while t < length:
		await get_tree().physics_frame
		var dt := get_physics_process_delta_time()
		t += dt
		since += dt
		flash_cd = maxf(0.0, flash_cd - dt)
		_me.camcorder.battery = 100.0
		var m := _entity.mode
		var off := _entity.global_position - _me.global_position
		var d := off.length()
		var name_of: String = Entity.Mode.keys()[m]
		times[name_of] = float(times.get(name_of, 0.0)) + dt
		if m != last:
			if m == Entity.Mode.CHASE and not _entity.gone:
				var from: String = Entity.Mode.keys()[last]
				starts[from] = int(starts.get(from, 0)) + 1
				var facing := (-_me.global_transform.basis.z).dot(off.normalized()) > 0.6
				if d > 3.0 and facing:
					head_on += 1
				print("SOLO %5.1fs CHASE d=%.1f facing=%s after %.1f s of %s: %s" % [t, d, facing, since, from, _entity.events[0]])
			if last == Entity.Mode.FLANK:
				flanks.append(since)
				if since < SHORT and m == Entity.Mode.CHASE:
					short += 1
			if m == Entity.Mode.NECK:
				necks += 1
			since = 0.0
			last = m
		if m == Entity.Mode.NECK and _entity.neck_phase == Entity.Neck.STARE and last_phase != Entity.Neck.STARE:
			finds += 1
		last_phase = _entity.neck_phase
		# --- what the person does
		var there := not _entity.gone and not _entity.vanishing
		var in_sight := there and d < 12.0 and _entity._clear(_me.get_world_3d().direct_space_state, _me.camera.global_position, _entity.global_position + Vector3.UP * 1.4)
		var heard := there and absf(off.y) < 1.5 and ((d < HEARS and not m in QUIET) or _entity._tell > 0.0 or (d < 2.5 and m != Entity.Mode.STALK))
		if heard or (alert > 0.0 and in_sight and _me.camcorder.filming):
			if alert <= 0.0:
				running = _rng.randf() < 0.3
			alert = FORGET
		alert = maxf(0.0, alert - dt)
		_me.camcorder.force_held = alert > 0.0 and not running
		if alert > 0.0 and not running:
			if in_sight or heard:
				_turn_to(off, dt)
			in_picture = in_picture + dt if _me.camcorder.filming and _entity.flash_hits(_me) else 0.0
			if in_picture > REACTION and d < 6.0 and flash_cd <= 0.0:
				flash_cd = Tuning.FLASH_COOLDOWN
				in_picture = 0.0
				flashes += 1
				_entity.flashed(_me)
				print("SOLO %5.1fs FLASH d=%.1f %s" % [t, d, name_of])
		else:
			_walk(dt, Tuning.SPRINT_SPEED if running and alert > 0.0 else Tuning.WALK_SPEED)
		_me.net_pos = _me.global_position
		_me.net_yaw = _me.rotation.y
		_me.net_light = true
		_me.net_filming = _me.camcorder.filming
		_me.net_raise = _me.camcorder.raise
		if there and m != Entity.Mode.RETREAT and not _entity.on_ceiling and _entity._tell <= 0.0 and Vector2(off.x, off.z).length() < Tuning.ENTITY_KILL_RANGE and absf(off.y) < 1.2 \
				or _entity.state == Entity.State.FEEDING:
			caught += 1
			print("SOLO %5.1fs CAUGHT by %s" % [t, name_of])
			_entity.resume()
			_entity._far_from_everyone()
			last = _entity.mode
			since = 0.0
	flanks.sort()
	print("SOLO done t=%.0f starts=%s head_on=%d short_flanks=%d flanks=%s necks=%d finds=%d flashes=%d caught=%d modes=%s" % [t, starts, head_on, short,
			flanks.map(func(f: float) -> String: return "%.1f" % f), necks, finds, flashes, caught, times])
	get_tree().quit()


func _turn_to(off: Vector3, dt: float) -> void:
	_me.rotation.y = rotate_toward(_me.rotation.y, atan2(-off.x, -off.z), TURN * dt)


func _walk(dt: float, pace: float) -> void:
	if _wait > 0.0:
		_wait -= dt
		_me.rotation.y += sin(_wait * 2.0) * dt * 1.5  # a look round
		return
	if _path.is_empty():
		var here := _level.nearest_walkable(_level.cell_of(_me.global_position))
		var dist := _level.layout.distances(here)
		var options := dist.keys().filter(func(c: Vector3i) -> bool: return int(dist[c]) >= 6 and int(dist[c]) <= 16)
		if options.is_empty():
			return
		_path = _level.path(here, options[_rng.randi() % options.size()])
		_wait = _rng.randf_range(0.5, 3.0)
		return
	var door := _level.door_at(_path[0])
	if door and door.blocks():
		if door.ready_to_move() and not door.is_open:
			door.set_open.rpc(true, false, door.swing_from(_me.global_position))
		return
	var next := _level.center(_path[0])
	var to := next - _me.global_position
	if Vector2(to.x, to.z).length() > 0.01:
		_turn_to(to, dt)
	_me.global_position = _me.global_position.move_toward(next, pace * dt)
	if _me.global_position.distance_to(next) < 0.01:
		_path.pop_front()
