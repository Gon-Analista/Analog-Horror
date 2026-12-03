shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_back, shadows_disabled;

// The next pass over every piece of La Presentadora: a ghost of her, the
// way a worn VHS doubles a figure, a little to one side, dark and
// scanlined; and bands of her torn sideways, the worse the signal the
// further. `amount` 0..1 (PresenterModel.set_signal). The tape runs at
// 15 frames a second here (stepped time).

uniform float amount = 0.2;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void vertex() {
	float t = floor(TIME * 15.0);
	vec4 view = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	// Bands of her, 15 cm high, torn sideways now and then.
	float band = floor(world.y / 0.15);
	float torn = step(1.0 - 0.45 * amount, hash(vec2(band, t)));
	float shift = 0.05 + 0.08 * amount + (hash(vec2(band * 1.3, t + 7.0)) - 0.5) * 0.7 * torn * amount;
	view.x += shift;
	VERTEX = (inverse(MODELVIEW_MATRIX) * view).xyz;
}

void fragment() {
	float line = step(0.5, fract(FRAGCOORD.y * 0.5));
	ALBEDO = vec3(0.06, 0.08, 0.09);
	ALPHA = (0.18 + 0.32 * amount) * (0.55 + 0.45 * line);
}
