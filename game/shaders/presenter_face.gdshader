shader_type spatial;
render_mode cull_back;

// La Presentadora's painted face as it reaches the screen at the end of a
// dying broadcast: the rows tear sideways, the dark of the eyes smears
// down the face like tracking gone wrong, the colours split, and now and
// then the whole face drops into snow for a frame. It shows a little in
// the dark (the greasepaint catches what light there is). `amount` 0..1
// (PresenterModel.set_signal); the tape runs at 15 frames a second here
// (stepped time), not smoothly.

uniform sampler2D face : source_color, filter_nearest_mipmap;
uniform sampler2D relief : hint_normal, filter_linear_mipmap;
uniform float amount = 0.2;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

vec4 face_at(vec2 uv) {
	return texture(face, clamp(uv, vec2(0.0), vec2(1.0)));
}

void fragment() {
	float t = floor(TIME * 15.0);
	vec2 uv = UV;
	// Rows torn sideways, a few at a time.
	float row = floor(uv.y * 32.0);
	float torn = step(1.0 - 0.35 * amount, hash(vec2(row * 0.37, t)));
	uv.x += (hash(vec2(row, t * 1.7)) - 0.5) * 0.3 * torn * amount;
	// The colours split.
	float ca = 0.012 + 0.04 * amount;
	vec4 c = face_at(uv);
	c.r = face_at(uv + vec2(ca, 0.0)).r;
	c.b = face_at(uv - vec2(ca, 0.0)).b;
	// The dark smears down: tracking dragging the black of the eyes.
	float drag = 0.0;
	for (int k = 1; k <= 6; k++) {
		vec4 above = face_at(uv - vec2(0.0, float(k) * 0.03 * amount));
		float dark = 1.0 - dot(above.rgb, vec3(0.33));
		drag = max(drag, step(0.85, dark) * above.a * (1.0 - float(k) / 7.0));
	}
	c.rgb = mix(c.rgb, vec3(0.02), drag * amount);
	// A frame of snow, now and then.
	float snow = step(1.0 - 0.12 * amount, hash(vec2(t, 3.1)));
	c.rgb = mix(c.rgb, vec3(hash(floor(UV * 48.0) + t)), snow * 0.85);
	// Scanlines.
	c.rgb *= 0.86 + 0.14 * step(0.5, fract(UV.y * 48.0));
	ALBEDO = c.rgb;
	EMISSION = c.rgb * (0.12 + 0.2 * amount);
	NORMAL_MAP = texture(relief, uv).rgb;
	ROUGHNESS = 0.6;
}
