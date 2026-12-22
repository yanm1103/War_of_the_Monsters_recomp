// wotm_ra.h: RetroAchievements, o que o painel (aba ACHIEVEMENTS, wotm_mainmenu.inc), o jogo (wotm_ra.inc) e a wotm_ra.dll
// (native/ra/wotm_ra.cpp) dividem. NATIVE.md, "RetroAchievements".
#pragma once
#include <cstdint>
#include <mutex>
#include <string>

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
}

namespace wotm_ra
{
enum Request { kNone, kLogin, kLogout };
// Tudo na thread do EE (panelInput e poll), menos as leituras do desenho: por isso o mutex
struct Shared
{
    std::mutex m;
    bool ready = false;         // a DLL esta carregada
    WotmRaStatus status{};
    std::string blocked;        // por que as conquistas estao paradas (ingles, maiusculas); vazio: valendo
    Request request = kNone;    // pedido do painel, atendido no proximo quadro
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
