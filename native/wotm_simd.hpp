// wotm_simd.hpp: intrinsics SSE/AVX do native/. Em x86, os do compilador. Em aarch64, os SSE vem do sse2neon (o CMake do PS2Recomp o
// baixa e define USE_SSE2NEON) e os poucos AVX de double usados pelo wotm_vu0_native.cpp sao feitos aqui com dois vetores NEON.
#pragma once

#if defined(__aarch64__)
#include "sse2neon.h"

struct WotmF64x4
{
    float64x2_t lo, hi;   // lo = lanes 0 e 1 (x, y), hi = 2 e 3
};
#define __m256d WotmF64x4
#ifndef _CMP_EQ_OQ
#define _CMP_EQ_OQ 0x00
#endif
#ifndef _CMP_LT_OQ
#define _CMP_LT_OQ 0x11
#endif
#ifndef _CMP_GT_OQ
#define _CMP_GT_OQ 0x1E
#endif

inline __attribute__((always_inline)) __m256d _mm256_set1_pd(double v) { return {vdupq_n_f64(v), vdupq_n_f64(v)}; }
inline __attribute__((always_inline)) __m256d _mm256_setzero_pd() { return _mm256_set1_pd(0.0); }
inline __attribute__((always_inline)) __m256d _mm256_add_pd(__m256d a, __m256d b) { return {vaddq_f64(a.lo, b.lo), vaddq_f64(a.hi, b.hi)}; }
inline __attribute__((always_inline)) __m256d _mm256_sub_pd(__m256d a, __m256d b) { return {vsubq_f64(a.lo, b.lo), vsubq_f64(a.hi, b.hi)}; }
inline __attribute__((always_inline)) __m256d _mm256_mul_pd(__m256d a, __m256d b) { return {vmulq_f64(a.lo, b.lo), vmulq_f64(a.hi, b.hi)}; }
inline __attribute__((always_inline)) __m256d _mm256_andnot_pd(__m256d a, __m256d b)   // ~a & b
{
    return {vreinterpretq_f64_u64(vbicq_u64(vreinterpretq_u64_f64(b.lo), vreinterpretq_u64_f64(a.lo))),
            vreinterpretq_f64_u64(vbicq_u64(vreinterpretq_u64_f64(b.hi), vreinterpretq_u64_f64(a.hi)))};
}
// So as tres comparacoes acima; `op` e sempre constante
inline __attribute__((always_inline)) __m256d _mm256_cmp_pd(__m256d a, __m256d b, int op)
{
    const uint64x2_t lo = op == _CMP_EQ_OQ ? vceqq_f64(a.lo, b.lo) : op == _CMP_LT_OQ ? vcltq_f64(a.lo, b.lo) : vcgtq_f64(a.lo, b.lo);
    const uint64x2_t hi = op == _CMP_EQ_OQ ? vceqq_f64(a.hi, b.hi) : op == _CMP_LT_OQ ? vcltq_f64(a.hi, b.hi) : vcgtq_f64(a.hi, b.hi);
    return {vreinterpretq_f64_u64(lo), vreinterpretq_f64_u64(hi)};
}
inline __attribute__((always_inline)) int _mm256_movemask_pd(__m256d a)
{
    // metade alta de cada double: o bit 31 e o sinal
    const uint32x4_t top = vuzp2q_u32(vreinterpretq_u32_f64(a.lo), vreinterpretq_u32_f64(a.hi));
    const int32_t shift[4] = {0, 1, 2, 3};
    return int(vaddvq_u32(vshlq_u32(vshrq_n_u32(top, 31), vld1q_s32(shift))));
}
inline __attribute__((always_inline)) __m256d _mm256_cvtps_pd(__m128 v)
{
    const float32x4_t f = vreinterpretq_f32_m128(v);
    return {vcvt_f64_f32(vget_low_f32(f)), vcvt_high_f64_f32(f)};
}
inline __attribute__((always_inline)) __m128 _mm256_cvtpd_ps(__m256d v)
{
    return vreinterpretq_m128_f32(vcvt_high_f32_f64(vcvt_f32_f64(v.lo), v.hi));
}
#else
#include <immintrin.h>
#endif
