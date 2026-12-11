# Arquitetura

## 1. Arquitetura atual

Scripts Python soltos na raiz (~1.600 linhas), importados por nome de módulo (exige rodar a partir da
raiz). Há um `__init__.py` vazio na raiz, mas o código não é usado como pacote.

### Módulos e responsabilidades

| Módulo | Responsabilidade | Depende de |
|---|---|---|
| `main.py` | CLI, descoberta de instâncias, orquestração do ACO (+ AG memético), tempo, escrita do CSV | todos abaixo |
| `cvrp_aco/cvrp.py` — `CVRP` | Carrega `.vrp` (tsplib95), matriz `c` arredondada (lazy), `route_cost`, `is_feasible`, `plot` | tsplib95, numpy, scipy, networkx, matplotlib |
| `cvrp_aco/heuristicas.py` — `Heuristicas` | ACO (`ant_colony`, `_ant_run`, `_reinforcement`), Busca Tabu (`tabu_search`, `_shake`, `_is_tabu`), `VND` e vizinhanças | `cvrp`, `ls_kernels`, `memetic_ga`, `penalized_search` |
| `cvrp_aco/memetic_ga.py` | AG memético (`--AG`): população de soluções do ACO, cruzamento por setor e OX + Split, mutação, educação, eliminação de rota | `heuristicas`, `penalized_search` (via instância) |
| `cvrp_aco/penalized_search.py` | `PenalizedSearch`: busca local com penalidade adaptativa para capacidade/comprimento, reparo, eliminação de rota penalizada | `heuristicas` (via instância), `ls_kernels` |
| `cvrp_aco/ls_kernels.py` | Kernels numba exatos (intra-rota, passada da busca penalizada, Split); ADR 0005 | numba, numpy |
| `scripts/pyvrp_baseline.py` | Referência: HGS do PyVRP no mesmo modelo | pyvrp, `cvrp` |
| `scripts/main_plot.py` | Lê `arq_sol/*.result` e gera SVGs | `cvrp` |

### Fluxo de execução (`python main.py`)

```mermaid
flowchart TD
    A[main.py: lista .vrp de --dataset] --> B[filtra --file; --workers processos]
    B --> C[cria analise/analise_Ant_<ACO|AG_ACO>_<timestamp>.csv]
    C --> D{para cada instância}
    D --> E[CVRP + Heuristicas, semente]
    E --> F[--init_routes: rotas salvas como solução inicial]
    F --> H[Heuristicas.ant_colony; --AG: população inicial do AG memético]
    H --> I[por iteração: N formigas sequenciais → _ant_run vetorizado]
    I --> J[VND em cada formiga; tabu_search na melhor; filhos do AG memético]
    J --> K[evaporação + reforço por ranking, limites MAX-MIN]
    K --> H
    H --> L[append linha no CSV]
```

### Problemas arquiteturais identificados

- ~~Duplicação de modelos (ACO 0-based × AG antigo 1-based)~~: resolvida na ADR 0007 (AG antigo removido).
- **Acoplamento**: `main.py` mistura CLI, descoberta de arquivos, orquestração, métricas e I/O de CSV.
  `Heuristicas` concentra ACO, Tabu, VND e vizinhanças (495 linhas) e guarda estado mutável
  (`tabu_list`) no objeto, o que impede rodar tabu em paralelo.
- **Configuração embutida**: constantes internas (tenure 10, reset da Busca Tabu, taxas de mutação e
  eliminação do AG) sem ponto único de configuração.
- ~~Paralelismo com threads~~ e ~~sem reprodutibilidade~~: resolvidos na ADR 0001 (execução
  sequencial com `--seed`, paralelismo entre instâncias com `--workers`).
- ~~Caminhos frágeis~~: todas as instâncias ficam em `dataset/`; scripts atualizados na ADR 0007.
- ~~Erros silenciados no AG antigo~~ e ~~código morto~~ (`assignment.py`, `custo.py`, `tsp.py`,
  `calculate_stop_criteria`, `cria_arq_plot`): removidos na ADR 0007.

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
| Organização | pacote `cvrp_aco/` + `scripts/` (ADR 0007) | + `tests/` |
| Modelo de solução | um (0-based), desde a ADR 0007 | — |
| Distância | arredondada (TSPLIB nint) ou ponto fixo ×1000 (Li) | — |
| Configuração | constantes espalhadas + CLI parcialmente ignorada | dataclass de config, CLI respeitada |
| Ótimo conhecido | não lido (0) | lido do `.sol`, gap % calculado |
| Reprodutibilidade | nenhuma | semente por execução registrada no CSV |
| Testes | nenhum | pytest com testes de invariantes e regressão |
| Dados | `dataset/` + pastas na raiz | um diretório de instâncias configurável |

A migração deve ser incremental (ver `roadmap.md`) e cada correção que altere resultados deve ter
decisão registrada em `docs/decisions/`.
