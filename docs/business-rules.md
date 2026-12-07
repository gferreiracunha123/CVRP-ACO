# Regras do problema e do algoritmo

Descreve o comportamento **implementado**. Onde o comportamento difere da intenção aparente do
código, isso é dito explicitamente.

## 1. Modelo do CVRP

- Nó 0 (ACO) / nó 1 (AG) é o depósito; os demais são clientes com demanda `d[i]`.
- Todos os veículos têm capacidade `q`. O número de veículos não é uma restrição rígida; quando a
  instância indica a frota (`-kN` no nome, `CVRP.max_vehicles`), o ACO **prioriza** soluções com até N
  rotas (ver §4). O ótimo conhecido do CVRPLIB assume no máximo N rotas.
- Distância (ACO): `rint(euclidiana · cost_scale)`, inteira. `cost_scale = 1` (convenção TSPLIB
  `EUC_2D`) quando todas as coordenadas são inteiras (A, B); senão `1000` (ponto fixo com 3 casas),
  pois conjuntos como Li publicam ótimos com distâncias reais. O CSV reporta `custo / cost_scale`.
- Custo de uma rota `[0, c1..ck]`: soma das arestas consecutivas **mais** o retorno `ck→0`
  (`cvrp.py:103-113`, índice `i-1` fecha o ciclo). Custo total = `floor` da soma.
- Comprimento máximo por rota (DVRP): quando a instância tem limite (`DISTANCE` no `.vrp` ou
  `route_length_limits.csv` na pasta do conjunto — caso do Li), o comprimento fechado de cada rota
  deve ser ≤ limite. A e B não têm limite.
- Viabilidade (`CVRP.is_feasible`): carga de cada rota ≤ `q`; comprimento ≤ limite (se houver); cada
  cliente visitado exatamente uma vez. Não verifica se a rota começa no depósito.

## 2. Orquestração (`main.runner`)

1. Semeia `random` e `numpy` com `--seed` (ou uma semente aleatória, registrada no CSV).
2. Se `--AG`: executa o AG por `--ag_generations` gerações e converte as rotas para 0-based.
3. Executa o ACO (com a solução do AG como candidata inicial, se houver).
4. Grava uma linha no CSV: rotas, custo, tempo, última iteração, ótimo, desvio, gap, semente.
   Com `--workers > 1` as instâncias rodam em processos separados e só o processo pai escreve o CSV.

## 3. AG memético (`memetic_ga.py`, `--AG`)

Usa o mesmo modelo, custos e restrições do ACO (capacidade, comprimento máximo, frota).

- **População inicial** (`--ga_pop`, 20): a solução gulosa + construções aleatórias guiadas só pela
  heurística, cada uma melhorada por VND; depois `2·ga_pop` filhos antes de o ACO começar.
- **Seleção**: torneio binário. **Substituição**: estado estacionário — o filho entra se não for
  duplicado (mesmo custo e mesmas rotas) e for melhor que o pior membro.
- **Cruzamento por setor**: uma rota aleatória do pai B e suas vizinhas em ângulo em torno do depósito
  (1 a ⌊rotas/3⌋ rotas) são copiadas inteiras para o pai A, depois de retirar seus clientes das rotas
  de A.
- **Cruzamento OX + Split** (probabilidade `--split_rate`, 0,5): cada pai vira um "tour gigante"
  (rotas ordenadas pelo ângulo em torno do depósito, clientes concatenados); o cruzamento de ordem
  (OX) copia um trecho do pai A e completa na ordem do pai B; o Split divide o tour em rotas de custo
  mínimo (programação dinâmica), aceitando até 1,5·Q de carga e 1,5·L de comprimento com penalidade.
- **Mutação** (30%, só no cruzamento por setor): move um cliente para uma posição viável de outra rota.
- **Educação** (padrão): busca local penalizada (seção "Busca penalizada"); se o filho continuar
  inviável, reparo com 50% de chance (senão é descartado); com 30% de chance, eliminação de rota.
  Com `--no_penalty`: o filho do cruzamento por setor é descartado se inviável, a educação é o VND e
  não há OX + Split.
