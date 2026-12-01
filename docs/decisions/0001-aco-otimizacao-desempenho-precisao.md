# 0001 — Otimização de desempenho e precisão do ACO

- Status: aceita
- Data: 2026-12-01

## Contexto

A análise de `docs/roadmap.md` encontrou bugs que invalidavam o ACO (feromônio nunca atualizado,
parada prematura, `--AG` ignorado, ótimo não lido) e um gargalo de desempenho: ~60% do tempo era
indexação escalar de `np.matrix`. O usuário pediu para executar as instâncias A e B e otimizar
desempenho e precisão.

## Decisão

1. **Desempenho sem mudar resultados da busca local**: matriz de custos inteira (`CVRP.c`, ndarray)
   e cópia em listas (`CVRP.cl`) usada nos laços quentes (`tsp.py`, vizinhanças, `route_cost`);
   cargas por prefixo no 2-opt*. Validado: VND e Busca Tabu produzem soluções idênticas às do
   código antigo com a mesma semente, 7–9× mais rápido.
2. **ACO MAX-MIN com reforço por ranking** (substitui o esquema que não tinha efeito):
   - probabilidade ∝ `τ^alpha · (1/d)^beta` (padrão `alpha=1`, `beta=2`), roleta vetorizada;
   - a rota volta ao depósito só quando nenhum cliente cabe (antes o depósito podia ser sorteado);
   - removida a regra "carga < 50% prioriza nós longe do depósito";
   - as `k` melhores formigas da iteração depositam `(k−r)/custo`; `--elitist` deposita `k/melhor`;
     `--worst` aplica evaporação extra nas arestas da pior formiga que não estão na melhor;
   - feromônio limitado a `[τmin, τmax]`, `τmax = Σpesos/(ρ·melhor)`, `τmin = τmax/2n`.
3. **Busca local**: VND em toda formiga; Busca Tabu (`max(2, n/10)` rodadas shake+VND) só na
   melhor formiga da iteração (antes: 2 rodadas em toda formiga, o que descartava a construção).
4. **Solução inicial**: vizinho mais próximo + VND; a solução do AG é usada se viável e melhor.
5. **Parada**: `--ite` é o máximo real de iterações; para após `--patience` iterações sem melhora
   (padrão `max(10, ite/3)`). Sem `--ite`, padrão 100 (antes era forçado `ite=2, ants=20`).
6. **Execução sequencial e reprodutível**: removidas as threads (sem ganho por causa do GIL);
   `--seed` semeia `random` e `numpy`. Paralelismo passa a ser entre instâncias (`--workers`).
7. **Correções**: `--AG` respeitado; AG executa `--ag_generations` gerações (o laço não
   incrementava o contador); ótimo lido do `.sol`; `_shake` limita `k` ao nº de rotas;
   `CVRP.plot` com `routes=None`; `--dataset` aceita várias pastas.
8. **CSV**: as 8 colunas antigas mantidas (agora com `Valor Otimo` real; `Desvio padrão` mantém a
   fórmula `stdev([custo, ótimo])`, igual aos CSVs antigos), mais `Gap (%)`, `Otimo atingido` e
   `Semente`. `--save_routes` grava a melhor rota em `arq_sol/`; `main_plot.py` corrigido.
9. **Limite de frota**: a primeira execução completa mostrou B-n51-k7 e B-n57-k7 com custo *abaixo*
   do ótimo conhecido usando 8 rotas (o ótimo CVRPLIB assume k = 7). Passou-se a comparar soluções
   pela chave `(rotas acima de k, custo)` no ACO e no `--save_routes`; `Otimo atingido` exige
   `rotas ≤ k`. `--no_fleet_limit` desliga a priorização.

## Consequências

- Resultados novos **não são comparáveis um a um** com os CSVs antigos de `analise/`: o algoritmo
  mudou. A comparação antigo × novo nas instâncias A e B está em
  `analise/comparacao_baseline_otimizado_AB.csv`.
- O comportamento antigo continua disponível no histórico do git (commit `522e221`).
- `requirements`: o import de `past.builtins` foi removido de `cvrp_ag_runner.py`.
