// wotm_popup.hpp: onde o pop-up de conquista fica na tela e como entra e sai (opcoes POP-UP e POP-UP EFFECT da aba
// ACHIEVEMENTS). O pop-up do jogo (wotm_rapopup.inc) e a previa do painel (wotm_preview.hpp) usam a mesma conta.
#pragma once
#include <algorithm>

#include "raylib.h"

namespace wotm::popup
{
enum Pos { Top, TopRight, BottomRight, BottomLeft, kPositions };
enum Fx { Slide, Fade, kEffects };
constexpr float kIn = 0.35f, kOut = 0.35f;   // segundos para entrar e para sair
constexpr float kTextW = 0.58f;              // largura maxima, em alturas do quadro (a de um pop-up com a descricao)

// Quanto do pop-up aparece (0 a 1) no instante t, ficando `hold` segundos parado
inline float shown(float t, float hold)
{
    if (t <= 0.f) return 0.f;
    if (t < kIn) { const float u = 1.f - t / kIn; return 1.f - u * u * u; }
    t -= kIn + hold;
    if (t <= 0.f) return 1.f;
    if (t < kOut) { const float u = t / kOut; return 1.f - u * u; }
    return 0.f;
}
inline float length(float hold) { return kIn + hold + kOut; }

struct Pose { Rectangle r; float alpha; };
// w x h: tamanho do pop-up; frame: o quadro do jogo. TOP desce, TOP RIGHT vem da direita a 3/4 da altura, os de baixo sobem
inline Pose place(int pos, int fx, float in, const Rectangle &frame, float w, float h)
{
    const float m = frame.height * 0.03f, right = frame.x + frame.width, bottom = frame.y + frame.height;
    float x = right - m - w, y = bottom - m - h, x0 = x, y0 = bottom;
    if (pos == Top) { x = x0 = frame.x + (frame.width - w) * 0.5f; y = frame.y + m; y0 = frame.y - h; }
    else if (pos == TopRight) { y = y0 = frame.y + frame.height * 0.25f - h * 0.5f; x0 = right; }
    else if (pos == BottomLeft) x = x0 = frame.x + m;
    if (fx == Fade) return {Rectangle{x, y, w, h}, in};
    return {Rectangle{x0 + (x - x0) * in, y0 + (y - y0) * in, w, h}, in > 0.f ? 1.f : 0.f};
}

// Taca desenhada: a figura da previa e a da conquista sem emblema
inline void trophy(const Rectangle &r, Color c)
{
    const float s = std::min(r.width, r.height), cx = r.x + r.width * 0.5f, y = r.y + (r.height - s) * 0.5f;
    DrawRing(Vector2{cx - s * 0.2f, y + s * 0.32f}, s * 0.08f, s * 0.13f, 0.f, 360.f, 24, c);
    DrawRing(Vector2{cx + s * 0.2f, y + s * 0.32f}, s * 0.08f, s * 0.13f, 0.f, 360.f, 24, c);
    DrawRectangleRec(Rectangle{cx - s * 0.2f, y + s * 0.17f, s * 0.4f, s * 0.2f}, c);
    DrawCircleSector(Vector2{cx, y + s * 0.37f}, s * 0.2f, 0.f, 180.f, 24, c);
    DrawRectangleRec(Rectangle{cx - s * 0.035f, y + s * 0.55f, s * 0.07f, s * 0.18f}, c);
    DrawRectangleRec(Rectangle{cx - s * 0.16f, y + s * 0.73f, s * 0.32f, s * 0.09f}, c);
}
} // namespace wotm::popup
