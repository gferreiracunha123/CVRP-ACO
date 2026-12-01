# Testes

## Situação atual

- Não há testes automatizados, pasta `tests/`, pytest, CI ou linters configurados.
- Verificações existentes são `assert` em tempo de execução (`is_feasible` após cada vizinhança e no
  `VND`; `cost == route_cost(sol)` no `VND`). Elas falham com `AssertionError` e interrompem a execução.
- `custo.py` é uma verificação manual avulsa de custo para A-n32-k5.

## Validação manual (enquanto não houver testes)

```bash
conda activate cvrp-env
python main.py --ite 5 --ants 5 --file A-n36-k5
```
Compare `custo` no CSV gerado com a linha `Cost` de `dataset/Vrp-Set-A/A-n36-k5.sol` (ótimo 799).
Resultados variam entre execuções (sem semente). O AG faz a execução demorar mais que o ACO.

## Estratégia proposta

Ferramenta: `pytest` (adicionar ao `environment.yml`). Estrutura: `tests/` na raiz, usando instâncias
pequenas de `dataset/Vrp-Set-A`.

1. **Unitários determinísticos**
   - `CVRP.route_cost` com rota/matriz conhecidas; custo de uma solução `.sol` = `Cost` do arquivo.
   - `CVRP.is_feasible`: capacidade violada, cliente repetido, cliente ausente.
   - `tsp.two_opt`/`three_opt`: nunca pioram o custo; preservam o conjunto de nós.
   - Cada vizinhança (`swap`, `replace`, `two_opt_star`, `intra_route`): mantém viabilidade, não
     aumenta o custo, custo retornado = custo recalculado.
   - Conversão AG→ACO (1-based → 0-based).
2. **Propriedades com semente fixa**
   - `_ant_run` sempre gera solução viável cobrindo todos os clientes.
   - `ant_colony`/`tabu_search` retornam solução viável e custo consistente.
3. **Testes de caracterização** (antes de corrigir bugs do `roadmap.md`)
   - Documentam o comportamento atual (ex.: `trail` permanece zero) para que a correção seja uma
     mudança consciente e registrada.
4. **Regressão de qualidade** (lentos, marcados `@pytest.mark.slow`)
   - Gap máximo aceitável sobre o ótimo para 2–3 instâncias A, com semente fixa.

Pré-requisito para testes reprodutíveis: permitir injetar semente (`random`, `numpy`) — hoje não existe.
