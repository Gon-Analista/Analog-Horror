extends Node3D
## Dev: the two entities (and the bear's costume and plush) on a bare floor under one lamp, every pose, without
## the house nor the tape:
##   godot --path game res://scenes/dev/entity_shots.tscn -- --out <dir> [--who visita|presenter|vecinito] [--only <name>]
## --reel saves a few seconds of each moving instead, frame by frame (20 a second).

const STEP := 1.0 / 30.0
const LIT := Color(0.45, 0.43, 0.41)  # (the Visita's tint at a few metres)
const REEL := [["stand", Entity.Pose.STAND, 2.0, 0.0], ["walk", Entity.Pose.WALK, 2.4, 1.2], ["creep", EntityAnim.Clip.CREEP, 2.0, 1.5],
		["crouch", Entity.Pose.CROUCH, 1.4, 0.0], ["reach", Entity.Pose.REACH, 1.8, 0.0], ["tilt", Entity.Pose.TILT, 1.8, 0.0], ["stretch", Entity.Pose.STRETCH, 1.8, 0.0],
		["run", Entity.Pose.RUN, 2.0, 4.0], ["stagger", EntityAnim.Clip.STAGGER, 1.6, 0.0], ["crawl", Entity.Pose.CRAWL, 1.6, 0.9], ["gallop", Entity.Pose.GALLOP, 1.4, 4.5]]

var _camera := Camera3D.new()
var _holder := Node3D.new()
var _out := ""
var _only := ""


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[args.find("--out") + 1]
	_only = args[args.find("--only") + 1] if args.has("--only") else ""
	var who := args[args.find("--who") + 1] if args.has("--who") else ""
	DirAccess.make_dir_recursive_absolute(_out)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.10, 0.11, 0.12)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.5, 0.55, 0.65)
	env.environment.ambient_light_energy = 0.4
	add_child(env)
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(20, 20)
	ground.mesh = plane
	ground.material_override = GearModels.flat(Color(0.3, 0.28, 0.25))
	add_child(ground)
	var lamp := SpotLight3D.new()
	lamp.position = Vector3(1.8, 3.0, -3.8)
	lamp.light_color = Color(1, 0.93, 0.8)
	lamp.light_energy = 7.0
	lamp.spot_range = 14.0
	lamp.spot_angle = 50.0
	lamp.shadow_enabled = true
	add_child(lamp)
	lamp.look_at(Vector3(0, 1.2, 0))
	get_window().size = Vector2i(560, 720)
	get_window().content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	add_child(_camera)
	add_child(_holder)
	if who in ["", "vecinito"]:
		await _vecinito()
	if who in ["", "visita"]:
		await _visita(args.has("--reel"))
	if who in ["", "presenter"]:
		await _presenter(args.has("--reel"))
	get_tree().quit()


func _frame(eye: Vector3, at: Vector3, fov: float) -> void:
	_camera.position = eye
	_camera.fov = fov
	_camera.look_at(at)


func _save(name: String) -> void:
	for i in 2:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(_out.path_join(name + ".png"))


func _visita(reel: bool) -> void:
	var model := EntityModel.new()
	_holder.add_child(model)
	model.set_process(false)
	if reel:
		# [clip, seconds, how fast it moves, on the ceiling]: one after the other, so
		# how it goes from each to the next is seen too.
		_frame(Vector3(3.4, 1.25, -3.6), Vector3(0, 1.1, 0), 40.0)
		var n := 0
		var walked := 0.0
		for part: Array in REEL:
			if _only != "" and _only != part[0]:
				continue
			for i in int(part[2] * 20.0):
				walked += float(part[3]) * 0.05
				var moving: bool = part[3] > 0.0
				model.drive(0.05, part[1], walked, 0.0 if moving else -0.7, Vector3.INF if moving else _camera.position, false, LIT, 1.0, part[1] == Entity.Pose.RUN, not moving)
				await _save("visita_reel_%03d_%s" % [n, part[0]])
				n += 1
		model.queue_free()
		return
	for pose: String in Entity.Pose.keys() + ["CEILING", "BACK"]:
		var name := "visita_" + pose.to_lower()
		if _only != "" and _only != name:
			continue
		var ceiling := pose == "CEILING"
		var back := pose == "BACK"
		var p: int = Entity.Pose.STAND if ceiling or back else Entity.Pose[pose]
		_frame(Vector3(1.3, 1.5, -4.4), Vector3(0, 1.2, 0), 42.0)
		for i in 40:
			model.drive(STEP, p, i * STEP * 1.6, 2.6 if back else -0.25, Vector3.INF if back else _camera.position, ceiling, LIT, 1.0, false, not back)
		await _save(name)
	for face: String in EntityModel.FACES:
		var name := "visita_face_" + face
		if _only != "" and _only != name:
			continue
		for i in 30:
			model.drive(STEP, Entity.Pose.STAND, 0.0, 0.0, Vector3.INF, false, LIT, 1.0, false)
		model._head.global_rotation = Vector3(0, -0.2, 0)
		model._set_face(face)
		if model.get("_rig"):
			model.get("_rig").sync()
		var at := model._head.global_position + Vector3(0, 0.1, 0)
		_frame(at + Vector3(0.15, 0, -1.25), at, 34.0)
		await _save(name)
	model.queue_free()


