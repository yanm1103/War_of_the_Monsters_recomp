// wotm_rapopup.inc: pop-up de conquista (NATIVE.md, "RetroAchievements"). A thread do EE poe cada conquista em wotm_ra::shared().unlocks
// (wotm_ra.inc); aqui, na thread da janela, uma por vez e escrita numa textura (prepare, junto das outras texturas do quadro, com a fonte
// do jogo) e desenhada por cima do quadro apresentado (draw). Incluido pelo wotm_live.inc depois do wotm_mainmenu.inc (label, textWidth).
#include <sstream>
namespace wotm_rapopup
{
namespace st = wotm::settings;
namespace pop = wotm::popup;
constexpr int kTW = 1100, kTH = 260;   // textura; a altura usada depende das linhas da descricao
constexpr float kHold = 5.f;           // segundos parado
static RenderTexture2D g_rt{};
static float g_h = 0.f;                // altura usada da textura
static bool g_test = false;            // o da tela e o do TEST POP-UP: outro teste entra no lugar dele
static float g_t = -1.f;               // segundos na tela, contados por apresentacao; < 0: nenhum pop-up

static std::string upper(const std::string &s)   // a fonte do jogo so tem maiusculas ASCII
{
    std::string r;
    for (const char c : s)
        if (static_cast<unsigned char>(c) < 0x80) r += char(std::toupper(static_cast<unsigned char>(c)));
    return r;
}
static std::vector<std::string> wrap(const std::string &s, size_t cols, size_t maxLines)
{
    std::vector<std::string> out;
    std::istringstream in(s);
    for (std::string w; in >> w;)
    {
        if (!out.empty() && out.back().size() + 1 + w.size() <= cols) out.back() += " " + w;
        else if (out.size() < maxLines) out.push_back(w.substr(0, cols));
        else
        {   // nao coube: a ultima linha termina em "..."
            out.back() = out.back().substr(0, cols - 3) + "...";
            break;
        }
    }
    return out;
}

// Fora de qualquer BeginTextureMode. Sem pop-up na tela, pega o proximo da fila, escreve a textura e toca o som escolhido
static void prepare(wotm::Scene &scene, const wotm::Ram &ram, uint64_t tex0)
{
    using namespace wotm_mainmenu;
    if ((g_t >= 0.f && !g_test) || !tex0) return;   // sem a fonte do jogo ainda (nenhum texto desde o boot): a fila espera
    ra::Unlock u;
    {
        ra::Shared &sh = ra::shared();
        std::lock_guard<std::mutex> lk(sh.m);
        if (sh.unlocks.empty() || (g_t >= 0.f && !sh.unlocks.front().test)) return;
        u = std::move(sh.unlocks.front());
        sh.unlocks.pop_front();
    }
    g_test = u.test;
    if (!g_rt.id) g_rt = LoadRenderTexture(kTW, kTH);
    constexpr float W = float(kTW), icon = 150.f, pad = 24.f, x0 = pad * 2.f + icon, textW = W - x0 - pad;
    constexpr float headH = 24.f, titleH = 38.f, textH = 27.f, lineH = 36.f;
    const std::string title = upper(u.title);
    const float perChar = textWidth(tex0, kTW, kTH, "MMMMMMMMMM", textH) / 10.f;
    const std::vector<std::string> lines = wrap(upper(u.text), size_t(textW / perChar), 4);
    g_h = std::clamp(100.f + lineH * float(lines.size()) + 12.f, icon + 2.f * pad, float(kTH));

    Texture2D badge{};
    if (!u.badge.empty())
        if (Image im = LoadImageFromMemory(".png", u.badge.data(), int(u.badge.size())); im.data)
        {
            badge = LoadTextureFromImage(im);
            SetTextureFilter(badge, TEXTURE_FILTER_BILINEAR);
            UnloadImage(im);
        }
    BeginTextureMode(g_rt);
    ClearBackground(Color{0, 0, 0, 0});
    rlSetBlendFactorsSeparate(RL_SRC_ALPHA, RL_ONE_MINUS_SRC_ALPHA, RL_ONE, RL_ONE_MINUS_SRC_ALPHA, RL_FUNC_ADD, RL_FUNC_ADD);
    BeginBlendMode(BLEND_CUSTOM_SEPARATE);
    std::vector<wotm::TextQuad> q;
    const Rectangle box{3.f, 3.f, W - 6.f, g_h - 6.f};
    DrawRectangleRounded(box, 0.14f, 10, Color{0, 0, 0, 215});
    DrawRectangleRoundedLinesEx(box, 0.14f, 10, 3.f, Color{110, 96, 78, 220});
    const Rectangle pic{pad, (g_h - icon) * 0.5f, icon, icon};
    if (badge.id)
        DrawTexturePro(badge, Rectangle{0.f, 0.f, float(badge.width), float(badge.height)}, pic, Vector2{}, 0.f, WHITE);
    else
    {
        DrawRectangleRounded(pic, 0.14f, 8, Color{60, 50, 40, 200});
        pop::trophy(pic, Color{255, 214, 120, 255});
    }
    labelLeft(q, ram, tex0, "ACHIEVEMENT UNLOCKED", x0, 32.f, headH, kDim, kTW, kTH);
    if (u.points)
    {
        const std::string p = std::to_string(u.points) + (u.points == 1 ? " POINT" : " POINTS");
        labelLeft(q, ram, tex0, p.c_str(), W - pad - textWidth(tex0, kTW, kTH, p.c_str(), headH), 32.f, headH, kDim, kTW, kTH);
    }
    const float tw = textWidth(tex0, kTW, kTH, title.c_str(), titleH);
    labelLeft(q, ram, tex0, title.c_str(), x0, 72.f, tw > textW ? titleH * textW / tw : titleH, Color{128, 108, 60, 0x80}, kTW, kTH);
    for (size_t i = 0; i < lines.size(); ++i)
        labelLeft(q, ram, tex0, lines[i].c_str(), x0, 118.f + lineH * float(i), textH, kLit, kTW, kTH);
    scene.drawQuads(q, W, float(kTH));
    EndBlendMode();
    EndTextureMode();
    if (badge.id) UnloadTexture(badge);
    GenTextureMipmaps(&g_rt.texture);   // na tela ele fica menor que a textura
    SetTextureFilter(g_rt.texture, TEXTURE_FILTER_TRILINEAR);
    g_t = 0.f;
    const int sound = raSoundId(st::get(st::RaSound));
#ifdef WOTM_HAVE_SND
    if (sound) wotm_snd_hooks::playPanelSfx(sound);
#endif
    std::fprintf(stderr, "[ra] pop-up: %s (emblema %s, som %d)\n", u.title.c_str(), badge.id ? "sim" : "nao", sound);
}

// Na janela, por cima do quadro do jogo (frame). Conta o tempo so quando desenha: um engasgo ou um filme nao comem o pop-up
static void draw(const Rectangle &frame)
{
    if (g_t < 0.f) return;
    g_t += std::min(GetFrameTime(), 0.05f);
    if (g_t >= pop::length(kHold)) { g_t = -1.f; return; }
    const float w = std::min(pop::kWidth * frame.height, frame.width * 0.9f), h = w * g_h / float(kTW);
    const pop::Pose p = pop::place(st::get(st::RaPos), st::get(st::RaFx), pop::shown(g_t, kHold), frame, w, h);
    BeginScissorMode(int(frame.x), int(frame.y), int(frame.width), int(frame.height));   // com faixas pretas, nao passa por elas
    // render texture de cabeca para baixo: as g_h linhas de cima dela sao as ultimas
    DrawTexturePro(g_rt.texture, Rectangle{0.f, float(kTH) - g_h, float(kTW), -g_h}, p.r, Vector2{}, 0.f, Fade(WHITE, p.alpha));
    EndScissorMode();
}
} // namespace wotm_rapopup
