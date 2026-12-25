class_name Castigado
extends Entity
## "El Castigado" (third night): the pupil of the neighbourhood's school who
## was stood facing the wall in 1989 and never told he could turn round
## (CastigadoModel). He stands in the corner of a classroom until the first
## tape is taken. From then on there is always somebody behind you.
##
## «CON LOS OJOS NO. CON LA CÁMARA, SÍ.»
##   STALK   He picks one of you and is at your back, where nobody is
##           looking; every few seconds nearer (GAPS), each time with a shoe
##           on the floor, then his breath, then him, sobbing. Ignore him to
##           the end and he has you: you must do something about him.
##           Framed with the camcorder for a moment he turns to the wall and
##           is gone for a while (TURN, WALL): looked at through a machine he
##           obeys. Turn round without it and look at him (`_eyes_on`)...
##   SCREAM  ...and he screams, with everybody hearing it, and stands there
##           stamping, each time sooner: the start he gives you, and then
##   CHASE   he runs, faster than the Visita ever does, his steps shaking the
##           floor. No machine is any use now, neither the camcorder nor its
##           flash. Only being hidden saves you, and only if you were already
##           hidden when he set off, and not in the room he was in (`_blind`):
##           he comes through looking for you and gives up. Hide later, or
##           under his nose, and he pulls you out. A door shut in his face
##           costs him DOOR_TIME, no more; a friend who looks at him with
##           their own eyes takes him off you, and has him.
##   Caught, you do not die: he drags you to the Cara B (CaraB, Run).
## Between hunts he is where he was put: against some wall far away, his
## back to you. You can look at his back. Do not touch him.
##   Nobody tells you any of this. It is on the blackboards, drawn (Level.
##   _build_boards), and he shows it himself: look at his back and his head
##   comes round to you, a click at a time; raise the camcorder and it snaps
##   back to the wall (`heed_id`). And the camcorder in your hand beeps each
##   time he comes nearer: it has seen him, you have not.
##
## The host decides everything; the rest show it (position, pose, whose
## turn it is from `phase`, `target_id`, `step_n`). He is flesh, not
## footage: seen by the naked eye like you.

enum Phase { WALL, STALK, TURN, SCREAM, CHASE }

## How far behind you, each time (steps through the school), and how long
## between one and the next (shorter with every tape and with all of them).
const GAPS := [12.0, 9.0, 6.0, 4.0, 2.4, 1.2]
const STEP_MIN := 5.5
const STEP_MAX := 8.5
const STEP_PER_TAPE := 0.045
## At your shoulder: this long to do something about it.
const TOUCH_TIME := 3.6
## Held in a camcorder's picture this long, he turns round.
const FRAME_TIME := 1.1
const TURN_TIME := 0.9
## Naked eyes: within this of the middle of your view (cos), this far, lit
## (or this near in the dark), this long.
const LOOK_CONE := 0.82
const LOOK_RANGE := 17.0
const LOOK_DARK := 4.0
const LOOK_TIME := 0.32
## The start he gives you (CastigadoAnim.STAMPS), and the run: a sprint is
## 4.2, and the Visita after you, furious and with every tape, 8.8. He does
## not tire: RUN_TIME is only so that nothing lasts for ever.
const SCREAM_TIME := 6.0
const RELAY_SCREAM := 4.0
const RUN_SPEED := 7.2
const SPEED_PER_TAPE := 0.15
const SPEED_RAGE := 1.0
const RUN_TIME := 45.0
const RELAY_COOL := 3.0
const DOOR_TIME := 1.6
## You were hidden in time: he looks for you this long at most, stopping to
## listen; out of your hiding place this near him (steps), he has you again.
const SEARCH_TIME := 16.0
const LISTEN_TIME := 2.4
const NOTICE := 12
## Whoever he runs into meanwhile.
const MEET := 3.0
const CATCH := 1.0
## Quiet between hunts (less in company, much less with all the tapes), and
## after taking someone.
const CALM_MIN := 18.0
const CALM_MAX := 28.0
const CALM_FED := 16.0
const CROWD_MULT := 0.8
const RAGE_MULT := 0.5
const FIRST_CALM := 6.0
## Back from the Cara B, he leaves you alone this long.
const BACK_GRACE := 22.0
## Against his wall: this near and for this long, or a flash, is touching him.
const TOUCH_REACH := 1.5
## Against his wall, looked at: from this near, after this long, his head
## comes round to you, in this many clicks, one every so often.
const HEED_RANGE := 9.0
const HEED_AFTER := 0.45
const HEED_CLICKS := 4
const HEED_EVERY := 0.55

## Replicated.
var look := CastigadoModel.Pose.WALL
var yaw := 0.0
var phase := Phase.WALL
var target_id := 0
var step_n := 0
## Beating on a door.
var pounding := false
## Against his wall: whoever has his attention (0: nobody).
var heed_id := 0

## Every machine, presentation: the picture jumping as he goes, for the post
## shader; and how hard the floor shakes under the viewer.
var glitch := 0.0
var shake := 0.0

