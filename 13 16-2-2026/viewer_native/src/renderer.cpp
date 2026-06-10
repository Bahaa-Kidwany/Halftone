#include "renderer.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstring>

namespace {
constexpr float kDegToRad = 0.01745329251F;

double now_seconds() {
    const auto now = std::chrono::steady_clock::now().time_since_epoch();
    return std::chrono::duration<double>(now).count();
}

float clampf(float v, float lo, float hi) {
    return std::max(lo, std::min(hi, v));
}

std::array<float, 3> material_rgb(const std::string& id) {
    if (id == "steel") {
        return {0.58F, 0.60F, 0.63F};
    }
    if (id == "galvanized_steel") {
        return {0.70F, 0.72F, 0.75F};
    }
    if (id == "stainless_steel") {
        return {0.79F, 0.81F, 0.84F};
    }
    if (id == "acp_white") {
        return {0.91F, 0.92F, 0.93F};
    }
    if (id == "acp_silver") {
        return {0.76F, 0.78F, 0.80F};
    }
    if (id == "acp_charcoal") {
        return {0.36F, 0.39F, 0.42F};
    }
    return {0.76F, 0.78F, 0.81F};  // aluminum
}

struct Vec3 {
    float x;
    float y;
    float z;
};

struct Quat {
    float x;
    float y;
    float z;
    float w;
};

Vec3 cross(const Vec3& a, const Vec3& b) {
    return {
        (a.y * b.z) - (a.z * b.y),
        (a.z * b.x) - (a.x * b.z),
        (a.x * b.y) - (a.y * b.x),
    };
}

float dot(const Vec3& a, const Vec3& b) {
    return (a.x * b.x) + (a.y * b.y) + (a.z * b.z);
}

Vec3 normalize(const Vec3& v) {
    const float l = std::sqrt((v.x * v.x) + (v.y * v.y) + (v.z * v.z));
    if (l <= 1e-6F) {
        return {0.0F, 1.0F, 0.0F};
    }
    return {v.x / l, v.y / l, v.z / l};
}

Vec3 rotate_around_axis(const Vec3& v, const Vec3& axis_norm, float angle_rad) {
    const float c = std::cos(angle_rad);
    const float s = std::sin(angle_rad);
    const Vec3 k = axis_norm;
    const Vec3 term1{v.x * c, v.y * c, v.z * c};
    const Vec3 k_cross_v = cross(k, v);
    const Vec3 term2{k_cross_v.x * s, k_cross_v.y * s, k_cross_v.z * s};
    const float k_dot_v = dot(k, v);
    const Vec3 term3{
        k.x * k_dot_v * (1.0F - c),
        k.y * k_dot_v * (1.0F - c),
        k.z * k_dot_v * (1.0F - c),
    };
    return {term1.x + term2.x + term3.x, term1.y + term2.y + term3.y, term1.z + term2.z + term3.z};
}

Quat quat_normalize(const Quat& q) {
    const float n = std::sqrt((q.x * q.x) + (q.y * q.y) + (q.z * q.z) + (q.w * q.w));
    if (n <= 1e-8F) {
        return {0.0F, 0.0F, 0.0F, 1.0F};
    }
    const float inv = 1.0F / n;
    return {q.x * inv, q.y * inv, q.z * inv, q.w * inv};
}

Quat quat_mul(const Quat& a, const Quat& b) {
    return {
        (a.w * b.x) + (a.x * b.w) + (a.y * b.z) - (a.z * b.y),
        (a.w * b.y) - (a.x * b.z) + (a.y * b.w) + (a.z * b.x),
        (a.w * b.z) + (a.x * b.y) - (a.y * b.x) + (a.z * b.w),
        (a.w * b.w) - (a.x * b.x) - (a.y * b.y) - (a.z * b.z),
    };
}

Quat quat_from_axis_angle(const Vec3& axis, float angle_rad) {
    Vec3 n_axis = normalize(axis);
    const float h = angle_rad * 0.5F;
    const float s = std::sin(h);
    return quat_normalize({n_axis.x * s, n_axis.y * s, n_axis.z * s, std::cos(h)});
}

Quat quat_from_ypr(float yaw_deg, float pitch_deg, float roll_deg) {
    const Quat qyaw = quat_from_axis_angle({0.0F, 1.0F, 0.0F}, yaw_deg * kDegToRad);
    const Quat qpitch = quat_from_axis_angle({1.0F, 0.0F, 0.0F}, pitch_deg * kDegToRad);
    const Quat qroll = quat_from_axis_angle({0.0F, 0.0F, 1.0F}, roll_deg * kDegToRad);
    return quat_normalize(quat_mul(qroll, quat_mul(qpitch, qyaw)));
}

Vec3 quat_rotate(const Quat& q, const Vec3& v) {
    const Vec3 qv{q.x, q.y, q.z};
    const Vec3 t = {
        2.0F * ((qv.y * v.z) - (qv.z * v.y)),
        2.0F * ((qv.z * v.x) - (qv.x * v.z)),
        2.0F * ((qv.x * v.y) - (qv.y * v.x)),
    };
    const Vec3 c = {
        (qv.y * t.z) - (qv.z * t.y),
        (qv.z * t.x) - (qv.x * t.z),
        (qv.x * t.y) - (qv.y * t.x),
    };
    return {
        v.x + (q.w * t.x) + c.x,
        v.y + (q.w * t.y) + c.y,
        v.z + (q.w * t.z) + c.z,
    };
}
}  // namespace

Renderer::Renderer() {
    stats_.ok = true;
    stats_.material_id = "aluminum";
    stats_.backend_effective = "native";
    stats_.hardware_accelerated = false;
    stats_.software_renderer_detected = false;
    camera_mode_ = 0;
    camera_.qx = 0.0F;
    camera_.qy = 0.0F;
    camera_.qz = 0.0F;
    camera_.qw = 1.0F;
    camera_.has_quaternion = true;
    last_frame_seconds_ = now_seconds();
}

Renderer::~Renderer() {
    release_gl_resources();
}

void Renderer::set_scene_flat(
    std::vector<float> panel_boxes_flat,
    std::vector<float> hole_instances_flat,
    float thickness_m,
    std::int32_t layout_mode
) {
    set_scene_flat_v2(
        std::move(panel_boxes_flat),
        {},
        std::move(hole_instances_flat),
        {},
        thickness_m,
        layout_mode
    );
}

