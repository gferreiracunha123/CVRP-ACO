# Regras de arquitetura

- Leia `docs/architecture.md` antes de mover código entre módulos.
- Respeite a convenção de cada lado: `CVRP`/`Heuristicas` = 0-based, rota `[0, ...]` com retorno
  implícito, custos arredondados; AG (`cvrp_ag_*`) = 1-based, rota `[1, ..., 1]`, custos float.
  Converta explicitamente na fronteira; nunca compare custos dos dois lados diretamente.
- Vizinhanças e `tsp.*` modificam rotas in-place e devolvem `(changed, cost)`; preserve esse contrato
  ou atualize todos os chamadores (`VND`, `tabu_search`).
- Não acrescente responsabilidades novas a `main.py` nem a `Heuristicas`; prefira novos módulos
  coesos alinhados à arquitetura desejada (`docs/architecture.md` §2).
- Parâmetros novos devem vir da CLI/config, não de constantes embutidas.
- Mudanças que alterem resultados (operadores, parada, feromônio, métricas) exigem ADR em
  `docs/decisions/` e, quando grandes, um change OpenSpec.
- Não altere nem apague arquivos em `analise/`, `arq_sol/`, `images/`, `dataset/`, `Vrp-Set-*/` sem
  pedido explícito.
