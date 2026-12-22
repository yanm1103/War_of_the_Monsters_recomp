// wotm_rapopup.inc: pop-up de conquista (NATIVE.md, "RetroAchievements"). A thread do EE poe cada conquista em wotm_ra::shared().unlocks
// (wotm_ra.inc); aqui, na thread da janela, uma por vez e escrita numa textura (prepare, junto das outras texturas do quadro) e desenhada
// por cima do quadro apresentado (draw). A textura tem os pixels que o pop-up ocupa na janela e a letra e a Bahnschrift do Windows
// carregada nesse tamanho: a fonte do jogo, larga e fina, nao se le tao pequena. Incluido pelo wotm_live.inc depois do wotm_mainmenu.inc.
#include <sstream>
namespace wotm_rapopup
{
namespace st = wotm::settings;
namespace pop = wotm::popup;
constexpr float kHold = 5.f;           // segundos parado
static RenderTexture2D g_rt{};
static bool g_test = false;            // o da tela e o do TEST POP-UP: outro teste entra no lugar dele
static float g_t = -1.f;               // segundos na tela, contados por apresentacao; < 0: nenhum pop-up

struct Face { Font font{}; int px = 0; };
// Letra de px pixels, com o Latin-1; recarregada quando o tamanho da janela muda
static const Font &face(Face &f, int px)
{
    if (f.px == px) return f.font;
    if (f.font.texture.id && f.font.texture.id != GetFontDefault().texture.id) UnloadFont(f.font);
    f = Face{GetFontDefault(), px};
    int cp[224];
    for (int i = 0; i < 224; ++i) cp[i] = 32 + i;
    for (const char *path : {"C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/arialbd.ttf"})
        if (FileExists(path))
            if (const Font x = LoadFontEx(path, px, cp, 224); x.texture.id && x.texture.id != f.font.texture.id)
            {
                f.font = x;
                break;
            }
    return f.font;
}
static float width(const Font &f, int px, const std::string &s) { return MeasureTextEx(f, s.c_str(), float(px), 0.f).x; }
// Tira palavras do fim ate caber com "..."
static std::string cut(const Font &f, int px, std::string s, float w)
{
    if (width(f, px, s) <= w) return s;
    while (!s.empty() && width(f, px, s + "...") > w)
    {
        const size_t sp = s.find_last_of(' ');
        if (sp == std::string::npos) break;
        s.resize(sp);
    }
    return s + "...";
}
static std::vector<std::string> wrap(const Font &f, int px, const std::string &s, float w, size_t maxLines)
{
    std::vector<std::string> out;
    std::istringstream in(s);
    for (std::string word; in >> word;)
        if (!out.empty() && (out.size() == maxLines || width(f, px, out.back() + " " + word) <= w)) out.back() += " " + word;
        else out.push_back(word);
    if (!out.empty()) out.back() = cut(f, px, out.back(), w);
    return out;
}

// Fora de qualquer BeginTextureMode; fw x fh: o quadro do jogo em pixels da janela. Sem pop-up na tela, pega o proximo da fila, escreve
// a textura e toca o som escolhido
static void prepare(float fw, float fh)
{
    namespace ra = wotm_ra;
    ra::Unlock u;
    {
        ra::Shared &sh = ra::shared();
        std::lock_guard<std::mutex> lk(sh.m);
        if (sh.unlocks.empty() || (g_t >= 0.f && !(g_test && sh.unlocks.front().test))) return;
        u = std::move(sh.unlocks.front());
        sh.unlocks.pop_front();
    }
    g_test = u.test;
    // medidas em alturas do quadro; as letras com um minimo para as janelas pequenas
    static Face s_head, s_title, s_text;
    const int headPx = std::max(12, int(std::lround(fh * 0.019f))), titlePx = std::max(15, int(std::lround(fh * 0.026f)));
    const int textPx = std::max(13, int(std::lround(fh * 0.021f)));
    const Font &fHead = face(s_head, headPx), &fTitle = face(s_title, titlePx), &fText = face(s_text, textPx);
    const float pad = std::round(fh * 0.01f), icon = std::round(fh * 0.06f), x0 = pad * 2.f + icon;
    std::string head = "Achievement unlocked";
    if (u.points) head += "  \xC2\xB7  " + std::to_string(u.points) + (u.points == 1 ? " point" : " points");
    const bool withText = st::on(st::RaText) && !u.text.empty();
    const float room = std::min(fh * pop::kTextW, fw * 0.9f) - x0 - pad * 1.5f;   // o mais largo que o texto pode ser
    const std::string title = cut(fTitle, titlePx, u.title, room);
    const std::vector<std::string> lines = withText ? wrap(fText, textPx, u.text, room, 4) : std::vector<std::string>{};
    float tw = std::max(width(fHead, headPx, head), width(fTitle, titlePx, title));
    for (const std::string &l : lines) tw = std::max(tw, width(fText, textPx, l));
    const float gap = std::round(fh * 0.004f), lineH = std::round(float(textPx) * 1.2f);
    const float textH = float(headPx) + gap + float(titlePx) + (lines.empty() ? 0.f : gap + lineH * float(lines.size()));
    const float W = std::ceil(x0 + tw + pad * 1.5f), H = std::ceil(std::max(icon, textH) + pad * 2.f);

    Texture2D badge{};
    if (!u.badge.empty())
        if (Image im = LoadImageFromMemory(".png", u.badge.data(), int(u.badge.size())); im.data)
        {
            badge = LoadTextureFromImage(im);
            SetTextureFilter(badge, TEXTURE_FILTER_BILINEAR);
            UnloadImage(im);
        }
    if (g_rt.id) UnloadRenderTexture(g_rt);
    g_rt = LoadRenderTexture(int(W), int(H));
    SetTextureFilter(g_rt.texture, TEXTURE_FILTER_BILINEAR);
    BeginTextureMode(g_rt);
    ClearBackground(Color{0, 0, 0, 0});
    rlSetBlendFactorsSeparate(RL_SRC_ALPHA, RL_ONE_MINUS_SRC_ALPHA, RL_ONE, RL_ONE_MINUS_SRC_ALPHA, RL_FUNC_ADD, RL_FUNC_ADD);
    BeginBlendMode(BLEND_CUSTOM_SEPARATE);
    const float line = std::max(1.f, std::round(fh / 720.f));
    const Rectangle box{line, line, W - 2.f * line, H - 2.f * line};
    DrawRectangleRounded(box, 0.14f, 10, Color{0, 0, 0, 225});
    DrawRectangleRoundedLinesEx(box, 0.14f, 10, line, Color{110, 96, 78, 220});
    const Rectangle pic{pad, std::round((H - icon) * 0.5f), icon, icon};
    if (badge.id)
        DrawTexturePro(badge, Rectangle{0.f, 0.f, float(badge.width), float(badge.height)}, pic, Vector2{}, 0.f, WHITE);
    else
    {
        DrawRectangleRounded(pic, 0.14f, 8, Color{60, 50, 40, 200});
        pop::trophy(pic, Color{255, 214, 120, 255});
    }
    float y = std::round((H - textH) * 0.5f);
    DrawTextEx(fHead, head.c_str(), Vector2{x0, y}, float(headPx), 0.f, Color{205, 170, 135, 255});
    y += float(headPx) + gap;
    DrawTextEx(fTitle, title.c_str(), Vector2{x0, y}, float(titlePx), 0.f, Color{255, 214, 120, 255});
    y += float(titlePx) + gap;
    for (const std::string &l : lines)
    {
        DrawTextEx(fText, l.c_str(), Vector2{x0, y}, float(textPx), 0.f, Color{236, 232, 222, 255});
        y += lineH;
    }
    EndBlendMode();
    EndTextureMode();
    if (badge.id) UnloadTexture(badge);
    g_t = 0.f;
    const int sound = wotm_mainmenu::raSoundId(st::get(st::RaSound));
#ifdef WOTM_HAVE_SND
    if (sound) wotm_snd_hooks::playPanelSfx(sound);
#endif
    std::fprintf(stderr, "[ra] pop-up: %s (%.0fx%.0f num quadro de %.0f linhas, emblema %s, som %d)\n", u.title.c_str(), W, H, fh, badge.id ? "sim" : "nao", sound);
}

// Na janela, por cima do quadro do jogo (frame). Conta o tempo so quando desenha: um engasgo ou um filme nao comem o pop-up
static void draw(const Rectangle &frame)
{
    if (g_t < 0.f) return;
    g_t += std::min(GetFrameTime(), 0.05f);
    if (g_t >= pop::length(kHold)) { g_t = -1.f; return; }
    const float w = float(g_rt.texture.width), h = float(g_rt.texture.height);
    pop::Pose p = pop::place(st::get(st::RaPos), st::get(st::RaFx), pop::shown(g_t, kHold), frame, w, h);
    p.r.x = std::round(p.r.x), p.r.y = std::round(p.r.y);   // pixel a pixel: letra nitida
    BeginScissorMode(int(frame.x), int(frame.y), int(frame.width), int(frame.height));   // com faixas pretas, nao passa por elas
    DrawTexturePro(g_rt.texture, Rectangle{0.f, 0.f, w, -h}, p.r, Vector2{}, 0.f, Fade(WHITE, p.alpha));
    EndScissorMode();
}
} // namespace wotm_rapopup
