shader_type spatial;
render_mode cull_back, unshaded, fog_disabled;

uniform vec4 deep_sky : source_color = vec4(0.18, 0.39, 0.68, 1.0);
uniform vec4 cloud_mid : source_color = vec4(0.56, 0.73, 0.89, 1.0);
uniform vec4 cloud_highlight : source_color = vec4(0.95, 0.97, 1.0, 1.0);
uniform vec4 horizon_warm : source_color = vec4(0.88, 0.84, 0.78, 1.0);
uniform vec4 horizon_cool : source_color = vec4(0.32, 0.56, 0.82, 1.0);
uniform vec4 lightning_color : source_color = vec4(0.70, 0.92, 1.0, 1.0);
uniform float lightning_intensity = 0.55;
uniform float drift_speed = 0.015;
uniform float scale = 0.055;

varying vec3 world_pos;

float hash(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

vec2 hash2(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

vec2 grad(vec2 i) {
    float a = hash(i) * 6.28318530718;
    return vec2(cos(a), sin(a));
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);

    float d00 = dot(grad(i + vec2(0.0, 0.0)), f - vec2(0.0, 0.0));
    float d10 = dot(grad(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0));
    float d01 = dot(grad(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0));
    float d11 = dot(grad(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0));

    float n = mix(mix(d00, d10, u.x), mix(d01, d11, u.x), u.y);
    return clamp(0.5 + 0.5 * (n * 1.35), 0.0, 1.0);
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
    for (int i = 0; i < 6; i++) {
        v += a * noise(p);
        p = rot * p * 2.03;
        a *= 0.5;
    }
    return v;
}

float sheet_lightning(vec2 xz, float cloud_density) {
    vec2 storm_uv = xz * 0.036 + vec2(TIME * 0.004, -TIME * 0.0025);
    vec2 cell = floor(storm_uv);
    vec2 f = fract(storm_uv);

    float pocket_mask = smoothstep(0.62, 0.24, cloud_density);
    float total_flash = 0.0;

    // Evaluate a 2x2 neighborhood around the cell to avoid grid seams.
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 neighbor = cell + vec2(float(x), float(y));
            vec2 jitter = hash2(neighbor) * 0.6 + 0.2;
            vec2 delta = (vec2(float(x), float(y)) + jitter) - f;
            float dist2 = dot(delta, delta);
            float spatial_falloff = exp(-dist2 * 5.5);

            float cell_seed = hash(neighbor + vec2(5.1, 9.7));
            float t_scaled = TIME * 0.38 + cell_seed * 19.3;
            float slot = floor(t_scaled);
            float phase = fract(t_scaled);

            float gate = step(0.86, hash(vec2(slot, cell_seed * 47.0)));
            float primary_burst = pow(max(sin(phase * 3.14159265), 0.0), 14.0);
            float secondary_phase = clamp((phase - 0.16) * 1.35, 0.0, 1.0);
            float secondary_burst = pow(max(sin(secondary_phase * 3.14159265), 0.0), 18.0) * 0.42;

            total_flash += gate * (primary_burst + secondary_burst) * spatial_falloff;
        }
    }

    return clamp(total_flash, 0.0, 1.2) * (0.28 + 0.72 * pocket_mask);
}

void vertex() {
    world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
    vec2 xz = world_pos.xz;
    vec2 uv_deep = xz * (scale * 0.55) + vec2(TIME * drift_speed * 0.35, -TIME * drift_speed * 0.22);
    vec2 uv1 = xz * scale + vec2(TIME * drift_speed, TIME * drift_speed * 0.4);
    vec2 uv2 = xz * (scale * 1.95) - vec2(TIME * drift_speed * 0.65, -TIME * drift_speed * 0.32);

    float warp = fbm(uv2);
    float deep_billow = fbm(uv_deep + warp * 0.45);
    float clouds = fbm(uv1 + warp * 0.85);
    float combined = mix(deep_billow, clouds, 0.68);
    float crests = smoothstep(0.52, 0.82, clouds) * smoothstep(0.36, 0.74, deep_billow);

    float dist = length(xz);
    float radial = smoothstep(70.0, 16.0, dist);

    // Subtle warm sunward vs cool storm-shadow horizon tint.
    vec2 dir = dist > 0.001 ? xz / dist : vec2(0.0, 1.0);
    float sun_align = clamp(dot(dir, normalize(vec2(0.62, 0.78))) * 0.5 + 0.5, 0.0, 1.0);
    float horizon_band = smoothstep(14.0, 48.0, dist) * smoothstep(74.0, 38.0, dist);
    vec3 horizon_tint = mix(horizon_cool.rgb, horizon_warm.rgb, sun_align);

    vec3 col = mix(deep_sky.rgb, cloud_mid.rgb, smoothstep(0.28, 0.64, combined));
    col = mix(col, cloud_highlight.rgb, crests * 0.90);
    col = mix(col, horizon_tint, horizon_band * 0.32);

    float flash = sheet_lightning(xz, combined) * radial;
    col += lightning_color.rgb * flash * lightning_intensity;

    vec3 abyss_edge = mix(deep_sky.rgb * 0.78, horizon_tint * 0.55, 0.25);
    ALBEDO = mix(abyss_edge, col, radial);
}
