# 0004 — Busca penalizada, cruzamento OX + Split e aceleração exata da busca local

- Status: aceita
- Data: 2026-12-01

## Contexto

Após a ADR 0003, o Li ficou em 1,21% de gap médio (30 min). Nas instâncias com limite de
comprimento apertado (Li_22/25/27), as soluções usavam uma rota a mais que as conhecidas: com a busca
só no espaço viável, não havia como esvaziar uma rota quando as demais já estavam cheias. Em Li_31/32
o ACO fazia só ~26 iterações em 30 min. Perfil (Li_32, 3 formigas + tabu + eliminação): 85% do tempo
no 3-opt intra-rota em Python puro (rotas de ~110 clientes, O(n³)).

## Decisão

1. **Aceleração exata** (não muda nenhum resultado):
   - `tsp.three_opt_np`: 3-opt vetorizado com numpy, mesma sequência de movimentos do `three_opt`
     (incluindo a regra do laço original: após uma melhora, os `i` seguintes só testam `j = i + 2`);
     usado em rotas com 30+ nós.
   - Vizinhanças granulares com carimbo de modificação por rota: um par (cliente, vizinho) só é
     reavaliado se uma das duas rotas mudou desde a última avaliação sem melhora do cliente.
   - 2-opt* granular verifica comprimento em O(1) com somas de prefixo.
2. **Busca penalizada** (`penalized_search.py`, padrão ligado, `--no_penalty` desliga): estratégia
   do HGS (Vidal et al.). Capacidade e comprimento podem ser violados com penalidade adaptativa
   (alvo de 30% de soluções viáveis); reparo com penalidade ×10 e ×100. Usada na eliminação de rota e
   na educação dos filhos do AG. Soluções inviáveis nunca entram na população nem viram a melhor.
3. **Cruzamento OX + Split** no AG (`--split_rate`, 0,5), alternando com o cruzamento por setor.
4. **AG mais intenso por padrão**: `--ga_every 1`, `--ga_children 30` (antes 5 e 10): com a busca
   mais rápida, um filho custa ~0,2 s no Li, bem menos que uma iteração de formigas.

## Evidência

Aceleração (mesma semente, rotas idênticas rota a rota): workload do Li_32 de 41,8 s para 6,1 s;
A + B com `--AG --no_penalty --split_rate 0`: 46/46 instâncias com custo, frota e iteração iguais
aos de `analise/analise_Ant_AG_ACO_20261201192802.csv`.

Li, 5 min por instância, semente 1, 8 em paralelo (gap; rotas):

| Instância | ADR 0003 | Penalidade (AG 10 filhos/5 it.) | **Penalidade + AG 30 filhos/it.** | Pop. 50, 50 filhos/it. |
|---|---|---|---|---|
| Li_22 | 3,42% (16) | 1,59% (15) | **1,04% (15)** | 1,16% (15) |
| Li_25 | 3,67% (20) | 3,99% (20) | **2,73% (20)** | 2,92% (20) |
| Li_27 | 4,60% (21) | 4,52% (21) | **2,80% (21)** | 3,25% (21) |
| Li_31 | 1,57% (11) | 2,25% (11) | **0,07% (10)** | 0,18% (10) |

Com 5 min, a configuração escolhida já supera a da ADR 0003 com 30 min (2,93%, 3,26%, 3,62%, 1,07%).

A + B (46 instâncias, semente 1, `--AG`): gap médio 0,279% → **0,020%**; ótimos 24 → **41**; tempo
médio 11 s → 29 s por instância (9 processos simultâneos).

## Resultado oficial no Li (6 h por instância, semente 1, 12 em paralelo em 10 núcleos)

`analise/analise_Ant_AG_ACO_20261201225533.csv`, 12/12 viáveis, gap médio **0,43%** (ADR 0003, 30 min:
1,21%):

| Instância | Ótimo | Custo | Gap | Rotas (ótimo) |
|---|---|---|---|---|
| Li_21 | 16212,83 | 16212,85 | 0,00% (atingido) | 10 (10) |
| Li_22 | 14499,04 | 14597,97 | 0,68% | 15 (15) |
| Li_23 | 18801,13 | 18801,15 | 0,00% (atingido) | 10 (10) |
| Li_24 | 21389,43 | 21393,04 | 0,02% | 10 (10) |
| Li_25 | 16665,70 | 17033,38 | 2,21% | 20 (19) |
| Li_26 | 23977,73 | 23977,75 | 0,00% (atingido) | 10 (10) |
| Li_27 | 17320,00 | 17682,93 | 2,10% | 21 (20) |
| Li_28 | 26566,03 | 26567,25 | 0,005% | 10 (10) |
| Li_29 | 29154,34 | 29154,35 | 0,00% (atingido) | 10 (10) |
| Li_30 | 31742,51 | 31745,05 | 0,008% | 10 (–) |
| Li_31 | 34330,94 | 34332,15 | 0,004% | 10 (10) |
| Li_32 | 37159,41 | 37193,09 | 0,09% | 11 (11) |

Diferenças de ~0,02 nos ótimos atingidos vêm do arredondamento em ponto fixo (ADR 0002). Li_25 e Li_27
seguem com uma rota a mais que a solução conhecida.

## Consequências

- Resultados com `--AG` mudam (melhoram); para reproduzir a ADR 0003 use
  `--no_penalty --split_rate 0 --ga_every 5 --ga_children 10`.
- Sem `--AG`, a eliminação de rota passa a ser a penalizada (também muda resultados; `--no_penalty`
  restaura o comportamento anterior).
- A busca penalizada e o 3-opt vetorizado assumem matriz simétrica (todas as instâncias são EUC_2D;
  há verificação).
