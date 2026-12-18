shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_opaque;

// Calm open water for inspection of the local scenes. The game clock is
// the only time source. Reducing the high frequencies at grazing angles
// keeps distant highlights from flickering during the introductory flight.
uniform float seconds = 0.0;
uniform vec2 first = vec2(-8000.0);
uniform vec2 second = vec2(-8000.0);
uniform vec2 swimmer = vec2(-8000.0);
varying vec3 world;

void vertex() {
    world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec2 slope(vec2 p, vec2 k, float strength, float rate, float footprint) {
    float a = dot(k,p) + rate * seconds;
    float blend = 1.0 - smoothstep(0.6, 3.1, footprint * length(k));
    return normalize(k) * (cos(a) + 0.21 * sin(a * 2.0)) * strength * blend;
}

float ripple(vec2 p, float scale, float noise) {
    float r = length(p) / scale;
    float band = abs(fract(0.79*r - 0.53*seconds + noise) - 0.5);
    return (1.0 - smoothstep(0.01,0.12,band)) * smoothstep(0.08,0.5,r)
         * (1.0 - smoothstep(0.62, 2.28,r));
}

void fragment() {
    vec2 p = world.xz;
    float footprint = max(length(dFdx(p)),length(dFdy(p)));
    vec3 eye = normalize(CAMERA_POSITION_WORLD-world);
    vec2 n = slope(p,vec2(0.53,0.27),0.041,1.92,footprint);
    n += slope(p,vec2(-0.74,1.26),0.029,-3.05,footprint);
    n += slope(p,vec2(2.28,-1.47),0.048,4.11,footprint);
    n += slope(p,vec2(4.67,1.13),0.037,5.50,footprint);
    n += slope(p + 0.7*n,vec2(-2.39,8.43),0.023,7.19,footprint);
    n += slope(p,vec2(13.71,6.70),0.021,-9.66,footprint);
    vec3 normal = normalize(vec3(n.x, 1.0, n.y));
    float ndv = clamp(dot(eye,normal),0.0,1.0);
    float fresnel = 0.045 + 0.955 * pow(1.0-ndv,4.0);
    vec3 reflect_dir = reflect(-eye,normal);
    vec3 sky = mix(vec3(0.69,0.84,0.84),vec3(0.12,0.42,0.72),smoothstep(0.02,0.77,reflect_dir.y));
    float glint = pow(max(dot(reflect_dir,normalize(vec3(0.5,0.53,-0.65))),0.0),210.0);
    vec3 sea = mix(vec3(0.019,0.156,0.252), vec3(0.054,0.353,0.396),ndv + n.x*0.9);
    float foam = ripple(p-first,2.4,n.x) + ripple(p-second,2.4,n.y) + ripple(p-swimmer,0.59,n.y);
    vec3 color = mix(sea,sky,fresnel) + vec3(0.98,0.85,0.63)*glint*0.74;
    color = mix(color, vec3(0.69,0.89,0.85),clamp(foam*(0.39+n.x),0.0,0.7));
    color = mix(color,vec3(0.55,0.71,0.76),smoothstep(74.0,910.0,length(VERTEX)));
    ALBEDO = OUTPUT_IS_SRGB ? sqrt(color) : color;
}
