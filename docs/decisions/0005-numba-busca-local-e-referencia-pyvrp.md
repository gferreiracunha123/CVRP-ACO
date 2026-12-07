# 0005 — Kernels numba exatos na busca local e referência PyVRP (HGS)

- Status: aceita
- Data: 2026-12-05

## Contexto

Para a revisão do artigo, o usuário pediu: 10 sementes em A e B com teste estatístico, uma amostra do
conjunto X (Uchoa et al., 2017), comparação com o HGS rodando na mesma máquina com o mesmo tempo e
redução do tempo de execução — **sem mudar a proposta do algoritmo**. O perfil de uma execução curta
do Li_32 mostrou o tempo concentrado em `PenalizedSearch.run` (56%), no 3-opt/2-opt intra-rota (29%)
e nas vizinhanças granulares (23%), todos laços em Python puro.

## Decisão

1. **`ls_kernels.py`** (numba 0.68.1): portes linha a linha, com a mesma ordem de movimentos e de
   operações aritméticas (int64 para distâncias/cargas, float64 para penalidades), de:
   - laço intra-rota `two_opt` → `three_opt` (`intra_opt`), usado por `Heuristicas.intra_route` e pela
     busca penalizada (substitui `tsp.two_opt`, `tsp.three_opt` e `tsp.three_opt_np` nesses pontos);
   - uma passada da fase entre rotas de `PenalizedSearch.run` (`penalized_pass`, rotas em arrays de
     tamanho fixo); o embaralhamento da ordem dos clientes continua em Python, com a mesma fonte
     aleatória, então a trajetória não muda;
   - a recursão de Bellman do `MemeticGA.split` (`split_dp`).
   `tsp.py` fica como referência (usado nos testes diferenciais). As vizinhanças granulares do VND
   continuam em Python (candidatas a um próximo passo).
2. **`pyvrp_baseline.py`** (pyvrp 0.14.1): roda o HGS do PyVRP sobre exatamente o mesmo modelo
   (mesma matriz inteira escalada, capacidade, limite de comprimento, frota), com tempo fixo, regra do
   DIMACS (2,4 s por cliente) ou o mesmo tempo de cada execução nossa (`--time_csv`). Toda solução é
   conferida com `CVRP.is_feasible` e o custo é recalculado (erro se divergir do PyVRP).
3. Dependências fixadas em `environment.yml` e `requirements.txt`.

## Evidência de exatidão

- Teste diferencial do kernel intra-rota contra `tsp.py`: 900 rotas aleatórias (3 a 110 clientes) em
  A-n80-k10, Li_32 e Loggi-n401-k23 — 0 divergências.
- Ponta a ponta, mesma semente, parada por iterações, código antigo × novo: 21 execuções (8 instâncias
  de A/B × sementes 1 e 2, Li_25, Li_31, Loggi-n401-k23, X-n101-k25, X-n256-k16) com rotas e custos
  idênticos.
- Tempo: Li_32 com 3 iterações, mesma carga de máquina: 227,6 s → 60,0 s (3,8×), mesmo custo
  (37562,561) e mesma iteração; X-n256-k16 com 15 iterações: 79 s → 19 s.

## Consequências

- Nenhum resultado muda com a mesma semente e parada por iterações. Com `--time_limit`, cada execução
  faz mais iterações no mesmo tempo, então os resultados por tempo melhoram (e deixam de ser idênticos
  aos de execuções antigas com o mesmo limite).
- Primeira execução compila os kernels (cache em `__pycache__`, `cache=True`).
- Novas dependências: numba (e llvmlite) e pyvrp (só para as execuções de referência).
