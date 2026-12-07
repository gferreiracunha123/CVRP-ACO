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

Rodada oficial com `--save_routes` (`analise/analise_Ant_AG_ACO_20261202085837.csv`, semente 1):
41/46 ótimos. Nas 5 restantes, sementes 2–9 com `--ite 500 --patience 200` (3–15 min cada)
fecharam todas; `arq_sol/` guarda a melhor rota de cada uma (46/46 viáveis e no ótimo, conferido
recalculando o custo a partir das coordenadas):

| Instância | Ótimo | Semente 1 | Sementes que atingiram o ótimo (de 2–9) |
|---|---|---|---|
| A-n61-k9 | 1034 | 1035 | 4, 7 |
| A-n65-k9 | 1174 | 1178 | 2, 5 |
| A-n80-k10 | 1763 | 1766 | 5, 6, 8, 9 |
| B-n50-k8 | 1312 | 1313 | 7 de 8 (todas menos a 8) |
| B-n68-k9 | 1272 | 1275 | 4, 7 |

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

### Sementes extras nas 8 instâncias abertas (2 h cada)

Sementes 2, 3 e 4, 8 instâncias em paralelo (`analise/analise_Ant_AG_ACO_20261202142500_Li_sementes.csv`).
`arq_sol/` guarda a melhor rota de cada instância; os valores abaixo foram recalculados das
rotas salvas (distância real, capacidade e comprimento conferidos, 12/12 viáveis):

| Instância | Ótimo | 6 h (semente 1) | Semente 2 | Semente 3 | Semente 4 | Melhor salva | Gap | Rotas (ótimo) |
|---|---|---|---|---|---|---|---|---|
| Li_22 | 14499,04 | **14597,97** | 14637,35 | 14625,12 | 14631,07 | 14597,99 | 0,68% | 15 (15) |
| Li_24 | 21389,43 | 21393,04 | 21390,65 | **21389,45** | **21389,45** | 21389,43 | 0,00% (atingido) | 10 (10) |
| Li_25 | 16665,70 | 17033,38 | **16996,70** | 17039,38 | 17019,26 | 16996,74 | 1,99% | 20 (19) |
| Li_27 | 17320,00 | 17682,93 | 17685,23 | **17554,04** | 17623,26 | 17554,07 | 1,35% | 20 (20) |
| Li_28 | 26566,03 | 26567,25 | 26567,25 | 26567,25 | **26566,05** | 26566,04 | 0,00% (atingido) | 10 (10) |
| Li_30 | 31742,51 | 31745,05 | 31747,44 | 31746,24 | **31743,85** | 31743,84 | 0,004% | 10 (–) |
| Li_31 | 34330,94 | 34332,15 | 34333,35 | **34330,95** | **34330,95** | 34330,94 | 0,00% (atingido) | 10 (10) |
| Li_32 | 37159,41 | 37193,09 | 37308,69 | 37241,82 | **37183,79** | 37183,79 | 0,066% | 11 (11) |

Com a melhor rota de cada instância, 7 dos 12 ótimos do Li foram atingidos (Li_21, 23, 24, 26,
28, 29, 31) e o gap médio cai de 0,43% para **0,34%**. Li_27 passou a usar 20 rotas, como a solução
conhecida; Li_25 segue com uma rota a mais (20 × 19). A variação entre sementes (ex.: Li_32 de
0,07% a 0,40%) indica que várias sementes curtas rendem mais que uma única execução longa.

## Comparação com a literatura

Fonte dos valores: Uchoa et al. (2017) [5], Tabelas 4 e 5 (ótimos de A e B), 10 (BKS do Li em 2017)
e 14 (HGS de Vidal et al. [4], 10 execuções feitas por Uchoa et al.). Preprint consultado:
optimization-online.org/wp-content/uploads/2014/10/4597.pdf. O site do CVRPLIB não respondeu nesta
consulta (2026-12-02); melhorias posteriores a 2017 não tiveram autor e ano conferidos.

### Conjuntos A e B — 46/46 ótimos

Instâncias de Augerat et al. (1995) [1]; todas com até 100 clientes, otimalidade provada por
Fukasawa et al. (2006) [3]. Os 46 ótimos das Tabelas 4 e 5 coincidem com os `.sol` do repositório e
as rotas salvas em `arq_sol/` atingem todos (41 com a semente 1; 5 com sementes extras).

### Li — 7/12 iguais ao melhor da literatura

Instâncias de Li, Golden e Wasil (2005) [2]. A coluna MD da Tabela 10 coincide com os 12 limites de
`Vrp-Set-Li/route_length_limits.csv`.

| Instância | BKS 2017 | HGS [4] melhor de 10 | HGS média | Nosso melhor | Gap vs HGS melhor |
|---|---|---|---|---|---|
| Li_21 | 16212,74 | 16212,83 | 16212,83 | 16212,83 | empate |
| Li_22 | 14499,04 | 14528,19 | 14545,76 | 14597,99 | +0,48% |
| Li_23 | 18801,12 | 18801,13 | 18826,22 | 18801,13 | empate |
| Li_24 | 21389,33 | 21389,43 | 21389,43 | 21389,43 | empate |
| Li_25 | 16668,51 | 16705,11 | 16753,56 | 16996,74 | +1,75% |
| Li_26 | 23971,74 | 23977,73 | 23977,73 | 23977,73 | empate |
| Li_27 | 17343,38 | 17383,18 | 17411,96 | 17554,07 | +0,98% |
| Li_28 | 26565,92 | 26566,04 | 26566,04 | 26566,04 | empate |
| Li_29 | 29154,33 | 29154,34 | 29154,34 | 29154,34 | empate |
| Li_30 | 31742,51 | 31742,64 | 31742,64 | 31743,84 | +0,004% |
| Li_31 | 34330,84 | 34330,94 | 34330,94 | 34330,94 | empate |
| Li_32 | 37159,41 | 37159,41 | 37159,41 | 37183,79 | +0,07% |

