#pragma once

#include <cstdint>
#include <vector>

struct SceneFlatV3Converted {
    std::vector<float> panel_boxes_flat;
    std::vector<std::int32_t> panel_mat_ids_flat;
    std::vector<float> hole_instances_flat;
};

SceneFlatV3Converted convert_installation_scene_v3(
    const std::vector<float>& panels_front_face_flat,
    const std::vector<float>& panels_returns_flat,
    const std::vector<std::int32_t>& panel_meta_flat,
    const std::vector<float>& perforation_instances_flat
);
