class_name Presenter
extends Entity
## "La Presentadora" (second night): the hostess of Canal 9's children's
## quiz. She still runs her show, through the building's speakers and her
## hand microphone, with the crew as contestants. She stands on the show's
## set, waiting for her cue, until the first master tape is taken.
##
## Between rounds she roams the building and hunts like anything that sees
## and hears: in her view (further with your light on), running, talking.
## Every so often, a round (Game), announced on every speaker:
##   SIMON   «¡Canal 9 dice...!»: orders by name (crouch, stand, light on or
##           off, look at me, raise the camera, come out) or to everyone
##           (freeze). Without «Canal 9 dice» it is a trap: obey it and you
##           lose. A few seconds to do it, counted down.
##   FIND    hide-and-seek, she hides: she is gone, then somewhere in the
##           building, giggling now and then. Find her (close, in your view)
##           before the time is up.
##   QUIET   «¡Silencio en el plató!»: nobody runs, talks or fires a flash.
##   SEEK    hide-and-seek, she seeks: she counts with her hands over her
##           eyes, then looks, in the hiding places too.
## Losers are marked: she knows where they are for a while and goes for
## them («¡Vamos a por ti!»). A round won by everyone buys a commercial
## break (AD): she stands frozen. Her voice is the Locutor's broken PA
## voice, pitched up; her lines come as subtitles.
## The host decides everything; the rest show it (position, pose, the gait
## from how fast she moves, the round from `game`, `game_phase`, `game_left`)
## and play her lines as the host says them.

enum Game { NONE, SIMON, FIND, QUIET, SEEK, AD }

## Metres a second: roaming, going to a noise or a sighting, after someone,
## after someone marked.
const WALK := 1.3
const SEEK_SPEED := 2.3
const CHASE := 3.0
const MARKED := 3.4
const PER_TAPE := 0.05
const SOLO_MULT := 0.9
const RAGE_MULT := 1.15
const CATCH := 0.95
## Her eyes: this far with your light on, without, crouched (factor).
const SIGHT := 12.0
const SIGHT_DARK := 6.0
## Rounds: the first after she wakes, then every so often (sooner with all
## the masters taken).
const FIRST_ROUND := 22.0
const ROUND_MIN := 28.0
const ROUND_MAX := 42.0
## SIMON: orders per round; the check (after the order and the count) and
## how long «freeze» must be held.
const ORDERS_MIN := 2
const ORDERS_MAX := 3
const ORDER_CHECK := 6.6
const FREEZE_HOLD := 3.0
const ORDER_GAP := 2.5
## FIND: seconds she counts unseen, then to find her; close enough, in view.
const FIND_COUNT := 10.0
const FIND_TIME := 50.0
const FIND_REACH := 3.5
## QUIET, SEEK (count, look), AD.
const QUIET_TIME := 14.0
const SEEK_COUNT := 15.0
const SEEK_TIME := 40.0
const AD_TIME := 18.0
## Marked: she knows where they are this long.
const MARK_TIME := 20.0
const HOLD_MAX := 2.0
const NUDGE_AFTER := 45.0
## The orders: key -> everyone (true) or someone by name.
const ORDERS := {"freeze": true, "crouch": false, "stand": false, "light_on": false, "light_off": false,
		"look": false, "raise": false, "hide_out": false}

## Replicated.
var look := PresenterModel.Pose.DORMANT
var yaw := 0.0
var game := Game.NONE
var game_phase := 0
var game_left := 0.0
## Who is marked (peer ids), for everyone's screen.
var marked_ids := PackedInt32Array()

## Every machine: she said something (key, the name in it, «Canal 9 dice»,
## through the building's speakers or not).
signal spoke(key: String, who: String, says: bool, pa: bool)

