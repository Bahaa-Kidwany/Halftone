#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <Windows.h>
#endif

#include <GL/gl.h>

#ifndef APIENTRY
#define APIENTRY __stdcall
#endif
#ifndef APIENTRYP
#define APIENTRYP APIENTRY *
#endif

#ifndef GL_ARRAY_BUFFER
#define GL_ARRAY_BUFFER 0x8892
#endif
#ifndef GL_STATIC_DRAW
#define GL_STATIC_DRAW 0x88E4
#endif
#ifndef GL_DYNAMIC_DRAW
#define GL_DYNAMIC_DRAW 0x88E8
#endif
#ifndef GL_VERTEX_SHADER
#define GL_VERTEX_SHADER 0x8B31
#endif
#ifndef GL_FRAGMENT_SHADER
#define GL_FRAGMENT_SHADER 0x8B30
#endif
#ifndef GL_COMPILE_STATUS
#define GL_COMPILE_STATUS 0x8B81
#endif
#ifndef GL_LINK_STATUS
#define GL_LINK_STATUS 0x8B82
#endif
#ifndef GL_INFO_LOG_LENGTH
#define GL_INFO_LOG_LENGTH 0x8B84
#endif
#ifndef GL_FLOAT
#define GL_FLOAT 0x1406
#endif
#ifndef GL_MULTISAMPLE
#define GL_MULTISAMPLE 0x809D
#endif
#ifndef GL_SAMPLES
#define GL_SAMPLES 0x80A9
#endif

using GLchar = char;
using GLsizeiptr = ptrdiff_t;
using GLintptr = ptrdiff_t;

using PFNGLGENBUFFERSPROC = void(APIENTRYP)(GLsizei, GLuint*);
using PFNGLBINDBUFFERPROC = void(APIENTRYP)(GLenum, GLuint);
using PFNGLBUFFERDATAPROC = void(APIENTRYP)(GLenum, GLsizeiptr, const void*, GLenum);
using PFNGLBUFFERSUBDATAPROC = void(APIENTRYP)(GLenum, GLintptr, GLsizeiptr, const void*);
using PFNGLDELETEBUFFERSPROC = void(APIENTRYP)(GLsizei, const GLuint*);
using PFNGLGENVERTEXARRAYSPROC = void(APIENTRYP)(GLsizei, GLuint*);
using PFNGLBINDVERTEXARRAYPROC = void(APIENTRYP)(GLuint);
using PFNGLDELETEVERTEXARRAYSPROC = void(APIENTRYP)(GLsizei, const GLuint*);
using PFNGLVERTEXATTRIBPOINTERPROC = void(APIENTRYP)(GLuint, GLint, GLenum, GLboolean, GLsizei, const void*);
using PFNGLENABLEVERTEXATTRIBARRAYPROC = void(APIENTRYP)(GLuint);
using PFNGLVERTEXATTRIBDIVISORPROC = void(APIENTRYP)(GLuint, GLuint);
using PFNGLCREATESHADERPROC = GLuint(APIENTRYP)(GLenum);
using PFNGLSHADERSOURCEPROC = void(APIENTRYP)(GLuint, GLsizei, const GLchar* const*, const GLint*);
using PFNGLCOMPILESHADERPROC = void(APIENTRYP)(GLuint);
using PFNGLGETSHADERIVPROC = void(APIENTRYP)(GLuint, GLenum, GLint*);
using PFNGLGETSHADERINFOLOGPROC = void(APIENTRYP)(GLuint, GLsizei, GLsizei*, GLchar*);
using PFNGLDELETESHADERPROC = void(APIENTRYP)(GLuint);
using PFNGLCREATEPROGRAMPROC = GLuint(APIENTRYP)();
using PFNGLATTACHSHADERPROC = void(APIENTRYP)(GLuint, GLuint);
using PFNGLLINKPROGRAMPROC = void(APIENTRYP)(GLuint);
using PFNGLGETPROGRAMIVPROC = void(APIENTRYP)(GLuint, GLenum, GLint*);
using PFNGLGETPROGRAMINFOLOGPROC = void(APIENTRYP)(GLuint, GLsizei, GLsizei*, GLchar*);
using PFNGLUSEPROGRAMPROC = void(APIENTRYP)(GLuint);
using PFNGLDELETEPROGRAMPROC = void(APIENTRYP)(GLuint);
using PFNGLGETUNIFORMLOCATIONPROC = GLint(APIENTRYP)(GLuint, const GLchar*);
using PFNGLUNIFORMMATRIX4FVPROC = void(APIENTRYP)(GLint, GLsizei, GLboolean, const GLfloat*);
using PFNGLUNIFORM1FPROC = void(APIENTRYP)(GLint, GLfloat);
using PFNGLUNIFORM1IPROC = void(APIENTRYP)(GLint, GLint);
using PFNGLUNIFORM3FPROC = void(APIENTRYP)(GLint, GLfloat, GLfloat, GLfloat);
using PFNGLDRAWARRAYSINSTANCEDPROC = void(APIENTRYP)(GLenum, GLint, GLsizei, GLsizei);

