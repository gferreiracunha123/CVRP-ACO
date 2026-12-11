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
| numba / pyvrp | 0.68.1 / 0.14.1 (kernels da busca local; referência HGS) |

`requirements.txt` espelha o `environment.yml` (fonte principal).

## Estrutura

```
main.py                 CLI: varre dataset/, roda ACO (+ AG memético) por instância, grava CSV em analise/
cvrp_aco/               núcleo do método (pacote; importe como cvrp_aco.<módulo>)
  cvrp.py               CVRP: instância (0-based), matriz de custos arredondada, custo, viabilidade, plot
  heuristicas.py        Heuristicas: ACO, Busca Tabu, VND e vizinhanças (swap, replace, 2-opt*, intra-rota)
  memetic_ga.py         MemeticGA: AG memético integrado ao ACO (--AG), mesmo modelo/restrições do ACO
  penalized_search.py   PenalizedSearch: busca local com penalidade adaptativa (HGS), reparo, eliminação
  ls_kernels.py         kernels numba exatos (intra-rota, passada da busca penalizada, Split); ADR 0005
scripts/                main_plot.py (gráficos de arq_sol/), pyvrp_baseline.py (referência HGS),
                        queue_xl.py e *.sh (filas de execução), analise_revisao.py
web/export_data.py      gera data.js a partir de dataset/ e arq_sol/
index.html, data.js     visualizador estático das rotas (raiz, para o GitHub Pages)
dataset/                todas as instâncias: Vrp-Set-{A,B,D,E,Li,M,X}/ e XL/ (sempre passe --dataset)
analise/                CSVs de resultados (versionados)
arq_sol/                melhores rotas salvas por instância (--save_routes)
images/{pt,in}/         SVGs das soluções (legenda em português / inglês)
logs/                   logs das campanhas longas (versionados)
artigo/                 figuras e .bib; os .tex do artigo são privados (.gitignore), não versione
openspec/               fluxo de especificação OpenSpec (changes/specs)
```

## Como executar

```bash
conda env create -f environment.yml   # cria cvrp-env
conda activate cvrp-env
python main.py --dataset dataset/Vrp-Set-A dataset/Vrp-Set-B --elitist --seed 1 --workers 4
python main.py --dataset dataset/Vrp-Set-A --file A-n36-k5 --AG --elitist --seed 1   # com o AG memético
python main.py --dataset dataset/Vrp-Set-A dataset/Vrp-Set-B --elitist --save_routes  # guarda a melhor rota
python scripts/main_plot.py --filter A-n   # gráficos PNG em images/pt e images/in
# instâncias grandes (Li, 560–1200 nós): ver ADR 0002
python main.py --dataset dataset/Vrp-Set-Li --granular 30 --beta 4 --ants 10 --ite 5000 --patience 150 --time_limit 1800 --elitist --AG --save_routes --workers 6
```

- `--dataset` aceita várias pastas (padrão `dataset`, que varre todos os conjuntos); `--file` filtra por **substring** do caminho.
- `--ite` (padrão 100) é o máximo de iterações; `--patience` para por estagnação.
- `--AG` ativa o AG memético integrado (melhores rotas; ADRs 0003 e 0004), com busca penalizada e
  OX + Split (`--no_penalty` desliga). O AG antigo foi removido (ADR 0007).
- `--seed` torna a execução reprodutível; `--workers` paraleliza **entre instâncias**.
- CSV traz `Valor Otimo` (lido do `.sol`), `Gap (%)` e `Semente`.
- A e B (31–80 nós) levam ~1–30 s por instância. Li usa `--time_limit` (10 min por instância).
- Li: custo em ponto fixo (×1000, distâncias reais) e comprimento máximo por rota lido de
  `dataset/Vrp-Set-Li/route_length_limits.csv` (os `.vrp` não trazem `DISTANCE`).

## Testes

Não há testes automatizados nem framework configurado. Para validar uma mudança hoje: rode uma
instância pequena de `dataset/Vrp-Set-A` e compare o custo com o `.sol` correspondente
(linha `Cost N`). Estratégia proposta em `docs/testing.md`.

## Padrões e regras

- Conversa com o usuário em **português**; código (nomes, comentários novos) em **inglês**.
- Regras detalhadas: `.claude/rules/` (`architecture.md`, `python.md`, `testing.md`, `security.md`).
- Convenção única de índice: **0-based, depósito 0, rota `[0, c1, c2, ...]`** (retorno implícito).
- Custos usam distância euclidiana **arredondada** (inteira); Li usa ponto fixo ×1000 (`cost_scale`).
- Desempenho: nos laços quentes use `cvrp.cl` / `cvrp.dl` (listas Python), não `cvrp.c` (ndarray)
  com acesso escalar. Use `cvrp.c` para operações vetorizadas.
- Qualquer mudança em `cvrp_aco/heuristicas.py` altera resultados experimentais: registre a decisão em
  `docs/decisions/` e regenere resultados de comparação.

## Restrições importantes

- Não alterar resultados versionados em `analise/`, `arq_sol/`, `images/` sem pedido explícito
  (são evidência experimental).
- Não "corrigir" bugs conhecidos de forma silenciosa: eles afetam a comparabilidade com resultados
  já publicados/gerados. Proponha via OpenSpec (`/openspec-propose`) e registre em `docs/decisions/`.
- Execuções longas: avise o usuário antes de rodar instâncias além de `Vrp-Set-A`.
- Sem deploy, nuvem ou serviços externos neste projeto.

## Estado do algoritmo

Desde a ADR `docs/decisions/0001-*`, o ACO é MAX-MIN com reforço por ranking, VND em toda formiga e
Busca Tabu na melhor formiga de cada iteração. Os bugs P0 originais (feromônio sem efeito, laço do
AG, `--AG` ignorado, ótimo = 0) foram corrigidos. Pendências: `docs/roadmap.md`.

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
| Processo experimental / reproduzir resultados | `docs/experimentos.md` |
| Registrar decisão | `docs/decisions/README.md` |