var _rig: PresenterModel
var _goal := Vector3.ZERO
var _has_goal := false
var _unreachable := false
var _round_in := FIRST_ROUND
var _last_game := Game.NONE
var _marked := {}  # Player -> seconds left
var _line_cool := {}
var _step_in := 0.0
var _prev_pos := Vector3.ZERO
var _shown_speed := 0.0
# SIMON
var _orders_left := 0
var _order := ""
var _order_who: Player = null
var _order_says := true
var _order_t := 0.0
var _order_before := {}  # Player -> state when the order was given (traps)
var _order_moved := {}
var _round_losers: Array[Player] = []
# FIND / SEEK
var _giggle_in := 0.0
var _spots_left: Array = []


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
	_rig = PresenterModel.new()
	_rig.name = "Presenter"
	add_child(_rig)
	_rng.randomize()
	# Her open microphone: hum, crackle, the feedback's whine.
	jingle.stream = Sfx.get_stream("ann_hum", true)
	jingle.unit_size = 1.6
	jingle.max_distance = 16.0
	jingle.volume_db = -60.0
	jingle.play()
	drone.volume_db = -80.0
	steps.stream = Sfx.get_stream("ann_step")
	steps.unit_size = 2.2
	voice.unit_size = 3.0
	voice.max_distance = 30.0
	for player: AudioStreamPlayer3D in [jingle, drone, voice, steps]:
		player.bus = "Effects"
		player.max_db = MAX_DB
	var sync := MultiplayerSynchronizer.new()
	sync.name = "Sync"
	var cfg := SceneReplicationConfig.new()
	for prop in ["net_pos", "state", "tapes", "enraged", "mode", "look", "yaw", "game", "game_phase", "game_left", "marked_ids"]:
		var path := NodePath(".:" + prop)
		cfg.add_property(path)
		cfg.property_set_replication_mode(path, SceneReplicationConfig.REPLICATION_MODE_ALWAYS)
	sync.replication_config = cfg
	sync.replication_interval = 1.0 / 30.0
	add_child(sync)


## Waiting for her cue on the show's set, facing the cameras.
func place_dormant(at: Vector3) -> void:
	global_position = at
	net_pos = at
	var face := level._toward_middle(level.cell_of(at))
	yaw = atan2(face.x, face.z) + PI
	_facing = face
	look = PresenterModel.Pose.DORMANT


func wake() -> void:
	if state == State.DORMANT:
		state = State.STALKING
		mode = Mode.WANDER
		look = PresenterModel.Pose.IDLE
		_round_in = FIRST_ROUND
		_wake_fx.rpc(global_position)
		_line("pr_hello", "", false, true)


func cry() -> void:
	cry_pending = false


func speed() -> float:
	var s := WALK
	if mode == Mode.CHASE:
		s = MARKED if _marked.has(target) else CHASE
	elif mode in [Mode.INVESTIGATE, Mode.SEARCH]:
		s = SEEK_SPEED
	s += PER_TAPE * tapes
	if Net.is_solo():
		s *= SOLO_MULT
	return s * RAGE_MULT if enraged else s


## The flash: it does not burn her. In «silence» it loses the round, and it
## is heard.
func flash_hits(p: Player) -> bool:
	if game == Game.QUIET and not _round_losers.has(p):
		_round_losers.append(p)
	hear(p.global_position, 8.0)
	return false


func flashed(_p: Player) -> void:
	pass


func hint(pos: Vector3) -> void:
	_clue_pos = pos
	_clue_age = 0.0
	_clue_player = null
	_clue_precise = false
	_clue_seen = false
	if mode == Mode.WANDER:
		_go(Mode.INVESTIGATE, "una pista")


## The catch: her painted face right in front of their eyes.
func lunge_at(p: Player) -> void:
	state = State.FEEDING
	look = PresenterModel.Pose.LUNGE
	var cam := p.camera
	var fwd := -cam.global_transform.basis.z
	fwd.y = 0.0
	fwd = fwd.normalized() if fwd.length() > 0.01 else Vector3.FORWARD
	var front := cam.global_position + fwd * 0.7
	global_position = Vector3(front.x, p.global_position.y, front.z)
	net_pos = global_position
	yaw = atan2(fwd.x, fwd.z)
	_marked.erase(p)
	_screech.rpc()


func screamer(seconds: float) -> void:
	_scare = seconds


func resume() -> void:
	state = State.STALKING
	global_position = level.center(level.nearest_walkable(level.cell_of(global_position)))
	_clue_age = 12.0
	look = PresenterModel.Pose.IDLE
	_go(Mode.WANDER, "suelta a su presa")