- **Integração**: a melhor formiga de cada iteração entra na população; a cada `--ga_every` (1)
  iterações são gerados `--ga_children` (30) filhos; se um filho for melhor que a melhor formiga da
  iteração, ele a substitui (e portanto reforça o feromônio e pode virar a melhor global).

## 3b. AG antigo (`cvrp_ag_*`, `--ag_legacy`)

- `num_populations` populações independentes (`--num_populations`, padrão 5).
- Cada população: 800 soluções iniciais gulosas-aleatórias (próximo cliente mais próximo do último
  nó com prob. 0,9, senão do depósito), com no máximo `max_route_len = 10` clientes por rota,
  respeitando capacidade, melhoradas por troca de nós tipo 2-opt (`steep_improve_route`, até 1000
  passos). Mantidas num heap por custo.
- Geração (`AGAPopulation.step`): para os pares entre os 12 melhores; com prob. 0,2 o segundo pai é
  aleatório (posição ≥ 10). Crossover "biggest overlap" (95%) ou "simple random" (5%), 3 tentativas
  mantendo o melhor filho; mutação (move um cliente, mesma rota com prob. 0,25); reparo (move um
  cliente da rota mais carregada para a menos carregada se exceder capacidade); melhoria 2-opt;
  filho substitui as piores posições do heap.
- Fitness = custo + penalidade adaptativa quadrática pelo excesso de capacidade, crescente com
  `iters / total_iters` (`--total_iters`, padrão 100, **usado só na penalidade**).
- Execução (`CVRPRunnerAg.run`): roda `--ag_generations` gerações (padrão 1). `ValueError`/`IndexError`
  de operadores interrompem o laço e devolvem a melhor solução até então (com aviso no stdout).
- A solução do AG pode ser inviável (fitness penalizado permite excesso de capacidade).

## 4. Colônia de formigas (`Heuristicas.ant_colony`) — MAX-MIN com ranking

Parâmetros: `ite` (máx. iterações), `ants`, `evapor` (ρ, 0,1), `k` (3), `worst`, `elitist`,
`alpha` (1), `beta` (2), `patience` (padrão `max(10, ite/3)`), `ls_iters` (padrão `max(2, n/10)`),
`tenure` (10).

### Inicialização

- Solução de referência: construção gulosa (vizinho mais próximo) + VND. Se uma solução inicial
  viável for fornecida (AG), ela passa por VND e é usada se for melhor.
- `τmax = W / (ρ · melhor)`, com `W = k(k+1)/2 (+ k se elitist)`; `τmin = τmax / 2n`.
  Feromônio inicial = `τmax` em todas as arestas.

### Construção por formiga (`_ant_run`)

- Rotas começam no depósito e são estendidas enquanto existir cliente não visitado que caiba na
  carga restante; só então voltam ao depósito.
- Próximo nó por roleta com peso `τ[v,i]^alpha · (1/c[v,i])^beta` (distâncias 0 tratadas como 1).

### Restrição de comprimento na busca

Com limite `L`: a construção só considera clientes `i` com `comprimento atual + c[v,i] + c[i,0] ≤ L`;
swap e replace mantêm o comprimento de cada rota e rejeitam movimentos que o excedam; 2-opt*
recalcula o comprimento das duas rotas novas antes de aceitar; 2-opt/3-opt intra-rota só encurtam.
Sem limite, nenhuma verificação extra é feita (resultados de A e B idênticos).

### Listas de candidatos (instâncias grandes)

Com `granular = K` (automático: K = 30 se n > 200): a construção sorteia só entre os K clientes
mais próximos do nó atual que ainda cabem (se nenhum, entre todos), e o VND usa as versões
granulares de swap, replace e 2-opt*, que só avaliam pares (cliente, um de seus K vizinhos).
Com n ≤ 200 o padrão é a varredura completa, e os resultados de A e B não mudam.

### Busca local

- Toda formiga: `VND` (ordem aleatória de `swap`, `replace`, `two_opt_star`, `intra_route` com 2-opt
  e 3-opt; primeira melhoria; remove rotas vazias).
