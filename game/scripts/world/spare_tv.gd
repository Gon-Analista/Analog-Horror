class_name SpareTv
extends Node3D
## A small set left on a box in a corner, unplugged and dark all night,
## but for once (Frights): it comes on by itself, snow, for a blink the
## programme with someone looking out of it, snow, and dies.
## Its case is the kit's (Furnishing puts it); this is the screen.

const TIME := 2.6
## [until, frames of TvShow]
const CUES := [[0.9, [TvShow.STATIC_A, TvShow.STATIC_B]], [1.45, [TvShow.STARE_DARK]], [1.75, [TvShow.STATIC_B, TvShow.STATIC_A]],
		[2.05, [TvShow.CLOSE]], [TIME, [TvShow.STATIC_A, TvShow.STATIC_B]]]
const SIZE := Vector2(0.35, 0.27)

var _t := TIME
var _mat: StandardMaterial3D
var _light: OmniLight3D


func _ready() -> void:
	var screen := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = SIZE
	screen.mesh = quad
	screen.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Off, a dark glass that catches your flashlight.
	_mat = StandardMaterial3D.new()
	_mat.albedo_color = Color(0.03, 0.035, 0.035)
	_mat.roughness = 0.12
	_mat.emission_texture = load(TvShow.SHEET)
	_mat.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
	_mat.emission = Color(0.75, 0.82, 0.95)
	_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	screen.material_override = _mat
	add_child(screen)
	_light = OmniLight3D.new()
	_light.light_color = TvBroadcast.LIGHT_FEED
	_light.omni_range = 3.6
	_light.position = Vector3(0, 0, 0.4)
	_light.visible = false
	add_child(_light)
	set_process(false)


func is_on() -> bool:
	return _t < TIME


func come_on() -> void:
	_t = 0.0
	_mat.emission_enabled = true
	_light.visible = true
	set_process(true)
	Sfx.play_3d(self, global_position, "fright_tv", Frights.DB)


func _process(delta: float) -> void:
	_t += delta
	if _t >= TIME:
		_mat.emission_enabled = false
		_light.visible = false
		set_process(false)
		return
	for cue: Array in CUES:
		if _t < cue[0]:
			var frames: Array = cue[1]
			var r := TvShow.region(frames[int(_t * 14.0) % frames.size()])
			var sheet := _mat.emission_texture.get_size()
			_mat.uv1_scale = Vector3(r.size.x / sheet.x, 1, 1)
			_mat.uv1_offset = Vector3(r.position.x / sheet.x, 0, 0)
			# (With fewer flashes, a steady glow.)
			var flick := lerpf(1.0, randf_range(0.55, 1.0), Settings.flash_scale())
			_mat.emission_energy_multiplier = 1.2 * flick
			_light.light_energy = 1.5 * flick
			return
