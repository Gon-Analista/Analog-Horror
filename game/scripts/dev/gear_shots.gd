extends Node3D
## Dev: what the crew carries, lit evenly and without the tape look:
##   godot --path game res://scenes/dev/gear_shots.tscn -- --out <dir> [--skin 0..3]
## gear_*.png: each thing from two sides. grip_*.png: each hand on what it
## holds, close, from the player's side and round it. hands_*.png: the first-person view
## with the hands as they start, swapped, one empty, raising the camcorder,
## and the gestures (reaching for a battery and a tape, pocketing it, putting one in).

const STEP := 1.0 / 60.0

var _camera := Camera3D.new()
var _out := ""


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[args.find("--out") + 1]
	var who := args[args.find("--skin") + 1].to_int() if args.has("--skin") else 0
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
	add_child(sun)
	_camera.near = 0.02
	add_child(_camera)
	await _pieces()
	await _grips(who)
	await _hands(who)
	get_tree().quit()


func _pieces() -> void:
	var things := {"flashlight": GearModels.flashlight(), "camcorder": GearModels.camcorder(), "battery": GearModels.battery(),
			"tape": GearModels.tape(), "umatic": GearModels.umatic()}
	_camera.fov = 30.0
	for key: String in things:
		var model: Node3D = things[key]
		add_child(model)
		var box := AABB()
		for m in GearModels.meshes(model):
			box = box.merge(m.get_aabb())
		var far := box.size.length() * 1.75
		for view in 2:
			var from := Vector3(-0.8, 0.65, -0.75) if view == 0 else Vector3(0.75, 0.6, 0.85)
			_camera.position = box.get_center() + from.normalized() * far
			_camera.look_at(box.get_center())
			await _shot("gear_%s_%d" % [key, view])
		model.free()


func _grips(who: int) -> void:
	_camera.fov = 26.0
	for item: String in ["flashlight", "camcorder", ""]:
		var root := Node3D.new()
		add_child(root)
		var held := GearModels.flashlight() if item == "flashlight" else GearModels.camcorder() if item == "camcorder" else GearModels.battery()
		root.add_child(held)
		if item == "":
			held.scale = Vector3.ONE * 0.75
			held.position = ViewModel.CARRY
		var vm := ViewModel.new()
		vm.tint = Net.COLORS[who]
		root.add_child(vm)
		vm.set_hands("", item)
		var arm: Node3D = vm._hands["right"].arm
		arm.reparent(root, false)
		arm.visible = true
		vm.visible = false
		var views := [Vector3(-0.5, 0.8, 0.75), Vector3(-1, 0.25, -0.2), Vector3(1, 0.5, 0.1), Vector3(0.2, -0.9, -0.6)]
		for i in views.size():
			_camera.position = Vector3(0.02, 0.0, 0.03) + (views[i] as Vector3).normalized() * 0.55
			_camera.look_at(Vector3(0.02, 0.0, 0.03))
			await _shot("grip_%s_%d" % [item if item != "" else "open", i])
		root.free()


func _hands(who: int) -> void:
	_camera.transform = Transform3D()
	_camera.fov = Tuning.FOV
	var vm := ViewModel.new()
	vm.tint = Net.COLORS[who]
	_camera.add_child(vm)
	await _pose(vm, "flashlight", "camcorder", "", 0.0, 0.0, "start")
	await _pose(vm, "camcorder", "flashlight", "", 0.0, 0.0, "swapped")
	await _pose(vm, "flashlight", "", "", 0.0, 0.0, "one")
	await _pose(vm, "flashlight", "camcorder", "", 0.0, 0.5, "raising")
	await _pose(vm, "flashlight", "camcorder", "battery", ViewModel.GRAB_TIME * 0.6, 0.0, "grab_battery")
	await _pose(vm, "flashlight", "camcorder", "tape", ViewModel.GRAB_TIME * 0.6, 0.0, "grab_tape")
	await _pose(vm, "flashlight", "", "tape", ViewModel.GRAB_TIME * 0.6, 0.0, "grab_tape_empty")
	await _pose(vm, "", "camcorder", "battery", ViewModel.GRAB_TIME * 0.6, 0.0, "grab_battery_empty")
	await _pose(vm, "flashlight", "camcorder", "battery", ViewModel.GRAB_TIME + ViewModel.STOW_TIME * 0.2, 0.0, "stow_battery")
	await _pose(vm, "flashlight", "camcorder", "reload", ViewModel.STOW_TIME + ViewModel.INSERT_TIME * 0.4, 0.0, "insert")


func _pose(vm: ViewModel, left: String, right: String, grab: String, at: float, raise: float, shot: String) -> void:
	vm._end_act()
	vm.set_hands(left, right)
	if grab == "reload":
		vm.play_reload()
	elif grab != "":
		vm.play_grab(grab)
	var t := 0.0
	while true:
		vm.animate(STEP, raise, 0.0, Vector2.ZERO, false)
		t += STEP
		if t >= at:
			break
	await _shot("hands_" + shot)


func _shot(shot: String) -> void:
	for i in 2:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(_out.path_join(shot + ".png"))
