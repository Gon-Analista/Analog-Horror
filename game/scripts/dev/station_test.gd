class_name StationTest
extends Node
## Dev: the second night (Canal 9, the Presentadora). Checks its rules
## headless, or takes a tour of screenshots:
##   godot --headless --path game -- --station --smoke
##   godot --path game -- --station --shots <absolute dir>
## Lines as SmokeTest's ("SMOKE ok ..." / "SMOKE FAIL ...").

var _fails := 0


func run_test(main: Node, shots_dir: String) -> void:
	var player: Player = main.player
	var pr := main.entity as Presenter
	var run: Run = main.run
	var level: Level = run.level
	await get_tree().physics_frame
	if shots_dir != "":
		await _tour(main, shots_dir)
		get_tree().quit()
		return
	if OS.get_cmdline_user_args().has("--soak"):
		await _soak(run, player, pr, level)
		get_tree().quit(1 if _fails > 0 else 0)
		return
	_check_generation()
	_check_build(level)
	player.net_god = false
	var voices: VoiceChat = main.get_node("VoiceChat")
	var night: StationNight = main.get_node("UILayer/StationNight")

	await _check_speaker(night, pr)

	# On the show's set until the first master is taken.
	var tapes := run.get_tree().get_nodes_in_group("pickups").filter(func(p: Node) -> bool: return (p as Pickup).kind == Pickup.Kind.TAPE)
	_check("the masters are on the shelves from the start (%d)" % tapes.size(), tapes.size() >= run.tapes_needed and (tapes[0] as Pickup).master, "")
	var here := level.cell_of(pr.global_position)
	_check("she waits on the show's set", pr.state == Entity.State.DORMANT and level.layout.room_type_at(here) == "studio", level.layout.room_type_at(here))
	run._request_pickup(String((tapes[0] as Pickup).name))
	await get_tree().physics_frame
	_check("the first master puts the show on the air", night._queue.any(func(q: Array) -> bool: return q[0] == "pr_hello") or night._clips.has("pr_hello"), str(night._queue))
	_check("the first master wakes her", pr.state == Entity.State.STALKING, Entity.State.keys()[pr.state])
	pr._round_in = 999.0

	var line := level.find_line(8)
	var start: Vector3i = line[0]
	var dir: Vector2i = line[1]
	var ahead := func(n: int) -> Vector3: return level.center(start + Vector3i(dir.x * n, 0, dir.y * n))
	var face := atan2(-dir.x, -dir.y)

	# Between rounds she hunts what she sees.
	player.global_position = level.center(start)
	player.set_view(face)
	player.light_on = true
	_reset(pr, ahead.call(6))
	await get_tree().physics_frame
	pr._facing = Vector3(-dir.x, 0, -dir.y)
	pr._sense_pr(run.alive_players())
	var saw := pr._seen.has(player) and pr._clue_player == player and pr._clue_precise
	await _wait(0.4)
	var eye := pr.global_position + Vector3.UP * 1.65
	var chest := player.global_position + Vector3.UP * 1.15
	_check("she sees you (lit, 6 m, in front) and comes", saw and pr.mode == Entity.Mode.CHASE,
			"clue=%s mode=%s d=%.1f light=%s dot=%.2f clear=%s game=%s alive=%s" % [_name(pr._clue_player), Entity.Mode.keys()[pr.mode], eye.distance_to(chest), player.net_light,
			pr._flat(chest - eye).normalized().dot(pr._facing), pr._clear(pr.get_world_3d().direct_space_state, eye, chest), Presenter.Game.keys()[pr.game], player.alive])

	# Lost from sight she does not let go at once: she keeps running where
	# you were going for a moment, then says so and looks.
	pr._clue_age = 1.6
	pr._clue_seen = true
	await get_tree().physics_frame
	var kept := pr.mode == Entity.Mode.CHASE
	pr._clue_age = Presenter.CHASE_MEMORY + 0.2
	await get_tree().physics_frame
	_check("lost from sight, she keeps after you a moment, then looks", kept and pr.mode != Entity.Mode.CHASE,
			"kept=%s mode=%s" % [kept, Entity.Mode.keys()[pr.mode]])

	# The flash freezes her like a paused tape; the next one, a moment later, does nothing.
	player.net_god = true  # (once she moves again she reaches you: a catch only lets go)
	_reset(pr, ahead.call(5))
	player.global_position = level.center(start)
	player.set_view(face)
	pr._facing = Vector3(-dir.x, 0, -dir.y)
	pr._sense_pr(run.alive_players())
	await _wait(0.2)
	var hit := pr.flash_hits(player)
	if hit:
		pr.flashed(player)
	var still_at := pr.global_position
	await _wait(1.2)
	var held := pr.paused and pr.global_position.distance_to(still_at) < 0.01 and player.alive
	var again := pr.flash_hits(player)
	await _wait(Presenter.FREEZE_TIME)
	_check("the flash freezes her (a paused tape), then she moves again; no chaining", hit and held and not again and not pr.paused,
			"hit=%s held=%s again=%s paused=%s" % [hit, held, again, pr.paused])
	player.global_position = level.center(start)
	_reset(pr, level.center(_far_cell(level, level.cell_of(player.global_position))))
	await _wait(0.3)
	player.net_god = false

	# «Canal 9 dice»: an order by name, obeyed or not; a trap; freeze.
	player.light_on = false
	var far := _far_cell(level, level.cell_of(player.global_position))
	_reset(pr, level.center(far))
	var lost := await _order(pr, player, "crouch", true, func() -> void: player._set_crouch(true))
	_check("«Canal 9 dice: agáchate» and you crouch: you do not lose", not lost, "")
	player._set_crouch(false)
	await _wait(0.3)
	lost = await _order(pr, player, "crouch", true, func() -> void: pass)
	_check("«Canal 9 dice: agáchate» and you do not: you lose", lost, "")
	lost = await _order(pr, player, "crouch", false, func() -> void: player._set_crouch(true))
	_check("«¡Agáchate!» without «Canal 9 dice» and you crouch: a trap, you lose", lost, "")
	player._set_crouch(false)
	await _wait(0.3)
	lost = await _order(pr, player, "crouch", false, func() -> void: pass)
	_check("«¡Agáchate!» without «Canal 9 dice» and you do nothing: you do not lose", not lost, "")
	lost = await _order(pr, player, "freeze", true, func() -> void: _jog(player, start, dir, Presenter.ORDER_CHECK + 1.0))
	_check("«Canal 9 dice: todos quietos» and you move: you lose", lost, "")
	var station_says := "Canal 9 dice" if TranslationServer.get_locale().begins_with("es") else "Channel 9 says"
	_check("the orders are said by name, with and without «Canal 9 dice»",
			night.order_text("crouch", player.display_name, true).contains(station_says) and not night.order_text("crouch", player.display_name, false).contains(station_says)
			and night.order_text("crouch", player.display_name, false).contains(player.display_name), "")

	# Losing a round: marked, she knows where you are and comes.
	_reset(pr, level.center(far))
	player.global_position = level.center(start)
	pr.game = Presenter.Game.SIMON
	pr._round_losers.assign([player])
	pr._end_round("prueba")
	await _wait(0.5)
	_check("lose a round: marked, she comes for you from across the building", pr.is_marked(player) and pr.marked_ids.has(player.peer_id)
			and pr.mode == Entity.Mode.CHASE and pr.target == player, "marked=%s mode=%s" % [pr.is_marked(player), Entity.Mode.keys()[pr.mode]])
	_check("you see that you lost", night.banner_text().contains(tr("HAS PERDIDO: VA A POR TI")), night.banner_text())
	pr._marked.clear()
	pr._go(Entity.Mode.WANDER, "prueba")

	# Hide-and-seek, she hides: she is gone, then far off; found close, in view.
	_reset(pr, ahead.call(3))
	pr._start_round(run.alive_players(), Presenter.Game.FIND)
	await get_tree().process_frame
	await get_tree().process_frame  # (her _process has run)
	var gone := not pr.visible
	var away := pr.global_position.distance_to(player.global_position)
	pr.game_left = 0.05
	await _wait(0.3)
	_check("«¡Escondite!»: she vanishes and hides far off (%.0f m)" % away, gone and away > 8.0 and pr.game == Presenter.Game.FIND and pr.game_phase == 1 and pr.visible,
			"gone=%s game=%s phase=%d visible=%s" % [gone, Presenter.Game.keys()[pr.game], pr.game_phase, pr.visible])
	var spot := pr.global_position
	var near := level.nearest_walkable(level.cell_of(spot + pr._facing * -1.5))
	player.global_position = level.center(near)
	var to := spot + Vector3.UP * 1.3 - (player.global_position + Vector3.UP * 1.6)
	player.set_view(atan2(-to.x, -to.z), clampf(atan2(to.y, Vector2(to.x, to.z).length()), -0.8, 0.8))
	await _wait(0.4)
	_check("you find her: a commercial break, she stands frozen", pr.game == Presenter.Game.AD, "game=%s" % Presenter.Game.keys()[pr.game])
	var frozen_at := pr.global_position
	await _wait(1.0)
	_check("in the break she does not move", pr.global_position.distance_to(frozen_at) < 0.01 and pr.look == PresenterModel.Pose.DORMANT, "")
	player.global_position = level.center(start)  # (out of her way before the break ends)
	_reset(pr, level.center(far))
	pr.game = Presenter.Game.AD
	pr.game_left = 0.05
	await _wait(0.2)

	# Silence in the studio: whoever talks loses.
	_reset(pr, level.center(far))
	pr._start_round(run.alive_players(), Presenter.Game.QUIET)
	await _wait(3.2)
	await _talk(voices, player, 0.5)
	_check("«¡Silencio en el plató!» and you talk: you lose", pr._round_losers.has(player), "")
	pr._round_losers.clear()
	pr.game_left = 0.05
	await _wait(0.3)
	pr._marked.clear()
	_check("silent until the end: a commercial break", pr.game == Presenter.Game.AD, "game=%s" % Presenter.Game.keys()[pr.game])
	pr.game_left = 0.05
	await _wait(0.2)

	# Pilla-pilla: she counts, then runs at you knowing where you are;
	# hiding does not save you. (Immortal here: a catch only lets go.)
	var caught_by := []
	pr.caught.connect(func(p: Player) -> void: caught_by.append(p))
	player.net_god = true
	_reset(pr, level.center(level.nearest_walkable(level.cell_of(pr.global_position))))
	var best: HideSpot = null
	var dist := level.layout.distances(level.nearest_walkable(level.cell_of(pr.global_position)), "U")
	for s in level.hide_spots:
		if dist.has(s.access) and (best == null or int(dist[s.access]) < int(dist[best.access])):
			best = s
	player.global_position = level.center(best.access)
	player.hide_in(best)
	await _wait(0.5)
	pr._start_round(run.alive_players(), Presenter.Game.TAG)
	var counting := pr.game_phase == 0
	pr.game_left = 0.05
	Engine.time_scale = 3.0
	var t := 0.0
	while t < 30.0 and caught_by.is_empty() and pr.game == Presenter.Game.TAG:
		await _wait(0.25)
		t += 0.25
	Engine.time_scale = 1.0
	_check("«¡Pilla-pilla!»: she counts, then comes for you and pulls you out of hiding (%d steps off)" % int(dist[best.access]),
			counting and caught_by.has(player), "caught=%s t=%.0f game=%s" % [caught_by.has(player), t, Presenter.Game.keys()[pr.game]])
	player.leave_hide()
	pr._round_losers.clear()
	pr.game = Presenter.Game.NONE
	pr.game_phase = 0
	pr._marked.clear()
	pr._pulling.clear()
	await _wait(0.3)

	# Hiding in front of her does not work: she saw you, she pulls you out.
	caught_by.clear()
	_reset(pr, level.center(level.nearest_walkable(level.cell_of(best.access) + Vector3i(0, 0, 0))))
	pr.global_position = level.center(_far_cell(level, best.access))
	pr.net_pos = pr.global_position
	player.global_position = level.center(best.access)
	pr.target = player
	pr._learn(player, true, true)
	pr._go(Entity.Mode.CHASE, "prueba")
	player.hide_in(best)
	pr._sense_pr(run.alive_players())
	var pulled := pr._pulling.has(player)
	Engine.time_scale = 3.0
	t = 0.0
	while t < 30.0 and caught_by.is_empty():
		await _wait(0.25)
		t += 0.25
	Engine.time_scale = 1.0
	_check("seen hiding while she runs at you: she pulls you out", pulled and caught_by.has(player), "pulled=%s caught=%s t=%.0f" % [pulled, caught_by.has(player), t])
	player.leave_hide()
	pr._pulling.clear()
	player.net_god = false
	await _wait(0.3)

	# Faster than you can sprint, once she runs at you.
	pr.mode = Entity.Mode.CHASE
	pr.target = player
	_check("running at you she is faster than you can sprint (%.1f m/s vs %.1f)" % [pr.speed(), Tuning.SPRINT_SPEED], pr.speed() > Tuning.SPRINT_SPEED, "")
	_reset(pr, level.center(_far_cell(level, level.cell_of(player.global_position))))
	await _wait(0.2)

	# The boards stop her: no path through a boarded doorway.
	var through := 0
	var blocked := 0
	for u in level.layout.find_all("U"):
		var sides: Array[Vector3i] = []
		for d in Level.DIRS:
			var n := u + Vector3i(d.x, 0, d.y)
			if level.is_walkable(n):
				sides.append(n)
		if sides.size() == 2:
			var p := level.path(sides[0], sides[1], "U")
			if p.has(u):
				through += 1
			if p.is_empty():
				blocked += 1
	_check("boarded doorways: never through them (%d sealed off a room)" % blocked, through == 0 and not level.layout.find_all("U").is_empty(), "%d paths through" % through)
	var door_ok := true
	for door in level.doors:
		if door.transom:
			door_ok = false
	_check("no broken windows over the doors here (she cannot climb)", door_ok, "")

	# Seen close by: she takes you.
	await _wait(0.5)
	player.global_position = level.center(start)
	player.light_on = true
	_reset(pr, ahead.call(2))
	_stay(pr, Vector3(-dir.x, 0, -dir.y))
	await _wait(2.5)
	_check("seen close by, she reaches you and takes you", not player.alive or run.phase == Run.Phase.CAUGHT,
			"alive=%s d=%.2f mode=%s" % [player.alive, pr.global_position.distance_to(player.global_position), Entity.Mode.keys()[pr.mode]])
	print("SMOKE done: %d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)


## Every line with words in it has its recording in both languages, and the
## game's language picks which.
func _check_languages(night: StationNight) -> void:
	var lines := ["pr_close", "pr_hello", "pr_simon", "pr_find", "pr_quiet", "pr_tag", "pr_end"]
	for order: String in Presenter.ORDERS:
		lines.append("pr_" + order)
	var was := TranslationServer.get_locale()
	var bad := PackedStringArray()
	for id: String in lines:
		TranslationServer.set_locale("es")
		var es := Sfx.spoken(id)
		TranslationServer.set_locale("en")
		var en := Sfx.spoken(id)
		if es != id or en != id + "_en" or Sfx.get_stream(es) == null or Sfx.get_stream(en) == null:
			bad.append(id)
		if id != "pr_simon" and night.text_for(id, "Ana", true).contains("PRESENTADOR"):
			bad.append(id + " (text)")
	if Sfx.spoken("pr_good") != "pr_good":
		bad.append("pr_good")
	TranslationServer.set_locale(was)
	_check("the station speaks Spanish or English, as the game does (%d lines)" % lines.size(), bad.is_empty(), " ".join(bad))


## The loudspeaker: lines asked for all at once are said one after another,
## each clip once and to its end, never over another.
func _check_speaker(night: StationNight, pr: Presenter) -> void:
	await _wait(StationNight.CLOSE_AFTER + 0.5)
	_check("the night begins with the closing notice, and nothing else", night._said.keys() == ["pr_close"] and night._queue.is_empty()
			and night._speaker.stream == Sfx.get_stream(Sfx.spoken("pr_close")) and night._sub.text == night.text_for("pr_close"), str(night._said))
	_check_languages(night)
	night._clips.clear()
	night._queue.clear()
	night._speaker.stop()
	night._clip_left = 0.0
	pr.spoke.emit("pr_crouch", "Ana", true, true)
	pr.spoke.emit("pr_good", "Ana", false, true)
	pr.spoke.emit("pr_stand", "Ana", false, true)
	var want := ["pr_simon", "pr_crouch", "pr_good", "pr_stand"]
	var total := 0.0
	for id: String in want:
		total += Sfx.get_stream(Sfx.spoken(id)).get_length()
	var heard := []
	var cut := false
	var last: AudioStream = null
	var since := 0.0
	var t := 0.0
	while t < total + 3.0 and (heard.size() < want.size() or pr.speaking):
		await get_tree().process_frame
		var dt := get_process_delta_time()
		t += dt
		since += dt
		if night._speaker.stream != last and night._speaker.stream != null and (night._speaker.playing or last != null):
			if last != null and since < last.get_length() - 0.1:
				cut = true
			last = night._speaker.stream
			since = 0.0
			for id: String in want:
				if Sfx.get_stream(Sfx.spoken(id)) == last:
					heard.append(id)
	_check("the speakers: one voice at a time, each said once and to its end", heard == want and not cut and not pr.speaking, "%s cut=%s t=%.1f of %.1f" % [heard, cut, t, total])


## An order to `who` (SIMON, one order); `act` does (or not) what it says.
## Whether they lost.
func _order(pr: Presenter, who: Player, key: String, says: bool, act: Callable) -> bool:
	pr._round_losers.clear()
	pr.game = Presenter.Game.SIMON
	pr._orders_left = 1
	pr._give_order(key, null if Presenter.ORDERS[key] else who, says)
	await _wait(0.3)
	act.call()
	var t := 0.0
	while pr.game_phase == 1 and t < Presenter.ORDER_CHECK + Presenter.FREEZE_HOLD + 1.0:
		await get_tree().physics_frame
		t += get_physics_process_delta_time()
	var lost := pr._round_losers.has(who)
	pr._round_losers.clear()
	pr.game = Presenter.Game.NONE
	pr.game_phase = 0
	pr._marked.clear()
	await _wait(0.2)
	return lost


## Back and forth along the line, quickly, for `seconds` (moving).
func _jog(player: Player, start: Vector3i, dir: Vector2i, seconds: float) -> void:
	var a0 := player.global_position
	var t := 0.0
	while t < seconds:
		await get_tree().physics_frame
		t += get_physics_process_delta_time()
		player.global_position = a0 + Vector3(dir.x, 0, dir.y) * (sin(t * 5.0) * 1.2)


## Standing where she is a while, facing `face`.
func _stay(pr: Presenter, face: Vector3) -> void:
	pr._facing = face
	pr._goal = pr.global_position
	pr._has_goal = true
	pr._mode_left = 99.0


## Her somewhere, knowing nothing, roaming, no round.
func _reset(pr: Presenter, at: Vector3) -> void:
	pr.global_position = at
	pr.net_pos = at
	pr._clue_age = 20.0  # (an old clue: not INF, or the building would nudge her at once)
	pr._clue_player = null
	pr._round_in = 999.0
	pr._dist = {}
	pr._motion.clear()  # (a teleported player would look like a sprint)
	pr._go(Entity.Mode.WANDER, "prueba")


## `p` talking (as the voice chat would say) for `seconds`.
func _talk(voices: VoiceChat, p: Player, seconds: float) -> void:
	var t := 0.0
	while t < seconds:
		voices.heard[p.peer_id] = voices._clock
		await get_tree().physics_frame
		t += get_physics_process_delta_time()
	voices.heard.erase(p.peer_id)


func _name(p: Player) -> String:
	return p.display_name if p else "-"


## The walkable cell furthest from `from` (by steps, not through the boards).
func _far_cell(level: Level, from: Vector3i) -> Vector3i:
	var dist := level.layout.distances(level.nearest_walkable(from), "U")
	var best := from
	for c: Vector3i in dist.keys():
		if int(dist[c]) > int(dist.get(best, 0)) and level.char_at(c) in [".", ",", "L", "l"]:
			best = c
	return best


func _check_generation() -> void:
	var bad := PackedStringArray()
	var count := 0
	for tapes in [5, 7, 9, 12]:
		for seed in range(1, 16):
			count += 1
			var L := StationGenerator.generate(seed, tapes)
			var problems := L.validate()
			var p: Vector3i = L.find_all("P")[0]
			var reach := L.distances(p, "U")
			if L.find_all("T").size() < tapes + 1:
				problems.append("%d tape spots" % L.find_all("T").size())
			var reachable := 0
			for t in L.find_all("T"):
				if reach.has(t):
					reachable += 1
			if reachable < tapes + 1:
				problems.append("%d tapes reachable" % reachable)
			var e: Vector3i = L.find_all("E")[0]
			if not reach.has(e) and not reach.has(L.nearest_walkable(e)):
				problems.append("the Presentadora cannot reach the crew")
			if L.room_type_at(e) != "studio":
				problems.append("the Presentadora starts in the %s" % L.room_type_at(e))
			var exit_ok := false
			for x in L.find_all("X"):
				for d in Level.DIRS:
					if reach.has(x + Vector3i(d.x, 0, d.y)):
						exit_ok = true
			if not exit_ok:
				problems.append("exit unreachable")
			if L.find_all("n").size() < 3:
				problems.append("%d costumes" % L.find_all("n").size())
			for i in L.rooms.size():
				if not L.rooms[i].has("set_back"):
					continue
				var back: Vector2i = L.rooms[i].set_back
				var sofa := L.find_all("s").filter(func(c: Vector3i) -> bool: return L.room_at(c) == i)
				if StationGenerator._set_in_the_way(L, i, sofa, Vector3i(back.x, 0, back.y), 1):
					problems.append("the set shuts a door of the studio")
			if not problems.is_empty():
				bad.append("seed %d tapes %d: %s" % [seed, tapes, ", ".join(problems)])
	_check("generated stations are sound (%d)" % count, bad.is_empty(), "; ".join(bad.slice(0, 4)))


func _check_build(level: Level) -> void:
	var costumes := 0
	for child in level.get_children():
		if child.name.begins_with("Costume"):
			costumes += 1
	var lit := level.lamps.filter(func(l: FlickerLight) -> bool: return not l.dead).size()
	_check("built: %d costumes, %d lamps (%d lit), %d hiding places, %d doors" % [costumes, level.lamps.size(), lit, level.hide_spots.size(), level.doors.size()],
			costumes >= 3 and lit >= 3 and level.hide_spots.size() >= 2, "")
	# Furniture has a body: a ray down the middle of each piece hits it.
	var space := level.get_world_3d().direct_space_state
	var missing := PackedStringArray()
	for z in level.depth:
		for x in level.width:
			var c := Vector3i(x, 0, z)
			var ch := level.char_at(c)
			if not HouseLayout.FURNITURE_CHARS.contains(ch) or ch == "r":
				continue
			var p := level.center(c)
			var q := PhysicsRayQueryParameters3D.create(p + Vector3(0, 2.5, 0), p + Vector3(0, 0.05, 0), Tuning.LAYER_WORLD | Tuning.LAYER_BOARDS)
			if space.intersect_ray(q).is_empty():
				missing.append("%s@%d,%d" % [ch, x, z])
	_check("furniture has collision (%d without)" % missing.size(), missing.size() <= 2, " ".join(missing.slice(0, 8)))


# --- the tour ----------------------------------------------------------------------

func _tour(main: Node, dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir)
	var player: Player = main.player
	var pr := main.entity as Presenter
	var run: Run = main.run
	var level: Level = run.level
	pr.set_physics_process(false)
	for f in level.layout.floors:
		for z in level.layout.depth:
			var row := ""
			for x in level.layout.width:
				row += level.layout.char_at(Vector3i(x, f, z))
			print("MAP ", row)
	await _wait(1.5)
	for t: String in ["hall", "studio", "wardrobe", "control", "archive", "transmitter", "office", "dressing", "breakroom", "restroom", "storage"]:
		await _room_shot(player, level, t, dir, "s_" + t)
	# Her on the set, waiting for her cue.
	var e := level.cell_of(pr.global_position)
	await _look_shot(player, level, _cell_facing(level, e, 3), pr.global_position + Vector3.UP * 1.5, dir, "s_presenter_set")
	# Awake, in the corridor: each pose, a few metres ahead.
	var line := level.find_line(7)
	var start: Vector3i = line[0]
	var ld: Vector2i = line[1]
	pr.state = Entity.State.STALKING
	pr.set_process(false)
	for k in [PresenterModel.Pose.IDLE, PresenterModel.Pose.WALK, PresenterModel.Pose.PRESENT, PresenterModel.Pose.COVER, PresenterModel.Pose.HUNT, PresenterModel.Pose.LUNGE, PresenterModel.Pose.RUN]:
		var n := 2 if k == PresenterModel.Pose.LUNGE else 3
		# Running at you (RUN, HUNT, LUNGE) the signal tears: her picture
		# and, through post_fx (mode CHASE), the whole screen.
		var bad: bool = k in [PresenterModel.Pose.RUN, PresenterModel.Pose.HUNT, PresenterModel.Pose.LUNGE]
		pr.mode = Entity.Mode.CHASE if bad else Entity.Mode.WANDER
		PresenterModel.set_signal(0.85 if bad else 0.35)
		var at := level.center(start + Vector3i(ld.x * n, 0, ld.y * n))
		pr.global_position = at
		pr.net_pos = at
		pr.yaw = atan2(float(ld.x), float(ld.y))
		pr._rig.rotation.y = pr.yaw
		var moving := 1.2 if k == PresenterModel.Pose.WALK else (3.0 if k == PresenterModel.Pose.HUNT else (4.4 if k == PresenterModel.Pose.RUN else 0.0))
		pr._rig.set_frame(PresenterModel.Pose.IDLE if k == PresenterModel.Pose.WALK else k, moving, 0.25)
		await _look_shot(player, level, start, at + Vector3.UP * 1.6, dir, "s_presenter_%s" % PresenterModel.Pose.keys()[k].to_lower())
	pr.mode = Entity.Mode.WANDER
	PresenterModel.set_signal(0.5)
	# Through the camcorder.
	player.camcorder.force_held = true
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.6)
	await _shot(dir, "s_presenter_on_camera")
	player.camcorder.force_held = false
	await _wait(Tuning.CAMCORDER_RAISE_TIME + 0.3)
	# The show on screen: an order by name, the round's banner.
	var night: StationNight = main.get_node("UILayer/StationNight")
	pr.game = Presenter.Game.SIMON
	pr.game_phase = 1
	pr.game_left = 4.0
	night._show("pr_crouch", player.display_name, true)
	night._sub.modulate.a = 1.0
	await _wait(0.3)
	await _shot(dir, "s_simon")
	pr.game = Presenter.Game.FIND
	pr.game_left = 37.0
	night._show("pr_find", "", false)
	await _wait(0.3)
	await _shot(dir, "s_find")
	pr.game = Presenter.Game.TAG
	pr.game_phase = 1
	pr.game_left = 17.0
	night._show("pr_tag", "", false)
	await _wait(0.3)
	await _shot(dir, "s_tag")
	pr.game = Presenter.Game.NONE
	pr.set_process(true)
	# Blackout.
	run._blackout()
	await _look_shot(player, level, start, level.center(start + Vector3i(ld.x * 4, 0, ld.y * 4)) + Vector3.UP * 1.3, dir, "s_blackout")