var _rig: CastigadoModel
var _calm := 0.0
var _next_step := 0.0
var _framed := 0.0
var _eyes := {}  # Player -> seconds looking at him
var _left := 0.0  # of the phase
var _blind := false  # (his prey was hidden before he set off)
var _stops: Array[Vector3] = []  # where he looks for them
var _listening := 0.0
var _stamps := 0  # of his start, heard here
var _relay_in := 0.0
var _door_t := 0.0
var _touched := 0.0
var _immune := {}  # Player -> seconds he leaves them alone
var _turns := {}  # Player -> clock of their last hunt
var _step_in := 0.0
var _pound_in := 0.0
var _count_in := 0.0
var _prev_pos := Vector3.ZERO
var _shown_speed := 0.0
var _heart: AudioStreamPlayer3D
var _heed_t := 0.0
var _heed_n := 0


func _ready() -> void:
	# (Entity's _ready builds the Visita; none of it here. Replay reads a
	# sprite and a face from it: empty ones.)
	_breath.free()
	_sprite = Sprite3D.new()
	_sprite.visible = false
	add_child(_sprite)
	_face = Sprite3D.new()
	_face.visible = false
	add_child(_face)
	_rig = CastigadoModel.new()
	_rig.name = "Castigado"
	add_child(_rig)
	_rng.randomize()
	# His breath, at your back.
	jingle.stream = Sfx.get_stream("cas_breath", true)
	jingle.unit_size = 1.4
	jingle.max_distance = 14.0
	jingle.volume_db = -60.0
	jingle.play()
	drone.volume_db = -80.0
	voice.unit_size = 5.0
	voice.max_distance = 60.0
	steps.stream = Sfx.get_stream("cas_step")
	steps.unit_size = 10.0
	steps.max_distance = 80.0
	steps.max_polyphony = 4  # (one on top of the last: the echo is not cut)
	# Running: what is under his steps.
	_heart = AudioStreamPlayer3D.new()
	_heart.stream = Sfx.get_stream("cas_chase", true)
	_heart.unit_size = 4.0
	_heart.max_distance = 34.0
	_heart.volume_db = -60.0
	add_child(_heart)
	for player: AudioStreamPlayer3D in [jingle, drone, voice, steps, _heart]:
		player.bus = "Effects"
		player.max_db = MAX_DB
	var sync := MultiplayerSynchronizer.new()
	sync.name = "Sync"
	var cfg := SceneReplicationConfig.new()
	for prop in ["net_pos", "state", "tapes", "enraged", "mode", "look", "yaw", "phase", "target_id", "step_n", "pounding", "heed_id"]:
		var path := NodePath(".:" + prop)
		cfg.add_property(path)
		cfg.property_set_replication_mode(path, SceneReplicationConfig.REPLICATION_MODE_ALWAYS)
	sync.replication_config = cfg
	sync.replication_interval = 1.0 / 30.0
	add_child(sync)


## In the corner where he was left, his face to the wall.
func place_dormant(at: Vector3) -> void:
	_stand_at_wall(level.cell_of(at))


func wake() -> void:
	if state == State.DORMANT:
		state = State.STALKING
		_wall("despierta", FIRST_CALM, false)


func cry() -> void:
	cry_pending = false


func hear(_pos: Vector3, _radius: float) -> void:
	pass  # (he does not need to)


func hint(_pos: Vector3) -> void:
	pass


func speed() -> float:
	var s := RUN_SPEED + SPEED_PER_TAPE * tapes
	return s + SPEED_RAGE if enraged else s


## Someone the Cara B has given back.
func forgive(p: Player) -> void:
	_immune[p] = BACK_GRACE


# --- the flash ----------------------------------------------------------------------

## Stalking, it is a picture of him like any other: he turns round. Against
## his wall, it wakes him. Once he has screamed, nothing.
func flash_hits(p: Player) -> bool:
	return state == State.STALKING and phase in [Phase.WALL, Phase.STALK] and super.flash_hits(p)


func flashed(p: Player) -> void:
	if phase == Phase.WALL:
		_scream_at(p, "%s le hace una foto contra la pared" % p.display_name)
		return
	_flash_immune = 1.0
	_obey("el flash de %s le da en la cara" % p.display_name)


func flash_missed(_p: Player) -> void:
	pass


# --- the catch -------------------------------------------------------------------------

func lunge_at(p: Player) -> void:
	state = State.FEEDING
	pounding = false
	look = CastigadoModel.Pose.LUNGE
	var cam := p.camera
	var fwd := -cam.global_transform.basis.z
	fwd.y = 0.0
	fwd = fwd.normalized() if fwd.length() > 0.01 else Vector3.FORWARD
	var front := cam.global_position + fwd * 0.75
	global_position = Vector3(front.x, p.global_position.y, front.z)
	net_pos = global_position
	yaw = atan2(fwd.x, fwd.z)
	_yell.rpc("cas_grab")


