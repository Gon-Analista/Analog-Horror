class_name FlickerLight
extends OmniLight3D
## Ceiling lamp of the evacuated house: unstable power that hums and dips
## now and then, and fails when the entity is close.

const ENERGY := 1.1
const BULB_GLOW := 2.5

var dead := false
## 0 calm .. 1 the entity is right under it (set by Run every frame).
var disturbance := 0.0
## Emissive material of the fixture; dims with the light.
var bulb: StandardMaterial3D
## Or the house's one-mesh fitting (shaders/lamp_fitting): its `glow`.
var fitting: GeometryInstance3D
## How bright this lamp is (rooms differ), and its cone onto the floor.
var base_energy := 1.0
var spot: SpotLight3D
## A fluorescent tube (kitchen, bathroom): it stutters instead of dipping.
var fluorescent := false
## How lit it is right now: 1 steady, 0 out (HouseSounds hums along).
var glow := 0.0
var _stutter := 0.0
var _t := 0.0
var _dip := 0.0
var _rng := RandomNumberGenerator.new()
## Its bulb blew (Frights): dead for the rest of the night.
var broken := false
## Counting down to the pop: the filament flares.
var _surge := 0.0
## A pendant lamp hangs from this (its cord's top, at the ceiling): it
## swings when something it cannot see goes by under it (the entity's
## disturbance, also its head out on its neck), and when a door slams or
## the power goes. The bulb, the shade and this light go with it, so the
## pool on the floor and every shadow in the room swing too. Presentation
## only: every machine derives it from what is replicated (the entity's
## position); null for fixed fittings (tubes, the studios).
var pendant: Node3D
## The swing: angle about x and z (radians) and its rate.
var _swing := Vector2.ZERO
var _swing_v := Vector2.ZERO

const SURGE_TIME := 0.32    # s from the flare to the pop (as in its sound)
const SURGE := 1.6          # how much brighter it gets
const SWING_OMEGA := 3.3     # rad/s: a cord of about 0.9 m with the shade's weight
const SWING_DAMP := 0.22     # 1/s: it keeps swinging a good while
const SWING_MAX := 0.45      # rad


func _ready() -> void:
	_rng.seed = hash(position)
	_t = _rng.randf() * 10.0
	_swing_v = Vector2(_rng.randf_range(-1, 1), _rng.randf_range(-1, 1)) * 0.01


## A push to the pendant (rad/s), e.g. a door slamming in the room.
func nudge(strength: float) -> void:
	if pendant:
		var a := _rng.randf() * TAU
		_swing_v += Vector2(cos(a), sin(a)) * strength


## Something went by under it a moment ago (a trace of the Visita): it is
## left swinging; a tube stutters.
func brushed() -> void:
	nudge(0.9)
	_stutter = 1.2


## Every machine (Frights): it flares, and the bulb blows.
func burst() -> void:
	_surge = SURGE_TIME
	Sfx.play_3d(self, global_position, "fright_bulb", Frights.DB)


func _pop() -> void:
	dead = true
	broken = true
	shadow_enabled = false
	nudge(1.4)
	var sparks := CPUParticles3D.new()
	sparks.one_shot = true
	sparks.explosiveness = 0.95
	sparks.amount = 26
	sparks.lifetime = 0.8
	sparks.direction = Vector3.DOWN
	sparks.spread = 75.0
	sparks.initial_velocity_min = 0.8
	sparks.initial_velocity_max = 3.0
	sparks.gravity = Vector3.DOWN * 7.0
	var fade := Gradient.new()
	fade.set_color(0, Color(1.0, 0.85, 0.5, 1.0))
	fade.set_color(1, Color(1.0, 0.25, 0.05, 0.0))
	sparks.color_ramp = fade
	var bit := BoxMesh.new()
	bit.size = Vector3.ONE * 0.014
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.vertex_color_use_as_albedo = true
	bit.material = m
	sparks.mesh = bit
	sparks.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sparks)
	sparks.finished.connect(sparks.queue_free)
	sparks.emitting = true


## How far from hanging straight (radians).
func swing() -> float:
	return _swing.length()


func _swing_step(delta: float) -> void:
	# Something going by underneath brushes it, harder the closer it is.
	if disturbance > 0.05 and _rng.randf() < delta * 3.0:
		nudge(disturbance * _rng.randf_range(0.1, 0.28))
	# The draught of the house: never quite still.
	_swing_v += Vector2(_rng.randf_range(-1, 1), _rng.randf_range(-1, 1)) * delta * 0.012
	_swing_v += (-_swing * SWING_OMEGA * SWING_OMEGA - _swing_v * SWING_DAMP) * delta
	_swing = (_swing + _swing_v * delta).limit_length(SWING_MAX)
	pendant.rotation = Vector3(_swing.x, 0.0, _swing.y)


func _process(delta: float) -> void:
	if pendant:
		_swing_step(delta)
	var e := 0.0
	if not dead:
		_t += delta
		e = ENERGY * base_energy * (0.95 + 0.05 * sin(_t * 41.0) * sin(_t * 13.0))
		if fluorescent:
			# The tube catches and fails in quick stutters, now and then.
			if _stutter > 0.0:
				_stutter -= delta
				e *= 0.15 if fmod(_t * 23.0, 1.0) < 0.5 else 1.0
			elif _rng.randf() < delta * 0.05:
				_stutter = _rng.randf_range(0.25, 0.9)
		elif _dip > 0.0:
			_dip -= delta
			e *= 0.25
		elif _rng.randf() < delta * 0.08:
			_dip = _rng.randf_range(0.04, 0.18)
		if disturbance > 0.0 and _rng.randf() < disturbance * 0.6:
			e *= _rng.randf_range(0.0, 0.35)
		if disturbance > 0.85:
			e = 0.0
	if _surge > 0.0:
		_surge -= delta
		# (With fewer flashes, it only goes out.)
		e = ENERGY * base_energy * (1.0 + SURGE * (1.0 - maxf(_surge, 0.0) / SURGE_TIME) * Settings.flash_scale())
		if _surge <= 0.0:
			_pop()
			e = 0.0
	glow = e / maxf(ENERGY * base_energy, 0.001)
	light_energy = e * 0.7  # the room's soft fill...
	if spot:
		spot.light_energy = e * 1.9  # ...and the pool under the lamp
	if bulb:
		bulb.emission_energy_multiplier = e * BULB_GLOW
	if fitting:
		fitting.set_instance_shader_parameter("glow", e * BULB_GLOW)
