class_name SmokeTest
extends Node
## Dev: checks the core rules without playing and prints one line per
## check ("SMOKE ok ..." / "SMOKE FAIL ..."), then quits:
##   godot --headless --path game -- --smoke
## 0. Input reaches the 3D world.  1. Filming the entity freezes it.  2. Unfilmed, it reaches the player.
## 3. Picking up the quota opens the exit.  4. Generated houses are sound
## (many seeds and tape counts).  5. Pickups lie on the floor, never inside
## walls or furniture.  6. A body thrown by the entity lands on the floor.
## 7. It does not know where you are, hears noises, never catches through a
## wall, does not find you hidden unless you talk, and the Director sets
## ambushes where you are going.

var _fails := 0


func run_smoke(main: Node) -> void:
	var player: Player = main.player
	var entity: Entity = main.entity
	var run: Run = main.run
	await get_tree().physics_frame
	# (Its neck on its own would get in the way of the checks of its other
	# ways; _check_neck tests it.)
	entity._neck_cool = 9999.0
	if OS.get_cmdline_user_args().has("--retreat-only"):  # dev: leaving, its face, the false notice
		entity.wake()
		entity.director.menace = -9999.0  # (it does not go away on its own: _check_retreat)
		await _check_retreat(run, player, entity)
		await _check_face(run, player, entity)
		_check_false_notice(run)
		print("SMOKE done, %d failed" % _fails)
		get_tree().quit(1 if _fails > 0 else 0)
		return
	if OS.get_cmdline_user_args().has("--wits-only"):  # dev: getting round whoever waits for it
		entity.wake()
		entity.director.menace = -9999.0  # (it does not go away on its own: _check_retreat)
		await _check_wits(run, player, entity)
		print("SMOKE done, %d failed" % _fails)
		get_tree().quit(1 if _fails > 0 else 0)
		return
	if OS.get_cmdline_user_args().has("--neck-only"):  # dev: just the neck
		entity.wake()
		entity.director.menace = -9999.0  # (it does not go away on its own: _check_retreat)
		await _check_neck(run, player, entity)
		print("SMOKE done, %d failed" % _fails)
		get_tree().quit(1 if _fails > 0 else 0)
		return
	if OS.get_cmdline_user_args().has("--controls-only"):  # dev: crouching, the zoom of the camcorder
		await _check_controls(player, entity)
		print("SMOKE done, %d failed" % _fails)
		get_tree().quit(1 if _fails > 0 else 0)
		return
	await _check_controls(player, entity)
	_check_generation()
	entity.wits.cunning = false  # (it comes head on in the checks of its other ways; _check_wits)

	# Nothing on screen says what is going on (only the station does).
	var words: Array[String] = []
	run.message.connect(func(t: String) -> void: words.append(t))
	run.objective.connect(func(t: String, _l: String, _r: String) -> void: words.append(t))

	# 0. Input reaches the player inside the 3D SubViewport.
	var light_on := player.light_on
	var ev := InputEventAction.new()
	ev.action = "flashlight"
	ev.pressed = true
	Input.parse_input_event(ev)
	for i in 4:
		await get_tree().process_frame
	_check("input reaches the 3D world", player.flashlight.visible != light_on, "flashlight did not toggle (light_on %s vis %s hands %s/%s)" % [player.light_on, player.flashlight.visible, player.inventory.left, player.inventory.right])
	player.light_on = light_on

	# The hands: what is in them works; what is in the bag does not.
	var inv := player.inventory
	inv.swap("left", "right")
	player.camcorder.force_held = true
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.2)
	var films_left := player.camcorder.filming and inv.left == "camcorder"
	inv.swap("left", "bag0")
	await get_tree().process_frame
	var bag_stops := not player.camcorder.filming
	inv.swap("right", "bag1")
	await get_tree().process_frame
	var light_off := not player.flashlight.visible
	player.camcorder.force_held = false
	inv.swap("bag0", "right")
	inv.swap("bag1", "left")
	await get_tree().process_frame
	_check("inventory: the camcorder films from either hand, nothing works from the bag",
			films_left and bag_stops and light_off and inv.left == "flashlight" and inv.right == "camcorder" and player.flashlight.visible == light_on,
			"left=%s bag=%s light_off=%s hands=%s/%s" % [films_left, bag_stops, light_off, inv.left, inv.right])

	# Reading the broadcast wakes it; E again closes the broadcast.
	var screen: ReadableScreen = null
	for child in run.tv.get_children():
		if child is ReadableScreen:
			screen = child
	_check("entity sleeps until the broadcast is read", entity.state == Entity.State.DORMANT, Entity.State.keys()[entity.state])
	player.global_position = run.tv.global_position + run.tv.global_transform.basis.z * -1.2
	run._on_interact(screen)
	_check("the TV starts on the show", run.tv.state == TvBroadcast.State.SHOW and entity.state == Entity.State.DORMANT, "")
	var sat := player.seated and player.global_position.distance_to(run.tv.global_position) > 1.5
	run._on_interact(null)  # trying to get up before the end: you cannot
	_check("watching the TV you sit on the sofa and stay there", sat and player.seated and run.reading,
			"sat=%s seated=%s reading=%s" % [sat, player.seated, run.reading])
	await _wait(Tuning.TV_DISTURB_AT + 1.0)
	_check("the show starts going wrong", run.tv.disturbance() > 0.0 and run.tv.state == TvBroadcast.State.SHOW, "disturbance %.2f" % run.tv.disturbance())
	await _wait(Tuning.TV_DISTURB_TIME + TvBroadcast.INTERRUPT_TIME)
	_check("then the alert cuts in, and it waits while you read",
			run.tv.is_showing_text() and entity.state == Entity.State.DORMANT,
			"tv=%s entity=%s" % [TvBroadcast.State.keys()[run.tv.state], Entity.State.keys()[entity.state]])
	run._on_interact(null)
	await get_tree().process_frame
	await get_tree().process_frame
	_check("closing the alert wakes it, and you get up", not run.reading and not player.seated and entity.state != Entity.State.DORMANT, "")
	# Just woken: far from everyone (nobody dies the moment the broadcast
	# ends), then silent for a while.
	var woke_d := entity.global_position.distance_to(player.global_position)
	await _wait(3.0)
	_check("its cry comes once the TV is left", not entity.cry_pending and entity.sounds.any(func(s: String) -> bool: return s.ends_with("wake_cry")), str(entity.sounds))
	_check("just woken it comes in far away, and silent", entity.quiet and player.alive and woke_d > 8.0,
			"quiet=%s mode=%s d=%.1f" % [entity.quiet, Entity.Mode.keys()[entity.mode], woke_d])
	entity._grace = 0.0  # (the rest of the checks need it awake)
	entity.quiet = false
	await _check_noises(run, entity, player)
	for i in run.blackout_at():
		run._request_pickup("Tape%d" % i)
	await get_tree().process_frame
	var lit := 0
	for lamp in run.level.lamps:
		if not lamp.dead:
			lit += 1
	_check("half the tapes cut the power (lamps and TV)", run.tapes_got == run.blackout_at() and lit == 0 and not run.tv.powered,
			"tapes=%d lit=%d tv=%s" % [run.tapes_got, lit, run.tv.powered])

	await get_tree().physics_frame
	_check_pickups(run)
	# A look (the flash, the camera) goes past a dress form and under a
	# table; a body bumps into both.
	var see_through := true
	var bump := true
	var looks := run.level.get_world_3d().direct_space_state
	for ch: String in ["n", "t"]:
		for c: Vector3i in run.level.layout.find_all(ch):
			var y := 0.5 if ch == "n" else 0.4
			var a := run.level.center(c) + Vector3(-0.45, y, 0.01)  # (inside the cell: next to it may be a wall)
			var b := run.level.center(c) + Vector3(0.45, y, 0.01)
			see_through = see_through and looks.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, Tuning.LAYER_WORLD)).is_empty()
			var body_q := PhysicsRayQueryParameters3D.create(a, b, player.collision_mask)
			body_q.hit_from_inside = true
			bump = bump and not looks.intersect_ray(body_q).is_empty()
	_check("looks go past dress forms and under tables; bodies bump into them", see_through and bump, "see=%s bump=%s" % [see_through, bump])
	# The loose things on the floor (Clutter): there are some, they rest on
	# the floor, never block a look nor a body, and a walk kicks one along.
	var props: Array[RigidBody3D] = []
	for n in run.level.clutter.get_children():
		if n is RigidBody3D:
			props.append(n)
	var resting := props.all(func(b: RigidBody3D) -> bool:
		var c := run.level.cell_of(b.global_position)
		return run.level.layout.is_walkable(c) and b.global_position.y - run.level.center(c).y < 0.4 and b.global_position.y - run.level.center(c).y > -0.05)
	var free_pass := props.all(func(b: RigidBody3D) -> bool:
		return b.collision_layer == Tuning.LAYER_PROPS and (b.collision_layer & (player.collision_mask | Tuning.LAYER_WORLD)) == 0)
	var kicked := false
	if not props.is_empty():
		var thing := props[0]
		var from := thing.global_position
		var back := player.global_position
		var foot := Vector3(from.x, run.level.center(run.level.cell_of(from)).y, from.z)
		player.global_position = foot - Vector3(0.6, 0, 0)
		await get_tree().physics_frame
		for i in 12:
			player.global_position = foot + Vector3(-0.6 + i * 0.1, 0, 0)
			await get_tree().physics_frame
		for i in 30:
			await get_tree().physics_frame
		kicked = thing.global_position.distance_to(from) > 0.1
		player.global_position = back
	_check("loose things: on the floor, looks and bodies pass, a step kicks one", props.size() >= 4 and resting and free_pass and kicked,
			"things=%d resting=%s pass=%s kicked=%s" % [props.size(), resting, free_pass, kicked])
	await _check_batteries(run, player)

	# 1. The camera no longer stops it: filmed, it comes on; the flash
	# burns it and it runs off; enraged, the flash only stuns it.
	var line := run.level.find_line(6)
	var start: Vector3i = line[0]
	var dir: Vector2i = line[1]
	player.global_position = run.level.center(start)
	player.set_view(atan2(-dir.x, -dir.y))
	entity.global_position = run.level.center(start + Vector3i(dir.x * 5, 0, dir.y * 5))
	entity.wake()
	entity.director.menace = -9999.0  # (it does not go away on its own: _check_retreat)
	player.net_god = true
	player.camcorder.force_held = true
	entity._learn(player, true, true)
	entity._start_chase("test")
	await _wait(0.6)
	var before := entity.global_position
	await _wait(0.4)
	_check("filmed, it keeps coming (the camera does not stop it)", entity.global_position.distance_to(before) > 0.2,
			"moved %.2f m" % entity.global_position.distance_to(before))
	entity.global_position = run.level.center(start + Vector3i(dir.x * 4, 0, dir.y * 4))
	await get_tree().physics_frame
	var hit := entity.flash_hits(player)
	if hit:
		entity.flashed(player)
	var apart := entity.vanishing
	await _wait(Entity.VANISH_TIME + 0.3)
	var away := entity.global_position.distance_to(player.global_position)
	var space := entity.get_world_3d().direct_space_state
	var unseen := not entity._clear(space, player.camera.global_position, entity.global_position + Vector3.UP * 1.2) or away > 15.0
	_check("the flash burns it: it comes apart, and is gone, somewhere out of sight and away", hit and apart and entity.gone
			and not entity._sprite.visible and away > 6.0 and unseen and not entity.flash_hits(player),
			"hit=%s apart=%s gone=%s %.1f m away unseen=%s" % [hit, apart, entity.gone, away, unseen])
	await _wait(Tuning.COMEBACK_GONE_MAX + 0.5)
	_check("then it comes back (from where it chose)", not entity.gone and not entity.vanishing,
			"gone=%s mode=%s" % [entity.gone, Entity.Mode.keys()[entity.mode]])
	entity.enraged = true
	entity._recover = 0.0
	entity._flash_immune = 0.0
	entity.global_position = run.level.center(start + Vector3i(dir.x * 4, 0, dir.y * 4))
	entity._learn(player, true, true)
	entity._start_chase("test")
	await get_tree().physics_frame
	if entity.flash_hits(player):
		entity.flashed(player)
	await _wait(0.3)
	_check("enraged, the flash only stuns it", entity.state == Entity.State.FROZEN and entity.mode == Entity.Mode.CHASE,
			"state=%s mode=%s" % [Entity.State.keys()[entity.state], Entity.Mode.keys()[entity.mode]])
	entity.enraged = false
	entity._stagger = 0.0
	entity.resume()
	player.camcorder.force_held = false
	player.net_god = false
	_check("(still alive for the next checks)", player.alive, "caught by the enraged entity")
	await _check_senses(run, player, entity, main)

	# The dev bot (Alt+F1): it joins, walks, and the entity counts it.
	var note := run.spawn_bot()
	var bot: Player = run.players.values().filter(func(q: Player) -> bool: return q.has_node("Bot"))[0] if run.players.size() > 1 else null
	var bot_from := bot.global_position if bot else Vector3.ZERO
	await _wait(6.0)  # it may stop a moment before setting off
	_check("a bot can be added and walks about (%s)" % note, bot != null and entity.players.has(bot) and (bot.global_position.distance_to(bot_from) > 0.5 or not bot.alive),
			"bot=%s moved=%.1f" % [bot != null, bot.global_position.distance_to(bot_from) if bot else 0.0])
	if bot:
		run.players.erase(bot.peer_id)
		entity.players.erase(bot)
		bot.queue_free()

	# Two floors: you walk up the stairs (no step stops you).
	if not run.level.layout.stairs.is_empty():
		var st: Dictionary = run.level.layout.stairs[0]
		var sd: Vector2i = st.dir
		entity.set_physics_process(false)
		player.net_god = true
		player.global_position = run.level.center(st.bottom)
		player.set_view(atan2(-sd.x, -sd.y))
		Input.action_press("move_forward")
		var climb := 0.0
		while climb < 5.0 and player.global_position.y < Level.FLOOR_H - 0.1:
			await get_tree().physics_frame
			climb += get_physics_process_delta_time()
		Input.action_release("move_forward")
		_check("you can walk up the stairs (%.1f s)" % climb, player.global_position.y > Level.FLOOR_H - 0.2, "stuck at y=%.2f" % player.global_position.y)
		player.net_god = false
		entity.set_physics_process(true)

	# 2. Chase: camcorder down; from its bedroom it must path through the
	# house and catch the player at the front door.
	player.camcorder.force_held = false
	entity.hunt_only = true
	entity.resume()
	entity.global_position = run.level.center(run.level.spots_of("E")[0])
	player.global_position = run.level.center(run.level.spots_of("P")[0])
	var t := 0.0
	while run.phase == Run.Phase.PLAYING and t < 40.0:
		await get_tree().physics_frame
		t += get_physics_process_delta_time()
	_check("unfilmed entity catches the player", run.phase == Run.Phase.CAUGHT, "phase %s after %.1f s" % [Run.Phase.keys()[run.phase], t])

	# 3. Quota opens the exit (counted directly on the run state).
	run.tapes_got = run.tapes_needed
	_check("exit opens with the quota", run.exit_door != null and run.exit_door.is_open(), "")

	# 6. The body stays, and the entity can drag and throw it.
	await _wait(3.0)
	var mine := run.corpses.filter(func(b: Corpse) -> bool: return b.peer_id == player.peer_id)
	_check("the taken leave a body", mine.size() == 1 and entity.corpses.size() == run.corpses.size(), "%d bodies" % run.corpses.size())
	if not mine.is_empty():
		var body: Corpse = mine[0]
		# After a catch (with someone left) it carries the body off.
		var fake := (load("res://scenes/player.tscn") as PackedScene).instantiate() as Player
		fake.setup(55, "Otro", Net.COLORS[1], false)
		main.world.add_child(fake)
		fake.global_position = run.level.center(run.level.spots_of("P")[0])
		entity.players.append(fake)
		entity.state = Entity.State.FEEDING
		entity.global_position = body.global_position
		entity.resume()
		_check("after a catch it takes the body away (others get a chance)", entity.mode == Entity.Mode.CORPSE and entity._taking_away,
				"mode=%s taking=%s" % [Entity.Mode.keys()[entity.mode], entity._taking_away])
		entity._set_mode(Entity.Mode.WANDER, 0.0, "test")
		entity._corpse = null
		entity.players.erase(fake)
		fake.queue_free()
		body.grab(entity)
		entity.global_position = run.level.center(start)
		await _wait(0.6)
		var dragged := body.global_position.distance_to(entity.global_position) < 1.5
		body.throw_to(run.level.center(start + Vector3i(dir.x * 4, 0, dir.y * 4)))
		await _wait(Corpse.THROW_TIME + 0.3)
		_check("a dragged body is thrown and lands on the floor",
				dragged and body.cstate == Corpse.CState.LYING and absf(body.global_position.y - 0.14) < 0.05,
				"dragged=%s state=%s y=%.2f" % [dragged, Corpse.CState.keys()[body.cstate], body.global_position.y])
	await _check_replay(main, run, player, entity)
	await _check_voice(main, player)
	await _check_doors(main, run, player, entity)
	await _check_windows(run, player)
	await _check_corner(run, player, entity)
	await _check_neck(run, player, entity)
	await _check_wits(run, player, entity)
	await _check_retreat(run, player, entity)
	await _check_face(run, player, entity)
	_check_false_notice(run)
	# Translations: English loaded and complete for what the menu shows;
	# Spanish (the source) shows the text itself.
	var was := TranslationServer.get_locale()
	TranslationServer.set_locale("en")
	var en := tr("JUGAR SOLO") == "PLAY ALONE" and tr_n("Falta %d cinta", "Faltan %d cintas", 3) == "%d tapes missing"
	TranslationServer.set_locale("es")
	var es := tr("JUGAR SOLO") == "JUGAR SOLO"
	TranslationServer.set_locale(was)
	_check("translations: English loaded, Spanish is the source", en and es and Settings.languages().has("en"), "en=%s es=%s" % [en, es])
	var told := words.filter(func(t: String) -> bool: return not t in [tr("No llevas baterías"), tr("No llevas cámara"), tr("La cámara ya está cargada"), tr("No te caben más baterías"),
			tr("Ya llevas una cámara"), tr("Clic: cambiar de cámara")])
	_check("the house tells you nothing in words (%d tapes taken)" % run.tapes_got, told.is_empty() and run.tapes_got > 0, "; ".join(told))
	await _check_pilot(main, run, player, entity)
	print("SMOKE done, %d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)


func _check_senses(run: Run, player: Player, entity: Entity, main: Node) -> void:
	var level := run.level
	# Unaware: crouched in the dark at the front door, it in its far room.
	player.light_on = false
	player._set_crouch(true)
	player.global_position = level.center(level.spots_of("P")[0])
	entity.global_position = level.center(level.spots_of("E")[0])
	entity.resume()
	await _wait(1.5)
	_check("it does not know where you are", entity.clue_age() > Tuning.MEMORY and entity.mode == Entity.Mode.WANDER,
			"mode %s clue %.1f s" % [Entity.Mode.keys()[entity.mode], entity.clue_age()])
	entity.hear(player.global_position, 999.0)
	await _wait(0.3)
	_check("a noise brings it to investigate", entity.mode == Entity.Mode.INVESTIGATE and entity.clue_age() < 1.0,
			Entity.Mode.keys()[entity.mode])

	# Never through a wall: a hand's width away but behind one.
	entity.set_physics_process(false)
	var wall := _wall_between(level)
	var caught := [0]
	var count := func(_p: Player) -> void: caught[0] += 1
	entity.caught.connect(count)
	if wall.is_empty():
		_check("it never catches through a wall", false, "no wall found")
	else:
		var a: Vector3i = wall[0]
		var d: Vector3 = wall[1]
		player.global_position = level.center(a) + d * 0.3
		entity.global_position = level.center(a) + d * 1.0  # inside the wall, 0.7 m away
		entity.state = Entity.State.STALKING
		entity._try_catch(entity._alive())
		_check("it never catches through a wall", caught[0] == 0, "caught")
		# Immortal (Alt+F1 monitor): right on top of you, nothing.
		player.global_position = level.center(a)
		entity.global_position = level.center(a) + Vector3(0.2, 0, 0)
		player.net_god = true
		entity._try_catch(entity._alive())
		player.net_god = false
		_check("immortal with the monitor open", caught[0] == 0, "caught")

	# Hidden under a bed: it searches right there and does not find you...
	var bed: HideSpot = null
	for s in level.hide_spots:
		if s.kind == HideSpot.Kind.BED:
			bed = s
	if bed == null:
		_check("hidden under a bed it does not find you", false, "no bed in this house")
	else:
		player._set_crouch(false)
		player.global_position = level.center(bed.access)
		player.hide_in(bed)
		entity.global_position = level.center(bed.access) + Vector3(0.3, 0, 0)
		entity._clue_spot = null
		entity._clue_pos = entity.global_position
		entity._start_search()
		entity.set_physics_process(true)
		await _wait(3.0)
		_check("hidden under a bed, it looks and does not find you", caught[0] == 0 and player.alive and player.is_hidden(),
				"caught=%d hidden=%s" % [caught[0], player.is_hidden()])
		# ...unless you talk.
		main.get_node("VoiceChat").heard[player.peer_id] = main.get_node("VoiceChat")._clock
		_check("talking in the hiding place gives you away", entity.finds_in(bed, player), "")
		# Found: it leans in and shows its face first; a flash then saves you.
		var only: Array[Player] = [player]
		entity._check_spot(bed, only)
		await get_tree().physics_frame
		var peeking: bool = entity.mode == Entity.Mode.PEEK and caught[0] == 0
		var flashable := entity.flash_hits(player)
		_check("found hiding, it first shows its face, in frame for the flash", peeking and flashable,
				"mode=%s caught=%d flashable=%s" % [Entity.Mode.keys()[entity.mode], caught[0], flashable])
		if flashable:
			entity.flashed(player)
		await _wait(Tuning.PEEK_TIME + 0.3)
		_check("flashed while it peeks, it comes apart (and is gone far away, not on you) and you live", caught[0] == 0 and player.alive
				and entity.gone and entity.global_position.distance_to(player.global_position) > 6.0,
				"caught=%d gone=%s %.1f m away" % [caught[0], entity.gone, entity.global_position.distance_to(player.global_position)])
		main.get_node("VoiceChat").heard.erase(player.peer_id)
		player.leave_hide()
		entity.vanishing = false  # (back for the next checks)
		entity.gone = false
	entity.caught.disconnect(count)

	# The Director: where you are going, it gets there first.
	if entity.director == null:
		entity.director = Director.new()
		entity.director.setup(entity)
	player.global_position = level.center(level.spots_of("P")[0])
	entity.global_position = level.center(level.spots_of("E")[0])
	entity.resume()
	var dest := entity.director.predict(player)
	var ok := dest.x >= 0 and entity.ambush(player, dest)
	var space := level.get_world_3d().direct_space_state
	var unseen := ok and space.intersect_ray(PhysicsRayQueryParameters3D.create(player.camera.global_position,
			level.center(entity._hide) + Vector3.UP * 1.4, Tuning.LAYER_WORLD)).size() > 0
	_check("the Director sends it to wait where you are going, out of sight", ok and unseen and entity.mode == Entity.Mode.AMBUSH,
			"dest=%s ok=%s unseen=%s" % [dest, ok, unseen])
	# Caught lying in wait: it stares, shouts after 2 s, then comes in fury.
	var wline := level.find_line(7)
	var wc: Vector3i = wline[0]
	var wd: Vector2i = wline[1]
	player.global_position = level.center(wc)
	player.set_view(atan2(-wd.x, -wd.y))
	entity.global_position = level.center(wc + Vector3i(wd.x * 5, 0, wd.y * 5))
	entity._hide = level.nearest_walkable(level.cell_of(entity.global_position))
	entity.vanishing = false  # (not gone from an earlier flash)
	entity.gone = false
	entity._flash_immune = 0.0
	entity._set_mode(Entity.Mode.LURK, 30.0, "test")
	entity.target = player
	player.net_god = true
	player.camcorder.force_held = true
	await _wait(0.3)
	var staring_at := entity.global_position
	await _wait(1.4)
	var still := entity.global_position.distance_to(staring_at) < 0.05
	await _wait(0.9)
	var shrieked: bool = entity._shrieked
	player.camcorder.force_held = false
	await _wait(0.3)
	_check("found lying in wait: stares, shouts, then comes furious", shrieked and still and entity.mode == Entity.Mode.CHASE and entity._fury > 0.0,
			"shrieked=%s frozen=%s mode=%s fury=%.1f" % [shrieked, still, Entity.Mode.keys()[entity.mode], entity._fury])
	# Seen while it walks about (filmed, then let go): it does not learn where you are.
	entity._fury = 0.0  # (the fury of the last check is over)
	entity._burst = 0.0
	entity._found_out = false
	if entity.director:
		entity.director.hold(10.0)  # (the Director must not send it to lie in wait right now)
	entity.resume()
	entity.global_position = level.center(wc + Vector3i(wd.x * 5, 0, wd.y * 5))
	entity._wander_pause = 5.0  # standing about, its back to you
	entity._facing = Vector3(wd.x, 0, wd.y)
	player.light_on = false
	player._set_crouch(true)
	entity._motion.clear()  # (the teleports of the checks are not footsteps it can hear)
	entity._heard_new = false
	player.velocity = Vector3.ZERO
	main.get_node("VoiceChat").heard.clear()
	await get_tree().physics_frame
	await get_tree().physics_frame
	entity._motion.clear()
	entity._clue_age = INF
	player.camcorder.force_held = true
	await _wait(0.5)
	player.camcorder.force_held = false
	await _wait(0.1)
	# (Whatever it goes on doing, it does not come for you: not after you,
	# not looking where you are.)
	# (If it heard you meanwhile, that is not the camera's doing.)
	var heard := entity.events.slice(0, 4).any(func(e: String) -> bool: return e.contains("oye"))
	_check("filming it while it roams does not give you away", entity._clue_age > 0.9 or entity._clue_player != player or not entity._clue_seen or heard, "%s %s" % [Entity.Mode.keys()[entity.mode], entity.events.slice(0, 5)])
	player._set_crouch(false)
	player.net_god = false

	# Stealth: your back to it, it comes up behind you silent; turn round and
	# it has you.
	var sline := level.find_line(7)
	var sc: Vector3i = sline[0]
	var sd: Vector2i = sline[1]
	player.global_position = level.center(sc)
	player.set_view(atan2(-sd.x, -sd.y))  # looking down the line, away from it
	entity.resume()
	var behind_cell := level.nearest_walkable(level.cell_of(player.global_position - Vector3(sd.x, 0, sd.y) * 5.0))
	entity.global_position = level.center(behind_cell)
	entity.target = player
	entity._learn(player, true, true)
	entity._behind_t = -1.0
	entity._set_mode(Entity.Mode.STALK, 20.0, "test")
	var caught2 := [0]
	var count2 := func(_p: Player) -> void: caught2[0] += 1
	entity.caught.connect(count2)
	player.net_god = true
	await _wait(2.5)
	var behind: bool = entity._behind_t >= 0.0 and caught2[0] == 0
	player.set_view(atan2(sd.x, sd.y))  # turns round
	player.net_yaw = player.rotation.y
	await _wait(0.8)
	_check("stealth: up behind you silently, and when you turn round it has you", behind and caught2[0] == 1,
			"behind=%s caught=%d" % [behind, caught2[0]])
	entity.caught.disconnect(count2)
	player.net_god = false
	entity.resume()

	# From the ceiling: it waits up there and drops on whoever walks under.
	var under := level.find_line(7)
	var cell: Vector3i = under[0]
	var ud: Vector2i = under[1]
	player.light_on = false
	player.global_position = level.center(cell + Vector3i(ud.x * 6, 0, ud.y * 6))
	entity.global_position = level.center(cell)
	entity._hide = cell
	entity._set_mode(Entity.Mode.AMBUSH, 30.0, "test")
	entity._ceiling = true
	entity.target = player
	player.net_god = true
	await _wait(0.4)
	var was_up := entity.on_ceiling
	player.global_position = level.center(cell)
	await _wait(0.3)
	_check("it waits on the ceiling and drops when you walk under", was_up and not entity.on_ceiling and entity.mode == Entity.Mode.CHASE,
			"up=%s now_up=%s mode=%s" % [was_up, entity.on_ceiling, Entity.Mode.keys()[entity.mode]])
	player.global_position = level.center(level.spots_of("P")[0])
	entity.global_position = level.center(level.spots_of("E")[0])
	entity.resume()
	await _wait(0.2)
	player.net_god = false
	player.light_on = true

	# Left alone, it does not lose the night: before long it is onto you
	# (heard, nudged by the Director or lying in wait where you are).
	entity.resume()
	var t := 0.0
	var engaged := false
	while t < 50.0 and not engaged:
		await _wait(0.5)
		t += 0.5
		engaged = entity.mode in [Entity.Mode.CHASE, Entity.Mode.FOLLOW, Entity.Mode.LURK, Entity.Mode.AMBUSH, Entity.Mode.INVESTIGATE]
	_check("the Director never lets it lose you for long (%.0f s)" % t, engaged and player.alive, Entity.Mode.keys()[entity.mode])


## A wall cell with free floor on both sides: [cell on one side, direction].
func _wall_between(level: Level) -> Array:
	for z in level.depth:
		for x in level.width:
			var c := Vector3i(x, 0, z)
			if not level.is_walkable(c):
				continue
			for d in Level.DIRS:
				var w := c + Vector3i(d.x, 0, d.y)
				if level.char_at(w) == "#" and level.is_walkable(w + Vector3i(d.x, 0, d.y)):
					return [c, Vector3(d.x, 0, d.y)]
	return []


## Many houses, every size: valid, enough tapes and batteries, every pickup
## spot on a free floor cell, the spawn and both floors connected, never
## more than two floors.
func _check_generation() -> void:
	var bad := PackedStringArray()
	var sizes := PackedStringArray()
	var dead_ends := 0
	var types := {}
	var rooms := 0
	var bare := PackedStringArray()
	var unmarked := PackedStringArray()
	for tapes in [5, 6, 8, 10, 12]:
		var cells := 0
		for seed in range(1, 21):
			var L := HouseGenerator.generate(seed, tapes)
			var problems := L.validate()
			if L.find_all("T").size() < tapes + 1:
				problems.append("%d tape spots" % L.find_all("T").size())
			if L.find_all("B").size() < 2:
				problems.append("%d battery spots" % L.find_all("B").size())
			if L.floors > 2 or (tapes >= HouseGenerator.TWO_FLOORS_FROM) != (L.floors == 2):
				problems.append("%d floors" % L.floors)
			var reach := L.distances(L.find_all("P")[0])
			for ch in ["T", "B", "U"]:
				for c in L.find_all(ch):
					if not L.is_walkable(c) or not reach.has(c):
						problems.append("%s at %s not on a free floor" % [ch, c])
			if L.floors == 2:
				var up := 0
				for c: Vector3i in reach.keys():
					if c.y == 1:
						up += 1
				if up < 20:
					problems.append("upstairs unreachable")
			cells += reach.size()
			# Furniture built as one piece is always a full rectangle (an L of
			# it was built as its bounding box, over the floor).
			for f in L.floors:
				for z in L.depth:
					for x in L.width:
						var c := Vector3i(x, f, z)
						var ch := L.char_at(c)
						if HouseLayout.FURNITURE_CHARS.contains(ch) and not HouseGenerator._pieces_whole(L, [c], ch):
							problems.append("%s not a rectangle at %s" % [ch, c])
			# Every room furnished as its kind.
			for i in L.rooms.size():
				var r: Dictionary = L.rooms[i]
				types[r.type] = int(types.get(r.type, 0)) + 1
				if r.type == "hall":
					continue
				rooms += 1
				var rect: Rect2i = r.rect
				var furnished := false
				for z in range(rect.position.y, rect.end.y):
					for x in range(rect.position.x, rect.end.x):
						if HouseLayout.FURNITURE_CHARS.contains(L.char_at(Vector3i(x, r.floor, z))):
							furnished = true
				if not furnished:
					bare.append(r.type)
				# ...and with what makes it that room.
				var mark: String = {"living": "V", "kitchen": "k", "study": "h", "laundry": "m", "playroom": "n", "sewing": "n", "pantry": "h", "bathroom": "a"}.get(r.type, "")
				if mark != "":
					var has := false
					for z in range(rect.position.y, rect.end.y):
						for x in range(rect.position.x, rect.end.x):
							has = has or L.char_at(Vector3i(x, r.floor, z)) == mark
					if not has:
						unmarked.append("%s without %s" % [r.type, mark])
			# Dead ends on purpose, each with a wardrobe or a bed to hide in.
			for i in L.rooms.size():
				if L.rooms[i].type == "hall" or HouseGenerator._exits(L, i) > 1:
					continue
				dead_ends += 1
				var rect: Rect2i = L.rooms[i].rect
				var hide := false
				for z in range(rect.position.y, rect.end.y):
					for x in range(rect.position.x, rect.end.x):
						if L.char_at(Vector3i(x, L.rooms[i].floor, z)) in ["b", "w"]:
							hide = true
				if not hide:
					problems.append("dead end %s with nowhere to hide" % L.rooms[i].type)
			if not problems.is_empty():
				bad.append("seed %d tapes %d: %s" % [seed, tapes, ", ".join(problems)])
		sizes.append("%d:%d" % [tapes, cells / 20])
	_check("generated houses are sound (100 houses; tapes:walkable cells %s; %d dead ends)" % [" ".join(sizes), dead_ends], bad.is_empty() and dead_ends >= 60, "; ".join(bad.slice(0, 4)))
	_check("rooms of every kind, furnished (%d rooms: %s; bare %d)" % [rooms, str(types), bare.size()],
			types.size() >= 13 and bare.size() <= rooms / 20, " ".join(bare.slice(0, 12)))
	_check("each room has what makes it that room (%d missing of %d)" % [unmarked.size(), rooms], unmarked.size() <= rooms / 25, ", ".join(unmarked.slice(0, 12)))


## Every tape and battery of this run rests on the floor, inside a free
## cell, touching no wall or furniture.
func _check_pickups(run: Run) -> void:
	var space := run.level.get_world_3d().direct_space_state
	var bad := PackedStringArray()
	var count := 0
	for p in get_tree().get_nodes_in_group("pickups"):
		var pk := p as Pickup
		count += 1
		var at := pk.global_position
		var c := run.level.cell_of(at)
		var ray := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 0.5, at + Vector3.DOWN * 0.5, Tuning.LAYER_WORLD)
		var hit := space.intersect_ray(ray)
		var shape := SphereShape3D.new()
		shape.radius = 0.12
		var q := PhysicsShapeQueryParameters3D.new()
		q.shape = shape
		q.transform = Transform3D(Basis(), at + Vector3.UP * 0.2)
		q.collision_mask = Tuning.LAYER_WORLD
		if not run.level.is_walkable(c):
			bad.append("%s in %s cell %s" % [pk.name, run.level.char_at(c), c])
		elif hit.is_empty() or absf(hit.position.y - at.y) > 0.05:
			bad.append("%s not on the floor" % pk.name)
		elif not space.intersect_shape(q, 1).is_empty():
			bad.append("%s inside geometry" % pk.name)
	_check("%d pickups lie free on the floor" % count, bad.is_empty() and count >= run.tapes_needed - 1, "; ".join(bad))


