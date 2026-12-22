// Trapacas de debug do runtime: bits de g_wotmCheats (definido em native/runtime/wotm_overrides.cpp).
// A janela (menu F1 de wotm_live.inc) escreve; a thread do EE (hook de Monster::update/takeDamage) le e aplica nos jogadores.
#pragma once
#include <atomic>
#include <cstdint>

constexpr uint32_t kCheatInvincible = 1u << 0;    // takeDamage nao age no jogador
constexpr uint32_t kCheatStamina1 = 1u << 1;      // campo de 2 bits: 0 normal, 1 cheia, 2 furia
constexpr uint32_t kCheatStaminaMask = 3u << 1;
constexpr uint32_t kCheatSpecial = 1u << 3;       // especial sempre liberado
constexpr uint32_t kCheatCloak = 1u << 4;         // CLOAK sempre ligado
constexpr uint32_t kCheatGod = 1u << 5;           // m_godMode do proprio jogo

extern std::atomic<uint32_t> g_wotmCheats;
// Trapaca de uma vez (vencer, derrubar, destravar ou travar tudo) usada: para as conquistas (wotm_ra.inc). 1 = ate a volta aos menus,
// 2 = ate fechar o jogo (o save mudou)
inline std::atomic<int> g_wotmCheated{0};
extern std::atomic<bool> g_wotmCheatWin;          // pedido de "vencer a luta" (consumido no quadro seguinte)
// Pedido de "matar": mascara de jogadores (bit i = m_monsters[i], i 0..3; 0 = nenhum pedido). Consumido no quadro seguinte:
// cada jogador vivo da mascara leva um takeDamage que o derruba (o caminho normal da morte: vidas, renascer, sair).
extern std::atomic<uint32_t> g_wotmCheatKill;
// Alvo do "matar" no menu F1 e na aba CHEATS do painel: 0 todos os jogadores, 1..4 so P1..P4
extern std::atomic<int> g_wotmCheatKillWho;
