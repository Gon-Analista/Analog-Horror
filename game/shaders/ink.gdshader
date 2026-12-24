shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;

// The ink that fills the Cara B: black, almost a mirror, moving slowly the
// way something thick does. Seen from under it, nothing.

uniform sampler2D ripples : hint_normal, filter_linear_mipmap, repeat_enable;

void fragment() {
	vec2 at = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xz;
	vec3 a = texture(ripples, at * 0.22 + vec2(TIME * 0.011, TIME * 0.007)).rgb;
	vec3 b = texture(ripples, at * 0.13 - vec2(TIME * 0.006, TIME * 0.013)).rgb;
	NORMAL_MAP = mix(a, b, 0.5);
	NORMAL_MAP_DEPTH = 1.6;
	ALBEDO = vec3(0.006, 0.006, 0.011);
	ROUGHNESS = 0.08;
	METALLIC = 0.0;
	SPECULAR = 0.75;
	if (!FRONT_FACING) {
		ALBEDO = vec3(0.0);
		SPECULAR = 0.0;
	}
}