func _presenter(reel: bool) -> void:
	var model := PresenterModel.new()
	_holder.add_child(model)
	PresenterModel.set_signal(0.15)
	if reel:
		_frame(Vector3(1.6, 1.4, -4.4), Vector3(0, 1.1, 0), 40.0)
		for i in 130:
			var t := i / 20.0
			var pose: int = [PresenterModel.Pose.IDLE, PresenterModel.Pose.PRESENT, PresenterModel.Pose.COVER, PresenterModel.Pose.RUN, PresenterModel.Pose.LUNGE][mini(4, int(t / 1.3))]
			var speed: float = 1.2 if t < 1.3 else (4.4 if pose == PresenterModel.Pose.RUN else 0.0)
			model.rotation.y = -0.5 if t < 1.3 else -0.2
			PresenterModel.set_signal(0.7 if pose >= PresenterModel.Pose.LUNGE else 0.2)
			model.drive(pose, speed, 0.05)
			await _save("presenter_reel_%03d" % i)
		model.queue_free()
		return
	for pose: String in PresenterModel.Pose.keys() + ["BACK", "FACE", "FACE_SIDE"]:
		var name := "presenter_" + pose.to_lower()
		if _only != "" and _only != name:
			continue
		var close := pose.begins_with("FACE")
		var p: int = PresenterModel.Pose.DORMANT if close else (PresenterModel.Pose.IDLE if pose == "BACK" else PresenterModel.Pose[pose])
		var speed: float = {"WALK": 1.2, "HUNT": 3.0, "RUN": 4.4}.get(pose, 0.0)
		model.rotation.y = {"BACK": 2.6, "FACE": -0.1, "FACE_SIDE": -0.9}.get(pose, -0.45)
		model.set_frame(p, speed, 0.25)
		if close:
			model._joints["head"].rotation = Vector3.ZERO
			if model.has_method("_hang_hair"):
				model.call("_hang_hair", 1.0)
			if model.get("_rig"):
				model.get("_rig").sync()
			var at: Vector3 = model._joints["head"].global_position + Vector3(0, 0.12, 0)
			_frame(at + Vector3(0, 0, -1.1), at, 34.0)
		else:
			_frame(Vector3(1.0, 1.4, -4.2), Vector3(0, 1.08, 0), 38.0)
		await _save(name)
	model.queue_free()


func _vecinito() -> void:
	for kind: String in ["costume", "plush"]:
		var m := Vecinito.make(kind)
		_holder.add_child(m)
		var tall := m.mesh.get_aabb().end.y
		print("%s: %d triangles, %d surfaces, %.2f m" % [kind, m.mesh.get_faces().size() / 3, m.mesh.get_surface_count(), tall])
		for turn: int in [0, 35, 180]:
			m.rotation.y = deg_to_rad(turn)
			_frame(Vector3(0, tall * 0.62, -tall * 2.1), Vector3(0, tall * 0.5, 0), 34.0)
			for i in 3:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png(_out.path_join("vecinito_%s_%d.png" % [kind, turn]))
		m.free()
