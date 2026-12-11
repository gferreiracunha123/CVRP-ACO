# Registro de decisões (ADR)

Cada decisão relevante vira um arquivo `NNNN-titulo-curto.md` nesta pasta. São obrigatórias para
mudanças que alterem **resultados experimentais** (parâmetros, operadores, critérios de parada,
métricas) ou a estrutura do projeto. Mudanças grandes podem ser planejadas antes via OpenSpec
(`openspec/changes/`) e a ADR referencia o change.

## Modelo

```markdown
# NNNN — Título

- Status: proposta | aceita | substituída por NNNN
- Data: AAAA-MM-DD

## Contexto
O problema e as restrições.

## Decisão
O que foi decidido.

## Consequências
Efeito em resultados, compatibilidade com CSVs anteriores, trabalho futuro.
```

## Índice

| Nº | Título | Status |
|---|---|---|
| [0001](0001-aco-otimizacao-desempenho-precisao.md) | Otimização de desempenho e precisão do ACO | aceita |
| [0002](0002-instancias-grandes-li.md) | Suporte às instâncias grandes (Li): ponto fixo, limite de comprimento, listas de candidatos | aceita |
| [0003](0003-ag-memetico-eliminacao-reinicio.md) | AG memético integrado, eliminação de rota e reinício do feromônio | aceita |
| [0004](0004-busca-penalizada-split-desempenho.md) | Busca penalizada, OX + Split e aceleração exata da busca local | aceita |
| [0005](0005-numba-busca-local-e-referencia-pyvrp.md) | Kernels numba exatos na busca local e referência PyVRP (HGS) | aceita |
| [0006](0006-xl-retomada-e-trace.md) | Conjunto XL: retomada a partir de rotas salvas e registro de convergência | aceita |
| [0007](0007-remocao-ag-antigo-e-codigo-morto.md) | Remoção do AG antigo e de código sem uso; pacote `cvrp_aco/` | aceita |

## Decisões implícitas identificadas no código (não registradas, [não confirmado] pelo autor)

- Leitura de instâncias via `tsplib95`; depósito = primeiro nó.
- Distâncias do ACO arredondadas ao inteiro (convenção TSPLIB `EUC_2D`); AG usa distâncias float.
- Hibridização: AG gera solução inicial para o ACO; cada formiga é refinada por Busca Tabu + VND.
- Paralelismo das formigas com threads.
- Resultados experimentais versionados no repositório (`analise/`, `arq_sol/`, `images/`).
