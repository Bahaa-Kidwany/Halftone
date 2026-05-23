#include "device_gl.h"

#include <algorithm>
#include <vector>

namespace {
template <typename T>
T load_proc(const char* name) {
#ifdef _WIN32
    PROC proc = wglGetProcAddress(name);
    const auto proc_val = reinterpret_cast<std::intptr_t>(proc);
    if (proc == nullptr || proc_val == 0x1 || proc_val == 0x2 || proc_val == 0x3 || proc_val == -1) {
        HMODULE mod = GetModuleHandleA("opengl32.dll");
        if (mod != nullptr) {
            proc = GetProcAddress(mod, name);
        }
    }
    return reinterpret_cast<T>(proc);
#else
    return nullptr;
#endif
}
}  // namespace

bool DeviceGl::initialize() {
    if (ready_) {
        return true;
    }
    glGenBuffers = load_proc<PFNGLGENBUFFERSPROC>("glGenBuffers");
    glBindBuffer = load_proc<PFNGLBINDBUFFERPROC>("glBindBuffer");
    glBufferData = load_proc<PFNGLBUFFERDATAPROC>("glBufferData");
    glBufferSubData = load_proc<PFNGLBUFFERSUBDATAPROC>("glBufferSubData");
    glDeleteBuffers = load_proc<PFNGLDELETEBUFFERSPROC>("glDeleteBuffers");
    glGenVertexArrays = load_proc<PFNGLGENVERTEXARRAYSPROC>("glGenVertexArrays");
    glBindVertexArray = load_proc<PFNGLBINDVERTEXARRAYPROC>("glBindVertexArray");
    glDeleteVertexArrays = load_proc<PFNGLDELETEVERTEXARRAYSPROC>("glDeleteVertexArrays");
    glVertexAttribPointer = load_proc<PFNGLVERTEXATTRIBPOINTERPROC>("glVertexAttribPointer");
    glEnableVertexAttribArray = load_proc<PFNGLENABLEVERTEXATTRIBARRAYPROC>("glEnableVertexAttribArray");
    glVertexAttribDivisor = load_proc<PFNGLVERTEXATTRIBDIVISORPROC>("glVertexAttribDivisor");
    glCreateShader = load_proc<PFNGLCREATESHADERPROC>("glCreateShader");
    glShaderSource = load_proc<PFNGLSHADERSOURCEPROC>("glShaderSource");
    glCompileShader = load_proc<PFNGLCOMPILESHADERPROC>("glCompileShader");
    glGetShaderiv = load_proc<PFNGLGETSHADERIVPROC>("glGetShaderiv");
    glGetShaderInfoLog = load_proc<PFNGLGETSHADERINFOLOGPROC>("glGetShaderInfoLog");
    glDeleteShader = load_proc<PFNGLDELETESHADERPROC>("glDeleteShader");
    glCreateProgram = load_proc<PFNGLCREATEPROGRAMPROC>("glCreateProgram");
    glAttachShader = load_proc<PFNGLATTACHSHADERPROC>("glAttachShader");
    glLinkProgram = load_proc<PFNGLLINKPROGRAMPROC>("glLinkProgram");
    glGetProgramiv = load_proc<PFNGLGETPROGRAMIVPROC>("glGetProgramiv");
    glGetProgramInfoLog = load_proc<PFNGLGETPROGRAMINFOLOGPROC>("glGetProgramInfoLog");
    glUseProgram = load_proc<PFNGLUSEPROGRAMPROC>("glUseProgram");
    glDeleteProgram = load_proc<PFNGLDELETEPROGRAMPROC>("glDeleteProgram");
    glGetUniformLocation = load_proc<PFNGLGETUNIFORMLOCATIONPROC>("glGetUniformLocation");
    glUniformMatrix4fv = load_proc<PFNGLUNIFORMMATRIX4FVPROC>("glUniformMatrix4fv");
    glUniform1f = load_proc<PFNGLUNIFORM1FPROC>("glUniform1f");
    glUniform1i = load_proc<PFNGLUNIFORM1IPROC>("glUniform1i");
    glUniform3f = load_proc<PFNGLUNIFORM3FPROC>("glUniform3f");
    glDrawArraysInstanced = load_proc<PFNGLDRAWARRAYSINSTANCEDPROC>("glDrawArraysInstanced");

    ready_ = glGenBuffers && glBindBuffer && glBufferData && glBufferSubData && glDeleteBuffers &&
             glGenVertexArrays && glBindVertexArray && glDeleteVertexArrays &&
             glVertexAttribPointer && glEnableVertexAttribArray && glVertexAttribDivisor &&
             glCreateShader && glShaderSource && glCompileShader && glGetShaderiv &&
             glGetShaderInfoLog && glDeleteShader &&
             glCreateProgram && glAttachShader && glLinkProgram && glGetProgramiv &&
             glGetProgramInfoLog && glUseProgram && glDeleteProgram && glGetUniformLocation &&
             glUniformMatrix4fv && glUniform1f && glUniform1i && glUniform3f &&
             glDrawArraysInstanced;
    return ready_;
}

