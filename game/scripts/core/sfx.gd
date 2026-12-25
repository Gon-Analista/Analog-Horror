class_name Sfx
extends RefCounted
## Sound loading and one-shot playback. Streams are cached; looping copies
## are made here so the WAV files need no special import settings.

static var _cache := {}
## Told of every sound in the world (Replay records them; the entity, played
## by someone, hears them): (id, at, volume_db, max_db).
static var listeners: Array[Callable] = []


static func get_stream(id: String, loop := false) -> AudioStreamWAV:
	var key := id + ("@loop" if loop else "")
	if _cache.has(key):
		return _cache[key]
	var path := "res://assets/audio/%s.wav" % id
	var s := load(path) as AudioStreamWAV
	if s == null:
		push_error("Sfx: missing %s (run tools/gen_recorded.py and import)" % path)
		return null
	if loop:
		s = s.duplicate() as AudioStreamWAV
		s.loop_mode = AudioStreamWAV.LOOP_FORWARD
		s.loop_begin = 0
		s.loop_end = int(s.get_length() * s.mix_rate)
	_cache[key] = s
	return s


## The recording of a line in the language of the game: `id` is the one it is
## written in, `id`_en the English one. (Each machine hears its own.)
static func spoken(id: String) -> String:
	var english := id + "_en"
	if TranslationServer.get_locale().begins_with(Settings.SOURCE_LANGUAGE) or not ResourceLoader.exists("res://assets/audio/%s.wav" % english):
		return id
	return english


## Positional one-shot at a point in the world (parented to `parent`, so
## it outlives whatever made the sound).
static func play_3d(parent: Node, at: Vector3, id: String, volume_db := 0.0, max_db := 3.0) -> void:
	var s := get_stream(id)
	if s == null or not parent.is_inside_tree():
		return
	heard(id, at, volume_db, max_db)
	var p := AudioStreamPlayer3D.new()
	p.stream = s
	p.volume_db = volume_db
	p.max_db = max_db
	p.unit_size = 3.0
	p.bus = "Effects"
	parent.add_child(p)
	p.global_position = at
	p.finished.connect(p.queue_free)
	p.play()


## A sound made in the world some other way (the entity's voice...).
static func heard(id: String, at: Vector3, volume_db: float, max_db := 3.0) -> void:
	for l in listeners:
		if l.is_valid():
			l.call(id, at, volume_db, max_db)


## Non-positional one-shot (UI, the player's own sounds).
static func play(parent: Node, id: String, volume_db := 0.0, pitch := 1.0) -> void:
	var s := get_stream(id)
	if s == null or not parent.is_inside_tree():
		return
	var p := AudioStreamPlayer.new()
	p.stream = s
	p.volume_db = volume_db
	p.pitch_scale = pitch
	p.bus = "Effects"
	parent.add_child(p)
	p.finished.connect(p.queue_free)
	p.play()