void Renderer::set_scene_flat_v2(
    std::vector<float> panel_boxes_flat,
    std::vector<std::int32_t> panel_mat_ids_flat,
    std::vector<float> hole_instances_flat,
    std::vector<std::int32_t> panel_layout_rc_flat,
    float thickness_m,
    std::int32_t layout_mode
) {
    panel_boxes_flat_ = std::move(panel_boxes_flat);
    panel_mat_ids_ = std::move(panel_mat_ids_flat);
    hole_instances_flat_ = std::move(hole_instances_flat);
    panel_layout_rc_flat_ = std::move(panel_layout_rc_flat);
    thickness_m_ = std::max(0.0001F, thickness_m);
    layout_mode_ = layout_mode;
    scene_anchor_valid_ = false;
    stats_.anchor_locked = false;
    stats_.total_panels = panel_boxes_flat_.size() / 6U;
    stats_.total_holes = hole_instances_flat_.size() / 8U;
    upload_.total_holes = stats_.total_holes;
    upload_.loaded_holes = 0U;
    stats_.loaded_holes = 0U;
    stats_.first_frame_ms = 0.0F;
    stats_.layout_mode = layout_mode_;
    stats_.spacing_m = spacing_m_;
    first_frame_pending_ = true;
    scene_set_seconds_ = now_seconds();
    scene_dirty_ = true;
    panel_only_dirty_ = false;
    holes_dirty_ = true;
    holes_uploaded_gpu_ = 0U;
}

void Renderer::set_scene_anchor(
    float anchor_cx,
    float anchor_cy,
    float anchor_cz,
    float extent_w,
    float extent_h,
    float extent_d
) {
    scene_anchor_cx_ = anchor_cx;
    scene_anchor_cy_ = anchor_cy;
    scene_anchor_cz_ = anchor_cz;
    scene_extent_w_ = std::max(1e-6F, extent_w);
    scene_extent_h_ = std::max(1e-6F, extent_h);
    scene_extent_d_ = std::max(1e-6F, extent_d);
    scene_anchor_valid_ = true;
    stats_.anchor_cx = scene_anchor_cx_;
    stats_.anchor_cy = scene_anchor_cy_;
    stats_.anchor_cz = scene_anchor_cz_;
    stats_.anchor_locked = true;
}

std::size_t Renderer::upload_next_chunk(std::size_t max_instances) {
    const std::size_t uploaded = upload_.upload_next(max_instances);
    return uploaded;
}

void Renderer::set_camera(float yaw_deg, float pitch_deg, float zoom, float pan_x, float pan_y) {
    camera_.yaw_deg = yaw_deg;
    camera_.pitch_deg = pitch_deg;
    camera_.roll_deg = 0.0F;
    const Quat q = quat_from_ypr(yaw_deg, pitch_deg, 0.0F);
    camera_.qx = q.x;
    camera_.qy = q.y;
    camera_.qz = q.z;
    camera_.qw = q.w;
    camera_.has_quaternion = true;
    camera_.zoom = zoom;
    camera_.pan_x = pan_x;
    camera_.pan_y = pan_y;
    camera_mode_ = 1;
}

void Renderer::set_camera_orbit(float yaw_deg, float pitch_deg, float distance, float pan_x, float pan_y) {
    set_camera_orbit_v2(yaw_deg, pitch_deg, 0.0F, distance, pan_x, pan_y);
}

void Renderer::set_camera_orbit_v2(
    float yaw_deg,
    float pitch_deg,
    float roll_deg,
    float distance,
    float pan_x,
    float pan_y
) {
    camera_.yaw_deg = yaw_deg;
    camera_.pitch_deg = pitch_deg;
    camera_.roll_deg = roll_deg;
    const Quat q = quat_from_ypr(yaw_deg, pitch_deg, roll_deg);
    camera_.qx = q.x;
    camera_.qy = q.y;
    camera_.qz = q.z;
    camera_.qw = q.w;
    camera_.has_quaternion = true;
    camera_.zoom = distance;
    camera_.pan_x = pan_x;
    camera_.pan_y = pan_y;
    camera_mode_ = 1;
}

void Renderer::set_camera_mode(std::int32_t mode) {
    camera_mode_ = (mode == 0) ? 0 : 1;
}

void Renderer::set_camera_orbit_q(
    float qx,
    float qy,
    float qz,
    float qw,
    float distance,
    float pan_x,
    float pan_y
) {
    const Quat q = quat_normalize({qx, qy, qz, qw});
    camera_.qx = q.x;
    camera_.qy = q.y;
    camera_.qz = q.z;
    camera_.qw = q.w;
    camera_.has_quaternion = true;
    camera_.zoom = distance;
    camera_.pan_x = pan_x;
    camera_.pan_y = pan_y;
    camera_mode_ = 1;
}

void Renderer::set_panel_geometry_flat_v2(
    std::vector<float> panel_boxes_flat,
    std::vector<std::int32_t> panel_mat_ids_flat,
    std::vector<std::int32_t> panel_layout_rc_flat,
    float thickness_m
) {
    panel_boxes_flat_ = std::move(panel_boxes_flat);
    panel_mat_ids_ = std::move(panel_mat_ids_flat);
    panel_layout_rc_flat_ = std::move(panel_layout_rc_flat);
    thickness_m_ = std::max(0.0001F, thickness_m);
    stats_.total_panels = panel_boxes_flat_.size() / 6U;
    scene_dirty_ = true;
    panel_only_dirty_ = true;
    first_frame_pending_ = true;
    scene_set_seconds_ = now_seconds();
}

void Renderer::set_zoom(float zoom_factor) {
    zoom_factor_ = std::max(0.05F, zoom_factor);
    stats_.zoom_factor = zoom_factor_;
}

void Renderer::set_layout_mode(std::int32_t mode, float spacing_m) {
    layout_mode_ = mode;
    spacing_m_ = std::max(0.0F, spacing_m);
    stats_.layout_mode = layout_mode_;
    stats_.spacing_m = spacing_m_;
}