func _cell_facing(level: Level, target: Vector3i, n: int) -> Vector3i:
	var room := level.layout.room_at(target)
	var best := target
	var best_d := -1.0
	for z in range(target.z - n, target.z + n + 1):
		for x in range(target.x - n, target.x + n + 1):
			var c := Vector3i(x, 0, z)
			if level.is_walkable(c) and level.layout.room_at(c) == room:
				var d := Vector2(x - target.x, z - target.z).length()
				if d > best_d and d <= n + 0.5:
					best_d = d
					best = c
	return best


func _room_shot(player: Player, level: Level, type: String, dir: String, shot_name: String) -> void:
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
			await _look_shot(player, level, best, mid + Vector3.UP * 0.9, dir, shot_name)
		return


func _look_shot(player: Player, level: Level, from: Vector3i, at: Vector3, dir: String, shot_name: String) -> void:
	var eye := level.center(from) + Vector3.UP * 1.6
	var to := at - eye
	player.global_position = level.center(from)
	player.set_view(atan2(-to.x, -to.z), clampf(atan2(to.y, Vector2(to.x, to.z).length()), -0.8, 0.8))
	await _wait(0.7)
	await _shot(dir, shot_name)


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


## The hunt across the whole building: the player stands somewhere far off,
## still and silent; woken, he must find them (the building's nudges,
## roaming, listening, opening doors) within the time, again and again.
## Catches only count (net_god: he lets go). Also: never stuck.
##   godot --headless --path game -- --station --smoke --soak [--seed N]
func _soak(run: Run, player: Player, ann: Presenter, level: Level) -> void:
	Engine.time_scale = 4.0
	player.net_god = true
	var catches := [0]
	ann.caught.connect(func(_p: Player) -> void: catches[0] += 1)
	run._request_pickup(String(run.get_tree().get_nodes_in_group("pickups").filter(func(p: Node) -> bool: return (p as Pickup).kind == Pickup.Kind.TAPE)[0].name))
	var reach := level.layout.distances(level.nearest_walkable(level.cell_of(ann.global_position)), "U")
	var cells: Array = reach.keys().filter(func(c: Vector3i) -> bool: return int(reach[c]) > 12 and level.char_at(c) in [".", ",", "L", "l", "T", "B"])
	var rng := RandomNumberGenerator.new()
	rng.seed = run.run_seed
	var times := PackedFloat32Array()
	var stuck := 0
	for k in 5:
		var c: Vector3i = cells[rng.randi() % cells.size()]
		player.global_position = level.center(c)
		player.light_on = false
		var before: int = catches[0]
		var t := 0.0
		var last := ann.global_position
		var still := 0.0
		while catches[0] == before and t < 180.0:
			await get_tree().create_timer(1.0).timeout
			t += 1.0
			if ann._has_goal and ann.game == Presenter.Game.NONE and ann.global_position.distance_to(last) < 0.2:
				still += 1.0
			else:
				still = 0.0
			if still >= 8.0:
				stuck += 1
				print("SOAK stuck at %s mode %s goal %s" % [level.cell_of(ann.global_position), Entity.Mode.keys()[ann.mode], level.cell_of(ann._goal)])
				still = -1000.0
			last = ann.global_position
		times.append(t)
		ann.global_position = level.center(level.nearest_walkable(level.cell_of(ann.global_position)))
	Engine.time_scale = 1.0
	var found := 0
	for t in times:
		if t < 180.0:
			found += 1
	_check("soak seed %d: she finds a still, silent player %d/5 times (s: %s), never stuck (%d)" % [run.run_seed, found, str(times), stuck], found >= 4 and stuck == 0, "")