void DeviceGl::shutdown() {
    ready_ = false;
}

GLuint DeviceGl::compile_program(const char* vs_src, const char* fs_src, std::string* error_out) {
    if (!initialize()) {
        if (error_out != nullptr) {
            *error_out = "OpenGL loader failed";
        }
        return 0;
    }
    GLuint vs = glCreateShader(GL_VERTEX_SHADER);
    GLuint fs = glCreateShader(GL_FRAGMENT_SHADER);
    if (vs == 0 || fs == 0) {
        if (error_out != nullptr) {
            *error_out = "glCreateShader failed";
        }
        if (vs != 0) {
            glDeleteShader(vs);
        }
        if (fs != 0) {
            glDeleteShader(fs);
        }
        return 0;
    }
    const GLchar* vs_arr[1] = {vs_src};
    const GLchar* fs_arr[1] = {fs_src};
    glShaderSource(vs, 1, vs_arr, nullptr);
    glShaderSource(fs, 1, fs_arr, nullptr);
    glCompileShader(vs);
    glCompileShader(fs);

    GLint ok_vs = 0;
    GLint ok_fs = 0;
    glGetShaderiv(vs, GL_COMPILE_STATUS, &ok_vs);
    glGetShaderiv(fs, GL_COMPILE_STATUS, &ok_fs);
    if (ok_vs == 0 || ok_fs == 0) {
        if (error_out != nullptr) {
            GLint log_len = 0;
            if (ok_vs == 0) {
                glGetShaderiv(vs, GL_INFO_LOG_LENGTH, &log_len);
                std::vector<char> buf(static_cast<std::size_t>(std::max(1, log_len)));
                glGetShaderInfoLog(vs, log_len, nullptr, buf.data());
                *error_out = std::string("VS compile error: ") + buf.data();
            } else {
                glGetShaderiv(fs, GL_INFO_LOG_LENGTH, &log_len);
                std::vector<char> buf(static_cast<std::size_t>(std::max(1, log_len)));
                glGetShaderInfoLog(fs, log_len, nullptr, buf.data());
                *error_out = std::string("FS compile error: ") + buf.data();
            }
        }
        glDeleteShader(vs);
        glDeleteShader(fs);
        return 0;
    }

    GLuint prog = glCreateProgram();
    glAttachShader(prog, vs);
    glAttachShader(prog, fs);
    glLinkProgram(prog);
    glDeleteShader(vs);
    glDeleteShader(fs);

    GLint linked = 0;
    glGetProgramiv(prog, GL_LINK_STATUS, &linked);
    if (linked == 0) {
        if (error_out != nullptr) {
            GLint log_len = 0;
            glGetProgramiv(prog, GL_INFO_LOG_LENGTH, &log_len);
            std::vector<char> buf(static_cast<std::size_t>(std::max(1, log_len)));
            glGetProgramInfoLog(prog, log_len, nullptr, buf.data());
            *error_out = std::string("Program link error: ") + buf.data();
        }
        glDeleteProgram(prog);
        return 0;
    }
    return prog;
}