void Renderer::set_material_preset(const std::string& material_id) {
    material_.material_id = material_id.empty() ? std::string("aluminum") : material_id;
    if (material_.material_id == "steel") {
        material_.metallic = 0.88F;
        material_.roughness = 0.38F;
    } else if (material_.material_id == "galvanized_steel") {
        material_.metallic = 0.86F;
        material_.roughness = 0.34F;
    } else if (material_.material_id == "stainless_steel") {
        material_.metallic = 0.96F;
        material_.roughness = 0.21F;
    } else if (material_.material_id == "acp_white") {
        material_.metallic = 0.74F;
        material_.roughness = 0.42F;
    } else if (material_.material_id == "acp_silver") {
        material_.metallic = 0.78F;
        material_.roughness = 0.34F;
    } else if (material_.material_id == "acp_charcoal") {
        material_.metallic = 0.76F;
        material_.roughness = 0.44F;
    } else {
        material_.material_id = "aluminum";
        material_.metallic = 0.92F;
        material_.roughness = 0.25F;
    }
    stats_.material_id = material_.material_id;
}

void Renderer::set_color_override(float r, float g, float b, bool enabled) {
    color_override_enabled_ = enabled;
    color_override_r_ = clampf(r, 0.0F, 1.0F);
    color_override_g_ = clampf(g, 0.0F, 1.0F);
    color_override_b_ = clampf(b, 0.0F, 1.0F);
    stats_.color_override_enabled = color_override_enabled_;
    stats_.color_override_r = color_override_r_;
    stats_.color_override_g = color_override_g_;
    stats_.color_override_b = color_override_b_;
}

void Renderer::set_thickness_params(float global_mm, float material_offset_mm) {
    global_thickness_mm_ = std::max(0.1F, global_mm);
    material_offset_mm_ = material_offset_mm;
    stats_.global_thickness_mm = global_thickness_mm_;
    stats_.material_offset_mm = material_offset_mm_;
    scene_dirty_ = true;
}

RendererStats Renderer::render_frame(std::int32_t width, std::int32_t height, std::int32_t mode_flags) {
    (void)mode_flags;
    const double t0 = now_seconds();
    stats_.backend_effective = "native";
    stats_.error_reason.clear();
    stats_.render_w_px = width;
    stats_.render_h_px = height;
    stats_.dpr = 1.0F;
    if (width <= 0 || height <= 0) {
        stats_.ok = false;
        stats_.error = "invalid viewport";
        stats_.error_reason = "invalid_viewport";
        return stats_;
    }
    if (!ensure_gl_resources()) {
        stats_.ok = false;
        if (stats_.error.empty()) {
            stats_.error = "OpenGL resources unavailable";
        }
        return stats_;
    }
    if (scene_dirty_) {
        const bool was_panel_only = panel_only_dirty_;
        rebuild_scene_cpu_cache();
        if (was_panel_only) {
            upload_panel_gpu();
        } else {
            upload_scene_gpu();
        }
        scene_dirty_ = false;
        panel_only_dirty_ = false;
        if (!was_panel_only) {
            holes_dirty_ = true;
        }
    }
    const std::size_t target_loaded = std::min(upload_.loaded_holes, hole_instances_cpu_.size());
    if (target_loaded > holes_uploaded_gpu_) {
        upload_hole_chunk_gpu(target_loaded);
    }

    draw_scene(width, height);

    stats_.ok = true;
    stats_.error.clear();
    const double delta = std::max(1e-6, t0 - last_frame_seconds_);
    last_frame_seconds_ = t0;
    stats_.fps = static_cast<float>(1.0 / delta);
    if (stats_.fps > 240.0F) {
        stats_.fps = 240.0F;
    }
    if (first_frame_pending_) {
        first_frame_pending_ = false;
        stats_.first_frame_ms = static_cast<float>((now_seconds() - scene_set_seconds_) * 1000.0);
    }
    stats_.frame_time_ms = static_cast<float>((now_seconds() - t0) * 1000.0);
    stats_.loaded_holes = holes_uploaded_gpu_;
    stats_.total_holes = hole_instances_cpu_.size();
    stats_.total_panels = panel_boxes_flat_.size() / 6U;
    stats_.layout_mode = layout_mode_;
    stats_.spacing_m = spacing_m_;
    stats_.zoom_factor = zoom_factor_;
    stats_.camera_pan_world_x = camera_.pan_x;
    stats_.camera_pan_world_y = camera_.pan_y;
    stats_.material_id = material_.material_id;
    return stats_;
}

RendererStats Renderer::get_stats() const {
    return stats_;
}

