#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "renderer.h"

class RendererV3 {
public:
    RendererV3() = default;
    ~RendererV3() = default;

    void set_scene_installation_v3(
        std::vector<float> panels_front_face_flat,
        std::vector<float> panels_returns_flat,
        std::vector<std::int32_t> panel_meta_flat,
        std::vector<float> perforation_instances_flat,
        float thickness_m
    );
    void set_scene_installation_v4(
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
    );

    void set_scene_flat(
        std::vector<float> panel_boxes_flat,
        std::vector<float> hole_instances_flat,
        float thickness_m,
        std::int32_t layout_mode
    );
    void set_scene_flat_v2(
        std::vector<float> panel_boxes_flat,
        std::vector<std::int32_t> panel_mat_ids_flat,
        std::vector<float> hole_instances_flat,
        std::vector<std::int32_t> panel_layout_rc_flat,
        float thickness_m,
        std::int32_t layout_mode
    );
    void set_panel_geometry_flat_v2(
        std::vector<float> panel_boxes_flat,
        std::vector<std::int32_t> panel_mat_ids_flat,
        std::vector<std::int32_t> panel_layout_rc_flat,
        float thickness_m
    );
    std::size_t upload_next_chunk(std::size_t max_instances);
    void set_camera(float yaw_deg, float pitch_deg, float zoom, float pan_x, float pan_y);
    void set_camera_orbit(float yaw_deg, float pitch_deg, float distance, float pan_x, float pan_y);
    void set_camera_orbit_v2(float yaw_deg, float pitch_deg, float roll_deg, float distance, float pan_x, float pan_y);
    void set_camera_mode(std::int32_t mode);
    void set_camera_orbit_q(float qx, float qy, float qz, float qw, float distance, float pan_x, float pan_y);
    void set_zoom(float zoom_factor);
    void set_layout_mode(std::int32_t mode, float spacing_m);
    void set_scene_anchor(
        float anchor_cx,
        float anchor_cy,
        float anchor_cz,
        float extent_w,
        float extent_h,
        float extent_d
    );
    void set_material_preset(const std::string& material_id);
    void set_color_override(float r, float g, float b, bool enabled);
    void set_thickness_params(float global_mm, float material_offset_mm);
    RendererStats render_frame(std::int32_t width, std::int32_t height, std::int32_t mode_flags);
    RendererStats get_stats() const;

private:
    Renderer core_;
};
