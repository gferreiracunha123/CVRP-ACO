# Dados

**Não há banco de dados, ORM, entidades persistentes nem migrations no projeto.** Toda a persistência
é feita em arquivos. Este documento descreve esses formatos.

## Entrada

### Instâncias `.vrp` (TSPLIB/CVRPLIB)

Lidas por `tsplib95.load` em `cvrp_aco/cvrp.py` (`CVRP.__init__`). Campos usados:

| Campo | Uso |
|---|---|
| `DIMENSION` | número de nós (inclui depósito) → `CVRP.n` / `CVRPInfo.dimension` |
| `CAPACITY` | capacidade de cada veículo → `CVRP.q` / `CVRPInfo.capacity` |
| `NODE_COORD_SECTION` | coordenadas → `CVRP.coord` / `CVRPInfo.coords` |
| `DEMAND_SECTION` | demandas → `CVRP.d` / `CVRPInfo.demand` |
| `EDGE_WEIGHT_TYPE` | `EXPLICIT` → matriz lida de `EDGE_WEIGHT_SECTION` (`CVRP.read_explicit_matrix`, escala 1; coordenadas só para gráficos); demais tipos → euclidiana pelas coordenadas |
| `DEPOT_SECTION` | não lido; assume-se que o depósito é o **primeiro nó** |
| `COMMENT` | não lido (em algumas instâncias contém o ótimo ou nº de veículos) |

Matriz explícita: `LOWER_ROW` tem caminho rápido; outros formatos usam `tsplib95.get_weight`. Validado
nas 6 instâncias Loggi (`Vrp-Set-D`): custo dos `.sol` recalculado = `Cost` declarado. Outros tipos
não euclidianos (`GEO`, `ATT` etc.) continuam tratados como euclidianos [não validado].

### Soluções conhecidas `.sol`

Formato CVRPLIB: linhas `Route #i: c1 c2 ...` (clientes 1-based, sem depósito) e `Cost N`.
Lidos por `CVRP.read_optimal_value` (linha `Cost N`) para preencher `Valor Otimo` e `Gap (%)`.
Prefixos de ordem no nome do `.vrp` são removidos na busca (`1-Li_21.vrp` → `Li_21.sol`).

### Limites de comprimento de rota — `dataset/Vrp-Set-Li/route_length_limits.csv`

Os `.vrp` do conjunto Li não trazem o campo `DISTANCE`, mas as instâncias têm comprimento máximo
por rota. A tabela (`name, capacity, max_route_length, source`) foi extraída da tese de F. Li (2005,
Univ. of Maryland, hdl.handle.net/1903/2824), páginas indicadas na coluna `source`. As capacidades
conferem com os `.vrp` e todas as rotas das soluções `.sol` respeitam os limites.

### Localização

`main.py --dataset <pasta> [<pasta> ...]` lê os `.vrp` da pasta e das subpastas imediatas
(padrão: `dataset`, que contém todos os conjuntos: `dataset/Vrp-Set-A`, `dataset/Vrp-Set-B`, …, `dataset/XL`).

## Saída

### CSV de análise — `analise/analise_Ant_<ACO|AG_ACO>_<YYYYmmddHHMMSS>.csv` (ou `--output`)

Uma linha por instância (`main.runner`). Com `--workers > 1`, as linhas saem em ordem de conclusão.

| Coluna | Conteúdo |
|---|---|
| `Algoritmo` | `ACO` ou `AG_ACO` |
| `Nome` | nome do arquivo `.vrp` |
| `qnt Veiculos` | nº de rotas da melhor solução |
| `custo` | custo da melhor solução na unidade original (inteiro com `cost_scale = 1`; 3 casas caso contrário) |
| `Tempo` | `HH:MM:SS` do processamento da instância (inclui AG) |
| `iteracao` | índice (0-based) da última iteração do ACO executada |
| `Valor Otimo` | `Cost` do `.sol` (vazio se não houver) |
| `Desvio padrão` | `statistics.stdev([custo, ótimo])` (mesma fórmula dos CSVs antigos) |
| `Gap (%)` | `100·(custo − ótimo)/ótimo`, 2 casas |
| `Otimo atingido` | `Sim` se `custo ≤ ótimo·(1+10⁻⁵)` **e** `rotas ≤ k` (frota do nome); `Não` caso contrário; vazio sem `.sol` |
| `Semente` | semente usada |

Os CSVs versionados em `analise/` têm colunas diferentes (ótimo preenchido, colunas extras) e foram
gerados por **versões anteriores** do código e/ou editados manualmente [não confirmado qual].
`analise_Ant_AG_ACO_processado.csv` usa vírgula decimal (planilha exportada).

### Soluções — `arq_sol/<instancia>.vrp.result`

Uma linha CSV com a string da lista de rotas 0-based, ex.: `"[[0, 26, 7, ...], [0, 20, ...]]"`.
Gerado por `main.py --save_routes` (`save_best_routes`): o arquivo só é sobrescrito se a nova solução
for melhor pela chave `(rotas acima de k, custo)` que a existente (ou se a existente for inválida). Lido por `scripts/main_plot.py` com `ast.literal_eval`.

### Gráficos — `images/pt/*.png`, `images/in/*.png`

Gerados por `scripts/main_plot.py` via `CVRP.plot(..., stop=False, ext=...)` com legenda "Rota"/"Route". Cores aleatórias por rota.