bool Renderer::ensure_gl_resources() {
    if (gl_initialized_) {
        return true;
    }
    if (!device_.initialize()) {
        stats_.gpu_vendor = device_.gpu_vendor();
        stats_.gpu_renderer = device_.gpu_renderer();
        stats_.gpu_version = device_.gpu_version();
        stats_.hardware_accelerated = device_.hardware_accelerated();
        stats_.software_renderer_detected = device_.software_renderer_detected();
        stats_.aa_samples = device_.sample_count();
        stats_.error_reason = device_.last_error_reason();
        stats_.error = device_.last_error().empty()
            ? std::string("Failed to initialize OpenGL function loader.")
            : device_.last_error();
        return false;
    }
    stats_.gpu_vendor = device_.gpu_vendor();
    stats_.gpu_renderer = device_.gpu_renderer();
    stats_.gpu_version = device_.gpu_version();
    stats_.hardware_accelerated = device_.hardware_accelerated();
    stats_.software_renderer_detected = device_.software_renderer_detected();
    stats_.aa_samples = device_.sample_count();
    stats_.error.clear();
    stats_.error_reason.clear();

    static const char* panel_vs = R"(
        #version 330 core
        layout(location=0) in vec3 in_pos;
        layout(location=1) in vec3 in_nrm;
        layout(location=2) in float in_mat_id;
        layout(location=3) in vec2 in_row_col;
        uniform mat4 u_mvp;
        uniform float u_spacing;
        uniform int u_layout_mode;
        out vec3 v_nrm;
        out float v_mat_id;
        void main() {
            vec2 off = (u_layout_mode == 1) ? in_row_col * u_spacing : vec2(0.0);
            vec3 p = vec3(in_pos.xy + off, in_pos.z);
            gl_Position = u_mvp * vec4(p, 1.0);
            v_nrm = in_nrm;
            v_mat_id = in_mat_id;
        }
    )";

    static const char* panel_fs = R"(
        #version 330 core
        in vec3 v_nrm;
        in float v_mat_id;
        uniform vec3 u_base_color;
        uniform vec3 u_light_dir;
        uniform float u_metallic;
        uniform float u_roughness;
        uniform float u_specular;
        out vec4 frag_color;
        void main() {
            vec3 n = normalize(v_nrm);
            vec3 l = normalize(-u_light_dir);
            float ndotl = max(dot(n, l), 0.0);
            vec3 base = u_base_color;
            if (v_mat_id > 0.5) {
                base *= 0.85;
            }
            vec3 diffuse = base * (0.30 + ndotl * 0.70);
            float p = mix(18.0, 120.0, 1.0 - clamp(u_roughness, 0.0, 1.0));
            vec3 h = normalize(l + vec3(0.0, 0.0, 1.0));
            float s = pow(max(dot(n, h), 0.0), p) * u_specular;
            vec3 spec = vec3(s) * mix(0.35, 1.0, u_metallic);
            frag_color = vec4(diffuse + spec, 1.0);
        }
    )";

    static const char* hole_vs = R"(
        #version 330 core
        layout(location=0) in vec2 in_q;
        layout(location=1) in vec4 in_inst0; // cx, cy, cz, size
        layout(location=2) in vec4 in_inst1; // shape, panel, row, col
        uniform mat4 u_mvp;
        uniform float u_spacing;
        uniform int u_layout_mode;
        uniform float u_surface_z;
        uniform float u_size_scale;
        out vec2 v_uv;
        out float v_shape;
        void main() {
            vec2 off = (u_layout_mode == 1) ? in_inst1.zw * u_spacing : vec2(0.0);
            vec2 c = in_inst0.xy + off;
            float size = max(0.00001, in_inst0.w) * max(0.2, u_size_scale);
            vec2 local = in_q * size;
            vec3 p = vec3(c + local, u_surface_z);
            gl_Position = u_mvp * vec4(p, 1.0);
            v_uv = in_q;
            v_shape = in_inst1.x;
        }
    )";

    static const char* hole_fs = R"(
        #version 330 core
        in vec2 v_uv;
        in float v_shape;
        uniform vec3 u_fill_color;
        uniform vec3 u_rim_color;
        uniform vec3 u_core_color;
        out vec4 frag_color;
        float shape_sdf(vec2 uv, int shape) {
            float sdRegularPolygon(vec2 p, float radius, int sides, float rotation) {
                const float PI = 3.14159265359;
                float angle = atan(p.y, p.x) - rotation;
                float sector = 2.0 * PI / float(sides);
                return cos(floor(0.5 + angle / sector) * sector - angle) * length(p) - radius;
            }
            float sdSegment(vec2 p, vec2 a, vec2 b) {
                vec2 pa = p - a;
                vec2 ba = b - a;
                float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
                return length(pa - ba * h);
            }
            float sdStar(vec2 p) {
                const float PI = 3.14159265359;
                vec2 verts[10];
                for (int i = 0; i < 10; ++i) {
                    float radius = (i % 2 == 0) ? 0.5 : 0.225;
                    float angle = (-0.5 * PI) + (float(i) * PI / 5.0);
                    verts[i] = vec2(cos(angle), sin(angle)) * radius;
                }
                float minDist = 1e9;
                bool inside = false;
                for (int i = 0, j = 9; i < 10; j = i, ++i) {
                    minDist = min(minDist, sdSegment(p, verts[j], verts[i]));
                    bool crosses = ((verts[i].y > p.y) != (verts[j].y > p.y)) &&
                        (p.x < (verts[j].x - verts[i].x) * (p.y - verts[i].y) / ((verts[j].y - verts[i].y) + 1e-6) + verts[i].x);
                    if (crosses) inside = !inside;
                }
                return inside ? -minDist : minDist;
            }
            vec2 a = abs(uv);
            if (shape == 0) {
                return length(uv) - 0.5;
            }
            if (shape == 1) {
                return max(a.x, a.y) - 0.5;
            }
            if (shape == 2) {
                return (a.x + a.y) - 0.5;
            }
            if (shape == 3) {
                vec2 p = uv;
                p.y += 0.1666667;
                return max(abs(p.x) * 0.8660254 + p.y * 0.5, -p.y) - 0.288675;
            }
            if (shape == 4) {
                return sdRegularPolygon(uv, 0.5, 6, 0.5235987756);
            }
            if (shape == 5) {
                return sdStar(uv);
            }
            return length(uv) - 0.5;
        }
        void main() {
            int shape = int(v_shape + 0.5);
            float sdf = shape_sdf(v_uv, shape);
            float aa = max(fwidth(sdf), 0.0015);
            float alpha = clamp(0.5 - (sdf / aa), 0.0, 1.0);
            if (alpha <= 0.001) discard;
            float keep = clamp(-sdf, 0.0, 0.5);
            float rim = smoothstep(0.0, 0.06, keep);
            float core = smoothstep(0.08, 0.45, keep);
            vec3 color = mix(u_rim_color, u_fill_color, rim);
            color = mix(color, u_core_color, core * 0.28);
            frag_color = vec4(color, alpha);
        }
    )";

    std::string err;
    panel_prog_ = device_.compile_program(panel_vs, panel_fs, &err);
    if (panel_prog_ == 0) {
        stats_.error = err.empty() ? "Failed to compile panel shader." : err;
        return false;
    }
    hole_prog_ = device_.compile_program(hole_vs, hole_fs, &err);
    if (hole_prog_ == 0) {
        stats_.error = err.empty() ? "Failed to compile hole shader." : err;
        return false;
    }

    device_.glGenVertexArrays(1, &panel_vao_);
    device_.glGenBuffers(1, &panel_vbo_);
    device_.glBindVertexArray(panel_vao_);
    device_.glBindBuffer(GL_ARRAY_BUFFER, panel_vbo_);
    device_.glBufferData(GL_ARRAY_BUFFER, 0, nullptr, GL_STATIC_DRAW);
    const GLsizei panel_stride = static_cast<GLsizei>(sizeof(PanelVertex));
    device_.glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, panel_stride, reinterpret_cast<const void*>(0));
    device_.glEnableVertexAttribArray(0);
    device_.glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, panel_stride, reinterpret_cast<const void*>(3 * sizeof(float)));
    device_.glEnableVertexAttribArray(1);
    device_.glVertexAttribPointer(2, 1, GL_FLOAT, GL_FALSE, panel_stride, reinterpret_cast<const void*>(6 * sizeof(float)));
    device_.glEnableVertexAttribArray(2);
    device_.glVertexAttribPointer(3, 2, GL_FLOAT, GL_FALSE, panel_stride, reinterpret_cast<const void*>(7 * sizeof(float)));
    device_.glEnableVertexAttribArray(3);

    device_.glGenVertexArrays(1, &hole_vao_);
    device_.glGenBuffers(1, &hole_quad_vbo_);
    device_.glGenBuffers(1, &hole_instance_vbo_);
    device_.glBindVertexArray(hole_vao_);

    const std::array<float, 12> quad = {
        -0.5F, -0.5F, 0.5F, -0.5F, 0.5F, 0.5F,
        -0.5F, -0.5F, 0.5F, 0.5F, -0.5F, 0.5F,
    };
    device_.glBindBuffer(GL_ARRAY_BUFFER, hole_quad_vbo_);
    device_.glBufferData(
        GL_ARRAY_BUFFER,
        static_cast<GLsizeiptr>(sizeof(float) * quad.size()),
        quad.data(),
        GL_STATIC_DRAW
    );
    device_.glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 2 * sizeof(float), reinterpret_cast<const void*>(0));
    device_.glEnableVertexAttribArray(0);

    device_.glBindBuffer(GL_ARRAY_BUFFER, hole_instance_vbo_);
    device_.glBufferData(GL_ARRAY_BUFFER, 0, nullptr, GL_DYNAMIC_DRAW);
    const GLsizei hole_stride = static_cast<GLsizei>(sizeof(HoleInstance));
    device_.glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, hole_stride, reinterpret_cast<const void*>(0));
    device_.glEnableVertexAttribArray(1);
    device_.glVertexAttribDivisor(1, 1);
    device_.glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, hole_stride, reinterpret_cast<const void*>(4 * sizeof(float)));
    device_.glEnableVertexAttribArray(2);
    device_.glVertexAttribDivisor(2, 1);

    u_panel_mvp_ = device_.glGetUniformLocation(panel_prog_, "u_mvp");
    u_panel_spacing_ = device_.glGetUniformLocation(panel_prog_, "u_spacing");
    u_panel_layout_mode_ = device_.glGetUniformLocation(panel_prog_, "u_layout_mode");
    u_panel_base_color_ = device_.glGetUniformLocation(panel_prog_, "u_base_color");
    u_panel_light_dir_ = device_.glGetUniformLocation(panel_prog_, "u_light_dir");
    u_panel_metallic_ = device_.glGetUniformLocation(panel_prog_, "u_metallic");
    u_panel_roughness_ = device_.glGetUniformLocation(panel_prog_, "u_roughness");
    u_panel_specular_ = device_.glGetUniformLocation(panel_prog_, "u_specular");

    u_hole_mvp_ = device_.glGetUniformLocation(hole_prog_, "u_mvp");
    u_hole_spacing_ = device_.glGetUniformLocation(hole_prog_, "u_spacing");
    u_hole_layout_mode_ = device_.glGetUniformLocation(hole_prog_, "u_layout_mode");
    u_hole_fill_color_ = device_.glGetUniformLocation(hole_prog_, "u_fill_color");
    u_hole_rim_color_ = device_.glGetUniformLocation(hole_prog_, "u_rim_color");
    u_hole_core_color_ = device_.glGetUniformLocation(hole_prog_, "u_core_color");
    u_hole_surface_z_ = device_.glGetUniformLocation(hole_prog_, "u_surface_z");
    u_hole_size_scale_ = device_.glGetUniformLocation(hole_prog_, "u_size_scale");

    gl_initialized_ = true;
    stats_.aa_samples = device_.sample_count();
    return true;
}

