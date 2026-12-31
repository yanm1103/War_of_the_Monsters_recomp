// wotm_gles.hpp: o que muda entre o OpenGL 3.3 (PC) e o OpenGL ES 3 (portateis). O raylib define GRAPHICS_API_OPENGL_ES3 para quem o usa.
// Em GLES nao ha glad, a profundidade nao se le com glReadPixels e nao ha MSAA nosso: wotm_msaa.hpp e o AsyncDepth viram cascas, e o
// lens flare sai sem teste de oclusao, so com o sprite da luz.
#pragma once

#if defined(GRAPHICS_API_OPENGL_ES3)
#define WOTM_GLES 1
#define WOTM_GLSL_HEAD "#version 300 es\nprecision highp float;\nprecision highp int;\n"
#include <cstddef>
// O VtxStream (wotm_fx.hpp) chama o GL pelos ponteiros do glad; aqui os mesmos nomes apontam para a libGLESv2
extern "C" {
void glGenVertexArrays(int, unsigned *);
void glBindVertexArray(unsigned);
void glGenBuffers(int, unsigned *);
void glBindBuffer(unsigned, unsigned);
void glBufferData(unsigned, ptrdiff_t, const void *, unsigned);
void glBufferSubData(unsigned, ptrdiff_t, ptrdiff_t, const void *);
void glVertexAttribPointer(unsigned, int, unsigned, unsigned char, int, const void *);
void glEnableVertexAttribArray(unsigned);
void glUseProgram(unsigned);
void glUniformMatrix4fv(int, int, unsigned char, const float *);
void glUniform4f(int, float, float, float, float);
void glUniform1i(int, int);
void glActiveTexture(unsigned);
void glBindTexture(unsigned, unsigned);
void glDrawArrays(unsigned, int, int);
void glBlendFunc(unsigned, unsigned);
void glBlendEquation(unsigned);
void glGenSamplers(int, unsigned *);
void glSamplerParameteri(unsigned, unsigned, int);
void glBindSampler(unsigned, unsigned);
void *glMapBufferRange(unsigned, ptrdiff_t, ptrdiff_t, unsigned);
unsigned char glUnmapBuffer(unsigned);
}
namespace wotm {
inline void (*glad_glGenVertexArrays)(int, unsigned *) = glGenVertexArrays;
inline void (*glad_glBindVertexArray)(unsigned) = glBindVertexArray;
inline void (*glad_glGenBuffers)(int, unsigned *) = glGenBuffers;
inline void (*glad_glBindBuffer)(unsigned, unsigned) = glBindBuffer;
inline void (*glad_glBufferData)(unsigned, ptrdiff_t, const void *, unsigned) = glBufferData;
inline void (*glad_glBufferSubData)(unsigned, ptrdiff_t, ptrdiff_t, const void *) = glBufferSubData;
inline void (*glad_glVertexAttribPointer)(unsigned, int, unsigned, unsigned char, int, const void *) = glVertexAttribPointer;
inline void (*glad_glEnableVertexAttribArray)(unsigned) = glEnableVertexAttribArray;
inline void (*glad_glUseProgram)(unsigned) = glUseProgram;
inline void (*glad_glUniformMatrix4fv)(int, int, unsigned char, const float *) = glUniformMatrix4fv;
inline void (*glad_glUniform4f)(int, float, float, float, float) = glUniform4f;
inline void (*glad_glUniform1i)(int, int) = glUniform1i;
inline void (*glad_glActiveTexture)(unsigned) = glActiveTexture;
inline void (*glad_glBindTexture)(unsigned, unsigned) = glBindTexture;
inline void (*glad_glDrawArrays)(unsigned, int, int) = glDrawArrays;
inline void (*glad_glBlendFunc)(unsigned, unsigned) = glBlendFunc;
inline void (*glad_glBlendEquation)(unsigned) = glBlendEquation;
// cronometro de GPU (GpuTimer): sem GL_TIME_ELAPSED no ES 3, fica desligado
inline void (*glad_glGenQueries)(int, unsigned *) = nullptr;
inline void (*glad_glBeginQuery)(unsigned, unsigned) = nullptr;
inline void (*glad_glEndQuery)(unsigned) = nullptr;
inline void (*glad_glGetQueryObjectui64v)(unsigned, unsigned, unsigned long long *) = nullptr;
}
#else
#define WOTM_GLES 0
#define WOTM_GLSL_HEAD "#version 330\n"
#endif
