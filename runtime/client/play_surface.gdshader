shader_type spatial;
render_mode unshaded, cull_disabled;

uniform sampler2D island : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D detail : source_color, filter_linear_mipmap, repeat_disable;

void fragment() {
    vec4 far_color = texture(island, UV);
    vec4 close_color = texture(detail, UV);
    float weight = 1.0 - smoothstep(100.0, 340.0, length(VERTEX));
    ALBEDO = mix(far_color.rgb, close_color.rgb, weight * close_color.a);
    ALPHA = far_color.a;
    ALPHA_SCISSOR_THRESHOLD = 0.3;
}
