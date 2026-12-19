shader_type spatial;
render_mode cull_back, unshaded;

uniform vec4 deep_sky : source_color = vec4(0.08, 0.18, 0.34, 1.0);
uniform vec4 cloud_mid : source_color = vec4(0.28, 0.44, 0.64, 1.0);
uniform vec4 cloud_highlight : source_color = vec4(0.76, 0.84, 0.93, 1.0);
uniform float drift_speed = 0.015;
uniform float scale = 0.06;

varying vec3 world_pos;

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
        mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
        u.y
    );
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
    for (int i = 0; i < 5; i++) {
        v += a * noise(p);
        p = rot * p * 2.02;
        a *= 0.5;
    }
    return v;
}

void vertex() {
    world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
    vec2 uv1 = world_pos.xz * scale + vec2(TIME * drift_speed, TIME * drift_speed * 0.4);
    vec2 uv2 = world_pos.xz * (scale * 1.9) - vec2(TIME * drift_speed * 0.6, -TIME * drift_speed * 0.3);
    float clouds = fbm(uv1 + fbm(uv2) * 0.8);
    float radial = smoothstep(58.0, 16.0, length(world_pos.xz));

    vec3 col = mix(deep_sky.rgb, cloud_mid.rgb, smoothstep(0.28, 0.62, clouds));
    col = mix(col, cloud_highlight.rgb, smoothstep(0.60, 0.90, clouds));
    ALBEDO = mix(deep_sky.rgb * 0.85, col, radial);
}
