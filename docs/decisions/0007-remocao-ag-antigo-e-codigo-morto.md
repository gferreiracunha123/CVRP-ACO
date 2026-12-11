# 0007 — Remoção do AG antigo e de código sem uso

- Status: aceita
- Data: 2026-12-11

## Contexto

Desde a ADR 0003, o `--AG` usa o AG memético (`memetic_ga.py`), integrado ao ACO e no mesmo modelo
(0-based, custos inteiros, todas as restrições). O AG original do projeto (`cvrp_ag_*.py`, opção
`--ag_legacy`) só servia para reproduzir resultados antigos. Ele usava um segundo modelo de instância
(1-based, distâncias float), ignorava o limite de comprimento de rota e limitava as rotas a 10
clientes. Nenhum resultado atual (artigo, campanhas A/B, X, Li, Loggi e XL) usa esse AG.
Havia também código que nada mais chamava.

## Decisão

Remover:

1. **AG antigo:** `cvrp_ag_info.py`, `cvrp_ag_advancedga.py`, `cvrp_ag_algorithm.py`, `cvrp_ag_runner.py`.
   Também as opções `--ag_legacy`, `--num_populations`, `--total_iters` e `--ag_generations`, e a
   conversão 1-based → 0-based em `main.py`.
2. **Código morto:**
   - `assignment.py` e `custo.py`;
   - `main.cria_arq_plot` e `main.calculate_stop_criteria`;
   - `tsp.py`, substituído pelos kernels numba de `ls_kernels.py` (ADR 0005); o `heuristicas.py`
     ainda o importava, mas não o usava;
   - `PenalizedSearch.nb`, que nunca era lido;
   - variáveis locais sem uso em `heuristicas.py`.
3. **Dependências:** `future` e `tqdm` saem do `environment.yml`. O `requirements.txt` passa a
   espelhar o `environment.yml` (estava com `matplotltib`).

Junto com isso, o núcleo foi movido para o pacote `cvrp_aco/` e as ferramentas (`main_plot.py`,
`pyvrp_baseline.py`) para `scripts/`.

## Consequências

- **Resultados idênticos.** Conferido no conjunto A inteiro (23 instâncias) em cada etapa, com o
  mesmo custo e o mesmo número de iterações por instância:
  - com AG (`--AG --elitist --seed 1`): 20 ótimos, gap médio de 0,027%;
  - sem AG (`--elitist --seed 3`): 15 ótimos, gap médio de 0,199%.
- **CSVs antigos:** os CSVs com `AGlegacy_ACO` em `analise/` continuam válidos como registro.
  Reproduzi-los exige voltar a um commit anterior a esta ADR.
- **Modelo único:** o projeto passa a ter um só modelo de instância e de solução: 0-based, depósito 0,
  custos inteiros.