func debug_info() -> Dictionary:
	return {
		"state": state, "mode": mode, "mode_left": _mode_left, "edge": _last_edge,
		"target": target.display_name if target else "",
		"seen": _seen.map(func(p: Player) -> String: return p.display_name),
		"clue_age": _clue_age, "clue_seen": _clue_seen, "clue_precise": _clue_precise,
		"clue_spot": String(_clue_spot.name) if _clue_spot else "",
		"calm": 0.0, "patience": 0.0, "enraged": enraged, "pose": PresenterModel.Pose.keys()[look],
		"game": Game.keys()[game], "game_left": game_left, "marked": _marked.keys().map(func(p: Player) -> String: return p.display_name),
	}


func is_marked(p: Player) -> bool:
	return _marked.has(p)


# --- host -------------------------------------------------------------------------

func _physics_process(delta: float) -> void:
	if not is_multiplayer_authority():
		global_position = global_position.lerp(net_pos, minf(1.0, delta * 12.0))
		return
	_feeding_for = _feeding_for + delta if state == State.FEEDING else 0.0
	if _feeding_for > 6.0 and not _alive().is_empty():
		resume()
	if state == State.STALKING:
		_clock += delta
		var alive := _alive()
		_sense_in -= delta
		if _sense_in <= 0.0:
			_sense_in = SENSE_EVERY
			_sense_pr(alive)
		_clue_age += delta
		var ids := PackedInt32Array()
		for p: Player in _marked.keys():
			_marked[p] = float(_marked[p]) - delta
			if _marked[p] <= 0.0 or not p.alive:
				_marked.erase(p)
			else:
				ids.append(p.peer_id)
		if ids != marked_ids:
			marked_ids = ids
		var before := global_position
		match game:
			Game.NONE:
				_round_in -= delta
				if _round_in <= 0.0 and mode != Mode.CHASE and _marked.is_empty():
					_start_round(alive)
				else:
					_hunt(alive, delta)
			Game.SIMON:
				_simon(alive, delta)
			Game.FIND:
				_find(alive, delta)
			Game.QUIET:
				_quiet(alive, delta)
			Game.SEEK:
				_seek(alive, delta)
			Game.AD:
				look = PresenterModel.Pose.DORMANT
				game_left -= delta
				if game_left <= 0.0:
					_end_round("fin de la pausa")
		var flat := _flat(global_position - before)
		if flat.length() > 0.001:
			_facing = flat.normalized()
		elif game in [Game.SIMON, Game.QUIET] and _order_who:
			var to := _flat(_order_who.global_position - global_position)
			if to.length() > 0.01:
				_facing = to.normalized()
		yaw = atan2(_facing.x, _facing.z) + PI  # (the model faces -Z)
		if game in [Game.NONE, Game.SEEK] or not _marked.is_empty():
			_try_catch_pr(alive)
	net_pos = global_position


func _sense_pr(alive: Array[Player]) -> void:
	_seen.clear()
	_dist = level.layout.distances(level.nearest_walkable(level.cell_of(global_position)), "U")
	var space := get_world_3d().direct_space_state
	for p in alive:
		var m: Array = _motion.get(p, [p.global_position, Vector3.ZERO])
		var vel: Vector3 = (p.global_position - m[0]) / SENSE_EVERY
		_motion[p] = [p.global_position, (m[1] as Vector3).lerp(vel, 0.5)]
		# Marked: she knows where they are.
		if _marked.has(p):
			_learn(p, true, false)
			if p.is_hidden():
				_clue_spot = _spot_of(p)
			continue
		if game in [Game.FIND, Game.AD] or (game == Game.SEEK and game_phase == 0):
			continue  # (hidden away, frozen, or counting with her eyes shut)
		if _sees_player(space, p):
			_seen.append(p)
			_learn(p, true, true)
			continue
		var reach := _noise_of(p) * 0.8
		if reach > 0.0:
			var n := _steps_to(p.global_position)
			if n <= reach:
				_learn_heard(p, n, reach)


func _sees_player(space: PhysicsDirectSpaceState3D, p: Player) -> bool:
	if p.is_hidden():
		return false
	var eye := global_position + Vector3.UP * 1.65
	var chest := p.global_position + Vector3.UP * (0.6 if p.net_crouch else 1.15)
	var to := chest - eye
	var d := to.length()
	var reach := SIGHT if p.net_light else SIGHT_DARK
	if p.net_crouch:
		reach *= 0.6
	if d > reach:
		return false
	if d > 2.5 and _flat(to).normalized().dot(_facing) < 0.2:
		return false
	return _clear(space, eye, chest)