- Em Li_21/24/26/28/31 o BKS de 2017 fica 0,1–6 unidades abaixo do próprio HGS; a causa (outra
  convenção de distância nos trabalhos originais) é [não confirmada]. O HGS mede como o nosso código
  e é a referência justa.
- Li_25 e Li_27: os `.sol` do repositório (16665,70 e 17320,00) são menores que o BKS de 2017;
  melhorias posteriores, autoria [não confirmada].
- Ficamos atrás nas três instâncias de limite de comprimento apertado (Li_22/25/27, MD 900–1000),
  onde a média do HGS também fica 0,3–0,5% acima do seu melhor.
- Tempo: HGS 8–60 min por execução (máquina de Uchoa et al.); nós 6 h + sementes de 2 h
  (hardware diferente, comparação indicativa).

### Loggi (Vrp-Set-D)

LoggiBUD (Loggi), usado no 12º DIMACS Implementation Challenge: Vehicle Routing (2021). Os melhores
valores conhecidos são os `.sol` do repositório; autor e ano de cada um [não confirmados]. Matriz de
distâncias por rua lida do `.vrp` (`EDGE_WEIGHT_TYPE: EXPLICIT`, suporte adicionado em `cvrp.py`;
os 6 `.sol` recalculados batem exatamente com o custo declarado).

Execução: `--granular 30 --beta 4 --ants 10 --time_limit 7200 --elitist --AG --save_routes`, 6
instâncias em paralelo, sementes 1–7 de 2 h (`analise/analise_Ant_AG_ACO_20261202233119_Loggi.csv` e
`analise/analise_Ant_AG_ACO_20261203032248_Loggi_sementes.csv`). Na semente 2 o Mac entrou em
repouso por bateria fraca (04:28–09:12) e trabalhou só ~1 h. Melhor rota salva (viável, frota igual
à da solução conhecida):

| Instância | Melhor conhecido | Semente 1 | Melhor de 1–7 | Gap | Semente |
|---|---|---|---|---|---|
| Loggi-n401-k23 | 336903 | 338295 | 337685 | 0,23% | 3 |
| Loggi-n501-k24 | 177176 | 178978 | 177671 | 0,28% | 3 |
| Loggi-n601-k19 | 113155 | 113501 | 113501 | 0,31% | 1 |
| Loggi-n601-k42 | 347059 | 348645 | 348079 | 0,29% | 5 |
| Loggi-n901-k42 | 246301 | 250792 | 249098 | 1,14% | 4 |
| Loggi-n1001-k31 | 284356 | 290517 | 288644 | 1,51% | 7 |

Gap médio 1,03% (semente 1) → 0,63% (melhor de 7). Nenhuma atingiu o melhor conhecido; o ganho por
semente extra cai rápido (as sementes 5–7 melhoraram só 2 das 6 instâncias).

### Referências

1. Augerat, P.; Belenguer, J. M.; Benavent, E.; Corberán, A.; Naddef, D.; Rinaldi, G. (1995).
   *Computational results with a branch and cut code for the capacitated vehicle routing problem*.
   Tech. Rep. 949-M, Université Joseph Fourier, Grenoble.
2. Li, F.; Golden, B.; Wasil, E. (2005). Very large-scale vehicle routing: new test problems,
   algorithms, and results. *Computers & Operations Research*, 32(5), 1165–1179.
3. Fukasawa, R.; Longo, H.; Lysgaard, J.; Poggi de Aragão, M.; Reis, M.; Uchoa, E.; Werneck, R.
   (2006). Robust branch-and-cut-and-price for the capacitated vehicle routing problem.
   *Mathematical Programming*, 106(3), 491–511.
4. Vidal, T.; Crainic, T. G.; Gendreau, M.; Lahrichi, N.; Rei, W. (2012). A hybrid genetic algorithm
   for multidepot and periodic vehicle routing problems. *Operations Research*, 60(3), 611–624.
5. Uchoa, E.; Pecin, D.; Pessoa, A.; Poggi, M.; Subramanian, A.; Vidal, T. (2017). New benchmark
   instances for the capacitated vehicle routing problem. *European Journal of Operational
   Research*, 257(3), 845–858 (páginas [não confirmadas] no preprint).

## Consequências

- Resultados com `--AG` mudam (melhoram); para reproduzir a ADR 0003 use
  `--no_penalty --split_rate 0 --ga_every 5 --ga_children 10`.
- Sem `--AG`, a eliminação de rota passa a ser a penalizada (também muda resultados; `--no_penalty`
  restaura o comportamento anterior).
- A busca penalizada e o 3-opt vetorizado assumem matriz simétrica (todas as instâncias são EUC_2D;
  há verificação).
