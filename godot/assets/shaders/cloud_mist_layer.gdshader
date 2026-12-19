shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, unshaded, fog_disabled;

uniform vec4 mist_cool : source_color = vec4(0.72, 0.85, 0.96, 1.0);
uniform vec4 mist_highlight : source_color = vec4(0.98, 0.99, 1.0, 1.0);
uniform float drift_speed = 0.032;
uniform float scale = 0.085;
uniform float max_alpha = 0.30;

varying vec3 world_pos;

float hash(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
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
    for (int i = 0; i < 4; i++) {
        v += a * noise(p);
        p = rot * p * 2.04;
        a *= 0.5;
    }
    return v;
}

void vertex() {
    world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
    vec2 xz = world_pos.xz;
    // Slight anisotropy along wind direction for streaky upper-altitude cloud wisps.
    vec2 wind_uv1 = vec2(xz.x * 0.85, xz.y * 1.35) * scale + vec2(TIME * drift_speed, TIME * drift_speed * 0.35);
    vec2 wind_uv2 = vec2(xz.x * 1.25, xz.y * 0.90) * (scale * 1.75) - vec2(TIME * drift_speed * 0.52, -TIME * drift_speed * 0.28);

    float warp = fbm(wind_uv2);
    float wisp_base = fbm(wind_uv1 + warp * 0.65);
    float wisp_detail = fbm(wind_uv2 * 1.35 + vec2(wisp_base * 0.5));

    float ribbon = smoothstep(0.42, 0.82, wisp_base) * smoothstep(0.30, 0.72, wisp_detail);
    float radial = smoothstep(54.0, 14.0, length(xz));

    ALBEDO = mix(mist_cool.rgb, mist_highlight.rgb, smoothstep(0.45, 0.85, wisp_base));
    ALPHA = clamp(ribbon * radial * clamp(max_alpha, 0.0, 0.28), 0.0, 0.28);
}
