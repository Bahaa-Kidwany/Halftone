#include "device_gl.h"

#include <algorithm>
#include <cctype>
#include <sstream>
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

std::string to_lower_copy(const std::string& value) {
    std::string out = value;
    std::transform(out.begin(), out.end(), out.begin(), [](unsigned char ch) {
        return static_cast<char>(std::tolower(ch));
    });
    return out;
}

std::string gl_string(GLenum name) {
    const GLubyte* ptr = glGetString(name);
    if (ptr == nullptr) {
        return {};
    }
    return std::string(reinterpret_cast<const char*>(ptr));
}

bool is_software_gl(const std::string& vendor, const std::string& renderer) {
    const std::string vendor_lower = to_lower_copy(vendor);
    const std::string renderer_lower = to_lower_copy(renderer);
    return renderer_lower.find("gdi generic") != std::string::npos ||
           renderer_lower.find("llvmpipe") != std::string::npos ||
           renderer_lower.find("softpipe") != std::string::npos ||
           renderer_lower.find("software") != std::string::npos ||
           renderer_lower.find("basic render driver") != std::string::npos ||
           vendor_lower.find("mesa/x.org") != std::string::npos ||
           (vendor_lower.find("microsoft") != std::string::npos &&
            renderer_lower.find("opengl") != std::string::npos);
}

bool parse_gl_version(const std::string& version_text, int* major_out, int* minor_out) {
    if (major_out == nullptr || minor_out == nullptr) {
        return false;
    }
    std::istringstream stream(version_text);
    int major = 0;
    int minor = 0;
    char dot = 0;
    if (!(stream >> major >> dot >> minor) || dot != '.') {
        return false;
    }
    *major_out = major;
    *minor_out = minor;
    return true;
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
    if (!ready_) {
        last_error_reason_ = "context_init_failed";
        last_error_ = "OpenGL function loader failed";
        return false;
    }

    gpu_vendor_ = gl_string(GL_VENDOR);
    gpu_renderer_ = gl_string(GL_RENDERER);
    gpu_version_ = gl_string(GL_VERSION);
    software_renderer_detected_ = is_software_gl(gpu_vendor_, gpu_renderer_);
    hardware_accelerated_ = !software_renderer_detected_;

    GLint samples = 0;
    glGetIntegerv(GL_SAMPLES, &samples);
    sample_count_ = static_cast<int>(std::max(0, samples));

    int major = 0;
    int minor = 0;
    if (!parse_gl_version(gpu_version_, &major, &minor)) {
        last_error_reason_ = "driver_incompatible";
        last_error_ = "Unable to parse OpenGL version";
        ready_ = false;
        return false;
    }
    if (major < 3 || (major == 3 && minor < 3)) {
        last_error_reason_ = "driver_incompatible";
        last_error_ = "OpenGL 3.3 or newer is required";
        ready_ = false;
        return false;
    }
    if (software_renderer_detected_) {
        last_error_reason_ = "software_gl_detected";
        last_error_ = "Software OpenGL renderer detected";
        ready_ = false;
        return false;
    }
    last_error_reason_.clear();
    last_error_.clear();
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
