class_name SchoolTest
extends Node
## Dev: the third night (the school, El Castigado, the Cara B). Checks its
## rules headless, or takes a tour of screenshots:
##   godot --headless --path game -- --school --smoke
##   godot --path game -- --school --shots <absolute dir> [--only <part of a name>]
##   godot --fixed-fps 20 ... --shots <dir> --reel [--only wall|lurk|scream|run|pound|grab]  (him moving, frame by frame)
## Lines as SmokeTest's ("SMOKE ok ..." / "SMOKE FAIL ...").

var _fails := 0
var main: Node
var player: Player
var boy: Castigado
var run: Run
var level: Level
var _only := ""


func run_test(p_main: Node, shots_dir: String) -> void:
	main = p_main
	player = main.player
	boy = main.entity as Castigado
	run = main.run
	level = run.level
	await get_tree().physics_frame
	var args := OS.get_cmdline_user_args()
	if args.has("--only"):
		_only = args[args.find("--only") + 1]
	if shots_dir != "":
		if args.has("--reel"):
			await _reel(shots_dir)
			get_tree().quit()
			return
		await _tour(shots_dir)
		get_tree().quit()
		return
	if args.has("--soak"):
		await _soak()
		get_tree().quit()
		return
	_check_generation()
	_check_build()
	await _check_boy()
	await _check_cara_b()
	print("SMOKE done, %d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)


# --- the rules ----------------------------------------------------------------------

func _check_generation() -> void:
	var bad := PackedStringArray()
	var count := 0
	for tapes: int in [5, 8, 12]:
		for s in range(1, 7):
			count += 1
			var L := SchoolGenerator.generate(s, tapes)
			var problems := L.validate()
			var reach := L.distances(L.find_all("P")[0], "U")
			var there := L.find_all("T").filter(func(t: Vector3i) -> bool: return reach.has(t)).size()
			if there < tapes + 1:
				problems.append("%d tapes reachable" % there)
			var e: Vector3i = L.find_all("E")[0]
			if L.room_type_at(e) != "classroom":
				problems.append("he starts in the %s" % L.room_type_at(e))
			# The ring: somebody chased is never at the end of a corridor.
			var ends := 0
			for z in L.depth:
				for x in L.width:
					var c := Vector3i(x, 0, z)
					if L.is_walkable(c) and L.room_type_at(c) == "hall" and L.neighbours(c).size() <= 1:
						ends += 1
			if ends > 2:
				problems.append("%d dead ends in the corridors" % ends)
			if not problems.is_empty():
				bad.append("seed %d tapes %d: %s" % [s, tapes, ", ".join(problems)])
	_check("generated schools are sound (%d)" % count, bad.is_empty(), "; ".join(bad.slice(0, 4)))


func _check_build() -> void:
	var lit := level.lamps.filter(func(l: FlickerLight) -> bool: return not l.dead).size()
	_check("built: %d blackboards, %d lamps (%d lit), %d hiding places, %d doors, %d windows" % [level.boards.size(), level.lamps.size(), lit,
			level.hide_spots.size(), level.doors.size(), level.windows.size()], level.boards.size() >= 1 and lit >= 3 and level.hide_spots.size() >= 2 and level.doors.size() >= 6, "")
	# The start he gives is time to get to one that is not in the room
	# you are in (nor, in a corridor, in sight).
	var steps: Array[int] = []
	for z in level.depth:
		for x in level.width:
			var c := Vector3i(x, 0, z)
			if not level.is_walkable(c) or level.layout.room_at(c) < 0:
				continue
			var dist := level.layout.distances(c, "U")
			var best := 999
			for s in level.hide_spots:
				if int(dist.get(s.access, 999)) < best and not boy.in_sight(s, level.center(c)):
					best = dist[s.access]
			steps.append(best)
	steps.sort()
	var reach := int((Castigado.SCREAM_TIME - 1.0) * Tuning.SPRINT_SPEED / Level.CELL)
	var ok := steps.filter(func(n: int) -> bool: return n <= reach).size()
	_check("a hiding place in another room within the start he gives: %d%% of the school (half %d steps, nine in ten %d, reach %d)" % [ok * 100 / steps.size(), steps[steps.size() / 2],
			steps[steps.size() * 9 / 10], reach], ok >= steps.size() * 0.9, "")
	var space := level.get_world_3d().direct_space_state
	var missing := PackedStringArray()
	for z in level.depth:
		for x in level.width:
			var c := Vector3i(x, 0, z)
			var ch := level.char_at(c)
			if not HouseLayout.FURNITURE_CHARS.contains(ch) or ch == "r":
				continue
			var p := level.center(c)
			var hit := false
			for off: Vector3 in [Vector3.ZERO, Vector3(0.3, 0, 0), Vector3(-0.3, 0, 0), Vector3(0, 0, 0.3), Vector3(0, 0, -0.3)]:
				var q := PhysicsRayQueryParameters3D.create(p + off + Vector3(0, 2.5, 0), p + off + Vector3(0, 0.05, 0), Tuning.LAYER_WORLD | Tuning.LAYER_BOARDS)
				hit = hit or not space.intersect_ray(q).is_empty()
			if not hit:
				missing.append("%s@%d,%d" % [ch, x, z])
	_check("furniture has collision (%d without)" % missing.size(), missing.size() <= 2, " ".join(missing.slice(0, 8)))


## In front of the player: `n` cells of clear corridor, him at the end.
func _corridor(n: int) -> Array:
	var line := level.find_line(n)
	var start: Vector3i = line[0]
	var dir: Vector2i = line[1]
	return [level.center(start), level.center(start + Vector3i(dir.x * (n - 1), 0, dir.y * (n - 1))), atan2(-dir.x, -dir.y)]


## A stalk already on, him at `at`, `n` steps in, nothing due for a while.
func _stalking(at: Vector3, n := 1) -> void:
	boy.state = Entity.State.STALKING
	boy.target = player
	boy.target_id = player.peer_id
	boy._go_phase(Castigado.Phase.STALK, Entity.Mode.STALK, "prueba")
	boy.step_n = n
	boy._next_step = 99.0
	boy._framed = 0.0
	boy._blind = false
	boy._relay_in = 0.0
	boy._door_t = 0.0
	boy._flash_immune = 0.0
	boy._immune.clear()
	boy._eyes.clear()
	boy.global_position = at
	boy.net_pos = at
	boy._face_to(player.global_position)


func _check_boy() -> void:
	var lay := _corridor(8)
	var here: Vector3 = lay[0]
	var there: Vector3 = lay[1]
	var face: float = lay[2]
	player.net_god = true
	var tapes := get_tree().get_nodes_in_group("pickups").filter(func(p: Node) -> bool: return (p as Pickup).kind == Pickup.Kind.TAPE)
	var cell := level.cell_of(boy.global_position)
	_check("he stands in the corner of a classroom, his face to the wall", boy.state == Entity.State.DORMANT and level.layout.room_type_at(cell) == "classroom"
			and level.char_at(cell + Vector3i(roundi(boy._facing.x), 0, roundi(boy._facing.z))) == "#", "%s %s" % [level.layout.room_type_at(cell), boy._facing])
	await _check_heed(cell)
	# Before the first tape, his back is only a back.
	var words: Array[String] = []
	run.message.connect(func(t: String) -> void: words.append(t))
	run.objective.connect(func(t: String, _l: String, _r: String) -> void: words.append(t))
	run._request_pickup(String((tapes[0] as Pickup).name))
	await get_tree().physics_frame
	_check("the first tape wakes him, still at his wall", boy.state == Entity.State.STALKING and boy.phase == Castigado.Phase.WALL, Castigado.Phase.keys()[boy.phase])

	_check("...and nothing on screen says so", words.is_empty(), "; ".join(words))
	_check("no words on the blackboards: a drawing each", level.boards.size() > 0 and range(level.boards.size()).all(func(i: int) -> bool: return level.get_node("Chalk%d" % i) is MeshInstance3D), "")

	# At your back, nearer each time, never where you are looking.
	player.global_position = there  # (looking on, the corridor behind)
	player.set_view(face)
	player.light_on = true
	boy._calm = 0.0
	await _wait(0.2)
	var ok := boy.phase == Castigado.Phase.STALK and boy.target == player
	var gaps := PackedStringArray()
	var seen_there := false
	var last := INF
	for i in 5:
		var was := boy.step_n
		if was >= 4:
			break
		boy._next_step = 0.0
		for k in 90:
			await get_tree().physics_frame
			if boy.step_n > was:
				break
		var d := boy.global_position.distance_to(player.global_position)
		gaps.append("%.1f" % d)
		seen_there = seen_there or boy._eyes_on(player)
		ok = ok and boy.step_n > was and d <= last + 3.0
		last = d
	_check("he is at your back, nearer each time (%s m), never in front" % " ".join(gaps), ok and not seen_there and last < 5.0, "step=%d seen=%s phase=%s" % [boy.step_n, seen_there, Castigado.Phase.keys()[boy.phase]])

	# Framed: he turns round and is gone; you come to no harm.
	player.global_position = here
	player.set_view(face)
	_stalking(there)
	player.camcorder.force_held = true
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.15)
	var early := boy.phase
	await _wait(Castigado.FRAME_TIME + 0.25)
	var turned := boy.phase == Castigado.Phase.TURN
	await _wait(Castigado.TURN_TIME + 0.3)
	_check("with the camcorder: he turns round and goes away", early == Castigado.Phase.STALK and turned and boy.phase == Castigado.Phase.WALL
			and boy.global_position.distance_to(player.global_position) > 5.0, "early=%s turned=%s now=%s d=%.1f framed=%.2f" % [Castigado.Phase.keys()[early], turned,
			Castigado.Phase.keys()[boy.phase], boy.global_position.distance_to(player.global_position), boy._framed])
	player.camcorder.force_held = false
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.3)

	# With your eyes: the scream, then he comes, faster than you can run.
	_stalking(there)
	await _wait(Castigado.LOOK_TIME + 0.2)
	var screamed := boy.phase == Castigado.Phase.SCREAM
	# The start: neither the flash nor the camcorder does anything to him.
	player.set_view(face)
	var hit := boy.flash_hits(player)
	player.camcorder.force_held = true
	await _wait(Castigado.SCREAM_TIME - 0.8)
	var start := boy.phase == Castigado.Phase.SCREAM and boy._stamps >= CastigadoAnim.STAMPS.size() - 3
	for i in 90:
		if boy.phase == Castigado.Phase.CHASE:
			break
		await get_tree().physics_frame
	await _wait(0.1)
	var from := boy.global_position
	var clock := boy._left
	await _wait(0.3)
	var v := boy.global_position.distance_to(from) / maxf(0.01, clock - boy._left)
	# (The Visita after you: with the same tapes, and furious.)
	var hers := (Tuning.ENTITY_SPEED + Tuning.ENTITY_SPEED_PER_TAPE * boy.tapes) * Tuning.CHASE_SPEED_MULT * Tuning.FURY_SPEED_MULT
	_check("with your own eyes: he screams, stamps for %.0f s, and runs at you (%.1f m/s; the Visita, %.1f)" % [Castigado.SCREAM_TIME, v, hers],
			screamed and start and boy.phase == Castigado.Phase.CHASE and v > hers + 1.0 and v < 10.0, "screamed=%s start=%s phase=%s" % [screamed, start, Castigado.Phase.keys()[boy.phase]])
	var top := (Tuning.ENTITY_SPEED + Tuning.ENTITY_SPEED_PER_TAPE * 5.0) * Tuning.CHASE_SPEED_MULT * Tuning.FURY_SPEED_MULT * Tuning.RAGE_SPEED_MULT
	_check("...faster than her at her worst too", Castigado.RUN_SPEED + Castigado.SPEED_PER_TAPE * 5.0 + Castigado.SPEED_RAGE > top, "hers=%.1f" % top)
	boy.set_physics_process(false)
	boy.global_position = here + (there - here).normalized() * 2.6
	hit = hit or boy.flash_hits(player)
	boy.flash_missed(player)
	boy.set_physics_process(true)
	boy.global_position = there
	boy.net_pos = there
	await _wait(0.4)
	_check("furious, neither the flash nor the camcorder does anything to him", not hit and player.camcorder.filming and boy.phase == Castigado.Phase.CHASE,
			"hit=%s filming=%s phase=%s" % [hit, player.camcorder.filming, Castigado.Phase.keys()[boy.phase]])
	player.camcorder.force_held = false

	await _check_door()
	await _check_hiding()
	await _check_relay(here, there, face)


