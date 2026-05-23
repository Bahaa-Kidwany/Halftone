#include "geometry_v3.h"

#include <algorithm>
#include <cmath>

namespace {
float normalize_shape_id(float shape_id, float domain_id) {
    const int s = static_cast<int>(std::lround(shape_id));
    const int d = static_cast<int>(std::lround(domain_id));
    if (d == 2) {
        return 4.0f;  // mounting slot (obround-like)
    }
    if (d == 3) {
        return 5.0f;  // mounting tab/notch
    }
    if (s < 0 || s > 3) {
        return 0.0f;
    }
    return static_cast<float>(s);
}
}  // namespace

SceneFlatV3Converted convert_installation_scene_v3(
    const std::vector<float>& panels_front_face_flat,
    const std::vector<float>& panels_returns_flat,
    const std::vector<std::int32_t>& panel_meta_flat,
    const std::vector<float>& perforation_instances_flat
) {
    SceneFlatV3Converted out;
    if ((panels_front_face_flat.size() % 6U) != 0U || (panels_returns_flat.size() % 6U) != 0U) {
        return out;
    }
    if ((perforation_instances_flat.size() % 10U) != 0U) {
        return out;
    }
    out.panel_boxes_flat.reserve(panels_front_face_flat.size() + panels_returns_flat.size());
    out.panel_boxes_flat.insert(out.panel_boxes_flat.end(), panels_front_face_flat.begin(), panels_front_face_flat.end());
    out.panel_boxes_flat.insert(out.panel_boxes_flat.end(), panels_returns_flat.begin(), panels_returns_flat.end());

    const std::size_t front_count = panels_front_face_flat.size() / 6U;
    const std::size_t return_count = panels_returns_flat.size() / 6U;
    out.panel_mat_ids_flat.assign(front_count, 0);
    out.panel_mat_ids_flat.insert(out.panel_mat_ids_flat.end(), return_count, 1);

    const std::size_t perf_count = perforation_instances_flat.size() / 10U;
    out.hole_instances_flat.reserve(perf_count * 8U);
    for (std::size_t i = 0; i < perf_count; ++i) {
        const std::size_t k = i * 10U;
        const float cx = perforation_instances_flat[k + 0U];
        const float cy = perforation_instances_flat[k + 1U];
        const float cz = perforation_instances_flat[k + 2U];
        const float size = std::max(1e-6f, perforation_instances_flat[k + 3U]);
        const float shape_id = normalize_shape_id(
            perforation_instances_flat[k + 4U],
            perforation_instances_flat[k + 8U]
        );
        const float panel_id = perforation_instances_flat[k + 5U];
        const float row = perforation_instances_flat[k + 6U];
        const float col = perforation_instances_flat[k + 7U];
        out.hole_instances_flat.push_back(cx);
        out.hole_instances_flat.push_back(cy);
        out.hole_instances_flat.push_back(cz);
        out.hole_instances_flat.push_back(size);
        out.hole_instances_flat.push_back(shape_id);
        out.hole_instances_flat.push_back(panel_id);
        out.hole_instances_flat.push_back(row);
        out.hole_instances_flat.push_back(col);
    }
    (void)panel_meta_flat;
    return out;
}
