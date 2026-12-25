class_name SchoolNight
extends Control
## The third night's own pieces on the local screen, and not a word among
## them: in the Cara B, the ink over your eyes, the breath you have left and
## the dark between one try and the next. What El Castigado does and what
## each trap wants is learned from what is there (Castigado, CaraB, the
## blackboards of Level).
## Nothing here goes on the network: it hangs from Run.dragged and from the
## local CaraB.

const COLD := Color(0.62, 0.74, 1.0)

var run: Run
var place: CaraB
var _black: ColorRect
var _air: ColorRect
var _hum: AudioStreamPlayer
var _air_bar: ColorRect


func setup(p_run: Run) -> void:
	run = p_run
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_black = ColorRect.new()
	_black.color = Color(0.0, 0.0, 0.004, 0.0)
	_black.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_black.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_black)
	_air = ColorRect.new()
	_air.color = Color(1, 1, 1, 0.14)
	_air.position = Vector2(200, 206)
	_air.size = Vector2(80, 3)
	_air.visible = false
	add_child(_air)
	_air_bar = ColorRect.new()
	_air_bar.color = COLD
	_air_bar.size = _air.size
	_air.add_child(_air_bar)
	_hum = AudioStreamPlayer.new()
	_hum.bus = "Effects"
	_hum.stream = Sfx.get_stream("b_ambience", true)
	_hum.volume_db = -6.0
	add_child(_hum)
	run.dragged.connect(_on_dragged)
	run.given_back.connect(func(p: Player) -> void:
		if p == run.local_player:
			place = null)


func _on_dragged(p: Player, where: CaraB) -> void:
	if p != run.local_player:
		return
	place = where
	_hum.play()


func _process(delta: float) -> void:
	if run == null:
		return
	var inside := place != null and is_instance_valid(place) and run.phase == Run.Phase.PLAYING
	var dark := 0.0
	if inside:
		dark = place.black
		if place.is_under():
			dark = maxf(dark, 0.80 + 0.17 * (1.0 - place.air / CaraB.AIR))
		if place.finished and place.air <= 0.0:
			dark = 1.0
	elif _black.color.a > 0.0:
		dark = maxf(0.0, _black.color.a - delta)  # (back: the school comes up out of the dark)
	_black.color.a = dark
	_air.visible = inside and place.air < CaraB.AIR - 0.05
	if _air.visible:
		_air_bar.size.x = _air.size.x * place.air / CaraB.AIR
	if not inside and _hum.playing:
		_hum.volume_db -= delta * 30.0
		if _hum.volume_db < -50.0:
			_hum.stop()
			_hum.volume_db = -6.0
