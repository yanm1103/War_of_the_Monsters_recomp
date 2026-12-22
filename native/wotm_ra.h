// wotm_ra.h: RetroAchievements, o que o painel (aba ACHIEVEMENTS, wotm_mainmenu.inc), o jogo (wotm_ra.inc) e a wotm_ra.dll
// (native/ra/wotm_ra.cpp) dividem. NATIVE.md, "RetroAchievements".
#pragma once
#include <cstdint>
#include <deque>
#include <mutex>
#include <string>
#include <vector>

extern "C"
{
enum WotmRaState { kRaLoggedOut, kRaConnecting, kRaLoggedIn };
struct WotmRaStatus
{
    int32_t state;              // WotmRaState
    uint32_t unlocked, total;   // conquistas da conta neste jogo; total 0: o set ainda nao carregou
    char user[64];
    char error[160];            // ultimo erro, em ingles; vazio sem erro
};
constexpr uint32_t kRaNoticeId = 101000000u;   // deste id em diante: avisos do servidor ("Unknown Emulator") no formato de conquista
struct WotmRaUnlock             // uma conquista desbloqueada (wotmRaUnlock)
{
    uint32_t id, points;
    char title[128], text[384];
    uint32_t badgeSize;         // PNG do emblema; 0: nao chegou
    uint8_t badge[128 * 1024];
};
}

namespace wotm_ra
{
enum Request { kNone, kLogin, kLogout };
struct Unlock
{
    std::string title, text;
    uint32_t points = 0;
    bool notice = false;        // aviso do servidor deles (kRaNoticeId), nao uma conquista
    std::vector<uint8_t> badge;
};
// Tudo na thread do EE (panelInput e poll), menos as leituras do desenho e a fila do pop-up: por isso o mutex
struct Shared
{
    std::mutex m;
    bool ready = false;         // a DLL esta carregada
    WotmRaStatus status{};
    std::string blocked;        // por que as conquistas estao paradas (ingles, maiusculas); vazio: valendo
    Request request = kNone;    // pedido do painel, atendido no proximo quadro
    std::deque<Unlock> unlocks;   // conquistas esperando o pop-up (a janela tira, wotm_rapopup.inc)
    std::string user, password;   // do kLogin; a senha e apagada assim que vai para a DLL
};
inline Shared &shared()
{
    static Shared s;
    return s;
}
// Apaga o texto da memoria antes de solta-lo (a senha)
inline void wipe(std::string &s)
{
    s.resize(s.capacity());
    for (volatile char *p = s.data(), *e = p + s.size(); p != e; ++p)
        *p = 0;
    s.clear();
}
} // namespace wotm_ra
