// wotm_narrator.inc: narrador das selecoes (incluido por wotm_live.inc, antes do wotm_padsel.inc). Ao confirmar um monstro (telas 3 e
// 6 nativas, selecao de 3 e 4 jogadores) ou uma fase (tela 8 do jogo: o changeScreen(8, 99) da confirmacao, gancho no wotm_padsel.inc)
// toca o MP3 com o nome dele, junto com o som de confirmar do jogo (nao no lugar).
// Opcao NARRATOR da aba FEATURES do "Recompiled options" (WOTM_ANNOUNCER): 0 OFF, 1 GODZILLA SAVE THE EARTH (padrao, os MP3), 2 MONSTER
// CRY: no lugar do nome do monstro, o grito dele (o som do cinema de entrada da luta, do banco do monstro; playMonsterCry no
// wotm_snd.inc); monstro sem grito (Goliath Prime) fica em silencio; as fases ficam mudas.
//
// Arquivos <nome>.mp3 ou, na falta dele na mesma pasta, <nome>.wav: monstros (congar, robo47, togera, ultrav, preytor, kineticlops, magmo, raptros, agamo, zorgulon,
// goliathprime, cerebulon) e fases (levelName: midtownpark, gamblersgulch, rosdalecanyon, metrocity, ...), procurados nesta ordem: mods/<mod>/narrator/ (pasta mods/ de sempre: um mod pode trocar a voz), narrator/ ao lado do
// ELF e narrator/ na raiz do repo (a do build). Arquivo que falta: silencio e uma linha no log.
// Toca pelo raylib (LoadSound/PlaySound, WAV e MP3 ligados no build do raylib), no volume mestre dos efeitos do jogo (grupo 0 do som nativo,
// a mesma curva quadratica do 989snd). Um narrador por vez: o nome novo corta o anterior.
#include <filesystem>
#include <map>
#include <mutex>
#include <string>