void Renderer::release_gl_resources() {
    if (!gl_initialized_) {
        return;
    }
    if (panel_vbo_ != 0 && device_.glDeleteBuffers != nullptr) {
        device_.glDeleteBuffers(1, &panel_vbo_);
    }
    if (hole_quad_vbo_ != 0 && device_.glDeleteBuffers != nullptr) {
        device_.glDeleteBuffers(1, &hole_quad_vbo_);
    }
    if (hole_instance_vbo_ != 0 && device_.glDeleteBuffers != nullptr) {
        device_.glDeleteBuffers(1, &hole_instance_vbo_);
    }
    if (panel_vao_ != 0 && device_.glDeleteVertexArrays != nullptr) {
        device_.glDeleteVertexArrays(1, &panel_vao_);
    }
    if (hole_vao_ != 0 && device_.glDeleteVertexArrays != nullptr) {
        device_.glDeleteVertexArrays(1, &hole_vao_);
    }
    if (panel_prog_ != 0 && device_.glDeleteProgram != nullptr) {
        device_.glDeleteProgram(panel_prog_);
    }
    if (hole_prog_ != 0 && device_.glDeleteProgram != nullptr) {
        device_.glDeleteProgram(hole_prog_);
    }
    panel_prog_ = 0;
    hole_prog_ = 0;
    panel_vao_ = 0;
    panel_vbo_ = 0;
    hole_vao_ = 0;
    hole_quad_vbo_ = 0;
    hole_instance_vbo_ = 0;
    gl_initialized_ = false;
}

