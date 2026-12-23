class_name HouseSounds
extends Node3D
## The small sounds of the building (tools/gen_noises.py), each from where it
## is: the lamps near you hum, crackle as they dip and creak as they swing;
## the fridge comes and goes, a tap drips, the clocks tick; and now and then
## timber, a pipe, something in the wall, wind at a window (the station:
## ducts and relays). All low, under steps and voices.
##
## Near the Visita the lamps' hum swells and sags, and dies with their light:
## the same warning their flicker gives, for the ears. When the power goes
## only the tap and the clocks are left.
##
## Presentation only, on every machine; nothing here is replicated, the
## entity does not hear it, and the replays do not keep it.

const NEAR := 6.5          # lamps further than this are not heard
const HUMS := 3            # lamps humming at once
const LOOK_EVERY := 0.25   # which lamps, and what has a wall in between
const WALL_DB := -9.0
const LAMP_DB := -22.0
const TUBE_DB := -23.0
const FRIDGE_DB := -20.0
const CLOCK_DB := -17.0
const DRIP_DB := -14.0
const HUSHED := -60.0
const CREAK_FROM := 0.05   # rad: a lamp swinging less than this is silent
const MAX_TAPS := 2
## What the building does by itself: id -> [takes, volume].
const HOUSE := {"settle": [3, -3.0], "pipe_knock": [2, -8.0], "wall_scratch": [1, -9.0], "window_rattle": [1, -5.0]}
const STATION := {"duct": [2, -5.0], "relay": [2, -8.0], "pipe_knock": [2, -9.0]}
## How high each piece that sounds does so (Level.noisy).
const SOURCE_HEIGHT := {"fridge": 0.4, "counter_sink": 1.0, "bath": 0.6, "wall_clock": 1.9}

var level: Level
var run: Run
var _hums: Array[Hum] = []
var _fixed: Array[Fixed] = []
var _hush := HUSHED
var _look_in := 0.0
var _event_in := 12.0
var _last_event := ""
var _rng := RandomNumberGenerator.new()


## A lamp being heard.
class Hum:
	var player: AudioStreamPlayer3D
	var lamp: FlickerLight
	var db := HUSHED
	var wall := 0.0
	var glow := 1.0
	var tick_in := 0.0
	var creak_in := 0.0
	var swing := 0.0
	var rising := false


## A thing that is always there: the fridge, a tap, a clock.
class Fixed:
	var kind: String
	var player: AudioStreamPlayer3D
	var db := 0.0
	var wall := 0.0
	var left := 0.0
	var on := true


func setup(p_level: Level, p_run: Run) -> void:
	level = p_level
	run = p_run


func _ready() -> void:
	name = "HouseSounds"
	for i in HUMS:
		var h := Hum.new()
		h.player = _player(null, NEAR + 1.0)
		_hums.append(h)
	var taps := 0
	for source: Array in level.noisy:
		var kind: String = source[0]
		var at: Vector3 = source[1] + Vector3.UP * float(SOURCE_HEIGHT[kind])
		match kind:
			"fridge":
				_fix("fridge", at, "fridge_hum", FRIDGE_DB, 7.0)
			"wall_clock":
				_fix("clock", at, "clock_tick", CLOCK_DB, 6.0)
			_:
				if taps < MAX_TAPS:
					taps += 1
					_fix("tap", at, "", DRIP_DB, 9.0)


func _player(stream: AudioStream, reach: float) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new()
	p.stream = stream
	p.unit_size = 1.0
	p.max_distance = reach
	p.max_db = 0.0
	p.volume_db = HUSHED
	p.bus = "Effects"
	add_child(p)
	return p


func _fix(kind: String, at: Vector3, loop: String, db: float, reach: float) -> void:
	var f := Fixed.new()
	f.kind = kind
	f.db = db
	f.player = _player(Sfx.get_stream(loop, true) if loop != "" else null, reach)
	f.player.position = at
	f.left = _rng.randf_range(15.0, 40.0) if kind == "fridge" else _rng.randf_range(1.0, 4.0)
	if loop != "":
		# (Two clocks never tick together.)
		f.player.play(_rng.randf() * f.player.stream.get_length())
	_fixed.append(f)


func _process(delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var ears := cam.global_position
	# Watching the TV, the film of the night or its end: only that.
	var silent := run.reading or run.phase != Run.Phase.PLAYING or run.replay.playing
	_hush = move_toward(_hush, HUSHED if silent else 0.0, delta * 100.0)
	_look_in -= delta
	if _look_in <= 0.0:
		_look_in = LOOK_EVERY
		_choose_lamps(ears)
		for h in _hums:
			if h.lamp:
				h.wall = _wall(ears, h.lamp.global_position)
		for f in _fixed:
			if f.player.global_position.distance_to(ears) < f.player.max_distance:
				f.wall = _wall(ears, f.player.global_position)
	for h in _hums:
		if h.lamp:
			_lamp(h, delta)
	for f in _fixed:
		_thing(f, delta)
	_event_in -= delta
	if _event_in <= 0.0:
		_event_in = _rng.randf_range(14.0, 34.0)
		if not silent and not run.entity.quiet and run.entity.mode != Entity.Mode.CHASE:
			_event(ears)


## With a wall (or a floor) between it and you, duller and lower.
func _wall(ears: Vector3, at: Vector3) -> float:
	var hit := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(ears, at, Tuning.LAYER_WORLD))
	# (Not the thing itself, or what it hangs from.)
	return WALL_DB if hit and at.distance_to(hit.position) > 0.9 else 0.0


