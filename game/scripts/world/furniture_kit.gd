class_name FurnitureKit
extends RefCounted
## The furniture and props modelled in Blender (tools/gen_furniture_3d.py):
## one mesh per piece in furniture.glb, and one texture and one material
## for all of them. What is placed with add() is merged by room into a
## single mesh with a single surface, so a furnished room is one draw call
## however much there is in it, and the rooms out of view are culled.
##
## Pieces that go against a wall have their back at z = 0 and come out
## towards +z; the rest are centred on the floor, their front towards +z.

const MODELS := "res://assets/models/furniture.glb"
const TEXTURE := "res://assets/textures/furniture.png"
const NORMALS := "res://assets/textures/furniture_n.png"
## Big rooms (the station's corridors) are split in blocks this wide, so
## there is something to cull.
const BLOCK := 8.0

static var _meshes := {}   # piece -> ArrayMesh
static var _material: StandardMaterial3D

## Triangles that stop bodies, looks and the flash (Level adds them to the
## house's collision mesh).
var solid := PackedVector3Array()
var _groups := {}          # room and block -> SurfaceTool


static func piece(name: String) -> ArrayMesh:
	if _meshes.is_empty():
		var root := (load(MODELS) as PackedScene).instantiate()
		for n in root.find_children("*", "MeshInstance3D", true, false):
			_meshes[String(n.name)] = (n as MeshInstance3D).mesh
		root.free()
	if not _meshes.has(name):
		push_error("FurnitureKit: no piece '%s' (run tools/gen_furniture_3d.py and import)" % name)
	return _meshes.get(name)


static func material() -> StandardMaterial3D:
	if _material == null:
		_material = StandardMaterial3D.new()
		var tex := load(TEXTURE) as Texture2D
		_material.albedo_texture = tex
		_material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
		_material.normal_enabled = true
		_material.normal_texture = load(NORMALS)
		# The roughness travels in the colour's alpha: one texture less.
		_material.roughness_texture = tex
		_material.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_ALPHA
	return _material


## Places a piece in room `room` (its number; any group will do). `is_solid`:
## it stops a look (nothing small, nothing you could see past).
func add(name: String, room: int, xf: Transform3D, is_solid := false) -> void:
	var mesh := piece(name)
	if mesh == null:
		return
	var key := Vector4i(room, floori(xf.origin.y / Level.FLOOR_H + 0.01), floori(xf.origin.x / BLOCK), floori(xf.origin.z / BLOCK))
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
	for key: Vector4i in _groups:
		var mi := MeshInstance3D.new()
		mi.name = "Furniture_%d_%d_%d_%d" % [key.x, key.y, key.z, key.w]
		mi.mesh = (_groups[key] as SurfaceTool).commit()
		mi.material_override = material()
		parent.add_child(mi)
	_groups.clear()
