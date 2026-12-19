shader_type spatial;
render_mode blend_mix, cull_back;

uniform float integrity = 1.0;
uniform vec4 base_color : source_color = vec4(0.54, 0.45, 0.34, 1.0);
uniform vec4 crack_color : source_color = vec4(1.0, 0.56, 0.18, 1.0);

varying vec3 local_pos;

float hash21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

vec2 hash22(vec2 p) {
	return vec2(
		hash21(p + vec2(13.7, 47.1)),
		hash21(p + vec2(79.3, 29.9))
	);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
		u.y
	);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		v += a * value_noise(p);
		p = p * 2.07 + vec2(17.1, 31.4);
		a *= 0.5;
	}
	return v;
}

// Returns vec2(edge_distance, cell_hash) for procedural fracture network
vec2 voronoi_cracks(vec2 p) {
	vec2 n = floor(p);
	vec2 f = fract(p);

	vec2 mr = vec2(0.0);
	vec2 mg = vec2(0.0);
	float md = 8.0;
	vec2 best_cell = n;

	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 g = vec2(float(i), float(j));
			vec2 o = hash22(n + g) * 0.78 + 0.11;
			vec2 r = g + o - f;
			float d = dot(r, r);
			if (d < md) {
				md = d;
				mr = r;
				mg = g;
				best_cell = n + g;
			}
		}
	}

	float edge_dist = 8.0;
	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 g = mg + vec2(float(i), float(j));
			vec2 o = hash22(n + g) * 0.78 + 0.11;
			vec2 r = g + o - f;
			if (dot(mr - r, mr - r) > 1e-5) {
				edge_dist = min(edge_dist, dot(0.5 * (mr + r), normalize(r - mr)));
			}
		}
	}

	return vec2(edge_dist, hash21(best_cell));
}

void vertex() {
	local_pos = VERTEX;
}

void fragment() {
	float integ = clamp(integrity, 0.0, 1.0);
	float damage = 1.0 - integ;

	// Use 3D-consistent coordinates so top and side faces share continuous fractures
	vec2 p = local_pos.xz * 2.6 + vec2(local_pos.y * 1.4, -local_pos.y * 1.1);
	float warp = (fbm(p * 2.2) - 0.5) * 0.34;
	vec2 v_primary = voronoi_cracks(p + vec2(warp, -warp));
	vec2 v_fine = voronoi_cracks(p * 2.35 + vec2(-warp * 1.3, warp * 1.1));

	float grain = fbm(p * 6.5);
	float edge_p = v_primary.x;
	float edge_f = v_fine.x;
	float cell_id = v_primary.y;

	// Progressive fracture propagation as integrity drops below 1.0
	float crack_width = mix(0.014, 0.135, pow(damage, 0.8));
	float secondary_width = mix(0.006, 0.075, smoothstep(0.15, 0.95, damage));

	float primary_vein = 1.0 - smoothstep(crack_width * 0.25, crack_width, edge_p);
	float secondary_vein = (1.0 - smoothstep(secondary_width * 0.25, secondary_width, edge_f)) * smoothstep(0.12, 0.65, damage);
	float vein_mask = clamp(max(primary_vein, secondary_vein * 0.85), 0.0, 1.0);

	// Dissolve chunks at low integrity with glowing ember rim
	float shard_order = clamp(cell_id * 0.62 + grain * 0.38, 0.0, 1.0);
	float dissolve_thresh = smoothstep(0.32, 1.0, damage) * 1.08;
	float dissolve_mask = smoothstep(dissolve_thresh - 0.06, dissolve_thresh + 0.04, shard_order);
	if (damage > 0.01 && dissolve_mask < 0.02) {
		discard;
	}

	float ember_rim = (1.0 - dissolve_mask) * step(0.02, dissolve_mask) + smoothstep(dissolve_thresh + 0.12, dissolve_thresh, shard_order) * smoothstep(0.28, 0.70, damage);
	float pulse = 0.86 + 0.14 * sin(TIME * 6.5 + cell_id * 18.0);

	// Albedo darkened slightly by surface grain & char along fracture veins
	vec3 stone_albedo = base_color.rgb * (0.88 + 0.24 * grain);
	vec3 charred = mix(stone_albedo, stone_albedo * 0.35, vein_mask * smoothstep(0.0, 0.5, damage));

	// Emission intensifies sharply as integrity drops below 1.0
	float glow_strength = smoothstep(0.0, 0.85, damage) * (0.8 + 3.2 * damage) * pulse;
	float crack_glow = max(vein_mask, ember_rim * 0.85) * glow_strength;

	ALBEDO = mix(charred, crack_color.rgb * 0.45, vein_mask * smoothstep(0.05, 0.8, damage));
	EMISSION = crack_color.rgb * crack_glow;
	ROUGHNESS = mix(0.84, 0.34, vein_mask * smoothstep(0.05, 0.8, damage));
	METALLIC = 0.05;
	ALPHA = base_color.a * dissolve_mask;
}