## Looked at against his wall, his head comes round; filmed, back it goes.
func _check_heed(cell: Vector3i) -> void:
	player.global_position = level.center(_facing_cell(cell, 3))
	player.light_on = true
	var to := boy.global_position + Vector3.UP * 1.7 - (player.global_position + Vector3.UP * Player.EYE_HEIGHT)
	player.set_view(atan2(-to.x, -to.z), atan2(to.y, Vector2(to.x, to.z).length()))
	await _wait(Castigado.HEED_AFTER + Castigado.HEED_EVERY * Castigado.HEED_CLICKS + 0.6)
	var round_ := boy.heed_id == player.peer_id and boy._rig.heed > 0.9
	player.camcorder.force_held = true
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.6)
	_check("looked at from behind his head comes round to you; the camcorder sends it back", round_ and boy.heed_id == 0 and boy._rig.heed < 0.05
			and boy.state == Entity.State.DORMANT, "round=%s heed=%.2f id=%d d=%.1f" % [round_, boy._rig.heed, boy.heed_id, boy.global_position.distance_to(player.global_position)])
	player.camcorder.force_held = false
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.1)


## A door shut in his face costs him; not for ever.
func _check_door() -> void:
	var door: Door = null
	for d in level.doors:
		if level.char_at(d.cell) == "D":
			door = d
			break
	if door == null:
		_check("a door holds him a moment", false, "no doors")
		return
	var axis := Vector3i(door.axis.x, 0, door.axis.y)
	player.global_position = level.center(door.cell + axis * 2) if level.is_walkable(door.cell + axis * 2) else level.center(door.cell + axis)
	if door.is_open:
		door.set_open(false)
	await _wait(1.2)
	_stalking(level.center(door.cell - axis))
	boy._run()
	await _wait(0.6)
	var beating := boy.pounding and not door.is_open
	var t := 0.6
	while not door.is_open and t < 4.0:
		await _wait(0.1)
		t += 0.1
	_check("a shut door holds him %.1f s, then he has it down" % t, beating and door.is_open and t >= Castigado.DOOR_TIME - 0.2 and t < 3.0, "beating=%s open=%s" % [beating, door.is_open])