void Renderer::rebuild_scene_cpu_cache() {
    panel_vertices_.clear();
    hole_instances_cpu_.clear();
    panel_vertices_.reserve((panel_boxes_flat_.size() / 6U) * 36U);
    hole_instances_cpu_.reserve(hole_instances_flat_.size() / 8U);
    const float base_thickness_m = std::max(0.0001F, thickness_m_);
    const float target_thickness_m = std::max(
        0.0001F,
        (std::max(0.1F, global_thickness_mm_ + material_offset_mm_) / 1000.0F)
    );
    const float thickness_scale = target_thickness_m / base_thickness_m;

    const std::size_t panel_count = panel_boxes_flat_.size() / 6U;
    for (std::size_t i = 0; i < panel_count; ++i) {
        const std::size_t k = i * 6U;
        const float x0 = panel_boxes_flat_[k + 0U];
        const float y0 = panel_boxes_flat_[k + 1U];
        const float z0_raw = panel_boxes_flat_[k + 2U];
        const float x1 = panel_boxes_flat_[k + 3U];
        const float y1 = panel_boxes_flat_[k + 4U];
        const float z1 = panel_boxes_flat_[k + 5U];
        const float depth = std::max(1e-6F, z1 - z0_raw);
        const float z0 = z1 - (depth * thickness_scale);
        const float mat_id = (i < panel_mat_ids_.size()) ? static_cast<float>(panel_mat_ids_[i]) : 0.0F;
        float row = 0.0F;
        float col = 0.0F;
        if ((i * 2U + 1U) < panel_layout_rc_flat_.size()) {
            row = static_cast<float>(panel_layout_rc_flat_[i * 2U + 0U]);
            col = static_cast<float>(panel_layout_rc_flat_[i * 2U + 1U]);
        }
        build_box_vertices(panel_vertices_, x0, y0, z0, x1, y1, z1, mat_id, row, col);
    }

    const std::size_t hole_count = hole_instances_flat_.size() / 8U;
    for (std::size_t i = 0; i < hole_count; ++i) {
        const std::size_t k = i * 8U;
        HoleInstance hi{};
        hi.cx = hole_instances_flat_[k + 0U];
        hi.cy = hole_instances_flat_[k + 1U];
        hi.cz = hole_instances_flat_[k + 2U];
        hi.size = hole_instances_flat_[k + 3U];
        hi.shape_id = hole_instances_flat_[k + 4U];
        hi.panel_id = hole_instances_flat_[k + 5U];
        hi.row = hole_instances_flat_[k + 6U];
        hi.col = hole_instances_flat_[k + 7U];
        hole_instances_cpu_.push_back(hi);
    }
}

void Renderer::upload_panel_gpu() {
    device_.glBindBuffer(GL_ARRAY_BUFFER, panel_vbo_);
    if (!panel_vertices_.empty()) {
        device_.glBufferData(
            GL_ARRAY_BUFFER,
            static_cast<GLsizeiptr>(panel_vertices_.size() * sizeof(PanelVertex)),
            panel_vertices_.data(),
            GL_STATIC_DRAW
        );
    } else {
        device_.glBufferData(GL_ARRAY_BUFFER, 0, nullptr, GL_STATIC_DRAW);
    }
}

void Renderer::upload_scene_gpu() {
    upload_panel_gpu();

    device_.glBindBuffer(GL_ARRAY_BUFFER, hole_instance_vbo_);
    if (!hole_instances_cpu_.empty()) {
        device_.glBufferData(
            GL_ARRAY_BUFFER,
            static_cast<GLsizeiptr>(hole_instances_cpu_.size() * sizeof(HoleInstance)),
            nullptr,
            GL_DYNAMIC_DRAW
        );
    } else {
        device_.glBufferData(GL_ARRAY_BUFFER, 0, nullptr, GL_DYNAMIC_DRAW);
    }
    holes_uploaded_gpu_ = 0U;
}

void Renderer::upload_hole_chunk_gpu(std::size_t target_loaded) {
    if (target_loaded <= holes_uploaded_gpu_) {
        return;
    }
    if (hole_instances_cpu_.empty()) {
        holes_uploaded_gpu_ = 0U;
        return;
    }
    const std::size_t end = std::min(target_loaded, hole_instances_cpu_.size());
    const std::size_t count = end - holes_uploaded_gpu_;
    if (count == 0U) {
        return;
    }
    device_.glBindBuffer(GL_ARRAY_BUFFER, hole_instance_vbo_);
    device_.glBufferSubData(
        GL_ARRAY_BUFFER,
        static_cast<GLintptr>(holes_uploaded_gpu_ * sizeof(HoleInstance)),
        static_cast<GLsizeiptr>(count * sizeof(HoleInstance)),
        hole_instances_cpu_.data() + holes_uploaded_gpu_
    );
    holes_uploaded_gpu_ = end;
}