## Batteries wait in the bag; R puts one in; the hint comes once.
func _check_batteries(run: Run, player: Player) -> void:
	var seen := Settings.reload_hint_seen
	Settings.reload_hint_seen = false
	var cam := player.camcorder
	var charge := cam.battery
	cam.battery = 0.0
	var quiet := not run.reload_hint()
	var carried := player.inventory.count("battery")
	run._request_pickup("Battery0")
	await get_tree().process_frame
	_check("a battery goes to the bag, not into the camera", player.inventory.bag.has("battery") and player.inventory.count("battery") == carried + 1 and cam.battery == 0.0,
			"count %d battery %.0f" % [player.inventory.count("battery"), cam.battery])
	var vm := player.viewmodel
	var acts := [vm._act]  # every gesture until the hands are still
	for i in 300:
		await get_tree().process_frame
		if vm._act != acts[-1]:
			acts.append(vm._act)
		if vm._act == "":
			break
	_check("picking up a battery pockets it, away from the camera", acts == ["grab", "stow", ""], str(acts))
	var slot := "bag%d" % player.inventory.bag.find("battery")
	_check("a spare battery cannot go in a hand", not player.inventory.can_swap(slot, "left") and player.inventory.can_swap(slot, "bag%d" % player.inventory.bag.find("")), "")
	_check("empty with a spare: the hint shows", quiet and run.reload_hint() and Settings.reload_hint_seen, "quiet=%s" % quiet)
	run._reloaded_at = -Run.RELOAD_LOCK_MS
	run._on_reload()
	_check("only R takes it to the camera", vm._act == "take", vm._act)
	_check("R puts the battery in", cam.battery == Tuning.BATTERY_PICKUP and player.inventory.count("battery") == carried and not run.reload_hint(),
			"battery %.0f count %d" % [cam.battery, player.inventory.count("battery")])
	player.inventory.add_to_bag("battery")
	cam.battery = 0.0
	_check("the hint never comes back", not run.reload_hint(), "")
	player.inventory.remove("battery")
	cam.battery = charge
	Settings.reload_hint_seen = seen
	Settings.save()


