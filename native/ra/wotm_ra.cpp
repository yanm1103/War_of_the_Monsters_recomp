// wotm_ra.cpp: RetroAchievements (prototipo; NATIVE.md, "RetroAchievements"). Uma DLL a parte (tools/build_ra.bat), com a biblioteca
// deles (rcheevos, MIT) dentro: o jogo a carrega se ela existir (native/runtime/wotm_ra.inc). O mesmo fonte da um programa de console
// (WOTM_RA_LOGIN) que faz o login: o jogador digita a senha nele, e so o nome e o token que o servidor devolve vao para o arquivo.
//
// Regras deles para recomps (docs.retroachievements.org/general/recomps-and-decomps): so modo casual (hardcore sempre desligado), as
// condicoes vem do servidor e quem as avalia e o rcheevos, User-Agent proprio, jogo identificado pelo hash do disco.
// Prototipo: modo espectador, nada e enviado; o encore faz as ja ganhas valerem de novo, para testar.
#include <windows.h>
#include <winhttp.h>

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <functional>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "rc_client.h"
#include "rc_consoles.h"
#include "rc_hash.h"

#ifndef WOTM_VERSION
#define WOTM_VERSION "0.0.0"
#endif

namespace
{
constexpr const wchar_t *kAgent = L"WotMRecompiled/" WOTM_VERSION L" (Windows)";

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
    HINTERNET s = WinHttpOpen(kAgent, WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, nullptr, nullptr, 0);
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
                 type = std::string(req->content_type ? req->content_type : "application/x-www-form-urlencoded"), cb, data] {
        Reply r = http(url, post, type);
        if (g_dump && (post.find("r=achievementsets") != std::string::npos || post.find("r=patch") != std::string::npos))
            std::ofstream(g_dir + "/ra_set.json", std::ios::binary) << r.body;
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

#ifndef WOTM_RA_LOGIN
// ------------------------------------------------------------------ DLL
namespace
{
using ReadFn = uint32_t (*)(uint32_t address, uint8_t *out, uint32_t n);
ReadFn g_read = nullptr;
rc_client_t *g_client = nullptr;
std::string g_iso;
bool g_loaded = false;

uint32_t readMemory(uint32_t a, uint8_t *out, uint32_t n, rc_client_t *) { return g_read(a, out, n); }

void onEvent(const rc_client_event_t *e, rc_client_t *)
{
    if (e->type == RC_CLIENT_EVENT_ACHIEVEMENT_TRIGGERED)
        std::fprintf(stderr, "[ra] CONQUISTA %u: %s (%u) - %s\n", e->achievement->id, e->achievement->title, e->achievement->points,
                     e->achievement->description);
    else if (e->type == RC_CLIENT_EVENT_SERVER_ERROR)
        std::fprintf(stderr, "[ra] erro do servidor: %s\n", e->server_error->error_message);
}

void onLoad(int result, const char *error, rc_client_t *c, void *)
{
    if (result != RC_OK)
    {
        std::fprintf(stderr, "[ra] set nao carregou: %s\n", error ? error : "?");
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
}

void onLogin(int result, const char *error, rc_client_t *c, void *)
{
    if (result != RC_OK)
    {
        std::fprintf(stderr, "[ra] login recusado: %s\n", error ? error : "?");
        return;
    }
    std::fprintf(stderr, "[ra] login feito\n");
    rc_client_begin_identify_and_load_game(c, RC_CONSOLE_PLAYSTATION_2, g_iso.c_str(), nullptr, 0, onLoad, nullptr);
}
} // namespace

extern "C" __declspec(dllexport) int wotmRaStart(ReadFn read, const char *iso, const char *dir)
{
    g_read = read;
    g_iso = iso;
    g_dir = dir;
    g_dump = std::getenv("WOTM_RA_DUMP") != nullptr;
    std::string user, token;
    std::ifstream f(iniPath());
    if (!std::getline(f, user) || !std::getline(f, token))
    {
        std::fprintf(stderr, "[ra] sem login (%s); rode o wotm_ra_login.exe\n", iniPath().c_str());
        return 0;
    }
    g_client = rc_client_create(readMemory, serverCall);
    rc_client_set_hardcore_enabled(g_client, 0);   // regra deles para recomps: nunca 1
    rc_client_set_spectator_mode_enabled(g_client, 1);
    rc_client_set_encore_mode_enabled(g_client, 1);
    rc_client_set_event_handler(g_client, onEvent);
    rc_client_enable_logging(g_client, RC_CLIENT_LOG_LEVEL_WARN, [](const char *m, const rc_client_t *) { std::fprintf(stderr, "[ra] %s\n", m); });
    rc_client_begin_login_with_token(g_client, user.c_str(), token.c_str(), onLogin, nullptr);
    return 1;
}

// Uma vez por quadro, sempre da mesma thread. blocked: trapacas em uso (as condicoes nao andam)
extern "C" __declspec(dllexport) void wotmRaFrame(int blocked)
{
    if (!g_client)
        return;
    pump();
    static int was = 0;
    if (blocked != was)
    {
        was = blocked;
        std::fprintf(stderr, "[ra] conquistas %s\n", blocked ? "paradas: trapaca ligada" : "de volta");
        if (!blocked && g_loaded)
            rc_client_reset(g_client);   // nada contado com a trapaca vale
    }
    if (g_loaded && !blocked)
        rc_client_do_frame(g_client);
    else
        rc_client_idle(g_client);
}

#else
// ------------------------------------------------------------------ wotm_ra_login.exe <pasta do settings.ini>
int main(int argc, char **argv)
{
    if (argc < 2)
    {
        std::puts("usage: wotm_ra_login <folder of settings.ini>");
        return 1;
    }
    g_dir = argv[1];
    char user[128] = {}, pass[256] = {};
    std::printf("RetroAchievements login\nThe password is sent only to retroachievements.org and is not saved.\n\nUser name: ");
    std::fflush(stdout);
    if (!std::fgets(user, sizeof(user), stdin))
        return 1;
    HANDLE in = GetStdHandle(STD_INPUT_HANDLE);
    DWORD mode = 0;
    if (!GetConsoleMode(in, &mode))   // so de um console: sem eco nao da para garantir em outro lugar
    {
        std::puts("run it in a console window");
        return 1;
    }
    std::printf("Password (hidden while you type): ");
    std::fflush(stdout);
    SetConsoleMode(in, mode & ~ENABLE_ECHO_INPUT);
    const bool ok = std::fgets(pass, sizeof(pass), stdin) != nullptr;
    SetConsoleMode(in, mode);
    std::puts("");
    user[std::strcspn(user, "\r\n")] = pass[std::strcspn(pass, "\r\n")] = 0;
    if (!ok || !*user || !*pass)
        return 1;
    static int done = 0;   // 1 feito, 2 falhou
    rc_client_t *c = rc_client_create([](uint32_t, uint8_t *, uint32_t, rc_client_t *) { return 0u; }, serverCall);
    rc_client_set_hardcore_enabled(c, 0);
    rc_client_begin_login_with_password(c, user, pass, [](int result, const char *error, rc_client_t *cl, void *) {
        const rc_client_user_t *u = rc_client_get_user_info(cl);
        if (result != RC_OK || !u)
        {
            std::printf("Login failed: %s\n", error ? error : "?");
            done = 2;
            return;
        }
        std::ofstream f(iniPath(), std::ios::trunc | std::ios::binary);
        f << u->username << '\n' << u->token << '\n';
        f.close();
        std::printf(f ? "Logged in as %s.\n" : "Logged in as %s, but the token could not be saved.\n", u->display_name);
        done = f ? 1 : 2;
    }, nullptr);
    SecureZeroMemory(pass, sizeof(pass));
    while (!done)
    {
        pump();
        Sleep(50);
    }
    rc_client_destroy(c);
    return done == 1 ? 0 : 1;
}
#endif