func screamer(seconds: float) -> void:
	_scare = seconds
	_scare_time = seconds


func resume() -> void:
	state = State.STALKING
	_wall("suelta a su presa", CALM_FED, true)


func debug_info() -> Dictionary:
	return {
		"state": state, "mode": mode, "mode_left": _left, "edge": _last_edge,
		"target": target.display_name if target else "", "seen": [], "clue_age": 0.0, "clue_seen": false, "clue_precise": false,
		"clue_spot": "", "calm": _calm, "patience": 0.0, "enraged": enraged, "pose": CastigadoModel.Pose.keys()[look],
		"phase": Phase.keys()[phase], "step": step_n, "framed": _framed,
	}


# --- host -------------------------------------------------------------------------------

func _physics_process(delta: float) -> void:
	if not is_multiplayer_authority():
		# (He is put in places: only a run is followed.)
		if global_position.distance_to(net_pos) > 2.5:
			global_position = net_pos
		else:
			global_position = global_position.lerp(net_pos, minf(1.0, delta * 14.0))
		return
	_feeding_for = _feeding_for + delta if state == State.FEEDING else 0.0
	if _feeding_for > 7.0 and not _alive().is_empty():
		resume()
	if state == State.STALKING:
		_clock += delta
		_flash_immune = maxf(0.0, _flash_immune - delta)
		_relay_in = maxf(0.0, _relay_in - delta)
		for p: Variant in _immune.keys():  # (whoever left the game is no Player any more)
			_immune[p] = float(_immune[p]) - delta
			if _immune[p] <= 0.0 or not is_instance_valid(p):
				_immune.erase(p)
		var here := _here()
		_watch_them(here, delta)
		match phase:
			Phase.WALL:
				_at_wall(here, delta)
			Phase.STALK:
				_haunt(here, delta)
			Phase.TURN:
				_left -= delta
				if _left <= 0.0:
					_gone_fx.rpc(global_position)
					_wall("se ha dado la vuelta", _calm_time(), true)
			Phase.SCREAM:
				_left -= delta
				if target == null or not target in here:
					_obey("ya no hay a quién perseguir")
				else:
					_face_to(target.global_position)
					if _left <= 0.0:
						_run()
			Phase.CHASE:
				_hunt(here, delta)
	elif state == State.DORMANT:
		_watch_them(_here(), delta)
	_mind_looks()
	net_pos = global_position


## Against his wall he knows who is looking at him: not a hunt, a warning.
## A camcorder on him, anybody's, and he faces the wall again.
func _mind_looks() -> void:
	var who := 0
	if (state == State.DORMANT or (state == State.STALKING and phase == Phase.WALL)) and _framed <= 0.0:
		var best := HEED_AFTER
		for p: Variant in _eyes:
			if is_instance_valid(p) and _eyes[p] > best and (p as Player).global_position.distance_to(global_position) < HEED_RANGE:
				best = _eyes[p]
				who = (p as Player).peer_id
	heed_id = who


## Who is in the school: the living, not those in the Cara B.
func _here() -> Array[Player]:
	var out: Array[Player] = []
	for p in _alive():
		if not p.away:
			out.append(p)
	return out


func _watch_them(here: Array[Player], delta: float) -> void:
	var framed := false
	for p in here:
		framed = framed or is_filmed_by(p)
		var t: float = _eyes.get(p, 0.0)
		_eyes[p] = minf(1.0, t + delta) if _eyes_on(p) else maxf(0.0, t - delta * 1.5)
	_framed = _framed + delta if framed else maxf(0.0, _framed - delta * 0.7)


## Looking at him with their own eyes: no camcorder up, him near enough the
## middle of what they see, nothing in between, and light on him.
func _eyes_on(p: Player) -> bool:
	if p.net_raise > 0.35 or p.camcorder.filming:
		return false
	var view := _view_of(p)
	var face := global_position + Vector3.UP * 1.9
	var to := face - view.origin
	var d := to.length()
	if d > LOOK_RANGE:
		return false
	var fwd := -view.basis.z
	if d > 1.2 and fwd.dot(to / d) < LOOK_CONE:
		return false
	if d <= 1.2 and _flat(fwd).normalized().dot(_flat(to).normalized()) < 0.4:
		return false
	if d > LOOK_DARK and not _lit():
		return false
	var space := get_world_3d().direct_space_state
	return _clear(space, view.origin, face) or _clear(space, view.origin, global_position + Vector3.UP * 1.2)


## A torch on him, or a lamp that still works over him.
func _lit() -> bool:
	var chest := global_position + Vector3.UP * 1.5
	for p in _alive():
		if p.away or not p.net_light or p.is_hidden():
			continue
		var view := _view_of(p)
		var to := chest - view.origin
		if to.length() < LOOK_RANGE and (-view.basis.z).dot(to.normalized()) > 0.86:
			return true
	for lamp in level.lamps:
		if not lamp.dead and lamp.visible and _flat(lamp.global_position - global_position).length() < 3.6:
			return true
	return false