## Between rounds: she hunts what she sees and hears; the marked first.
func _hunt(alive: Array[Player], delta: float) -> void:
	_mode_left -= delta
	look = PresenterModel.Pose.IDLE
	var fresh := _clue_age < 1.2 and _clue_precise and _clue_player and _clue_player.alive
	if fresh:
		if mode != Mode.CHASE:
			target = _clue_player
			_go(Mode.CHASE, "va a por %s" % _clue_player.display_name)
			if _marked.has(_clue_player):
				_line("pr_fail", _clue_player.display_name)
		_goal = _snap(_clue_pos + _flat(_clue_vel) * 0.5)
		_has_goal = true
		look = PresenterModel.Pose.HUNT
	elif mode == Mode.CHASE:
		_go(Mode.INVESTIGATE, "le pierde")
		_goal = _snap(_clue_pos)
		_has_goal = true
	elif _clue_age < 12.0 and not _unreachable:
		if mode != Mode.INVESTIGATE or _heard_new or not _has_goal:
			_heard_new = false
			_go(Mode.INVESTIGATE, "oye o ve algo")
			_goal = _snap(_clue_pos)
			_has_goal = true
		if _flat(global_position - _goal).length() < 0.4:
			_clue_age = 12.0
			_go(Mode.WANDER, "no hay nadie")
	else:
		if _unreachable:
			_unreachable = false
			_clue_age = 12.0
		if _clue_age > NUDGE_AFTER and not alive.is_empty():
			var p: Player = alive[_rng.randi() % alive.size()]
			hint(_snap(p.global_position + Vector3(_rng.randf_range(-3.0, 3.0), 0.0, _rng.randf_range(-3.0, 3.0))))
			_goal = _clue_pos
			_has_goal = true
		elif mode != Mode.WANDER:
			_go(Mode.WANDER, "ronda")
		if mode == Mode.WANDER and (not _has_goal or _flat(global_position - _goal).length() < 0.4 or _mode_left <= 0.0):
			_goal = level.center(_wander_cell())
			_has_goal = true
			_mode_left = 16.0
	if _has_goal:
		_walk_pr(_goal, speed() * delta, delta)
		_door_guard()


# --- the rounds --------------------------------------------------------------------

## A round: the next one (never the same twice running), or `forced`.
func _start_round(alive: Array[Player], forced := -1) -> void:
	var people := _contestants(alive)
	if people.is_empty():
		_round_in = 10.0
		return
	var pool: Array = [Game.SIMON, Game.FIND, Game.QUIET, Game.SEEK]
	pool.erase(_last_game)
	var g: Game = pool[_rng.randi() % pool.size()] if forced < 0 else forced as Game
	_last_game = g
	_round_losers.clear()
	_go(Mode.WANDER, "empieza una prueba")
	_has_goal = false
	game = g
	game_phase = 0
	_note(events, "prueba: %s" % Game.keys()[g])
	match g:
		Game.SIMON:
			_orders_left = _rng.randi_range(ORDERS_MIN, ORDERS_MAX)
			game_left = 0.0
			_next_order(people)
		Game.FIND:
			game_left = FIND_COUNT
			_line("pr_find", "", false, true, true)
			_hide_somewhere(alive)
		Game.QUIET:
			game_left = QUIET_TIME
			_line("pr_quiet", "", false, true, true)
		Game.SEEK:
			game_left = SEEK_COUNT
			_line("pr_seek", "", false, true, true)
			_spots_left = level.hide_spots.duplicate()


## Who plays: the living, not the house's bots.
func _contestants(alive: Array[Player]) -> Array[Player]:
	var out: Array[Player] = []
	for p in alive:
		if not p.is_bot:
			out.append(p)
	return out


