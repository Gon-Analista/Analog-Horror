class_name Vecinito
extends RefCounted
## The bear of the show as a thing in the room, modelled in Blender
## (tools/gen_vecinito_3d.py): the costumes hung in Canal 9's wardrobe and
## the plush toy in the playroom. A still mesh with one material each (one
## draw call), shared by every copy; feet on y = 0, facing -Z.

const FAR := 18.0  # not drawn beyond this

static var _materials := {}


## `kind`: "costume" or "plush".
static func make(kind: String) -> MeshInstance3D:
	var scene := (load("res://assets/models/vecinito_%s.glb" % kind) as PackedScene).instantiate()
	var source: MeshInstance3D = scene.find_children("*", "MeshInstance3D", true, false)[0]
	var out := MeshInstance3D.new()
	out.mesh = source.mesh
	scene.free()
	out.material_override = _material(kind)
	out.visibility_range_end = FAR
	return out


static func _material(kind: String) -> StandardMaterial3D:
	if not _materials.has(kind):
		var m := StandardMaterial3D.new()
		m.albedo_texture = load("res://assets/textures/vecinito_%s.png" % kind)
		m.normal_enabled = true
		m.normal_texture = load("res://assets/textures/vecinito_%s_n.png" % kind)
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
		m.roughness = 0.95
		m.metallic_specular = 0.2
		_materials[kind] = m
	return _materials[kind]
