shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;

uniform vec4 arc_color : source_color = vec4(0.45, 0.92, 1.0, 1.0);
uniform float speed = 18.0;
uniform float intensity = 2.4;
uniform float flicker_seed = 0.0;

float hash1(float n) {
    return fract(sin(n) * 43758.5453123);
}

// Piecewise-linear jagged noise for sharp electric kinks along the bolt.
float jagged_noise(float x) {
    float i = floor(x);
    float f = fract(x);
    return mix(hash1(i), hash1(i + 1.0), f);
}

float bolt_profile(float u, float t, float seed_offset) {
    float n_coarse = jagged_noise(u * 8.0 - t * 0.65 + seed_offset) - 0.5;
    float n_mid = jagged_noise(u * 18.0 + floor(t * 2.2) * 3.17 + seed_offset * 1.7) - 0.5;
    float n_fine = jagged_noise(u * 38.0 - floor(t * 3.8) * 5.41 + seed_offset * 2.9) - 0.5;
    return n_coarse * 0.34 + n_mid * 0.18 + n_fine * 0.08;
}

void fragment() {
    float t = TIME * speed + flicker_seed * 17.13;

    // Taper jitter at both ends and fade at all ribbon borders to prevent quad clipping.
    float endpoint_pin = smoothstep(0.0, 0.14, UV.x) * smoothstep(1.0, 0.86, UV.x);
    float end_fade = smoothstep(0.0, 0.08, UV.x) * smoothstep(1.0, 0.92, UV.x);
    float width_fade = smoothstep(0.0, 0.14, UV.y) * smoothstep(1.0, 0.86, UV.y);

    // Primary electric bolt
    float offset_main = bolt_profile(UV.x, t, flicker_seed * 11.3) * endpoint_pin;
    float dist_main = abs((UV.y - 0.5) - offset_main);

    // Secondary thinner arc for forked crackle
    float offset_fork = bolt_profile(UV.x, t * 1.15, flicker_seed * 23.7 + 41.0) * endpoint_pin * 1.15;
    float dist_fork = abs((UV.y - 0.5) - offset_fork);

    float core = smoothstep(0.032, 0.0, dist_main) + exp(-dist_main * 54.0) * 0.85;
    float glow = exp(-dist_main * 13.0) * 0.72;
    float fork_glow = (exp(-dist_fork * 48.0) * 0.55 + exp(-dist_fork * 15.0) * 0.25) * endpoint_pin;

    // High-frequency voltage flicker
    float pulse = 0.72 + 0.28 * jagged_noise(t * 1.85 + flicker_seed * 9.1);
    float energy = (core + glow + fork_glow) * end_fade * width_fade * pulse * intensity;

    // White-hot center blending outward into arc_color
    vec3 bolt_rgb = mix(arc_color.rgb, vec3(0.95, 0.99, 1.0), clamp(core * 0.7, 0.0, 1.0));
    ALBEDO = bolt_rgb * energy;
    ALPHA = clamp(energy * arc_color.a, 0.0, 1.0);
}
