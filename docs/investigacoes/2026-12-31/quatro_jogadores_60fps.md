# 4 jogadores sempre a 60: medições

Texto tirado do `TODO.md` em 2026-12-31 (o item ficou lá em resumo). As medições são anteriores a essa data; nada foi medido de novo ao mover.

## Onde está o tempo
- O trabalho do EE com 4 vistas é ~12 a 14 ms por quadro, com picos de ~18 ms. O trinco de vblank (`WOTM_VSYNC_LATCH`) já absorve o quadro que estoura por pouco, mas uma sequência de quadros lentos ainda cai para 30 (quadros >25 ms: 2 a 7% conforme a carga da máquina).
- O custo é espalhado, sem um culpado (quadro lento = tudo ~60% maior).
- A janela acompanha a lógica (redesenhos por segundo ≈ quadros de lógica por segundo; o redesenho de 4 vistas leva ~14 a 16 ms) e já tem folga: o que se vê com 4 jogadores é o que o EE entrega.

Fatias do trabalho do EE (`PS2X_HOSTPROF=2` + `_RAW=1` resolvido pelo `wotm.map`):

| Fatia | Parte |
|---|---|
| código do jogo recompilado | ~34% |
| `hierTraverseAsm` | ~17% |
| microprogramas do VU0 (`vu0_01a8` 4%, `vu0_0000` 3%) | ~15% |
| captura nativa (~0,3 ms por vista) | 5 a 7% |
| `checkpointDue` + `dispatchGuestBranch` + `lookupFunction` | ~5,5% |
| pacote VU1 (`pktAddVu1ObjAsm`) | ~4% |
| envoltório do VU0 | ~3,5% |

## Alavancas
Nenhuma isolada passa de ~0,5 ms por quadro, abaixo do que a variação entre corridas deixa medir.
- Despacho: deixar em linha ou fundir o `hasFunction` com o `lookupFunction` rende ≤1%.
- Pacote VU1: arriscado (item G3 de `723b110:docs/investigacoes/2026-10-23/performance_vistas.md`).
- Microprograma do VU0: o ganho viria de pular as flags mortas no gerador (`tools/vu0native.py`, conferindo com `PS2X_VU0_VERIFY`), mas o resultado já normalizado pelo `double` fica, então a economia é uma fração do ~15%.

## Tentado sem ganho
- Compilar o runtime com LTCG: mediana 16 ms contra 14 ms, e o mundo saía preto.
- Cache de vértices no desenho da janela: só alivia a janela.

## Como comparar
Alternar na mesma corrida: a luta IA x IA não se repete, e a fração a 60 varia de 60% a 80% entre corridas iguais.
