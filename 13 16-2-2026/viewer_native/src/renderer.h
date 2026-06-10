#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "camera.h"
#include "device_gl.h"
#include "materials.h"
#include "mesh_upload.h"
#include "postfx.h"

struct RendererStats {
    bool ok = true;
    std::string error;
    std::string error_reason;
    std::size_t total_panels = 0;
    std::size_t total_holes = 0;
    std::size_t loaded_holes = 0;
    float fps = 0.0f;
    float frame_time_ms = 0.0f;
    float first_frame_ms = 0.0f;
    std::int32_t render_w_px = 0;
    std::int32_t render_h_px = 0;
    float dpr = 1.0f;
    std::int32_t aa_samples = 0;
    std::string backend_effective = "native";
    float anchor_cx = 0.0f;
    float anchor_cy = 0.0f;
    float anchor_cz = 0.0f;
    bool anchor_locked = false;
    float camera_pan_world_x = 0.0f;
    float camera_pan_world_y = 0.0f;
    std::int32_t layout_mode = 0;
    float spacing_m = 0.0f;
    float zoom_factor = 1.0f;
    float global_thickness_mm = 2.0f;
    float material_offset_mm = 0.0f;
    bool color_override_enabled = false;
    float color_override_r = 0.0f;
    float color_override_g = 0.0f;
    float color_override_b = 0.0f;
    std::string material_id = "aluminum";
    std::string gpu_vendor;
    std::string gpu_renderer;
    std::string gpu_version;
    bool hardware_accelerated = false;
    bool software_renderer_detected = false;
};

class Renderer {
public:
    Renderer();
    ~Renderer();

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
    void set_scene_anchor(
        float anchor_cx,
        float anchor_cy,
        float anchor_cz,
        float extent_w,
        float extent_h,
        float extent_d
    );
    std::size_t upload_next_chunk(std::size_t max_instances);
    void set_camera(float yaw_deg, float pitch_deg, float zoom, float pan_x, float pan_y);
    void set_camera_orbit(float yaw_deg, float pitch_deg, float distance, float pan_x, float pan_y);
    void set_camera_orbit_v2(
        float yaw_deg,
        float pitch_deg,
        float roll_deg,
        float distance,
        float pan_x,
        float pan_y
    );
    void set_camera_mode(std::int32_t mode);
    void set_camera_orbit_q(
        float qx,
        float qy,
        float qz,
        float qw,
        float distance,
        float pan_x,
        float pan_y
    );
    void set_panel_geometry_flat_v2(
        std::vector<float> panel_boxes_flat,
        std::vector<std::int32_t> panel_mat_ids_flat,
        std::vector<std::int32_t> panel_layout_rc_flat,
        float thickness_m
    );
    void set_zoom(float zoom_factor);
    void set_layout_mode(std::int32_t mode, float spacing_m);
    void set_material_preset(const std::string& material_id);
    void set_color_override(float r, float g, float b, bool enabled);
    void set_thickness_params(float global_mm, float material_offset_mm);
    RendererStats render_frame(std::int32_t width, std::int32_t height, std::int32_t mode_flags);
    RendererStats get_stats() const;

private:
    struct PanelVertex {
        float x;
        float y;
        float z;
        float nx;
        float ny;
        float nz;
        float mat_id;
        float row;
        float col;
    };

    struct HoleInstance {
        float cx;
        float cy;
        float cz;
        float size;
        float shape_id;
        float panel_id;
        float row;
        float col;
    };

    struct Mat4 {
        float v[16]{};
    };

    DeviceGl device_;
    CameraState camera_;
    MaterialState material_;
    MeshUploadState upload_;
    PostFxState postfx_;

    std::vector<float> panel_boxes_flat_;
    std::vector<std::int32_t> panel_mat_ids_;
    std::vector<float> hole_instances_flat_;
    std::vector<std::int32_t> panel_layout_rc_flat_;
    std::vector<PanelVertex> panel_vertices_;
    std::vector<HoleInstance> hole_instances_cpu_;
    float thickness_m_ = 0.002f;
    std::int32_t camera_mode_ = 0;  // 0=facade front, 1=orbit.
    std::int32_t layout_mode_ = 0;
    float spacing_m_ = 0.0f;
    bool scene_anchor_valid_ = false;
    float scene_anchor_cx_ = 0.0f;
    float scene_anchor_cy_ = 0.0f;
    float scene_anchor_cz_ = 0.0f;
    float scene_extent_w_ = 1.0f;
    float scene_extent_h_ = 1.0f;
    float scene_extent_d_ = 0.01f;
    float zoom_factor_ = 1.0f;
    float global_thickness_mm_ = 2.0f;
    float material_offset_mm_ = 0.0f;
    bool color_override_enabled_ = false;
    float color_override_r_ = 0.0f;
    float color_override_g_ = 0.0f;
    float color_override_b_ = 0.0f;
    RendererStats stats_;
    double scene_set_seconds_ = 0.0;
    bool first_frame_pending_ = true;
    double last_frame_seconds_ = 0.0;

    bool gl_initialized_ = false;
    bool scene_dirty_ = false;
    bool panel_only_dirty_ = false;
    bool holes_dirty_ = false;
    std::size_t holes_uploaded_gpu_ = 0;

    GLuint panel_prog_ = 0;
    GLuint hole_prog_ = 0;
    GLuint panel_vao_ = 0;
    GLuint panel_vbo_ = 0;
    GLuint hole_vao_ = 0;
    GLuint hole_quad_vbo_ = 0;
    GLuint hole_instance_vbo_ = 0;

    GLint u_panel_mvp_ = -1;
    GLint u_panel_spacing_ = -1;
    GLint u_panel_layout_mode_ = -1;
    GLint u_panel_base_color_ = -1;
    GLint u_panel_light_dir_ = -1;
    GLint u_panel_metallic_ = -1;
    GLint u_panel_roughness_ = -1;
    GLint u_panel_specular_ = -1;

    GLint u_hole_mvp_ = -1;
    GLint u_hole_spacing_ = -1;
    GLint u_hole_layout_mode_ = -1;
    GLint u_hole_fill_color_ = -1;
    GLint u_hole_rim_color_ = -1;
    GLint u_hole_core_color_ = -1;
    GLint u_hole_surface_z_ = -1;
    GLint u_hole_size_scale_ = -1;

    bool ensure_gl_resources();
    void release_gl_resources();
    void rebuild_scene_cpu_cache();
    void upload_panel_gpu();
    void upload_scene_gpu();
    void upload_hole_chunk_gpu(std::size_t target_loaded);
    void draw_scene(std::int32_t width, std::int32_t height);

    static Mat4 mat4_identity();
    static Mat4 mat4_mul(const Mat4& a, const Mat4& b);
    static Mat4 mat4_perspective(float fov_deg, float aspect, float z_near, float z_far);
    static Mat4 mat4_ortho(float left, float right, float bottom, float top, float z_near, float z_far);
    static Mat4 mat4_look_at(
        float eye_x,
        float eye_y,
        float eye_z,
        float at_x,
        float at_y,
        float at_z,
        float up_x,
        float up_y,
        float up_z
    );

    static void build_box_vertices(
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
    );
};
