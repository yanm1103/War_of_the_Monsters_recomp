// wotm_ra.inc: RetroAchievements (prototipo; NATIVE.md, "RetroAchievements"). Carrega a wotm_ra.dll (native/ra/wotm_ra.cpp) ao lado do
// executavel, se ela existir, e a chama uma vez por sceGsSyncV na thread do EE com a leitura da RAM do jogo. So com WOTM_RA=1.
// Incluido pelo wotm_overrides.cpp.
#ifdef _WIN32
extern "C" __declspec(dllimport) void *__stdcall LoadLibraryA(const char *name);
extern "C" __declspec(dllimport) void *__stdcall GetProcAddress(void *module, const char *name);
#endif

namespace wotm_ra
{
using ReadFn = uint32_t (*)(uint32_t, uint8_t *, uint32_t);
using StartFn = int (*)(ReadFn, const char *, const char *);
using FrameFn = void (*)(int);
const uint8_t *g_ram = nullptr;
StartFn g_start = nullptr;
FrameFn g_frame = nullptr;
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

void poll(const uint8_t *rdram)
{
    if (!g_frame)
        return;
    g_ram = rdram;
    static const bool s_noBlock = std::getenv("WOTM_RA_NOBLOCK") != nullptr;   // testes: vencer com a trapaca conta
    static bool s_started = false, s_ok = false;
    if (!s_started)
        s_started = true, s_ok = g_start && g_start(&read, g_iso.c_str(), g_dir.c_str());
    if (s_ok)
        g_frame(!s_noBlock && (g_wotmCheats.load(std::memory_order_relaxed) != 0u || g_wotmCheated.load(std::memory_order_relaxed) != 0));
}

void install()
{
    const char *e = std::getenv("WOTM_RA");
    if (!e || e[0] != '1')
        return;
#ifdef _WIN32
    if (void *m = LoadLibraryA("wotm_ra.dll"))
    {
        g_start = reinterpret_cast<StartFn>(GetProcAddress(m, "wotmRaStart"));
        g_frame = reinterpret_cast<FrameFn>(GetProcAddress(m, "wotmRaFrame"));
    }
#endif
    const PS2Runtime::IoPaths &io = PS2Runtime::getIoPaths();
    g_iso = io.cdImage.string();
    g_dir = (io.mcRoot.empty() ? std::filesystem::current_path() : io.mcRoot.lexically_normal().parent_path()).string();
    std::fprintf(stderr, "[ra] wotm_ra.dll %s\n", g_frame ? "carregada" : "nao achada");
}
} // namespace wotm_ra