## Hidden when he sets off, in another room: he looks for you and gives up.
## In his room, or too late, he pulls you out.
func _check_hiding() -> void:
	var spot: HideSpot = level.hide_spots.filter(func(h: HideSpot) -> bool: return level.layout.room_type_at(h.access) != "hall")[0]
	var got := [false]
	var on := func(_p: Player) -> void: got[0] = true
	boy.caught.connect(on)
	var room := level.layout.room_at(spot.access)
	var around := level.layout.distances(spot.access, "U")
	var near := Vector3i.ZERO  # in the same room
	var far := Vector3i.ZERO  # in another
	for k: Vector3i in around:
		if level.char_at(k) in ["D", "U", "X"] or not level.is_walkable(k):
			continue
		if int(around[k]) >= 2 and level.layout.room_at(k) == room:
			near = k
		if int(around[k]) in range(7, 13) and level.layout.room_at(k) != room:
			far = k
	for case: Array in [["hidden in time in another room, he does not find you", far, true, false], ["hidden in the room he is in, he pulls you out", near, true, true],
			["hidden once he has set off, he pulls you out", far, false, true]]:
		got[0] = false
		player.global_position = level.center(spot.access)
		await get_tree().physics_frame
		if case[2]:
			player.hide_in(spot)
		_stalking(level.center(case[1]))
		boy._run()
		await get_tree().physics_frame
		player.hide_in(spot)
		var nearest := INF
		var t := 0.0
		while t < Castigado.SEARCH_TIME + 2.0 and not got[0] and boy.phase == Castigado.Phase.CHASE:
			await _wait(0.1)
			t += 0.1
			nearest = minf(nearest, boy.global_position.distance_to(player.global_position))
		_check("%s (%.1f s, %.1f m)" % [case[0], t, nearest], got[0] == case[3] and nearest < 6.0, "caught=%s phase=%s" % [got[0], Castigado.Phase.keys()[boy.phase]])
		player.leave_hide()
	# Out too soon, he has you again.
	player.hide_in(spot)
	_stalking(level.center(far))
	boy._run()
	await _wait(0.3)
	var lost := boy._blind
	player.leave_hide()
	await _wait(0.2)
	_check("out of it while he is about, he is after you again", lost and not boy._blind and boy.target == player and boy.target_id == player.peer_id, "lost=%s" % lost)
	boy.caught.disconnect(on)
	boy._wall("prueba", 99.0, true)
	await _wait(0.1)
	_check("...and let go, he is against a wall far away", boy.phase == Castigado.Phase.WALL and boy.global_position.distance_to(player.global_position) > 6.0,
			"d=%.1f" % boy.global_position.distance_to(player.global_position))