## "La Visita es un jugador" (last: this machine becomes the entity): it
## walks where you push it, climbs to the ceiling and back, a grab at
## nobody misses (and slows it), a flash blinds it, and a grab at someone
## right in front takes them.
func _check_pilot(main: Node, run: Run, player: Player, entity: Entity) -> void:
	run.phase = Run.Phase.PLAYING
	var line := run.level.find_line(7)
	if line.is_empty():
		_check("pilot: a straight corridor to test in", false, "")
		return
	var start: Vector3i = line[0]
	var dir: Vector2i = line[1]
	run.spawn_bot()
	var bot: Player = null
	for p: Player in run.players.values():
		if p.has_node("Bot"):
			bot = p
	bot.get_node("Bot").queue_free()
	bot.net_god = false
	bot.alive = true
	for c in run.corpses:
		if is_instance_valid(c):
			c.queue_free()
	run.corpses.clear()
	entity.state = Entity.State.STALKING
	entity._set_mode(Entity.Mode.WANDER, 0.0, "test")
	entity._flash_immune = 0.0
	run.entity_peer = player.peer_id
	entity.pilot_id = player.peer_id
	entity.players.erase(player)
	player.alive = false
	run.become_pilot()
	run.screens.visible = false  # (the end screens of the earlier checks)
	for c in run.screens.get_parent().get_children():
		if c is ReplayUI:
			c.visible = false
	var pilot := run.pilot
	pilot.place(run.level.center(start))
	pilot.yaw = atan2(-float(dir.x), -float(dir.y))
	bot.global_position = run.level.center(start + Vector3i(dir.x * 6, 0, dir.y * 6))
	bot.net_pos = bot.global_position
	var from := pilot.body.global_position
	Input.action_press("move_forward")
	await _wait(0.6)
	Input.action_release("move_forward")
	await _wait(0.2)
	var walked := pilot.body.global_position.distance_to(from)
	var shot := OS.get_cmdline_user_args().find("--pilot-shot")  # dev: what the entity's player sees
	if shot >= 0:
		var dir_out: String = OS.get_cmdline_user_args()[shot + 1]
		Sfx.play_3d(run.level, bot.global_position, "pickup", 0.0)
		var was_at := bot.global_position
		bot.global_position = pilot.body.global_position + Vector3(dir.x, 0, dir.y) * 2.2
		bot.net_pos = bot.global_position
		await _wait(0.4)
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(dir_out.path_join("pilot_heat.png"))
		bot.global_position = was_at
		bot.net_pos = was_at
		pilot.sense_left = 3.0
		await _wait(0.3)
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(dir_out.path_join("pilot_walk.png"))
		print("PILOTHUD size=", pilot.hud.size, " vis=", pilot.hud.visible, " pings=", pilot.pings.size(), " sensed=", pilot.sensed().size(), " veil=", pilot.hud.get_child(0).size)
	_check("pilot: it walks where you push it, and the entity is there", walked > 0.8 and entity.global_position.distance_to(pilot.body.global_position) < 0.05,
			"walked %.2f m" % walked)
	# The mouse turns its view.
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	var yaw0 := pilot.yaw
	var motion := InputEventMouseMotion.new()
	motion.relative = Vector2(80, 0)
	motion.screen_relative = Vector2(80, 0)
	Input.parse_input_event(motion)
	await get_tree().process_frame
	await get_tree().process_frame
	_check("pilot: the mouse turns its view", absf(pilot.yaw - yaw0) > 0.05, "yaw %.2f -> %.2f (mouse %s)" % [yaw0, pilot.yaw, Input.mouse_mode])
	pilot.yaw = yaw0
	var floor_y := pilot.body.global_position.y
	pilot._toggle_ceiling()
	await _wait(Tuning.PILOT_CLIMB_TIME + 0.15)
	var up := pilot.ceiling and entity.on_ceiling and absf(pilot.body.global_position.y - floor_y) < 0.05 and pilot.camera.global_position.y > floor_y + 2.0
	if shot >= 0:
		pilot.pitch = -0.6
		await _wait(0.2)
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(OS.get_cmdline_user_args()[shot + 1].path_join("pilot_ceiling.png"))
		pilot.pitch = 0.0
	await _wait(Tuning.PILOT_CEILING_COOLDOWN + 0.1)
	pilot._toggle_ceiling()
	await _wait(Tuning.PILOT_CLIMB_TIME + 0.15)
	_check("pilot: up to the ceiling and back down", up and not pilot.ceiling and not entity.on_ceiling, "up=%s now=%s" % [up, pilot.ceiling])
	pilot.place(run.level.center(start))
	pilot.yaw = atan2(float(dir.x), float(dir.y))  # (charging away from the bot: at nobody)
	await _wait(0.1)
	pilot._attack()
	await _wait(Tuning.PILOT_CHARGE_TIME + 0.3)
	_check("pilot: a grab at nobody misses and slows it", pilot.miss > 0.0 and bot.alive, "miss=%.2f bot alive=%s" % [pilot.miss, bot.alive])
	run._pilot_burned(bot)
	await _wait(0.1)
	_check("pilot: a flash blinds it", pilot.stun > 0.0, "stun=%.2f" % pilot.stun)
	# E at an empty hiding place: it gets in itself (unseen); E again, out.
	if not run.level.hide_spots.is_empty():
		var spot: HideSpot = run.level.hide_spots[0]
		await _wait(Tuning.PILOT_STUN + 0.2)
		pilot.place(run.level.center(spot.access))
		await _wait(0.1)
		pilot._asked_spot = spot
		run._pilot_search(String(spot.name))
		await _wait(0.2)
		var inside := pilot.hidden == spot and entity.gone and not entity.flash_hits(bot)
		pilot._leave_hiding()
		await _wait(0.2)
		_check("pilot: it hides in an empty hiding place like the crew, and gets out", inside and pilot.hidden == null and not entity.gone,
				"inside=%s now hidden=%s gone=%s" % [inside, pilot.hidden, entity.gone])
	await _wait(Tuning.PILOT_STUN + 0.2)
	pilot.attack_cd = 0.0
	pilot.place(run.level.center(start))
	pilot.yaw = atan2(-float(dir.x), -float(dir.y))  # (it was facing out of the hiding place)
	bot.global_position = run.level.center(start + Vector3i(dir.x * 2, 0, dir.y * 2))
	bot.net_pos = bot.global_position
	await _wait(0.15)
	pilot._attack()
	await _wait(Tuning.PILOT_CHARGE_TIME + 0.4)
	_check("pilot: a grab at someone right in front takes them", not bot.alive, "bot alive=%s at %.2f m phase=%d state=%d miss=%.2f t=%.1f at=%.1f" % [bot.alive, bot.global_position.distance_to(entity.global_position), run.phase, entity.state, pilot.miss, run.time, run._pilot_attack_at])