func _end_round(why: String) -> void:
	_note(events, why)
	var won := _round_losers.is_empty()
	for p in _round_losers:
		if p.alive:
			_marked[p] = MARK_TIME * (1.4 if enraged else 1.0)
	if game != Game.AD and won and game != Game.NONE:
		# Everyone did well: a commercial break, she stands frozen.
		game = Game.AD
		game_phase = 0
		game_left = AD_TIME
		_applause.rpc()
		_line("pr_ad", "", false, true, true)
		return
	if not _round_losers.is_empty():
		_applause.rpc()
		_line("pr_fail", _round_losers[0].display_name, false, true, true)
	game = Game.NONE
	game_phase = 0
	game_left = 0.0
	_order_who = null
	_round_in = _rng.randf_range(ROUND_MIN, ROUND_MAX) * (0.55 if enraged else 1.0)
	_round_losers.clear()


# SIMON ------------------------------------------------------------------------

func _next_order(people: Array[Player]) -> void:
	var keys := ORDERS.keys()
	var key: String = keys[_rng.randi() % keys.size()]
	var who: Player = null if ORDERS[key] else people[_rng.randi() % people.size()]
	# Orders that make sense for them now.
	if who and key == "raise" and not who.has_camera:
		key = "crouch"
	if who and key == "hide_out" and not who.is_hidden():
		key = "stand" if who.net_crouch else "crouch"
	if who and key == "light_on" and who.net_light:
		key = "light_off"
	elif who and key == "light_off" and not who.net_light:
		key = "light_on"
	# The trap, now and then (never in the first minute, never «freeze»):
	# without «Canal 9 dice», obeying loses.
	var says: bool = ORDERS[key] or _clock < 70.0 or _rng.randf() > (0.45 if tapes >= Tuning.TV_CORRUPT_AT else 0.25)
	_give_order(key, who, says)


func _give_order(key: String, who: Player, says: bool) -> void:
	_order = key
	_order_who = who
	_order_says = says
	_order_t = 0.0
	_order_moved.clear()
	_order_before.clear()
	for p in _contestants(_alive()):
		_order_before[p] = _state_for(p, key)
	game_phase = 1
	_line("pr_" + key, who.display_name if who else "", says, true, true)


## Whether `p` is doing what `key` asks right now.
func _state_for(p: Player, key: String) -> bool:
	match key:
		"crouch":
			return p.net_crouch or p.is_hidden()
		"stand":
			return not p.net_crouch and not p.is_hidden()
		"light_on":
			return p.net_light
		"light_off":
			return not p.net_light
		"raise":
			return p.net_raise > 0.85
		"hide_out":
			return not p.is_hidden()
		"look":
			var view := _view_of(p)
			var to := (global_position + Vector3.UP * 1.6 - view.origin).normalized()
			return (-view.basis.z).dot(to) > 0.8
	return true


func _simon(alive: Array[Player], delta: float) -> void:
	look = PresenterModel.Pose.PRESENT
	if game_phase == 2:
		# Between orders.
		game_left -= delta
		if game_left <= 0.0:
			if _orders_left <= 0 or _contestants(alive).is_empty():
				_end_round("acaba «Canal 9 dice»")
			else:
				_next_order(_contestants(alive))
		return
	_order_t += delta
	game_left = maxf(0.0, ORDER_CHECK - _order_t)
	var people := _contestants(alive)
	var judged: Array[Player] = people
	if _order_who:
		judged = [_order_who]
	if _order == "freeze" and _order_t >= ORDER_CHECK:
		# Held still for a while: anyone who moves loses.
		for p in judged:
			if p in people and velocity_of(p).length() > 0.6 and not _order_moved.has(p):
				_order_moved[p] = true
		if _order_t < ORDER_CHECK + FREEZE_HOLD:
			return
	elif _order_t < ORDER_CHECK:
		return
	var lost: Array[Player] = []
	for p in judged:
		if not p in people:
			continue
		var ok: bool
		if _order == "freeze":
			ok = not _order_moved.has(p)
		elif _order_says:
			ok = _state_for(p, _order)
		else:
			# A trap: changing to do it is obeying.
			ok = not (_state_for(p, _order) and not bool(_order_before.get(p, false)))
		if not ok:
			lost.append(p)
	for p in lost:
		if not _round_losers.has(p):
			_round_losers.append(p)
	if lost.is_empty() and _order_who:
		_line("pr_good", _order_who.display_name, false, true, true)
	elif not lost.is_empty():
		_line("pr_fail", lost[0].display_name, false, true, true)
	_orders_left -= 1
	_order_who = null
	game_phase = 2
	game_left = ORDER_GAP