# WALL --------------------------------------------------------------------------------------

## Against a wall (`far`: another one, out of everyone's sight) for a while.
func _wall(why: String, calm: float, far: bool) -> void:
	_go_phase(Phase.WALL, Mode.WANDER, why)
	target = null
	target_id = 0
	step_n = 0
	_calm = calm
	_touched = 0.0
	if far:
		var c := _far_corner()
		_stand_at_wall(c if c != NO_CELL else level.nearest_walkable(level.cell_of(global_position)))


func _calm_time() -> float:
	var t := _rng.randf_range(CALM_MIN, CALM_MAX) * pow(CROWD_MULT, maxf(0.0, _alive().size() - 1.0))
	return t * RAGE_MULT if enraged else t


func _at_wall(here: Array[Player], delta: float) -> void:
	look = CastigadoModel.Pose.WALL
	_calm -= delta
	var near: Player = null
	for p in here:
		if p.global_position.distance_to(global_position) < TOUCH_REACH and not _immune.has(p):
			near = p
	_touched = _touched + delta if near else 0.0
	if _touched > 1.0:
		_scream_at(near, "%s le toca" % near.display_name)
	elif _calm <= 0.0 and not here.is_empty():
		var p := _pick(here)
		if p == null:
			_calm = 2.0
			return
		target = p
		target_id = p.peer_id
		_turns[p] = _clock
		step_n = -1
		_next_step = 0.0
		_go_phase(Phase.STALK, Mode.STALK, "elige a %s" % p.display_name)


## Whose back: the one who has gone longest without him, a little by chance.
func _pick(here: Array[Player]) -> Player:
	var best: Player = null
	var best_score := -INF
	for p in here:
		if _immune.has(p):
			continue
		var score := minf(_clock - float(_turns.get(p, -120.0)), 120.0) + _rng.randf() * 45.0
		if score > best_score:
			best_score = score
			best = p
	return best


func _stand_at_wall(c: Vector3i) -> void:
	var to := Vector2i(0, -1)
	for d in Level.DIRS:
		if level.char_at(c + Vector3i(d.x, 0, d.y)) == "#":
			to = d
			break
	var n := Vector3(to.x, 0, to.y)
	global_position = level.center(c) + n * (Level.CELL * 0.5 - 0.20)
	net_pos = global_position
	_facing = n
	yaw = atan2(n.x, n.z) + PI
	look = CastigadoModel.Pose.WALL


## A cell by a wall, far from everybody and that nobody can see.
func _far_corner() -> Vector3i:
	var best := NO_CELL
	var best_score := -INF
	var people := _here()
	for k in 60:
		var c := _random_cell()
		var walls := 0
		for d in Level.DIRS:
			walls += int(level.char_at(c + Vector3i(d.x, 0, d.y)) == "#")
		if walls == 0 or not level.is_walkable(c) or level.char_at(c) in ["D", "U", "X", "P"]:
			continue
		var near := 30.0
		for p in people:
			near = minf(near, level.center(c).distance_to(p.global_position))
		if near < 7.0 or _anyone_sees(level.center(c)):
			continue
		var score := near + walls * 2.0 + _rng.randf() * 10.0
		if score > best_score:
			best_score = score
			best = c
	return best


func _random_cell() -> Vector3i:
	var rr: Rect2i = level.layout.rooms[_rng.randi() % level.layout.rooms.size()].rect
	return Vector3i(_rng.randi_range(rr.position.x, rr.end.x - 1), 0, _rng.randi_range(rr.position.y, rr.end.y - 1))


# STALK -----------------------------------------------------------------------------------------

func _haunt(here: Array[Player], delta: float) -> void:
	look = CastigadoModel.Pose.LURK
	if target == null or not target in here:
		_wall("su presa no está", 4.0, not _anyone_sees(global_position))
		return
	if step_n >= 0:
		_face_to(target.global_position)
		for p in here:
			if float(_eyes.get(p, 0.0)) >= LOOK_TIME:
				_scream_at(p, "%s le mira a los ojos" % p.display_name)
				return
		if _framed >= FRAME_TIME:
			_obey("le graban")
			return
	_next_step -= delta
	if _next_step > 0.0:
		return
	if step_n == GAPS.size() - 1 and global_position.distance_to(target.global_position) < 2.6:
		# He has been breathing on your neck long enough.
		caught.emit(target)
		return
	var n := mini(step_n + 1, GAPS.size() - 1)
	var c := _behind(target, GAPS[n])
	while c == NO_CELL and n < GAPS.size() - 1:
		n += 1  # (no room at that distance: nearer, then)
		c = _behind(target, GAPS[n])
	if c == NO_CELL or (step_n >= 0 and _anyone_sees(global_position)):
		_next_step = 0.4  # (someone has him in view, or there is no place: he waits)
		return
	global_position = level.center(c)
	if n == GAPS.size() - 1:
		# Right at your shoulder, wherever in the cell that is.
		var back := _flat(_view_of(target).basis.z).normalized() * 0.95
		var at := target.global_position + back
		if level.is_walkable(level.cell_of(at)) and _clear(get_world_3d().direct_space_state, at + Vector3.UP, target.global_position + Vector3.UP):
			global_position = Vector3(at.x, global_position.y, at.z)
	net_pos = global_position
	step_n = n
	_framed = 0.0
	_eyes.clear()
	_face_to(target.global_position)
	_next_step = TOUCH_TIME if n == GAPS.size() - 1 else _rng.randf_range(STEP_MIN, STEP_MAX) * maxf(0.45, 1.0 - STEP_PER_TAPE * tapes) * (0.7 if enraged else 1.0)
	_note(events, "a %d pasos de %s" % [int(GAPS[n]), target.display_name])
	_step_fx.rpc(global_position, n)