func _check(what: String, ok: bool, detail: String) -> void:
	if ok:
		print("SMOKE ok   ", what)
	else:
		_fails += 1
		print("SMOKE FAIL ", what, " (", detail, ")")


func _wait(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout


## Real key and mouse events: C and Ctrl both crouch and stand up; with the
## camcorder up the wheel and its button zoom, and what the host counts as
## in the frame narrows with it.
func _check_controls(player: Player, entity: Entity) -> void:
	var mouse := Input.mouse_mode
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	var pressed: Array[bool] = []
	for key: Key in [KEY_CTRL, KEY_CTRL, KEY_C, KEY_CTRL]:
		for down: bool in [true, false]:
			var ev := InputEventKey.new()
			ev.physical_keycode = key
			ev.keycode = key
			ev.ctrl_pressed = down and key == KEY_CTRL
			ev.pressed = down
			Input.parse_input_event(ev)
			await _wait(0.05)
		pressed.append(player.crouching)
	_check("Ctrl crouches and stands up, like C", pressed == [true, false, true, false], str(pressed))

	var cam := player.camcorder
	await _mouse(MOUSE_BUTTON_WHEEL_UP)
	await _wait(0.2)
	_check("the wheel does nothing with the camcorder down", cam.zoom == 0.0, "zoom %.2f" % cam.zoom)
	cam.force_held = true
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.2)
	var wide := player.camera.fov
	await _mouse(MOUSE_BUTTON_WHEEL_UP)
	await _mouse(MOUSE_BUTTON_WHEEL_UP)
	await _wait(Tuning.ZOOM_TIME + 0.1)
	var two := cam.zoom
	await _mouse(MOUSE_BUTTON_WHEEL_DOWN)
	await _wait(Tuning.ZOOM_TIME + 0.1)
	_check("the wheel zooms the camcorder in and out", is_equal_approx(two, Tuning.ZOOM_STEP * 2.0) and is_equal_approx(cam.zoom, Tuning.ZOOM_STEP), "%.2f then %.2f" % [two, cam.zoom])
	await _mouse(MOUSE_BUTTON_MIDDLE, [true])
	await _mouse(MOUSE_BUTTON_WHEEL_DOWN)  # (the notch it turns while you press it)
	await _mouse(MOUSE_BUTTON_MIDDLE, [false])
	await _wait(Tuning.ZOOM_TIME + 0.1)
	var closer := tan(deg_to_rad(wide * 0.5)) / tan(deg_to_rad(player.camera.fov * 0.5))
	_check("its button goes all the way in", cam.zoom == 1.0 and absf(closer - Tuning.ZOOM_MAX) < 0.05 and player.net_zoom == 1.0, "zoom %.2f, %.2f times closer" % [cam.zoom, closer])
	# What the host makes of a guest's frame, from what they send.
	var view := Transform3D(Basis(), Vector3.ZERO)
	var aside := Vector3(2.5, 0.0, -5.0)
	player.is_local = false
	player.net_raise = 1.0
	var in_close := entity._in_frame(player, view, aside)
	var flash_close := entity._in_flash(player, view, aside)
	player.net_zoom = 0.0
	var in_wide := entity._in_frame(player, view, aside)
	player.is_local = true
	_check("zoomed in, the host counts a narrower frame, and the flash is as wide", in_wide and not in_close and flash_close, "wide=%s close=%s flash=%s" % [in_wide, in_close, flash_close])
	await _mouse(MOUSE_BUTTON_MIDDLE)
	await _wait(Tuning.ZOOM_TIME + 0.1)
	var out := cam.zoom
	await _mouse(MOUSE_BUTTON_MIDDLE)
	await _wait(Tuning.ZOOM_TIME + 0.1)
	cam.force_held = false
	await _wait(Tuning.ZOOM_TIME + 0.1)
	_check("pressed again it goes back out, and lowering it too", out == 0.0 and cam.zoom == 0.0 and is_equal_approx(player.camera.fov, Settings.fov), "out %.2f lowered %.2f fov %.1f" % [out, cam.zoom, player.camera.fov])
	Input.mouse_mode = mouse