# FIND -------------------------------------------------------------------------

## Gone, and somewhere else: a corner of a room far from everyone (not the
## hall, not past the boards).
func _hide_somewhere(alive: Array[Player]) -> void:
	_vanish_fx_pr.rpc(global_position)
	var dist := level.layout.distances(level.nearest_walkable(level.cell_of(global_position)), "U")
	var best := level.cell_of(global_position)
	var best_score := -INF
	for k in 40:
		var room := _rng.randi() % level.layout.rooms.size()
		var r: Dictionary = level.layout.rooms[room]
		if r.type == "hall":
			continue
		var rr: Rect2i = r.rect
		var c := Vector3i(_rng.randi_range(rr.position.x, rr.end.x - 1), 0, _rng.randi_range(rr.position.y, rr.end.y - 1))
		if not dist.has(c) or not level.is_walkable(c):
			continue
		var near := INF
		for p in alive:
			near = minf(near, level.center(c).distance_to(p.global_position))
		var score := minf(near, 24.0) + _rng.randf() * 4.0
		if score > best_score:
			best_score = score
			best = c
	global_position = level.center(best)
	net_pos = global_position
	_facing = -level._toward_middle(best)  # (her face to the wall)
	_giggle_in = FIND_COUNT + 2.0


func _find(alive: Array[Player], delta: float) -> void:
	look = PresenterModel.Pose.COVER if game_phase == 0 else PresenterModel.Pose.IDLE
	game_left -= delta
	if game_phase == 0:
		if game_left <= 0.0:
			game_phase = 1
			game_left = FIND_TIME + (10.0 if Net.is_solo() else 0.0)
		return
	_giggle_in -= delta
	if _giggle_in <= 0.0:
		_giggle_in = _rng.randf_range(6.0, 9.0)
		_line("pr_giggle", "", false, false, true)
	var space := get_world_3d().direct_space_state
	for p in _contestants(alive):
		var view := _view_of(p)
		var chest := global_position + Vector3.UP * 1.3
		if view.origin.distance_to(chest) < FIND_REACH and (-view.basis.z).dot((chest - view.origin).normalized()) > 0.6 \
				and _clear(space, view.origin, chest):
			_line("pr_found", p.display_name, false, false, true)
			_end_round("%s la encuentra" % p.display_name)
			return
	if game_left <= 0.0:
		var people := _contestants(alive)
		if not people.is_empty():
			_round_losers.append(people[_rng.randi() % people.size()])  # nobody found her: someone pays
		_end_round("nadie la encuentra")


# QUIET ------------------------------------------------------------------------

func _quiet(alive: Array[Player], delta: float) -> void:
	look = PresenterModel.Pose.PRESENT
	game_left -= delta
	if game_left < QUIET_TIME - 3.0:  # (once she has said it)
		for p in _contestants(alive):
			var loud := _talking(p, 0.4) or (velocity_of(p).length() > 3.3 and not p.net_crouch)
			if loud and not _round_losers.has(p):
				_round_losers.append(p)
				_note(events, "%s hace ruido" % p.display_name)
	if game_left <= 0.0:
		_end_round("acaba el silencio")


# SEEK -------------------------------------------------------------------------

func _seek(alive: Array[Player], delta: float) -> void:
	game_left -= delta
	if game_phase == 0:
		look = PresenterModel.Pose.COVER
		if game_left <= 0.0:
			game_phase = 1
			game_left = SEEK_TIME
			_line("pr_ready", "", false, true, true)
		return
	look = PresenterModel.Pose.HUNT if mode == Mode.CHASE else PresenterModel.Pose.IDLE
	# Anyone she sees: found.
	for p in _seen:
		if not _round_losers.has(p) and not p.is_bot:
			_round_losers.append(p)
			_line("pr_seek_found", p.display_name, false, false, true)
	# The hiding places, nearest first: she looks in each.
	if not _has_goal or _flat(global_position - _goal).length() < 0.4:
		if _has_goal:
			for spot: HideSpot in level.hide_spots_at(level.cell_of(global_position)):
				for p in _contestants(alive):
					if p.is_hidden() and _spot_of(p) == spot and not _round_losers.has(p):
						_round_losers.append(p)
						_line("pr_seek_found", p.display_name, false, false, true)
		_spots_left = _spots_left.filter(func(s: HideSpot) -> bool: return is_instance_valid(s) and _dist.has(s.access))
		var best: HideSpot = null
		for s: HideSpot in _spots_left:
			if best == null or int(_dist[s.access]) < int(_dist[best.access]):
				best = s
		if best:
			_spots_left.erase(best)
			_goal = level.center(best.access)
		else:
			_goal = level.center(_wander_cell())
		_has_goal = true
	_walk_pr(_goal, SEEK_SPEED * delta, delta)
	_door_guard()
	if game_left <= 0.0:
		_end_round("acaba el escondite")