## Where to stand `gap` steps from `p`: behind them, with a clear line to
## them, where nobody is looking.
func _behind(p: Player, gap: float) -> Vector3i:
	var from := level.nearest_walkable(level.cell_of(p.global_position))
	var dist := level.layout.distances(from, "U")
	var view := _view_of(p)
	var fwd := _flat(-view.basis.z).normalized()
	var space := get_world_3d().direct_space_state
	var near: Array[Vector3i] = []
	for c: Vector3i in dist:
		var d := float(dist[c])
		if d < maxf(1.0, gap * 0.6) or d > gap * 1.8 + 3.0 or c == from or not level.is_walkable(c) or level.char_at(c) in ["D", "U", "X"]:
			continue
		near.append(c)
	var best := NO_CELL
	var best_score := -INF
	for k in mini(near.size(), 48):
		var c: Vector3i = near[_rng.randi() % near.size()] if near.size() > 48 else near[k]
		var at := level.center(c)
		var to := _flat(at - p.global_position).normalized()
		var ahead := fwd.dot(to)
		if (ahead > 0.15 and at.distance_to(p.global_position) < 3.0) or _anyone_sees(at):
			continue  # (round a corner in front of them will do, if not too near)
		var score := -absf(float(dist[c]) - gap) - ahead * 3.0 + _rng.randf()
		if _clear(space, at + Vector3.UP * 1.9, view.origin):
			score += 4.0
		if score > best_score:
			best_score = score
			best = c
	return best


## Would anybody see him (whole) at `at`: in front of them, nothing between?
func _anyone_sees(at: Vector3) -> bool:
	var space := get_world_3d().direct_space_state
	for p in _here():
		var view := _view_of(p)
		var to := at + Vector3.UP * 1.6 - view.origin
		if to.length() > 24.0 or (-view.basis.z).dot(to.normalized()) < 0.42:
			continue
		if _clear(space, view.origin, at + Vector3.UP * 1.9) or _clear(space, view.origin, at + Vector3.UP * 0.9):
			return true
	return false


# TURN, SCREAM, CHASE ------------------------------------------------------------------------------

## Obeying: his back to you, and then he is not there.
func _obey(why: String) -> void:
	_go_phase(Phase.TURN, Mode.RETREAT, why)
	pounding = false
	look = CastigadoModel.Pose.OBEY
	_left = TURN_TIME
	yaw += PI
	_turn_fx.rpc()


func _scream_at(p: Player, why: String, long := true) -> void:
	target = p
	target_id = p.peer_id
	_turns[p] = _clock
	_eyes.clear()
	_framed = 0.0
	pounding = false
	look = CastigadoModel.Pose.SCREAM
	_left = SCREAM_TIME if long else RELAY_SCREAM
	_face_to(p.global_position)
	_go_phase(Phase.SCREAM, Mode.STALK, why)
	_yell.rpc("cas_scream" if long else "cas_relay")
	moment.emit("look" if long else "relay", p)


func _run() -> void:
	_go_phase(Phase.CHASE, Mode.CHASE, "corre a por %s" % target.display_name)
	look = CastigadoModel.Pose.RUN
	_left = RUN_TIME
	_relay_in = RELAY_COOL
	_door_t = 0.0
	var spot := _spot_of(target)
	_blind = spot != null and not in_sight(spot, global_position)
	if _blind:
		_note(events, "no sabe dónde está %s" % target.display_name)
		_left = SEARCH_TIME
		_listening = 0.0
		_stops = _places_to_look(spot)
		target_id = 0  # (his eyes are on nobody)


## Is that hiding place in the same room as `at`? (A corridor goes all the
## way round the school: there, only if there is nothing between.)
func in_sight(spot: HideSpot, at: Vector3) -> bool:
	var cell := level.nearest_walkable(level.cell_of(at))
	var room := level.layout.room_at(cell)
	if room >= 0 and room != level.layout.room_at(spot.access):
		return false
	if room >= 0 and level.layout.room_type_at(cell) != "hall":
		return true
	return _clear(get_world_3d().direct_space_state, at + Vector3.UP * 1.9, level.center(spot.access) + Vector3.UP)