void Renderer::draw_scene(std::int32_t width, std::int32_t height) {
    glViewport(0, 0, width, height);
    glEnable(GL_MULTISAMPLE);
    glEnable(GL_DEPTH_TEST);
    glDisable(GL_CULL_FACE);
    glClearColor(0.95F, 0.97F, 0.99F, 1.0F);
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);

    float min_x = 0.0F;
    float min_y = 0.0F;
    float min_z = -0.01F;
    float max_x = 1.0F;
    float max_y = 1.0F;
    float max_z = 0.01F;
    if (!panel_boxes_flat_.empty()) {
        min_x = panel_boxes_flat_[0];
        min_y = panel_boxes_flat_[1];
        min_z = panel_boxes_flat_[2];
        max_x = panel_boxes_flat_[3];
        max_y = panel_boxes_flat_[4];
        max_z = panel_boxes_flat_[5];
        const std::size_t n = panel_boxes_flat_.size() / 6U;
        for (std::size_t i = 0; i < n; ++i) {
            const std::size_t k = i * 6U;
            min_x = std::min(min_x, panel_boxes_flat_[k + 0U]);
            min_y = std::min(min_y, panel_boxes_flat_[k + 1U]);
            min_z = std::min(min_z, panel_boxes_flat_[k + 2U]);
            max_x = std::max(max_x, panel_boxes_flat_[k + 3U]);
            max_y = std::max(max_y, panel_boxes_flat_[k + 4U]);
            max_z = std::max(max_z, panel_boxes_flat_[k + 5U]);
        }
    }
    float cx = (min_x + max_x) * 0.5F;
    float cy = (min_y + max_y) * 0.5F;
    float cz = (min_z + max_z) * 0.5F;
    float sx = std::max(0.01F, max_x - min_x);
    float sy = std::max(0.01F, max_y - min_y);
    if (scene_anchor_valid_) {
        cx = scene_anchor_cx_;
        cy = scene_anchor_cy_;
        cz = scene_anchor_cz_;
        sx = std::max(0.01F, scene_extent_w_);
        sy = std::max(0.01F, scene_extent_h_);
    }
    cx += camera_.pan_x;
    cy += camera_.pan_y;
    const float scene_span = std::max(sx, sy);
    const float aspect = (height > 0) ? static_cast<float>(width) / static_cast<float>(height) : 1.0F;

    Mat4 proj = mat4_identity();
    Mat4 view = mat4_identity();
    if (camera_mode_ == 0) {
        const float margin = 1.15F;
        const float scene_aspect = sx / std::max(0.01F, sy);
        float half_w = 0.5F * sx * margin;
        float half_h = 0.5F * sy * margin;
        if (aspect >= scene_aspect) {
            half_w = half_h * aspect;
        } else {
            half_h = half_w / std::max(0.1F, aspect);
        }
        const float zoom = std::max(0.05F, zoom_factor_);
        half_w /= zoom;
        half_h /= zoom;
        proj = mat4_ortho(-half_w, half_w, half_h, -half_h, -20.0F, 20.0F);
        view = mat4_look_at(cx, cy, 5.0F, cx, cy, cz, 0.0F, 1.0F, 0.0F);
    } else {
        proj = mat4_perspective(46.0F, std::max(0.1F, aspect), 0.01F, 200.0F);
        const float d = std::max(0.1F, camera_.zoom) * scene_span * 2.4F;
        Quat q{camera_.qx, camera_.qy, camera_.qz, camera_.qw};
        if (!camera_.has_quaternion) {
            q = quat_from_ypr(camera_.yaw_deg, camera_.pitch_deg, camera_.roll_deg);
        }
        q = quat_normalize(q);
        const Vec3 eye_off = quat_rotate(q, {0.0F, 0.0F, d});
        const Vec3 up = normalize(quat_rotate(q, {0.0F, 1.0F, 0.0F}));
        const float ex = cx + eye_off.x;
        const float ey = cy + eye_off.y;
        const float ez = cz + eye_off.z;
        const Vec3 eye{ex, ey, ez};
        const Vec3 target{cx, cy, cz};
        const Vec3 forward = normalize({target.x - eye.x, target.y - eye.y, target.z - eye.z});
        Vec3 safe_up = up;
        if (std::abs(dot(forward, safe_up)) > 0.995F) {
            safe_up = {0.0F, 0.0F, 1.0F};
        }
        view = mat4_look_at(ex, ey, ez, cx, cy, cz, safe_up.x, safe_up.y, safe_up.z);
    }
    const Mat4 mvp = mat4_mul(proj, view);

    auto rgb = material_rgb(material_.material_id);
    if (color_override_enabled_) {
        rgb[0] = (rgb[0] * 0.45F) + (color_override_r_ * 0.55F);
        rgb[1] = (rgb[1] * 0.45F) + (color_override_g_ * 0.55F);
        rgb[2] = (rgb[2] * 0.45F) + (color_override_b_ * 0.55F);
    }

    device_.glUseProgram(panel_prog_);
    device_.glUniformMatrix4fv(u_panel_mvp_, 1, GL_FALSE, mvp.v);
    device_.glUniform1f(u_panel_spacing_, spacing_m_);
    device_.glUniform1i(u_panel_layout_mode_, layout_mode_);
    device_.glUniform3f(u_panel_base_color_, rgb[0], rgb[1], rgb[2]);
    device_.glUniform3f(u_panel_light_dir_, -0.42F, 0.76F, 0.52F);
    device_.glUniform1f(u_panel_metallic_, material_.metallic);
    device_.glUniform1f(u_panel_roughness_, material_.roughness);
    device_.glUniform1f(u_panel_specular_, 0.58F);
    device_.glBindVertexArray(panel_vao_);
    glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(panel_vertices_.size()));

    if (holes_uploaded_gpu_ > 0U) {
        const float hole_depth_m = std::max(
            0.0002F,
            (std::max(0.1F, global_thickness_mm_ + material_offset_mm_) / 1000.0F)
        );
        const float bg_r = 0.95F;
        const float bg_g = 0.97F;
        const float bg_b = 0.99F;
        const float rim_r = 0.24F;
        const float rim_g = 0.30F;
        const float rim_b = 0.36F;
        const float core_r = 0.40F;
        const float core_g = 0.46F;
        const float core_b = 0.52F;

        glDepthMask(GL_FALSE);
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        device_.glUseProgram(hole_prog_);
        device_.glUniformMatrix4fv(u_hole_mvp_, 1, GL_FALSE, mvp.v);
        device_.glUniform1f(u_hole_spacing_, spacing_m_);
        device_.glUniform1i(u_hole_layout_mode_, layout_mode_);
        device_.glUniform3f(u_hole_rim_color_, rim_r, rim_g, rim_b);
        device_.glUniform3f(u_hole_core_color_, core_r, core_g, core_b);
        device_.glBindVertexArray(hole_vao_);

        // Front aperture
        device_.glUniform1f(u_hole_surface_z_, 0.00012F);
        device_.glUniform1f(u_hole_size_scale_, 1.0F);
        device_.glUniform3f(u_hole_fill_color_, bg_r, bg_g, bg_b);
        device_.glDrawArraysInstanced(GL_TRIANGLES, 0, 6, static_cast<GLsizei>(holes_uploaded_gpu_));

        // Back aperture
        device_.glUniform1f(u_hole_surface_z_, -(hole_depth_m + 0.00012F));
        device_.glUniform1f(u_hole_size_scale_, 1.0F);
        device_.glUniform3f(u_hole_fill_color_, bg_r * 0.985F, bg_g * 0.985F, bg_b * 0.985F);
        device_.glDrawArraysInstanced(GL_TRIANGLES, 0, 6, static_cast<GLsizei>(holes_uploaded_gpu_));

        // Mid-depth cavity tint for depth impression.
        device_.glUniform1f(u_hole_surface_z_, -(hole_depth_m * 0.5F));
        device_.glUniform1f(u_hole_size_scale_, 0.84F);
        device_.glUniform3f(u_hole_fill_color_, bg_r * 0.88F, bg_g * 0.88F, bg_b * 0.88F);
        device_.glDrawArraysInstanced(GL_TRIANGLES, 0, 6, static_cast<GLsizei>(holes_uploaded_gpu_));

        glDisable(GL_BLEND);
        glDepthMask(GL_TRUE);
    }

    device_.glBindVertexArray(0);
    device_.glUseProgram(0);
    GLint samples = 0;
    glGetIntegerv(GL_SAMPLES, &samples);
    stats_.aa_samples = std::max(0, static_cast<int>(samples));
    stats_.anchor_cx = scene_anchor_valid_ ? scene_anchor_cx_ : ((min_x + max_x) * 0.5F);
    stats_.anchor_cy = scene_anchor_valid_ ? scene_anchor_cy_ : ((min_y + max_y) * 0.5F);
    stats_.anchor_cz = scene_anchor_valid_ ? scene_anchor_cz_ : ((min_z + max_z) * 0.5F);
    stats_.anchor_locked = scene_anchor_valid_;
    stats_.camera_pan_world_x = camera_.pan_x;
    stats_.camera_pan_world_y = camera_.pan_y;
}

