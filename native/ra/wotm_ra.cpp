// wotm_ra.cpp: RetroAchievements (NATIVE.md, "RetroAchievements"). Uma DLL a parte (tools/build_ra.bat), com a biblioteca deles
// (rcheevos, MIT) dentro: o jogo a carrega se ela existir (native/runtime/wotm_ra.inc). O login vem da aba ACHIEVEMENTS do painel; so o
// nome e o token que o servidor devolve vao para o arquivo (retroachievements.ini).
//
// Regras deles para recomps (docs.retroachievements.org/general/recomps-and-decomps): so modo casual (hardcore sempre desligado), as
// condicoes vem do servidor e quem as avalia e o rcheevos, User-Agent proprio, jogo identificado pelo hash do disco.
// Modo espectador (testOnly): nada e enviado e as ja ganhas disparam de novo (encore), para testar.
#include <windows.h>
#include <winhttp.h>

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <deque>
#include <fstream>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "rc_client.h"
#include "rc_consoles.h"
#include "rc_hash.h"

#include "../wotm_ra.h"
#include "../wotm_version.hpp"

namespace
{
constexpr const wchar_t *kVersion = L"" WOTM_VERSION;   // a tag comeca com "v", que nao entra no User-Agent
const std::wstring g_agent = std::wstring(L"WotMRecompiled/") + (*kVersion == L'v' ? kVersion + 1 : kVersion) + L" (Windows)";

struct Reply
{
    int status = RC_API_SERVER_RESPONSE_RETRYABLE_CLIENT_ERROR;
    std::string body;
};

Reply http(const std::string &url, const std::string &post, const std::string &type)
{
    Reply r;
    const std::wstring wurl(url.begin(), url.end());
    wchar_t host[256] = {}, path[4096] = {};
    URL_COMPONENTS c{};
    c.dwStructSize = sizeof(c);
    c.lpszHostName = host, c.dwHostNameLength = 256;
    c.lpszUrlPath = path, c.dwUrlPathLength = 4096;
    if (!WinHttpCrackUrl(wurl.c_str(), 0, 0, &c) || c.nScheme != INTERNET_SCHEME_HTTPS)   // o token nunca vai sem TLS
        return r;
    HINTERNET s = WinHttpOpen(g_agent.c_str(), WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, nullptr, nullptr, 0);
    HINTERNET h = s ? WinHttpConnect(s, host, c.nPort, 0) : nullptr;
    HINTERNET q = h ? WinHttpOpenRequest(h, post.empty() ? L"GET" : L"POST", path, nullptr, nullptr, nullptr, WINHTTP_FLAG_SECURE) : nullptr;
    if (q)
    {
        WinHttpSetTimeouts(q, 10000, 10000, 20000, 20000);
        const std::wstring head = L"Content-Type: " + std::wstring(type.begin(), type.end());
        if (WinHttpSendRequest(q, post.empty() ? nullptr : head.c_str(), post.empty() ? 0 : DWORD(-1),
                               post.empty() ? nullptr : const_cast<char *>(post.data()), DWORD(post.size()), DWORD(post.size()), 0) &&
            WinHttpReceiveResponse(q, nullptr))
        {
            DWORD code = 0, n = sizeof(code);
            WinHttpQueryHeaders(q, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, nullptr, &code, &n, nullptr);
            char buf[8192];
            bool whole = false;
            while (WinHttpReadData(q, buf, sizeof(buf), &n))
            {
                if (!n)
                {
                    whole = true;
                    break;
                }
                r.body.append(buf, n);
            }
            if (whole)
                r.status = int(code);
        }
    }
    for (HINTERNET x : {q, h, s})
        if (x)
            WinHttpCloseHandle(x);
    return r;
}

// As respostas chegam em threads; os retornos do rc_client rodam na thread que chama o pump()
std::mutex g_m;
std::vector<std::function<void()>> g_ready;
std::string g_dir;     // pasta do settings.ini
bool g_dump = false;   // WOTM_RA_DUMP: guarda a resposta com o set, para conferir os enderecos

void serverCall(const rc_api_request_t *req, rc_client_server_callback_t cb, void *data, rc_client_t *)
{
    std::thread([url = std::string(req->url), post = std::string(req->post_data ? req->post_data : ""),
                 type = std::string(req->content_type ? req->content_type : "application/x-www-form-urlencoded"), cb, data]() mutable {
        Reply r = http(url, post, type);
        if (g_dump && (post.find("r=achievementsets") != std::string::npos || post.find("r=patch") != std::string::npos))
            std::ofstream(g_dir + "/ra_set.json", std::ios::binary) << r.body;
        wotm_ra::wipe(post);   // no login, tem a senha
        std::lock_guard<std::mutex> lk(g_m);
        g_ready.push_back([r = std::move(r), cb, data] {
            rc_api_server_response_t s{};
            s.body = r.body.c_str();
            s.body_length = r.body.size();
            s.http_status_code = r.status;
            cb(&s, data);
        });
    }).detach();
}
void pump()
{
    std::vector<std::function<void()>> now;
    {
        std::lock_guard<std::mutex> lk(g_m);
        now.swap(g_ready);
    }
    for (auto &f : now)
        f();
}

std::string iniPath() { return g_dir + "/retroachievements.ini"; }
} // namespace