## Through the room they are in, near enough to be heard breathing, and on to
## some other.
func _places_to_look(spot: HideSpot) -> Array[Vector3]:
	var out: Array[Vector3] = []
	var around := level.layout.distances(spot.access, "U")
	for span: Array in [[2, 4], [9, 16]]:
		var cells: Array[Vector3i] = []
		for c: Vector3i in around:
			if int(around[c]) >= span[0] and int(around[c]) <= span[1] and level.is_walkable(c) and not level.char_at(c) in ["D", "U", "X"] \
					and (level.layout.room_at(c) == level.layout.room_at(spot.access)) == out.is_empty():
				cells.append(c)
		if not cells.is_empty():
			out.append(level.center(cells[_rng.randi() % cells.size()]))
	return out


func _hunt(here: Array[Player], delta: float) -> void:
	_left -= delta
	if target == null or not target in here:
		_obey("ya no está")
		return
	if _left <= 0.0 or (_blind and _stops.is_empty()):
		_obey("no le encuentra" if _blind else "se cansa")
		return
	# A friend looks at him: he is theirs.
	if _relay_in <= 0.0:
		for p in here:
			if p != target and not p.is_hidden() and float(_eyes.get(p, 0.0)) >= LOOK_TIME:
				_scream_at(p, "%s le mira: cambia de presa" % p.display_name, false)
				return
	if _blind:
		_look_for(here, delta)
		return
	var spot := _spot_of(target)
	_go(level.center(spot.access) if spot else target.global_position, delta)
	var d := target.global_position - global_position
	var reach := 1.7 if spot else CATCH
	if absf(d.y) < 1.2 and Vector2(d.x, d.z).length() < reach and not pounding \
			and (spot or _clear(get_world_3d().direct_space_state, global_position + Vector3.UP * 1.1, target.global_position + Vector3.UP * (0.7 if target.net_crouch else 1.1))):
		caught.emit(target)


func _go(goal: Vector3, delta: float) -> void:
	look = CastigadoModel.Pose.RUN
	var before := global_position
	_walk(goal, speed() * delta, delta)
	var moved := _flat(global_position - before)
	if moved.length() > 0.001:
		_facing = moved.normalized()
		yaw = atan2(_facing.x, _facing.z) + PI
	elif not pounding:
		_face_to(goal)


## He set off with nobody to be seen: from one place to the next, listening
## at each. Whoever is out where he can see or hear them, he has.
func _look_for(here: Array[Player], delta: float) -> void:
	var space := get_world_3d().direct_space_state
	for p in here:
		if p.is_hidden() or _immune.has(p):
			continue
		var d := p.global_position.distance_to(global_position)
		var sees := _clear(space, global_position + Vector3.UP * 1.9, p.global_position + Vector3.UP)
		if (sees and d < MEET) or (p == target and (sees or level.layout.distances(level.nearest_walkable(level.cell_of(global_position)), "U").get(
				level.nearest_walkable(level.cell_of(p.global_position)), 999) <= NOTICE)):
			_blind = false
			target = p
			target_id = p.peer_id
			_left = RUN_TIME
			_note(events, "da con %s" % p.display_name)
			return
	if _listening > 0.0:
		_listening -= delta
		look = CastigadoModel.Pose.LURK
		if _listening <= 0.0:
			_stops.pop_front()
		return
	_go(_stops[0], delta)
	if _flat(_stops[0] - global_position).length() < 0.2:
		_listening = LISTEN_TIME


func _walk(goal_pos: Vector3, dist: float, delta: float) -> void:
	pounding = false
	_repath -= delta
	if _repath <= 0.0 or _path.is_empty():
		_repath = 0.2
		var goal := level.nearest_walkable(level.cell_of(goal_pos))
		var here := level.nearest_walkable(level.cell_of(global_position))
		_path = level.path(here, goal, "")  # (the boards across a door do not stop him)
		if not _path.is_empty():
			# Not back to the middle of this cell if he is already past it.
			var step := Vector3(_path[0] - here)
			var off := _flat(global_position - level.center(here))
			var along := Vector3(step.x, 0.0, step.z).normalized()
			if (off - along * off.dot(along)).length() > 0.25:
				_path.push_front(here)
	while not _path.is_empty() and _flat(level.center(_path[0]) - global_position).length() < 0.12:
		_path.pop_front()
	if not _path.is_empty() and _shut_door(_path[0], delta):
		return
	# (As fast as he is, a step can be past this cell's middle.)
	while _path.size() > 1 and level.door_at(_path[1]) == null:
		var there := level.center(_path[0])
		there.y = global_position.y
		var left := global_position.distance_to(there)
		if left > dist:
			break
		global_position = there
		dist -= left
		_path.pop_front()
	var dest := goal_pos if _path.is_empty() else level.center(_path[0])
	if _path.is_empty() and not level.is_walkable(level.cell_of(goal_pos)):
		dest = level.center(level.nearest_walkable(level.cell_of(goal_pos)))
	dest.y = global_position.y
	global_position = global_position.move_toward(dest, dist)