Renderer::Mat4 Renderer::mat4_identity() {
    Mat4 m{};
    m.v[0] = 1.0F;
    m.v[5] = 1.0F;
    m.v[10] = 1.0F;
    m.v[15] = 1.0F;
    return m;
}

Renderer::Mat4 Renderer::mat4_mul(const Mat4& a, const Mat4& b) {
    Mat4 m{};
    for (int c = 0; c < 4; ++c) {
        for (int r = 0; r < 4; ++r) {
            m.v[c * 4 + r] =
                a.v[0 * 4 + r] * b.v[c * 4 + 0] +
                a.v[1 * 4 + r] * b.v[c * 4 + 1] +
                a.v[2 * 4 + r] * b.v[c * 4 + 2] +
                a.v[3 * 4 + r] * b.v[c * 4 + 3];
        }
    }
    return m;
}

Renderer::Mat4 Renderer::mat4_perspective(float fov_deg, float aspect, float z_near, float z_far) {
    const float t = std::tan(fov_deg * 0.5F * 0.01745329251F);
    Mat4 m{};
    m.v[0] = 1.0F / (aspect * t);
    m.v[5] = 1.0F / t;
    m.v[10] = -(z_far + z_near) / (z_far - z_near);
    m.v[11] = -1.0F;
    m.v[14] = -(2.0F * z_far * z_near) / (z_far - z_near);
    return m;
}

Renderer::Mat4 Renderer::mat4_ortho(float left, float right, float bottom, float top, float z_near, float z_far) {
    Mat4 m = mat4_identity();
    m.v[0] = 2.0F / (right - left);
    m.v[5] = 2.0F / (top - bottom);
    m.v[10] = -2.0F / (z_far - z_near);
    m.v[12] = -(right + left) / (right - left);
    m.v[13] = -(top + bottom) / (top - bottom);
    m.v[14] = -(z_far + z_near) / (z_far - z_near);
    return m;
}

Renderer::Mat4 Renderer::mat4_look_at(
    float eye_x,
    float eye_y,
    float eye_z,
    float at_x,
    float at_y,
    float at_z,
    float up_x,
    float up_y,
    float up_z
) {
    const float fx = at_x - eye_x;
    const float fy = at_y - eye_y;
    const float fz = at_z - eye_z;
    const float fl = std::sqrt(fx * fx + fy * fy + fz * fz);
    const float fnx = fx / std::max(1e-6F, fl);
    const float fny = fy / std::max(1e-6F, fl);
    const float fnz = fz / std::max(1e-6F, fl);

    float sx = fny * up_z - fnz * up_y;
    float sy = fnz * up_x - fnx * up_z;
    float sz = fnx * up_y - fny * up_x;
    const float sl = std::sqrt(sx * sx + sy * sy + sz * sz);
    sx /= std::max(1e-6F, sl);
    sy /= std::max(1e-6F, sl);
    sz /= std::max(1e-6F, sl);

    const float ux = sy * fnz - sz * fny;
    const float uy = sz * fnx - sx * fnz;
    const float uz = sx * fny - sy * fnx;

    Mat4 m = mat4_identity();
    m.v[0] = sx;
    m.v[4] = sy;
    m.v[8] = sz;
    m.v[1] = ux;
    m.v[5] = uy;
    m.v[9] = uz;
    m.v[2] = -fnx;
    m.v[6] = -fny;
    m.v[10] = -fnz;
    m.v[12] = -(sx * eye_x + sy * eye_y + sz * eye_z);
    m.v[13] = -(ux * eye_x + uy * eye_y + uz * eye_z);
    m.v[14] = fnx * eye_x + fny * eye_y + fnz * eye_z;
    return m;
}

void Renderer::build_box_vertices(
    std::vector<PanelVertex>& out,
    float x0,
    float y0,
    float z0,
    float x1,
    float y1,
    float z1,
    float mat_id,
    float row,
    float col
) {
    const auto push = [&](float x, float y, float z, float nx, float ny, float nz) {
        out.push_back(PanelVertex{x, y, z, nx, ny, nz, mat_id, row, col});
    };
    // Top
    push(x0, y0, z1, 0, 0, 1); push(x1, y0, z1, 0, 0, 1); push(x1, y1, z1, 0, 0, 1);
    push(x0, y0, z1, 0, 0, 1); push(x1, y1, z1, 0, 0, 1); push(x0, y1, z1, 0, 0, 1);
    // Bottom
    push(x0, y1, z0, 0, 0, -1); push(x1, y1, z0, 0, 0, -1); push(x1, y0, z0, 0, 0, -1);
    push(x0, y1, z0, 0, 0, -1); push(x1, y0, z0, 0, 0, -1); push(x0, y0, z0, 0, 0, -1);
    // Left
    push(x0, y0, z0, -1, 0, 0); push(x0, y0, z1, -1, 0, 0); push(x0, y1, z1, -1, 0, 0);
    push(x0, y0, z0, -1, 0, 0); push(x0, y1, z1, -1, 0, 0); push(x0, y1, z0, -1, 0, 0);
    // Right
    push(x1, y0, z1, 1, 0, 0); push(x1, y0, z0, 1, 0, 0); push(x1, y1, z0, 1, 0, 0);
    push(x1, y0, z1, 1, 0, 0); push(x1, y1, z0, 1, 0, 0); push(x1, y1, z1, 1, 0, 0);
    // Front
    push(x0, y0, z1, 0, -1, 0); push(x0, y0, z0, 0, -1, 0); push(x1, y0, z0, 0, -1, 0);
    push(x0, y0, z1, 0, -1, 0); push(x1, y0, z0, 0, -1, 0); push(x1, y0, z1, 0, -1, 0);
    // Back
    push(x0, y1, z0, 0, 1, 0); push(x0, y1, z1, 0, 1, 0); push(x1, y1, z1, 0, 1, 0);
    push(x0, y1, z0, 0, 1, 0); push(x1, y1, z1, 0, 1, 0); push(x1, y1, z0, 0, 1, 0);
}
