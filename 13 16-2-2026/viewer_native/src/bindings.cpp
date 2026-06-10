#include <algorithm>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <unordered_map>
#include <vector>

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "renderer_v3.h"

namespace py = pybind11;

#ifdef _WIN32
extern "C" {
__declspec(dllexport) unsigned long NvOptimusEnablement = 0x00000001;
__declspec(dllexport) int AmdPowerXpressRequestHighPerformance = 1;
}
#endif

namespace {
std::int64_t g_next_handle = 1;
std::unordered_map<std::int64_t, std::unique_ptr<RendererV3>> g_renderers;

RendererV3& get_renderer(std::int64_t handle) {
    auto it = g_renderers.find(handle);
    if (it == g_renderers.end() || !it->second) {
        throw std::runtime_error("invalid renderer handle");
    }
    return *(it->second);
}

std::vector<float> flatten_float_vector(const py::object& obj) {
    if (py::isinstance<py::buffer>(obj)) {
        py::buffer buf = py::reinterpret_borrow<py::buffer>(obj);
        py::buffer_info info = buf.request();
        if (info.ndim == 1 && info.itemsize == sizeof(float)) {
            const float* ptr = static_cast<const float*>(info.ptr);
            return std::vector<float>(ptr, ptr + info.size);
        }
    }
    py::sequence seq = py::reinterpret_borrow<py::sequence>(obj);
    std::vector<float> out;
    out.reserve(static_cast<std::size_t>(py::len(seq)));
    for (const auto& value : seq) {
        out.push_back(py::cast<float>(value));
    }
    return out;
}

std::vector<float> flatten_float_rows(const py::object& obj, std::size_t row_width) {
    py::sequence outer = py::reinterpret_borrow<py::sequence>(obj);
    if (py::len(outer) == 0) {
        return {};
    }
    py::handle first = outer[0];
    if (!py::isinstance<py::sequence>(first) || py::isinstance<py::str>(first)) {
        auto flat = flatten_float_vector(obj);
        if ((flat.size() % row_width) != 0U) {
            throw std::runtime_error("flat rows size mismatch");
        }
        return flat;
    }
    std::vector<float> out;
    out.reserve(static_cast<std::size_t>(py::len(outer)) * row_width);
    for (const auto& row_obj : outer) {
        py::sequence row = py::reinterpret_borrow<py::sequence>(row_obj);
        if (static_cast<std::size_t>(py::len(row)) != row_width) {
            throw std::runtime_error("row width mismatch");
        }
        for (const auto& value : row) {
            out.push_back(py::cast<float>(value));
        }
    }
    return out;
}

std::vector<std::int32_t> flatten_int_vector(const py::object& obj) {
    py::sequence seq = py::reinterpret_borrow<py::sequence>(obj);
    std::vector<std::int32_t> out;
    out.reserve(static_cast<std::size_t>(py::len(seq)));
    for (const auto& value : seq) {
        out.push_back(py::cast<std::int32_t>(value));
    }
    return out;
}
}  // namespace

