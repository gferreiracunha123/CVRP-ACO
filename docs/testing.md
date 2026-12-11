# Testes

## Situação atual

- Não há testes automatizados, pasta `tests/`, pytest, CI ou linters configurados.
- Verificações existentes são `assert` em tempo de execução (`is_feasible` após cada vizinhança e no
  `VND`; `cost == route_cost(sol)` no `VND`). Elas falham com `AssertionError` e interrompem a execução.

## Validação manual (enquanto não houver testes)

```bash
conda activate cvrp-env
python main.py --dataset dataset/Vrp-Set-A --AG --elitist --seed 1 --workers 8 --output /tmp/A.csv
```
Com semente fixa o resultado é determinístico: compare custo e iterações por instância com uma
execução anterior (referência na ADR 0007: 20 ótimos em 23, gap médio 0,027%).

## Estratégia proposta

Ferramenta: `pytest` (adicionar ao `environment.yml`). Estrutura: `tests/` na raiz, usando instâncias
pequenas de `dataset/Vrp-Set-A`.

1. **Unitários determinísticos**
   - `CVRP.route_cost` com rota/matriz conhecidas; custo de uma solução `.sol` = `Cost` do arquivo.
   - `CVRP.is_feasible`: capacidade violada, cliente repetido, cliente ausente.
   - `ls_kernels.intra_opt`: nunca piora o custo; preserva o conjunto de nós.
   - Cada vizinhança (`swap`, `replace`, `two_opt_star`, `intra_route`): mantém viabilidade, não
     aumenta o custo, custo retornado = custo recalculado.
2. **Propriedades com semente fixa**
   - `_ant_run` sempre gera solução viável cobrindo todos os clientes.
   - `ant_colony`/`tabu_search` retornam solução viável e custo consistente.
3. **Testes de caracterização** (antes de corrigir bugs do `roadmap.md`)
   - Documentam o comportamento atual (ex.: `trail` permanece zero) para que a correção seja uma
     mudança consciente e registrada.
4. **Regressão de qualidade** (lentos, marcados `@pytest.mark.slow`)
   - Gap máximo aceitável sobre o ótimo para 2–3 instâncias A, com semente fixa.

Semente: `main.runner(seed=...)` semeia `random` e `numpy` (ADR 0001).