## A friend who looks at him takes him off you.
func _check_relay(here: Vector3, there: Vector3, face: float) -> void:
	var name_ := run.spawn_bot()
	var friend: Player = null
	for p: Player in run.players.values():
		if p != player:
			friend = p
	if friend == null:
		_check("a friend can take him off you", false, "no bot (%s)" % name_)
		return
	friend.set_physics_process(false)
	friend.set_process(false)
	var brain := friend.get_node_or_null("CrewBot")
	if brain:
		brain.process_mode = Node.PROCESS_MODE_DISABLED
	friend.net_god = true
	friend.global_position = here
	friend.net_pos = here
	friend.set_view(face)  # (no frame of its own will turn it)
	friend.net_yaw = face
	friend.net_pitch = 0.0
	friend.net_raise = 0.0
	friend.net_light = true
	player.global_position = there
	player.set_view(face)  # (his back to them both)
	var mid := here.lerp(there, 0.6)
	_stalking(mid)
	boy._run()
	boy._relay_in = 0.0
	for i in 12:
		boy.global_position = mid
		boy._left = 9.0
		await get_tree().physics_frame
		if boy.target == friend:
			break
		await _wait(0.05)
	_check("a friend who looks at him takes him off you", boy.target == friend, "target=%s eyes=%s phase=%s" % [boy.target.display_name if boy.target else "", boy._eyes.values(), Castigado.Phase.keys()[boy.phase]])
	boy._wall("prueba", 99.0, true)
	friend.net_god = false


