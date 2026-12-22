class_name GearModels
extends RefCounted
## What the crew carries and picks up, shared by the first-person view, the
## avatar the others see and the pickups: the 1989 VHS camcorder, the
## flashlight, batteries and tapes, and the hands that hold them. Modelled
## in Blender (tools/gen_gear_3d.py): one mesh per piece in gear.glb and one
## texture and one material for all of it, so each thing is one draw call,
## plus one for the part that lights up (a child, by name).

const MODELS := "res://assets/models/gear.glb"
## The hands have their own (tools/gen_hands_3d.py), with their own texture.
const HANDS := "res://assets/models/hands.glb"

static var _pieces := {}  # name -> ArrayMesh
static var _mats := {}


static func flat(color: Color, emission := 0.0) -> StandardMaterial3D:
	var cache := "flat@%s@%f" % [color.to_html(), emission]
	if _mats.has(cache):
		return _mats[cache]
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = 0.6
	if emission > 0.0:
		m.emission_enabled = true
		m.emission = color
		m.emission_energy_multiplier = emission
	_mats[cache] = m
	return m


static func _piece(name: String) -> ArrayMesh:
	if _pieces.is_empty():
		for file: String in [MODELS, HANDS]:
			var root := (load(file) as PackedScene).instantiate()
			for n in root.find_children("*", "MeshInstance3D", true, false):
				_pieces[String(n.name)] = (n as MeshInstance3D).mesh
			root.free()
	if not _pieces.has(name):
		push_error("GearModels: no piece '%s' (run tools/gen_gear_3d.py or gen_hands_3d.py and import)" % name)
	return _pieces.get(name)


## The one material of all the gear. `tint`: for the sleeve, painted
## pale (the jacket of each one).
static func gear_material(tint := Color.WHITE) -> StandardMaterial3D:
	var cache := "gear@%s" % tint.to_html()
	if _mats.has(cache):
		return _mats[cache]
	var m := StandardMaterial3D.new()
	var tex := load("res://assets/textures/gear.png") as Texture2D
	var relief := load("res://assets/textures/gear_n.png") as Texture2D
	m.albedo_texture = tex
	m.albedo_color = tint
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	m.normal_enabled = true
	m.normal_texture = relief
	# The roughness travels in the colour's alpha and the metal in the
	# relief's blue (the engine works that one out): two textures less.
	m.roughness_texture = tex
	m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_ALPHA
	m.metallic = 1.0
	m.metallic_texture = relief
	m.metallic_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_BLUE
	if tint == Color.WHITE:
		m.emission_enabled = true  # a faint glow: something there, in the dark
		m.emission_texture = load("res://assets/textures/gear_e.png")
		m.emission_energy_multiplier = 0.12
	_mats[cache] = m
	return m


## The hands', painted pale to take the skin of each one.
static func hand_material(skin: Color) -> StandardMaterial3D:
	var cache := "hand@%s" % skin.to_html()
	if _mats.has(cache):
		return _mats[cache]
	var m := StandardMaterial3D.new()
	var tex := load("res://assets/textures/hands.png") as Texture2D
	m.albedo_texture = tex
	m.albedo_color = skin
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	m.normal_enabled = true
	m.normal_texture = load("res://assets/textures/hands_n.png")
	m.roughness_texture = tex
	m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_ALPHA
	_mats[cache] = m
	return m


static func _part(name: String, m: Material, piece := "") -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = name
	mi.mesh = _piece(piece if piece != "" else name)
	mi.material_override = m
	return mi


static func _model(name: String, piece: String) -> Node3D:
	var root := Node3D.new()
	root.name = name
	root.add_child(_part("Body", gear_material(), piece))
	return root


## The camcorder, lens forward (-Z), viewfinder at the back-left, the hand
## strap on the right. Its red tally light is the child named "Tally" (on
## while recording).
static func camcorder() -> Node3D:
	var root := _model("CamcorderModel", "camcorder")
	var tally := _part("Tally", flat(Color(1.0, 0.1, 0.05), 4.0), "camcorder_tally")
	tally.visible = false
	root.add_child(tally)
	return root


## The flashlight, beam forward (-Z). Its glass is the child named "Lamp"
## (the light itself is a SpotLight3D; the glass only hints at it).
static func flashlight() -> Node3D:
	var root := _model("FlashlightModel", "flashlight")
	root.add_child(_part("Lamp", flat(Color(1.0, 0.92, 0.75), 0.5), "flashlight_lamp"))
	return root


## A camcorder battery pack, lying flat, contacts towards -Z: the same one
## the camcorder has on its back. Its charge light is the child named "Led".
static func battery() -> Node3D:
	var root := _model("BatteryModel", "battery")
	root.add_child(_part("Led", flat(Color(0.3, 1.0, 0.45), 2.5), "battery_led"))
	return root


## A VHS cassette, lying flat, the label of its spine towards +Z.
static func tape() -> Node3D:
	return _model("TapeModel", "tape")


## A U-matic master (Canal 9): a big grey studio cassette, lying flat.
static func umatic() -> Node3D:
	return _model("UmaticModel", "umatic")


## The right hand as it holds `item` ("flashlight", "camcorder", or "" to
## reach for something), in the space of the item.
static func hand_mesh(item: String) -> ArrayMesh:
	return _piece("hand_" + (item if item != "" else "open"))


## A jacket's sleeve: the cuff at the origin, the arm back along +Z.
static func sleeve_mesh() -> ArrayMesh:
	return _piece("sleeve")


## Every MeshInstance3D under `node` (to set layers / shadows in bulk).
static func meshes(node: Node) -> Array[GeometryInstance3D]:
	var out: Array[GeometryInstance3D] = []
	if node is GeometryInstance3D:
		out.append(node)
	for child in node.get_children():
		out.append_array(meshes(child))
	return out
