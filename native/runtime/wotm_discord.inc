// wotm_discord.inc: o que o cartao do Discord mostra (NATIVE.md, "Discord Rich Presence"; opcao DISCORD RICH PRESENCE da aba FEATURES,
// WOTM_DISCORD). Le o Shell da RAM na thread do EE, uma vez por segundo, e entrega ao wotm_discord.hpp, que fala com o Discord.
// Incluido pelo wotm_overrides.cpp depois dos modos (arcade, last monster standing, treino) e do wotm_save.inc (nomes).
#include "../wotm_discord.hpp"

namespace wotm_discord
{
constexpr uint32_t kShell = wotm::sym::shellInfo;
constexpr uint32_t kMonsterSel = kShell + 0x2938, kLevelNum = kShell + 0x2BB0, kNumPlayers = kShell + 0x2BB4,
                   kCostume = kShell + 0x2BE0, kMode = kShell + 0x2C10;

// Luta (rtMain) ou menus (userintMain). O m_inSession do Shell nao serve: vale 1 no primeiro menu depois do boot
bool g_fight = false;
PS2Runtime::RecompiledFunction g_origUserint = nullptr;

const char *modeName(uint32_t mode)
{
    switch (mode)
    {
    case 1: return "Adventure";
    case 2: case 3: return "Free-for-all";
    case 4: return "Endurance";
    case 6: return "Elimination";
    case 7: case 8: case 9: return "Minigame";
    default: return "In a fight";
    }
}

std::string details(const uint8_t *rdram, uint32_t players)
{
    std::string s;
    if (wotm_arcade::g_on)
        s = "Arcade: fight " + std::to_string(wotm_arcade::g_run.fight + 1) + " of " + std::to_string(wotm_arcade::kFights);
    else if (wotm_arcade::g_armed)   // a carga da primeira luta, antes do sorteio
        s = "Arcade";
    else if (wotm_lms::on() || wotm_lms::g_armed)
        s = "Last Monster Standing";
    else if (wotm_training::g_on || wotm_training::g_menuArmed)
        s = "Training";
    else
        s = modeName(wotm_save::ramU32(rdram, kMode));
    if (players > 1)
        s += " (" + std::to_string(players) + " players)";
    return s;
}

uint32_t costumeOf(const uint8_t *rdram, uint32_t player)
{
    return player < 2 ? wotm_save::ramU32(rdram, kCostume + 4 * player) : wotmMultiCostume(static_cast<int>(player));
}
std::string monsterOf(const uint8_t *rdram, uint32_t player)
{
    return wotm_save::monsterTitle(wotm_save::ramU32(rdram, kMonsterSel + 4 * player) >> 5, costumeOf(rdram, player));
}
std::string stageOf(const uint8_t *rdram)
{
    return wotm_stages::g_active ? wotm_stages::g_active->name : wotm_save::levelTitle(rdram, wotm_save::ramU32(rdram, kLevelNum));
}

// Imagem grande: a fase; pequena: o monstro do jogador 1. Os nomes sao os dos PNGs do tools/discord_pics.py. Fase ou monstro custom
// (e os chefes, sem retrato na selecao): a interrogacao da RANDOM. Fase sem foto (minigames): o icone do app.
void pictures(const uint8_t *rdram, wotm::discord::Presence &p)
{
    static const char *const kMonster[] = {nullptr, "congar", "robo47", "togera", "ultrav", "preytor", nullptr, "kineticlops",
                                           "magmo", "raptros", "agamo", "zorgulon"};
    const std::string stage = wotm::settings::armyStageId(static_cast<int>(wotm_save::ramU32(rdram, kLevelNum)));
    if (!wotm_stages::g_active && stage.empty())
        return;
    p.large = "stage_" + (wotm_stages::g_active ? std::string("random") : stage);
    p.largeText = stageOf(rdram);
    const uint32_t mon = wotm_save::ramU32(rdram, kMonsterSel) >> 5;
    const bool own = mon < std::size(kMonster) && kMonster[mon] && !wotm_save::customOfCostume(mon, costumeOf(rdram, 0));
    p.small = std::string("monster_") + (own ? kMonster[mon] : "random");
    p.smallText = monsterOf(rdram, 0);
}

// "Togera on Midtown Park"; com mais jogadores, "Togera, Congar on ..."
std::string state(const uint8_t *rdram, uint32_t players)
{
    std::string s;
    for (uint32_t i = 0; i < players; ++i)
    {
        const std::string name = monsterOf(rdram, i);
        if (!name.empty() && name != "?")
            s += (s.empty() ? "" : ", ") + name;
    }
    const std::string level = stageOf(rdram);
    return s.empty() ? level : s + " on " + level;
}

// Uma vez por vsync do jogo (syncVTapped)
void poll(const uint8_t *rdram)
{
    static int s_wait = 0;
    static const int64_t s_boot = static_cast<int64_t>(std::time(nullptr));
    static wotm::discord::Presence s_last;
    if (--s_wait > 0)
        return;
    s_wait = 60;
    wotm::discord::Presence p;
    if (g_fight)
    {
        const uint32_t players = std::clamp<uint32_t>(wotm_save::ramU32(rdram, kNumPlayers), 1u, 4u);
        p.details = details(rdram, players);
        p.state = state(rdram, players);
        pictures(rdram, p);
        // o relogio e o desta luta: so recomeca quando o texto muda
        p.start = p.details == s_last.details && p.state == s_last.state ? s_last.start : static_cast<int64_t>(std::time(nullptr));
    }
    else
    {
        p.details = "In the menus";
        p.start = s_boot;
    }
    if (p == s_last)
        return;
    s_last = p;
    wotm::discord::client().set(p);
}

void userintHook(uint8_t *rdram, R5900Context *ctx, PS2Runtime *runtime)
{
    if (ctx->pc == wotm::fn::userintMain__Fv)
    {
        g_fight = false;
        if (g_wotmCheated == 1)   // as conquistas voltam (wotm_ra.inc)
            g_wotmCheated = 0;
    }
    g_origUserint(rdram, ctx, runtime);
}

void install(PS2Runtime &runtime)
{
    if ((g_origUserint = runtime.lookupFunction(wotm::fn::userintMain__Fv)))
        runtime.registerFunction(wotm::fn::userintMain__Fv, &userintHook);
}
} // namespace wotm_discord