// ------------------------------------------------------------------ DLL
namespace
{
using ReadFn = uint32_t (*)(uint32_t address, uint8_t *out, uint32_t n);
ReadFn g_read = nullptr;
rc_client_t *g_client = nullptr;
std::string g_iso;
bool g_loaded = false;
int g_state = kRaLoggedOut;
std::string g_error;
std::string g_user, g_token;   // o login guardado
ULONGLONG g_retryAt = 0;       // sem resposta do servidor no login guardado: hora da proxima tentativa (0: nenhuma)

uint32_t readMemory(uint32_t a, uint8_t *out, uint32_t n, rc_client_t *) { return g_read(a, out, n); }

// Conquistas esperando o emblema (baixado numa thread) antes de ir para o pop-up; sem ele em 2 s, vao sem
struct Pending
{
    std::string title, text;
    uint32_t points;
    ULONGLONG until;
    std::shared_ptr<Reply> badge;   // status 0 ate a resposta chegar; protegido por g_m
};
std::deque<Pending> g_unlocks;
void queueUnlock(const rc_client_achievement_t *a)
{
    auto badge = std::make_shared<Reply>();
    badge->status = 0;
    g_unlocks.push_back({a->title, a->description, a->points, GetTickCount64() + 2000, badge});
    std::thread([badge, url = std::string(a->badge_url ? a->badge_url : "")] {
        Reply r = http(url, "", "");
        std::lock_guard<std::mutex> lk(g_m);
        *badge = std::move(r);
    }).detach();
}

void onEvent(const rc_client_event_t *e, rc_client_t *)
{
    if (e->type == RC_CLIENT_EVENT_ACHIEVEMENT_TRIGGERED)
    {
        // de 101000000 em diante sao avisos do servidor ("Unknown Emulator") no formato de conquista: so no log (decisao do dono)
        if (e->achievement->id < 101000000u)
            queueUnlock(e->achievement);
        std::fprintf(stderr, "[ra] CONQUISTA %u: %s (%u) - %s\n", e->achievement->id, e->achievement->title, e->achievement->points,
                     e->achievement->description);
    }
    else if (e->type == RC_CLIENT_EVENT_SERVER_ERROR)
        std::fprintf(stderr, "[ra] erro do servidor: %s\n", e->server_error->error_message);
}

void onLoad(int result, const char *error, rc_client_t *c, void *)
{
    if (result != RC_OK)
    {
        if (result != RC_ABORTED)   // RC_ABORTED: saiu da conta durante a carga
        {
            std::fprintf(stderr, "[ra] set nao carregou: %s\n", error ? error : "?");
            g_error = "THE ACHIEVEMENTS DID NOT LOAD";
        }
        return;
    }
    const rc_client_game_t *g = rc_client_get_game_info(c);
    std::fprintf(stderr, "[ra] %s (jogo %u, hash %s)\n", g->title, g->id, g->hash);
    rc_client_achievement_list_t *l =
        rc_client_create_achievement_list(c, RC_CLIENT_ACHIEVEMENT_CATEGORY_CORE, RC_CLIENT_ACHIEVEMENT_LIST_GROUPING_LOCK_STATE);
    unsigned n = 0, off = 0;
    for (uint32_t b = 0; b < l->num_buckets; ++b)
        for (uint32_t i = 0; i < l->buckets[b].num_achievements; ++i)
        {
            const rc_client_achievement_t *a = l->buckets[b].achievements[i];
            ++n;
            off += a->state == RC_CLIENT_ACHIEVEMENT_STATE_DISABLED;
            std::fprintf(stderr, "[ra]   %u %s (%u)%s: %s\n", a->id, a->title, a->points,
                         a->state == RC_CLIENT_ACHIEVEMENT_STATE_DISABLED ? " SEM SUPORTE" : a->unlocked ? " ja ganha" : "", a->description);
        }
    rc_client_destroy_achievement_list(l);
    std::fprintf(stderr, "[ra] %u conquistas, %u sem suporte; espectador %d, hardcore %d\n", n, off,
                 rc_client_get_spectator_mode_enabled(c), rc_client_get_hardcore_enabled(c));
    g_loaded = true;
    if (const char *t = std::getenv("WOTM_RA_POPUPTEST"))   // testes: o pop-up destas conquistas (ids separados por virgula)
        for (char *end = nullptr; *t; t = *end == ',' ? end + 1 : end)
        {
            const rc_client_achievement_t *a = rc_client_get_achievement_info(c, std::strtoul(t, &end, 10));
            if (end == t) break;
            if (a) queueUnlock(a);
        }
}

void onLogin(int result, const char *error, rc_client_t *c, void *withPassword)
{
    if (result == RC_ABORTED)
        return;
    const rc_client_user_t *u = result == RC_OK ? rc_client_get_user_info(c) : nullptr;
    if (!u)
    {
        std::fprintf(stderr, "[ra] login recusado (%d): %s\n", result, error ? error : "?");
        g_state = kRaLoggedOut;
        if (result == RC_INVALID_CREDENTIALS)
            g_error = withPassword ? "WRONG USER NAME OR PASSWORD" : "THE SAVED LOGIN IS NO LONGER VALID. LOG IN AGAIN";
        else if (result == RC_EXPIRED_TOKEN)
            g_error = "THE SAVED LOGIN IS NO LONGER VALID. LOG IN AGAIN";
        else if (result == RC_ACCESS_DENIED)
            g_error = "THIS ACCOUNT CANNOT LOG IN";
        else
        {
            g_error = "NO ANSWER FROM RETROACHIEVEMENTS.ORG";
            if (!withPassword)   // o login guardado tenta de novo sozinho
                g_state = kRaConnecting, g_retryAt = GetTickCount64() + 60000;
        }
        return;
    }
    g_state = kRaLoggedIn;
    g_error.clear();
    if (withPassword)
    {
        g_user = u->username;
        g_token = u->token;
        std::ofstream f(iniPath(), std::ios::trunc | std::ios::binary);
        f << g_user << '\n' << g_token << '\n';
        f.close();
        if (!f)
        {
            std::fprintf(stderr, "[ra] o login nao foi gravado em %s\n", iniPath().c_str());
            g_error = "THE LOGIN COULD NOT BE SAVED";
        }
    }
    std::fprintf(stderr, "[ra] login feito\n");
    rc_client_begin_identify_and_load_game(c, RC_CONSOLE_PLAYSTATION_2, g_iso.c_str(), nullptr, 0, onLoad, nullptr);
}
} // namespace