## A shut door in his way: he beats on it, and it does not hold for long.
func _shut_door(next: Vector3i, delta: float) -> bool:
	var door := level.door_at(next)
	if door == null:
		door = level.door_at(level.cell_of(global_position))
	if door == null or not door.blocks():
		_door_t = 0.0
		return false
	if door.is_open:
		return true  # (giving way)
	pounding = true
	look = CastigadoModel.Pose.POUND
	_face_to(door.global_position)
	_door_t += delta
	if _door_t >= DOOR_TIME * (0.75 if enraged else 1.0) and door.ready_to_move():
		_door_t = 0.0
		door.set_open.rpc(true, false, door.swing_from(global_position))
		_burst_fx.rpc(door.global_position)
		_note(events, "tira una puerta")
	return true


func _face_to(at: Vector3) -> void:
	var to := _flat(at - global_position)
	if to.length() > 0.05:
		_facing = to.normalized()
		yaw = atan2(_facing.x, _facing.z) + PI


func _go_phase(ph: Phase, m: Mode, why: String) -> void:
	if ph != phase:
		_note(events, "%s > %s  %s" % [Phase.keys()[phase], Phase.keys()[ph], why])
	phase = ph
	_last_edge = [mode, m]
	mode = m
	_path.clear()
	_repath = 0.0


# --- every machine: what happens ------------------------------------------------------------------

## Nearer: a shoe on the floor behind you; from close, him (he never speaks:
## a sob held behind the teeth, nails on the wall); and the camcorder in the
## hand of whoever he is after beeps, once more each time: it sees what is
## behind them.
@rpc("authority", "call_local", "reliable")
func _step_fx(at: Vector3, n: int) -> void:
	Sfx.play_3d(level, at + Vector3.UP * 0.1, "cas_shoe", [-6.0, -4.0, -2.0, -1.0, 0.0, 0.0][clampi(n, 0, 5)], MAX_DB)
	_note(sounds, "zapato")
	_warn(n)
	if n in [2, 4]:
		_utter("cas_near" if n == 2 else "cas_near2", 0.0)


## (`target_id` may come after this: the step does not.)
func _warn(n: int) -> void:
	await get_tree().create_timer(0.35).timeout
	var me := _prey()
	if n < 1 or me == null or me != _taken_here() or not me.alive or not me.has_camera or me.camcorder.battery <= 0.0:
		return
	for i in n:
		if phase != Phase.STALK or not is_instance_valid(me):
			return
		Sfx.play(self, "rec_beep", -13.0, 1.25)
		await get_tree().create_timer(0.16).timeout


@rpc("authority", "call_local", "reliable")
func _yell(id: String) -> void:
	_utter(id, 4.0)
	shake = maxf(shake, 0.5)


func _utter(id: String, db: float) -> void:
	voice.stream = Sfx.get_stream(id)
	voice.volume_db = db
	voice.pitch_scale = _rng.randf_range(0.97, 1.03)
	voice.play()
	Sfx.heard(id, voice.global_position, db, MAX_DB)
	_note(sounds, id)


@rpc("authority", "call_local", "reliable")
func _turn_fx() -> void:
	_utter("cas_turn", 0.0)
	glitch = 1.0


@rpc("authority", "call_local", "reliable")
func _gone_fx(at: Vector3) -> void:
	Sfx.play_3d(level, at + Vector3.UP * 1.2, "static", -12.0)
	glitch = 0.7


@rpc("authority", "call_local", "reliable")
func _burst_fx(at: Vector3) -> void:
	Sfx.play_3d(level, at + Vector3.UP * 1.2, "cas_burst", 2.0, MAX_DB)
	shake = 1.0


# --- every machine: what you see and hear ------------------------------------------------------------