# --- moving, catching, saying -------------------------------------------------------

func _snap(pos: Vector3) -> Vector3:
	if _dist.is_empty():
		_dist = level.layout.distances(level.nearest_walkable(level.cell_of(global_position)), "U")
	var c := level.cell_of(pos)
	if _dist.has(c):
		return level.center(c)
	for r in range(1, 7):
		var best := Vector3i(-1, -1, -1)
		var best_d := INF
		for z in range(c.z - r, c.z + r + 1):
			for x in range(c.x - r, c.x + r + 1):
				var n := Vector3i(x, c.y, z)
				if _dist.has(n):
					var d := Vector2(x - c.x, z - c.z).length()
					if d < best_d:
						best_d = d
						best = n
		if best.x >= 0:
			return level.center(best)
	return level.center(level.nearest_walkable(level.cell_of(global_position)))


func _go(m: Mode, why: String) -> void:
	if m != mode:
		_last_edge = [mode, m]
		_note(events, "%s > %s  %s" % [Mode.keys()[mode], Mode.keys()[m], why])
	mode = m
	_path.clear()
	_repath = 0.0
	_has_goal = false


func _wander_cell() -> Vector3i:
	var here := level.nearest_walkable(level.cell_of(global_position))
	var dist := _dist if not _dist.is_empty() else level.layout.distances(here, "U")
	var best := here
	var best_score := -INF
	for k in 12:
		var room := _rng.randi() % level.layout.rooms.size()
		var rr: Rect2i = level.layout.rooms[room].rect
		var c := Vector3i(_rng.randi_range(rr.position.x, rr.end.x - 1), 0, _rng.randi_range(rr.position.y, rr.end.y - 1))
		if not dist.has(c):
			continue
		var since := _clock - float(_visited.get(room, -100.0))
		var score := since + _rng.randf() * 10.0 - absf(float(dist[c]) - 14.0) * 0.5
		if score > best_score:
			best_score = score
			best = c
	_visited[level.layout.room_at(best)] = _clock
	return best


func _walk_pr(goal_pos: Vector3, dist: float, delta: float) -> void:
	_repath -= delta
	if _repath <= 0.0:
		_repath = 0.3
		var goal := level.nearest_walkable(level.cell_of(goal_pos))
		var here := level.nearest_walkable(level.cell_of(global_position))
		_path = level.path(here, goal, "U")
		if not _path.is_empty():
			var step := Vector3(_path[0] - here)
			var off := _flat(global_position - level.center(here))
			var along := Vector3(step.x, 0.0, step.z).normalized()
			if (off - along * off.dot(along)).length() > 0.08 or level.cell_of(global_position) != here:
				_path.push_front(here)
		elif goal != here:
			_has_goal = false  # (not reachable without the boards)
			_unreachable = true
			return
	while not _path.is_empty() and (level.center(_path[0]) - global_position).length() < 0.06:
		_path.pop_front()
	if not _path.is_empty() and _door_in_way(_path[0]):
		return
	var dest := goal_pos if _path.is_empty() else level.center(_path[0])
	if _path.is_empty():
		var cell := level.cell_of(goal_pos)
		if not level.is_walkable(cell):
			dest = level.center(level.nearest_walkable(cell))
		dest.y = global_position.y
	var to := dest - global_position
	var moved := minf(dist, to.length())
	if moved > 0.0001:
		global_position += to.normalized() * moved


