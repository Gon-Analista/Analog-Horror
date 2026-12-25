class_name EntityNoises
extends Node
## What the Visita's body does when it is not talking: joints cracking,
## nails along the wall, air through its throat, teeth, a murmur that is not
## words, sniffing at a hiding place, panting as it runs, and the flash
## burning it (tools/gen_visita_body.py). Quieter and shorter-ranged than its
## voice, always from where it really is.
##
## The host picks the moment and the take; every machine plays that one.
## Whenever it hides that it is there (following, waiting, at your back, its
## neck out, the charge after it) it makes none of these: the silence is the
## rule those rely on.

const DB := 0.0
const UNIT := 2.0
const RANGE := 14.0
## Moments it lets nobody hear it.
const SILENT := [Entity.Mode.FOLLOW, Entity.Mode.LURK, Entity.Mode.AMBUSH, Entity.Mode.STALK, Entity.Mode.NECK,
		Entity.Mode.RETREAT, Entity.Mode.CORNER, Entity.Mode.PEEK, Entity.Mode.FLEE]
## How many takes of each there are (<name>.wav, <name>2.wav...).
const TAKES := {"visita_bones": 3, "visita_nails": 2, "visita_throat": 2, "visita_teeth": 2, "visita_murmur": 2,
		"visita_sniff": 2, "visita_pant": 2}
## Roaming: how often each comes up.
const ROAMING := {"visita_bones": 0.3, "visita_throat": 0.2, "visita_nails": 0.2, "visita_murmur": 0.16, "visita_teeth": 0.14}

var entity: Entity
var _player := AudioStreamPlayer3D.new()
var _next_in := 4.0
var _last := ""
var _pose := Entity.Pose.STAND
var _rng := RandomNumberGenerator.new()


func _init(p_entity: Entity) -> void:
	entity = p_entity
	name = "Noises"  # same path on every machine (RPC)


func _ready() -> void:
	_player.bus = "Effects"
	_player.unit_size = UNIT
	_player.max_distance = RANGE
	_player.position = Vector3.UP * 1.5
	entity.add_child.call_deferred(_player)


func _process(delta: float) -> void:
	if not is_multiplayer_authority():
		return
	if entity.level == null:
		return
	var was := _pose
	_pose = entity.pose
	if not audible():
		_next_in = maxf(_next_in, 2.0)
		return
	if _pose != was and entity.mode in [Entity.Mode.SEARCH, Entity.Mode.WANDER]:
		if _pose == Entity.Pose.CROUCH:
			_make("visita_sniff")  # bent over a hiding place
			return
		if _pose == Entity.Pose.TILT and _rng.randf() < 0.6:
			_make("visita_bones")  # its head goes over, listening
			return
	_next_in -= delta
	if _next_in > 0.0:
		return
	if entity.voice.playing or _player.playing:
		_next_in = 0.8  # one thing at a time
	elif entity.state == Entity.State.FROZEN:
		_make("visita_teeth", 3.5, 7.0)  # held by the camera, straining
	elif entity.mode == Entity.Mode.CHASE:
		_make("visita_pant", 0.6, 1.8)
	else:
		_make(_roaming())


## Host: may it be heard at all right now?
func audible() -> bool:
	return entity.state in [Entity.State.STALKING, Entity.State.FROZEN] and not (entity.mode in SILENT) \
			and not entity.quiet and not entity.gone and not entity.vanishing and not entity.grinning


func _roaming() -> String:
	var wall := _by_a_wall()
	var total := 0.0
	var can: Array[String] = []
	for id: String in ROAMING:
		if id == _last or (id == "visita_nails" and not wall):
			continue
		can.append(id)
		total += ROAMING[id]
	var r := _rng.randf() * total
	for id in can:
		r -= ROAMING[id]
		if r <= 0.0:
			return id
	return can[-1]


## Something within its reach to drag its nails along.
func _by_a_wall() -> bool:
	var c := entity.level.cell_of(entity.global_position)
	for d: Vector2i in HouseLayout.DIRS:
		if entity.level.layout.char_at(c + Vector3i(d.x, 0, d.y)) in ["#", "W"]:
			return true
	return false


## Host: one of these now, and the next in `lo`-`hi` seconds after it.
func _make(id: String, lo := 5.0, hi := 10.0) -> void:
	_last = id
	var take := _rng.randi() % int(TAKES[id])
	var line := id + (str(take + 1) if take else "")
	_next_in = Sfx.get_stream(line).get_length() + _rng.randf_range(lo, hi)
	_play.rpc(line)


@rpc("authority", "call_local", "reliable")
func _play(line: String) -> void:
	entity._note(entity.sounds, line)
	_player.stream = Sfx.get_stream(line)
	_player.volume_db = DB - (22.0 if entity.piloted_here else 0.0)  # (its own, right in its ears)
	_player.pitch_scale = _rng.randf_range(0.93, 1.04)
	_player.play()
	Sfx.heard(line, _player.global_position, _player.volume_db)


## Every machine: the flash got it.
func burn(at: Vector3) -> void:
	_player.stop()
	Sfx.play_3d(entity.get_parent(), at + Vector3.UP * 1.2, "visita_burn", -2.0 - (20.0 if entity.piloted_here else 0.0))