func _check_cara_b() -> void:
	player.net_god = false
	player.global_position = _corridor(6)[0]
	_stalking(player.global_position + Vector3(0.5, 0, 0))
	run._on_caught(player)
	await _wait(Tuning.SCREAMER_TIME + 0.5)
	var place: CaraB = run.cara_b.get(player.peer_id)
	_check("caught: not dead, dragged to the Cara B", player.alive and player.away and place != null and place.player == player
			and player.global_position.distance_to(place.global_position) < 8.0 and run.phase == Run.Phase.PLAYING, "alive=%s away=%s" % [player.alive, player.away])
	if place == null:
		return
	_check("he leaves whoever is in there alone", not player in boy._here(), "")
	# The floor: only the chalk holds.
	var wrong := Vector2i(-1, -1)
	for row in CaraB.ROWS:
		for col in CaraB.COLS:
			if wrong.x < 0 and not place.is_safe(Vector2i(col, row)):
				wrong = Vector2i(col, row)
	var row_ok := range(CaraB.ROWS).all(func(r: int) -> bool: return range(CaraB.COLS).any(func(c: int) -> bool: return place.is_safe(Vector2i(c, r))))
	var before := place.ink
	player.global_position = place.to_global(place._tile_at(wrong) + Vector3.UP * 0.15)
	await _wait(1.6)
	var back := place.to_local(player.global_position)
	_check("a tile without chalk goes through: back to the start, more ink", place._tiles[wrong].gone and back.z > CaraB.TILES_Z and place.ink > before + 0.1 and row_ok,
			"at=%s ink=%.2f->%.2f" % [back, before, place.ink])
	for c: Vector2i in place._safe:
		player.global_position = place.to_global(place._tile_at(c) + Vector3.UP * 0.12)
		await get_tree().physics_frame
		await get_tree().physics_frame
	_check("the chalk tiles hold all the way across", place._safe.keys().all(func(c: Vector2i) -> bool: return not place._tiles[c].gone) and not place._busy, "")
	# The lamps.
	player.global_position = place.to_global(Vector3(0, 0.05, CaraB.HALL_Z - 8.0))
	player.set_view(0.0)
	await get_tree().physics_frame
	for lamp in place._lamps:
		lamp.look_at(player.camera.global_position)
	var lit := place.lit_by_lamp(player.camera.global_position)
	place.set_process(false)
	for lamp in place._lamps:
		lamp.look_at(player.camera.global_position)
	await _wait(1.2)
	place.set_process(true)
	back = place.to_local(player.global_position)
	_check("in the light of the lamps: seen, back to the start", lit and back.z > CaraB.HALL_Z - 1.6 and back.z < CaraB.HALL_Z + 0.5, "lit=%s at=%s" % [lit, back])
	_check("crouched behind the boxes the lamps do not see you", _covered(place), "")
	# The doors: a wrong one, then the right one.
	player.global_position = place.to_global(Vector3(0, 0.05, CaraB.DOORS_Z - 2.0))
	await _wait(0.2)
	before = place.ink
	var other: CaraB.BDoor = null
	for d in place._doors:
		if not d.home:
			other = d
	other.use()
	await _wait(1.4)
	_check("a wrong door: more ink, and they change places", place.ink > before + 0.1 and place.trap == 3 and not place.finished, "ink=%.2f->%.2f" % [before, place.ink])
	run._drag_since[player.peer_id] = run.time - 30.0
	place.home_door().use()
	await _wait(0.3)
	_check("the door your tape sounds behind takes you back to the school", player.alive and not player.away and player.wade == 1.0
			and level.is_walkable(level.cell_of(player.global_position)) and not run.cara_b.has(player.peer_id) and boy._immune.has(player), "at=%s" % player.global_position)

	# The second time the ink is quicker; over your head, you stay.
	run._on_caught(player)
	await _wait(Tuning.SCREAMER_TIME + 0.5)
	place = run.cara_b.get(player.peer_id)
	_check("dragged again, the ink comes up faster", place != null and place.rate > CaraB.INK_RATE * 1.1, "")
	var friend_gone := false
	for p: Player in run.players.values():
		if p != player:
			p.alive = false  # (the last one standing)
			friend_gone = true
	place.ink = 2.2
	await _wait(CaraB.AIR * 0.5)
	var holding := player.alive and place.is_under()
	await _wait(CaraB.AIR * 0.5 + 0.6)
	_check("under the ink you hold your breath, and then you stay there", holding and not player.alive, "holding=%s alive=%s air=%.1f" % [holding, player.alive, place.air if is_instance_valid(place) else -1.0])
	await _wait(3.2)
	_check("nobody left in the school: the night is lost", run.phase == Run.Phase.CAUGHT, "phase=%d friend=%s" % [run.phase, friend_gone])


