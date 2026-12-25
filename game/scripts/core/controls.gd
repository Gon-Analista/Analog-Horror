class_name Controls
extends RefCounted
## Input actions, created at startup (not in project.godot) so a settings
## menu can remap them later from one list.

const KEYS := {
	"move_forward": [KEY_W],
	"move_back": [KEY_S],
	"move_left": [KEY_A],
	"move_right": [KEY_D],
	"sprint": [KEY_SHIFT],
	"crouch": [KEY_C, KEY_CTRL],
	"jump": [KEY_SPACE],
	"drop_camera": [KEY_G],
	"push_to_talk": [KEY_V],
	"interact": [KEY_E],
	"flashlight": [KEY_F],
	"inventory": [KEY_TAB],
	"reload": [KEY_R],
	"restart": [KEY_R],
	"debug_overlay": [KEY_F3],
	"fullscreen": [KEY_F11],
}
const MOUSE := {
	"film": MOUSE_BUTTON_RIGHT,
	"flash": MOUSE_BUTTON_LEFT,
	"zoom": MOUSE_BUTTON_MIDDLE,  # all the way in, or back out
	"zoom_in": MOUSE_BUTTON_WHEEL_UP,
	"zoom_out": MOUSE_BUTTON_WHEEL_DOWN,
}


static func setup() -> void:
	for action: String in KEYS:
		if InputMap.has_action(action):
			continue
		InputMap.add_action(action)
		for key: Key in KEYS[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = key
			InputMap.action_add_event(action, ev)
	for action: String in MOUSE:
		if InputMap.has_action(action):
			continue
		InputMap.add_action(action)
		var mb := InputEventMouseButton.new()
		mb.button_index = MOUSE[action]
		InputMap.action_add_event(action, mb)
