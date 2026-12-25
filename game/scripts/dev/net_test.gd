class_name NetTest
extends Node
## Dev: two windows on one PC check the online plumbing over LAN and print
## one "NETTEST" line each, then quit:
##   godot --path game -- --net-test host
##   godot --path game -- --net-test client
## The host walks to a spot (the client must see it there); the client
## asks for a tape (both must count it); both report where the entity is.


func run_test(main: Node) -> void:
	var run: Run = main.run
	var me: Player = main.player
	await _wait(1.0)
	# Each machine looks through its own player's eyes (players reported
	# seeing themselves through someone else's).
	var cam: Camera3D = me.get_viewport().get_camera_3d()
	var owner_of := "none"
	for p: Player in run.players.values():
		if p.camera == cam:
			owner_of = "P%d" % p.peer_id
	print("NETCAM role=%s me=P%d current=%s own=%s" % [Net.test_role, me.peer_id, owner_of, cam == me.camera])
	if run.entity_peer != 0:
		await _versus(main, run, me)
		return
	if main.entity is Castigado:
		await _school(main, run, me)
		return
	if multiplayer.is_server():
		run._wake_entity.rpc()  # the tapes appear with it
	await _wait(1.0)
	var cameras_at_start := "%s" % me.has_camera
	if multiplayer.is_server():
		me.global_position = run.level.center(run.level.spots_of("P")[0])
		run._request_drop.rpc_id(1, 77.0)  # pass the camcorder
	else:
		run._request_pickup.rpc_id(1, "Tape0")
	await _wait(1.0)
	if not multiplayer.is_server():
		run._request_pickup.rpc_id(1, "Camcorder1")
	await _wait(2.0)
	# The guest zooms in: the host must see (and count) the same frame.
	if not multiplayer.is_server():
		me.camcorder.force_held = true
		me.camcorder._was_held = true
		me.camcorder._zoom_goal = 1.0
	await _wait(1.5)
	for p: Player in run.players.values():
		if p.peer_id != 1:
			print("NETZOOM role=%s guest: filming=%s zoom=%.2f fov=%.1f" % [Net.test_role, p.camcorder.filming, p.camcorder.zoom, p.camera.fov])
	await _wait(0.5)
	me.camcorder.force_held = false
	if not multiplayer.is_server() and not run.level.hide_spots.is_empty():
		me.hide_in(run.level.hide_spots[0])  # the host must see where
	await _wait(1.0)
	# The best moments: the host marks one, picks it and starts it; both play it.
	if multiplayer.is_server():
		run._moment("flash", me)
		await _wait(0.5)
		run._set_clips.rpc(run.replay.pick())
		run._play_replay.rpc(0)
	await _wait(1.0 if multiplayer.is_server() else 1.5)
	var replay_state := "moments=%d clips=%d playing=%s" % [run.replay.moments.size(), run.replay.clips.size(), run.replay.playing]
	await _wait(1.0)  # (the guest looks before the host stops it)
	if multiplayer.is_server():
		run._stop_replay.rpc()
	await _wait(0.3)
	# Its neck: the host sends it out; the guest must see the same route and head.
	var ent: Entity = main.entity
	if multiplayer.is_server():
		ent._set_mode(Entity.Mode.WANDER, 0.0, "prueba de red")
		ent._start_neck()
		ent._neck_cool = 9999.0
	await _wait(2.0)
	print("NETNECK role=%s mode=%s path=%d reach=%.1f head=%s" % [Net.test_role, Entity.Mode.keys()[ent.mode], ent.neck_path.size(), ent.neck_reach,
			str(ent.head_pos().snapped(Vector3.ONE * 0.5))])
	# The false notice, a retreat and its traces: the same rule, mode and
	# footprints on both.
	if multiplayer.is_server():
		run.tv.set_corrupted()
		ent._set_mode(Entity.Mode.WANDER, 0.0, "prueba de red")
		ent._start_retreat()
		var at := run.level.center(run.level.nearest_walkable(run.level.cell_of(main.player.global_position)))
		ent.trace_steps.rpc(PackedVector3Array([at, at + Vector3(2.0, 0, 0)]))
		ent.trace_lamp.rpc(0)
	await _wait(1.0)
	print("NETRETREAT role=%s mode=%s quiet=%s rule=%d marks=%d text=%s" % [Net.test_role, Entity.Mode.keys()[ent.mode], ent.quiet, run.tv.false_rule,
			ent._soot._marks.filter(func(m: Array) -> bool: return (m[0] as Decal).visible).size(), run.tv.text().md5_text()])
	# The building's frights: the host picks the place, both see the same.
	var frights: Frights = main.world.get_node("Frights")
	if multiplayer.is_server():
		for kind: String in ["door", "lamp", "tv"]:
			for i in frights.spots.size():
				var s := frights.spots[i]
				if s.kind == kind and not s.used and (kind != "door" or (s.thing as Door).is_open) and (kind != "lamp" or not (s.thing as FlickerLight).dead):
					frights._go.rpc(i, 5)
					break
	await _wait(1.0)
	print("NETFRIGHT role=%s places=%d kinds=%s used=%s doors=%s broken=%d tv=%s" % [Net.test_role, frights.spots.size(), frights.gone_off,
			range(frights.spots.size()).filter(func(i: int) -> bool: return frights.spots[i].used), run.level.doors.map(func(d: Door) -> int: return int(d.is_open)),
			run.level.lamps.filter(func(l: FlickerLight) -> bool: return l.broken).size(), run.level.spare_tvs.map(func(v: SpareTv) -> bool: return v.is_on())])
	var other: Player = null
	for p: Player in run.players.values():
		if p != me:
			other = p
	# Its body's noises: the host picks them, both machines play the same.
	if multiplayer.is_server():
		main.entity._noises._make("visita_bones")
	await _wait(1.0)
	print("NETNOISE role=%s sounds=%s" % [Net.test_role, main.entity.sounds.filter(func(s: String) -> bool: return s.contains("visita_"))])
	print("NETTEST role=%s players=%d tapes=%d camera_start=%s camera_now=%s battery=%d voice_frames=%d other_at=%s entity_at=%s hidden=%s replay[%s]" % [
		Net.test_role, run.players.size(), run.tapes_got, cameras_at_start, me.has_camera, int(me.camcorder.battery),
		main.get_node("VoiceChat").frames_received,
		str(other.global_position.snapped(Vector3.ONE * 0.1)) if other else "none",
		str(main.entity.global_position.snapped(Vector3.ONE * 0.1)),
		other.net_hide if other else "none", replay_state])
	# The client leaves first: the host going away would send it to the menu.
	await _wait(1.0 if not multiplayer.is_server() else 2.5)
	get_tree().quit()


