# Dados

**Não há banco de dados, ORM, entidades persistentes nem migrations no projeto.** Toda a persistência
é feita em arquivos. Este documento descreve esses formatos.

## Entrada

### Instâncias `.vrp` (TSPLIB/CVRPLIB)

Lidas por `tsplib95.load` em `cvrp.py:36` e `cvrp_ag_info.py:98`. Campos usados:

| Campo | Uso |
|---|---|
| `DIMENSION` | número de nós (inclui depósito) → `CVRP.n` / `CVRPInfo.dimension` |
| `CAPACITY` | capacidade de cada veículo → `CVRP.q` / `CVRPInfo.capacity` |
| `NODE_COORD_SECTION` | coordenadas → `CVRP.coord` / `CVRPInfo.coords` |
| `DEMAND_SECTION` | demandas → `CVRP.d` / `CVRPInfo.demand` |
| `EDGE_WEIGHT_TYPE` | não lido; o código assume `EUC_2D` |
| `DEPOT_SECTION` | não lido; assume-se que o depósito é o **primeiro nó** |
| `COMMENT` | não lido (em algumas instâncias contém o ótimo ou nº de veículos) |

Instâncias com `EDGE_WEIGHT_TYPE` diferente de `EUC_2D` ou com matriz explícita (alguns arquivos do
conjunto E/M podem ter) [não confirmado] não são tratadas corretamente.

### Soluções conhecidas `.sol`

Formato CVRPLIB: linhas `Route #i: c1 c2 ...` (clientes 1-based, sem depósito) e `Cost N`.
**O código atual não lê esses arquivos**; `main.py` só os exclui da lista. O nome do `.sol` nem sempre
casa com o `.vrp` (ex.: `Vrp-Set-Li/1-Li_21.vrp` × `Li_21.sol`).

### Localização

| Pasta | Lida por `main.py`? |
|---|---|
| `dataset/Vrp-Set-A/` (23 instâncias) | sim — única subpasta de `dataset/` |
| `Vrp-Set-B`, `D`, `E`, `Li`, `M`, `X` (raiz) | não |

## Saída

### CSV de análise — `analise/analise_Ant_<ACO|AG_ACO>_<YYYYmmddHHMMSS>.csv`

Criado em `main.py:197-205`, uma linha por instância (`main.py:19-23`):

| Coluna | Conteúdo real |
|---|---|
| `Algoritmo` | sempre `+AG` (fixo em `main.py:215`) |
| `Nome` | nome do arquivo `.vrp` |
| `qnt Veiculos` | nº de rotas da melhor solução |
| `custo` | `CVRP.route_cost` da melhor solução (inteiro) |
| `Tempo` | `HH:MM:SS` desde o início do processamento da instância (inclui AG) |
| `iteracao` | índice (0-based) da última iteração do ACO executada |
| `Valor Otimo` | **sempre 0** no código atual |
| `Desvio padrão` | `statistics.stdev([custo, 0])` — sem significado estatístico |

Os CSVs versionados em `analise/` têm colunas diferentes (ótimo preenchido, colunas extras) e foram
gerados por **versões anteriores** do código e/ou editados manualmente [não confirmado qual].
`analise_Ant_AG_ACO_processado.csv` usa vírgula decimal (planilha exportada).

### Soluções — `arq_sol/<instancia>.vrp.result`

Uma linha CSV com a string da lista de rotas 0-based, ex.: `"[[0, 26, 7, ...], [0, 20, ...]]"`.
Gerado por `main.cria_arq_plot`, **que não é mais chamado**; os 57 arquivos existentes vêm de versões
anteriores. Lidos por `main_plot.py` com `eval`.

### Gráficos — `images/pt/*.svg`, `images/in/*.svg`

Gerados por `CVRP.plot(..., stop=False)` com legenda "Rota"/"Route". Cores aleatórias por rota.