PYBIND11_MODULE(native_viewer, m) {
    m.doc() = "Native Installation View renderer skeleton";

    m.def("create_renderer", []() -> std::int64_t {
        const std::int64_t handle = g_next_handle++;
        g_renderers.emplace(handle, std::make_unique<RendererV3>());
        return handle;
    });

    m.def("destroy_renderer", [](std::int64_t handle) { g_renderers.erase(handle); });

    m.def(
        "set_scene_flat",
        [](std::int64_t handle,
           const py::object& panel_boxes_flat,
           const py::object& hole_instances_flat,
           float thickness_m,
           std::int32_t layout_mode) {
            auto& renderer = get_renderer(handle);
            auto panels = flatten_float_vector(panel_boxes_flat);
            auto holes = flatten_float_vector(hole_instances_flat);
            if ((panels.size() % 6U) != 0U) {
                throw std::runtime_error("panel_boxes_flat length must be multiple of 6");
            }
            if ((holes.size() % 8U) != 0U) {
                throw std::runtime_error("hole_instances_flat length must be multiple of 8");
            }
            renderer.set_scene_flat(std::move(panels), std::move(holes), thickness_m, layout_mode);
        });

    m.def(
        "set_scene_flat_v2",
        [](std::int64_t handle,
           const py::object& panel_boxes_flat,
           const py::object& panel_mat_ids_flat,
           const py::object& hole_instances_flat,
           const py::object& panel_layout_rc_flat,
           float thickness_m,
           std::int32_t layout_mode) {
            auto& renderer = get_renderer(handle);
            auto panels = flatten_float_vector(panel_boxes_flat);
            auto panel_mat_ids = flatten_int_vector(panel_mat_ids_flat);
            auto holes = flatten_float_vector(hole_instances_flat);
            auto layout_rc = flatten_int_vector(panel_layout_rc_flat);
            if ((panels.size() % 6U) != 0U) {
                throw std::runtime_error("panel_boxes_flat length must be multiple of 6");
            }
            if (!panel_mat_ids.empty() && panel_mat_ids.size() != (panels.size() / 6U)) {
                throw std::runtime_error("panel_mat_ids_flat length must match panel_boxes count");
            }
            if ((holes.size() % 8U) != 0U) {
                throw std::runtime_error("hole_instances_flat length must be multiple of 8");
            }
            if (!layout_rc.empty() && (layout_rc.size() % 2U) != 0U) {
                throw std::runtime_error("panel_layout_rc_flat length must be multiple of 2");
            }
            renderer.set_scene_flat_v2(
                std::move(panels),
                std::move(panel_mat_ids),
                std::move(holes),
                std::move(layout_rc),
                thickness_m,
                layout_mode
            );
        });

    m.def(
        "set_scene_installation_v3",
        [](std::int64_t handle,
           const py::object& panels_front_face_flat,
           const py::object& panels_returns_flat,
           const py::object& panel_meta_flat,
           const py::object& perforation_instances_flat,
           float thickness_m) {
            auto& renderer = get_renderer(handle);
            auto front = flatten_float_vector(panels_front_face_flat);
            auto returns = flatten_float_vector(panels_returns_flat);
            auto panel_meta = flatten_int_vector(panel_meta_flat);
            auto perforations = flatten_float_vector(perforation_instances_flat);
            if ((front.size() % 6U) != 0U) {
                throw std::runtime_error("panels_front_face_flat length must be multiple of 6");
            }
            if ((returns.size() % 6U) != 0U) {
                throw std::runtime_error("panels_returns_flat length must be multiple of 6");
            }
            if (!panel_meta.empty() && (panel_meta.size() % 4U) != 0U) {
                throw std::runtime_error("panel_meta_flat length must be multiple of 4");
            }
            if ((perforations.size() % 10U) != 0U) {
                throw std::runtime_error("perforation_instances_flat length must be multiple of 10");
            }
            renderer.set_scene_installation_v3(
                std::move(front),
                std::move(returns),
                std::move(panel_meta),
                std::move(perforations),
                thickness_m
            );
        });

    m.def(
        "set_scene_installation_v4",
        [](std::int64_t handle,
           const py::object& panels_front_face_flat,
           const py::object& panels_returns_flat,
           const py::object& panel_meta_flat,
           const py::object& perforation_instances_flat,
           float thickness_m,
           float anchor_cx,
           float anchor_cy,
           float anchor_cz,
           float extent_w,
           float extent_h,
           float extent_d) {
            auto& renderer = get_renderer(handle);
            auto front = flatten_float_vector(panels_front_face_flat);
            auto returns = flatten_float_vector(panels_returns_flat);
            auto panel_meta = flatten_int_vector(panel_meta_flat);
            auto perforations = flatten_float_vector(perforation_instances_flat);
            if ((front.size() % 6U) != 0U) {
                throw std::runtime_error("panels_front_face_flat length must be multiple of 6");
            }
            if ((returns.size() % 6U) != 0U) {
                throw std::runtime_error("panels_returns_flat length must be multiple of 6");
            }
            if (!panel_meta.empty() && (panel_meta.size() % 4U) != 0U) {
                throw std::runtime_error("panel_meta_flat length must be multiple of 4");
            }
            if ((perforations.size() % 10U) != 0U) {
                throw std::runtime_error("perforation_instances_flat length must be multiple of 10");
            }
            renderer.set_scene_installation_v4(
                std::move(front),
                std::move(returns),
                std::move(panel_meta),
                std::move(perforations),
                thickness_m,
                anchor_cx,
                anchor_cy,
                anchor_cz,
                extent_w,
                extent_h,
                extent_d
            );
        });

    m.def(
        "set_scene",
        [](std::int64_t handle,
           const py::object& panel_boxes,
           const py::object& hole_instances,
           float thickness_m,
           std::int32_t layout_mode) {
            auto& renderer = get_renderer(handle);
            auto panels = flatten_float_rows(panel_boxes, 6U);
            auto holes = flatten_float_rows(hole_instances, 8U);
            renderer.set_scene_flat(std::move(panels), std::move(holes), thickness_m, layout_mode);
        });

    m.def("upload_next_chunk", [](std::int64_t handle, std::int32_t max_instances) -> std::int32_t {
        auto& renderer = get_renderer(handle);
        return static_cast<std::int32_t>(
            renderer.upload_next_chunk(static_cast<std::size_t>(std::max(1, max_instances)))
        );
    });

    m.def("set_camera", [](std::int64_t handle, float yaw, float pitch, float zoom, float pan_x, float pan_y) {
        auto& renderer = get_renderer(handle);
        renderer.set_camera(yaw, pitch, zoom, pan_x, pan_y);
    });

    m.def(
        "set_camera_orbit",
        [](std::int64_t handle, float yaw, float pitch, float distance, float pan_x, float pan_y) {
            auto& renderer = get_renderer(handle);
            renderer.set_camera_orbit(yaw, pitch, distance, pan_x, pan_y);
        }
    );

    m.def(
        "set_camera_orbit_v2",
        [](std::int64_t handle, float yaw, float pitch, float roll, float distance, float pan_x, float pan_y) {
            auto& renderer = get_renderer(handle);
            renderer.set_camera_orbit_v2(yaw, pitch, roll, distance, pan_x, pan_y);
        }
    );

    m.def("set_camera_mode", [](std::int64_t handle, std::int32_t mode) {
        auto& renderer = get_renderer(handle);
        renderer.set_camera_mode(mode);
    });

    m.def(
        "set_camera_orbit_q",
        [](std::int64_t handle, float qx, float qy, float qz, float qw, float distance, float pan_x, float pan_y) {
            auto& renderer = get_renderer(handle);
            renderer.set_camera_orbit_q(qx, qy, qz, qw, distance, pan_x, pan_y);
        }
    );

    m.def("set_zoom", [](std::int64_t handle, float zoom_factor) {
        auto& renderer = get_renderer(handle);
        renderer.set_zoom(zoom_factor);
    });

    m.def("set_layout_mode", [](std::int64_t handle, std::int32_t mode, float spacing_m) {
        auto& renderer = get_renderer(handle);
        renderer.set_layout_mode(mode, spacing_m);
    });
    m.def(
        "set_scene_anchor",
        [](std::int64_t handle,
           float anchor_cx,
           float anchor_cy,
           float anchor_cz,
           float extent_w,
           float extent_h,
           float extent_d) {
            auto& renderer = get_renderer(handle);
            renderer.set_scene_anchor(
                anchor_cx,
                anchor_cy,
                anchor_cz,
                extent_w,
                extent_h,
                extent_d
            );
        }
    );

    m.def("set_material_preset", [](std::int64_t handle, const std::string& material_id) {
        auto& renderer = get_renderer(handle);
        renderer.set_material_preset(material_id);
    });

    m.def("set_color_override", [](std::int64_t handle, float r, float g, float b, bool enabled) {
        auto& renderer = get_renderer(handle);
        renderer.set_color_override(r, g, b, enabled);
    });

    m.def("set_thickness_params", [](std::int64_t handle, float global_mm, float material_offset_mm) {
        auto& renderer = get_renderer(handle);
        renderer.set_thickness_params(global_mm, material_offset_mm);
    });

    m.def(
        "set_panel_geometry_flat_v2",
        [](std::int64_t handle,
           const py::object& panel_boxes_flat,
           const py::object& panel_mat_ids_flat,
           const py::object& panel_layout_rc_flat,
           float thickness_m) {
            auto& renderer = get_renderer(handle);
            auto panels = flatten_float_vector(panel_boxes_flat);
            auto panel_mat_ids = flatten_int_vector(panel_mat_ids_flat);
            auto layout_rc = flatten_int_vector(panel_layout_rc_flat);
            if ((panels.size() % 6U) != 0U) {
                throw std::runtime_error("panel_boxes_flat length must be multiple of 6");
            }
            if (!panel_mat_ids.empty() && panel_mat_ids.size() != (panels.size() / 6U)) {
                throw std::runtime_error("panel_mat_ids_flat length must match panel_boxes count");
            }
            if (!layout_rc.empty() && (layout_rc.size() % 2U) != 0U) {
                throw std::runtime_error("panel_layout_rc_flat length must be multiple of 2");
            }
            renderer.set_panel_geometry_flat_v2(
                std::move(panels),
                std::move(panel_mat_ids),
                std::move(layout_rc),
                thickness_m
            );
        }
    );

    m.def("render_frame", [](std::int64_t handle, std::int32_t width, std::int32_t height, std::int32_t mode_flags) {
        auto& renderer = get_renderer(handle);
        auto s = renderer.render_frame(width, height, mode_flags);
        py::dict out;
        out["ok"] = s.ok;
        out["error"] = s.error;
        out["error_reason"] = s.error_reason;
        out["total_panels"] = py::int_(static_cast<std::uint64_t>(s.total_panels));
        out["total_holes"] = py::int_(static_cast<std::uint64_t>(s.total_holes));
        out["loaded_holes"] = py::int_(static_cast<std::uint64_t>(s.loaded_holes));
        out["fps"] = s.fps;
        out["frame_time_ms"] = s.frame_time_ms;
        out["first_frame_ms"] = s.first_frame_ms;
        out["render_w_px"] = s.render_w_px;
        out["render_h_px"] = s.render_h_px;
        out["dpr"] = s.dpr;
        out["aa_samples"] = s.aa_samples;
        out["backend_effective"] = s.backend_effective;
        out["anchor_cx"] = s.anchor_cx;
        out["anchor_cy"] = s.anchor_cy;
        out["anchor_cz"] = s.anchor_cz;
        out["anchor_locked"] = s.anchor_locked;
        out["camera_pan_world_x"] = s.camera_pan_world_x;
        out["camera_pan_world_y"] = s.camera_pan_world_y;
        out["layout_mode"] = s.layout_mode;
        out["spacing_m"] = s.spacing_m;
        out["zoom_factor"] = s.zoom_factor;
        out["global_thickness_mm"] = s.global_thickness_mm;
        out["material_offset_mm"] = s.material_offset_mm;
        out["color_override_enabled"] = s.color_override_enabled;
        out["color_override_r"] = s.color_override_r;
        out["color_override_g"] = s.color_override_g;
        out["color_override_b"] = s.color_override_b;
        out["material_id"] = s.material_id;
        out["gpu_vendor"] = s.gpu_vendor;
        out["gpu_renderer"] = s.gpu_renderer;
        out["gpu_version"] = s.gpu_version;
        out["hardware_accelerated"] = s.hardware_accelerated;
        out["software_renderer_detected"] = s.software_renderer_detected;
        out["renderer_version"] = "installation_v1";
        return out;
    });

    m.def("get_stats", [](std::int64_t handle) {
        auto& renderer = get_renderer(handle);
        auto s = renderer.get_stats();
        py::dict out;
        out["ok"] = s.ok;
        out["error"] = s.error;
        out["error_reason"] = s.error_reason;
        out["total_panels"] = py::int_(static_cast<std::uint64_t>(s.total_panels));
        out["total_holes"] = py::int_(static_cast<std::uint64_t>(s.total_holes));
        out["loaded_holes"] = py::int_(static_cast<std::uint64_t>(s.loaded_holes));
        out["fps"] = s.fps;
        out["frame_time_ms"] = s.frame_time_ms;
        out["first_frame_ms"] = s.first_frame_ms;
        out["render_w_px"] = s.render_w_px;
        out["render_h_px"] = s.render_h_px;
        out["dpr"] = s.dpr;
        out["aa_samples"] = s.aa_samples;
        out["backend_effective"] = s.backend_effective;
        out["anchor_cx"] = s.anchor_cx;
        out["anchor_cy"] = s.anchor_cy;
        out["anchor_cz"] = s.anchor_cz;
        out["anchor_locked"] = s.anchor_locked;
        out["camera_pan_world_x"] = s.camera_pan_world_x;
        out["camera_pan_world_y"] = s.camera_pan_world_y;
        out["layout_mode"] = s.layout_mode;
        out["spacing_m"] = s.spacing_m;
        out["zoom_factor"] = s.zoom_factor;
        out["global_thickness_mm"] = s.global_thickness_mm;
        out["material_offset_mm"] = s.material_offset_mm;
        out["color_override_enabled"] = s.color_override_enabled;
        out["color_override_r"] = s.color_override_r;
        out["color_override_g"] = s.color_override_g;
        out["color_override_b"] = s.color_override_b;
        out["material_id"] = s.material_id;
        out["gpu_vendor"] = s.gpu_vendor;
        out["gpu_renderer"] = s.gpu_renderer;
        out["gpu_version"] = s.gpu_version;
        out["hardware_accelerated"] = s.hardware_accelerated;
        out["software_renderer_detected"] = s.software_renderer_detected;
        out["renderer_version"] = "installation_v1";
        return out;
    });
}
