shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, unshaded;

uniform bool is_valid = true;
uniform vec4 valid_color : source_color = vec4(0.18, 0.96, 0.72, 0.56);
uniform vec4 invalid_color : source_color = vec4(1.0, 0.28, 0.22, 0.56);

void fragment() {
    float pulse = 0.82 + 0.18 * sin(TIME * 4.5);
    vec4 base = is_valid ? valid_color : invalid_color;
    ALBEDO = base.rgb * pulse;
    ALPHA = base.a * (0.9 + 0.1 * sin(TIME * 4.5));
}