func _process(delta: float) -> void:
	_scare = maxf(0.0, _scare - delta)
	glitch = maxf(0.0, glitch - delta * 2.5)
	var awake := state != State.DORMANT
	var hunting := awake and state == State.STALKING
	var running := hunting and phase == Phase.CHASE and not pounding
	_rig.rotation.y = yaw if state == State.FEEDING or phase == Phase.STALK else lerp_angle(_rig.rotation.y, yaw, minf(1.0, delta * (5.0 if phase == Phase.TURN else 10.0)))
	var moved := _flat(global_position - _prev_pos).length() / maxf(delta, 0.0001)
	_prev_pos = global_position
	_shown_speed = lerpf(_shown_speed, minf(moved, 10.0), minf(1.0, delta * 8.0)) if running else 0.0
	var prey := _prey()
	_rig.watch = prey.camera.global_position if prey else Vector3.INF
	_show_heed(delta)
	_rig.near = clampf((step_n - 1) / float(GAPS.size() - 2), 0.0, 1.0) if phase == Phase.STALK else 0.0
	_rig.drive(look, _shown_speed, delta)
	var taken := _taken_here() if _scare > 0.0 else null
	if taken:
		_rig.hold_to_lens(taken.camera.global_transform, _scare_time - _scare, _rng.randf() if Settings.flash_scale() >= 1.0 else 0.0)
	else:
		_rig.let_go_of_lens()
	var me := _viewer()
	var d := me.global_position.distance_to(global_position) if me and not me.away else INF
	# At your back: the nearer the louder.
	var breath := -60.0
	if hunting and phase == Phase.STALK and step_n >= 1:
		breath = [-60.0, -16.0, -10.0, -5.0, 0.0, 5.0][clampi(step_n, 0, 5)]
	elif phase == Phase.WALL:
		breath = -14.0
	elif hunting and phase == Phase.CHASE and look == CastigadoModel.Pose.LURK:
		breath = 4.0  # (in the room where you are hiding)
	jingle.volume_db = move_toward(jingle.volume_db, breath, delta * 40.0)
	var heart := 1.0 if (running and look != CastigadoModel.Pose.LURK) or (hunting and pounding) else -60.0
	_heart.volume_db = move_toward(_heart.volume_db, heart, delta * (90.0 if heart > -60.0 else 25.0))
	if _heart.volume_db > -59.0 and not _heart.playing:
		_heart.play()
	elif _heart.volume_db <= -59.0 and _heart.playing:
		_heart.stop()
	if running and _shown_speed > 0.8:
		_step_in -= delta * _shown_speed
		if _step_in <= 0.0:
			_step_in = CastigadoModel.STRIDE * 0.5
			_stomp(1.0, d)
	if hunting and look == CastigadoModel.Pose.SCREAM:
		# On the spot, each sooner than the last: when he will come.
		var due := CastigadoAnim.STAMPS.filter(func(at: float) -> bool: return _rig.into() >= at).size()
		if due > _stamps:
			_stomp(float(due) / CastigadoAnim.STAMPS.size(), d)
		_stamps = due
	else:
		_stamps = 0
	if hunting and pounding:
		_pound_in -= delta
		if _pound_in <= 0.0:
			_pound_in = _rng.randf_range(0.24, 0.36)
			Sfx.play_3d(level, global_position + Vector3.UP * 1.3, "cas_pound", 2.0, MAX_DB)
			shake = maxf(shake, 0.6 * clampf(1.0 - d / 12.0, 0.0, 1.0))
	_shake_view(me, delta)


## A foot of his on the floor (`k`: 0..1, how hard), `d` metres from you.
func _stomp(k: float, d: float) -> void:
	var db := lerpf(3.0, 9.0, k)
	steps.pitch_scale = _rng.randf_range(0.86, 1.0)
	steps.volume_db = db
	steps.play()
	Sfx.heard("cas_step", global_position, db, MAX_DB)
	_note(sounds, "pisada")
	shake = maxf(shake, k * clampf(1.15 - d / 26.0, 0.0, 1.0))


## His head, a click at a time, over his shoulder to whoever looks at his
## back; and all at once to the wall again when he is filmed or left alone.
func _show_heed(delta: float) -> void:
	var who: Player = null
	for p in players:
		if heed_id != 0 and is_instance_valid(p) and p.peer_id == heed_id:
			who = p
	if who == null:
		if _heed_n > 0:
			Sfx.play_3d(level, global_position + Vector3.UP * 1.9, "cas_shoe", -10.0, MAX_DB)
		_heed_t = 0.0
		_heed_n = 0
		_rig.heed = move_toward(_rig.heed, 0.0, delta * 9.0)
		return
	_heed_t += delta
	var n := mini(HEED_CLICKS, 1 + int(_heed_t / HEED_EVERY))
	if n > _heed_n:
		_heed_n = n
		Sfx.play_3d(level, global_position + Vector3.UP * 1.9, "tube_tink", -4.0, MAX_DB)
	_rig.watch = who.camera.global_position
	_rig.heed = move_toward(_rig.heed, float(_heed_n) / HEED_CLICKS, delta * 5.0)


## The floor under whoever is watching.
func _shake_view(me: Player, delta: float) -> void:
	if shake <= 0.0 or me == null or _scare > 0.0:
		return
	shake = maxf(0.0, shake - delta * 3.2)
	var k := shake * shake * 0.05 * lerpf(0.4, 1.0, Settings.flash_scale())
	me.camera.h_offset = _rng.randf_range(-k, k)
	me.camera.v_offset = _rng.randf_range(-k, k)


func _taken_here() -> Player:
	for p in players:
		if is_instance_valid(p) and p.is_local:
			return p
	return null


## Whoever he is after, on every machine (null: nobody, or they are away).
func _prey() -> Player:
	for p in players:
		if is_instance_valid(p) and p.peer_id == target_id:
			return null if p.away else p
	return null


## Whose eyes the picture is.
func _viewer() -> Player:
	if viewer and is_instance_valid(viewer):
		return viewer
	return _taken_here()