func _mouse(button: MouseButton, presses: Array[bool] = [true, false]) -> void:
	for down in presses:
		var ev := InputEventMouseButton.new()
		ev.button_index = button
		ev.pressed = down
		if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			Input.parse_input_event(ev)
		else:  # (headless there is no mouse to capture: what the button is mapped to)
			for action: String in Controls.MOUSE:
				if InputMap.event_is_action(ev, action):
					var act := InputEventAction.new()
					act.action = action
					act.pressed = down
					Input.parse_input_event(act)
		await _wait(0.03)


## The small sounds: the lamp over you hums, the Visita's body is heard
## when it roams and bends over a hiding place, and never when it hides.
func _check_noises(run: Run, entity: Entity, player: Player) -> void:
	var house: HouseSounds = player.get_viewport().get_node("HouseSounds")
	var was := player.global_position
	for lamp in run.level.lamps:
		if not lamp.dead:
			player.global_position = run.level.center(run.level.nearest_walkable(run.level.cell_of(lamp.global_position)))
			break
	entity.set_physics_process(false)  # (it stays put, away from here)
	await _wait(1.2)
	var humming := house._hums.filter(func(h: HouseSounds.Hum) -> bool: return h.player.playing and h.player.volume_db > -40.0)
	_check("the lamps near you hum", not humming.is_empty(), "%d; %d fixed" % [humming.size(), house._fixed.size()])
	var mode := entity.mode
	var heard := func(m: Entity.Mode, pose: Entity.Pose) -> String:
		entity.pose = Entity.Pose.STAND
		entity.mode = m
		entity.voice.stop()
		entity._noises._player.stop()
		await get_tree().process_frame
		entity.sounds.clear()
		entity._noises._next_in = 0.0
		entity.pose = pose
		await get_tree().process_frame
		await get_tree().process_frame
		return entity.sounds[0] if not entity.sounds.is_empty() else ""
	var roam: String = await heard.call(Entity.Mode.WANDER, Entity.Pose.STAND)
	var smell: String = await heard.call(Entity.Mode.SEARCH, Entity.Pose.CROUCH)
	var chase: String = await heard.call(Entity.Mode.CHASE, Entity.Pose.STAND)
	var hidden := ""
	for m: Entity.Mode in EntityNoises.SILENT:
		hidden += await heard.call(m, Entity.Pose.STAND)
	_check("its body is heard roaming, smelling a hiding place, running; never when it hides",
			roam.contains("visita_") and smell.contains("visita_sniff") and chase.contains("visita_pant") and hidden == "",
			"%s / %s / %s / '%s'" % [roam, smell, chase, hidden])
	entity.mode = mode
	entity.pose = Entity.Pose.STAND
	entity.set_physics_process(true)
	player.global_position = was
	await _wait(0.1)


## The voice chat's pipeline: the microphone resampled to 16 kHz without
## the highs folding back; the codec; the jitter buffer playing frames in
## order, hiding a lost one, and skipping ahead when far behind.
func _check_voice(main: Node, player: Player) -> void:
	var vc: VoiceChat = main.get_node("VoiceChat")
	vc._src_rate = 48000.0
	for f: VoiceChat.Biquad in vc._lp:
		f.setup("low", 7200.0, 48000.0)
	vc._hp.setup("high", 110.0, VoiceChat.RATE)
	vc._out.clear()
	var buf := PackedVector2Array()
	for i in 48000:
		var x := sin(TAU * 440.0 * i / 48000.0) * 0.5 + sin(TAU * 12000.0 * i / 48000.0) * 0.3
		buf.append(Vector2(x, x))
	vc._resample(buf)
	var out := vc._out.duplicate()
	vc._out.clear()
	var crossings := 0
	var sum := 0.0
	for i in range(8000, out.size()):
		if (out[i - 1] < 0.0) != (out[i] < 0.0):
			crossings += 1
		sum += out[i] * out[i]
	var hz := crossings / 2.0 / ((out.size() - 8000) / 16000.0)
	var rms := sqrt(sum / (out.size() - 8000))
	_check("voice: the mic is resampled to 16 kHz, the highs filtered out",
			absi(out.size() - 16000) < 3 and absf(hz - 440.0) < 6.0 and absf(rms - 0.354) < 0.04,
			"n=%d hz=%.1f rms=%.3f" % [out.size(), hz, rms])
	var dec := VoiceChat._decode(VoiceChat._encode(PackedFloat32Array([0.0, 0.25, -0.5, 0.9])))
	_check("voice: mu-law round trip", absf(dec[1].x - 0.25) < 0.01 and absf(dec[2].x + 0.5) < 0.02 and absf(dec[3].x - 0.9) < 0.03, str(dec))
	var v := vc._voice_for(player.peer_id)
	var frames: Dictionary = v.frames
	var mk := func(level: float) -> PackedVector2Array:
		var a := PackedVector2Array()
		a.resize(VoiceChat.FRAME)
		a.fill(Vector2(level, level))
		return a
	# 65534, 65535, (0 lost), 1, 2: out of order, across the wrap.
	for seq: int in [65535, 65534, 2, 1]:
		frames[seq] = mk.call(0.1)
	v.last_heard = vc._clock
	var pb: AudioStreamGeneratorPlayback = v.playback
	var before := pb.get_frames_available()
	vc._feed(player.peer_id)
	var pushed := before - pb.get_frames_available()
	# 4 frames and the lost one filled in: 5 frames, in order, up to 2.
	_check("voice: the jitter buffer plays in order from the oldest, filling in a lost frame",
			pushed == 5 * VoiceChat.FRAME and int(v.next) == 3 and frames.is_empty(),
			"pushed=%d next=%d lost=%d left=%d" % [pushed, v.next, v.lost, frames.size()])
	for seq in 40:
		frames[(int(v.next) + 100 + seq) % 65536] = mk.call(0.1)
	pb.clear_buffer()
	vc._feed(player.peer_id)
	_check("voice: far behind, it skips ahead", frames.size() <= VoiceChat.JITTER_START, "left=%d" % frames.size())
	frames.clear()
	v.next = -1
	pb.clear_buffer()


## The best moments: the catch was kept, the host's pick arrives, a clip
## plays back from the tape (its own camera, the entity drawn), and stopping
## puts the house back as it was.
func _check_replay(main: Node, run: Run, player: Player, entity: Entity) -> void:
	var rp := run.replay
	# Your own voice goes on the tape (a test tone through the real microphone path).
	var waited0 := 0.0
	while rp.clips.is_empty() and waited0 < 6.0:
		await _wait(0.2)
		waited0 += 0.2
	rp.stop()  # (the first clip starts on its own: nothing is taped while one plays)
	var vc: VoiceChat = main.get_node("VoiceChat")
	var before := rp._events.filter(func(e: Array) -> bool: return e[1] == "voice").size()
	vc.test_tone = true
	await _wait(0.5)
	vc.test_tone = false
	var taped := rp._events.filter(func(e: Array) -> bool: return e[1] == "voice").size() - before
	_check("best moments: what you say is recorded", taped > 5, "%d voice frames taped" % taped)
	var waited := 0.0
	while rp.clips.is_empty() and waited < 6.0:
		await _wait(0.2)
		waited += 0.2
	var has_catch := rp.moments.values().any(func(m: Dictionary) -> bool: return m.kind == "caught")
	# A voice on the tape (as if the player had talked): it must be heard.
	if not rp.clips.is_empty():
		var c: Dictionary = rp.clips[0]
		var t0: float = rp.moments[int(c.id)].at + float(c.from)
		var tone := PackedFloat32Array()
		tone.resize(VoiceChat.FRAME)
		for k in 120:
			for i in VoiceChat.FRAME:
				tone[i] = sin((k * VoiceChat.FRAME + i) * TAU * 300.0 / VoiceChat.RATE) * 0.5
			rp._events.append([t0 + 0.05 + k * 0.02, "voice", [player.peer_id, VoiceChat._encode(tone)]])
		rp._events.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	rp.play(0)
	await _wait(0.6)
	var voice_bus := AudioServer.get_bus_index(VoiceChat.VOICE_BUS)
	var heard_db := AudioServer.get_bus_peak_volume_left_db(voice_bus, 0) if voice_bus >= 0 else -200.0
	var shot := OS.get_cmdline_user_args().find("--replay-shot")  # dev: what a clip looks like
	if shot >= 0:
		var dir: String = OS.get_cmdline_user_args()[shot + 1]
		for k in 3:
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png(dir.path_join("replay_%d.png" % k))
			await _wait(1.2)
		rp.stop()
		await _wait(0.3)
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(dir.path_join("replay_list.png"))
		rp.play(0)
		await _wait(0.2)
	var cam_ok: bool = rp.playing and main.world.get_camera_3d() == rp._camera and not entity.visible and (rp._ent.visible or (rp._ent_model != null and rp._ent_model.visible))
	rp.stop()
	await get_tree().process_frame
	_check("best moments: the catch is kept and plays back from the tape, then all is put back",
			has_catch and cam_ok and entity.visible and player.visible and not rp.playing and main.world.get_camera_3d() != rp._camera,
			"clips=%d catch=%s cam=%s frames=%d" % [rp.clips.size(), has_catch, cam_ok, rp._frames.size()])
	_check("best moments: your own voice is heard in your clip", heard_db > -40.0, "voice bus peak %.1f dB" % heard_db)