## Somewhere right behind each row of boxes a crouched player is safe from
## both lamps wherever they point.
func _covered(place: CaraB) -> bool:
	var space := place.get_world_3d().direct_space_state
	var found := 0
	for child in place.get_children():
		if not child is StaticBody3D or not is_equal_approx((child as Node3D).position.y, 0.585):
			continue
		var c := (child as Node3D).global_position
		var safe := false
		for dx: float in [-0.5, 0.0, 0.5]:
			var hidden := true
			for lamp in place._lamps:
				for h: float in [0.15, Tuning.CROUCH_EYE, 0.55]:
					var q := PhysicsRayQueryParameters3D.create(lamp.global_position, Vector3(c.x + dx, place.global_position.y + h, c.z + 0.75), Tuning.LAYER_WORLD)
					hidden = hidden and not space.intersect_ray(q).is_empty()
			safe = safe or hidden
		found += int(safe)
	return found >= 5


## Four minutes of the night at speed, walking from tape to tape without ever
## raising the camera nor looking at him: what he does to somebody who ignores
## him, and that he is never stuck.
func _soak() -> void:
	Engine.time_scale = 4.0
	player.net_god = true
	var log := {"steps": 0, "screams": 0, "catches": 0, "none": 0.0}
	boy.caught.connect(func(_p: Player) -> void: log.catches += 1)
	var tapes := get_tree().get_nodes_in_group("pickups").filter(func(p: Node) -> bool: return (p as Pickup).kind == Pickup.Kind.TAPE)
	run._request_pickup(String((tapes[0] as Pickup).name))
	var cells: Array = level.layout.distances(level.nearest_walkable(level.cell_of(boy.global_position)), "U").keys().filter(func(c: Vector3i) -> bool: return level.is_walkable(c))
	var rng := RandomNumberGenerator.new()
	rng.seed = run.run_seed
	var at := level.nearest_walkable(level.cell_of(player.global_position))
	var route: Array[Vector3i] = []
	var step := boy.step_n
	var phase := boy.phase
	var was := boy.global_position
	var idle := 0.0
	var worst := 0.0
	var t := 0.0
	while t < 240.0:
		if route.is_empty():
			route = level.layout.path(at, cells[rng.randi() % cells.size()])
		if not route.is_empty():
			var next: Vector3i = route.pop_front()
			var way := level.center(next) - level.center(at)
			if way.length() > 0.1:
				player.set_view(atan2(-way.x, -way.z))
			at = next
			player.global_position = level.center(at)
		await _wait(0.45)
		t += 0.45
		if boy.global_position.distance_to(was) > 1.0:
			was = boy.global_position  # (at the shoulder of somebody who never stops)
			idle = 0.0
		if boy.step_n != step or boy.phase != phase:
			log.steps += int(boy.step_n > step)
			log.screams += int(boy.phase == Castigado.Phase.SCREAM and phase != Castigado.Phase.SCREAM)
			step = boy.step_n
			phase = boy.phase
			idle = 0.0
		idle += 0.45
		worst = maxf(worst, idle)
	Engine.time_scale = 1.0
	_check("soak seed %d: %d steps, %d screams, %d catches in %d s; at most %.0f s without moving" % [run.run_seed, log.steps, log.screams, log.catches, int(t), worst],
			log.catches + log.screams >= 2 and worst < 45.0, "")


# --- pictures ------------------------------------------------------------------------------

