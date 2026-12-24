class_name FurnitureKit
extends RefCounted
## What is modelled in Blender, in three sheets: the furniture and props
## (tools/gen_furniture_3d.py) and what the building is finished with,
## panelling, casings, cornices (tools/gen_building.py); and what only the
## school has (tools/gen_school.py). Each sheet is one
## .glb with a mesh per piece, one texture and one material. What is placed
## with add() is merged into meshes with a single surface: the furniture by
## room, so a furnished room is one draw call however much there is in it
## and the rooms out of view are culled; the building's finish by floor.
##
## Pieces that go against a wall have their back at z = 0 and come out
## towards +z; the rest are centred on the floor, their front towards +z.

const SHEETS := ["furniture", "building", "school"]
## Big rooms (the station's corridors) are split in blocks this wide, so
## there is something to cull.
const BLOCK := 8.0

static var _meshes := {}   # piece -> ArrayMesh
static var _sheet_of := {} # piece -> its sheet
static var _materials := {} # sheet -> StandardMaterial3D

## Triangles that stop bodies, looks and the flash (Level adds them to the
## house's collision mesh).
var solid := PackedVector3Array()
var _groups := {}          # sheet, room and block -> SurfaceTool


static func piece(name: String) -> ArrayMesh:
	if _meshes.is_empty():
		for sheet: String in SHEETS:
			var root := (load("res://assets/models/%s.glb" % sheet) as PackedScene).instantiate()
			for n in root.find_children("*", "MeshInstance3D", true, false):
				_meshes[String(n.name)] = (n as MeshInstance3D).mesh
				_sheet_of[String(n.name)] = sheet
			root.free()
	if not _meshes.has(name):
		push_error("FurnitureKit: no piece '%s' (run tools/gen_furniture_3d.py or gen_building.py and import)" % name)
	return _meshes.get(name)


static func material(sheet := "furniture") -> StandardMaterial3D:
	if not _materials.has(sheet):
		_materials[sheet] = painted_material("res://assets/textures/%s" % sheet)
	return _materials[sheet]


## A material painted by our generators: <path>.png, its roughness in the
## alpha (one texture less), and its relief in <path>_n.png.
static func painted_material(path: String) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	var tex := load(path + ".png") as Texture2D
	m.albedo_texture = tex
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	m.normal_enabled = true
	m.normal_texture = load(path + "_n.png")
	m.roughness_texture = tex
	m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_ALPHA
	return m


## Places a piece in room `room` (its number; any group will do). `is_solid`:
## it stops a look (nothing small, nothing you could see past).
func add(name: String, room: int, xf: Transform3D, is_solid := false) -> void:
	var mesh := piece(name)
	if mesh == null:
		return
	var floor_no := floori(xf.origin.y / Level.FLOOR_H + 0.01)
	var key := [_sheet_of[name], room, floor_no, floori(xf.origin.x / BLOCK), floori(xf.origin.z / BLOCK)]
	if key[0] == "building":
		# (Light and in every room, like the walls: one mesh a floor.)
		key = ["building", -1, floor_no, 0, 0]
	if not _groups.has(key):
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		_groups[key] = st
	(_groups[key] as SurfaceTool).append_from(mesh, 0, xf)
	if is_solid:
		solid.append_array(xf * mesh.get_faces())


## A plain box that stops looks, for a piece you can also be inside of
## (its walls let them out: back faces do not collide).
func add_solid_box(at: Vector3, size: Vector3) -> void:
	var box := BoxMesh.new()
	box.size = size
	solid.append_array(Transform3D(Basis(), at) * box.get_faces())


## Makes the merged meshes, children of `parent`.
func commit(parent: Node3D) -> void:
	for key: Array in _groups:
		var mi := MeshInstance3D.new()
		mi.name = "%s_%d_%d_%d_%d" % ([String(key[0]).capitalize()] + key.slice(1))
		mi.mesh = (_groups[key] as SurfaceTool).commit()
		mi.material_override = material(key[0])
		# (Mouldings lie on walls that cast the shadow already.)
		if key[0] == "building":
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(mi)
	_groups.clear()