## Windows: real openings you see out of; E opens and closes the sash (not
## twice in a row), it slides up, the entity hears it, and open or shut
## nobody gets out through it.
func _check_windows(run: Run, player: Player) -> void:
	var level := run.level
	_check("windows: the house has sash windows in its outside walls", not level.windows.is_empty(),
			"%d windows" % level.windows.size())
	if level.windows.is_empty():
		return
	var was_phase := run.phase
	var was_alive := player.alive
	run.phase = Run.Phase.PLAYING
	player.alive = true
	var w: HouseWindow = level.windows.filter(func(v: HouseWindow) -> bool: return not v.is_open)[0]  # (some start open)
	var room := w.cell + Vector3i(w.inward.x, 0, w.inward.y)
	player.global_position = level.center(room)
	run._request_window(String(w.name))
	var opened := w.is_open
	run._request_window(String(w.name))
	var spam_ignored := w.is_open
	await _wait(HouseWindow.SLIDE_TIME + HouseWindow.COOLDOWN + 0.1)
	var lifted: bool = w.amount >= 1.0 and (w.get_node("Sash") as Node3D).position.y > HouseWindow.LIFT * 0.9
	# Out through the gap under the lifted sash: something solid stops you.
	var from := level.center(room) + Vector3.UP * (HouseWindow.SILL_Y + 0.2)
	var out := Vector3(-w.inward.x, 0, -w.inward.y)
	var q := PhysicsRayQueryParameters3D.create(from, from + out * 2.5, player.collision_mask)  # (what a body bumps into)
	var blocked := not player.get_world_3d().direct_space_state.intersect_ray(q).is_empty()
	run._request_window(String(w.name))
	var closed := not w.is_open
	await _wait(HouseWindow.SLIDE_TIME + HouseWindow.COOLDOWN + 0.1)
	_check("windows: E opens and closes a window, but not twice in a row; open, nobody climbs out",
			opened and spam_ignored and lifted and blocked and closed and w.amount <= 0.0,
			"opened=%s spam_ignored=%s lifted=%s blocked=%s closed=%s" % [opened, spam_ignored, lifted, blocked, closed])
	run.phase = was_phase
	player.alive = was_alive


## Doors: E opens and closes them (not spammable, not on anyone, not with
## the entity at it); the entity opens a closed door in its way and goes
## over a stable one; a closed door blocks its sight; a friend's flash
## dazzles you.
## Shut in a room with one way out: it goes to that doorway, leans in and
## smiles, then lunges, far too fast.
func _check_corner(run: Run, player: Player, entity: Entity) -> void:
	var L := run.level.layout
	var door := Vector3i(-1, -1, -1)
	var room := -1
	for i in L.rooms.size():
		if L.rooms[i].type == "hall":
			continue
		var rect: Rect2i = L.rooms[i].rect
		var doors := {}
		for z in range(rect.position.y, rect.end.y):
			for x in range(rect.position.x, rect.end.x):
				for d in HouseLayout.DIRS:
					var n := Vector3i(x + d.x, L.rooms[i].floor, z + d.y)
					if L.char_at(n) in ["D", "U", "X"]:
						doors[n] = true
		if doors.size() == 1 and L.char_at(doors.keys()[0]) == "D":
			door = doors.keys()[0]
			room = i
			break
	if room < 0:
		_check("shut in a room: (no dead end in this house)", true, "")
		return
	var dist := L.distances(door)
	var inside := door
	var outside := door
	for c: Vector3i in dist.keys():
		if L.room_at(c) == room and int(dist[c]) > int(dist.get(inside, 0)):
			inside = c
		elif L.room_at(c) != room and int(dist[c]) == 4 and outside == door:
			outside = c
	var was_phase := run.phase
	var was_alive := player.alive
	var was_processing := entity.is_physics_processing()
	run.phase = Run.Phase.PLAYING
	player.alive = true
	player.net_god = true
	entity.vanishing = false
	entity.gone = false
	entity.global_position = run.level.center(outside)
	entity.net_pos = entity.global_position
	entity._corner_cool = 0.0
	entity.target = player
	entity._start_chase("prueba")
	entity._clue_age = 0.0
	entity._clue_pos = player.global_position
	player.global_position = run.level.center(inside)
	entity.set_physics_process(true)
	await _wait(0.3)
	var went := entity.mode == Entity.Mode.CORNER
	var t := 0.0
	while entity._corner_t < 0.0 and t < 5.0 and entity.mode == Entity.Mode.CORNER:
		await _wait(0.1)
		t += 0.1
	var leaned := entity._corner_t >= 0.0 and entity.pose == Entity.Pose.PEEK and run.level.cell_of(entity.global_position) == door
	await _wait(Tuning.CORNER_STARE + 0.2)
	var lunged := entity.mode == Entity.Mode.CHASE and entity._burst > 0.0
	_check("shut in a room: it goes to the doorway, leans in smiling, then lunges", went and leaned and lunged,
			"went=%s leaned=%s (t=%.1f pose=%s at %s, door %s) lunged=%s mode=%s" % [went, leaned, t, Entity.Pose.keys()[entity.pose],
			run.level.cell_of(entity.global_position), door, lunged, Entity.Mode.keys()[entity.mode]])
	entity.resume()
	entity.set_physics_process(was_processing)
	player.net_god = false
	player.alive = was_alive
	run.phase = was_phase


## Waiting for it with the camcorder up, looking down the way it is coming
## (it was seen, it knows how you stand): it stops before it shows, and
## comes by a way you are not looking at; there it screams before it moves.
## Then the rest of what it learns.
func _check_wits(run: Run, player: Player, entity: Entity) -> void:
	var level := run.level
	entity.wits = EntityWits.new(entity)  # (a new night: nothing learned)
	var wits := entity.wits
	var was_phase := run.phase
	var was_alive := player.alive
	var was_processing := entity.is_physics_processing()
	run.phase = Run.Phase.PLAYING
	player.alive = true
	player.net_god = true
	player.leave_hide()
	player.set_physics_process(false)
	entity.set_physics_process(false)
	entity.vanishing = false
	entity.gone = false
	entity.enraged = false
	entity.hunt_only = false
	entity.cry_pending = false
	entity._grace = 0.0
	entity._recover = 0.0
	entity.state = Entity.State.STALKING
	var held := player.inventory.get_slot("right")
	player.has_camera = true
	player.inventory.set_slot("right", "camcorder")
	player.camcorder.battery = 100.0
	player.camcorder.force_held = true
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.2)
	var place := _wits_place(level, player, wits)
	_check("wits: somewhere to wait for it with another way round", not place.is_empty(), "")
	if not place.is_empty():
		player.global_position = level.center(place[0])
		player.set_view(place[2])
		entity.resume()
		entity.global_position = level.center(place[1])
		entity.net_pos = entity.global_position
		await _wait(0.1)
		wits.saw(player)
		entity._feints = 0
		entity.target = player
		entity._start_chase("prueba")
		entity._learn(player, true, false)
		entity._corner_cool = 60.0
		entity.set_physics_process(true)
		var shown := false       # did it come into the picture before it struck?
		var struck := false
		var moved_early := 0.0   # how far it ran before its scream was out
		var turned := false
		var t := 0.0
		var struck_at := Vector3.ZERO
		while t < 40.0 and not struck:
			await get_tree().physics_frame
			t += get_physics_process_delta_time()
			if not turned:
				entity._feint_cool = 0.0  # (rolls until it sees through you: it is a matter of chance)
			turned = turned or entity.mode == Entity.Mode.FLANK
			shown = shown or (entity.mode != Entity.Mode.CHASE and entity.flash_hits(player))
			struck = turned and entity.mode == Entity.Mode.CHASE
		var side := entity._flat(entity.global_position - player.global_position).normalized().dot(-player.global_transform.basis.z)
		struck_at = entity.global_position
		await _wait(Tuning.FLANK_TELL * 0.7)
		moved_early = entity.global_position.distance_to(struck_at)
		_check("wits: waited for with the camcorder up, it stops short of your view, comes another way and screams before it runs",
				turned and struck and not shown and moved_early < 0.05 and side < Tuning.WARY_CONE,
				"turned=%s struck=%s shown=%s moved=%.2f side=%.2f t=%.1f events=%s" % [turned, struck, shown, moved_early, side, t, entity.events.slice(0, 5)])
	entity.set_physics_process(false)
	# What it learns.
	var before := wits.wariness()
	wits.burned(Entity.Mode.LURK)
	var learns := wits.wariness() > before and wits.trust(Entity.Mode.LURK) < 1.0 and wits.trust(Entity.Mode.STALK) == 1.0
	for i in 20:
		wits.burned(Entity.Mode.LURK)
	_check("wits: each flash makes it warier, never certain; its stares get shorter, never too short",
			learns and wits.wariness() < 0.95 and wits.stare(2.0) >= 1.0, "%.2f %.2f" % [before, wits.wariness()])
	wits.saw(player)
	var ahead := player.camera.global_position - player.global_transform.basis.z * 3.0
	var aimed := wits.aims_at(player, ahead)
	var behind := wits.aims_at(player, player.camera.global_position + player.global_transform.basis.z * 3.0)
	wits.flash_spent(player)
	_check("wits: with your flash spent, or your back to it, you are not waiting for it", aimed and not behind and not wits.aims_at(player, ahead),
			"aimed=%s behind=%s" % [aimed, behind])
	wits.found_hiding(HideSpot.Kind.BED)
	_check("wits: finding people in hiding places, it looks into more of them", wits.hides_to_check() > 2, "")
	entity.wits = EntityWits.new(entity)
	entity.wits.cunning = false
	player.camcorder.force_held = false
	player.inventory.set_slot("right", held)
	player.net_god = false
	player.alive = was_alive
	player.set_physics_process(true)
	run.phase = was_phase
	entity.resume()
	entity.set_physics_process(was_processing)


## [where to stand, where it starts, which way to look]: the way from it to
## you comes into your view, and there is another one that does not.
func _wits_place(level: Level, player: Player, wits: EntityWits) -> Array:
	var cells: Array = level.layout.distances(level.nearest_walkable(level.cell_of(level.center(level.spots_of("P")[0])))).keys()
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in 400:
		var me: Vector3i = cells[rng.randi() % cells.size()]
		var its: Vector3i = cells[rng.randi() % cells.size()]
		if me.y != 0 or its.y != 0:
			continue
		var path := level.path(its, me)
		if path.size() < 7 or path.size() > 16:
			continue
		player.global_position = level.center(me)
		wits.saw(player)
		var at := wits.entry(player, path)
		if at < 2 or level.center(path[at]).distance_to(level.center(me)) < 2.5 or wits.in_line(player, level.center(its)):
			continue
		var to := level.center(path[at]) - level.center(me)
		player.set_view(atan2(-to.x, -to.z))
		wits.saw(player)
		var round_way := wits.route(player, its, me)
		if wits.aims_at(player, level.center(path[at])) and wits.exposed_steps == 0 and round_way.size() <= 24:
			return [me, its, atan2(-to.x, -to.z)]
	return []


## Many places it can find you from with its head, worked out at once:
## (finds, how many of them its head stops short of your face).
func _neck_faces(player: Player, entity: Entity) -> Vector2i:
	var level := entity.level
	var space := entity.get_world_3d().direct_space_state
	var was_light := player.net_light
	var tally := Vector2i.ZERO
	player.net_light = true
	for c: Vector3i in level.layout.distances(level.nearest_walkable(level.cell_of(entity.global_position))).keys():
		if level.char_at(c) == "D":
			continue
		entity.global_position = level.center(c)
		entity._set_mode(Entity.Mode.WANDER, 0.0, "prueba")
		if not entity._start_neck():
			continue
		player.global_position = level.center(level.cell_of(entity._neck_curve[entity._neck_curve.size() - 1]))
		while entity.neck_reach < entity._neck_len and not entity._head_sees(space, player):
			entity.neck_reach = minf(entity._neck_len, entity.neck_reach + 0.4)
		if not entity._head_sees(space, player):
			continue
		entity._neck_to_face(player)
		var reach := entity.neck_reach + Tuning.NECK_LUNGE_SPEED * Tuning.NECK_LUNGE_MAX
		var tip := EntityNeck.point_at(entity._neck_curve, minf(reach, entity._neck_len))
		tally += Vector2i(1, 1 if tip.distance_to(player.camera.global_position) >= 1.3 else 0)
	player.net_light = was_light
	return tally