class DeviceGl {
public:
    bool initialize();
    void shutdown();
    bool ready() const { return ready_; }
    const std::string& gpu_vendor() const { return gpu_vendor_; }
    const std::string& gpu_renderer() const { return gpu_renderer_; }
    const std::string& gpu_version() const { return gpu_version_; }
    const std::string& last_error() const { return last_error_; }
    const std::string& last_error_reason() const { return last_error_reason_; }
    int sample_count() const { return sample_count_; }
    bool hardware_accelerated() const { return hardware_accelerated_; }
    bool software_renderer_detected() const { return software_renderer_detected_; }

    GLuint compile_program(const char* vs_src, const char* fs_src, std::string* error_out);

    PFNGLGENBUFFERSPROC glGenBuffers = nullptr;
    PFNGLBINDBUFFERPROC glBindBuffer = nullptr;
    PFNGLBUFFERDATAPROC glBufferData = nullptr;
    PFNGLBUFFERSUBDATAPROC glBufferSubData = nullptr;
    PFNGLDELETEBUFFERSPROC glDeleteBuffers = nullptr;
    PFNGLGENVERTEXARRAYSPROC glGenVertexArrays = nullptr;
    PFNGLBINDVERTEXARRAYPROC glBindVertexArray = nullptr;
    PFNGLDELETEVERTEXARRAYSPROC glDeleteVertexArrays = nullptr;
    PFNGLVERTEXATTRIBPOINTERPROC glVertexAttribPointer = nullptr;
    PFNGLENABLEVERTEXATTRIBARRAYPROC glEnableVertexAttribArray = nullptr;
    PFNGLVERTEXATTRIBDIVISORPROC glVertexAttribDivisor = nullptr;
    PFNGLCREATESHADERPROC glCreateShader = nullptr;
    PFNGLSHADERSOURCEPROC glShaderSource = nullptr;
    PFNGLCOMPILESHADERPROC glCompileShader = nullptr;
    PFNGLGETSHADERIVPROC glGetShaderiv = nullptr;
    PFNGLGETSHADERINFOLOGPROC glGetShaderInfoLog = nullptr;
    PFNGLDELETESHADERPROC glDeleteShader = nullptr;
    PFNGLCREATEPROGRAMPROC glCreateProgram = nullptr;
    PFNGLATTACHSHADERPROC glAttachShader = nullptr;
    PFNGLLINKPROGRAMPROC glLinkProgram = nullptr;
    PFNGLGETPROGRAMIVPROC glGetProgramiv = nullptr;
    PFNGLGETPROGRAMINFOLOGPROC glGetProgramInfoLog = nullptr;
    PFNGLUSEPROGRAMPROC glUseProgram = nullptr;
    PFNGLDELETEPROGRAMPROC glDeleteProgram = nullptr;
    PFNGLGETUNIFORMLOCATIONPROC glGetUniformLocation = nullptr;
    PFNGLUNIFORMMATRIX4FVPROC glUniformMatrix4fv = nullptr;
    PFNGLUNIFORM1FPROC glUniform1f = nullptr;
    PFNGLUNIFORM1IPROC glUniform1i = nullptr;
    PFNGLUNIFORM3FPROC glUniform3f = nullptr;
    PFNGLDRAWARRAYSINSTANCEDPROC glDrawArraysInstanced = nullptr;

private:
    bool ready_ = false;
    std::string gpu_vendor_;
    std::string gpu_renderer_;
    std::string gpu_version_;
    std::string last_error_;
    std::string last_error_reason_;
    int sample_count_ = 0;
    bool hardware_accelerated_ = false;
    bool software_renderer_detected_ = false;
};
