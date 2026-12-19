shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;

uniform float progress = 1.0;
uniform vec4 beam_color : source_color = vec4(0.45, 0.85, 1.0, 0.9);
uniform vec4 rune_color : source_color = vec4(0.95, 0.72, 0.28, 1.0);

float hash12(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float sd_segment(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
	return length(pa - ba * h);
}

// Procedural angular rune glyph inside cell uv in [-0.5, 0.5]^2
float rune_glyph(vec2 uv, float seed) {
	float d = 1.0;
	// Vertical spine
	d = min(d, sd_segment(uv, vec2(0.0, -0.34), vec2(0.0, 0.34)));
	float s1 = hash12(vec2(seed, 1.3));
	float s2 = hash12(vec2(seed, 7.9));
	float s3 = hash12(vec2(seed, 19.7));

	if (s1 > 0.35) {
		d = min(d, sd_segment(uv, vec2(0.0, -0.30), vec2(0.28, -0.06)));
	}
	if (s2 > 0.40) {
		d = min(d, sd_segment(uv, vec2(-0.26, 0.06), vec2(0.0, -0.14)));
	}
	if (s3 > 0.45) {
		d = min(d, sd_segment(uv, vec2(0.0, 0.08), vec2(0.26, 0.30)));
	} else {
		d = min(d, sd_segment(uv, vec2(-0.24, -0.22), vec2(0.24, 0.22)));
	}
	return smoothstep(0.085, 0.025, d);
}

void fragment() {
	float p = clamp(progress, 0.0, 1.0);
	float p_active = smoothstep(0.0, 0.05, p);

	// Soft vertical taper and Fresnel silhouette fade
	float vertical_fade = smoothstep(0.0, 0.16, UV.y) * smoothstep(1.0, 0.14, UV.y);
	float ndv = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float fresnel_rim = pow(clamp(1.0 - ndv, 0.0, 1.0), 1.45);
	float edge_soft = smoothstep(0.02, 0.26, ndv);
	float spatial_fade = vertical_fade * edge_soft * (0.45 + 0.75 * fresnel_rim);

	// Swirling double-helix vertical vortex
	float tau = 6.2831853;
	float theta = UV.x * tau;
	float swirl_speed = mix(1.6, 4.2, p);
	float phase = theta + UV.y * tau * 2.5 - TIME * swirl_speed;

	// Strand A and 180-deg counter-phased Strand B
	float s_a = abs(sin(phase * 0.5));
	float s_b = abs(cos(phase * 0.5));
	float width_boost = mix(14.0, 7.5, p);
	float helix_a = exp(-s_a * s_a * width_boost);
	float helix_b = exp(-s_b * s_b * width_boost);

	// Counter-rotating subtle energy mist ribbon
	float counter_phase = theta * 2.0 - UV.y * tau * 1.5 - TIME * (swirl_speed * 0.7);
	float mist_wave = 0.5 + 0.5 * sin(counter_phase);
	float double_helix = (helix_a + helix_b) * (0.75 + 0.55 * p) + mist_wave * 0.22 * p;

	// Rising rune bands intensifying with progress
	float band_scroll = UV.y * 5.0 - TIME * mix(0.55, 1.45, p);
	float band_id = floor(band_scroll);
	float band_fy = fract(band_scroll);
	float band_mask = smoothstep(0.16, 0.30, band_fy) * smoothstep(0.84, 0.70, band_fy);

	float seg_count = 10.0;
	float seg_u = fract(UV.x + band_id * 0.17 + TIME * 0.08 * ((mod(band_id, 2.0) * 2.0) - 1.0));
	float seg_id = floor(seg_u * seg_count);
	vec2 glyph_uv = vec2(fract(seg_u * seg_count) - 0.5, (band_fy - 0.5) * 1.35);
	float glyph = rune_glyph(glyph_uv, band_id * 31.0 + seg_id * 17.0);
	float rune_bands = glyph * band_mask * (0.30 + 1.25 * p);

	// Core energy ramp
	float beam_intensity = double_helix * mix(0.35, 1.35, p);
	vec3 col = beam_color.rgb * beam_intensity + rune_color.rgb * (rune_bands * 1.45 + (helix_a * helix_b) * 0.6 * p);
	float alpha = clamp((beam_intensity * beam_color.a + rune_bands * rune_color.a * 0.65) * spatial_fade * p_active, 0.0, 1.0);

	ALBEDO = col * spatial_fade * p_active;
	ALPHA = alpha;
}
