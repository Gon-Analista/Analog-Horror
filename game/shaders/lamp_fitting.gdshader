shader_type spatial;
render_mode cull_disabled;

// A ceiling lamp of the house in one draw call (Level._lamp_fitting): the
// fitting is painted with the building's sheet, and the bulb or tube is
// marked with alpha 1 in the vertex colour; it glows with the lamp (FlickerLight sets
// `glow` on this instance), in the room's tone.

uniform sampler2D sheet : source_color, filter_nearest_mipmap;
instance uniform float glow = 0.0;
instance uniform vec3 tone : source_color = vec3(1.0, 0.72, 0.42);

void fragment() {
	float bulb = step(0.5, COLOR.a);
	vec4 paint = texture(sheet, UV);
	ALBEDO = mix(paint.rgb, COLOR.rgb, bulb);
	ROUGHNESS = mix(paint.a, 0.3, bulb);
	EMISSION = tone * glow * bulb;
}
