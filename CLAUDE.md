# CLAUDE.md — CVRP-ACO

Ponto de entrada para sessões do Claude Code. Leia este arquivo primeiro; detalhes ficam em `docs/`.

## O que é

Projeto de pesquisa acadêmica (scripts Python, sem pacote, sem servidor, sem banco) que resolve o
**Capacitated Vehicle Routing Problem (CVRP)** com uma meta-heurística híbrida:

1. **AG** (algoritmo genético, opcional) gera uma solução inicial;
2. **ACO** (colônia de formigas) constrói soluções, cada uma refinada por **Busca Tabu + VND**;
3. Resultados vão para CSV em `analise/` e, opcionalmente, para gráficos SVG em `images/`.

Instâncias: benchmarks CVRPLIB (formato TSPLIB `.vrp` + solução conhecida `.sol`).

## Tecnologias

| Item | Versão (fonte: `environment.yml`) |
|---|---|
| Python | 3.11 |
| numpy / scipy | 1.26.4 / 1.12.0 |
| matplotlib / networkx | 3.8.2 / 3.2.1 |
| tsplib95 | 0.7.1 (leitura das instâncias) |
| tqdm, future | sem versão fixada (`future` é usado só por `past.builtins` em `cvrp_ag_runner.py`) |

`requirements.txt` está desatualizado e com erro de digitação (`matplotltib`); use o `environment.yml`.

## Estrutura

```
main.py                 CLI: varre dataset/, roda AG→ACO por instância, grava CSV em analise/
main_plot.py            plota soluções salvas em arq_sol/ (só arquivos com "Li" no nome)
cvrp.py                 CVRP: instância (0-based), matriz de custos arredondada, custo, viabilidade, plot
heuristicas.py          Heuristicas: ACO, Busca Tabu, VND e vizinhanças (swap, replace, 2-opt*, intra-rota)
tsp.py                  2-opt e 3-opt intra-rota
cvrp_ag_info.py         Route, Solution, CVRPInfo: modelo próprio do AG (1-based, rotas fechadas [1..1])
cvrp_ag_advancedga.py   AGAPopulation, CVRPAdvancedGA
cvrp_ag_algorithm.py    classe base mínima do AG
cvrp_ag_runner.py       CVRPRunnerAg: laço de execução do AG
assignment.py, custo.py código morto / script avulso (ver docs/architecture.md)
dataset/Vrp-Set-A/      ÚNICA pasta lida por main.py
Vrp-Set-{B,D,E,Li,M,X}/ instâncias na raiz, NÃO lidas por main.py (mova para dataset/ para rodar)
analise/                CSVs de resultados (versionados)
arq_sol/                rotas salvas por instância (gerados por versão anterior do código)
images/{pt,in}/         SVGs das soluções (legenda em português / inglês)
openspec/               fluxo de especificação OpenSpec (changes/specs)
```

## Como executar

```bash
conda env create -f environment.yml   # cria cvrp-env
conda activate cvrp-env
python main.py --ite 20 --ants 20 --evapor 0.1 -k 3 --elitist --file A-n36-k5
python main_plot.py
```

- `--file` é um filtro por **substring** do caminho; vazio = todas as instâncias de `dataset/`.
- Sem `--ite`, o código força `ite=2, ants=20` (ignora `--ants`).
- O AG **sempre** roda (o flag `--AG` só muda o nome do CSV). Ver `docs/business-rules.md`.
- Instâncias grandes (Li, X) levam horas (Li_22: ~9h registradas em `analise/`).

## Testes

Não há testes automatizados nem framework configurado. Para validar uma mudança hoje: rode uma
instância pequena de `dataset/Vrp-Set-A` e compare o custo com o `.sol` correspondente
(linha `Cost N`). Estratégia proposta em `docs/testing.md`.

## Padrões e regras

- Conversa com o usuário em **português**; código (nomes, comentários novos) em **inglês**.
- Regras detalhadas: `.claude/rules/` (`architecture.md`, `python.md`, `testing.md`, `security.md`).
- Duas convenções de índice coexistem: **ACO/CVRP = 0-based, depósito 0, rota `[0, c1, c2, ...]`**
  (retorno implícito); **AG = 1-based, depósito 1, rota `[1, ..., 1]`**. A conversão fica em `main.py`.
- Custos do ACO usam distância euclidiana **arredondada** (`np.round`); o AG usa distância **float**.
  Não misture custos dos dois lados sem converter.
- Qualquer mudança em `heuristicas.py` altera resultados experimentais: registre a decisão em
  `docs/decisions/` e regenere resultados de comparação.

## Restrições importantes

- Não alterar resultados versionados em `analise/`, `arq_sol/`, `images/` sem pedido explícito
  (são evidência experimental).
- Não "corrigir" bugs conhecidos de forma silenciosa: eles afetam a comparabilidade com resultados
  já publicados/gerados. Proponha via OpenSpec (`/openspec-propose`) e registre em `docs/decisions/`.
- Execuções longas: avise o usuário antes de rodar instâncias além de `Vrp-Set-A`.
- Sem deploy, nuvem ou serviços externos neste projeto.

## Bugs conhecidos de alto impacto (resumo — detalhes em `docs/roadmap.md`)

1. Feromônio nunca é atualizado (`_reinforcement` retorna cópia descartada) — o "ACO" é construção
   aleatória guiada só pela heurística + Busca Tabu. Verificado empiricamente.
2. A solução do AG não influencia o ACO (consequência do item 1).
3. `CVRPRunnerAg.run` nunca incrementa `self.iter`: o AG roda até alguma exceção interromper.
4. `Valor Otimo` é sempre 0 e `Desvio padrão` = `stdev([custo, 0])`.

## Qual documento consultar

| Tarefa | Documento |
|---|---|
| Visão geral / índice | `docs/README.md` |
| Mudar estrutura, módulos, fluxo | `docs/architecture.md`, `.claude/rules/architecture.md` |
| Formatos de instância e de saída (não há banco) | `docs/database.md` |
| Entender/alterar o algoritmo | `docs/business-rules.md` |
| CLI e interfaces Python (não há API HTTP) | `docs/api-reference.md` |
| Escrever testes | `docs/testing.md`, `.claude/rules/testing.md` |
| Priorizar correções | `docs/roadmap.md` |
| Registrar decisão | `docs/decisions/README.md` |
