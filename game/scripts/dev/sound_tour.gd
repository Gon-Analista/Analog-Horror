extends Node
## Dev: records what the building and the Visita sound like, to a WAV per
## place, and prints how loud each is, then quits:
##   godot --headless --path game res://scenes/dev/sound_tour.tscn -- --seed 1 --out <dir> [--station] [--old]
## --old leaves out the small sounds (HouseSounds, EntityNoises): what there
## was before them.

const MAIN := preload("res://scenes/main.tscn")
const SECONDS := 14.0

var _rec := AudioEffectRecord.new()
var _out := ""
var _level: Level
var _player: Player
var _house: HouseSounds
var _entity: Entity


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var i := args.find("--out")
	_out = args[i + 1] if i >= 0 and i + 1 < args.size() else "user://sound_tour"
	DirAccess.make_dir_recursive_absolute(_out)
	AudioServer.add_bus_effect(0, _rec)
	var main := MAIN.instantiate()
	add_child(main)
	_level = main.level
	_player = main.player
	_entity = main.entity
	_house = main.world.get_node("HouseSounds")
	_entity.set_physics_process(false)
	var station := args.has("--station")
	if args.has("--old"):
		_house.queue_free()
		if _entity._noises:
			_entity._noises.queue_free()
			_entity._noises = null
		_house = null
	await get_tree().create_timer(1.0).timeout
	for type: String in (["hall", "breakroom"] if station else ["living", "hall", "kitchen"]):
		await _record(type, type, 0)
	if not station:
		_entity.state = Entity.State.STALKING
		_entity.quiet = false
		await _record("visita_merodea", "hall", 1)
		await _record("visita_busca", "hall", 2)
		await _record("visita_persigue", "living", 3)
	get_tree().quit()


## `what`: 0 the place alone, 1 the Visita roams near, 2 it smells at a
## hiding place, 3 it runs.
func _record(label: String, type: String, what: int) -> void:
	var lamp: FlickerLight = null
	for l in _level.lamps:
		if not l.dead and _level.layout.room_type_at(_level.cell_of(l.global_position)) == type:
			lamp = l
			break
	if lamp == null:
		print("SOUND %s: no lit lamp" % label)
		return
	_player.global_position = _level.center(_level.nearest_walkable(_level.cell_of(lamp.global_position)))
	if _house:
		_house._event_in = 4.0
	await get_tree().create_timer(1.0).timeout
	_rec.set_recording_active(true)
	var t := 0.0
	var last := -1
	while t < SECONDS:
		await get_tree().process_frame
		t += get_process_delta_time()
		if what:
			_entity.mode = [Entity.Mode.WANDER, Entity.Mode.WANDER, Entity.Mode.SEARCH, Entity.Mode.CHASE][what]
			_entity.global_position = _player.global_position + Vector3(4.5 - 2.5 * t / SECONDS, 0, 1.0)
			_entity.net_pos = _entity.global_position
			var beat := int(t / 5.0)
			if what == 2:
				_entity.pose = Entity.Pose.CROUCH if fmod(t, 5.0) < 1.4 else Entity.Pose.STAND
			elif _entity._noises and beat != last:
				_entity._noises._next_in = minf(_entity._noises._next_in, 0.3)
			last = beat
	_rec.set_recording_active(false)
	var wav := _rec.get_recording()
	wav.save_to_wav(_out.path_join(label + ".wav"))
	print("SOUND %s %.1f s  %s" % [label, wav.get_length(), ", ".join(_entity.sounds.slice(0, 6)) if what else ""])