func _tour(dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir)
	boy.set_physics_process(false)
	player.light_on = true
	await _wait(1.0)
	for i in level.boards.size():
		await _look(level.boards[i] * Vector3(1, 0, 1) + level.board_faces[i] * 2.0, level.boards[i], dir, "c_board%d" % i)
	for t: String in ["classroom", "gym", "canteen", "library", "staff", "office", "restroom", "storage", "hall"]:
		await _room_shot(t, dir, "c_" + t)
	var home := boy.global_position
	if _wants("c_dormant"):
		await _look(level.center(_facing_cell(level.cell_of(home), 3)), home + Vector3.UP * 1.5, dir, "c_dormant")
	if _wants("c_heed"):
		boy._rig.heed = 0.0
		boy.set_physics_process(true)
		var from := level.center(_facing_cell(level.cell_of(home), 3))
		await _look(from, home + Vector3.UP * 1.6, dir, "c_heed0")
		await _wait(3.0)
		await _shot(dir, "c_heed1")
		boy.set_process(false)
		player.global_position = from.lerp(home, 0.45)
		await _wait(0.2)
		await _shot(dir, "c_heed2")
		boy.set_process(true)
		boy.set_physics_process(false)
		boy.heed_id = 0
	var lay := _corridor(8)
	var here: Vector3 = lay[0]
	var way: Vector3 = ((lay[1] as Vector3) - here).normalized()
	boy.state = Entity.State.STALKING
	boy.set_process(false)
	for k: int in CastigadoModel.Pose.values():
		var shot := "c_pose_%s" % (CastigadoModel.Pose.keys()[k] as String).to_lower()
		if not _wants(shot):
			continue
		var at := here + way * (2.2 if k in [CastigadoModel.Pose.SCREAM, CastigadoModel.Pose.LUNGE] else 3.6)
		boy.global_position = at
		boy._rig.rotation.y = atan2(way.x, way.z) + (PI if k == CastigadoModel.Pose.WALL else 0.0)
		boy._rig.watch = here + Vector3.UP * Player.EYE_HEIGHT
		boy._rig.settle(k, 5.0 if k == CastigadoModel.Pose.RUN else 0.0, 1.0)
		await _look(here, at + Vector3.UP * 1.5, dir, shot)
	if _wants("c_on_camera"):
		player.camcorder.force_held = true
		boy.global_position = here + way * 5.0
		boy._rig.rotation.y = atan2(way.x, way.z)
		boy._rig.settle(CastigadoModel.Pose.LURK, 0.0, 1.5)
		await _look(here, boy.global_position + Vector3.UP * 1.5, dir, "c_on_camera")
		player.camcorder.force_held = false
		await _wait(0.5)
	boy.set_process(true)
	if _wants("c_screamer"):
		run._screamer(player)
		await _wait(EntityAnim.GRAB_SLAM + 0.16)
		await _shot(dir, "c_screamer")
		await _wait(Tuning.SCREAMER_TIME)
	boy.state = Entity.State.DORMANT
	boy.global_position = home
	if not _wants("b_"):
		return
	run._dragged(player.peer_id)
	await _wait(Tuning.SCREAMER_TIME + 0.6)
	var place: CaraB = run.cara_b[player.peer_id]
	place.rate = 0.0
	place.black = 0.0
	await _wait(1.0)
	await _shot(dir, "b_corner")
	await _look(place.to_global(Vector3(0, 0, 0.9)), place.to_global(Vector3(0, 1.0, -4.0)), dir, "b_monitor")
	await _look(place.to_global(Vector3(0, 0, -0.35)), place._feed_at, dir, "b_monitor2")
	place.set_physics_process(false)
	await _look(place.to_global(Vector3(0, 0, -0.9)), place.to_global(Vector3(0, 0, -6.0)), dir, "b_tiles")
	player.camcorder.force_held = true
	await _wait(0.5)
	await _look(place.to_global(Vector3(0, 0, -0.9)), place.to_global(Vector3(0, 0, -6.0)), dir, "b_tiles_camera")
	player.camcorder.force_held = false
	place.ink = 0.25
	await _wait(0.5)
	await _look(place.to_global(Vector3(-1.0, 0, CaraB.HALL_Z - 1.0)), place.to_global(Vector3(0, 1.2, CaraB.DOORS_Z)), dir, "b_hall")
	await _look(place.to_global(Vector3(1.5, 0, CaraB.HALL_Z - 5.4)), place.to_global(Vector3(-3.7, 1.0, CaraB.HALL_Z - 7.4)), dir, "b_others")
	place.ink = 0.45
	await _look(place.to_global(Vector3(0, 0, CaraB.DOORS_Z - 0.8)), place.to_global(Vector3(0, 1.1, CaraB.END_Z)), dir, "b_doors")


## Him moving in a corridor, by the light of the torch, a frame at a time (run
## it with --fixed-fps 20): [name, pose, seconds, metres a second, how far he is].
const REEL := [["wall", CastigadoModel.Pose.WALL, 3.5, 0.0, 2.6], ["lurk", CastigadoModel.Pose.LURK, 4.0, 0.0, 2.3], ["scream", CastigadoModel.Pose.SCREAM, Castigado.SCREAM_TIME, 0.0, 2.6],
		["run", CastigadoModel.Pose.RUN, 1.7, 5.7, 10.5], ["pound", CastigadoModel.Pose.POUND, 2.0, 0.0, 2.4]]