namespace
{
void tokenLogin()
{
    g_state = kRaConnecting;
    g_retryAt = 0;
    rc_client_begin_login_with_token(g_client, g_user.c_str(), g_token.c_str(), onLogin, nullptr);
}
} // namespace

// Sessao de teste: pedida, sem os bloqueios, ou com a IA no lugar do jogador (lote.ps1, smoke.ps1). Nada vai para a conta
bool testOnly()
{
    for (const char *n : {"WOTM_RA_SPECTATOR", "WOTM_RA_NOBLOCK", "WOTM_AIVSAI"})
        if (const char *e = std::getenv(n); e && *e && std::strcmp(e, "0") != 0)
            return true;
    return false;
}

// Todas chamadas da mesma thread (a do EE).
extern "C" __declspec(dllexport) void wotmRaStart(ReadFn read, const char *iso, const char *dir)
{
    g_read = read;
    g_iso = iso;
    g_dir = dir;
    g_dump = std::getenv("WOTM_RA_DUMP") != nullptr;
    g_client = rc_client_create(readMemory, serverCall);
    rc_client_set_hardcore_enabled(g_client, 0);   // regra deles para recomps: nunca 1
    const int test = testOnly();
    rc_client_set_spectator_mode_enabled(g_client, test);
    rc_client_set_encore_mode_enabled(g_client, test);
    rc_client_set_event_handler(g_client, onEvent);
    rc_client_enable_logging(g_client, RC_CLIENT_LOG_LEVEL_WARN, [](const char *m, const rc_client_t *) { std::fprintf(stderr, "[ra] %s\n", m); });
    std::ifstream f(iniPath());
    if (std::getline(f, g_user) && std::getline(f, g_token) && !g_user.empty() && !g_token.empty())
        tokenLogin();
    else
        std::fprintf(stderr, "[ra] sem login guardado\n");
}

