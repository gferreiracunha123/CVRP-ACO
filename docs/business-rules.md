# Regras do problema e do algoritmo

Descreve o comportamento **implementado**. Onde o comportamento difere da intenção aparente do
código, isso é dito explicitamente.

## 1. Modelo do CVRP

- Nó 0 (ACO) / nó 1 (AG) é o depósito; os demais são clientes com demanda `d[i]`.
- Todos os veículos têm capacidade `q`. Número de veículos **não é limitado** (é resultado).
- Distância (ACO): euclidiana arredondada para o inteiro mais próximo (`cvrp.py:27`).
- Custo de uma rota `[0, c1..ck]`: soma das arestas consecutivas **mais** o retorno `ck→0`
  (`cvrp.py:103-113`, índice `i-1` fecha o ciclo). Custo total = `floor` da soma.
- Viabilidade (`CVRP.is_feasible`): carga de cada rota ≤ `q`; cada cliente visitado exatamente uma
  vez. Não verifica se a rota começa no depósito.

## 2. Orquestração (`main.runner`)

1. Se `--ite` não for informado: `ite = 2`, `ants = 20` (sobrescreve `--ants`).
2. AG executa **sempre** (`main.py:215` passa `AG=True`; o flag `--AG` só altera o nome do CSV).
3. Rotas do AG são convertidas para 0-based e passadas como `sol` ao ACO.
4. ACO é executado; custo, nº de rotas, tempo e iteração vão para o CSV.

## 3. Algoritmo genético (`cvrp_ag_*`)

- `num_populations` populações independentes (`--num_populations`, padrão 5).
- Cada população: 800 soluções iniciais gulosas-aleatórias (próximo cliente mais próximo do último
  nó com prob. 0,9, senão do depósito), com no máximo `max_route_len = 10` clientes por rota,
  respeitando capacidade, melhoradas por troca de nós tipo 2-opt (`steep_improve_route`, até 1000
  passos). Mantidas num heap por custo.
- Geração (`AGAPopulation.step`): para os pares entre os 12 melhores; com prob. 0,2 o segundo pai é
  aleatório (posição ≥ 10). Crossover "biggest overlap" (95%) ou "simple random" (5%), 3 tentativas
  mantendo o melhor filho; mutação (move um cliente, mesma rota com prob. 0,25); reparo (move um
  cliente da rota mais carregada para a menos carregada se exceder capacidade); melhoria 2-opt;
  filho substitui as piores posições do heap.
- Fitness = custo + penalidade adaptativa quadrática pelo excesso de capacidade, crescente com
  `iters / total_iters` (`--total_iters`, padrão 100, **usado só na penalidade**).
- Execução (`CVRPRunnerAg.run`): o laço `while self.iter < self.num_iter` **nunca incrementa
  `self.iter`**; o AG roda até que uma exceção interna interrompa (capturada silenciosamente). Se
  nenhuma exceção ocorrer, não termina. [Comportamento observado nas execuções reais: não confirmado.]
- A solução do AG pode ser inviável (fitness penalizado permite excesso de capacidade).

## 4. Colônia de formigas (`Heuristicas.ant_colony`)

Parâmetros: `ite`, `ants`, `evapor` (0,1), `k` (3), `worst`, `elitist`.

### Construção por formiga (`_ant_run`)

- Rotas são abertas a partir do depósito até que nenhum cliente caiba.
- Candidatos: nós não visitados que cabem na carga, diferentes do nó atual (o depósito pode ser
  escolhido e encerra a rota).
- Peso = `max(feromônio, 0.001)` normalizado × visibilidade `(maxc − c[v,i]) / maxc` normalizada.
- Regra de carga: fora do depósito, se carga < 50% de `q`, peso ×2 para nós **mais longe** do depósito
  que o nó atual; caso contrário, ×2 para nós **mais perto**.
- Escolha por roleta (`random.choices`).

### Refinamento de cada formiga

Cada solução construída passa por `tabu_search(ite=2, k, tenure=10, reset_factor=1.01)`:

- `_shake`: destrói `k` rotas aleatórias (viram tabu com o custo atual) e recria cada cliente como
  rota trivial `[0, i]`. Falha com `ValueError` se `k` > nº de rotas.
- `VND`: aplica, em ordem aleatória, `swap`, `replace`, `two_opt_star`, `intra_route` (2-opt, depois
  3-opt) até nenhuma melhorar (primeira melhoria, tolerância `1e-3`); remove rotas vazias.
- Movimentos que recriam uma rota tabu com custo ≥ ao registrado são proibidos.
- Aceita melhoria global; se o custo corrente passar de `best·1.01`, volta para a melhor solução.

### Atualização de feromônio — **sem efeito no código atual**

Intenção do código: evaporação `trail·(1−evapor)`; se `worst`, pior solução reforça −1; se `elitist`,
melhor global +1; as `k` melhores da iteração reforçam `k, k−1, ..., 1`. Cada aresta da rota é
reforçada em um sentido dependente da comparação com o custo de retorno ao depósito.

**Implementado**: `_reinforcement` modifica e retorna uma **cópia**, e todas as chamadas
(`heuristicas.py:442,476,480,485`) descartam o retorno. A matriz `trail` permanece zero; o peso de
feromônio é sempre o mínimo 0,001. Verificado executando `ant_colony` em A-n36-k5 (dez/2026).
Consequências: `evapor`, `k` (no reforço), `--worst`, `--elitist` e a solução inicial do AG não
influenciam a construção. `k` ainda afeta o `_shake`.

### Critérios de parada

- Externo: interrompe quando o melhor custo aparece ≥ `int(0.7·ite)` vezes em `listBests`.
- Interno: interrompe a coleta de formigas da iteração quando o custo da formiga aparece
  ≥ `int(0.4·ants)` vezes em `listBests` (as demais threads ainda terminam).
- Como `best_cost` é anexado tanto ao melhorar quanto ao fim de cada iteração, com valores baixos de
  `ite` a parada ocorre já na 2ª iteração (ex.: `ite=2` ou `3` → 1 iteração executada).
- Com `ants < 3`, `int(0.4·ants) = 0` e a parada interna dispara na primeira formiga.

## 5. Métricas reportadas

Ver `docs/database.md` (CSV). `Valor Otimo` é sempre 0; o ótimo existe nos `.sol` mas não é lido.
