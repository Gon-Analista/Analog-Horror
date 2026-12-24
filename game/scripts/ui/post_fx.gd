extends ColorRect
## Drives the full-screen post shader from the local player's camcorder and
## the entity's distance. Pure local presentation.

var _player: Player
var _entity: Entity
var _run: Run
var _mat: ShaderMaterial


func setup(player: Player, entity: Entity, run: Run) -> void:
	_player = player
	_entity = entity
	_run = run
	_mat = material as ShaderMaterial
	# The tape's lines stay 270 to the picture, whatever its resolution.
	_mat.set_shader_parameter("line_px", float(Settings.render_scale()))


func _process(_delta: float) -> void:
	if _player == null:
		return
	if _run.pilot and not (_run.replay and _run.replay.playing):
		# Played by someone: its own sight (EntityPilot, PilotHud), no tape.
		_mat.set_shader_parameter("vhs", 0.0)
		_mat.set_shader_parameter("static_amount", 0.0)
		_mat.set_shader_parameter("hit", 0.0)
		_mat.set_shader_parameter("dead", 0.0)
		_mat.set_shader_parameter("signal_loss", 0.0)
		return
	if _run.replay and _run.replay.playing:
		# Played back: a tape, nothing more (the picture of the night as it was).
		_mat.set_shader_parameter("vhs", 1.0)
		_mat.set_shader_parameter("static_amount", 0.04)
		_mat.set_shader_parameter("hit", 0.0)
		_mat.set_shader_parameter("dead", 0.0)
		_mat.set_shader_parameter("signal_loss", 0.0)
		return
	# Whose eyes: the local player, or whom they watch after being taken
	# (that view is always a camera feed).
	var p := _run.viewed_player()
	var spectating := p != _player
	var cam := p.camcorder
	var hit := _player.camcorder.reveal or _run.phase == Run.Phase.CAUGHT
	# Once it has every tape the camcorder's picture never recovers (the tape
	# stays chewed); the naked eye is untouched.
	var ruined := 0.0 if _entity.state == Entity.State.DORMANT or not _entity.enraged else smoothstep(0.5, 1.0, cam.raise)
	if spectating:
		ruined = 1.0 if _entity.enraged else 0.0
	var vhs := 1.0 if hit or spectating else maxf(maxf(smoothstep(0.6, 1.0, cam.raise), _run.rage_flash), ruined * 0.6)
	var near := 0.0
	if _entity.state != Entity.State.DORMANT:
		var d := p.global_position.distance_to(_entity.global_position)
		var head := _entity.head_pos()
		if head != Vector3.INF:
			d = minf(d, p.global_position.distance_to(head))  # its head out on its neck
		near = pow(clampf(1.0 - d / Tuning.STATIC_RANGE, 0.0, 1.0), 2.0) * 0.38  # interference near it (a little less than before)
	# Fewer flashes (Settings): the bursts of static and the hits toned down.
	var calm := Settings.flash_scale()
	# The moment before it strikes, the tape clears: you see its face.
	calm *= lerpf(1.0, Tuning.FACE_STATIC, _entity.face_clear) if not hit else 1.0
	_mat.set_shader_parameter("vhs", vhs)
	# Taken: the interference comes in jolts and lets its face be seen; at
	# full the whole time it hid the very thing you were meant to see.
	var jolt := EntityAnim.grab_static(_run.scare_t, Tuning.SCREAMER_TIME)
	if hit:
		near = 0.0
		ruined = 0.0
	# Its head on the end of its neck has just found you: the picture breaks
	# up (to the naked eye too: you feel it looking).
	var glare := _entity.neck_glare if not spectating else 0.0
	_mat.set_shader_parameter("static_amount", maxf(maxf(near if cam.filming or spectating else 0.0, ruined * 0.12), glare * 0.45) * calm)
	_mat.set_shader_parameter("hit", (jolt if hit else maxf(maxf(_run.rage_flash * 0.8, ruined * 0.22), glare * 0.5)) * calm)
	_mat.set_shader_parameter("dead", 1.0 if not spectating and cam.battery <= 0.0 and not hit else 0.0)
	_mat.set_shader_parameter("signal_loss", (jolt * 0.5 if hit else _signal_loss(p)) * calm)


## The Presentadora is footage: near her the whole picture loses its
## signal, to the naked eye too; more when she runs at you, and in a spike
## when the picture of her jumps or freezes.
func _signal_loss(p: Player) -> float:
	var boy := _entity as Castigado
	if boy and not p.away:
		# (He is no footage; the camcorder's picture jumps when he obeys it.)
		return clampf(boy.glitch * clampf(1.0 - p.global_position.distance_to(boy.global_position) / 14.0, 0.0, 1.0), 0.0, 0.7)
	var pr := _entity as Presenter
	if pr == null or pr.state == Entity.State.DORMANT or not pr.visible:
		return 0.0
	var d := p.global_position.distance_to(pr.global_position)
	var near := clampf(1.0 - d / 10.0, 0.0, 1.0)
	var running := pr.mode == Entity.Mode.CHASE
	var amount := near * near * (0.75 if running else 0.4) + (0.1 if running and d < 18.0 else 0.0)
	return clampf(maxf(amount, pr.glitch * clampf(1.0 - d / 16.0, 0.0, 1.0)), 0.0, 0.9)
