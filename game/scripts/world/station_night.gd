class_name StationNight
extends Control
## The second night's own pieces: the building's public address, the
## Presentadora's show on it, as subtitles, and the round on screen.
##   * Megafonía: the three-note chime, a voice from the ceiling speakers
##     you cannot quite make out, and what it says as a subtitle. The
##     building's own announcer gives the rules at first (the same lines on
##     every machine at the same shared events: nothing of its own on the
##     network). Once she is awake the speakers are hers: a broken chime and
##     her voice, her orders by name (those come from the host, through
##     Presenter.spoke).
##   * Her own microphone: what she says where she stands, read if you are
##     close enough to hear it.
##   * The round: under the subtitle, its name and the seconds left (from
##     what the host replicates), and «VA A POR TI» if you are marked.

const PA_DB := -4.0
const LINE_TIME := 5.5
## You make out what she says into her own microphone this close.
const NEAR := 16.0
const HERS := Color(1.0, 0.62, 0.72)
const BUILDING := Color(0.86, 0.9, 0.78)
const AMBER := Color(1.0, 0.82, 0.3)
const RED := Color(1.0, 0.3, 0.25)

var run: Run
var presenter: Presenter
var _sub: Label
var _banner: Label
var _sub_left := 0.0
var _said := {}
var _queue: Array[Array] = []  # [key, who, says]
var _busy := 0.0
var _woke := false
var _speaker: AudioStreamPlayer


func setup(p_run: Run, p_presenter: Presenter) -> void:
	run = p_run
	presenter = p_presenter
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_sub = _label(26, 48, 11, BUILDING)
	_sub.modulate.a = 0.0
	_banner = _label(50, 66, 12, AMBER)
	_speaker = AudioStreamPlayer.new()
	_speaker.bus = "Effects"
	_speaker.volume_db = PA_DB
	add_child(_speaker)
	run.tapes_changed.connect(_on_tapes)
	presenter.spoke.connect(_on_spoke)


func _label(top: float, bottom: float, size_px: int, color: Color) -> Label:
	var l := Label.new()
	l.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)  # (the bottom is the viewfinder's)
	l.offset_top = top
	l.offset_bottom = bottom
	l.offset_left = 30
	l.offset_right = -30
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_WORD
	l.add_theme_font_size_override("font_size", size_px)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	l.add_theme_constant_override("outline_size", 4)
	add_child(l)
	return l


func _process(delta: float) -> void:
	if run == null:
		return
	_busy -= delta
	if _busy <= 0.0 and not _queue.is_empty():
		var next: Array = _queue.pop_front()
		_announce(next[0], next[1], next[2])
	_sub_left -= delta
	_sub.modulate.a = move_toward(_sub.modulate.a, 1.0 if _sub_left > 0.0 else 0.0, delta * 3.0)
	_banner.text = banner_text()
	var me := run.local_player
	_banner.add_theme_color_override("font_color", RED if me and presenter.marked_ids.has(me.peer_id) else AMBER)
	if run.phase != Run.Phase.PLAYING:
		return
	if run.time > 3.0:
		_say("start")
	if not _woke and presenter.state != Entity.State.DORMANT:
		_woke = true
		_say("wake")


## The round on screen: its name and the seconds left; marked, the warning.
func banner_text() -> String:
	var me := run.local_player if run else null
	var line := ""
	var secs := int(ceilf(presenter.game_left))
	match presenter.game:
		Presenter.Game.SIMON:
			line = tr("● CANAL 9 DICE") + ("  ·  %d" % secs if presenter.game_phase == 1 and secs > 0 else "")
		Presenter.Game.FIND:
			line = (tr("● ESCONDITE: CONTAD") if presenter.game_phase == 0 else tr("● ESCONDITE: ¡BUSCADLA!")) + "  ·  %d" % secs
		Presenter.Game.QUIET:
			line = tr("● SILENCIO EN EL PLATÓ") + "  ·  %d" % secs
		Presenter.Game.TAG:
			line = (tr("● PILLA-PILLA: ¡CORRED!") if presenter.game_phase == 0 else tr("● PILLA-PILLA: AGUANTA")) + "  ·  %d" % secs
		Presenter.Game.AD:
			line = tr("● PAUSA PUBLICITARIA") + "  ·  %d" % secs
	if me and presenter.marked_ids.has(me.peer_id):
		line = (line + "\n" if line != "" else "") + tr("HAS PERDIDO: VA A POR TI")
	return line


func _on_tapes(got: int, needed: int) -> void:
	if got <= 0:
		return
	if got >= needed:
		_say("pr_end")
	elif got == run.blackout_at():
		_say("pr_dark")


## Each of the building's lines once a night.
func _say(key: String) -> void:
	if _said.has(key):
		return
	_said[key] = true
	_queue.append([key, "", false])


## The host says she said something: on the speakers (everyone), or into
## her own microphone (read if you are near enough to hear it).
func _on_spoke(key: String, who: String, says: bool, pa: bool) -> void:
	if pa:
		_queue.append([key, who, says])
		return
	var me := run.viewed_player()
	if me and me.global_position.distance_to(presenter.global_position) < NEAR:
		_show(key, who, says)