- `intra_route` guarda as rotas que já são ótimo local de 2-opt/3-opt e não as reprocessa (exato:
  os dois movimentos são determinísticos). Rotas com 30+ nós usam o 3-opt vetorizado
  (`tsp.three_opt_np`), que faz exatamente a mesma sequência de movimentos.
- Vizinhanças granulares: um par (cliente, vizinho) só é reavaliado se uma das duas rotas mudou desde
  a última avaliação sem melhora daquele cliente (exato: o delta só depende das duas rotas).
- Melhor formiga da iteração: `tabu_search(ls_iters, k, tenure, reset_factor=1.01)`:
  - `_shake` destrói `min(k, nº de rotas)` rotas aleatórias (viram tabu com o custo atual) e recria
    cada cliente como rota trivial `[0, i]`; em seguida, `VND`;
  - movimentos que recriam uma rota tabu com custo ≥ ao registrado são proibidos;
  - aceita melhoria global; se o custo corrente passar de `melhor·1,01`, volta para a melhor.

### Eliminação de rota (padrão ligado; `--no_eliminate` desliga)

Na melhor formiga de cada iteração: para as 2 menores rotas, retira a rota e reinsere seus clientes
(maior demanda primeiro). Padrão: na posição de menor custo + penalidade, mesmo que estoure capacidade
ou comprimento, seguida da busca penalizada e de reparo; com `--no_penalty`: só em posições viáveis,
seguida de VND. Aceita o primeiro resultado viável melhor que a solução original.

### Busca penalizada (`penalized_search.py`; `--no_penalty` desliga)

Estratégia do HGS (Vidal et al.): durante a busca, rotas podem exceder a capacidade e o comprimento;
o objetivo é `distância + Pq·Σ excesso de carga + PL·Σ excesso de comprimento`.

- Movimentos sobre as listas de vizinhos (K = `--granular` ou 30): realocar o cliente antes/depois de
  um vizinho, realocar para uma rota vazia, troca e 2-opt* (duas variantes); depois 2-opt/3-opt
  intra-rota; repete até não haver melhora.
- Pesos iniciais: `Pq = maior distância / maior demanda`, `PL = 1`. A cada 50 educações do AG, cada
  peso é multiplicado por 1,2 se menos de 25% das soluções foram viáveis naquela restrição, ou por
  0,85 se mais de 35%.
- Reparo: a mesma busca com pesos ×10 e, se necessário, ×100.
- Soluções inviáveis nunca entram na população nem viram a melhor solução.

### Atualização de feromônio (por iteração)

1. Evaporação: `τ ← (1−ρ)·τ`.
2. As `k` melhores formigas da iteração depositam `(k−r)/custo` (r = 0 para a melhor) em cada aresta
   (simétrica, incluindo o retorno ao depósito).
3. `elitist`: a melhor solução global deposita `k/melhor`.
4. `worst`: arestas da pior formiga que não estão na melhor da iteração sofrem evaporação extra `(1−ρ)`.
5. `τ` é limitado a `[τmin, τmax]`; os limites são recalculados quando o melhor custo melhora.
6. Reinício (`--restart R`, desligado por padrão): a cada R iterações seguidas sem melhora, `τ = τmax`
   em todas as arestas; a melhor solução é mantida.

### Limite de frota

Com `max_vehicles = N` (padrão: o `-kN` do nome; desligue com `--no_fleet_limit`), toda comparação
entre soluções (melhor global, ranking do feromônio, aceitação do resultado da Busca Tabu) usa a
chave `(rotas acima de N, custo)`. Uma solução dentro da frota sempre vence uma que a excede.
Não é garantido encontrar solução com ≤ N rotas; nesse caso a melhor encontrada é reportada.

### Critério de parada

Para após `ite` iterações, `patience` iterações seguidas sem melhorar o melhor custo, ou ao
exceder `time_limit` segundos (verificado após cada formiga e ao fim de cada iteração).
Retorna `(melhor_custo, melhores_rotas, índice da última iteração executada)`.

### Reprodutibilidade

Execução sequencial; com a mesma semente e os mesmos parâmetros, o resultado é idêntico.

## 5. Métricas reportadas

Ver `docs/database.md` (CSV). Ótimo lido do `.sol`; `Gap (%) = 100·(custo − ótimo)/ótimo`.
