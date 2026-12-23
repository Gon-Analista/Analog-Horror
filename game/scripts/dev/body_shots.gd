extends Node3D
## Dev: your own body and hands as you see them, lit evenly:
##   godot --path game res://scenes/dev/body_shots.tscn -- --out <dir> [--skin 0..3] [--quick]
## self_<who>_<pose>_<pitch>.png: standing, walking and crouched, looking
## ahead and further and further down.

const PITCHES := [0.0, -0.5, -0.9, -1.4]

var _camera := Camera3D.new()
var _out := ""


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[args.find("--out") + 1]
	var skin := args[args.find("--skin") + 1] if args.has("--skin") else "all"
	DirAccess.make_dir_recursive_absolute(_out)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.3, 0.32, 0.36)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.75, 0.8, 0.9)
	env.environment.ambient_light_energy = 0.7
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 35, 0)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	add_child(sun)
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(8, 8)
	ground.mesh = plane
	var wood := StandardMaterial3D.new()
	wood.albedo_color = Color(0.36, 0.3, 0.26)
	ground.material_override = wood
	add_child(ground)
	_camera.near = 0.05
	_camera.fov = Tuning.FOV
	_camera.cull_mask &= ~(Entity.LAYER_MASK | PlayerAvatar.SELF_LAYER)
	add_child(_camera)
	for who in Net.COLORS.size():
		if skin == "all" or skin.to_int() == who:
			await _person(who, args.has("--quick"))
	get_tree().quit()


func _person(who: int, quick: bool) -> void:
	var avatar := PlayerAvatar.new()
	avatar.tint = Net.COLORS[who]
	add_child(avatar)
	avatar.set_self_view()
	var vm := ViewModel.new()
	vm.tint = Net.COLORS[who]
	_camera.add_child(vm)
	var poses := {"stand": [0.0, 0.0], "walk": [2.6, 0.0], "crouch": [0.0, 1.0]}
	if quick:
		poses.erase("walk")
	for pose: String in poses:
		var speed: float = poses[pose][0]
		var crouch: float = poses[pose][1]
		for pitch: float in PITCHES:
			_camera.position = Vector3(0.0, lerpf(Player.EYE_HEIGHT, Tuning.CROUCH_EYE, crouch), 0.0)
			_camera.rotation = Vector3(pitch, 0.0, 0.0)
			avatar.self_eye = _camera.position.y
			for i in 12:
				avatar.animate(1.0 / 60.0, speed, pitch, 0.0, false, crouch)
				vm.animate(1.0 / 60.0, 0.0, speed, Vector2.ZERO, false)
			for i in 2:
				await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png(_out.path_join("self_%d_%s_%02d.png" % [who, pose, roundi(-pitch * 10.0)]))
	avatar.free()
	vm.free()
