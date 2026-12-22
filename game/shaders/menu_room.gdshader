shader_type canvas_item;

// The room of the main menu (tools/gen_menu_room.py): the picture with the
// TV off (TEXTURE, the tube cut out) plus what the TV lights, in the colour
// of what is on screen now. The colour is a dozen looks at the frame, once a
// vertex, so it costs nothing.

uniform sampler2D lit_tex : filter_linear;
uniform sampler2D show_tex : filter_linear;
uniform vec4 frame_uv = vec4(0.0, 0.0, 1.0, 1.0); // the frame on screen: position and size in show_tex
uniform float power = 1.0;

varying flat vec3 glow;

void vertex() {
	vec3 sum = vec3(0.0);
	for (int y = 0; y < 3; y++) {
		for (int x = 0; x < 4; x++) {
			vec2 at = (vec2(float(x), float(y)) + 0.5) / vec2(4.0, 3.0);
			sum += pow(textureLod(show_tex, frame_uv.xy + at * frame_uv.zw, 0.0).rgb, vec3(2.2));
		}
	}
	// A picture tube never goes quite dark, and its light is a little blue.
	glow = (sqrt(sum / 12.0) * 1.5 + 0.10) * vec3(0.92, 1.0, 1.14) * power;
}

void fragment() {
	vec4 off = texture(TEXTURE, UV);
	vec3 lit = texture(lit_tex, UV).rgb;
	// Light adds up in linear.
	vec3 c = pow(off.rgb, vec3(2.2)) + pow(lit, vec3(2.2)) * glow;
	COLOR = vec4(pow(c, vec3(1.0 / 2.2)), off.a);
}
