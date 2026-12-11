shader_type spatial;
render_mode cull_disabled;

// A ceiling lamp of the house in one draw call (Level._lamp_fitting): the
// fitting's parts carry their colour in the vertex colour, and the bulb or
// tube is marked with alpha 1; it glows with the lamp (FlickerLight sets
// `glow` on this instance), in the room's tone.

instance uniform float glow = 0.0;
instance uniform vec3 tone : source_color = vec3(1.0, 0.72, 0.42);

void fragment() {
	float bulb = step(0.5, COLOR.a);
	ALBEDO = COLOR.rgb;
	METALLIC = 0.35 * (1.0 - bulb);
	ROUGHNESS = mix(0.4, 0.3, bulb);
	EMISSION = tone * glow * bulb;
}
