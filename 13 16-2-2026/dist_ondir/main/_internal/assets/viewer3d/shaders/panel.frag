#version 330 core

in vec3 v_normal;
in vec3 v_world_pos;

uniform vec3 u_base_color;
uniform vec3 u_light_dir;
uniform float u_metallic;
uniform float u_roughness;
uniform float u_specular;

out vec4 frag_color;

void main() {
    vec3 n = normalize(v_normal);
    vec3 l = normalize(-u_light_dir);
    float ndotl = max(dot(n, l), 0.0);
    vec3 diffuse = u_base_color * (0.25 + ndotl * 0.75);
    float spec_pow = mix(16.0, 128.0, 1.0 - clamp(u_roughness, 0.0, 1.0));
    vec3 view_dir = normalize(vec3(0.0, 0.0, 1.0));
    vec3 h = normalize(l + view_dir);
    float spec = pow(max(dot(n, h), 0.0), spec_pow) * u_specular;
    vec3 specular = vec3(spec) * mix(0.35, 1.0, u_metallic);
    frag_color = vec4(diffuse + specular, 1.0);
}
