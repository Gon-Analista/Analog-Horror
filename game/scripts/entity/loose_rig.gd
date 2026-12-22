class_name LooseRig
extends RefCounted
## A model skinned to loose bones (tools/sculpt3d.py), moved by plain
## pivots: one Node3D per bone, hung from one another as `parent_of` says,
## placed where the bones are. The puppet turns the pivots; `sync` puts the
## bones where they are. (Many small pieces, but a couple of draw calls.)

var skeleton: Skeleton3D
## Bone name -> its pivot.
var joints := {}

## The pivots, each after the one it hangs from; the bone each moves, and
## which pivot it hangs from (-1: the holder itself).
var _pivots: Array[Node3D] = []
var _bones := PackedInt32Array()
var _hangs_from := PackedInt32Array()
var _at: Array[Transform3D] = []


## `parent_of`: bone name -> the name of the one it hangs from ("": none).
func _init(model: Node3D, holder: Node3D, parent_of: Callable) -> void:
	skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	for bone in skeleton.get_bone_count():
		_add(skeleton.get_bone_name(bone), holder, parent_of)
	_at.resize(_pivots.size())


func _add(bone: String, holder: Node3D, parent_of: Callable) -> void:
	if joints.has(bone):
		return
	var parent: String = parent_of.call(bone)
	var pivot := Node3D.new()
	pivot.position = skeleton.get_bone_rest(skeleton.find_bone(bone)).origin
	if parent != "":
		_add(parent, holder, parent_of)
		pivot.position -= skeleton.get_bone_rest(skeleton.find_bone(parent)).origin
	(joints[parent] as Node3D if parent != "" else holder).add_child(pivot)
	pivot.name = bone
	joints[bone] = pivot
	_hangs_from.append(_pivots.find(joints[parent]) if parent != "" else -1)
	_pivots.append(pivot)
	_bones.append(skeleton.find_bone(bone))


## After anything that moves the pivots.
func sync() -> void:
	for i in _pivots.size():
		var from := _hangs_from[i]
		_at[i] = _pivots[i].transform if from < 0 else _at[from] * _pivots[i].transform
		skeleton.set_bone_pose(_bones[i], _at[i])
