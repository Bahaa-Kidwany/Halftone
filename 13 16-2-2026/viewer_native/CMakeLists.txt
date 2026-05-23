cmake_minimum_required(VERSION 3.18)
project(native_viewer LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(Python3 REQUIRED COMPONENTS Interpreter Development.Module)
find_package(pybind11 CONFIG REQUIRED)
find_package(OpenGL REQUIRED)

pybind11_add_module(
    native_viewer
    src/bindings.cpp
    src/renderer_v3.cpp
    src/geometry_v3.cpp
    src/camera_v3.cpp
    src/material_v3.cpp
    src/renderer.cpp
    src/device_gl.cpp
    src/camera.cpp
    src/materials.cpp
    src/mesh_upload.cpp
    src/postfx.cpp
)

target_include_directories(native_viewer PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(native_viewer PRIVATE OpenGL::GL)
target_compile_definitions(native_viewer PRIVATE NOMINMAX)