namespace wotm_narrator
{
namespace fs = std::filesystem;

static std::mutex g_m;
static std::map<std::string, Sound> g_sounds;   // por nome do arquivo; Sound vazio (frameCount 0) = nao achado
static Sound *g_playing = nullptr;

// Arquivos de cada monstro (indice do jogo, m_monsterSel >> 5), na ordem de preferencia
static const char *const *namesOf(int monster)
{
    static const char *const kNone[] = {nullptr};
    static const char *const kNames[16][3] = {
        {nullptr},           {"congar", nullptr},  {"robo47", nullptr},      {"togera", nullptr},
        {"ultrav", nullptr}, {"preytor", nullptr}, {nullptr},                {"kineticlops", nullptr},
        {"magmo", nullptr},  {"raptros", nullptr}, {"agamo", nullptr},       {"zorgulon", nullptr},
        {nullptr},           {"goliathprime", "assboss", nullptr},           {nullptr},
        {"cerebulon", nullptr}};
    return monster >= 0 && monster < 16 ? kNames[monster] : kNone;
}

static fs::path findFile(const std::string &name)
{
    std::error_code ec;
    static const char *const kExts[] = {".mp3", ".wav"};
    for (const char *ext : kExts)
    {
        const std::string host = wotm::mods::Registry::get().hostPath("NARRATOR/" + name + ext);
        if (!host.empty())
            return host;
    }
    const fs::path modsDir = wotm::mods::Registry::get().dir();
    const fs::path dirs[] = {modsDir.empty() ? fs::path{} : modsDir.parent_path() / "narrator",
                             fs::path(__FILE__).parent_path().parent_path().parent_path() / "narrator"};   // native/runtime -> raiz do repo
    for (const fs::path &d : dirs)
        for (const char *ext : kExts)
            if (!d.empty() && fs::is_regular_file(d / (name + ext), ec))
                return d / (name + ext);
    return {};
}

static Sound *soundOf(const std::string &name)
{
    auto it = g_sounds.find(name);
    if (it == g_sounds.end())
    {
        Sound s{};
        const fs::path p = findFile(name);
        if (!p.empty())
            s = LoadSound(p.string().c_str());
        if (s.frameCount == 0)
            std::fprintf(stderr, "[narrador] %s (.mp3/.wav) %s\n", name.c_str(), p.empty() ? "nao achado" : "ilegivel");
        else
            std::fprintf(stderr, "[narrador] %s\n", p.string().c_str());
        it = g_sounds.emplace(name, s).first;
    }
    return it->second.frameCount ? &it->second : nullptr;
}

// Volume mestre dos efeitos (0..0x400) -> 0..1, com a curva do 989snd
static float effectsVolume()
{
#if defined(WOTM_HAVE_SND)
    const float f = float(wotm::snd::Engine::get().masterVolume(0)) / float(0x400);
    return std::clamp(f * f, 0.f, 1.f);
#else
    return 1.f;
#endif
}

// Arquivo de cada fase (Shell::m_levelNum, GameLevelNames; GLOSSARY.md, "Fases"). As de teste da equipe (17..24) nao tem.
static const char *levelName(int level)
{
    static const char *const kLevels[28] = {
        nullptr,         "midtownpark",     "gamblersgulch", "rosdalecanyon", "metrocity",  "centuryairfield", "atomicisland",
        "baytown",       "clubcaldera",     "tsunopolis",    "ufo",           "capitol",    "training",        "lakepowell",
        "minibaytown",   "volcano",         "tokyodeathmatch", nullptr,       nullptr,      nullptr,           nullptr,
        nullptr,         nullptr,           nullptr,         nullptr,         "dodgeball",  "bigshot",         "crushorama"};
    return level >= 0 && level < 28 ? kLevels[level] : nullptr;
}

// Toca o primeiro arquivo achado da lista (terminada em nullptr), so na opcao GODZILLA SAVE THE EARTH. Chamado da thread do EE.
static void play(const char *const *names)
{
    if (wotm::settings::get(wotm::settings::Announcer) != 1 || !IsAudioDeviceReady())
        return;
    std::lock_guard<std::mutex> lk(g_m);
    Sound *s = nullptr;
    for (const char *const *n = names; *n && !s; ++n)
        s = soundOf(*n);
    if (!s)
        return;
    if (g_playing && IsSoundPlaying(*g_playing))
        StopSound(*g_playing);
    SetSoundVolume(*s, effectsVolume());
    PlaySound(*s);
    g_playing = s;
}

// MONSTER CRY: o grito do monstro no lugar do nome (corta o MP3 que estiver tocando; sem grito, silencio). false = outra opcao, vale o MP3.
// `bank`: o .BNK proprio de uma skin ou de um custom (vazio = o do tipo, do disco)
static bool cry(int monster, const std::filesystem::path &bank = {})
{
    if (wotm::settings::get(wotm::settings::Announcer) != 2)
        return false;
    std::lock_guard<std::mutex> lk(g_m);
    if (g_playing && IsSoundPlaying(*g_playing))
        StopSound(*g_playing);
#if defined(WOTM_HAVE_SND)
    wotm_snd_hooks::playMonsterCry(monster, bank);
#else
    (void)monster;
    (void)bank;
#endif
    return true;
}

// Monstro confirmado (indice do jogo, m_monsterSel >> 5) num traje: o "narrator" da skin (skin.json), depois o do custom `cu`
// (monster.json), depois o do tipo. Com MONSTER CRY, o grito do banco da skin, do custom ou do tipo.
static void announceCostume(int monster, int costume, const wotm::mods::Custom *cu = nullptr)
{
    const wotm::mods::Skin *k = costume >= 4 ? wotm::mods::Registry::get().skinByIndex(monster, costume) : nullptr;
    if (cry(monster, k && !k->bank.empty() ? k->bank : cu ? cu->bank : std::filesystem::path{}))
        return;
    const char *const *t = namesOf(monster);
    const char *names[5] = {};
    int n = 0;
    if (k && !k->narrator.empty())
        names[n++] = k->narrator.c_str();
    if (cu && !cu->narrator.empty())
        names[n++] = cu->narrator.c_str();
    for (int i = 0; t[i] && n < 4; ++i)
        names[n++] = t[i];
    play(names);
}

// Nome da fase (m_levelNum), na confirmacao da selecao de fase. Vaga de fase custom: o "narrator" do stage.json (sem ele, calado).
static void announceLevel(int level)
{
    const wotm::mods::Stage *st = wotm::mods::Registry::get().stageBySlot(level);
    const char *const names[] = {st ? (st->narrator.empty() ? nullptr : st->narrator.c_str()) : levelName(level), nullptr};
    if (names[0])
        play(names);
}
} // namespace wotm_narrator