## Its neck (Mode.NECK): from where it stands, the head goes along the
## ceiling at most two rooms away, never through a shut door (only over one,
## through its broken window) nor under boards; with nobody there it pulls
## it back and goes on. With someone there, the head finds them: it stays
## still a moment, screams, comes along its neck far too fast, and chases.
func _check_neck(run: Run, player: Player, entity: Entity) -> void:
	var level := run.level
	var L := level.layout
	var was_phase := run.phase
	var was_alive := player.alive
	var was_processing := entity.is_physics_processing()
	run.phase = Run.Phase.PLAYING
	player.alive = true
	player.net_god = true
	player.set_physics_process(false)
	entity.set_physics_process(false)
	entity.vanishing = false
	entity.gone = false
	entity.state = Entity.State.STALKING
	entity.enraged = false
	entity.hunt_only = false
	entity._grace = 0.0
	entity.cry_pending = false
	var space := entity.get_world_3d().direct_space_state
	var away := Vector3(-60.0, -40.0, -60.0)  # (nobody anywhere near)
	# A spot it can reach out from, whose far end it cannot see from there.
	var start := Vector3i(-1, -1, -1)
	var route: Array[Vector3i] = []
	for c: Vector3i in L.distances(L.nearest_walkable(level.cell_of(run.level.center(Vector3i(1, 0, 1))))).keys():
		if c.y != 0 or L.char_at(c) == "D":
			continue
		entity.global_position = level.center(c)
		entity._set_mode(Entity.Mode.WANDER, 0.0, "prueba")
		var r := entity._neck_route()
		if r.size() < Tuning.NECK_MIN_STEPS:
			continue
		var tip := level.center(r[r.size() - 1]) + Vector3.UP * 1.15
		if entity._clear(space, entity.global_position + Vector3.UP * Entity.EYE, tip):
			continue
		start = c
		route = r
		break
	if start.x < 0:
		_check("neck: (nowhere to reach out from in this house)", true, "")
	else:
		# The route itself.
		var rooms := 0
		var last := L.room_at(start)
		var bad := ""
		for c in route:
			var r := L.room_at(c)
			if r >= 0 and r != last:
				rooms += 1
				last = r
			if L.char_at(c) == "U" or c.y != start.y:
				bad = "under boards / other floor at %s" % c
			var door := level.door_at(c)
			if door and not door.is_open and not door.transom:
				bad = "through a shut door at %s" % c
		_check("neck: its route goes at most two rooms away, along the house (not through shut doors or boards)",
				rooms >= 1 and rooms <= Tuning.NECK_ROOMS and bad == "" and route.size() <= Tuning.NECK_MAX_STEPS,
				"rooms=%d steps=%d %s" % [rooms, route.size(), bad])
		var tally := _neck_faces(player, entity)
		_check("neck: wherever it finds you, its head gets to your face (past the top of a doorway too)",
				tally.x > 50 and tally.y <= tally.x * 0.05, "%d finds, %d stopped short" % [tally.x, tally.y])
		_check("neck: it is drawn where it is, not off by where its body was", entity._neck_out == null \
				or entity._neck_out.global_transform.is_equal_approx(Transform3D.IDENTITY), "")
		# Its head has room all along the ways it takes (not through walls,
		# frames, furniture: user 2026-12-25).
		var room := EntityNeck.head_query()
		(room.shape as CapsuleShape3D).radius = 0.15
		(room.shape as CapsuleShape3D).height = 0.52
		var points := 0
		var touching := 0
		for i in 12:
			entity.global_position = level.center(start)
			entity._set_mode(Entity.Mode.WANDER, 0.0, "prueba")
			if not entity._start_neck():
				continue
			var along := 0.6
			while along < entity._neck_len:
				points += 1
				touching += int(not EntityNeck.fits(space, room, EntityNeck.point_at(entity._neck_curve, along)))
				along += 0.2
		_check("neck: its head does not go through things", points > 100 and touching <= points * 0.04,
				"%d of %d touching" % [touching, points])
		# Nobody there: out, a look about, back, and on with what it was doing.
		player.global_position = away
		entity.global_position = level.center(start)
		entity.net_pos = entity.global_position
		entity._set_mode(Entity.Mode.WANDER, 0.0, "prueba")
		var body_at := entity.global_position
		var started := entity._start_neck()
		entity._neck_cool = 9999.0
		entity.set_physics_process(true)
		var far := 0.0
		var t := 0.0
		while entity.mode == Entity.Mode.NECK and t < 30.0:
			await _wait(0.1)
			t += 0.1
			if entity.head_pos() != Vector3.INF:
				far = maxf(far, entity.head_pos().distance_to(body_at))
		var stayed := entity.global_position.distance_to(body_at) < 0.3 or entity.mode != Entity.Mode.NECK
		await _wait(0.2)
		# Its head back on its own neck, as always (it was left hanging where
		# the long neck had put it).
		var head_home := entity._model == null or (entity._model._head.position.distance_to(Vector3(0, EntityModel.NECK, 0)) < 0.01 \
				and entity._model._head.global_position.distance_to(entity.global_position) < 2.6)
		_check("neck: afterwards its head is back on its own neck (a normal neck)", head_home,
				"head at %s, body at %s" % [entity._model._head.global_position if entity._model else Vector3.ZERO, entity.global_position])
		_check("neck: with nobody there, it stands still, its head goes rooms away, silently, then it pulls it back",
				started and far > 4.0 and entity.mode == Entity.Mode.WANDER and entity.neck_path.is_empty() and stayed,
				"started=%s far=%.1f m t=%.1f mode=%s phase=%s reach=%.1f state=%s events=%s" % [started, far, t, Entity.Mode.keys()[entity.mode],
				Entity.Neck.keys()[entity.neck_phase], entity.neck_reach, Entity.State.keys()[entity.state], entity.events.slice(0, 4)])
		# Someone at the far end: found.
		entity.set_physics_process(false)
		entity.global_position = level.center(start)
		entity.net_pos = entity.global_position
		entity._set_mode(Entity.Mode.WANDER, 0.0, "prueba")
		entity._start_neck()
		var end := entity._neck_curve[entity._neck_curve.size() - 1]
		player.global_position = level.center(level.cell_of(end))
		# Facing somewhere with room for it (nose to a wall, there is no
		# "before your eyes": it comes as near as it can).
		var facing := EntityNeck.head_query()
		for turn in 4:
			player.set_view(turn * PI * 0.5)
			player.force_update_transform()
			var eye := player.camera.global_position
			var ahead := eye + entity._flat(-entity._view_of(player).basis.z).normalized() * Tuning.NECK_LUNGE_GAP
			if EntityNeck.fits(space, facing, ahead) and entity._clear(space, eye, ahead):
				break
		player.light_on = true
		entity.set_physics_process(true)
		var stared := false
		var still := true
		var snapped := false
		var waited := false
		var turned := 0.0
		var before_eyes := false
		var face_gap := INF
		t = 0.0
		var prev := entity.global_position
		while entity.mode == Entity.Mode.NECK and t < 20.0:
			await _wait(0.1)
			t += 0.1
			if entity.neck_phase == Entity.Neck.STARE:
				stared = true
				if entity.head_pos() != Vector3.INF:
					face_gap = minf(face_gap, entity.head_pos().distance_to(player.camera.global_position))
				# There, before their eyes; they look away: it waits for them.
				if turned == 0.0 and face_gap < 1.3 and entity._neck_seen_by(player):
					before_eyes = true
					entity._neck_still = 0.0
					player.set_view(player.rotation.y + PI)
					turned = t
				elif turned > 0.0 and not waited and t - turned > Tuning.NECK_STARE + 0.3:
					waited = true
					player.set_view(player.rotation.y + PI)
			if entity.neck_phase == Entity.Neck.SNAP:
				snapped = true
			if entity.neck_phase >= Entity.Neck.STARE:
				still = still and entity.global_position.distance_to(prev) < 0.01
			prev = entity.global_position
		var charging := entity.mode == Entity.Mode.CHASE and entity.target == player and entity._charge > 0.0 and entity.grinning
		_check("neck: its head comes right before your eyes, and waits there till you look", before_eyes and waited and snapped,
				"before_eyes=%s waited=%s snapped=%s t=%.1f" % [before_eyes, waited, snapped, t])
		# It comes from its body, at you, faster than you can run. (You run
		# away along its way so it has room to show its pace.)
		var top_speed := 0.0
		prev = entity.global_position
		var sounds_before := entity.sounds.size()
		var first_sound := entity.sounds[0] if not entity.sounds.is_empty() else ""
		for i in 12:
			await _wait(0.1)
			top_speed = maxf(top_speed, _flat_len(entity.global_position - prev) / 0.1)
			prev = entity.global_position
		var silent := entity.sounds.is_empty() or entity.sounds[0] == first_sound
		_check("neck: its head finds you, comes down to your face, it stays still, the neck whips back and it charges grinning, silent, faster than you run",
				stared and face_gap < 1.3 and still and snapped and charging and top_speed > Tuning.SPRINT_SPEED and entity.neck_path.is_empty() and silent,
				"stared=%s face_gap=%.2f still=%s snapped=%s charging=%s top=%.1f m/s mode=%s silent=%s (%s)" % [stared, face_gap, still, snapped, charging, top_speed,
				Entity.Mode.keys()[entity.mode], silent, entity.sounds.slice(0, 3)])
	entity.resume()
	entity.set_physics_process(was_processing)
	player.set_physics_process(true)
	player.net_god = false
	player.alive = was_alive
	run.phase = was_phase


## Enough of them (Director.menace): it goes away to the far end, silent and
## no faster than ever, deaf to noises; only traces of it are left near the
## player; then it comes back.
func _check_retreat(run: Run, player: Player, entity: Entity) -> void:
	var level := run.level
	var was_phase := run.phase
	var was_alive := player.alive
	var was_processing := entity.is_physics_processing()
	run.phase = Run.Phase.PLAYING
	player.alive = true
	player.net_god = true
	player.set_physics_process(false)
	entity.set_physics_process(false)
	entity.vanishing = false
	entity.gone = false
	entity.state = Entity.State.STALKING
	entity.enraged = false
	entity.hunt_only = false
	entity.cry_pending = false
	entity._grace = 0.0
	entity._recover = 0.0
	var spot := level.layout.nearest_walkable(level.cell_of(level.center(Vector3i(1, 0, 1))))
	player.global_position = level.center(spot)
	player.light_on = false
	# Eight steps off, unaware: near enough to weigh on them.
	var dist := level.layout.distances(spot)
	for c: Vector3i in dist.keys():
		if int(dist[c]) == Tuning.MENACE_STEPS and c.y == 0 and level.layout.room_at(c) != level.layout.room_at(spot) \
				and not entity._clear(entity.get_world_3d().direct_space_state, level.center(c) + Vector3.UP * 1.4, level.center(spot) + Vector3.UP * 1.4):
			entity.global_position = level.center(c)
			break
	entity.net_pos = entity.global_position
	entity.resume()
	entity._set_mode(Entity.Mode.WANDER, 0.0, "prueba")
	entity.director.menace = Tuning.MENACE_FULL - 0.1
	entity.director.hold(60.0)
	entity.set_physics_process(true)
	var t := 0.0
	while entity.mode != Entity.Mode.RETREAT and t < 15.0:
		await _wait(0.1)
		t += 0.1
	var left := entity.mode == Entity.Mode.RETREAT and entity.quiet
	var top := 0.0
	var prev := entity.global_position
	var deaf := true
	entity.director._trace_in = 0.0
	entity.hear(player.global_position, 999.0)
	t = 0.0
	while not entity._in_lair and t < 45.0:
		await _wait(0.2)
		t += 0.2
		var moved := entity.global_position - prev
		if absf(moved.y) < 0.02:
			top = maxf(top, _flat_len(moved) / 0.2)
		prev = entity.global_position
		deaf = deaf and entity.mode == Entity.Mode.RETREAT
	var away := entity.steps_to(player.global_position)
	_check("retreat: after enough of it, it leaves for the far end of the house, silent, deaf to noises, no faster than it ever goes",
			left and deaf and entity._in_lair and away > Tuning.RETREAT_KEEP_OFF and top < Tuning.SPRINT_SPEED * 1.3,
			"left=%s deaf=%s there=%s %d steps top=%.1f m/s events=%s" % [left, deaf, entity._in_lair, away, top, entity.events.slice(0, 4)])
	# Traces: several, at least one of footprints near the player.
	var since := entity._soot._clock
	for i in 12:
		entity.director._trace_in = 0.0
		await _wait(0.1)
	_check("retreat: meanwhile its footprints turn up near them", _marks_near(entity, player, since) > 3, "%d" % _marks_near(entity, player, since))
	entity._mode_left = 0.1
	await _wait(0.4)
	_check("retreat: then it comes back, calm again", entity.mode != Entity.Mode.RETREAT and entity.director.menace < 5.0 and not entity.quiet,
			"mode=%s menace=%.1f quiet=%s" % [Entity.Mode.keys()[entity.mode], entity.director.menace, entity.quiet])
	entity.director.menace = -9999.0
	entity.resume()
	entity.set_physics_process(was_processing)
	player.set_physics_process(true)
	player.net_god = false
	player.alive = was_alive
	run.phase = was_phase


