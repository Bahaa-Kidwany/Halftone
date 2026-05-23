#pragma once

#include <algorithm>
#include <cstddef>

struct MeshUploadState {
    std::size_t total_holes = 0;
    std::size_t loaded_holes = 0;

    std::size_t upload_next(std::size_t max_chunk) {
        if (loaded_holes >= total_holes) {
            return 0;
        }
        const std::size_t remaining = total_holes - loaded_holes;
        const std::size_t delta = std::min(remaining, std::max<std::size_t>(1U, max_chunk));
        loaded_holes += delta;
        return delta;
    }
};