func _announce(key: String, who: String, says: bool) -> void:
	var hers := key.begins_with("pr_")
	var order := key.trim_prefix("pr_") in Presenter.ORDERS
	_speaker.stream = Sfx.get_stream("ann_chime" if hers else "pa_chime")
	_speaker.play()
	_busy = 1.2 if order else LINE_TIME
	await get_tree().create_timer(1.4 if not order else 0.9).timeout
	if not is_inside_tree():
		return
	_show(key, who, says)
	var clips: Array[String] = [key if hers else "pa_voice"]  # (the count of an order is on screen)
	if order and says:
		clips.push_front("pr_simon")
	for clip in clips:
		_speaker.stream = Sfx.get_stream(clip)
		_speaker.play()
		await _speaker.finished
		if not is_inside_tree():
			return


func _show(key: String, who: String, says := false) -> void:
	_sub.text = text_for(key, who, says)
	_sub.add_theme_color_override("font_color", HERS if key.begins_with("pr_") else BUILDING)
	_sub_left = LINE_TIME


func text_for(key: String, who := "", says := false) -> String:
	var order := key.trim_prefix("pr_")
	if order in Presenter.ORDERS:
		return tr("PRESENTADORA: «%s»") % order_text(order, who, says)
	match key:
		"start":
			return tr("MEGAFONÍA: «Personal de Canal 9: recojan los másteres del programa y salgan por el muelle de carga.»")
		"wake":
			return tr("MEGAFONÍA: «Atención: el concurso ha empezado. Obedezcan a la presentadora... solo si dice «Canal 9 dice».»")
		"pr_hello":
			return tr("PRESENTADORA: «¡Buenas noches, niños! Bienvenidos al concurso de Canal 9.»")
		"pr_good":
			return tr("PRESENTADORA: «¡Muy bien, %s! Diez puntos.»") % who
		"pr_fail":
			return tr("PRESENTADORA: «%s ha perdido. Vamos a por ti.»") % who
		"pr_find":
			return tr("PRESENTADORA: «¡Escondite! Contad hasta diez... y buscadme.»")
		"pr_giggle":
			return tr("PRESENTADORA: «Ji, ji, ji, ji...»")
		"pr_found":
			return tr("PRESENTADORA: «Me has encontrado, %s.»") % who
		"pr_quiet":
			return tr("PRESENTADORA: «Silencio en el plató.»")
		"pr_tag":
			return tr("PRESENTADORA: «¡Pilla-pilla! Corred, niños. Corred.»")
		"pr_ready":
			return tr("PRESENTADORA: «Lista o no... allá voy.»")
		"pr_gotcha":
			return tr("PRESENTADORA: «Te pillé, %s.»") % who
		"pr_seen":
			return tr("PRESENTADORA: «Te veo.»")
		"pr_seen2":
			return tr("PRESENTADORA: «Concursante. No corras.»")
		"pr_hiding":
			return tr("PRESENTADORA: «No se vale esconderse, %s.»") % who
		"pr_where":
			return tr("PRESENTADORA: «¿Dónde te has metido?»")
		"pr_ad":
			return tr("PRESENTADORA: «Pausa publicitaria. Volvemos enseguida.»")
		"pr_dark":
			return tr("PRESENTADORA: «¡Se ha ido la luz! ¡Qué emoción!»")
		"pr_end":
			return tr("PRESENTADORA: «Fin del programa. No se vayan.»")
	return ""


## An order as she says it: with «Canal 9 dice» or without (the trap).
func order_text(order: String, who: String, says: bool) -> String:
	if says:
		match order:
			"freeze":
				return tr("¡Canal 9 dice: todos quietos!")
			"crouch":
				return tr("¡Canal 9 dice: agáchate, %s!") % who
			"stand":
				return tr("¡Canal 9 dice: de pie, %s!") % who
			"light_on":
				return tr("¡Canal 9 dice: enciende la linterna, %s!") % who
			"light_off":
				return tr("¡Canal 9 dice: apaga la linterna, %s!") % who
			"look":
				return tr("¡Canal 9 dice: mírame, %s!") % who
			"raise":
				return tr("¡Canal 9 dice: levanta la cámara, %s!") % who
			"hide_out":
				return tr("¡Canal 9 dice: sal de tu escondite, %s!") % who
	match order:
		"freeze":
			return tr("¡Todos quietos!")
		"crouch":
			return tr("¡Agáchate, %s!") % who
		"stand":
			return tr("¡De pie, %s!") % who
		"light_on":
			return tr("¡Enciende la linterna, %s!") % who
		"light_off":
			return tr("¡Apaga la linterna, %s!") % who
		"look":
			return tr("¡Mírame, %s!") % who
		"raise":
			return tr("¡Levanta la cámara, %s!") % who
		"hide_out":
			return tr("¡Sal de tu escondite, %s!") % who
	return ""
