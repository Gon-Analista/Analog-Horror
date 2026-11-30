class_name LoadingScreen
extends CanvasLayer
## Into a night. Pressing play used to leave the menu frozen for seconds
## (the first time most of all): the game scene loading (~2 s), the house
## being built (~2 s, one long frame), the first pictures (the shaders).
## Now: the card of the boot screen, the tape loader at the bottom, while
## the scene loads in the background (the menu asks for it as soon as it
## opens, so it is usually there already), then "ENTERING THE HOUSE" while
## it is built, held over the first frames; the tape cut takes it from
## there. Laid on the root, it outlives the change. Pure local
## presentation. Headless (tests) goes straight in.

const LAYER := 99  # (under the tape cut)
const AMBER := Color(1.0, 0.82, 0.3)
const DIM := Color(0.55, 0.55, 0.53)
const TITLE := "res://assets/branding/title.png"
const SETTLE_FRAMES := 4  # the first frames of the house (shaders, shadows)

var _path := ""
var _progress := [0.0]
var _part := 0.0
var _t := 0.0
var _logo: TextureRect
var _bar: Label
var _status: Label
var _noise: ShaderMaterial


## Start loading `path` in the background, if nobody has yet (the menu
## calls it on opening).
static func warm(path: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	if ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		ResourceLoader.load_threaded_request(path)


## Change to the scene at `path` behind the loading card.
static func go(tree: SceneTree, path: String) -> void:
	if DisplayServer.get_name() == "headless":
		tree.change_scene_to_file(path)
		return
	var old := tree.root.get_node_or_null("LoadingScreen")
	if old:
		old.free()
	var screen := LoadingScreen.new()
	screen.name = "LoadingScreen"
	screen._path = path
	tree.root.add_child.call_deferred(screen)  # (the root may be busy: called from a _ready)


func _ready() -> void:
	layer = LAYER
	process_mode = Node.PROCESS_MODE_ALWAYS
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_STOP  # (nothing gets through to the menu behind)
	add_child(root)
	var bg := ColorRect.new()
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.color = Color(0.0156863, 0.0156863, 0.0235294)
	root.add_child(bg)
	_logo = TextureRect.new()
	_logo.texture = load(TITLE)
	_logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_logo.anchor_right = 1.0
	_logo.offset_top = 72
	_logo.offset_bottom = 150
	root.add_child(_logo)
	var place := _label(root, 9, DIM, 160)
	place.text = tr("CALLE OLMOS · 14 OCT 1989")
	_bar = _label(root, 9, AMBER, 218)
	_status = _label(root, 8, DIM, 231)
	var tape := ColorRect.new()
	tape.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	tape.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_noise = ShaderMaterial.new()
	_noise.shader = load("res://shaders/tv_disturb.gdshader")
	tape.material = _noise
	root.add_child(tape)
	_status.text = tr("CARGANDO LA CINTA")
	_run()


func _label(parent: Control, size_px: int, color: Color, y: float) -> Label:
	var l := Label.new()
	l.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	l.position.y = y
	l.size.y = 14
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_size_override("font_size", size_px)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	l.add_theme_constant_override("outline_size", 3)
	parent.add_child(l)
	return l


func _run() -> void:
	warm(_path)
	var tree := get_tree()
	while true:
		var status := ResourceLoader.load_threaded_get_status(_path, _progress)
		_part = 0.65 * float(_progress[0])
		if status == ResourceLoader.THREAD_LOAD_LOADED:
			break
		if status != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			# (Should not happen.) The plain way, frozen as before.
			tree.change_scene_to_file(_path)
			_finish(tree)
			return
		await tree.process_frame
	# Shown before the long frame in which the house is built.
	_part = 0.7
	_status.text = tr("ENTRANDO EN LA CASA")
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	tree.change_scene_to_packed(ResourceLoader.load_threaded_get(_path) as PackedScene)
	await tree.process_frame  # (the new scene's _ready: the house)
	for k in SETTLE_FRAMES:
		_part = 0.75 + 0.25 * (k + 1) / SETTLE_FRAMES
		await RenderingServer.frame_post_draw
	_finish(tree)


func _finish(tree: SceneTree) -> void:
	TapeCut.play(tree)
	await tree.process_frame
	queue_free()


func _process(delta: float) -> void:
	_t += delta
	var n := 22
	var filled := clampi(int(_part * n), 0, n)
	_bar.text = "%s %s%s" % ["▶" if fmod(_t, 1.0) < 0.6 else " ", "▮".repeat(filled), "▯".repeat(n - filled)]
	var glitch := fmod(_t, 2.7) < 0.08
	var slip := randf_range(-3, 3) if glitch else 0.0
	_logo.offset_left = slip
	_logo.offset_right = slip
	_noise.set_shader_parameter("disturb", 0.3 if glitch else 0.07)
