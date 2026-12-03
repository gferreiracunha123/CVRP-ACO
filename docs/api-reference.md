# Interfaces

**Não há API HTTP, endpoints, controllers, autenticação ou autorização.** As interfaces do projeto são
a linha de comando e as classes Python.

## CLI — `main.py`

| Argumento | Tipo / padrão | Efeito |
|---|---|---|
| `--ite` | int / 100 | máximo de iterações do ACO |
| `--ants` | int / 20 | formigas por iteração |
| `--evapor` | float / 0.1 | taxa de evaporação ρ |
| `-k` | int / 3 | formigas que reforçam (ranking) e rotas destruídas no shake |
| `--worst` | flag | evaporação extra nas arestas da pior formiga |
| `--elitist` | flag | a melhor solução global também reforça |
| `--alpha` / `--beta` | float / 1.0 / 2.0 | expoentes do feromônio e da heurística 1/distância |
| `--patience` | int / `max(10, ite/3)` | iterações sem melhora até parar |
| `--AG` | flag | AG memético integrado ao ACO (`memetic_ga.py`) |
| `--ga_pop` | int / 20 | tamanho da população do AG memético |
| `--ga_every` | int / 1 | iterações do ACO entre rodadas do AG |
| `--ga_children` | int / 30 | filhos por rodada do AG |
| `--restart` | int / desligado | iterações sem melhora até reiniciar o feromônio |
| `--no_eliminate` | flag | desliga a eliminação de rota |
| `--no_penalty` | flag | eliminação de rota e AG só com soluções viáveis (sem busca penalizada nem OX + Split) |
| `--split_rate` | float / 0.5 | probabilidade de o AG usar OX + Split em vez do cruzamento por setor |
| `--ag_legacy` | flag | solução inicial com o AG antigo (`cvrp_ag_*`; ignora limite de comprimento) |
| `--num_populations` | int / 5 | populações do AG antigo |
| `--total_iters` | int / 100 | escala da penalidade do AG antigo |
| `--ag_generations` | int / 1 | gerações do AG antigo |
| `--file` | str / `''` | filtro por substring no caminho da instância |
| `--dataset` | uma ou mais pastas / `dataset` | onde procurar `.vrp` (na pasta e em subpastas imediatas) |
| `--seed` | int / aleatória | semente (registrada no CSV) |
| `--workers` | int / 1 | instâncias em paralelo (processos) |
| `--granular` | int / auto | vizinhos mais próximos por cliente na construção e na busca local; `0` = varredura completa (auto: 0 se n ≤ 200, senão 30) |
| `--ls_iters` | int / `min(max(2, n/10), 8)` | rodadas da Busca Tabu na melhor formiga |
| `--time_limit` | float / sem limite | segundos de ACO por instância (checado entre formigas) |
| `--cost_scale` | int / auto | escala do custo inteiro: 1 se coordenadas inteiras (TSPLIB), senão 1000 (3 casas) |
| `--no_fleet_limit` | flag | não prioriza soluções com até k rotas (k do `-kN` no nome) |
| `--save_routes` | flag | grava a melhor rota em `arq_sol/<instancia>.vrp.result`, só se melhor que a existente |
| `--output` | caminho / `analise/analise_Ant_<ACO\|AG_ACO>_<timestamp>.csv` | CSV de saída |

Saída: um CSV novo em `analise/` por execução, prints no stdout.

## CLI — `main_plot.py`

`python main_plot.py [--dataset DIR ...] [--filter TEXTO] [--ext png|svg]`

Para cada `arq_sol/*.result` (filtrado por substring), encontra a instância nas pastas de `--dataset`
(padrão: `dataset/Vrp-Set-A` e todas as `Vrp-Set-*` da raiz) e grava `images/pt/<instancia>.<ext>` e
`images/in/<instancia>.<ext>` (padrão `png`, como as imagens existentes).

## Classes e funções principais

### `cvrp.CVRP(path: str)`
- Atributos: `n`, `q`, `coord: ndarray[n,2]`, `d: ndarray[n]`, `dl: list`, `c: ndarray[int]` (lazy,
  arredondada), `cl: list[list[int]]` (mesma matriz em listas, para laços quentes),
  `optimal_value: float | None` (lido do `.sol`; senão do `COMMENT` se for só um número),
  `max_vehicles: int | None` (`-kN` do nome), `cost_scale: int`.
