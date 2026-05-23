#pragma once

struct CameraState {
    float yaw_deg = 0.0f;
    float pitch_deg = 0.0f;
    float roll_deg = 0.0f;
    float qx = 0.0f;
    float qy = 0.0f;
    float qz = 0.0f;
    float qw = 1.0f;
    bool has_quaternion = false;
    float zoom = 1.0f;
    float pan_x = 0.0f;
    float pan_y = 0.0f;
};
