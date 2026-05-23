#include "renderer_v3.h"

#include "geometry_v3.h"

void RendererV3::set_scene_installation_v3(
    std::vector<float> panels_front_face_flat,
    std::vector<float> panels_returns_flat,
    std::vector<std::int32_t> panel_meta_flat,
    std::vector<float> perforation_instances_flat,
    float thickness_m
) {
    SceneFlatV3Converted converted = convert_installation_scene_v3(
        panels_front_face_flat,
        panels_returns_flat,
        panel_meta_flat,
        perforation_instances_flat
    );
    core_.set_scene_flat_v2(
        std::move(converted.panel_boxes_flat),
        std::move(converted.panel_mat_ids_flat),
        std::move(converted.hole_instances_flat),
        {},
        thickness_m,
        0
    );
}

void RendererV3::set_scene_installation_v4(
    std::vector<float> panels_front_face_flat,
    std::vector<float> panels_returns_flat,
    std::vector<std::int32_t> panel_meta_flat,
    std::vector<float> perforation_instances_flat,
    float thickness_m,
    float anchor_cx,
    float anchor_cy,
    float anchor_cz,
    float extent_w,
    float extent_h,
    float extent_d
) {
    set_scene_installation_v3(
        std::move(panels_front_face_flat),
        std::move(panels_returns_flat),
        std::move(panel_meta_flat),
        std::move(perforation_instances_flat),
        thickness_m
    );
    core_.set_scene_anchor(anchor_cx, anchor_cy, anchor_cz, extent_w, extent_h, extent_d);
}

void RendererV3::set_scene_flat(
    std::vector<float> panel_boxes_flat,
    std::vector<float> hole_instances_flat,
    float thickness_m,
    std::int32_t layout_mode
) {
    core_.set_scene_flat(std::move(panel_boxes_flat), std::move(hole_instances_flat), thickness_m, layout_mode);
}

void RendererV3::set_scene_flat_v2(
    std::vector<float> panel_boxes_flat,
    std::vector<std::int32_t> panel_mat_ids_flat,
    std::vector<float> hole_instances_flat,
    std::vector<std::int32_t> panel_layout_rc_flat,
    float thickness_m,
    std::int32_t layout_mode
) {
    core_.set_scene_flat_v2(
        std::move(panel_boxes_flat),
        std::move(panel_mat_ids_flat),
        std::move(hole_instances_flat),
        std::move(panel_layout_rc_flat),
        thickness_m,
        layout_mode
    );
}

void RendererV3::set_panel_geometry_flat_v2(
    std::vector<float> panel_boxes_flat,
    std::vector<std::int32_t> panel_mat_ids_flat,
    std::vector<std::int32_t> panel_layout_rc_flat,
    float thickness_m
) {
    core_.set_panel_geometry_flat_v2(
        std::move(panel_boxes_flat),
        std::move(panel_mat_ids_flat),
        std::move(panel_layout_rc_flat),
        thickness_m
    );
}

std::size_t RendererV3::upload_next_chunk(std::size_t max_instances) { return core_.upload_next_chunk(max_instances); }
void RendererV3::set_camera(float yaw_deg, float pitch_deg, float zoom, float pan_x, float pan_y) { core_.set_camera(yaw_deg, pitch_deg, zoom, pan_x, pan_y); }
void RendererV3::set_camera_orbit(float yaw_deg, float pitch_deg, float distance, float pan_x, float pan_y) { core_.set_camera_orbit(yaw_deg, pitch_deg, distance, pan_x, pan_y); }
void RendererV3::set_camera_orbit_v2(float yaw_deg, float pitch_deg, float roll_deg, float distance, float pan_x, float pan_y) { core_.set_camera_orbit_v2(yaw_deg, pitch_deg, roll_deg, distance, pan_x, pan_y); }
void RendererV3::set_camera_mode(std::int32_t mode) { core_.set_camera_mode(mode); }
void RendererV3::set_camera_orbit_q(float qx, float qy, float qz, float qw, float distance, float pan_x, float pan_y) { core_.set_camera_orbit_q(qx, qy, qz, qw, distance, pan_x, pan_y); }
void RendererV3::set_zoom(float zoom_factor) { core_.set_zoom(zoom_factor); }
void RendererV3::set_layout_mode(std::int32_t mode, float spacing_m) { core_.set_layout_mode(mode, spacing_m); }
void RendererV3::set_scene_anchor(
    float anchor_cx,
    float anchor_cy,
    float anchor_cz,
    float extent_w,
    float extent_h,
    float extent_d
) {
    core_.set_scene_anchor(anchor_cx, anchor_cy, anchor_cz, extent_w, extent_h, extent_d);
}
void RendererV3::set_material_preset(const std::string& material_id) { core_.set_material_preset(material_id); }
void RendererV3::set_color_override(float r, float g, float b, bool enabled) { core_.set_color_override(r, g, b, enabled); }
void RendererV3::set_thickness_params(float global_mm, float material_offset_mm) { core_.set_thickness_params(global_mm, material_offset_mm); }
RendererStats RendererV3::render_frame(std::int32_t width, std::int32_t height, std::int32_t mode_flags) { return core_.render_frame(width, height, mode_flags); }
RendererStats RendererV3::get_stats() const { return core_.get_stats(); }
