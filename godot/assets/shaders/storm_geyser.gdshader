shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;

uniform vec4 energy_color : source_color = vec4(0.18, 0.88, 1.0, 0.72);
uniform float speed = 1.6;

void fragment() {
    float wave = 0.55 + 0.45 * sin(UV.y * 16.0 - TIME * speed * 4.0 + UV.x * 6.2831);
    float vertical_fade = smoothstep(0.0, 0.25, UV.y) * smoothstep(1.0, 0.15, UV.y);
    float fresnel = pow(1.0 - abs(dot(NORMAL, VIEW)), 1.6);
    float intensity = (0.35 + 0.65 * fresnel) * wave * vertical_fade;
    ALBEDO = energy_color.rgb * intensity * 1.5;
    ALPHA = energy_color.a * intensity;
}
