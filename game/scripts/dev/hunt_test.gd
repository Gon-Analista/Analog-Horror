class_name HuntTest
extends Node
## Dev: a night played by crew bots (you hidden out of the way), watching
## how La Visita hunts: how often it looks with its neck, whether its head
## finds anyone, and every moment it chases slower than it should (with why:
## on the ceiling over a door, waiting at a door, lost, ...). Prints HUNT
## lines and quits:
##   godot --headless --path game -- --bots 2 --hunt-test [--seconds 240]

var _slow_for := 0.0


func run_test(main: Node) -> void:
	var run: Run = main.run
	var entity: Entity = main.entity
	var me: Player = main.player
	var args := OS.get_cmdline_user_args()
	var length := 240.0
	if args.has("--seconds"):
		length = float(args[args.find("--seconds") + 1])
	await get_tree().create_timer(0.5).timeout
	# You: out of the way, hidden (it does not find you without a sound).
	if not run.level.hide_spots.is_empty():
		me.hide_in(run.level.hide_spots[0])
	me.net_god = true
	run._wake_entity.rpc()
	entity.cry()
	var t := 0.0
	var necks := 0
	var founds := 0
	var charges := 0
	var jumps := 0
	var was_gone := false
	var flashed_at := 0.0
	var watch_back := false
	var chase_t := 0.0
	var slow_t := 0.0
	var speeds: Array[float] = []
	var last_mode := entity.mode
	var last_phase := entity.neck_phase
	var prev := entity.global_position
	var modes := {}
	var step := 0.1
	while t < length and run.phase == Run.Phase.PLAYING:
		await get_tree().create_timer(step).timeout
		t += step
		var m := entity.mode
		if fmod(t, 10.0) < step and entity.director:
			print("HUNT %5.1fs menace %.0f of %.0f (%s, %d steps from the nearest)" % [t, entity.director.menace, Tuning.MENACE_FULL, Entity.Mode.keys()[m],
					run.players.values().filter(func(p: Player) -> bool: return p.alive and p != me).map(func(p: Player) -> int: return entity.steps_to(p.global_position)).reduce(func(a: int, b: int) -> int: return mini(a, b), 999)])
		modes[Entity.Mode.keys()[m]] = float(modes.get(Entity.Mode.keys()[m], 0.0)) + step
		if m == Entity.Mode.NECK and last_mode != Entity.Mode.NECK:
			necks += 1
			print("HUNT %5.1fs neck out (%d points, %.1f m) from %s" % [t, entity.neck_path.size(), entity._neck_len, Entity.Mode.keys()[last_mode]])
		if m == Entity.Mode.NECK and entity.neck_phase == Entity.Neck.STARE and last_phase != Entity.Neck.STARE:
			founds += 1
			print("HUNT %5.1fs its head finds %s" % [t, entity.target.display_name if entity.target else "?"])
		if entity._charge > 0.0 and m == Entity.Mode.CHASE and last_mode == Entity.Mode.NECK:
			charges += 1
		if m != last_mode:
			print("HUNT %5.1fs %s > %s  (%s)" % [t, Entity.Mode.keys()[last_mode], Entity.Mode.keys()[m], entity.events[0] if not entity.events.is_empty() else ""])
		if false and m == Entity.Mode.NECK and fmod(t, 2.0) < step * 0.5:
			print("HUNT %5.1fs   neck %s reach=%.1f/%.1f pause=%.1f t=%.1f state=%s recover=%.1f" % [t, Entity.Neck.keys()[entity.neck_phase], entity.neck_reach,
					entity._neck_len, entity._neck_pause, entity._neck_t, Entity.State.keys()[entity.state], entity._recover])
		# After a flash: how far away it comes back, and how soon it is on someone.
		if entity.gone and not was_gone:
			flashed_at = t
		if was_gone and not entity.gone:
			print("HUNT %5.1fs BACK after %.1f s gone, %.1f m from the nearest (%s)" % [t, t - flashed_at, _nearest(run, me, entity), entity.events[0] if not entity.events.is_empty() else ""])
			watch_back = true
		if watch_back and _nearest(run, me, entity) < 4.0:
			print("HUNT %5.1fs NEAR %.1f m, %.1f s after the flash (%s)" % [t, _nearest(run, me, entity), t - flashed_at, Entity.Mode.keys()[m]])
			watch_back = false
		if watch_back and t - flashed_at > 40.0:
			watch_back = false
		was_gone = entity.gone
		last_mode = m
		last_phase = entity.neck_phase
		var v := Vector2(entity.global_position.x - prev.x, entity.global_position.z - prev.z).length() / step
		# Put somewhere at once (not walked there): how near anyone?
		if entity.global_position.distance_to(prev) > 1.2:
			var near := INF
			for p: Player in run.players.values():
				if p.alive and p != me:
					near = minf(near, p.global_position.distance_to(entity.global_position))
			print("HUNT %5.1fs JUMP %.1f m -> %.1f m from the nearest (%s, %s gone=%s ceiling=%s)" % [t, entity.global_position.distance_to(prev), near,
					Entity.Mode.keys()[m], entity.events[0] if not entity.events.is_empty() else "", entity.gone, entity.on_ceiling])
			jumps += 1
		prev = entity.global_position
		# A chase where it can see who it is after, and they are not on top
		# of it: how fast does it go?
		if m == Entity.Mode.CHASE and entity.state == Entity.State.STALKING and not entity.vanishing and entity.target and entity.target.alive \
				and entity._seen.has(entity.target) and entity.global_position.distance_to(entity.target.global_position) > 2.0:
			chase_t += step
			speeds.append(v)
			if v < 2.2:
				_slow_for += step
				slow_t += step
				if _slow_for >= 0.5 and absf(_slow_for - 0.5) < step * 0.5:
					print("HUNT %5.1fs SLOW chase %.1f m/s: ceiling=%s over_door=%s path=%d lost=%s door_ahead=%s stair=%s goal_d=%.1f" % [t, v,
							entity.on_ceiling, entity._over_door, entity._path.size(), entity._lost,
							_blocked(entity),
							entity.level.stair_end_near(entity.global_position), entity._flat(entity._chase_goal - entity.global_position).length()])
			else:
				_slow_for = 0.0
		else:
			_slow_for = 0.0
	var avg := 0.0
	for s in speeds:
		avg += s
	avg /= maxf(1.0, speeds.size())
	print("HUNT done jumps=%d t=%.0f necks=%d founds=%d charges=%d chase_seen=%.1fs avg=%.2f m/s slow=%.1fs modes=%s alive=%d" % [jumps, t, necks, founds, charges,
			chase_t, avg, slow_t, modes, run.players.values().filter(func(p: Player) -> bool: return p.alive).size()])
	get_tree().quit()


func _blocked(entity: Entity) -> bool:
	if entity._path.is_empty():
		return false
	var d := entity.level.door_at(entity._path[0])
	return d != null and d.blocks()


func _nearest(run: Run, me: Player, entity: Entity) -> float:
	var near := INF
	for p: Player in run.players.values():
		if p.alive and p != me:
			near = minf(near, p.global_position.distance_to(entity.global_position))
	return near