func _reel(dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir)
	boy.set_physics_process(false)
	boy.set_process(false)
	boy.state = Entity.State.STALKING
	player.light_on = true
	var lay := _corridor(12)
	var here: Vector3 = lay[0]
	var way: Vector3 = ((lay[1] as Vector3) - here).normalized()
	var rig: Node3D = boy._rig
	for part: Array in REEL:
		if not _wants(part[0]):
			continue
		var from_him: bool = part[0] == "wall" or part[0] == "pound"
		player.global_position = here
		player.set_view(atan2(-way.x, -way.z), -0.02)
		boy.global_position = here + way * float(part[4])
		rig.rotation.y = atan2(way.x, way.z) + (2.5 if from_him else 0.0)
		if "watch" in rig:
			rig.set("watch", player.camera.global_position)
			rig.set("near", 0.6 if part[0] == "lurk" else 0.0)
		rig.set("_t", 0.3)
		for i in 24:  # (settled before the first frame)
			rig.call("drive", CastigadoModel.Pose.LURK if part[0] in ["scream", "run"] else part[1], 0.0, 0.05)
			await get_tree().process_frame
		for i in int(part[2] * 20.0):
			boy.global_position -= way * float(part[3]) * 0.05
			rig.call("drive", part[1], part[3], 0.05)
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_jpg(dir.path_join("%s_%03d.jpg" % [part[0], i]), 0.92)
	if _wants("grab"):
		boy.set_process(true)
		boy.look = CastigadoModel.Pose.LUNGE
		run._screamer(player)
		for i in int(Tuning.SCREAMER_TIME * 20.0):
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_jpg(dir.path_join("grab_%03d.jpg" % i), 0.92)


func _wants(shot_name: String) -> bool:
	return _only == "" or shot_name.contains(_only) or _only.contains(shot_name)


func _facing_cell(c: Vector3i, n: int) -> Vector3i:
	var dist := level.layout.distances(c, "UD")
	var best := c
	for k: Vector3i in dist:
		if int(dist[k]) <= n + 1 and level.center(k).distance_to(level.center(c)) > level.center(best).distance_to(level.center(c)) \
				and boy._clear(level.get_world_3d().direct_space_state, level.center(k) + Vector3.UP * 1.5, level.center(c) + Vector3.UP * 1.5):
			best = k
	return best


func _room_shot(type: String, dir: String, shot_name: String) -> void:
	if not _wants(shot_name):
		return
	for r: Dictionary in level.layout.rooms:
		if r.type != type:
			continue
		var rect: Rect2i = r.rect
		var mid := Vector3(rect.position.x + rect.size.x * 0.5, 0, rect.position.y + rect.size.y * 0.5)
		var best := Vector3i(-1, -1, -1)
		for z in range(rect.position.y, rect.end.y):
			for x in range(rect.position.x, rect.end.x):
				var c := Vector3i(x, 0, z)
				if level.is_walkable(c) and (best.x < 0 or level.center(c).distance_to(mid) > level.center(best).distance_to(mid)):
					best = c
		if best.x >= 0:
			if type == "hall":
				var lay := _corridor(10)
				await _look(lay[0], (lay[1] as Vector3) + Vector3.UP * 1.2, dir, shot_name)
			else:
				await _look(level.center(best), mid + Vector3.UP * 0.9, dir, shot_name)
		return


func _look(from: Vector3, at: Vector3, dir: String, shot_name: String) -> void:
	player.global_position = from
	var to := at - (from + Vector3.UP * Player.EYE_HEIGHT)
	player.set_view(atan2(-to.x, -to.z), atan2(to.y, Vector2(to.x, to.z).length()))
	await _wait(0.7)
	await _shot(dir, shot_name)


func _shot(dir: String, shot_name: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(dir.path_join(shot_name + ".png"))
	print("PERF %s draws=%d shadowed=%d" % [shot_name, Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), _shadowed()])


func _shadowed() -> int:
	var n := 0
	for l: Light3D in get_tree().root.find_children("*", "Light3D", true, false):
		n += int(l.is_visible_in_tree() and l.shadow_enabled and l.light_energy > 0.0 and l.global_position.distance_to(player.global_position) < 14.0)
	return n


func _check(what: String, ok: bool, detail: String) -> void:
	if ok:
		print("SMOKE ok   ", what)
	else:
		_fails += 1
		print("SMOKE FAIL ", what, " (", detail, ")")


func _wait(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout
