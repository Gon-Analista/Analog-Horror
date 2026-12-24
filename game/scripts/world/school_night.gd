class_name SchoolNight
extends Control
## The third night's own pieces on the local screen: what the old caretaker
## chalked up about El Castigado (a line at the top, when it first matters:
## he is behind you, you have looked at him, a friend has taken him off
## you), how near he is at your back, and the Cara B: which trap, how to do
## it, the ink over your eyes, the dark between one try and the next.
## Nothing here goes on the network: it hangs from what the host already
## says (Castigado.said, Run.dragged) and from the local CaraB.

const LINE_TIME := 6.0
const CHALK := Color(0.9, 0.9, 0.82)
const RED := Color(1.0, 0.3, 0.25)
const COLD := Color(0.62, 0.74, 1.0)

var run: Run
var boy: Castigado
var place: CaraB
var _black: ColorRect
var _sub: Label
var _banner: Label
var _air: ColorRect
var _sub_left := 0.0
var _hum: AudioStreamPlayer
var _air_bar: ColorRect


func setup(p_run: Run, p_boy: Castigado) -> void:
	run = p_run
	boy = p_boy
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_black = ColorRect.new()
	_black.color = Color(0.0, 0.0, 0.004, 0.0)
	_black.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_black.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_black)
	_sub = _label(26, 58, 11)
	_sub.modulate.a = 0.0
	_banner = _label(8, 24, 12)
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
	boy.said.connect(_on_said)
	run.dragged.connect(_on_dragged)
	run.given_back.connect(func(p: Player) -> void:
		if p == run.local_player:
			place = null)


func _label(top: float, bottom: float, size_px: int) -> Label:
	var l := Label.new()
	l.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	l.offset_top = top
	l.offset_bottom = bottom
	l.offset_left = 30
	l.offset_right = -30
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_WORD
	l.add_theme_font_size_override("font_size", size_px)
	l.add_theme_color_override("font_color", CHALK)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	l.add_theme_constant_override("outline_size", 4)
	add_child(l)
	return l


func show_line(text: String, color := CHALK) -> void:
	if text == "":
		return
	_sub.text = text
	_sub.add_theme_color_override("font_color", color)
	_sub_left = LINE_TIME


func _on_said(key: String, who: int) -> void:
	var me := run.local_player
	if me == null or not me.alive or me.away:
		return
	var mine := who == me.peer_id
	show_line(text_for(key, mine, Net.name_of(who) if not mine else ""), RED if mine and key in ["look", "relay", "far"] else CHALK)


## What he makes you need to know, for whom he is after and for the rest.
func text_for(key: String, mine: bool, who := "") -> String:
	match key:
		"behind":
			return tr("Hay alguien detrás de ti. No le mires: levanta la cámara y grábale.") if mine else ""
		"look":
			return tr("LE HAS MIRADO. ¡CORRE! Cierra puertas a tu paso") if mine else tr("%s le ha mirado. Si le miras tú, irá a por ti") % who
		"relay":
			return tr("AHORA VA A POR TI. ¡CORRE!") if mine else tr("%s se lo ha llevado consigo") % who
		"far":
			return tr("Demasiado lejos: el flash, cuando lo tengas encima") if mine else ""
		"turned":
			return tr("Se ha dado la vuelta") if mine else ""
	return ""


func _on_dragged(p: Player, where: CaraB) -> void:
	if p != run.local_player:
		return
	place = where
	place.told.connect(_on_told)
	_hum.play()


func _on_told(key: String) -> void:
	show_line(b_text(key), RED if key in ["fell", "seen", "door"] else COLD)


func b_text(key: String) -> String:
	match key:
		"tiles":
			return tr("La Cara B. Sal antes de que te cubra la tinta: solo aguantan las baldosas que se ven por la cámara")
		"lamps":
			return tr("Que no te dé la luz: agáchate detrás de los cajones")
		"doors":
			return tr("Escucha las tres puertas: vuelve por la que suene a cinta rebobinándose")
		"fell":
			return tr("Esa no aguantaba")
		"seen":
			return tr("Te han visto")
		"door":
			return tr("Esa no era. Han cambiado de sitio")
	return ""


func banner_text() -> String:
	if place == null or not is_instance_valid(place) or run.phase != Run.Phase.PLAYING:
		return ""
	return tr("● LA CARA B  ·  %d DE 3") % clampi(place.trap, 1, 3)


func _process(delta: float) -> void:
	if run == null:
		return
	_sub_left -= delta
	_sub.modulate.a = move_toward(_sub.modulate.a, 1.0 if _sub_left > 0.0 and run.phase == Run.Phase.PLAYING else 0.0, delta * 3.0)
	_banner.text = banner_text()
	_banner.add_theme_color_override("font_color", COLD)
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
