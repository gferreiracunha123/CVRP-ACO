# Arquitetura

## 1. Arquitetura atual

Scripts Python soltos na raiz (~1.600 linhas), importados por nome de módulo (exige rodar a partir da
raiz). Há um `__init__.py` vazio na raiz, mas o código não é usado como pacote.

### Módulos e responsabilidades

| Módulo | Responsabilidade | Depende de |
|---|---|---|
| `main.py` | CLI, descoberta de instâncias, orquestração AG→ACO, tempo, escrita do CSV | todos abaixo |
| `cvrp.py` — `CVRP` | Carrega `.vrp` (tsplib95), matriz `c` arredondada (lazy), `route_cost`, `is_feasible`, `plot` | tsplib95, numpy, scipy, networkx, matplotlib |
| `heuristicas.py` — `Heuristicas` | ACO (`ant_colony`, `_ant_run`, `_reinforcement`), Busca Tabu (`tabu_search`, `_shake`, `_is_tabu`), `VND` e vizinhanças | `cvrp`, `tsp`, tqdm (importado, não usado) |
| `tsp.py` | `two_opt`, `three_opt` e `three_opt_np` (vetorizado, mesmo resultado) intra-rota (in-place) | numpy |
| `memetic_ga.py` | AG memético (`--AG`): população de soluções do ACO, cruzamento por setor e OX + Split, mutação, educação, eliminação de rota | `heuristicas`, `penalized_search` (via instância) |
| `penalized_search.py` | `PenalizedSearch`: busca local com penalidade adaptativa para capacidade/comprimento, reparo, eliminação de rota penalizada | `heuristicas` (via instância), `tsp` |
| `cvrp_ag_info.py` | Modelo do AG antigo (`--ag_legacy`): `Route`, `Solution`, `CVRPInfo` (leitura própria, distâncias float, 1-based) | tsplib95 |
| `cvrp_ag_advancedga.py` | `AGAPopulation` (operadores) e `CVRPAdvancedGA` (multi-população) | `cvrp_ag_algorithm` |
| `cvrp_ag_algorithm.py` | Classe base trivial `CVRPAlgorithm` | — |
| `cvrp_ag_runner.py` | `CVRPRunnerAg.run` — laço do AG | `future` (`past.builtins`, import não usado) |
| `main_plot.py` | Lê `arq_sol/*.result` e gera SVGs | `cvrp` |
| `assignment.py` | Algoritmo de atribuição (tipo Húngaro). **Não é importado por nenhum módulo** | numpy |
| `custo.py` | Script avulso: recalcula o custo de uma solução fixa da A-n32-k5 (executa ao importar) | numpy, scipy |

### Fluxo de execução (`python main.py`)

```mermaid
flowchart TD
    A[main.py: lista .vrp de --dataset] --> B[filtra --file; --workers processos]
    B --> C[cria analise/analise_Ant_<ACO|AG_ACO>_<timestamp>.csv]
    C --> D{para cada instância}
    D --> E[CVRP + Heuristicas, semente]
    E --> F[AG se --AG: CVRPRunnerAg → CVRPAdvancedGA]
    F --> G[converte rotas 1-based → 0-based]
    G --> H[Heuristicas.ant_colony]
    H --> I[por iteração: N formigas sequenciais → _ant_run vetorizado]
    I --> J[VND em cada formiga; tabu_search na melhor da iteração]
    J --> K[evaporação + reforço por ranking, limites MAX-MIN]
    K --> H
    H --> L[append linha no CSV]
```

### Dois modelos de dados paralelos

| Aspecto | Lado ACO (`CVRP`) | Lado AG (`CVRPInfo`) |
|---|---|---|
| Índices | 0-based, depósito = 0 | 1-based, depósito = 1 (posição 0 dos vetores = sentinela -1) |
| Rota | `list[int]` `[0, c1, ..., ck]`, retorno implícito | `Route.route` `[1, c1, ..., ck, 1]` |
| Solução | `list[list[int]]` | `Solution` com `routes: list[Route]` |
| Distância | `np.round` da euclidiana (convenção TSPLIB) | euclidiana float |
| Leitura | `tsplib95.load` | `tsplib95.load` + `open()` não usado |

A ponte é feita em `main.py:83-93` (`cast_list_int` e `-1`). O depósito final duplicado (`[0,...,0]`)
não é removido na conversão.

### Problemas arquiteturais identificados

- **Duplicação**: leitura de instância e cálculo de distâncias em `cvrp.py` e `cvrp_ag_info.py`, com
  regras de arredondamento diferentes.
- **Acoplamento**: `main.py` mistura CLI, descoberta de arquivos, orquestração, métricas e I/O de CSV.
  `Heuristicas` concentra ACO, Tabu, VND e vizinhanças (495 linhas) e guarda estado mutável
  (`tabu_list`) no objeto, o que impede rodar tabu em paralelo.
- **Configuração embutida**: dezenas de constantes mágicas (800 cromossomos, 12 pais, `0.4·ants`,
  `0.7·ite`, tenure 10, reset 1.01, `q·0.5`, `max_route_len=10`) sem ponto único de configuração.
- ~~Paralelismo com threads~~ e ~~sem reprodutibilidade~~: resolvidos na ADR 0001 (execução
  sequencial com `--seed`, paralelismo entre instâncias com `--workers`).
- **Caminhos frágeis**: `main_plot.py` aponta para `dataset/Vrp-Set-Li`, que foi movida para a raiz
  no commit `7eb2ab1`.
- **Erros silenciados**: `except: pass`/`break` em `cvrp_ag_runner.py`, `cvrp_ag_advancedga.py`,
  `main_plot.py`.
- **Código morto**: `assignment.py`, `custo.py`, `main.calculate_stop_criteria`, `main.cria_arq_plot`.

## 2. Arquitetura desejada (proposta)

Objetivo: manter os mesmos algoritmos, mas separar responsabilidades para permitir testes,
reprodutibilidade e comparação justa de variantes.

```
cvrp_aco/
  instance.py        leitura única de .vrp/.sol, matriz de distâncias (uma convenção), ótimo conhecido
  solution.py        representação única (0-based), custo, viabilidade
  construction/aco.py      colônia de formigas (feromônio funcional)
  local_search/            vizinhanças, VND, Busca Tabu (estado local, não no objeto)
  genetic/                 AG adaptado para usar instance/solution
  experiment.py      execução por instância, sementes, métricas (gap vs ótimo)
  reporting.py       CSV e plots
  cli.py             argparse → config imutável (dataclass)
tests/
```

## 3. Diferenças atual × desejada

| Tema | Atual | Desejado |
|---|---|---|
| Organização | scripts na raiz | pacote + `tests/` |
| Modelo de solução | dois (0-based e 1-based) | um, com adaptador temporário para o AG |
| Distância | arredondada (ACO) e float (AG) | uma convenção explícita (TSPLIB nint) |
| Configuração | constantes espalhadas + CLI parcialmente ignorada | dataclass de config, CLI respeitada |
| Ótimo conhecido | não lido (0) | lido do `.sol`, gap % calculado |
| Reprodutibilidade | nenhuma | semente por execução registrada no CSV |
| Testes | nenhum | pytest com testes de invariantes e regressão |
| Dados | `dataset/` + pastas na raiz | um diretório de instâncias configurável |

A migração deve ser incremental (ver `roadmap.md`) e cada correção que altere resultados deve ter
decisão registrada em `docs/decisions/`.
