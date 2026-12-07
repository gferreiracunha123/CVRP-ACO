# Roadmap — bugs, débitos técnicos e melhorias

Priorizado por impacto na **validade dos resultados experimentais**, depois em manutenção.
Toda correção de P0 muda resultados: registre em `docs/decisions/` e regenere as comparações.

> **Resolvidos pela ADR 0001** (dez/2026): #1, #2, #3, #4, #5, #6, #7, #8 (via `--dataset`), #13,
> #18 (threads removidas; paralelismo entre instâncias), #21, e parte do #19 (imports/funções
> mortas de `heuristicas.py` e `cvrp_ag_runner.py`), #9 (`main_plot.py` corrigido, sem `eval`). Os itens abaixo ficam como histórico.

## P0 — Corretude do algoritmo / métricas

| # | Problema | Onde | Impacto |
|---|---|---|---|
| 1 | Feromônio nunca atualizado: retorno de `_reinforcement` descartado | `heuristicas.py:442,476,480,485` | ACO degenera em construção aleatória + tabu; `evapor`, `--worst`, `--elitist`, solução do AG sem efeito. **Verificado.** |
| 2 | Laço do AG nunca incrementa `self.iter` | `cvrp_ag_runner.py:21-28` | AG roda até exceção (silenciada) ou indefinidamente; tempo não controlado |
| 3 | `--AG` ignorado; `runner(..., True)` fixo | `main.py:215` | Impossível rodar ACO puro; nome do CSV engana |
| 4 | `Valor Otimo` sempre 0; `Desvio padrão = stdev([custo, 0])` | `cvrp.py:41-44`, `main.py:120-127` | Métricas do CSV sem significado; ótimo dos `.sol` não usado |
| 5 | Critério de parada encerra cedo (best anexado duas vezes por iteração) | `heuristicas.py:448,466-468` | Com `ite` baixo roda 1 iteração; `--ite` não significa nº de iterações |
| 6 | Sem `--ite`, força `ite=2, ants=20` | `main.py:65-68` | `--ants` ignorado silenciosamente |

## P1 — Reprodutibilidade e execução

| # | Problema | Impacto |
|---|---|---|
| 7 | Nenhuma semente aleatória controlável | Resultados não reprodutíveis; impossível testar |
| 8 | `main.py` só lê `dataset/`; conjuntos B/D/E/Li/M/X estão na raiz | Mover pastas é necessário para rodar; histórico de commits alterna |
| 9 | `main_plot.py` aponta para `dataset/Vrp-Set-Li` (inexistente) e usa `eval` | Plot quebrado (erro silenciado) |
| 10 | `requirements.txt` com `matplotltib` e sem `tqdm`/`future` | `pip install -r` falha |
| 11 | Ausência total de testes | Regressões invisíveis |
| 12 | `except` genéricos silenciando erros | AG/plot falham sem diagnóstico |
| 13 | `_shake` lança `ValueError` se `k` > nº de rotas | Crash com `-k` alto |
| 14 | Sem verificação de viabilidade da solução final do AG | Solução inicial potencialmente inviável |

## P2 — Débito técnico / manutenção

| # | Item |
|---|---|
| 15 | Dois modelos de instância/solução (0-based arredondado × 1-based float) |
| 16 | `main.py` monolítico (CLI + I/O + orquestração + métricas) |
| 17 | `Heuristicas` com estado mutável compartilhado (`tabu_list`) |
| 18 | `ThreadPoolExecutor` provavelmente sem ganho por causa do GIL [medir] |
| 19 | Código morto: `assignment.py`, `custo.py`, `calculate_stop_criteria`, `cria_arq_plot`, `timeit`, `progress`, `trailLocal`, imports não usados (`tqdm`, `raw_input`, `signal`, `os`) |
| 20 | Constantes mágicas espalhadas (800, 12, 0.4, 0.7, 10, 1.01, 0.5) |
| 21 | `CVRP.plot` quebra com `routes=None` |
| 22 | Nomes que sombreiam builtins (`list`), import duplicado de `datetime` |
| 23 | `README.md` em UTF-16 (aparece como binário no git); nome "CRVP" |
| 24 | `.idea/.gitignore` versionado apesar do `.gitignore` |
| 25 | Resultados versionados sem registro de qual versão/parâmetros os gerou |

## Melhorias sugeridas (ordem recomendada)

Pendentes, em ordem:

1. Testes automatizados (#11): agora há sementes, então dá para escrever testes determinísticos.
2. Comparar ACO puro × AG+ACO com várias sementes (o AG ficou opcional e funcional).
3. Medir e ajustar para instâncias grandes (Li, X): lista de candidatos (k vizinhos mais próximos) na
   construção e nas vizinhanças, que hoje são O(n²) por passo.
4. Corrigir dependências e README (#10, #23).
5. Unificar modelos de instância/solução (#15) e refatorar rumo a `architecture.md` §2.