extern "C" __declspec(dllexport) void wotmRaLogout()
{
    if (!g_client)
        return;
    rc_client_logout(g_client);
    g_loaded = false;
    g_state = kRaLoggedOut;
    g_retryAt = 0;
    g_error.clear();
    g_user.clear();
    wotm_ra::wipe(g_token);
    DeleteFileA(iniPath().c_str());
    std::fprintf(stderr, "[ra] saiu da conta\n");
}

// A senha vai so para o servidor; o que fica guardado e o token que ele devolve (onLogin)
extern "C" __declspec(dllexport) void wotmRaLogin(const char *user, const char *password)
{
    if (!g_client)
        return;
    rc_client_logout(g_client);
    g_loaded = false;
    g_retryAt = 0;
    g_error.clear();
    g_state = kRaConnecting;
    static int s_withPassword = 1;
    rc_client_begin_login_with_password(g_client, user, password, onLogin, &s_withPassword);
}

extern "C" __declspec(dllexport) void wotmRaStatus(WotmRaStatus *out)
{
    *out = {};
    out->state = g_state;
    std::snprintf(out->error, sizeof out->error, "%s", g_error.c_str());
    if (const rc_client_user_t *u = g_client && g_state == kRaLoggedIn ? rc_client_get_user_info(g_client) : nullptr)
        std::snprintf(out->user, sizeof out->user, "%s", u->display_name);
    if (g_loaded)
    {
        rc_client_user_game_summary_t s{};
        rc_client_get_user_game_summary(g_client, &s);
        out->unlocked = s.num_unlocked_achievements;
        out->total = s.num_core_achievements;
    }
}

// A proxima conquista para o pop-up: 1 e preenche out, ou 0 (nenhuma, ou o emblema da primeira ainda esta a caminho)
extern "C" __declspec(dllexport) int wotmRaUnlock(WotmRaUnlock *out)
{
    if (g_unlocks.empty())
        return 0;
    const Pending &p = g_unlocks.front();
    {
        std::lock_guard<std::mutex> lk(g_m);
        if (!p.badge->status && GetTickCount64() < p.until)
            return 0;
        out->badgeSize = p.badge->status == 200 && p.badge->body.size() <= sizeof out->badge ? uint32_t(p.badge->body.size()) : 0;
        std::memcpy(out->badge, p.badge->body.data(), out->badgeSize);
    }
    out->points = p.points;
    std::snprintf(out->title, sizeof out->title, "%s", p.title.c_str());
    std::snprintf(out->text, sizeof out->text, "%s", p.text.c_str());
    g_unlocks.pop_front();
    return 1;
}

// Uma vez por quadro. blocked: por que as conquistas estao paradas (as condicoes nao andam); nullptr: valendo
extern "C" __declspec(dllexport) void wotmRaFrame(const char *blocked)
{
    if (!g_client)
        return;
    pump();
    if (g_retryAt && GetTickCount64() >= g_retryAt)
        tokenLogin();
    static std::string was;
    const std::string now = blocked ? blocked : "";
    if (now != was)
    {
        std::fprintf(stderr, "[ra] conquistas %s%s\n", blocked ? "paradas: " : "de volta", now.c_str());
        if (!blocked && g_loaded)
            rc_client_reset(g_client);   // nada contado enquanto estavam paradas vale
        was = now;
    }
    if (g_loaded && !blocked)
        rc_client_do_frame(g_client);
    else
        rc_client_idle(g_client);
}
