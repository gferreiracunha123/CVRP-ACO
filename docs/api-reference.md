# Interfaces

**Não há API HTTP, endpoints, controllers, autenticação ou autorização.** As interfaces do projeto são
a linha de comando e as classes Python.

## CLI — `main.py`

| Argumento | Tipo / padrão | Efeito real |
|---|---|---|
| `--ite` | int / `None` | iterações do ACO; se omitido vira 2 e força `ants=20` |
| `--ants` | int / 20 | formigas por iteração (ignorado se `--ite` omitido) |
| `--evapor` | float / 0.1 | taxa de evaporação (sem efeito: ver business-rules §4) |
| `-k` | int / 3 | nº de rotas destruídas no `_shake` e nº de soluções reforçadas |
| `--worst` | flag | reforço negativo da pior solução (sem efeito) |
| `--elitist` | flag | reforço da melhor global (sem efeito) |
| `--AG` | flag | **só** altera o nome do CSV (`ACO` × `AG_ACO`); o AG roda sempre |
| `--num_populations` | int / 5 | populações do AG |
| `--total_iters` | int / 100 | escala da penalidade do AG (não é critério de parada) |
| `--file` | str / `''` | filtro por substring no caminho da instância |

Saída: um CSV novo em `analise/` por execução, prints no stdout.

## CLI — `main_plot.py`

Sem argumentos. Plota cada `arq_sol/*Li*.result` em `images/pt` e `images/in`. Atualmente falha
(silenciosamente) porque procura as instâncias em `dataset/Vrp-Set-Li/`, que não existe mais.

## Classes e funções principais

### `cvrp.CVRP(path: str)`
- Atributos: `n`, `q`, `coord: ndarray[n,2]`, `d: ndarray[n]`, `c: np.matrix` (lazy, arredondada),
  `optimal_value` (= 0).
- `route_cost(routes: list[list[int]]) -> int`, `route_one_cost(route) -> int`
- `is_feasible(routes) -> bool` (imprime o motivo)
- `plot(routes=None, edges=None, clear_edges=True, stop=True, sleep_time=0.01, nome=None, language="pt")`
  — com `routes=None` lança `NameError` (`colors` indefinido).

### `heuristicas.Heuristicas(cvrp: CVRP, plot=False)`
- `ant_colony(sol, ite, ants, evapor=0.1, k=1, worst=False, elitist=False) -> (cost, routes, last_iter)`
- `tabu_search(ite, k, tenure, reset_factor=1.05, cost=None, sol=None) -> (cost, sol)`
- `VND(sol, cost=None) -> (cost, sol)`
- Vizinhanças `swap`, `replace`, `two_opt_star`, `intra_route`: `(route, cost) -> (changed, cost)`,
  **modificam `route` in-place** e fazem `assert is_feasible`.

### `tsp.two_opt(route, mat)`, `tsp.three_opt(route, mat) -> bool`
In-place; retornam se houve mudança.

### AG
- `CVRPInfo(data_file, debug=False)` — instância 1-based.
- `CVRPAdvancedGA(info, num_populations, total_iters)` — `.step() -> Solution`, `.best_solution`.
- `CVRPRunnerAg(algorithm, iterations).run() -> Solution | None` (ver bug do laço em business-rules §3).
- `Route.cast_list_int() -> list[int]`.

### `assignment.assignment(C: np.matrix) -> (dcost, x, v, u)`
Não utilizado.
