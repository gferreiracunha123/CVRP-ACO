---
paths:
  - "tests/**"
  - "**/*.py"
---

# Regras de testes

- Ainda não há suíte; a estratégia está em `docs/testing.md`. Ao criar a primeira, use `pytest` em
  `tests/` e adicione-o ao `environment.yml`.
- Antes de corrigir um bug listado em `docs/roadmap.md`, escreva um teste de caracterização do
  comportamento atual e depois ajuste-o junto com a correção.
- Testes devem ser determinísticos (semente fixa) e usar instâncias pequenas de `dataset/Vrp-Set-A`.
- Invariantes obrigatórias em qualquer teste de solução: `CVRP.is_feasible` verdadeiro e custo
  retornado = `CVRP.route_cost` recalculado.
- Testes que executem ACO/AG completos devem ser marcados `@pytest.mark.slow`.
- Nunca rode instâncias grandes (Li, X) como parte de testes; avise o usuário antes de execuções longas.
- Testes não podem escrever em `analise/`, `arq_sol/` ou `images/`; use `tmp_path`.