- `CVRP(path, cost_scale=None, max_route_length=None)`; `max_length` / `max_length_scaled`
  (limite de comprimento por rota, None se não houver); `read_route_length_limit(path, name)`; `neighbors(k) -> ndarray[n, k]` (k clientes mais próximos);
  `real_cost(routes) -> float` (custo na unidade original).
- `read_optimal_value(path) -> float | None` (estático).
- `read_explicit_matrix(problem) -> ndarray | None` (estático): matriz de `EDGE_WEIGHT_SECTION` quando
  `EDGE_WEIGHT_TYPE: EXPLICIT` (força `cost_scale = 1`); `None` nos demais tipos.
- `route_cost(routes: list[list[int]]) -> int`, `route_one_cost(route) -> int`
- `is_feasible(routes) -> bool` (imprime o motivo)
- `plot(routes=None, edges=None, clear_edges=True, stop=True, sleep_time=0.01, nome=None, language="pt")`

### `main.runner(heuristica_name, arq, file, ..., alpha, beta, patience, seed, ag_generations) -> list`
Resolve uma instância e devolve a linha do CSV (grava em `arq` se informado).

### `heuristicas.Heuristicas(cvrp: CVRP, plot=False)`
- `ant_colony(sol, ite, ants, evapor=0.1, k=1, worst=False, elitist=False, alpha=1.0, beta=2.0, patience=None, ls_iters=None, tenure=10, max_vehicles=None, granular=None, time_limit=None, restart=None, eliminate=True, ga=False, ga_pop=20, ga_every=1, ga_children=30, ga_init_children=None, penalty=True, split_rate=0.5) -> (cost, routes, last_iter)`
- `set_granular(k)`; vizinhanças granulares `swap_granular`, `replace_granular`, `two_opt_star_granular`
  (mesmo contrato das vizinhanças completas)
- `tabu_search(ite, k, tenure, reset_factor=1.05, cost=None, sol=None) -> (cost, sol)`
- `VND(sol, cost=None) -> (cost, sol)`
- Vizinhanças `swap`, `replace`, `two_opt_star`, `intra_route`: `(route, cost) -> (changed, cost)`,
  **modificam `route` in-place** e fazem `assert is_feasible`.

### `tsp.two_opt(route, mat)`, `tsp.three_opt(route, mat) -> bool`
In-place; `mat` é a matriz em listas (`cvrp.cl`); retornam se houve mudança.
`tsp.three_opt_np(route, cmat) -> bool | None`: mesma sequência de movimentos com numpy (`cmat` =
`cvrp.c`, simétrica); devolve `None` para rotas com menos de 30 nós (use `three_opt`).

### AG memético — `memetic_ga.MemeticGA(heuristicas, rank, pop_size=20, mutation_rate=0.3, elimination_rate=0.3, penalized=None, split_rate=0.5)`
- `add(cost, routes) -> bool`, `best`, `crossover(a, b, require_feasible=True)`, `giant_tour(routes)`,
  `order_crossover(tour_a, tour_b)`, `split(tour)`, `mutate(routes)`, `make_child()`,
  `evolve(children, deadline=None, clock=None)`.

### Busca penalizada — `penalized_search.PenalizedSearch(heuristicas, target_feasible=0.3, granular=None, rng=random)`
- `run(routes, scale=1.0) -> (routes, feasible)`, `repair(routes)`, `educate(routes, repair_rate=0.5)
  -> routes | None`, `record(routes)` (adapta `pq`/`pl`), `eliminate_route(sol, cost, rank, attempts=2)`.
- `Heuristicas.eliminate_route(sol, cost, rank=None, attempts=3)`, `Heuristicas._insert_all(routes, customers)`.

### AG antigo (`--ag_legacy`)
- `CVRPInfo(data_file, debug=False)` — instância 1-based.
- `CVRPAdvancedGA(info, num_populations, total_iters)` — `.step() -> Solution`, `.best_solution`.
- `CVRPRunnerAg(algorithm, iterations).run() -> Solution | None`.
- `Route.cast_list_int() -> list[int]`.

### `assignment.assignment(C: np.matrix) -> (dcost, x, v, u)`
Não utilizado.