func _wait(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout


## "--net-versus": the guest plays the entity; it walks up to the host and
## grabs them (the host must die, on both machines).
func _versus(main: Node, run: Run, me: Player) -> void:
	if multiplayer.is_server():
		run._wake_entity.rpc()
		me.global_position = run.level.center(run.level.spots_of("P")[0])
	await _wait(2.0)
	var host: Player = run.players.get(1)
	if run.pilot:
		var c := run.level.cell_of(host.global_position)
		for d in Level.DIRS:
			var n := c + Vector3i(d.x, 0, d.y)
			if run.level.is_walkable(n):
				run.pilot.place(run.level.center(n))
				var to := host.global_position - run.level.center(n)
				run.pilot.yaw = atan2(-to.x, -to.z)
				break
		await _wait(0.6)
		run.pilot._attack()
	await _wait(2.5)
	print("NETTEST role=%s versus entity_peer=%d pilot_here=%s host_alive=%s entity_state=%d phase=%d" % [
		Net.test_role, run.entity_peer, run.pilot != null, host.alive if host else false, main.entity.state, run.phase])
	await _wait(1.0 if not multiplayer.is_server() else 2.5)
	get_tree().quit()


## With "--school": the guest looks at him, runs, is caught and dragged to the
## Cara B, comes back, is caught again and stays there. The host decides; both
## machines must tell the same story.
func _school(main: Node, run: Run, me: Player) -> void:
	var boy: Castigado = main.entity
	var hosting := multiplayer.is_server()
	var line := run.level.find_line(8)
	var dir: Vector2i = line[1]
	var start: Vector3i = line[0]
	var here := run.level.center(start)
	var there := run.level.center(start + Vector3i(dir.x * 7, 0, dir.y * 7))
	if hosting:
		run._wake_entity.rpc()
	else:
		me.global_position = here
		me.set_view(atan2(-dir.x, -dir.y))
		me.light_on = true
	await _wait(1.5)
	var guest: Player = me
	for p: Player in run.players.values():
		if p.peer_id != 1:
			guest = p
	if hosting:
		boy.state = Entity.State.STALKING
		boy.target = guest
		boy.target_id = guest.peer_id
		boy._go_phase(Castigado.Phase.STALK, Entity.Mode.STALK, "prueba de red")
		boy.step_n = 2
		boy._next_step = 99.0
		boy.global_position = there
		boy.net_pos = there
	await _wait(1.6)
	print("NETBOY role=%s phase=%s pose=%d target_is_guest=%s at=%s" % [Net.test_role, Castigado.Phase.keys()[boy.phase], boy.look, boy.target_id == guest.peer_id,
			str(boy.global_position.snapped(Vector3.ONE))])
	# (He gets there: the guest does not move.)
	await _until(func() -> bool: return guest.away, 14.0)  # (his start and the run)
	await _wait(2.2)
	print("NETDRAG role=%s away=%s alive=%s place=%s host_phase=%d" % [Net.test_role, guest.away, guest.alive, str(guest.global_position.snapped(Vector3(8, 8, 8))), run.phase])
	if not hosting:
		# Too soon to be honest: the host must not believe it.
		(run.cara_b[me.peer_id] as CaraB).home_door().use()
	await _wait(1.0)
	print("NETHASTE role=%s away=%s" % [Net.test_role, guest.away])
	if hosting:
		run._drag_since[guest.peer_id] = run.time - 30.0
	await _wait(0.5)
	if not hosting:
		run._request_return.rpc_id(1)
	await _wait(1.5)
	print("NETBACK role=%s away=%s alive=%s in_school=%s" % [Net.test_role, guest.away, guest.alive, guest.global_position.x < 200.0])
	if hosting:
		await _wait(0.6)  # (the guest's clock is behind: it has to have looked)
		run._on_caught(guest)
	await _until(func() -> bool: return guest.away, 4.0)
	await _wait(3.0)
	if not hosting:
		(run.cara_b[me.peer_id] as CaraB).ink = 2.3
	await _until(func() -> bool: return not guest.alive, 10.0)
	await _wait(0.5)
	print("NETSTAY role=%s alive=%s away=%s phase=%d" % [Net.test_role, guest.alive, guest.away, run.phase])
	await _wait(1.0 if not hosting else 2.5)
	get_tree().quit()


func _until(done: Callable, most: float) -> void:
	while most > 0.0 and not done.call():
		await _wait(0.1)
		most -= 0.1