## Marks left since `since` (EntitySoot's clock) within a few rooms of `p`.
func _marks_near(entity: Entity, p: Player, since: float) -> int:
	return entity._soot._marks.filter(func(m: Array) -> bool: return m[1] >= since and (m[0] as Decal).visible \
			and (m[0] as Decal).global_position.distance_to(p.global_position) < 14.0).size()


## Running at you, about to reach you: its face, on camera only.
func _check_face(run: Run, player: Player, entity: Entity) -> void:
	var level := run.level
	var was_alive := player.alive
	player.alive = true
	var held := player.inventory.get_slot("right")
	player.has_camera = true
	player.inventory.set_slot("right", "camcorder")
	player.camcorder.battery = 100.0
	entity.set_physics_process(false)
	entity.vanishing = false
	entity.gone = false
	entity.state = Entity.State.STALKING
	var space := entity.get_world_3d().direct_space_state
	var cell := level.layout.nearest_walkable(Vector3i(1, 0, 1))
	for c: Vector3i in level.layout.distances(cell).keys():
		if level.layout.is_walkable(c + Vector3i(0, 0, 2)) \
				and entity._clear(space, level.center(c) + Vector3.UP * 1.4, level.center(c + Vector3i(0, 0, 2)) + Vector3.UP * 1.4):
			cell = c
			break
	player.global_position = level.center(cell)
	player.set_view(PI, 0.0)
	entity.global_position = level.center(cell) + Vector3(0, 0, 1.8)
	entity.net_pos = entity.global_position
	entity._set_mode(Entity.Mode.CHASE, 0.0, "prueba")
	entity._face_cool = 0.0
	player.camcorder.force_held = false
	await _wait(0.8)
	var unseen := entity.face_clear
	entity._face_cool = 0.0
	player.camcorder.force_held = true
	var seen := 0.0
	for i in 15:
		await _wait(0.1)
		seen = maxf(seen, entity.face_clear)
	_check("its face shows for the moment before it strikes, on camera, and then no more",
			unseen == 0.0 and seen > 0.95 and entity.face_clear < 0.05, "naked eye %.2f, on camera %.2f, after %.2f" % [unseen, seen, entity.face_clear])
	player.camcorder.force_held = false
	entity._set_mode(Entity.Mode.WANDER, 0.0, "prueba")
	entity.resume()
	player.inventory.set_slot("right", held)
	player.alive = was_alive


## The false notice: the same as the true one but for one rule, and never
## the same one two nights running.
func _check_false_notice(run: Run) -> void:
	var tv := run.tv
	var was := [Settings.last_false_rule, tv.state, tv.false_rule, tv.powered]
	tv._show_rules(false)
	var truth := tv.text().split("\n")
	var look := [tv._title.text, tv._crawl.text, tv._audio.volume_db]
	var ok := true
	var seen := {}
	for night in 40:
		var last: int = Settings.last_false_rule
		tv.set_corrupted()
		tv._show_rules(true)
		var lie := tv.text().split("\n")
		var changed := 0
		for i in mini(truth.size(), lie.size()):
			changed += int(truth[i] != lie[i])
		seen[tv.false_rule] = true
		ok = ok and lie.size() == truth.size() and changed == 1 and tv.false_rule != last \
				and look == [tv._title.text, tv._crawl.text, tv._audio.volume_db]
	_check("the false notice is the true one with a single rule changed, another one each night",
			ok and seen.size() == TvBroadcast.FALSE_RULES.size(), "ok=%s rules seen=%s" % [ok, seen.keys()])
	Settings.last_false_rule = was[0]
	Settings.save()
	tv.state = was[1]
	tv.false_rule = was[2]
	tv._apply_state()
	if not was[3]:
		tv.power_off()


func _flat_len(v: Vector3) -> float:
	return Vector2(v.x, v.z).length()


func _check_doors(main: Node, run: Run, player: Player, entity: Entity) -> void:
	var level := run.level
	var full: Door = null
	var windowed: Door = null
	for d in level.doors:
		if d.transom and windowed == null:
			windowed = d
		elif not d.transom and full == null:
			full = d
	_check("doors: the house has doors, some with a broken window over them", full != null and windowed != null and level.doors.size() >= 3,
			"%d doors" % level.doors.size())
	if full == null:
		return
	# (The night may be over by now: back to playing, alive, for these.)
	var was_phase := run.phase
	var was_alive := player.alive
	run.phase = Run.Phase.PLAYING
	player.alive = true
	player.net_god = true
	entity.set_physics_process(false)
	var a: Vector3i = full.cell - Vector3i(full.axis.x, 0, full.axis.y)
	var b: Vector3i = full.cell + Vector3i(full.axis.x, 0, full.axis.y)
	# A player opens and closes it; twice in a row does nothing (cooldown).
	full.set_open.rpc(false)
	full._cool = 0.0
	full.amount = 0.0
	player.global_position = level.center(a)
	entity.global_position = level.center(a) + Vector3(0, 0, 0) + Vector3(40, 0, 40)
	run._request_door(String(full.name))
	var opened := full.is_open
	run._request_door(String(full.name))
	var spam_ignored := full.is_open
	await _wait(Door.SWING_TIME + Door.COOLDOWN + 0.1)
	run._request_door(String(full.name))
	var closed := not full.is_open
	await _wait(Door.SWING_TIME + Door.COOLDOWN + 0.1)
	_check("doors: E opens and closes a door, but not twice in a row", opened and spam_ignored and closed, "opened=%s spam_ignored=%s closed=%s phase=%d alive=%s" % [opened, spam_ignored, closed, run.phase, player.alive])
	# It can be shut in its face, but not with it in the doorway.
	full.set_open.rpc(true)
	full._cool = 0.0
	full.amount = 1.0
	var old_state := entity.state
	entity.state = Entity.State.STALKING
	entity.global_position = level.center(full.cell)
	run._request_door(String(full.name))
	var held := full.is_open
	full._cool = 0.0
	full.amount = 1.0
	entity.global_position = level.center(b)
	run._request_door(String(full.name))
	_check("doors: shut in its face, but not with it in the doorway", held and not full.is_open, "held=%s open=%s" % [held, full.is_open])
	# Closed, it blocks the entity's sight; it opens it to come through.
	full.set_open.rpc(false)
	full._cool = 0.0
	full.amount = 0.0
	full._apply()
	await get_tree().physics_frame
	await get_tree().physics_frame
	player.global_position = level.center(a)
	entity.global_position = level.center(b)
	var space := level.get_world_3d().direct_space_state
	var blind := not entity._can_see(space, player)
	entity._path.clear()
	entity._repath = 0.0
	var through := false
	for i in 240:
		entity._walk_to(level.center(a), Tuning.ENTITY_SPEED * 0.05, 0.05)
		await get_tree().process_frame
		if level.cell_of(entity.global_position) == a:
			through = true
			break
	_check("doors: closed, it hides you; the entity opens it and comes through", blind and full.is_open and through,
			"blind=%s open=%s through=%s" % [blind, full.is_open, through])
	# A broken window over the door: through it, the door stays shut.
	if windowed:
		var da: Vector3i = windowed.cell - Vector3i(windowed.axis.x, 0, windowed.axis.y)
		var db: Vector3i = windowed.cell + Vector3i(windowed.axis.x, 0, windowed.axis.y)
		windowed.set_open.rpc(false)
		windowed.amount = 0.0
		windowed._apply()
		entity.global_position = level.center(db)
		entity._path.clear()
		entity._repath = 0.0
		entity.on_ceiling = false
		entity._over_door = false
		var over := false
		var crossed := false
		var up_at := -1.0  # how far from the door it went up
		for i in 240:
			entity._walk_to(level.center(da), Tuning.ENTITY_SPEED * 0.05, 0.05)
			entity._door_guard()
			if entity.on_ceiling and up_at < 0.0:
				up_at = entity.global_position.distance_to(windowed.global_position)
			over = over or entity.on_ceiling
			await get_tree().process_frame
			if level.cell_of(entity.global_position) == da:
				crossed = true
				break
		# Past it, it stays up there a while, then comes down.
		var still_up := entity.on_ceiling
		var down := false
		for i in 180:
			entity._door_guard()
			await get_tree().physics_frame
			if not entity.on_ceiling:
				down = true
				break
		_check("doors: with a broken window over it, it goes up well before it, through the window, stays up a while, the door stays shut",
				crossed and over and up_at > 0.9 and still_up and down and not windowed.is_open,
				"crossed=%s up %.2f m before still_up=%s down=%s open=%s" % [crossed, up_at, still_up, down, windowed.is_open])
	entity.state = old_state
	entity.set_physics_process(true)
	# A friend's flash in your eyes.
	var friend := (load("res://scenes/player.tscn") as PackedScene).instantiate() as Player
	friend.setup(77, "Amigo", Net.COLORS[1], false)
	main.world.add_child(friend)
	var line := level.find_line(4)  # a straight free run of cells
	var spot: Vector3i = line[0]
	var ld: Vector2i = line[1]
	player.global_position = level.center(spot)
	player.set_view(atan2(-ld.x, -ld.y))
	await get_tree().physics_frame
	var ahead := player.global_position - player.global_transform.basis.z * 2.0
	friend.global_position = ahead
	friend.net_pos = ahead
	friend.net_yaw = player.rotation.y + PI  # looking back at us
	friend.rotation.y = friend.net_yaw
	await get_tree().physics_frame
	var power := run._dazzle(player, friend)
	friend.net_yaw = player.rotation.y  # its back to us
	friend.rotation.y = friend.net_yaw
	await get_tree().physics_frame
	var back := run._dazzle(player, friend)
	_check("flash: a friend looking at it is dazzled, one with their back to it is not", power > 0.3 and back == 0.0,
			"power=%.2f back=%.2f" % [power, back])
	friend.queue_free()
	run.phase = was_phase
	player.alive = was_alive
	player.net_god = false
