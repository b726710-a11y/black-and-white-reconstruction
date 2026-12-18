shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;

uniform sampler2D cell : source_color, filter_linear, repeat_disable;
uniform vec2 extent;
uniform float angle;
uniform float opacity;

// Rotate each quad around the viewing axis, including the long, thin flare.
void vertex() {
    vec4 center = MODELVIEW_MATRIX * vec4(0., 0., 0., 1.);
    vec2 quad = extent * VERTEX.xy;
    vec2 axis = vec2(cos(angle), sin(angle));
    center.xy += axis * quad.x + vec2(-axis.y, axis.x) * quad.y;
    POSITION = PROJECTION_MATRIX * center;
}

void fragment() {
    vec4 ink = texture(cell, UV);
    ALBEDO = ink.rgb;
    ALPHA = opacity * ink.a;
}