func _try_catch_pr(alive: Array[Player]) -> void:
	var space := get_world_3d().direct_space_state
	for p in alive:
		if game != Game.NONE and game != Game.SEEK and not _marked.has(p):
			continue  # (during a round only the marked are fair game)
		var d := p.global_position - global_position
		if absf(d.y) > 1.2 or Vector2(d.x, d.z).length() > CATCH:
			continue
		if p.is_hidden():
			if _clue_spot == null or _spot_of(p) != _clue_spot or _clue_age > 4.0:
				continue
		elif not _clear(space, global_position + Vector3.UP * 1.1, p.global_position + Vector3.UP * 1.1):
			continue
		target = p
		caught.emit(p)
		return


## A line on every machine (a cooldown per line, unless `now`): through
## the building's speakers (`pa`) or her own microphone, where she stands.
func _line(key: String, who := "", says := false, pa := true, now := false) -> void:
	if not now and _clock - float(_line_cool.get(key, -100.0)) < 10.0:
		return
	_line_cool[key] = _clock
	_say_line.rpc(key, who, says, pa)


@rpc("authority", "call_local", "reliable")
func _say_line(key: String, who: String, says: bool, pa: bool) -> void:
	_note(sounds, key + (" (" + who + ")" if who != "" else ""))
	if not pa:
		voice.stream = Sfx.get_stream(key)
		voice.volume_db = VOICE_DB
		voice.pitch_scale = _rng.randf_range(0.97, 1.03)
		voice.play()
		Sfx.heard(key, voice.global_position, voice.volume_db, MAX_DB)
	spoke.emit(key, who, says, pa)


@rpc("authority", "call_local", "reliable")
func _wake_fx(at: Vector3) -> void:
	Sfx.play_3d(level, at + Vector3.UP * 1.7, "ann_wake", 0.0, MAX_DB)


@rpc("authority", "call_local", "reliable")
func _vanish_fx_pr(at: Vector3) -> void:
	Sfx.play_3d(level, at + Vector3.UP * 1.2, "static", -8.0)


@rpc("authority", "call_local", "reliable")
func _applause() -> void:
	var p := AudioStreamPlayer.new()
	p.stream = Sfx.get_stream("pr_applause")
	p.bus = "Effects"
	p.volume_db = -10.0
	add_child(p)
	p.finished.connect(p.queue_free)
	p.play()


@rpc("authority", "call_local", "reliable")
func _screech() -> void:
	voice.stream = Sfx.get_stream("ann_screech")
	voice.volume_db = 0.0
	voice.play()
	_note(sounds, "chillido")


# --- every machine: what you see and hear -------------------------------------------

func _process(delta: float) -> void:
	_scare = maxf(0.0, _scare - delta)
	_rig.rotation.y = lerp_angle(_rig.rotation.y, yaw, minf(1.0, delta * 8.0)) if state != State.FEEDING else yaw
	var moved := _flat(global_position - _prev_pos).length() / maxf(delta, 0.0001)
	_prev_pos = global_position
	_shown_speed = lerpf(_shown_speed, minf(moved, 5.0), minf(1.0, delta * 6.0))
	_rig.drive(look, _shown_speed, delta)
	if _scare > 0.0:
		var k := _scare / 1.5
		_rig.position = Vector3(_rng.randf_range(-1, 1), _rng.randf_range(-0.4, 0.4), _rng.randf_range(-1, 1)) * 0.04 * k
	else:
		_rig.position = Vector3.ZERO
	# Hidden away while she counts (FIND), she is nowhere to be seen.
	visible = not (game == Game.FIND and game_phase == 0)
	var awake := state != State.DORMANT
	var hum_db := (2.0 if mode == Mode.CHASE else -6.0) if awake and game != Game.AD else -60.0
	jingle.volume_db = move_toward(jingle.volume_db, hum_db, delta * 30.0)
	if awake and _shown_speed > 0.3 and state == State.STALKING:
		_step_in -= delta
		if _step_in <= 0.0:
			_step_in = PresenterModel.STRIDE * 0.5 / maxf(_shown_speed, 0.5)
			steps.pitch_scale = _rng.randf_range(1.05, 1.2)  # (heels)
			steps.volume_db = 0.0 if mode == Mode.CHASE else -5.0
			steps.play()
