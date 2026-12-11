shader_type fog;

// The air of the evacuated house (a FogVolume over all of it, Level):
// slow wisps of dust and damp drifting through the rooms, and a thin mist
// lying on each floor. On its own it is barely there; what shows it is a
// light going through it (the flashlight, the moon at the windows, the
// pool under a lamp), so a beam is never a clean cone.

uniform sampler3D noise_tex : repeat_enable, filter_linear;
uniform float wisps = 0.035;      // density added by the thickest wisps
uniform float floor_mist = 0.018; // extra density at floor level
uniform float scale = 0.22;       // noise per metre: wisps of ~4 m
uniform vec3 drift = vec3(0.06, 0.012, 0.035);  // m/s, the house's draught
uniform float storey = 3.0;       // floor to floor (Level.FLOOR_H)
uniform vec3 tint : source_color = vec3(0.82, 0.78, 0.72);

void fog() {
	vec3 p = WORLD_POSITION;
	float big = texture(noise_tex, p * scale + drift * TIME * scale).r;
	float fine = texture(noise_tex, p * scale * 2.9 - drift * TIME * scale * 2.2).r;
	float w = (big * 0.7 + fine * 0.3) - 0.45;
	float h = mod(p.y + 0.05, storey);
	float mist = 1.0 - smoothstep(0.0, 0.7, h);
	DENSITY = max(w, -0.4) * wisps * 2.0 + floor_mist * mist * (0.6 + big * 0.8);
	ALBEDO = tint;
}
