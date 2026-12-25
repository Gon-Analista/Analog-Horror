class_name Camcorder
extends Node
## The VHS camcorder, the only thing that shows the entity. The local
## player holds "film" to look through the viewfinder (filming drains the
## battery); for the others it follows what the owner replicates. What the
## host needs from each player is `filming` and the camera transform.

signal filming_changed(on: bool)
## Left click while filming: the flash went off (Run tells the host).
signal flash_fired

var battery := 100.0
## 0 lowered .. 1 at the eye.
var raise := 0.0
## Time on tape (the counter of the viewfinder).
var tape_time := 0.0
## Dev tours: keep it at the eye without input.
var force_held := false
## The capture: show the entity whatever the camcorder is doing.
var reveal := false
## The entity is leaning into our hiding place: it shows, to the naked eye too.
var peeked := false
var _was_filming := false
## After lowering it, a moment before it can go up again (no spamming).
var _cooldown := 0.0
var _was_held := false
## A punch-in of the lens (degrees), easing back (the screamer).
var fov_kick := 0.0
## The lens: 0 wide .. 1 all the way in (Tuning.ZOOM_MAX times closer).
var zoom := 0.0
## Where the motor is taking it.
var _zoom_goal := 0.0
var _wheel_rest := 0.0
## Seconds until the flash has recharged.
var flash_cooldown := 0.0

@onready var _player: Player = get_parent()

var filming: bool:
	get:
		if not _player.is_local:
			return _player.net_filming and _player.alive
		return raise >= 0.95 and battery > 0.0 and _player.alive and _player.has_camera and _player.holds("camcorder")


func _process(delta: float) -> void:
	if _player.is_local:
		var held := force_held or (_player.input_enabled and _player.alive and not _player.ui_open and not _player.seated and _player.has_camera
				and _player.holds("camcorder") and Input.is_action_pressed("film"))
		_cooldown = maxf(0.0, _cooldown - delta)
		if _was_held and not held:
			_cooldown = Tuning.CAMCORDER_COOLDOWN
		if not _was_held and held and _cooldown > 0.0 and not force_held:
			held = false  # still lowering: wait for it
		else:
			_was_held = held
		if not held:
			_zoom_goal = 0.0  # it always comes up wide
		_wheel_rest = Tuning.ZOOM_WHEEL_REST if Input.is_action_pressed("zoom") else maxf(0.0, _wheel_rest - delta)
		zoom = move_toward(zoom, _zoom_goal, delta / Tuning.ZOOM_TIME)
		raise = move_toward(raise, 1.0 if held else 0.0, delta / Tuning.CAMCORDER_RAISE_TIME)
		if filming and not _player.away:  # (the Cara B asks for it all the time: it is free there)
			var drain := Tuning.BATTERY_DRAIN * (Tuning.SOLO_BATTERY_MULT if Net.is_solo() else 1.0)
			battery = maxf(0.0, battery - drain * delta)
		if filming:
			tape_time += delta
		if filming != _was_filming:
			_was_filming = filming
			filming_changed.emit(filming)
			if filming:
				Sfx.play(self, "rec_beep", -10.0)
				_player.used.emit()
		flash_cooldown = maxf(0.0, flash_cooldown - delta)
		if filming and Input.is_action_just_pressed("flash") and _player.input_enabled and not force_held:
			var cost := Tuning.FLASH_COST if Net.is_solo() else Tuning.FLASH_COST_COOP
			if flash_cooldown <= 0.0 and battery >= cost:
				battery -= cost
				flash_cooldown = Tuning.FLASH_COOLDOWN if Net.is_solo() else Tuning.FLASH_COOLDOWN_COOP
				flash_fired.emit()
				Sfx.play(self, "flash_charge", -16.0)
			else:
				Sfx.play(self, "click", -8.0, 0.6)  # not ready
	else:
		raise = move_toward(raise, _player.net_raise, delta / Tuning.CAMCORDER_RAISE_TIME)
		zoom = _player.net_zoom
	# FOV matters for the remote cameras too: the host checks their frame.
	var cam := _player.camera
	fov_kick = move_toward(fov_kick, 0.0, delta * 14.0)
	cam.fov = lens_fov(Settings.fov, raise, zoom) - fov_kick
	if _player.seated:
		cam.fov = _player.seat_fov  # sat: eyes on the screen
	if filming or reveal or peeked:
		cam.cull_mask |= Entity.LAYER_MASK
	else:
		cam.cull_mask &= ~Entity.LAYER_MASK


## The angle of view with the camcorder at `raised` and the lens at `zoomed`
## (from `eye`, the naked eye's). Each step of the zoom brings things
## closer by the same amount.
static func lens_fov(eye: float, raised: float, zoomed: float) -> float:
	var film := rad_to_deg(2.0 * atan(tan(deg_to_rad(Tuning.FILM_FOV * 0.5)) / lerpf(1.0, Tuning.ZOOM_MAX, zoomed)))
	return lerpf(eye, film, smoothstep(0.0, 1.0, raised))


## The wheel and its button, while the camcorder is up.
func zoom_input(event: InputEvent) -> void:
	if not _was_held:
		return
	if event.is_action_pressed("zoom"):
		# (By halves: pressing the wheel often turns it a notch too.)
		_zoom_goal = 0.0 if _zoom_goal > 0.5 else 1.0
	elif _wheel_rest <= 0.0 and not Input.is_action_pressed("zoom"):
		var notch := 1.0 if event.is_action_pressed("zoom_in") else (-1.0 if event.is_action_pressed("zoom_out") else 0.0)
		_zoom_goal = clampf(_zoom_goal + notch * Tuning.ZOOM_STEP, 0.0, 1.0)


## How much slower the view turns zoomed in, so aiming feels the same.
func aim_scale() -> float:
	return 1.0 / lerpf(1.0, Tuning.ZOOM_MAX, zoom)


func add_battery(amount: float) -> void:
	battery = minf(100.0, battery + amount)
