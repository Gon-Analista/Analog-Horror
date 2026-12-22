extends Node3D
## Dev: the crew on a bare floor under one lamp, each row of pictures one
## thing they do (standing, walking, filming, crouched, lying, frightened,
## talking, their quirk, dead), without the house or the tape:
##   godot --path game res://scenes/dev/crew_shots.tscn -- --out <dir> [--row walk]
## --reel saves a few seconds of them moving instead, frame by frame (20 a
## second): walking, stopping (each one's quirk), and the fright.

const ROWS := ["stand", "back", "walk", "run", "film", "crouch", "lying", "fear", "dead", "face", "face_talk", "face_fear", "face_quirk"]
const STEP := 1.0 / 30.0

var _crew: Array[PlayerAvatar] = []
var _camera := Camera3D.new()


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[args.find("--out") + 1]
	var only := args[args.find("--row") + 1] if args.has("--row") else ""
	DirAccess.make_dir_recursive_absolute(out)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.05, 0.05, 0.06)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.5, 0.55, 0.65)
	env.environment.ambient_light_energy = 0.35
	add_child(env)
	var floor_mesh := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(20, 20)
	floor_mesh.mesh = plane
	floor_mesh.material_override = GearModels.flat(Color(0.22, 0.2, 0.18))
	add_child(floor_mesh)
	var lamp := SpotLight3D.new()
	lamp.position = Vector3(1.6, 2.6, -3.4)
	lamp.light_color = Color(1, 0.93, 0.8)
	lamp.light_energy = 5.0
	lamp.spot_range = 12.0
	lamp.spot_angle = 50.0
	lamp.shadow_enabled = true
	add_child(lamp)
	lamp.look_at(Vector3(0, 0.9, 0))
	add_child(_camera)
	if args.has("--reel"):
		await _reel(out)
		get_tree().quit()
		return
	for row: String in ROWS:
		if only == "" or row == only:
			await _shoot(row)
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png(out.path_join("crew_%s.png" % row))
	get_tree().quit()


func _shoot(row: String) -> void:
	for a in _crew:
		a.get_parent().free()
	_crew.clear()
	var face := row.begins_with("face")
	for who in 4:
		var holder := Node3D.new()
		add_child(holder)
		var a := PlayerAvatar.new()
		a.tint = Net.COLORS[who]
		holder.add_child(a)
		holder.position.x = (1.5 - who) * (0.62 if face else 1.05)
		holder.rotation.y = {"walk": -0.9, "run": -0.9, "back": 2.7, "film": -0.5, "crouch": -0.7, "lying": -1.0}.get(row, 0.0)
		_crew.append(a)
		a.set_process(false)
		if row == "dead":
			var rng := RandomNumberGenerator.new()
			rng.seed = who * 977
			a.pose_dead(rng)
			a.set_has_camera(false)
			holder.rotation = Vector3(-PI / 2 if who % 2 == 0 else PI / 2, 0.4 * who, 0)
			holder.position.y = 0.14
		a.lying = row == "lying"
		a.set_fear(1.0 if row in ["fear", "face_fear", "dead"] else 0.0)
		a.set_voice(0.4 if row == "face_talk" else 0.0)
		a._quirk_in = 0.0 if row == "face_quirk" else 99.0
		var eye := a._neck_height + 0.17
		if face:
			holder.position.y = 1.5 - eye
		for i in 34 + who * 3:
			if row != "dead":
				a.animate(STEP, {"walk": 2.2, "run": 4.2}.get(row, 0.0), 0.0, 1.0 if row == "film" else 0.0, row == "film", 1.0 if row == "crouch" else 0.0)
			a._process(STEP)
	if face:
		_camera.position = Vector3(0.0, 1.52, -2.6)
		_camera.fov = 34.0
		_camera.look_at(Vector3(0, 1.47, 0))
	elif row in ["dead", "lying"]:
		_camera.position = Vector3(0.0, 2.2, -3.6)
		_camera.fov = 45.0
		_camera.look_at(Vector3(0, 0.1, 0))
	else:
		_camera.position = Vector3(0.0, 1.25, -4.2)
		_camera.fov = 34.0
		_camera.look_at(Vector3(0, 0.84, 0))
	await get_tree().process_frame


func _reel(out: String) -> void:
	await _shoot("stand")
	_camera.position = Vector3(0.0, 1.3, -4.0)
	_camera.look_at(Vector3(0, 0.86, 0))
	for frame in 110:
		var t := frame / 20.0
		var speed := 1.9 * smoothstep(0.0, 0.2, t) * (1.0 - smoothstep(1.8, 2.0, t))
		for a in _crew:
			var holder := a.get_parent() as Node3D
			holder.rotation.y = lerpf(-0.75, 0.0, smoothstep(1.8, 2.2, t))
			if frame == 40:
				a._quirk_in = 0.0
			a.set_fear(1.0 if t > 4.1 else 0.0)
			a.animate(0.05, speed, 0.0, 0.0, false)
			a._process(0.05)
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg(out.path_join("reel_%03d.jpg" % frame))
