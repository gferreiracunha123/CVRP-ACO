# Processo experimental — como os resultados foram obtidos

Registro de todos os testes feitos entre 01/12/2026 e 03/12/2026 para chegar aos resultados atuais,
na ordem em que foram feitos. As decisões de algoritmo e suas evidências estão nas ADRs
([0001](decisions/0001-aco-otimizacao-desempenho-precisao.md) a
[0004](decisions/0004-busca-penalizada-split-desempenho.md)); este documento descreve o **protocolo**:
ambiente, comandos, rodadas, validação e problemas encontrados.

## 1. Resultado final

| Conjunto | Instâncias | Referência | Resultado | CSV |
|---|---|---|---|---|
| A (Augerat et al., 1995) | 23 | ótimo provado | **23/23 ótimos** | `analise_Ant_AG_ACO_20261202085837.csv` + sementes |
| B (Augerat et al., 1995) | 23 | ótimo provado | **23/23 ótimos** | idem |
| Li (Li, Golden e Wasil, 2005) | 12 | melhor conhecido (`.sol`) | **7/12 ótimos**, gap médio 0,34% | `..._20261201225533.csv`, `..._20261202142500_Li_sementes.csv` |
| Loggi (DIMACS 2021) | 6 | melhor conhecido (`.sol`) | 0/6, gap médio **0,63%** | `..._20261202233119_Loggi.csv`, `..._20261203032248_Loggi_sementes.csv` |

A melhor rota de cada instância está em `arq_sol/` (gráficos em `images/pt` e `images/in`; animação
em `index.html`, na raiz). Comparação com a literatura e referências completas: ADR 0004, seção "Comparação com a
literatura".

## 2. Ambiente

- MacBook com 10 núcleos (4 de desempenho + 6 de eficiência), macOS (Darwin 25.6).
- Python 3.11, ambiente conda `cvrp-env` (`environment.yml`).
- Cada processo usa na prática ~1 núcleo (as formigas rodam em sequência; paralelismo é **entre
  instâncias**). Regra usada: no máximo um processo por núcleo; o Li com 12 processos em 10 núcleos
  funcionou, mas com disputa de CPU.
- Execuções longas em segundo plano, cada uma gravando CSV e log próprios; os CSVs foram depois
  juntados em `analise/`.

## 3. Evolução do algoritmo (resumo)

| Etapa | O que mudou | Efeito medido | ADR |
|---|---|---|---|
| 1 | Correção dos bugs P0 (feromônio sem efeito, parada, `--AG` ignorado, ótimo = 0); ACO MAX-MIN com ranking; VND em toda formiga, Tabu na melhor; matriz inteira em listas | busca local 7–9× mais rápida; A+B: gap médio 0,393% (3 sementes) | 0001 |
| 2 | Li: custo em ponto fixo (×1000), limite de comprimento por rota (`route_length_limits.csv`), vizinhança granular K=30 | Li 10 min: 12/12 viáveis, gap médio 2,51% | 0002 |
| 3 | AG memético integrado (`memetic_ga.py`), eliminação de rota | A+B 0,279% e 24 ótimos; Li 30 min: 1,21% | 0003 |
| 4 | Aceleração exata (3-opt vetorizado, carimbos de rota, prefixos), busca penalizada (HGS), OX + Split, AG a cada iteração com 30 filhos | Li_32: 41,8 s → 6,1 s; A+B 0,020% e 41 ótimos; Li 6 h: 0,43% | 0004 |
| 5 | Leitura de matriz explícita (`EDGE_WEIGHT_TYPE: EXPLICIT`) para a Loggi | não altera A, B, Li (A-n36-k5 idêntico) | 0004 |

Cada mudança que altera a busca foi validada antes de ser adotada:

- **Mudanças "exatas"** (aceleração): mesma semente, comparação rota a rota com o código anterior
  (ex.: 3-opt vetorizado com 0 divergências em 180 rotas aleatórias; A+B com
  `--no_penalty --split_rate 0` reproduzindo 46/46 custos, frotas e iterações).
- **Mudanças de estratégia**: comparação de variantes em execuções curtas (Li 5 min, A+B 3 sementes)
  antes da rodada oficial; tabelas nas ADRs 0003 e 0004.

## 4. Campanhas de execução

### 4.1 A e B (46 instâncias)

1. Rodada oficial, semente 1, 9 processos em paralelo, ~29 s por instância:
   ```bash
   python main.py --dataset dataset/Vrp-Set-A dataset/Vrp-Set-B --elitist --AG --save_routes --seed 1 --workers 9
   ```
   Resultado: 41/46 ótimos.
2. Nas 5 restantes (A-n61-k9, A-n65-k9, A-n80-k10, B-n50-k8, B-n68-k9): sementes 2–9, mais iterações,
   2 em paralelo, 3–15 min cada:
   ```bash
   python main.py --dataset dataset/Vrp-Set-A dataset/Vrp-Set-B --file A-n61-k9 --elitist --AG --save_routes \
       --ite 500 --patience 200 --seed 2
   ```
   Todas fecharam (cada uma em 2 a 7 das 8 sementes). Conclusão: uma semente não basta; o ótimo
   aparece com várias sementes + `--save_routes` (guarda só a melhor).

### 4.2 Li (12 instâncias, 560–1200 nós)

