// wotm_ra.inc: RetroAchievements (NATIVE.md, "RetroAchievements"). Carrega a wotm_ra.dll (native/ra/wotm_ra.cpp) ao lado do executavel,
// se ela existir, e a chama uma vez por sceGsSyncV na thread do EE com a leitura da RAM do jogo; atende os pedidos da aba ACHIEVEMENTS do
// painel (wotm_ra.h). WOTM_RA=0 desliga. Incluido pelo wotm_overrides.cpp depois dos modos, do wotm_custom.inc e do wotm_discord.inc.
#include "../wotm_ra.h"
#ifdef _WIN32
extern "C" __declspec(dllimport) void *__stdcall LoadLibraryA(const char *name);
extern "C" __declspec(dllimport) void *__stdcall GetProcAddress(void *module, const char *name);
#endif

namespace wotm_ra
{
using ReadFn = uint32_t (*)(uint32_t, uint8_t *, uint32_t);
const uint8_t *g_ram = nullptr;
void (*g_start)(ReadFn, const char *, const char *) = nullptr;
void (*g_frame)(const char *) = nullptr;
void (*g_login)(const char *, const char *) = nullptr;
void (*g_logout)() = nullptr;
void (*g_status)(WotmRaStatus *) = nullptr;
int (*g_unlock)(WotmRaUnlock *) = nullptr;
std::string g_iso, g_dir;   // o disco e a pasta do settings.ini

// Mapa do rcheevos para o PS2: 32 MB de RAM e, logo depois, os 16 KB do scratchpad. O que o jogo carrega acima dos 32 MB (os
// modelos dos monstros) nao existe nesse mapa.
uint32_t read(uint32_t a, uint8_t *out, uint32_t n)
{
    constexpr uint32_t kRam = 0x2000000u, kSpr = 0x4000u;
    if (a < kRam && n <= kRam - a)
        std::memcpy(out, g_ram + a, n);
    else if (const uint8_t *s = ps2GetScratchpadHostPtr(); s && a >= kRam && a - kRam < kSpr && n <= kSpr - (a - kRam))
        std::memcpy(out, s + (a - kRam), n);
    else
        return 0;
    return n;
}

// Um monstro custom na luta. Dos jogadores, pelo tipo e pelo traje; das CPUs, so com arquivos proprios ou skin de custom: um chefe do
// jogo tem o tipo e o traje do custom feito sobre ele
bool customInFight(uint8_t *rdram)
{
    constexpr uint32_t kMons = wotm_custom::kGameObj + wotm_custom::kMonsters;
    const uint32_t players = std::min(wotm_save::ramU32(rdram, wotm_discord::kNumPlayers), 4u);
    const uint32_t cpus = std::min(wotm_save::ramU32(rdram, wotm_custom::kGameObj + wotm_custom::kNumAIs), 12u);
    for (uint32_t i = 0; i < players; ++i)
        if (wotm_custom::customOf(rdram, wotm_save::ramU32(rdram, kMons + 4 * i)))
            return true;
    for (uint32_t i = 0; i < cpus; ++i)
        if (wotm_custom::ownFilesCustom(rdram, wotm_save::ramU32(rdram, kMons + 4 * (4 + i))))
            return true;
    return false;
}

// O que o jogo original nao tem e para as conquistas durante a luta; nullptr: valem
const char *blockedFight(uint8_t *rdram)
{
    if (wotm_arcade::g_on || wotm_arcade::g_armed)
        return "ARCADE MODE";
    if (wotm_lms::on())
        return "LAST MONSTER STANDING";
    if (wotm_training::g_on)
        return "TRAINING MODE";
    if (wotm_stages::g_active)
        return "CUSTOM STAGE";
    if (wotm_save::ramU32(rdram, wotm_discord::kMode) == 1u && wotm_save::ramU32(rdram, wotm_discord::kNumPlayers) > 1u)
        return "ADVENTURE WITH MORE THAN ONE PLAYER";
    return customInFight(rdram) ? "CUSTOM MONSTER IN THE FIGHT" : nullptr;
}

const char *blocked(uint8_t *rdram)
{
    if (g_wotmCheats.load(std::memory_order_relaxed) != 0u)
        return "A CHEAT IS ON";
    const int cheated = g_wotmCheated.load(std::memory_order_relaxed);
    if (cheated)
        return cheated == 1 ? "A CHEAT WAS USED IN THIS FIGHT" : "THE UNLOCKS WERE CHANGED BY A CHEAT. START THE GAME AGAIN";
    static const char *s_fight = nullptr;   // de meio em meio segundo, e no primeiro quadro da luta
    static int s_wait = 0;
    if (!wotm_discord::g_fight)
        s_fight = nullptr, s_wait = 0;
    else if (--s_wait <= 0)
        s_fight = blockedFight(rdram), s_wait = 30;
    return s_fight;
}

void poll(uint8_t *rdram)
{
    if (!g_frame)
        return;
    g_ram = rdram;
    static const bool s_noBlock = std::getenv("WOTM_RA_NOBLOCK") != nullptr;   // testes: vencer com a trapaca conta
    static bool s_started = false;
    if (!s_started)
        s_started = true, g_start(&read, g_iso.c_str(), g_dir.c_str());
    Shared &sh = shared();
    Request req;
    std::string user, password;
    {
        std::lock_guard<std::mutex> lk(sh.m);
        req = std::exchange(sh.request, kNone);
        user = sh.user;
        password = sh.password;
        wipe(sh.password);
    }
    if (req == kLogin)
        g_login(user.c_str(), password.c_str());
    else if (req == kLogout)
        g_logout();
    wipe(password);
    const char *why = s_noBlock ? nullptr : blocked(rdram);
    g_frame(why);
    WotmRaStatus st;
    g_status(&st);
    static WotmRaUnlock s_u;
    while (g_unlock(&s_u))
    {
        Unlock u{s_u.title, s_u.text, s_u.points, s_u.id >= kRaNoticeId, {s_u.badge, s_u.badge + s_u.badgeSize}};
        std::lock_guard<std::mutex> lk(sh.m);
        sh.unlocks.push_back(std::move(u));
    }
    std::lock_guard<std::mutex> lk(sh.m);
    sh.status = st;
    if (sh.blocked != (why ? why : ""))
        sh.blocked = why ? why : "";
}

void install()
{
    const char *e = std::getenv("WOTM_RA");
    if (e && *e == '0')
        return;
#ifdef _WIN32
    void *m = LoadLibraryA("wotm_ra.dll");
    if (!m)
        return;
    auto get = [m](auto &fn, const char *name) { return (fn = reinterpret_cast<std::remove_reference_t<decltype(fn)>>(GetProcAddress(m, name))) != nullptr; };
    if (!(get(g_start, "wotmRaStart") && get(g_login, "wotmRaLogin") && get(g_logout, "wotmRaLogout") && get(g_status, "wotmRaStatus") &&
          get(g_unlock, "wotmRaUnlock") && get(g_frame, "wotmRaFrame")))
    {
        g_frame = nullptr;
        std::fprintf(stderr, "[ra] wotm_ra.dll de outra versao\n");
        return;
    }
    const PS2Runtime::IoPaths &io = PS2Runtime::getIoPaths();
    g_iso = io.cdImage.string();
    g_dir = (io.mcRoot.empty() ? std::filesystem::current_path() : io.mcRoot.lexically_normal().parent_path()).string();
    std::lock_guard<std::mutex> lk(shared().m);
    shared().ready = true;
#endif
}
} // namespace wotm_ra
