"""Animacoes de Godzilla: Save the Earth (PS2) como `clips.json` do `tools/retarget.py --own`: o corpo do STE move-se com os
movimentos que o STE deu a ele, no lugar dos do Togera.

  python tools/ste/ste_clips.py <iso> <Godzilla2k.cmp> <clips.json> [--ids 90,1,2] [--list]

Cada clipe e `a<id>` (id de animacao do WotM, docs/ANIM_IDS.md), 60 quadros por segundo, com o mundo de cada junta na cena do
.dae que `export_dae.py` grava (mesmos eixos, mesmas unidades, mesmos nomes de junta). `ID_MAP` diz que animacao do STE vira
cada id; o ciclo (andar, correr, idle) amostra [0, 1) para o laco fechar sem repetir o quadro. Outro monstro (Godzilla90s.cmp):
o `PROFILES` dele troca o que muda.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ste_model as S
import skeleton as K
import anim as A

FPS = 60.0

LAID_UP = {'turn': [90, 0, 0], 'shift': [0, 62.3, 15.1]}        # de costas (80, 86)
LAID_DOWN = {'turn': [-90, 0, 0], 'shift': [0, -63.3, 17.5]}    # de bruços (81, 85)
# Raptros (base que voa), medido do mesmo jeito: desvio medio 2,6 (de costas) e 1,5 (de bruços) em 74 ossos
LAID_UP_RAPTROS = {'turn': [90, 0, 0], 'shift': [0, 34.4, 6.8]}
LAID_DOWN_RAPTROS = {'turn': [-90, 0, 0], 'shift': [0, -30.9, 15.8]}

NAT = {'settle': True, 'maxtravel': 40.0}   # golpe inteiro: sem a deriva da raiz, avanco ate 40 unidades

# id do WotM -> (nome da animacao no STE, ciclo?, duracao em s ou None = a do STE[, opcoes]). So entra o que foi conferido olhando.
# Opcoes: 'laid' (retarget --own), 'still' (2 quadros iguais, o 1o do clipe), 'settle' (tira a deriva da raiz de um clipe unico),
# 'face' (o clipe termina com a frente da pose parada: {'from': u} desvira de u ate o fim, 'dir': +1/-1 fecha a volta nesse
# sentido, 'ease': 'out' desvira rapido no comeco, 'in': u desfaz ate u o giro com que o clipe do STE comeca), 'turn' (o giro
# sai do clipe e vai para o rootTurn do jogo), 'knots' (a deformacao do tempo dada a mao; vence a que o 'strike' acharia),
# 'land' ({'from': u, 'to': u}: o golpe do STE termina voando; entre os dois instantes a pose volta a do parado, com os pes no chao),
# 'maxtravel' (o maior afastamento da raiz em relacao ao comeco, em unidades; o resto do avanco do STE sai).
ID_MAP = {
    90: ('NORMAL_IDLE', True, None),
    95: ('NORMAL_IDLE', True, None),   # idle com pouca vida: o STE nao tem; o do Togera retargetado deixa os pes no ar
    96: ('NORMAL_IDLE', True, None),   # idle com o especial cheio (o do treino): o do Togera solta poeira do pe esquerdo
    1: ('WALK', True, None),
    2: ('RUN', True, None),
    92: ('TAUNT', False, None),
    130: ('VICTORY', False, None),
    131: ('ROAR', False, None),
    142: ('STUNNED', True, None),       # tonto (estrelas): fecha o ciclo
    74: ('TAZED', True, None),          # chocado: tremor curto que fecha o ciclo
    60: ('BLOCK', True, None),          # bloqueio: guarda que fecha o ciclo
    160: ('ATOMICBREATH_CHARGE_FULL', False, 1.2),   # especial, preparo: o STE leva 3,3 s; termina perto da pose do sopro
    161: ('ATOMICBREATH_FIRE', True, None),          # especial, sopro: fecha o ciclo (162, o fim do sopro, fica com a base)
    # reacoes a dano: o jogo estica a animacao ao tempo do tranco (StateRecoil::transitionInto chama animationSetTotalRunFrames).
    # O lado e o do movimento da cabeca no STE (+x = direita do monstro), nao o do nome da animacao.
    70: ('JERKBACK_B_BODY', False, None),   # golpe de frente: empurrado para tras (e a reacao padrao)
    69: ('STAGGER_F_BODY', False, None),    # golpe por tras: empurrado para a frente
    67: ('JERKBACK_R_HEAD', False, None),   # empurrado para +x
    68: ('JERKBACK_L_HEAD', False, None),   # empurrado para -x
    71: ('BLOCKHIT_F_HIGH_STAND', False, None),      # golpe bloqueado
    77: ('BLOCK_HEAVY_BODY_FORWARD', False, None),   # golpe forte bloqueado: empurrado para tras
    # caido: o jogo deita o monstro (gira a pose guardada em pe e a desloca); o clipe e a pose vista no chao e "laid" a desfaz.
    # Valores medidos no Togera: 1o quadro do levantar (87/88) contra o fim de 85/86 girado Rx(+-90), 31 ossos, desvio < 2.
    80: ('KOED_FACEUP_IDLE', False, None, {'laid': LAID_UP}),
    81: ('KOED_FACEDOWN_IDLE', False, None, {'laid': LAID_DOWN}),
    85: ('KOED_FACEDOWN_IDLE', False, None, {'laid': LAID_DOWN, 'still': True}),   # pouso, 2 quadros (o jogo estica a 60)
    86: ('KOED_FACEUP_IDLE', False, None, {'laid': LAID_UP, 'still': True}),
    87: ('KOED_FACEDOWN_GETUP', False, None, {'settle': True}),        # levantar de bruços (o jogo estica a 60 campos)
    88: ('KOED_FACEUP_GETUP_ATTACK', False, None, {'settle': True, 'face': {'from': 0.6}}),   # de costas: so esta comeca na pose deitada (o rolar nao encadeia)
    120: ('SLUMP', False, None),            # morte em pe: cai de frente e termina na pose de KOED_FACEDOWN_IDLE
    # pulo: o STE tem um unico JUMP_UP com o arco inteiro; o WotM divide em fases (StateJump) e a altura vem da fisica, entao cada
    # fase e um trecho do JUMP_UP (u = fracao da animacao) e a subida da raiz encolhe para ~0,43 (o Togera embute +40 de altura).
    30: ('JUMP_UP', False, 20 / 60.0, {'segs': [(0.50, 0.63, 0.55), (0.0, 0.10, 0.45)], 'fade': 0.25, 'zscale': 0.43}),   # agacha e impulsiona
    33: ('JUMP_UP', True, 40 / 60.0, {'segs': [(0.12, 0.30, 1.0)], 'pingpong': True, 'zscale': 0.43}),                    # subindo (camada)
    34: ('JUMP_UP', True, 40 / 60.0, {'segs': [(0.30, 0.40, 1.0)], 'pingpong': True, 'zscale': 0.43}),                    # descendo
    35: ('JUMP_UP', False, 0.5, {'segs': [(0.38, 0.62, 1.0)], 'zscale': 0.43}),    # impacto do pouso (camada): do ar ao agachado
    39: ('JUMP_UP', False, 0.5, {'segs': [(0.62, 0.96, 1.0)]}),                    # recupera o pouso: do agachado a pe
    # objetos: o jogo agarra o objeto entre 80% e 95% do pegar (StatePickUp, estica a 30 quadros) e solta no arremesso em
    # 45% (StateThrow, estica a 60), 35% (2 maos, 0x37), 38% (monstro) e 50% (dardo): o gesto do STE e deformado para que a
    # mao chegue ao chao / passe a velocidade maxima nesse ponto (knots = [(saida, entrada)]).
    41: ('1HAND_PICKUP', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.87, 0.38), (1, 0.60)]}),            # pegar do chao (1 mao)
    42: ('LIFT2HAND', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.87, 0.42), (1, 0.60)]}),               # pegar objeto grande (2 maos)
    49: ('CATCH_1HAND', False, 0.5, {'settle': True}),                                                     # pegar no ar
    52: ('1HAND_THROW', False, 1.0, {'settle': True, 'knots': [(0, 0), (0.45, 0.50), (1, 1)]}),                # jogar objeto de 1 mao (solta em 45%)
    54: ('1HAND_THROW', False, 0.4, {'settle': True, 'knots': [(0, 0), (0.50, 0.50), (1, 1)]}),                # dardo (solta em 50%)
    55: ('THROW_2HAND', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),                # jogar com 2 maos no alvo (35-38%)
    56: ('THROW_2HAND_OBJECT', False, 40 / 60.0, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),   # jogar com 2 maos para a frente
    # movimento: andar e correr de costas = o ciclo ao contrario;
    # o pisao acerta em 50% (StateStompAttack) e o STOMP tem os dois pes no chao em ~46%; os levantares atacando e a morte
    # deitada comecam na pose deitada do levantar (87/88), sem `laid` (o jogo nao inclina o monstro nesses).
    7: ('WALK', True, None, {'reverse': True}),
    8: ('RUN', True, None, {'reverse': True}),
    240: ('STOMP', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.5, 0.46), (1, 1)]}),
    241: ('STOMP', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.5, 0.46), (1, 1)]}),
    242: ('KOED_FACEDOWN_GETUP_ATTACK', False, 50 / 60.0, {'settle': True, 'face': {'from': 0.6}}),
    243: ('KOED_FACEUP_GETUP_ATTACK', False, 50 / 60.0, {'settle': True, 'face': {'from': 0.6}}),
    121: ('KNOCKDOWN_FACEDOWN_FINISH', False, 2.0, {'knots': [(0, 0), (0.4, 1), (1, 1)]}),   # morte deitada de bruços: estrebucha e fica
    122: ('KNOCKDOWN_FACEUP_FINISH', False, 2.0, {'knots': [(0, 0), (0.3, 1), (1, 1)]}),
    # agarrar (StateGrapple: pega a vitima entre 50% e 60% do alcance; StateGrappleOHAttack: o golpe acerta em 50%): o LIFT
    # termina com as maos no alto e o DROP comeca ai, entao o golpe na vitima erguida e o DROP, com a batida da mao em 50%.
    170: ('GRAB', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.55, 0.42), (1, 1)]}),     # esticar o braco para pegar
    185: ('GRAB', False, 20 / 60.0, {'settle': True, 'knots': [(0, 0), (0.55, 0.42), (1, 1)]}),   # agarrar no vazio
    171: ('LIFT', False, 0.5, {'settle': True}),                                              # erguer a vitima
    177: ('DROP', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.5, 0.18), (1, 0.5)]}),    # bater com a vitima erguida
    186: ('DROP', False, 1.0, {'settle': True, 'knots': [(0, 0), (0.5, 0.18), (1, 0.5)]}),    # golpe final (especial)
    174: ('LIFTED', True, None),             # vitima: segurada no ar pelo agressor
    172: ('LIFTING_OBJECT', True, None),     # parado segurando objeto grande ou monstro
    173: ('WALK_LIFTING_OBJECT', True, None),   # andar/correr carregando
    # golpes: a animacao inteira do STE, no ritmo dele (o .CHR proprio do mod da a velocidade, a janela do acerto e o resto;
    # mods/_godzilla2000_ste_src/moves.json e tools/chr_moves.py); sem a deriva da raiz, com o avanco limitado e terminando de frente.
    # A janela de acerto do STE (tools/ste/ste_moves.py) vai no comentario: o 'face' desvira depois dela. Fora: TAIL_REVERSAL e
    # TAIL_SLAM acertam atras (a ponta da cauda nao passa pela frente; no STE sao golpes de costas para o oponente) e a
    # TAILSWEEP, lenta demais.
    10: ('JAB_R', False, None, dict(NAT, face={'from': 0.41})),              # Jab_right, 7-41%
    11: ('JAB_L', False, None, dict(NAT, face={'from': 0.34})),              # Jab_left, 7-34%
    13: ('KICK3', False, None, dict(NAT, face={'from': 0.30})),              # Kick, 13-30%
    14: ('KICK', False, None, dict(NAT, face={'from': 0.31})),               # Kick2, 14-31%
    17: ('HMMR_FIN', False, None, dict(NAT, face={'from': 0.49})),           # Hammer, 33-49%
    15: ('OVERHAND', False, None, dict(NAT, face={'from': 0.50})),           # Overhand, 31-50%
    # Double Swipe: tres acertos no STE (13-21%, 28-36%, 61-72%) e o jogo so acerta uma vez por golpe: tres trechos encadeados
    # (16, 20, 23), cada um com o seu acerto; o trecho seguinte comeca na pose em que o anterior termina.
    16: ('DOUBLE_SWIPE_HOOK2', False, 2.2 * 0.25, dict(NAT, knots=[(0, 0), (1, 0.25)])),
    20: ('DOUBLE_SWIPE_HOOK2', False, 2.2 * 0.25, dict(NAT, knots=[(0, 0.25), (1, 0.50)])),
    23: ('DOUBLE_SWIPE_HOOK2', False, 2.2 * 0.50, dict(NAT, knots=[(0, 0.50), (1, 1.0)])),
    18: ('KICK_2FT', False, None, dict(NAT, face={'from': 0.48})),           # Double Kick, 39-48%
    21: ('TAIL_SNAP', False, None, dict(NAT, face={'from': 0.25})),          # Tail_snap, 12-25%
    19: ('COMBO_BITE', False, None, dict(NAT, face={'in': 0.30, 'from': 0.43})),   # Combo_Bite, 30-43%
    12: ('TAIL_FULL_SPIN', False, None, dict(NAT, face={'from': 0.62, 'dir': 1, 'ease': 'out'})),   # Tail_Full_Spin, 34-62%
    24: ('TAIL_UPPERCUT', False, None, dict(NAT, face={'from': 0.37})),      # Tail_uppercut, 26-37%
    22: ('UPPERCUT', False, None, dict(NAT, face={'from': 0.39})),           # Uppercut, 29-39%
}

# Outros monstros do STE sobre o mesmo corpo do Togera: o que muda no ID_MAP (o do Godzilla 2000), pelo nome do bundle
# (Godzilla90s.cmp). None = o id fica com a animacao do Togera retargetada. As animacoes que so mudam de nome ou de ritmo
# entram aqui; as do mesmo nome e mesmo movimento vem do ID_MAP.
PROFILES = {
    'Godzilla90s': {
        92: ('TAUNT_02', False, None),
        160: ('ATOMICBREATH_CHARGE', False, 1.2),
        77: ('BLOCKHIT_F_HIGH_STAND', False, None),      # nao tem BLOCK_HEAVY_*: o bloqueio comum (empurra para tras)
        87: ('KOED_FACEDOWN_GETUP_FAST', False, None, {'settle': True}),   # comeca na pose de KOED_FACEDOWN_IDLE (desvio 4)
        56: ('THROW_OBJECT', False, 40 / 60.0, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),
        172: ('LIFTING_IDLE_OBJECT', True, None),
        # DROP de 3,17 s (o do 2000 tem 2,0): a mao bate no chao em ~15% (no 2000, 18%); o resto e o mesmo 1,0 s do 2000
        177: ('DROP', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.5, 0.15), (1, 0.32)]}),
        186: ('DROP', False, 1.0, {'settle': True, 'knots': [(0, 0), (0.5, 0.15), (1, 0.32)]}),
        # golpes (mods/_godzilla90s_ste_src/moves.json): janela de acerto do STE no comentario
        10: ('JAB_R', False, None, dict(NAT, face={'from': 0.41})),              # Jab_right, 7-41%
        11: ('JAB_L', False, None, dict(NAT, face={'from': 0.25})),              # Jab_left, 16-25%
        13: ('KICK2', False, None, dict(NAT, face={'from': 0.31})),              # Kick, 14-31%
        14: ('KICK', False, None, dict(NAT, face={'from': 0.31})),               # Kick2, 14-31%
        17: ('HMMR_FIN', False, None, dict(NAT, face={'from': 0.49})),           # Hammer, 33-49%
        15: ('HOOK', False, None, dict(NAT, face={'from': 0.59})),               # Hook (cima + soco), 47-59%
        16: ('DBLE_HMMR_FIN', False, None, dict(NAT, face={'from': 0.36})),      # Double Hammer (para longe + soco), 29-36%
        18: ('KICK_2FT', False, None, dict(NAT, face={'from': 0.48})),           # Double Kick, 39-48%
        19: ('COMBO_CROSS', False, None, dict(NAT, face={'in': 0.30, 'from': 0.43})),   # Combo Crossover Claw, 30-43%
        20: None,
        23: None,
        21: ('TAIL_SNAP', False, None, dict(NAT, face={'from': 0.31})),          # Tail_snap, 12-31%
        # Tail_Overhead: sem evento de ataque no STE (cauda ligada 37-75%); a ponta passa na frente, baixa, em 46-60%. O corpo
        # gira 152 graus: fecha a volta no sentido do giro, como o TAIL_FULL_SPIN do 2000
        12: ('TAILWHIP', False, None, dict(NAT, face={'from': 0.62, 'dir': 1, 'ease': 'out'})),
        24: ('TAIL_UPPERCUT', False, None, dict(NAT, face={'from': 0.37})),      # Tail_uppercut, 26-37%
        22: ('UPPERCUT', False, None, dict(NAT, face={'from': 0.34})),           # Uppercut, 25-34%
    },
    # Mechagodzilla 3 (Kiryu): o mesmo corpo de Biped, sem GRAB/STOMP/THROW_2HAND (ficam com o Togera retargetado).
    'MechaGodzilla3': {
        130: ('VICTORY_1', False, None),
        120: ('SLUMP_FORWARD', False, None),
        49: ('CATCH_1HAND_OOF', False, 0.5, {'settle': True}),
        42: ('LIFT_2HAND', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.87, 0.42), (1, 0.60)]}),
        55: ('THROW_OBJECT', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),
        56: ('THROW_OBJECT', False, 40 / 60.0, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),
        172: ('LIFTING_IDLE', True, None),
        170: None,
        185: None,
        240: None,
        241: None,
        177: ('DROP', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.5, 0.15), (1, 0.32)]}),
        186: ('DROP', False, 1.0, {'settle': True, 'knots': [(0, 0), (0.5, 0.15), (1, 0.32)]}),
        # especial (Absolute Zero Cannon): a PLASMA_CANNON do STE levanta o braco em ~0-30% (preparo) e fica na pose do disparo
        # (35-80%, quase parada) enquanto o raio sai
        160: ('PLASMA_CANNON', False, 1.0, {'segs': [(0.0, 0.30, 1.0)]}),
        161: ('PLASMA_CANNON', True, 1.2, {'segs': [(0.35, 0.80, 1.0)], 'pingpong': True}),
        # crowd control com os numeros do Robo-47 (monster.json "crowd"): o ROAR agacha, abre os bracos (a onda sai em 5% do 164) e recolhe;
        # 60 quadros no 164, como o dele
        163: ('ROAR', False, 0.5, {'segs': [(0.0, 0.17, 1.0)]}),
        164: ('ROAR', False, 1.0, {'segs': [(0.17, 0.58, 1.0)]}),
        165: ('ROAR', False, 0.5, {'segs': [(0.58, 1.0, 1.0)]}),
        # golpes (mods/_mechagodzilla3_ste_src/moves.json): janela de acerto do STE no comentario
        10: ('JAB_RIGHT', False, None, dict(NAT, face={'from': 0.32})),            # Jab_right, 16-32%
        11: ('JAB_LEFT', False, None, dict(NAT, face={'from': 0.34})),             # Jab_left, 16-34%
        12: ('TAIL_UPPERCUT', False, None, dict(NAT, face={'from': 0.44})),        # Tail Uppercut (Up B), 30-44%
        13: ('QUICK_LOW_KICK', False, None, dict(NAT, face={'from': 0.50})),       # Kick1, 34-50%
        14: ('QUICK_HIGH_KICK', False, None, dict(NAT, face={'from': 0.41})),      # Kick2, 26-41%
        15: ('OVERHAND', False, None, dict(NAT, face={'from': 0.51})),             # Overhand (Left A), 39-51%
        16: ('DOUBLE_HAMMERFIST', False, None, dict(NAT, face={'from': 0.35})),    # Double Hammerfist (Right A), 29-35%
        17: ('ROUNDHOUSE', False, None, dict(NAT, face={'from': 0.62})),           # Roundhouse (Right X), 51-62%
        18: ('DOUBLE_KICK', False, None, dict(NAT, face={'from': 0.47})),          # Double Kick (Left X), 37-47%
        19: ('LUNGEBITE', False, None, dict(NAT, face={'from': 0.54})),            # Bite (combo finisher), 38-54%
        20: ('PUNCH_RIGHT', False, None, dict(NAT, face={'from': 0.41})),          # Punch2, 22-41%
        21: ('TAIL_STAB', False, None, dict(NAT, face={'from': 0.36})),            # Tail Stab, 11-36%
        22: ('UPPERCUT', False, None, dict(NAT, face={'from': 0.46})),             # Uppercut (Down A), 40-46%
        23: ('SPIN_PUNCH', False, None, dict(NAT, face={'from': 0.72})),           # Spin Punch (Up A), 24-44% e 52-72%
        24: ('TAILSTAB_STRONG', False, None, dict(NAT, face={'from': 0.37})),      # Tail Stab Strong (Left B), 29-37%
        25: ('KICK_SWEEP', False, None, dict(NAT, face={'from': 0.63})),           # Sweep Kick (Down X), 23-63%
    },
    # King Ghidorah, sobre o Raptros (voa): o caido e o do Raptros (LAID_*_RAPTROS); sem bracos, pega e joga com as bocas. Os ids
    # que o STE nao tem (o planar 110/111, o agarrar, o pisao) ficam com o Raptros retargetado. O bater de asas (113/114) e o
    # HOVER_IDLE do STE: a batida do Raptros fecha as duas asas uma sobre a outra no alto (as pontas chegam a ~11 unidades) e as asas
    # grandes do Ghidorah se atravessam; a do STE mantem as asas separadas. O ciclo dura 80 quadros (1,33 s), o do 113/114 do Raptros:
    # o StateFly espera a batida (anim 113/114) acabar para o impulso seguinte, entao um ciclo mais longo deixa o voo mais lento.
    'Ghidorah': {
        113: ('HOVER_IDLE', True, 1.33),
        114: ('HOVER_IDLE', True, 1.33),
        130: ('ROAR', False, None),
        71: ('BLOCKHIT_F_STAND', False, None),
        77: ('BLOCKHIT_F_STAND', False, None),
        80: ('KOED_FACEUP_IDLE', False, None, {'laid': LAID_UP_RAPTROS}),
        81: ('KOED_FACEDOWN_IDLE', False, None, {'laid': LAID_DOWN_RAPTROS}),
        85: ('KOED_FACEDOWN_IDLE', False, None, {'laid': LAID_DOWN_RAPTROS, 'still': True}),
        86: ('KOED_FACEUP_IDLE', False, None, {'laid': LAID_UP_RAPTROS, 'still': True}),
        120: ('KOED_SLUMP', False, None),
        52: ('THROW_1HAND', False, 1.0, {'settle': True, 'knots': [(0, 0), (0.45, 0.50), (1, 1)]}),
        54: ('THROW_1HAND', False, 0.4, {'settle': True, 'knots': [(0, 0), (0.50, 0.50), (1, 1)]}),
        55: ('THROW_OBJECT', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),
        56: ('THROW_OBJECT', False, 40 / 60.0, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),
        172: ('LIFTING_IDLE_OBJECT', True, None),
        # agarrar: o STE nao tem GRAB; o comeco do LIFT2HAND estica as tres cabecas para a frente (42%), a pose em que o LIFT (171) comeca
        170: ('LIFT2HAND', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.55, 0.42), (1, 0.46)]}),
        185: ('LIFT2HAND', False, 20 / 60.0, {'settle': True, 'knots': [(0, 0), (0.55, 0.42), (1, 0.55)]}),
        240: None, 241: None,
        # especial (Gravity Beams): o preparo e a carga do STE; no disparo as tres cabecas ficam paradas o clipe todo (so a cauda
        # mexe), entao ele inteiro vira o laco; o fim e o ultimo trecho dele, e o jogo mistura para o idle
        160: ('ELECTRIC_BLAST_CHARGE', False, 1.2),
        161: ('TRIPLE_ENERGY_BEAM', True, None),
        162: ('TRIPLE_ENERGY_BEAM', False, 0.4, {'segs': [(0.75, 1.0, 1.0)]}),
        # golpes (mods/_kingghidorah_ste_src/moves.json): janela de acerto do STE no comentario. A ponta da cauda passa na frente
        # dentro da janela nos quatro de cauda (tailtip: TAIL_SNAP_02 -6 graus em 40%, TAIL_SNAP +22 em 40%, TAIL_UPPERCUT +1
        # em 50%, TAIL_SWEEP de -62 a +53 em 40-50%)
        10: ('JAB_RIGHT', False, None, dict(NAT, face={'from': 0.29})),          # Jab_right (cabeca D), 10-29%
        11: ('JAB_LEFT', False, None, dict(NAT, face={'from': 0.25})),           # Jab_left (cabeca E), 14-25%
        12: ('JAB_CENTER', False, None, dict(NAT, face={'from': 0.28})),         # Jab_center (cabeca do meio), 6-28%
        13: ('KICK', False, None, dict(NAT, face={'from': 0.43})),               # Kick1, 30-43%
        14: ('EARS_BOX', False, None, dict(NAT, face={'from': 0.34})),           # A combo finisher (Ears Box), 25-34%
        15: ('TAIL_SNAP_02', False, None, dict(NAT, face={'from': 0.41})),       # Tail_Whip_1, 24-41%
        16: ('TAIL_SNAP', False, None, dict(NAT, face={'from': 0.30})),          # Tail_Whip_2, 18-30%
        17: ('PUNCH_LEFT', False, None, dict(NAT, face={'from': 0.44})),         # Punch_left, 32-44%
        18: ('THUNDERHEAD', False, None, dict(NAT, face={'from': 0.35})),        # Woodsplitter (Right A), 23-35%
        19: ('LUNGING_KICK', False, None, dict(NAT, face={'from': 0.43})),       # Lunging Kick (Right X), 31-43%
        20: ('LUNGE_SMASH', False, None, dict(NAT, face={'from': 0.45})),        # Lunge Smash (Left A), 34-45%
        21: ('DOUBLEKICK', False, None, dict(NAT, face={'from': 0.37})),         # Double Kick (Left X), 25-37%
        22: ('TAIL_UPPERCUT', False, None, dict(NAT, face={'from': 0.51})),      # Tail Uppercut (Right B), 37-51%
        23: ('OVERHEAD_KICK', False, None, dict(NAT, face={'from': 0.60})),      # Overhead Kick (Up X), 50-60%
        24: ('TRIPLE_UPPERCUT', False, None, dict(NAT, face={'from': 0.43})),    # Triple Uppercut (Down A), 26-33% e 43%
        25: ('TAIL_SWEEP', False, None, dict(NAT, face={'from': 0.63})),         # Tail Sweep (Down B), 32-63%
    },
    # Mecha-King Ghidorah: o mesmo corpo e esqueleto do King Ghidorah (sem as juntas Hand), o mesmo voo do Raptros. O STE nao tem
    # TAUNT, VICTORY, 1HAND_PICKUP, THROW_OBJECT nem WALK_LIFTING_OBJECT para ele (92 e o DOUBLEBITE): o que muda em relacao ao 'Ghidorah' e o nome.
    'MGhidorah': {
        113: ('HOVER_IDLE', True, 1.33),
        114: ('HOVER_IDLE', True, 1.33),
        92: ('DOUBLEBITE', False, None),    # 2,0 s: as cabecas se armam e mordem para a frente (os rugidos do STE passam de 3,5 s)
        # dash: o do Raptros retargetado cruza as asas; a corrida do STE as leva para tras, separadas. 40 quadros, como o do disco
        264: ('RUN', False, 40 / 60.0, {'settle': True}),
        265: ('RUN', True, 40 / 60.0),
        130: ('ROAR', False, None),
        71: ('BLOCKHIT_F_STAND', False, None),
        77: ('BLOCKHIT_F_STAND', False, None),
        80: ('KOED_FACEUP_IDLE', False, None, {'laid': LAID_UP_RAPTROS}),
        81: ('KOED_FACEDOWN_IDLE', False, None, {'laid': LAID_DOWN_RAPTROS}),
        85: ('KOED_FACEDOWN_IDLE', False, None, {'laid': LAID_DOWN_RAPTROS, 'still': True}),
        86: ('KOED_FACEUP_IDLE', False, None, {'laid': LAID_UP_RAPTROS, 'still': True}),
        120: ('KOED_SLUMP', False, None),
        41: ('1HAND_PICKUP_MIDDLE', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.87, 0.38), (1, 0.60)]}),
        52: ('THROW_1HAND', False, 1.0, {'settle': True, 'knots': [(0, 0), (0.45, 0.50), (1, 1)]}),
        54: ('THROW_1HAND', False, 0.4, {'settle': True, 'knots': [(0, 0), (0.50, 0.50), (1, 1)]}),
        55: ('THROW_1HAND', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),
        56: ('THROW_1HAND', False, 40 / 60.0, {'settle': True, 'knots': [(0, 0), (0.37, 0.25), (1, 1)]}),
        172: ('LIFTING_IDLE_OBJECT', True, None),
        173: ('WALK_LIFTING', True, None),
        # agarrar: o STE nao tem GRAB; o comeco do LIFT2HAND estica as tres cabecas para a frente (42%), a pose em que o LIFT (171) comeca
        170: ('LIFT2HAND', False, 0.5, {'settle': True, 'knots': [(0, 0), (0.55, 0.42), (1, 0.46)]}),
        185: ('LIFT2HAND', False, 20 / 60.0, {'settle': True, 'knots': [(0, 0), (0.55, 0.42), (1, 0.55)]}),
        240: None, 241: None,
        # especial (Gravity Beams), como no King Ghidorah: o STE tem os mesmos TRIPLE_ENERGY_BEAM e ELECTRIC_BLAST_CHARGE
        160: ('ELECTRIC_BLAST_CHARGE', False, 1.2),
        161: ('TRIPLE_ENERGY_BEAM', True, None),
        162: ('TRIPLE_ENERGY_BEAM', False, 0.4, {'segs': [(0.75, 1.0, 1.0)]}),
        # golpes (mods/_mechakingghidorah_ste_src/moves.json): janela de acerto do STE (tools/ste/ste_moves.py MGhidorah.cmp) no comentario
        10: ('JAB_RIGHT', False, None, dict(NAT, face={'from': 0.29})),          # Jab_right (cabeca D), 10-29%
        11: ('JAB_LEFT', False, None, dict(NAT, face={'from': 0.25})),           # Jab_left (cabeca E), 14-25%
        12: ('JAB_DOUBLE', False, None, dict(NAT, face={'from': 0.63})),         # Jab_double (D e E), 32-39% e 46-63%
        13: ('KICK_RIGHT', False, None, dict(NAT, face={'from': 0.34})),         # Kick1, 17-34%
        14: ('PUNCH_RIGHT', False, None, dict(NAT, face={'from': 0.51})),        # Punch_right, 31-51%
        15: ('TAIL_SNAP', False, None, dict(NAT, face={'from': 0.70})),          # Tail_Whip_1 e 2, 33-48% e 60-70%
        16: ('PUNCH_LEFT', False, None, dict(NAT, face={'from': 0.44})),         # Punch_left, 32-44%
        17: ('LUNGE_SMASH', False, None, dict(NAT, face={'from': 0.69})),        # Lunge Smash (Right A), 52-69%
        18: ('KICK_LAUNCH', False, None, dict(NAT, face={'from': 0.31}, land={'from': 0.36, 'to': 0.85},
                                           knots=[(0, 0), (0.40, 0.40), (1, 0.46)])),   # Kick Launch (Right X), 22-31%; o 2o chute (51-59%, voando) sai: o jogo acerta uma vez por golpe
        19: ('FULL_SPIN', False, None, dict(NAT, face={'from': 0.60})),          # Full Spin (Left A), 23-35% e 50-60%
        20: ('HIP_STRIKE', False, None, dict(NAT, face={'from': 0.59})),         # Hip Strike (Left X), 29-59%
        21: ('TAIL_UPPERCUT', False, None, dict(NAT, face={'from': 0.51}, land={'from': 0.55, 'to': 0.92})),      # Tail Uppercut (Right B), 37-51%
        22: ('OVERHEAD_KICK', False, None, dict(NAT, face={'from': 0.60})),      # Overhead Kick (Up X), 50-60%
        23: ('DOUBLE_UPPERCUT', False, None, dict(NAT, face={'from': 0.50})),    # Double Uppercut (Down A), 25-56%, ataque em 40%
        24: ('TAIL_SWEEP', False, None, dict(NAT, face={'from': 0.63})),         # Tail Sweep (Down B), 32-63%
        25: ('TRIPLE_SMASH', False, None, dict(NAT, face={'from': 0.62})),       # Triple Smash (Up A), tres acertos, 26-62%
    },
}


def jname(n):
    return re.sub(r'[^A-Za-z0-9_]', '_', n)


def _seg(keys, u, cycle):
    """(i0, i1, a): segmento de chaves [t, ...] que contem u. Depois da ultima chave o ciclo volta para a primeira."""
    n = len(keys)
    i0 = 0
    for k in range(1, n):
        if keys[k][0] <= u:
            i0 = k
        else:
            break
    t0 = keys[i0][0]
    if i0 == n - 1:
        if t0 >= 0.9999 or not cycle:
            return i0, i0, 0.0
        i1, t1 = 0, 1.0
    else:
        i1, t1 = i0 + 1, keys[i0 + 1][0]
    a = (u - t0) / (t1 - t0) if t1 > t0 else 0.0
    return i0, i1, min(1.0, max(0.0, a))


def sample_local(sk, an, u, cycle):
    """Translacao e quaternion (do disco) locais de cada no no instante u (fracao da duracao)."""
    n = len(sk['parent'])
    lt = [tuple(sk['t'][i]) for i in range(n)]
    lq = [tuple(sk['q'][i]) for i in range(n)]
    for i in range(n):
        tr, rot = an['tr'][i], an['rot'][i]
        if len(tr) == 1:
            lt[i] = tuple(tr[0][1:4])
        elif len(tr) > 1:
            i0, i1, a = _seg(tr, u, cycle)
            lt[i] = tuple(tr[i0][1 + k] * (1 - a) + tr[i1][1 + k] * a for k in range(3))
        if len(rot) == 1:
            lq[i] = tuple(rot[0][1:5])
        elif len(rot) > 1:
            i0, i1, a = _seg(rot, u, cycle)
            q0, q1 = rot[i0][1:5], rot[i1][1:5]
            s = -1.0 if sum(x * y for x, y in zip(q0, q1)) < 0 else 1.0
            lq[i] = tuple(q0[k] * (1 - a) + s * q1[k] * a for k in range(4))
    return lt, lq


def _quat(R):
    """Quaternion (x, y, z, w) de uma matriz de rotacao 3x3."""
    t = R[0][0] + R[1][1] + R[2][2]
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        q = [(R[2][1] - R[1][2]) / s, (R[0][2] - R[2][0]) / s, (R[1][0] - R[0][1]) / s, 0.25 * s]
    elif R[0][0] > R[1][1] and R[0][0] > R[2][2]:
        s = math.sqrt(1.0 + R[0][0] - R[1][1] - R[2][2]) * 2
        q = [0.25 * s, (R[0][1] + R[1][0]) / s, (R[0][2] + R[2][0]) / s, (R[2][1] - R[1][2]) / s]
    elif R[1][1] > R[2][2]:
        s = math.sqrt(1.0 + R[1][1] - R[0][0] - R[2][2]) * 2
        q = [(R[0][1] + R[1][0]) / s, 0.25 * s, (R[1][2] + R[2][1]) / s, (R[0][2] - R[2][0]) / s]
    else:
        s = math.sqrt(1.0 + R[2][2] - R[0][0] - R[1][1]) * 2
        q = [(R[0][2] + R[2][0]) / s, (R[1][2] + R[2][1]) / s, 0.25 * s, (R[1][0] - R[0][1]) / s]
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    return [c / n for c in q]


def world_pose(sk, lt, lq):
    """Mundo de cada no: (R, t). A rotacao do disco vale conjugada (transposta), como em skeleton.world."""
    n = len(sk['parent'])
    out = [None] * n

    def get(i):
        if out[i] is not None:
            return out[i]
        R = K.qmat(lq[i])
        R = [[R[j][c] for j in range(3)] for c in range(3)]
        t = lt[i]
        p = sk['parent'][i]
        if p < 0:
            out[i] = (R, tuple(t))
        else:
            Rp, tp = get(p)
            Rw = [[sum(Rp[a][k] * R[k][c] for k in range(3)) for c in range(3)] for a in range(3)]
            tw = tuple(tp[a] + sum(Rp[a][k] * t[k] for k in range(3)) for a in range(3))
            out[i] = (Rw, tw)
        return out[i]
    for i in range(n):
        get(i)
    return out


EFFECTORS = {'hand_r': 'R Hand', 'hand_l': 'L Hand', 'head': 'Head', 'tail': None, 'foot_r': 'R Foot', 'foot_l': 'L Foot'}


def effector_index(sk, e):
    names = sk['name']
    if e == 'tail':
        return max(i for i, n in enumerate(names) if 'Tail' in n)
    return [i for i, n in enumerate(names) if n.endswith(EFFECTORS[e])][0]


def strike_knots(sk, an, strike, out_dur):
    """Deformacao do tempo de um golpe: [(u de saida, u de entrada)]. Acha o golpe do STE (o instante de maior velocidade da
    parte do corpo `strike['eff']` e o comeco do balanco, quando ela ainda andava a menos de 20% disso) e o poe dentro da janela
    de acerto do slot (`strike['win']`, fracao da animacao do Togera), a 30% dela, no ritmo original. Antes e depois, o tempo
    se estica para fechar o comprimento `out_dur`."""
    ei = effector_index(sk, strike['eff'])
    pel = [i for i, nm in enumerate(sk['name']) if nm.endswith('Pelvis')][0]
    n = max(20, int(an['dur'] * FPS))
    Ws = [world_pose(sk, *sample_local(sk, an, f / float(n), False)) for f in range(n + 1)]
    ps = [W[ei][1] for W in Ws]
    if strike.get('mode') == 'abs':   # a parte inteira (o corpo avanca com ela): velocidade no mundo
        sp = [sum((ps[f + 1][k] - ps[f][k]) ** 2 for k in range(3)) ** 0.5 for f in range(n)]
    else:   # velocidade para fora a partir da pelvis (o soco recua antes de ir: so o que sai conta)
        rr = [sum((Ws[f][ei][1][k] - Ws[f][pel][1][k]) ** 2 for k in range(3)) ** 0.5 for f in range(n + 1)]
        sp = [max(0.0, rr[f + 1] - rr[f]) for f in range(n)]
    c = max(range(n), key=lambda f: sp[f])
    a = max([f for f in range(c) if sp[f] < 0.2 * sp[c]] or [0])
    cu, au = (c + 0.5) / n, a / float(n)
    w0, w1 = strike['win']
    oc = w0 + 0.3 * (w1 - w0)
    oa = max(0.02, oc - (cu - au) * an['dur'] / out_dur)
    knots = [(0.0, 0.0)]
    if au > 0.01 and oa > 0.0 and oa < oc:
        knots.append((oa, au))
    knots += [(oc, cu), (1.0, 1.0)]
    return knots


def warp(knots, uo):
    for (o0, i0), (o1, i1) in zip(knots, knots[1:]):
        if uo <= o1:
            return i0 + (i1 - i0) * (uo - o0) / (o1 - o0) if o1 > o0 else i1
    return 1.0


def _blend(a, b, w):
    """Mistura duas poses locais (translacao em lerp, quaternion em nlerp)."""
    lt = [tuple(x * (1 - w) + y * w for x, y in zip(p, q)) for p, q in zip(a[0], b[0])]
    lq = []
    for p, q in zip(a[1], b[1]):
        s = -1.0 if sum(x * y for x, y in zip(p, q)) < 0 else 1.0
        v = [x * (1 - w) + s * y * w for x, y in zip(p, q)]
        n = math.sqrt(sum(c * c for c in v)) or 1.0
        lq.append(tuple(c / n for c in v))
    return lt, lq


def segs_pose(sk, an, segs, uo, fade):
    """Pose no instante uo (0..1 do clipe de saida) de uma lista de trechos (u0, u1, parte) da animacao do STE; nas emendas
    os dois trechos se continuam e se misturam por `fade` (fracao do clipe)."""
    tot = sum(s[2] for s in segs)
    starts = [sum(s[2] for s in segs[:i]) for i in range(len(segs))]

    def at(i):
        u0, u1, share = segs[i]
        x = (uo * tot - starts[i]) / share
        return sample_local(sk, an, min(1.0, max(0.0, u0 + (u1 - u0) * x)), False)
    i = len(segs) - 1
    for k in range(1, len(segs)):
        if uo * tot < starts[k] - 1e-9:
            i = k - 1
            break
    pose = at(i)
    for k in range(1, len(segs)):
        b = starts[k] / tot
        if fade and abs(uo - b) < fade / 2:
            w = (uo - b) / fade + 0.5
            pose = _blend(at(k - 1), at(k), w * w * (3 - 2 * w))
    return pose


def _spin(W, root, phi):
    """Gira a pose inteira em volta do eixo vertical que passa pela raiz (phi em radianos, anti-horario)."""
    c, s = math.cos(phi), math.sin(phi)
    Rz = [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]
    cx, cy = W[root][1][0], W[root][1][1]
    out = []
    for R, t in W:
        R2 = [[sum(Rz[a][k] * R[k][b] for k in range(3)) for b in range(3)] for a in range(3)]
        dx, dy = t[0] - cx, t[1] - cy
        out.append((R2, (cx + c * dx - s * dy, cy + s * dx + c * dy, t[2])))
    return out


def _yaw(W, pel):
    """Para onde a frente do quadril (+y local) aponta, em graus a partir de +y, positivo para +x (o heading do jogo)."""
    R = W[pel][0]
    return math.degrees(math.atan2(R[0][1], R[1][1]))


FACE_REF = 0.0   # a frente do quadril na pose parada (NORMAL_IDLE): main() a mede; a opcao 'face' termina o golpe nela


def land_pose(sk, lt, lq, idle, w, home):
    """Mistura a pose local com a do parado (w = 1: parado). O x/y da raiz vai para home (o do comeco do clipe, mais a deriva)."""
    root = sk['parent'].index(-1)
    it, iq = idle
    ot, oq = [], []
    for i in range(len(lt)):
        t = [lt[i][k] * (1 - w) + it[i][k] * w for k in range(3)]
        if i == root:
            t[0], t[1] = (lt[i][k] * (1 - w) + home[k] * w for k in (0, 1))
        s = -1.0 if sum(x * y for x, y in zip(lq[i], iq[i])) < 0 else 1.0
        q = [lq[i][k] * (1 - w) + s * iq[i][k] * w for k in range(4)]
        n = math.sqrt(sum(c * c for c in q)) or 1.0
        ot.append(tuple(t))
        oq.append(tuple(c / n for c in q))
    return ot, oq


def make_clip(sk, an, wid, cycle, seconds=None, opts=None, idle=None):
    opts = opts or {}
    land = opts.get('land')

    def landed(lt, lq, uo):
        if not land:
            return lt, lq
        r0 = world_pose(sk, *sample_local(sk, an, 0.0, cycle))[root][1]
        home = (r0[0] + drift[0] * uin(uo), r0[1] + drift[1] * uin(uo))
        x = min(1.0, max(0.0, (uo - land['from']) / (land.get('to', 1.0) - land['from'])))
        return land_pose(sk, lt, lq, idle, x * x * (3 - 2 * x), home) if x > 0 else (lt, lq)
    frames = max(2, int(round((seconds or an['dur']) * FPS)))
    if not cycle:
        frames += 1
    if opts.get('still'):
        frames = 2
    names = [jname(x) for x in sk['name']]
    joints = {nm: [] for nm in names}
    prev = [None] * len(names)
    root = sk['parent'].index(-1)
    knots = opts.get('knots') or (strike_knots(sk, an, opts['strike'], frames / FPS) if opts.get('strike') else None)   # knots: [(saida, entrada)]; os dados vencem os do golpe
    uin = (lambda uo: warp(knots, uo)) if knots else (lambda uo: uo)
    drift = (0.0, 0.0)
    segs = opts.get('segs')
    if (cycle or opts.get('settle')) and not segs:   # o STE anda o monstro pela raiz; no WotM quem anda e o jogo: tira a deriva horizontal
        p0 = world_pose(sk, *sample_local(sk, an, 0.0, cycle))[root][1]
        p1 = world_pose(sk, *sample_local(sk, an, 1.0, cycle))[root][1]
        drift = (p1[0] - p0[0], p1[1] - p0[1])
    k_travel, root0 = 1.0, None
    if opts.get('strike') or opts.get('maxtravel'):   # o STE avanca o monstro pelo golpe (a cabecada anda 400 unidades): limita a um avanco que o jogo aguente
        r0 = world_pose(sk, *sample_local(sk, an, 0.0, False))[root][1]

        def _far(f):
            u = uin(f / 20.0)
            p = world_pose(sk, *sample_local(sk, an, u, False))[root][1]
            return ((p[0] - drift[0] * u - r0[0]) ** 2 + (p[1] - drift[1] * u - r0[1]) ** 2) ** 0.5
        far = max(_far(f) for f in range(21))
        k_travel, root0 = min(1.0, opts.get('maxtravel', 40.0) / far) if far > 1e-6 else 1.0, r0
    rest_z, first_xy, zs = None, None, opts.get('zscale')
    if zs is not None:   # a altura do pulo e da fisica do jogo: encolhe a subida da raiz do STE (so para cima) para a que o Togera embute
        rest_z = world_pose(sk, *sample_local(sk, an, 0.0, False))[root][1][2]
    pel = [i for i, n in enumerate(sk['name']) if n.endswith('Pelvis')][0]
    face = opts.get('face')
    if face:   # o golpe do STE termina (ou comeca) virado e o STE desvira o personagem por fora; no WotM a frente fica onde estava
        def _wrap(a):
            return a - 360.0 * round(a / 360.0)
        y_ini = _yaw(world_pose(sk, *sample_local(sk, an, uin(0.0), cycle)), pel) - FACE_REF
        y_fim = _wrap(_yaw(world_pose(sk, *landed(*sample_local(sk, an, uin(1.0), cycle), 1.0)), pel) - FACE_REF)
        fdir = face.get('dir', 0)   # +1/-1: termina a volta nesse sentido (a cauda que roda inteira); 0: pelo lado mais curto
        e_fim = (-y_fim) % 360.0 if fdir > 0 else (-(y_fim % 360.0) if fdir < 0 else -y_fim)
        e_ini = -_wrap(y_ini) if face.get('in') else 0.0
        f0, fin = face.get('from', 0.0), face.get('in')

        def face_turn(uo):   # graus a somar ao giro medido (+ = horario visto de cima), em suaves entre os instantes
            def sm(x):
                x = min(1.0, max(0.0, x))
                return x * x * (3 - 2 * x)
            x = min(1.0, max(0.0, (uo - f0) / (1.0 - f0)))
            # 'ease': 'out' comeca rapido e assenta (o giro continua o embalo do golpe); sem ela, suave nas duas pontas
            a = e_fim * ((1.0 - (1.0 - x) ** 3) if face.get('ease') == 'out' else sm(x))
            if fin:
                a += e_ini * (1.0 - sm(uo / fin))
            return a
        print('      frente: comeca %+.0f, termina %+.0f graus da pose parada; desvira %+.0f no fim%s' % (
            _wrap(y_ini), y_fim, e_fim, ', %+.0f no comeco' % e_ini if fin else ''))
    turn_prev, turn_cum, turn_base, turns = None, 0.0, 0.0, []
    for f in range(frames):
        uo = f / float(frames if cycle else frames - 1)
        u = 0.0 if opts.get('still') else uin(uo)
        if opts.get('reverse'):   # andar/correr de costas: o mesmo ciclo ao contrario
            u = (1.0 - u) % 1.0 if cycle else 1.0 - u
        if segs:
            if opts.get('pingpong'):
                uo = 1.0 - abs(2.0 * uo - 1.0)
            lt, lq = segs_pose(sk, an, segs, uo, opts.get('fade', 0.0))
        else:
            lt, lq = landed(*sample_local(sk, an, u, cycle), uo)
        W = world_pose(sk, lt, lq)
        if face:
            W = _spin(W, root, math.radians(-face_turn(uo)))
        if opts.get('turn'):   # o STE gira o personagem no golpe: o clipe sai sem esse giro e a curva vai para o jogo (rootTurn)
            R0 = W[pel][0]
            ang = math.degrees(math.atan2(R0[0][1], R0[1][1]))   # frente do quadril: +y local; positivo para +x (o heading do jogo)
            if turn_prev is not None:
                d = ang - turn_prev
                d -= 360.0 * round(d / 360.0)
                turn_cum += d
            else:
                turn_base = ang
            turn_prev = ang
            W = _spin(W, root, math.radians(turn_cum))
            turns.append(round(turn_cum, 1))
        shift = (0.0, 0.0)
        if root0 is not None:
            shift = ((W[root][1][0] - drift[0] * u - root0[0]) * (1 - k_travel), (W[root][1][1] - drift[1] * u - root0[1]) * (1 - k_travel))
        if segs:   # o corpo nao anda pela raiz: quem anda e o jogo
            if first_xy is None:
                first_xy = W[root][1][:2]
            shift = (W[root][1][0] - first_xy[0], W[root][1][1] - first_xy[1])
        dz = 0.0 if zs is None else (1.0 - zs) * max(0.0, W[root][1][2] - rest_z)
        for i, nm in enumerate(names):
            R, t = W[i]
            t = (t[0] - drift[0] * u - shift[0], t[1] - drift[1] * u - shift[1], t[2] - dz)
            q = _quat(R)
            if prev[i] is not None and sum(a * b for a, b in zip(q, prev[i])) < 0:   # mesmo lado: sem salto de sinal
                q = [-c for c in q]
            prev[i] = q
            joints[nm].append([round(c, 6) for c in q] + [round(c, 4) for c in t])
    if cycle:   # e centra o balanco em volta da origem do monstro (a raiz anda de um lado a outro, nao so em volta do zero)
        r = joints[names[root]]
        mx, my = sum(k[4] for k in r) / frames, sum(k[5] for k in r) / frames
        for ks in joints.values():
            for k in ks:
                k[4] = round(k[4] - mx, 4)
                k[5] = round(k[5] - my, 4)
    clip = {'name': 'a%d' % wid, 'frames': frames, 'joints': joints}
    if opts.get('laid'):
        clip['laid'] = opts['laid']
    if turns:
        clip['turn'] = turns   # graus acumulados por quadro (o "rootTurn" do monster.json); o retarget ignora a chave
    return clip


def load(iso, fn):
    vol = S.Vol(S.Iso(iso))
    b = S.Bundle(vol.get(fn))
    sk = K.parse_skeleton(b, b.meshes()[0])
    return b, sk, A.parse_animations(b, sk['name'])


def main(argv):
    if len(argv) < 3 and '--list' not in argv:
        print(__doc__)
        return 2
    iso, fn = argv[0], argv[1]
    b, sk, anims = load(iso, fn)
    if '--list' in argv:
        for a in anims:
            print('%-34s %5.2fs' % (a.get('name'), a['dur']))
        return 0
    out = argv[2]
    table = dict(ID_MAP)
    prof = PROFILES.get(os.path.splitext(os.path.basename(fn))[0], {})
    for k, v in prof.items():
        if v is None:
            table.pop(k, None)
        else:
            table[k] = v
    ids = sorted(table)
    if '--ids' in argv:
        ids = [int(x) for x in argv[argv.index('--ids') + 1].split(',')]
    if '--as' in argv:   # pre-visualizacao: ID=NOME,ID=NOME poe qualquer animacao do STE num id (uma vez), sem mexer no ID_MAP
        ids = []
        for it in argv[argv.index('--as') + 1].split(','):
            k, v = it.split('=')
            table[int(k)] = (v, False, None)
            ids.append(int(k))
    byname = {a.get('name'): a for a in anims if a.get('name')}
    global FACE_REF
    pel = [i for i, n in enumerate(sk['name']) if n.endswith('Pelvis')][0]
    idle = sample_local(sk, byname['NORMAL_IDLE'], 0.0, True)
    FACE_REF = _yaw(world_pose(sk, *idle), pel)
    clips = []
    for wid in ids:
        nm, cycle, secs = table[wid][:3]
        clips.append(make_clip(sk, byname[nm], wid, cycle, secs, table[wid][3] if len(table[wid]) > 3 else None, idle))
        print('a%d <- %s (%d quadros, %s)' % (wid, nm, clips[-1]['frames'], 'ciclo' if cycle else 'uma vez'))
        st = table[wid][3].get('strike') if len(table[wid]) > 3 else None
        if st:
            kn = table[wid][3].get('knots') or strike_knots(sk, byname[nm], st, clips[-1]['frames'] / FPS)
            print('      golpe (%s) janela %s: tempo saida->entrada %s' % (st['eff'], st['win'], ' '.join('%.2f>%.2f' % k for k in kn)))
    with open(out, 'w', encoding='utf-8') as f:
        json.dump({'clips': clips}, f, separators=(',', ':'))
    turn = {c['name'][1:]: c['turn'] for c in clips if c.get('turn')}
    if turn:   # o giro dos golpes: vai no "rootTurn" do monster.json do mod (o jogo gira o monstro por essa curva)
        with open(os.path.splitext(out)[0] + '.rootturn.json', 'w', encoding='utf-8') as f:
            json.dump(turn, f, separators=(',', ':'))
        print('rootTurn: %s' % ' '.join('a%s=%+.0f' % (k, v[-1]) for k, v in turn.items()))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
