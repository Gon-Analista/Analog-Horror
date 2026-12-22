extends Node3D
## Dev: the furnished rooms, lit evenly and seen from a corner near the
## ceiling, without the game (no tape look, no darkness), to check what
## Furnishing puts where:
##   godot --path game res://scenes/dev/furniture_shots.tscn -- --out <dir> [--station] [--seed N] [--only <room type>]


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var out := _arg(args, "--out", "user://furniture_shots")
	var seed_value := _arg(args, "--seed", "1").to_int()
	var only := _arg(args, "--only", "")
	DirAccess.make_dir_recursive_absolute(out)
	var level := Level.new()
	add_child(level)
	level.build(StationGenerator.generate(seed_value, 5) if args.has("--station") else HouseGenerator.generate(seed_value, 5), seed_value)
	for n in level.find_children("*", "Light3D", true, false):
		(n as Light3D).visible = false
	for n in level.find_children("*", "FogVolume", true, false):
		(n as Node3D).visible = false
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.75, 0.8, 0.9)
	env.environment.ambient_light_energy = 0.55
	add_child(env)
	var cam := Camera3D.new()
	cam.fov = 82.0
	add_child(cam)
	cam.make_current()
	var lamp := OmniLight3D.new()
	lamp.omni_range = 14.0
	lamp.light_color = Color(1.0, 0.9, 0.75)
	lamp.light_energy = 1.6
	lamp.shadow_enabled = true
	add_child(lamp)
	var seen := {}
	for room: Dictionary in level.layout.rooms:
		var kind := str(room.type)
		seen[kind] = int(seen.get(kind, 0)) + 1
		if only != "" and kind != only:
			continue
		var r: Rect2i = room.rect
		var base := int(room.floor) * Level.FLOOR_H
		var mid := Vector3(r.position.x + r.size.x * 0.5, base, r.position.y + r.size.y * 0.5)
		lamp.position = mid + Vector3.UP * 2.2
		var half := Vector3(minf(r.size.x * 0.5 - 0.25, 3.2), 0, minf(r.size.y * 0.5 - 0.25, 3.2))
		for k: float in [-1.0, 1.0]:  # from two opposite corners
			cam.position = mid + half * k + Vector3.UP * 2.35
			cam.look_at(mid - half * 0.35 * k + Vector3.UP * 0.55)
			for i in 3:
				await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png(out.path_join("%s_%d%s.png" % [kind, seen[kind], "a" if k < 0.0 else "b"]))
	get_tree().quit()


func _arg(args: PackedStringArray, key: String, default: String) -> String:
	var i := args.find(key)
	return args[i + 1] if i >= 0 and i + 1 < args.size() else default