## The nearest lamps are the ones that sound; one stops when it is out of
## reach, or another gets clearly nearer.
func _choose_lamps(ears: Vector3) -> void:
	var near: Array[FlickerLight] = []
	for lamp in level.lamps:
		if (not lamp.dead or lamp.pendant) and lamp.global_position.distance_to(ears) < NEAR:
			near.append(lamp)
	near.sort_custom(func(a: FlickerLight, b: FlickerLight) -> bool:
		return a.global_position.distance_squared_to(ears) < b.global_position.distance_squared_to(ears))
	near.resize(mini(near.size(), HUMS))
	for h in _hums:
		if h.lamp and not near.has(h.lamp):
			h.lamp = null
			h.player.stop()
		near.erase(h.lamp)
	for h in _hums:
		if h.lamp == null and not near.is_empty():
			h.lamp = near.pop_front()
			h.db = HUSHED
			h.glow = h.lamp.glow
			h.player.stream = Sfx.get_stream("tube_hum" if h.lamp.fluorescent else "lamp_hum", true)
			h.player.play(_rng.randf() * 3.0)


func _lamp(h: Hum, delta: float) -> void:
	var lamp := h.lamp
	h.player.global_position = lamp.global_position
	# Its hum follows its light, and swells as the entity comes under it.
	var fear := lamp.disturbance
	var want := (TUBE_DB if lamp.fluorescent else LAMP_DB) + fear * 6.0 + h.wall
	if lamp.dead or lamp.glow < 0.05:
		want = HUSHED
	elif lamp.glow < 0.5:
		want -= 8.0
	h.db = move_toward(h.db, want, delta * (400.0 if want < h.db else 90.0))
	h.player.volume_db = h.db + _hush
	h.player.pitch_scale = (0.97 + 0.06 * absf(fmod(lamp.position.x * 0.37 + lamp.position.z * 0.61, 1.0))) * (1.0 - 0.07 * fear)
	# The contact snaps when the light drops.
	h.tick_in -= delta
	if not lamp.dead and h.glow > 0.7 and lamp.glow < 0.5 and h.tick_in <= 0.0:
		h.tick_in = _rng.randf_range(0.3, 0.8)
		if lamp.fluorescent:
			_once("tube_tink", 2, lamp.global_position, -19.0 + h.wall)
		else:
			_once("lamp_tick", 3, lamp.global_position, -15.0 + h.wall)
	h.glow = lamp.glow
	# Hanging: the hook creaks at the end of a swing.
	h.creak_in -= delta
	var swing := lamp.swing()
	if h.rising and swing < h.swing and swing > CREAK_FROM and h.creak_in <= 0.0:
		h.creak_in = 0.7
		_once("lamp_creak", 2, lamp.global_position, lerpf(-22.0, -10.0, clampf(swing / 0.3, 0.0, 1.0)) + h.wall)
	h.rising = swing > h.swing
	h.swing = swing


func _thing(f: Fixed, delta: float) -> void:
	f.left -= delta
	match f.kind:
		"fridge":
			var power := run.tapes_got < run.blackout_at()
			if f.on and (f.left <= 0.0 or not power):
				f.on = false
				f.left = _rng.randf_range(18.0, 40.0)
				f.player.stop()
				_once("fridge_stop", 1, f.player.global_position, f.db + 5.0 + f.wall)
			elif not f.on and f.left <= 0.0 and power:
				f.on = true
				f.left = _rng.randf_range(25.0, 55.0)
				f.player.play()
		"tap":
			if f.left <= 0.0:
				f.left = _rng.randf_range(1.6, 2.2) if _rng.randf() < 0.75 else _rng.randf_range(3.0, 7.0)
				_once("drip", 3, f.player.global_position, f.db + f.wall)
	f.player.volume_db = f.db + f.wall + _hush


## Something in the building, a room or so away from you.
func _event(ears: Vector3) -> void:
	var kinds := STATION if level.is_station() else HOUSE
	var ids: Array = kinds.keys()
	ids.erase(_last_event)
	var id: String = ids[_rng.randi() % ids.size()]
	var at := Vector3.INF
	if id == "window_rattle":
		var near := level.windows.filter(func(w: HouseWindow) -> bool: return w.global_position.distance_to(ears) < 10.0)
		if near.is_empty():
			id = "settle"
		else:
			at = (near[_rng.randi() % near.size()] as HouseWindow).global_position + Vector3.UP * 1.4
	if at == Vector3.INF:
		var a := _rng.randf() * TAU
		var far := _rng.randf_range(4.0, 8.0)
		# In the ceiling, or low in a wall (pipes, whatever scratches).
		var up := 0.3 if id in ["pipe_knock", "wall_scratch", "relay"] else Level.HEIGHT
		at = Vector3(clampf(ears.x + cos(a) * far, 0.0, level.layout.width * Level.CELL),
				floorf(maxf(ears.y, 0.0) / Level.FLOOR_H) * Level.FLOOR_H + up,
				clampf(ears.z + sin(a) * far, 0.0, level.layout.depth * Level.CELL))
	_last_event = id
	_once(id, kinds[id][0], at, kinds[id][1], 2.0, 16.0)


## One of the takes, once, at a point.
func _once(id: String, takes: int, at: Vector3, db: float, unit := 1.0, reach := 9.0) -> void:
	if _hush < -30.0:
		return
	var take := _rng.randi() % takes
	var p := _player(Sfx.get_stream(id + (str(take + 1) if take else "")), reach)
	p.unit_size = unit
	p.global_position = at
	p.volume_db = db + _hush
	p.pitch_scale = _rng.randf_range(0.94, 1.06)
	p.finished.connect(p.queue_free)
	p.play()