1. Testes curtos de variantes (5 min por instância, 8 em paralelo) para escolher a configuração.
2. Rodada oficial: 6 h por instância, semente 1, **12 em paralelo nos 10 núcleos**,
   01/12 22:55 → 02/12 04:55 (6 h de relógio, ~72 h de CPU):
   ```bash
   python main.py --dataset dataset/Vrp-Set-Li --granular 30 --beta 4 --ants 10 --ite 1000000 --patience 1000000 \
       --time_limit 21600 --elitist --AG --save_routes --seed 1 --workers 12
   ```
   Resultado: 4/12 ótimos, gap médio 0,43%.
3. Sementes extras nas 8 instâncias abertas: sementes 2, 3 e 4, 2 h cada, 8 em paralelo, uma semente
   por rodada (02/12 08:20 → 14:20; ~48 h de CPU). Mesmo comando com `--time_limit 7200 --seed N --file Li_NN`.
   Resultado: +3 ótimos (Li_24, Li_28, Li_31), gap médio 0,34%; Li_27 passou a usar 20 rotas como o
   ótimo. Três sementes de 2 h renderam mais que uma de 6 h.

### 4.3 Loggi (6 instâncias, 400–1000 clientes, distâncias por rua)

1. Suporte ao formato: os `.vrp` trazem a matriz (`EDGE_WEIGHT_SECTION`, `LOWER_ROW`); antes o
   código calculava distância euclidiana pelas coordenadas, o que daria custos errados. Validação:
   os 6 `.sol` recalculados com a matriz batem exatamente com o `Cost` declarado.
2. Teste de 2 min em Loggi-n401-k23 (1,15%), depois rodada oficial: 2 h por instância, semente 1,
   6 em paralelo (02/12 23:31 → 03/12 01:31):
   ```bash
   python main.py --dataset dataset/Vrp-Set-D --file Loggi-n401-k23.vrp --granular 30 --beta 4 --ants 10 \
       --ite 1000000 --patience 1000000 --time_limit 7200 --elitist --AG --save_routes --seed 1
   ```
   Resultado: gap médio 1,03%.
3. Laço de sementes 2–7 (2 h cada, 6 em paralelo, parada por instância ao atingir o melhor
   conhecido, máximo 6 rodadas; 03/12 03:22 → 19:12). Resultado: gap médio 0,63%; nenhuma atingiu o
   melhor conhecido. Ganho decrescente: as sementes 5–7 melhoraram só 2 das 6 instâncias.

## 5. Validação dos resultados

Toda rota salva foi conferida de forma independente do solver, recalculando a partir do arquivo da
instância:

- cada cliente aparece exatamente uma vez;
- carga de cada rota ≤ capacidade;
- comprimento de cada rota ≤ limite (Li), com distância real;
- custo total recalculado = custo informado; comparado com o `Cost` do `.sol`;
- número de rotas comparado ao da solução conhecida (frota `-kN`).

Situação: 46/46 (A, B) no ótimo; 12/12 (Li) e 6/6 (Loggi) viáveis. Os `.sol` de B-n50-k8 e B-n57-k7
do CVRPLIB recalculados não batem com o custo declarado no próprio arquivo (o `web/export_data.py`
avisa); o ótimo declarado (1312 e 1153) coincide com Uchoa et al. (2017) e nossas rotas o atingem.

## 6. Problemas encontrados

- **Restrição faltando no Li**: uma primeira varredura deu Li_25 *abaixo* do ótimo; os `.vrp` não
  trazem o limite de comprimento. Limites tirados da tese de F. Li e confirmados depois pela coluna
  MD de Uchoa et al. (2017) (ADR 0002).
- **Repouso do Mac**: na semente 2 da Loggi o notebook estava na bateria, chegou a 1% e dormiu
  (04:28 → 09:12). O processo trabalhou ~1 h em vez de 2 h e o CSV registrou 5 h 49 de relógio.
  Para execuções longas: carregador ligado e `caffeinate`.
- **`xargs -I` no macOS** recusa linhas de comando longas ("command line cannot be assembled"): usar
  um script de tarefa com argumentos (`xargs -n 1 job.sh <semente>`).
- **Sites de referência**: o CVRPLIB não respondeu durante as consultas; os valores da literatura
  vieram do preprint de Uchoa et al. (2017). Melhorias posteriores a 2017 (ex.: Li_25, Li_27, Loggi)
  ficaram sem autor/ano confirmados.

## 7. Lições para próximos experimentos

- Várias sementes curtas (2 h) rendem mais que uma execução longa; manter `--save_routes`.
- Não passar de um processo por núcleo.
- Instâncias com limite de comprimento apertado (Li_22/25/27) e as maiores (Loggi n901/n1001) são
  as mais difíceis; o ganho por semente extra cai rápido.
- Próximo passo com mais chance de ganho: recomeçar a busca a partir da melhor rota salva (hoje cada
  semente parte do zero) e dar mais tempo às instâncias com mais de 900 clientes.

## 8. Como reproduzir e visualizar

```bash
conda activate cvrp-env
# comandos da seção 4 (ajuste --seed e --file); depois:
python scripts/main_plot.py --dataset dataset/Vrp-Set-D --filter Loggi     # gráficos PNG
python web/export_data.py && open index.html            # animação das rotas
```
